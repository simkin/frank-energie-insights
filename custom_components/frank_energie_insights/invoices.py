"""View and download invoices inside Home Assistant.

* An authenticated HTTP view serves an invoice PDF (it fetches a fresh short-lived link from Frank and
  returns the file itself, so the link never has to be shared). The browser reaches it with a signed path.
* The ``save_invoices`` service stores PDFs in ``<config>/frank_invoices`` for archiving.
* ``frank-invoices-card.js`` is the Lovelace card that lists invoices like the app does.
"""

from __future__ import annotations

import logging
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
CARD_URL = f"/{DOMAIN}_static/frank-invoices-card.js"
MAX_PDF_BYTES = 10 * 1024 * 1024


def _entry_runtime(hass: HomeAssistant, entry_id: str):  # noqa: ANN202
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or getattr(entry, "runtime_data", None) is None:
        return None
    return entry.runtime_data


def find_invoice(runtime: Any, invoice_id: str) -> Invoice | None:
    """An invoice that is in the account's own list (nothing else can be fetched)."""
    data = runtime.account.data
    return next((i for i in (data.invoices.all if data else []) if i.id == invoice_id), None)


async def fetch_pdf(hass: HomeAssistant, runtime: Any, invoice: Invoice) -> bytes:
    """Download an invoice PDF from Frank (fresh short-lived link, fetched server-side)."""
    try:
        info = await runtime.insights.client.invoice_pdf_url(invoice.id)
    except Exception as err:  # noqa: BLE001 - library raises several exception types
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
        try:
            body = await fetch_pdf(hass, runtime, invoice)
        except HomeAssistantError as err:
            return web.Response(status=HTTPStatus.BAD_GATEWAY, text=str(err))
        disposition = "attachment" if request.query.get("download") else "inline"
        return web.Response(
            body=body,
            content_type="application/pdf",
            headers={
                "Content-Disposition": f'{disposition}; filename="{invoice_filename(invoice)}"',
                "Cache-Control": "private, no-store",
            },
        )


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


async def save_invoices(
    hass: HomeAssistant, runtime: Any, invoice_id: str | None = None
) -> dict[str, Any]:
    """Archive invoice PDFs in <config>/frank_invoices; files that already exist are skipped."""
    data = runtime.account.data
    invoices = [i for i in (data.invoices.all if data else []) if invoice_id in (None, i.id)]
    if invoice_id and not invoices:
        raise HomeAssistantError("Unknown invoice id")
    folder = hass.config.path("frank_invoices")
    existing = await hass.async_add_executor_job(
        lambda: {p.name for p in Path(folder).glob("*.pdf")} if Path(folder).exists() else set()
    )
    wanted = [i for i in invoices if invoice_filename(i) not in existing]
    files: dict[str, bytes] = {}
    failed: list[str] = []
    for inv in wanted:
        try:
            files[invoice_filename(inv)] = await fetch_pdf(hass, runtime, inv)
        except HomeAssistantError as err:
            _LOGGER.warning("Invoice %s not saved: %s", invoice_filename(inv), err)
            failed.append(invoice_filename(inv))
    written = await hass.async_add_executor_job(_write_new, folder, files)
    return {
        "folder": folder,
        "saved": sorted(written),
        "already_there": len(invoices) - len(wanted),
        "failed": failed,
    }


async def async_setup_invoices(hass: HomeAssistant) -> None:
    """Register the view and the card file (once)."""
    hass.http.register_view(InvoiceView())
    card = Path(__file__).parent / "www" / "frank-invoices-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), False)])
