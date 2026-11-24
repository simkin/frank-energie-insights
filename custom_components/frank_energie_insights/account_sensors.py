"""Sensor descriptions for the account coordinator (invoices, volumes, contract, solar)."""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfVolume

from .account import AccountData
from .models import FEATURES, Invoice, invoice_filename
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


FEATURE_DEVICE = {"trading": "battery", "hvac": "hvac", "feed_in": "pv"}
NL_CONGESTION = {"consented": "Toestemming gegeven", "not_consented": "Geen toestemming", "not_eligible": "Niet beschikbaar"}
NL_FEATURE = {"active": "Actief", "available": "Beschikbaar", "not_available": "Niet beschikbaar"}
NL_METER = {"SLM": "Slimme meter", "DUMB": "Gewone meter"}
NL_ERE = {"NOT_STARTED": "Niet gestart", "ACTIVE": "Actief", "PENDING": "In behandeling", "FAILED": "Mislukt"}
NL_WRITE = {"billing": "facturering", "smart": "slimme apparaten", "messages": "berichten", "account": "account"}


def nl_label(mapping: dict[str, str], value: str | None) -> str | None:
    """Dutch label for a raw value; unknown values are shown as they are (never hidden)."""
    return None if value is None else mapping.get(value, value)


def nl_write(value: str | None) -> str | None:
    if value is None:
        return None
    if value == "off":
        return "Uit"
    return ", ".join(NL_WRITE.get(part.strip(), part.strip()) for part in value.split(","))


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


def _elec(data: AccountData):  # noqa: ANN202
    return next((c for c in data.account.connections if c.segment == "ELECTRICITY"), None) or (
        data.account.connections[0] if data.account.connections else None
    )


def _contract_start(data: AccountData) -> date | None:
    c = _elec(data)
    raw = c.start_date if c else None
    try:
        return date.fromisoformat(raw[:10]) if raw else None
    except ValueError:
        return None


def _text(key: str, fn, *, attrs=None, category=EntityCategory.DIAGNOSTIC):  # noqa: ANN001, ANN202
    return InsightsSensorDescription(
        key=key,
        translation_key=key,
        entity_category=category,
        value_fn=fn,
        attrs_fn=attrs,
        available_fn=lambda data: fn(data) is not None,
    )


def _enum(key: str, options: list[str], fn, *, attrs=None):  # noqa: ANN001, ANN202
    return InsightsSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.ENUM,
        options=options,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=fn,
        attrs_fn=attrs,
        available_fn=lambda data: fn(data) is not None,
    )


