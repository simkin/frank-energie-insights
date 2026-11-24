"""View and download invoices inside Home Assistant.

* Every PDF that is fetched from Frank is cached in ``<config>/frank_invoices`` (see ``invoice_cache``): viewing,
  downloading, the zip and automatic saving all use the cache first, so Frank is only asked once per invoice.
* Separately, the integration remembers which invoices the user *downloaded*; the card then only offers to read them.
* An authenticated HTTP view serves an invoice PDF (cache first). The browser reaches it with a signed path.
  ``?download=1`` marks the invoice as downloaded.
* A second view returns all invoices as one zip.
* ``frank-invoices-card.js`` is the Lovelace card that lists invoices like the app does.
"""

from __future__ import annotations

import asyncio
import io
import logging
import zipfile
from http import HTTPStatus
from pathlib import Path
from typing import Any

from aiohttp import ClientError, web
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from . import invoice_cache as cache
from .const import DOMAIN
from .models import Invoice, invoice_filename

_LOGGER = logging.getLogger(__name__)

VIEW_URL = f"/api/{DOMAIN}/invoice/{{entry_id}}/{{invoice_id}}"
ZIP_URL = f"/api/{DOMAIN}/invoices_zip/{{entry_id}}"
CARD_URL = f"/{DOMAIN}_static/frank-invoices-card.js"
ARCHIVE_DIR = "frank_invoices"
MAX_PDF_BYTES = 10 * 1024 * 1024


def archive_folder(hass: HomeAssistant) -> str:
    """The cache folder (also where you find the PDFs: <config>/frank_invoices)."""
    return hass.config.path(ARCHIVE_DIR)


async def cached_names(hass: HomeAssistant, invoices: list[Invoice]) -> set[str]:
    """File names that have a usable copy in the cache."""
    wanted = [(invoice_filename(i), i.total) for i in invoices]
    return await hass.async_add_executor_job(cache.valid_names, archive_folder(hass), wanted)


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{DOMAIN}.downloaded.{entry_id}")


async def downloaded_names(hass: HomeAssistant, entry_id: str) -> set[str]:
    """Invoices the user downloaded to their own device (the card then only offers to read them)."""
    data = await _store(hass, entry_id).async_load()
    return set((data or {}).get("names", []))


async def mark_downloaded(hass: HomeAssistant, entry_id: str, names: list[str]) -> None:
    store = _store(hass, entry_id)
    current = set(((await store.async_load()) or {}).get("names", []))
    await store.async_save({"names": sorted(current | set(names))})


def _entry_runtime(hass: HomeAssistant, entry_id: str):  # noqa: ANN202
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or getattr(entry, "runtime_data", None) is None:
        return None
    return entry.runtime_data


def find_invoice(runtime: Any, invoice_id: str) -> Invoice | None:
    """An invoice that is in the account's own list (nothing else can be fetched)."""
    data = runtime.account.data
    return next((i for i in (data.invoices.all if data else []) if i.id == invoice_id), None)


async def fetch_pdf(hass: HomeAssistant, client: Any, invoice: Invoice) -> bytes:
    """Download an invoice PDF from Frank (fresh short-lived link, fetched server-side)."""
    try:
        info = await client.invoice_pdf_url(invoice.id)
    except Exception as err:  # noqa: BLE001 - the library raises several exception types
        raise HomeAssistantError(f"Frank gave no link for this invoice: {err}") from err
    url = (info or {}).get("url")
    if not url:
        raise HomeAssistantError("Frank has no PDF for this invoice")
    try:
        async with async_get_clientsession(hass).get(url, timeout=30) as resp:
            if resp.status != HTTPStatus.OK:
                raise HomeAssistantError(f"Download failed with HTTP {resp.status}")
            if (resp.content_length or 0) > MAX_PDF_BYTES:
                raise HomeAssistantError("File is too large to be an invoice")
            body = await resp.read()
            if resp.content_length and len(body) != resp.content_length:
                raise HomeAssistantError("Download was incomplete")
    except (ClientError, TimeoutError) as err:
        raise HomeAssistantError(f"Download failed: {err}") from err
    if len(body) > MAX_PDF_BYTES or not body.startswith(b"%PDF"):
        raise HomeAssistantError("Unexpected file received instead of a PDF")
    return body


_locks: dict[str, asyncio.Lock] = {}


async def get_pdf(
    hass: HomeAssistant, client: Any, invoice: Invoice, *, force: bool = False
) -> tuple[bytes, bool]:
    """The PDF from the cache, else from Frank (and then cached). Returns (bytes, came_from_cache)."""
    name = invoice_filename(invoice)
    folder = archive_folder(hass)
    async with _locks.setdefault(name, asyncio.Lock()):
        if not force:
            hit = await hass.async_add_executor_job(cache.read_valid, folder, name, invoice.total)
            if hit is not None:
                return hit, True
        body = await fetch_pdf(hass, client, invoice)
        await hass.async_add_executor_job(cache.write, folder, name, body, invoice.total, invoice.id)
        return body, False


