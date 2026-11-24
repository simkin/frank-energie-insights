"""Sensor descriptions for the account coordinator (invoices, volumes, contract, solar)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfVolume

from .account import AccountData
from .models import Invoice
from .sensor import InsightsSensorDescription

EUR = "EUR"
KWH = UnitOfEnergy.KILO_WATT_HOUR
M3 = UnitOfVolume.CUBIC_METERS
PRICE_UNITS = {"electricity": "EUR/kWh", "feed_in": "EUR/kWh", "gas": "EUR/m³"}
VOLUME_UNITS = {"electricity": KWH, "feed_in": KWH, "gas": M3}


def _invoice_attrs(get) -> Any:  # noqa: ANN001
    def attrs(data: AccountData) -> dict[str, Any]:
        inv: Invoice | None = get(data)
        if inv is None:
            return {}
        return {"invoice_date": inv.date, "period": inv.description, "start_date": inv.start_date}

    return attrs


def _money(key: str, fn, *, attrs=None, avail=None) -> InsightsSensorDescription:  # noqa: ANN001
    return InsightsSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=EUR,
        suggested_display_precision=2,
        value_fn=fn,
        attrs_fn=attrs,
        available_fn=avail or (lambda data: fn(data) is not None),
    )


def _contract_attrs(data: AccountData) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for c in data.account.connections:
        out[(c.segment or c.connection_id or "connection").lower()] = {
            "product": c.product_name,
            "type": c.contract_type,
            "status": c.contract_status or c.status,
            "start_date": c.start_date,
            "end_date": c.end_date,
        }
    return out


def _contract_product(data: AccountData) -> str | None:
    for c in data.account.connections:
        if c.segment == "ELECTRICITY" and c.product_name:
            return c.product_name
    return next((c.product_name for c in data.account.connections if c.product_name), None)


def _build() -> tuple[InsightsSensorDescription, ...]:
    d: list[InsightsSensorDescription] = [
        _money(
            "invoice_current",
            lambda x: x.invoices.current.total if x.invoices.current else None,
            attrs=_invoice_attrs(lambda x: x.invoices.current),
        ),
        _money(
            "invoice_previous",
            lambda x: x.invoices.previous.total if x.invoices.previous else None,
            attrs=_invoice_attrs(lambda x: x.invoices.previous),
        ),
        _money(
            "invoice_upcoming",
            lambda x: x.invoices.upcoming.total if x.invoices.upcoming else None,
            attrs=_invoice_attrs(lambda x: x.invoices.upcoming),
        ),
        _money("advance_payment", lambda x: x.account.advance_payment),
        InsightsSensorDescription(
            key="contract",
            translation_key="contract",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=_contract_product,
            attrs_fn=_contract_attrs,
            available_fn=lambda x: _contract_product(x) is not None,
        ),
        InsightsSensorDescription(
            key="price_interval",
            translation_key="price_interval",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda x: x.resolution.active,
            attrs_fn=lambda x: {
                "available": x.resolution.available,
                "change_possible": x.resolution.change_possible,
                "upcoming_change": x.resolution.upcoming,
                "upcoming_effective": x.resolution.upcoming_effective,
            },
            available_fn=lambda x: x.resolution.active is not None,
        ),
        _money("feed_in_month_result", lambda x: x.feed_in.result),
        _money("feed_in_month_bonus", lambda x: x.feed_in.bonus),
        _money("feed_in_month_savings", lambda x: x.feed_in.savings),
        InsightsSensorDescription(
            key="feed_in_month_injected",
            translation_key="feed_in_month_injected",
            device_class=SensorDeviceClass.ENERGY,
            native_unit_of_measurement=KWH,
            suggested_display_precision=1,
            value_fn=lambda x: x.feed_in.injected,
            attrs_fn=lambda x: {
                "period_start": x.feed_in.period_start,
                "period_end": x.feed_in.period_end,
                "generated": x.feed_in.generated,
                "generated_estimate": x.feed_in.generated_estimate,
                "days": [
                    {"date": s.date, "result": s.result, "bonus": s.bonus, "status": s.status}
                    for s in x.feed_in.sessions
                ],
            },
            available_fn=lambda x: x.feed_in.injected is not None,
        ),
        _money("pv_total_result", lambda x: x.pv_summary.total_result),
        InsightsSensorDescription(
            key="pv_status",
            translation_key="pv_status",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda x: x.pv_summary.operational_status,
            attrs_fn=lambda x: {
                "steering_status": x.pv_summary.steering_status,
                "first_session": x.pv_summary.first_session_date,
                "last_session": x.pv_summary.last_session_date,
                "brand": x.pv_systems[0].brand if x.pv_systems else None,
            },
            available_fn=lambda x: x.pv_summary.operational_status is not None,
        ),
    ]
    for key in ("electricity", "gas", "feed_in"):
        d.append(
            InsightsSensorDescription(
                key=f"{key}_invoicing_volume",
                translation_key=f"{key}_invoicing_volume",
                device_class=SensorDeviceClass.ENERGY if key != "gas" else SensorDeviceClass.GAS,
                native_unit_of_measurement=VOLUME_UNITS[key],
                state_class=None,
                value_fn=lambda x, k=key: (v.invoicing_volume if (v := x.volumes.categories.get(k)) else None),
                attrs_fn=lambda x, k=key: (
                    {
                        "grid_operator_volume": v.grid_operator_volume,
                        "max_deviation_range": v.max_deviation_range,
                        "min_volume": v.min_volume,
                        "can_be_updated_from": x.volumes.can_be_updated_from,
                    }
                    if (v := x.volumes.categories.get(k))
                    else {}
                ),
                available_fn=lambda x, k=key: (
                    (v := x.volumes.categories.get(k)) is not None and v.invoicing_volume is not None
                ),
            )
        )
        d.append(
            InsightsSensorDescription(
                key=f"{key}_average_price_yesterday",
                translation_key=f"{key}_average_price_yesterday",
                native_unit_of_measurement=PRICE_UNITS[key],
                suggested_display_precision=4,
                state_class=SensorStateClass.MEASUREMENT,
                value_fn=lambda x, k=key: x.average_prices.all_in.get(k),
                attrs_fn=lambda x, k=key: {"average_market_price": x.average_prices.market.get(k)},
                available_fn=lambda x, k=key: x.average_prices.all_in.get(k) is not None,
            )
        )
    return tuple(d)


ACCOUNT_SENSORS = _build()