def _count(key: str, fn, *, attrs=None, category=EntityCategory.DIAGNOSTIC):  # noqa: ANN001, ANN202
    return InsightsSensorDescription(
        key=key,
        translation_key=key,
        entity_category=category,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=fn,
        attrs_fn=attrs,
        available_fn=lambda data: fn(data) is not None,
    )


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
    d += [
        InsightsSensorDescription(
            key="contract_start",
            translation_key="contract_start",
            device_class=SensorDeviceClass.DATE,
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=_contract_start,
            available_fn=lambda x: _contract_start(x) is not None,
        ),
        _text("grid_operator", lambda x: (c.grid_operator if (c := _elec(x)) else None)),
        _text(
            "meter_type",
            lambda x: (c.meter_type if (c := _elec(x)) else None),
            attrs=lambda x: {"label_nl": nl_label(NL_METER, c.meter_type if (c := _elec(x)) else None)},
        ),
        InsightsSensorDescription(
            key="estimated_feed_in",
            translation_key="estimated_feed_in",
            device_class=SensorDeviceClass.ENERGY,
            native_unit_of_measurement=KWH,
            suggested_display_precision=0,
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda x: (c.estimated_feed_in if (c := _elec(x)) else None),
            available_fn=lambda x: (c := _elec(x)) is not None and c.estimated_feed_in is not None,
        ),
        _count(
            "unread_messages",
            lambda x: x.inbox.unread,
            attrs=lambda x: {
                "total": x.inbox.total,
                "messages": [
                    {"id": mm.id, "title": mm.title, "body": mm.body, "status": mm.status, "created": mm.created}
                    for mm in x.inbox.messages
                ],
            },
            category=None,
        ),
        _text(
            "service_notice",
            lambda x: (x.inbox.notice_title or "none") if x.inbox.notice_active is not None else None,
            attrs=lambda x: {
                "active": x.inbox.notice_active,
                "message": x.inbox.notice_message,
                "label_nl": (x.inbox.notice_title or "Geen melding") if x.inbox.notice_active is not None else None,
            },
        ),
        _count("trees", lambda x: x.certificates.trees),
        _text(
            "ere_status",
            lambda x: x.certificates.ere_status,
            attrs=lambda x: {
                "activated": x.certificates.ere_activated,
                "lifetime_realized_eur": x.certificates.ere_lifetime_eur,
                "label_nl": nl_label(NL_ERE, x.certificates.ere_status),
            },
        ),
        _count(
            "login_devices",
            lambda x: len(x.login_devices),
            attrs=lambda x: {
                "devices": [
                    {"name": v.name, "platform": v.platform, "app": v.app_version,
                     "last_active": v.last_active, "this_device": v.current}
                    for v in x.login_devices
                ]
            },
        ),
        _count(
            "meter_exports",
            lambda x: len(x.meter_exports),
            attrs=lambda x: {
                "exports": [
                    {"id": e.id, "segment": e.segment, "period": e.period,
                     "status": e.status, "created": e.created}
                    for e in x.meter_exports
                ]
            },
        ),
        _count(
            "invoice_count",
            lambda x: len(x.invoices.all) or None,
            attrs=lambda x: {
                "entry_id": x.entry_id,
                "current_id": x.invoices.current.id if x.invoices.current else None,
                "previous_id": x.invoices.previous.id if x.invoices.previous else None,
                "upcoming_id": x.invoices.upcoming.id if x.invoices.upcoming else None,
                "invoices": [
                    {"id": i.id, "date": i.date, "period": i.description,
                     "start_date": i.start_date, "total": i.total,
                     "cached": invoice_filename(i) in x.cached,
                     "downloaded": invoice_filename(i) in x.downloaded}
                    for i in x.invoices.all
                ]
            },
        ),
    ]
    d.append(
        _text(
            "write_access",
            lambda x: x.write_access,
            attrs=lambda x: {
                "hint": "Change under Settings > Devices & services > Frank Energie Insights > Configure",
                "label_nl": nl_write(x.write_access),
            },
        )
    )
    for fname in FEATURES:
        d.append(
            _enum(
                f"smart_{fname}",
                ["active", "available", "not_available"],
                lambda x, n=fname: (f.state if (f := x.features.get(n)) else None),
                attrs=lambda x, n=fname: (
                    {
                        "activated": f.activated,
                        "available_in_country": f.available_in_country,
                        "available_on_site": f.available_on_site,
                        "label_nl": nl_label(NL_FEATURE, f.state),
                        "supported_brands": [b["brand"] for b in x.brands.get(FEATURE_DEVICE.get(n, ""), [])],
                        "connect_requests": x.connect_requests.get(FEATURE_DEVICE.get(n, ""), []),
                    }
                    if (f := x.features.get(n))
                    else {}
                ),
            )
        )
    d += [
        _count(
            "friends_active",
            lambda x: x.rewards.friends,
            attrs=lambda x: {
                "connections": x.rewards.connections,
                "accepted_rewards": x.rewards.accepted,
                "upcoming_rewards": x.rewards.upcoming,
            },
            category=None,
        ),
        _enum(
            "grid_congestion_consent",
            ["consented", "not_consented", "not_eligible"],
            lambda x: x.congestion,
            attrs=lambda x: {"label_nl": nl_label(NL_CONGESTION, x.congestion)},
        ),
        InsightsSensorDescription(
            key="pv_capacity",
            translation_key="pv_capacity",
            native_unit_of_measurement="kWp",
            suggested_display_precision=2,
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda x: round(sum(g.capacity_kwp or 0 for g in x.panels), 3) if x.panels else None,
            attrs_fn=lambda x: {
                "groups": [
                    {"position": g.position, "azimuth": g.azimuth, "tilt": g.tilt, "capacity_kwp": g.capacity_kwp,
                     "annual_kwh": g.annual_kwh, "panels": g.panel_count}
                    for g in x.panels
                ]
            },
            available_fn=lambda x: bool(x.panels),
        ),
        InsightsSensorDescription(
            key="pv_annual_estimate",
            translation_key="pv_annual_estimate",
            device_class=SensorDeviceClass.ENERGY,
            native_unit_of_measurement=KWH,
            suggested_display_precision=0,
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda x: round(sum(g.annual_kwh or 0 for g in x.panels), 1) if x.panels else None,
            available_fn=lambda x: bool(x.panels),
        ),
        _money(
            "feed_in_yesterday_result",
            lambda x: x.feed_in_day.result,
            attrs=lambda x: {
                "date": x.feed_in_day.date,
                "status": x.feed_in_day.status,
                "price_type": x.feed_in_day.price_type,
                "generated": x.feed_in_day.generated,
                "injected": x.feed_in_day.injected,
                "savings": x.feed_in_day.savings,
                "bonus": x.feed_in_day.bonus,
                "intervals": x.feed_in_day.intervals,
            },
        ),
        _count(
            "frank_links",
            lambda x: len(x.links) or None,
            attrs=lambda x: {"links": x.links},
        ),
        _count(
            "volume_updates",
            lambda x: len(x.volume_history),
            attrs=lambda x: {"history": x.volume_history},
        ),
    ]
    for key in ("electricity", "gas", "feed_in"):
        d.append(
            InsightsSensorDescription(
                key=f"{key}_invoicing_volume",
                translation_key=f"{key}_invoicing_volume",
                device_class=SensorDeviceClass.ENERGY if key != "gas" else SensorDeviceClass.GAS,
                native_unit_of_measurement=VOLUME_UNITS[key],
                suggested_display_precision=0,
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
                attrs_fn=lambda x, k=key: {
                    "average_market_price": x.average_prices.market.get(k),
                    "average_market_price_plus": x.average_prices.market_plus.get(k),
                    "hours": x.average_prices.hourly.get(k, []),
                },
                available_fn=lambda x, k=key: x.average_prices.all_in.get(k) is not None,
            )
        )
    return tuple(d)


ACCOUNT_SENSORS = _build()
