"""Services: everything the app can do that is not a sensor (changes and one-off lookups)."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from python_frank_energie.exceptions import FrankEnergieException

from .const import DOMAIN
from .device_control import ControlError, build_battery_settings, build_charge_settings, build_hvac_settings, build_volume_input, parse_battery_settings
from .operations import OperationError, operation_names, prepare

_LOGGER = logging.getLogger(__name__)

ATTR_ENTRY = "config_entry_id"
ENTRY = {vol.Optional(ATTR_ENTRY): str}


def _runtime(hass: HomeAssistant, call: ServiceCall):  # noqa: ANN202
    """The runtime of the addressed entry (or the only loaded one)."""
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if getattr(e, "runtime_data", None) is not None
    ]
    wanted = call.data.get(ATTR_ENTRY)
    if wanted:
        entries = [e for e in entries if e.entry_id == wanted]
    if not entries:
        raise ServiceValidationError("No loaded Frank Energie Insights entry found")
    if len(entries) > 1:
        raise ServiceValidationError("Several entries: pass config_entry_id")
    return entries[0].runtime_data


async def _run(runtime, name: str, variables: dict[str, Any] | None, *, mutation_ok: bool) -> Any:  # noqa: ANN001
    """Validate and run one operation; return its data."""
    try:
        op, document, variables = prepare(
            name,
            variables,
            site_reference=runtime.insights.site_reference,
            allow_mutation=mutation_ok,
            options=runtime.insights.config_entry.options,
        )
    except OperationError as err:
        raise ServiceValidationError(str(err)) from err
    try:
        return await runtime.insights.client._gql(op, document, variables)  # noqa: SLF001
    except FrankEnergieException as err:
        raise HomeAssistantError(f"Frank Energie refused {name}: {err}") from err


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register the services (once per Home Assistant run)."""
    # The operations file is read once, in the executor: no file I/O in the event loop.
    names = await hass.async_add_executor_job(operation_names)

    async def call_operation(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        name = call.data["operation"]
        data = await _run(
            runtime, name, call.data.get("variables"), mutation_ok=bool(call.data.get("confirm"))
        )
        await runtime.account.async_request_refresh()
        return {"data": data}

    async def get_invoice_pdf_url(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        data = await _run(runtime, "InvoicePdfUrl", {"invoiceId": call.data["invoice_id"]}, mutation_ok=False)
        return {"data": data.get("invoicePdfUrl")}

    async def set_price_resolution(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        conn = next(
            (
                c
                for c in runtime.account.data.account.connections
                if c.segment == "ELECTRICITY" and c.connection_id
            ),
            None,
        )
        if conn is None:
            raise ServiceValidationError("No electricity connection found")
        data = await _run(
            runtime,
            "ContractPriceResolutionRequestChange",
            {"connectionId": conn.connection_id, "resolution": call.data["resolution"]},
            mutation_ok=True,
        )
        await runtime.account.async_request_refresh()
        return {"data": data.get("contractPriceResolutionRequestChange")}

    async def mark_messages_read(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        data = await _run(runtime, "InboxMarkMessagesAsRead", {"ids": call.data["ids"]}, mutation_ok=True)
        await runtime.account.async_request_refresh()
        return {"data": data.get("inboxMarkMessagesAsRead")}

    async def create_meter_export(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        variables = {"EAN": call.data["ean"], "period": call.data["period"]}
        if call.data.get("format"):
            variables["format"] = call.data["format"]
        data = await _run(runtime, "CreateMeterReadingsExport", variables, mutation_ok=True)
        await runtime.account.async_request_refresh()
        return {"data": data.get("createMeterReadingsExport")}

    async def delete_meter_export(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        data = await _run(runtime, "DeleteMeterReadingsExport", {"id": call.data["id"]}, mutation_ok=True)
        await runtime.account.async_request_refresh()
        return {"data": data}

    async def get_meter_export_url(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        data = await _run(
            runtime, "GetMeterReadingsExportPresignedUrl", {"id": call.data["id"]}, mutation_ok=True
        )
        return {"data": data.get("getMeterReadingsExportPresignedUrl")}

    async def set_power_peak_limit(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        data = await _run(
            runtime,
            "SmartHomeUpdateSettings",
            {"powerPeakLimit": float(call.data["limit"])},
            mutation_ok=True,
        )
        return {"data": data.get("smartHomeUpdateSettings")}

    async def save_invoices_service(call: ServiceCall) -> dict[str, Any]:
        from .invoices import save_invoices

        runtime = _runtime(hass, call)
        try:
            result = await save_invoices(
                hass, runtime.insights.client, runtime.account.data.invoices.all,
                call.data.get("invoice_id"), bool(call.data.get("force"))
            )
            await runtime.account.async_request_refresh()
            return result
        except HomeAssistantError:
            raise

    async def import_statistics_service(call: ServiceCall) -> dict[str, Any]:
        from .stats_import import async_run

        runtime = _runtime(hass, call)
        try:
            return await async_run(
                hass, runtime, days=call.data.get("days"), full=bool(call.data.get("full"))
            )
        except FrankEnergieException as err:
            raise HomeAssistantError(f"Statistics import failed: {err}") from err

    def _device(runtime, kind: str, device_id: str | None):  # noqa: ANN001, ANN202
        bundles = [b for b in (runtime.devices.data.bundles if runtime.devices.data else []) if b.kind == kind]
        if device_id:
            bundles = [b for b in bundles if b.id == device_id]
        if not bundles:
            raise ServiceValidationError(f"No {kind} device found on this account")
        if len(bundles) > 1:
            raise ServiceValidationError(f"Several {kind} devices: pass device_id")
        return bundles[0]

    async def update_battery_settings(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        device = _device(runtime, "battery", call.data.get("device_id"))
        try:
            current = parse_battery_settings(await runtime.insights.client.battery_settings(device.id))
            settings = build_battery_settings(
                current,
                call.data.get("battery_mode"),
                call.data.get("self_consumption_threshold_price"),
                call.data.get("imbalance_trading_strategy"),
            )
        except ControlError as err:
            raise ServiceValidationError(str(err)) from err
        except FrankEnergieException as err:
            raise HomeAssistantError(f"Could not read the battery settings: {err}") from err
        data = await _run(
            runtime, "SmartBatteryUpdateSettings", {"deviceId": device.id, "settings": settings}, mutation_ok=True
        )
        await runtime.devices.async_request_refresh()
        return {"sent": settings, "data": data.get("smartBatteryUpdateSettings")}

    async def update_hvac_temperatures(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        device = _device(runtime, "hvac", call.data.get("device_id"))
        cur = (device.device.get("settings") or {}) if isinstance(device.device, dict) else {}
        try:
            settings = build_hvac_settings(
                cur.get("temperatureLowerBound"), cur.get("temperatureUpperBound"),
                call.data.get("lower"), call.data.get("upper"), call.data.get("mode"),
            )
        except ControlError as err:
            raise ServiceValidationError(str(err)) from err
        data = await _run(
            runtime, "SmartHvacUpdateSettings", {"deviceId": device.id, "settings": settings}, mutation_ok=True
        )
        await runtime.devices.async_request_refresh()
        return {"sent": settings, "data": data.get("smartHvacUpdateSettings")}

    async def update_charge_settings(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        kind = call.data["target"]
        device = _device(runtime, kind, call.data.get("device_id"))
        current = (device.device.get("chargeSettings") or {}) if isinstance(device.device, dict) else {}
        try:
            payload = build_charge_settings(
                current,
                "chargerId" if kind == "charger" else "vehicleId",
                smart=call.data.get("smart_charging"),
                solar=call.data.get("solar_charging"),
                min_limit=call.data.get("min_charge_limit"),
                max_limit=call.data.get("max_charge_limit"),
                deadline=call.data.get("deadline"),
            )
        except ControlError as err:
            raise ServiceValidationError(str(err)) from err
        op = "EnodeUpdateChargerChargeSettings" if kind == "charger" else "EnodeUpdateVehicleChargeSettings"
        data = await _run(runtime, op, {"input": payload}, mutation_ok=True)
        await runtime.devices.async_request_refresh()
        return {"sent": payload, "data": data}

    async def set_smart_charging(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        op = "EnodeEnableSmartCharging" if call.data["enabled"] else "EnodeDisableSmartCharging"
        data = await _run(runtime, op, {}, mutation_ok=True)
        await runtime.devices.async_request_refresh()
        return {"data": data}

    async def update_invoicing_volumes(call: ServiceCall) -> dict[str, Any]:
        runtime = _runtime(hass, call)
        volumes = runtime.account.data.volumes
        current = {
            k: {"volume": v.invoicing_volume, "min": v.min_volume, "grid": v.grid_operator_volume, "deviation": v.max_deviation_range}
            for k, v in volumes.categories.items()
        }
        try:
            payload = build_volume_input(
                runtime.insights.site_reference, current,
                call.data.get("electricity"), call.data.get("gas"), call.data.get("feed_in"),
            )
        except ControlError as err:
            raise ServiceValidationError(str(err)) from err
        data = await _run(runtime, "InvoicingVolumeRequestUpdate", {"input": payload}, mutation_ok=True)
        await runtime.account.async_request_refresh()
        return {"sent": payload, "data": data.get("invoicingVolumeRequestUpdate")}

    reg = hass.services.async_register
    resp = SupportsResponse.ONLY
    reg(
        DOMAIN,
        "call_operation",
        call_operation,
        vol.Schema(
            {
                vol.Required("operation"): vol.In(names),
                vol.Optional("variables", default={}): dict,
                vol.Optional("confirm", default=False): bool,
                **ENTRY,
            }
        ),
        supports_response=resp,
    )
    reg(DOMAIN, "get_invoice_pdf_url", get_invoice_pdf_url,
        vol.Schema({vol.Required("invoice_id"): str, **ENTRY}), supports_response=resp)
    reg(DOMAIN, "set_price_resolution", set_price_resolution,
        vol.Schema({vol.Required("resolution"): vol.In(["PT15M", "PT60M"]), **ENTRY}), supports_response=resp)
    reg(DOMAIN, "mark_messages_read", mark_messages_read,
        vol.Schema({vol.Required("ids"): [str], **ENTRY}), supports_response=resp)
    reg(DOMAIN, "create_meter_export", create_meter_export,
        vol.Schema({vol.Required("ean"): str, vol.Required("period"): str, vol.Optional("format"): str, **ENTRY}),
        supports_response=resp)
    reg(DOMAIN, "delete_meter_export", delete_meter_export,
        vol.Schema({vol.Required("id"): str, **ENTRY}), supports_response=resp)
    reg(DOMAIN, "get_meter_export_url", get_meter_export_url,
        vol.Schema({vol.Required("id"): str, **ENTRY}), supports_response=resp)
    reg(DOMAIN, "set_power_peak_limit", set_power_peak_limit,
        vol.Schema({vol.Required("limit"): vol.Coerce(float), **ENTRY}), supports_response=resp)
    reg(DOMAIN, "save_invoices", save_invoices_service,
        vol.Schema({vol.Optional("invoice_id"): str, vol.Optional("force", default=False): bool, **ENTRY}),
        supports_response=resp)
    reg(DOMAIN, "import_statistics", import_statistics_service,
        vol.Schema({vol.Optional("days"): vol.All(vol.Coerce(int), vol.Range(min=1, max=365)),
                    vol.Optional("full", default=False): bool, **ENTRY}),
        supports_response=resp)
    num = vol.All(vol.Coerce(float))
    reg(DOMAIN, "update_battery_settings", update_battery_settings,
        vol.Schema({vol.Optional("device_id"): str, vol.Optional("battery_mode"): str,
                    vol.Optional("self_consumption_threshold_price"): num,
                    vol.Optional("imbalance_trading_strategy"): str, **ENTRY}), supports_response=resp)
    reg(DOMAIN, "update_hvac_temperatures", update_hvac_temperatures,
        vol.Schema({vol.Optional("device_id"): str, vol.Optional("lower"): num, vol.Optional("upper"): num,
                    vol.Optional("mode"): str, **ENTRY}),
        supports_response=resp)
    reg(DOMAIN, "update_invoicing_volumes", update_invoicing_volumes,
        vol.Schema({vol.Optional("electricity"): num, vol.Optional("gas"): num, vol.Optional("feed_in"): num, **ENTRY}),
        supports_response=resp)
    reg(DOMAIN, "update_charge_settings", update_charge_settings,
        vol.Schema({vol.Required("target"): vol.In(["charger", "vehicle"]), vol.Optional("device_id"): str,
                    vol.Optional("smart_charging"): bool, vol.Optional("solar_charging"): bool,
                    vol.Optional("min_charge_limit"): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
                    vol.Optional("max_charge_limit"): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
                    vol.Optional("deadline"): str, **ENTRY}), supports_response=resp)
    reg(DOMAIN, "set_smart_charging", set_smart_charging,
        vol.Schema({vol.Required("enabled"): bool, **ENTRY}), supports_response=resp)