async def save_invoices(
    hass: HomeAssistant,
    client: Any,
    invoices: list[Invoice],
    invoice_id: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Make sure the PDFs are in the cache. Already cached (and unchanged) files are skipped unless ``force``."""
    chosen = [i for i in invoices if invoice_id in (None, i.id)]
    if invoice_id and not chosen:
        raise HomeAssistantError("Unknown invoice id")
    have = set() if force else await cached_names(hass, chosen)
    saved: list[str] = []
    failed: list[str] = []
    for inv in chosen:
        name = invoice_filename(inv)
        if name in have:
            continue
        try:
            await get_pdf(hass, client, inv, force=True)
            saved.append(name)
        except (HomeAssistantError, ValueError) as err:
            _LOGGER.warning("Invoice %s not cached: %s", name, err)
            failed.append(name)
    return {
        "folder": archive_folder(hass),
        "saved": sorted(saved),
        "already_there": len(chosen) - len(saved) - len(failed),
        "failed": failed,
    }


def _zip_bytes(folder: str, names: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, body in cache.read_many(folder, names).items():
            zf.writestr(name, body)
    return buf.getvalue()


class InvoiceView(HomeAssistantView):
    """GET /api/frank_energie_insights/invoice/<entry_id>/<invoice_id>[?download=1]."""

    url = VIEW_URL
    name = f"api:{DOMAIN}:invoice"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str, invoice_id: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        runtime = _entry_runtime(hass, entry_id)
        invoice = find_invoice(runtime, invoice_id) if runtime else None
        if invoice is None:
            return web.Response(status=HTTPStatus.NOT_FOUND, text="Unknown invoice")
        download = bool(request.query.get("download"))
        try:
            body, from_cache = await get_pdf(hass, runtime.insights.client, invoice)
        except (HomeAssistantError, ValueError) as err:
            return web.Response(status=HTTPStatus.BAD_GATEWAY, text=str(err))
        if download:
            # Once downloaded, the card only offers to read it. Either way the file is now in the cache.
            await mark_downloaded(hass, entry_id, [invoice_filename(invoice)])
        if download or not from_cache:
            hass.async_create_task(runtime.account.async_request_refresh())
        return web.Response(
            body=body,
            content_type="application/pdf",
            headers={
                "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{invoice_filename(invoice)}"',
                "Cache-Control": "private, no-store",
                "X-Frank-Cache": "hit" if from_cache else "miss",
            },
        )


class InvoicesZipView(HomeAssistantView):
    """GET /api/frank_energie_insights/invoices_zip/<entry_id>: every invoice in one zip."""

    url = ZIP_URL
    name = f"api:{DOMAIN}:invoices_zip"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        runtime = _entry_runtime(hass, entry_id)
        if runtime is None or runtime.account.data is None:
            return web.Response(status=HTTPStatus.NOT_FOUND, text="Unknown entry")
        invoices = runtime.account.data.invoices.all
        result = await save_invoices(hass, runtime.insights.client, invoices)
        names = [invoice_filename(i) for i in invoices]
        body = await hass.async_add_executor_job(_zip_bytes, archive_folder(hass), names)
        await mark_downloaded(hass, entry_id, names)
        hass.async_create_task(runtime.account.async_request_refresh())
        headers = {
            "Content-Disposition": 'attachment; filename="Frank-facturen.zip"',
            "Cache-Control": "private, no-store",
        }
        if result["failed"]:
            headers["X-Frank-Failed"] = str(len(result["failed"]))
        return web.Response(body=body, content_type="application/zip", headers=headers)


WWW_DIR = "frank_energie_insights"
LOCAL_CARD_URL = f"/local/{WWW_DIR}/frank-invoices-card.js"


def _install_card(www: str, card: Path) -> bool:
    """Copy the card to <config>/www/frank_energie_insights (only when it differs). Returns True when written."""
    target = Path(www) / WWW_DIR / card.name
    new = card.read_bytes()
    if target.is_file() and target.read_bytes() == new:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(new)
    return True


async def async_setup_invoices(hass: HomeAssistant) -> None:
    """Register the views and the card file (once).

    The card is served from two places. ``/local/frank_energie_insights/...`` (a copy in <config>/www) exists from the first
    second after a restart, so a dashboard opened while Home Assistant is still starting finds it; the integration's own
    path only exists once the integration has loaded, which can be half a minute later. Use the ``/local`` URL as the
    dashboard resource.
    """
    hass.http.register_view(InvoiceView())
    hass.http.register_view(InvoicesZipView())
    card = Path(__file__).parent / "www" / "frank-invoices-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), False)])
    try:
        if await hass.async_add_executor_job(_install_card, hass.config.path("www"), card):
            _LOGGER.info("Installed the invoices card in %s", LOCAL_CARD_URL)
    except OSError as err:
        _LOGGER.warning("Could not copy the invoices card to the www folder: %s", err)
