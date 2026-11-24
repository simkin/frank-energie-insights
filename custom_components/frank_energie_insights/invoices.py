"""View and download invoices inside Home Assistant.

* A downloaded invoice is kept in ``<config>/frank_invoices``; the card then only offers to read it.
* An authenticated HTTP view serves an invoice PDF (from the archive when it is there, otherwise fetched fresh from
  Frank server-side). The browser reaches it with a signed path. ``?download=1`` also archives the file.
* A second view returns all invoices as one zip.
* ``frank-invoices-card.js`` is the Lovelace card that lists invoices like the app does.
"""

from __future__ import annotations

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

from .const import DOMAIN
from .models import Invoice, invoice_filename

_LOGGER = logging.getLogger(__name__)

VIEW_URL = f"/api/{DOMAIN}/invoice/{{entry_id}}/{{invoice_id}}"
ZIP_URL = f"/api/{DOMAIN}/invoices_zip/{{entry_id}}"
CARD_URL = f"/{DOMAIN}_static/frank-invoices-card.js"
ARCHIVE_DIR = "frank_invoices"
MAX_PDF_BYTES = 10 * 1024 * 1024


def archive_folder(hass: HomeAssistant) -> str:
    return hass.config.path(ARCHIVE_DIR)


def _list_names(folder: str) -> set[str]:
    path = Path(folder)
    return {p.name for p in path.glob("*.pdf")} if path.exists() else set()


async def archived_names(hass: HomeAssistant) -> set[str]:
    """File names that are already in the archive."""
    return await hass.async_add_executor_job(_list_names, archive_folder(hass))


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


def _write_new(folder: str, files: dict[str, bytes]) -> list[str]:
    """Write files that do not exist yet; returns the names that were written."""
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    written = []
    for name, body in files.items():
        target = path / name
        if not target.exists():
            target.write_bytes(body)
            written.append(name)
    return written


def _read(folder: str, name: str) -> bytes | None:
    target = Path(folder) / name
    return target.read_bytes() if target.is_file() else None


async def get_pdf(hass: HomeAssistant, client: Any, invoice: Invoice, *, archive: bool) -> bytes:
    """The PDF from the archive, else from Frank; optionally stored in the archive."""
    name = invoice_filename(invoice)
    local = await hass.async_add_executor_job(_read, archive_folder(hass), name)
    if local is not None:
        return local
    body = await fetch_pdf(hass, client, invoice)
    if archive:
        await hass.async_add_executor_job(_write_new, archive_folder(hass), {name: body})
    return body


async def save_invoices(
    hass: HomeAssistant, client: Any, invoices: list[Invoice], invoice_id: str | None = None
) -> dict[str, Any]:
    """Archive invoice PDFs; files that already exist are skipped."""
    chosen = [i for i in invoices if invoice_id in (None, i.id)]
    if invoice_id and not chosen:
        raise HomeAssistantError("Unknown invoice id")
    existing = await archived_names(hass)
    wanted = [i for i in chosen if invoice_filename(i) not in existing]
    files: dict[str, bytes] = {}
    failed: list[str] = []
    for inv in wanted:
        try:
            files[invoice_filename(inv)] = await fetch_pdf(hass, client, inv)
        except HomeAssistantError as err:
            _LOGGER.warning("Invoice %s not saved: %s", invoice_filename(inv), err)
            failed.append(invoice_filename(inv))
    written = await hass.async_add_executor_job(_write_new, archive_folder(hass), files)
    return {
        "folder": archive_folder(hass),
        "saved": sorted(written),
        "already_there": len(chosen) - len(wanted),
        "failed": failed,
    }


def _zip_files(folder: str, names: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in names:
            body = _read(folder, name)
            if body is not None:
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
            body = await get_pdf(hass, runtime.insights.client, invoice, archive=download)
        except HomeAssistantError as err:
            return web.Response(status=HTTPStatus.BAD_GATEWAY, text=str(err))
        if download:
            # The card shows "read" instead of "download" once the file is in the archive.
            hass.async_create_task(runtime.account.async_request_refresh())
        return web.Response(
            body=body,
            content_type="application/pdf",
            headers={
                "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{invoice_filename(invoice)}"',
                "Cache-Control": "private, no-store",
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
        body = await hass.async_add_executor_job(_zip_files, archive_folder(hass), names)
        hass.async_create_task(runtime.account.async_request_refresh())
        headers = {
            "Content-Disposition": 'attachment; filename="Frank-facturen.zip"',
            "Cache-Control": "private, no-store",
        }
        if result["failed"]:
            headers["X-Frank-Failed"] = str(len(result["failed"]))
        return web.Response(body=body, content_type="application/zip", headers=headers)


async def async_setup_invoices(hass: HomeAssistant) -> None:
    """Register the views and the card file (once)."""
    hass.http.register_view(InvoiceView())
    hass.http.register_view(InvoicesZipView())
    card = Path(__file__).parent / "www" / "frank-invoices-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), False)])
