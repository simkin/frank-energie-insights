"""Price sensors. They read the cached slots and re-evaluate at every quarter hour."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .models import (
    PricePoint,
    cheapest_window,
    price_levels,
    day_slots,
    parse_tariff_components,
    price_after,
    price_at,
)
from .prices import PriceData
from .sensor import InsightsSensorDescription

UNITS = {"electricity": "EUR/kWh", "gas": "EUR/m³"}


def _now() -> datetime:
    return dt_util.utcnow()


def _today(data: PriceData, key: str) -> list[PricePoint]:
    start = dt_util.start_of_local_day()
    return day_slots(data.prices.slots(key), start, start + timedelta(days=1))


def _tomorrow(data: PriceData, key: str) -> list[PricePoint]:
    start = dt_util.start_of_local_day() + timedelta(days=1)
    return day_slots(data.prices.slots(key), start, start + timedelta(days=1))


def _round(v: float | None) -> float | None:
    return None if v is None else round(v, 5)


def _now_price(key: str, field_name: str = "all_in"):  # noqa: ANN202
    def value(data: PriceData) -> float | None:
        p = price_at(data.prices.slots(key), _now())
        return _round(getattr(p, field_name)) if p else None

    return value


def _next_price(key: str):  # noqa: ANN202
    def value(data: PriceData) -> float | None:
        p = price_after(data.prices.slots(key), _now())
        return _round(p.all_in) if p else None

    return value


def _series(key: str):  # noqa: ANN202
    def attrs(data: PriceData) -> dict[str, Any]:
        cur = price_at(data.prices.slots(key), _now())
        levels = price_levels([p for p in data.prices.slots(key) if p.all_in is not None])
        return {
            "resolution": cur.resolution if cur else None,
            "tomorrow_available": data.tomorrow_available,
            "prices": [
                {
                    "start": p.start.isoformat(),
                    "end": p.end.isoformat(),
                    "all_in": p.all_in,
                    "market": p.market,
                    "market_plus": p.market_plus,
                    "level": levels.get(p.start),
                }
                for p in data.prices.slots(key)
                if p.all_in is not None
            ],
        }

    return attrs


def _level(key: str):  # noqa: ANN202
    def value(data: PriceData) -> str | None:
        slots = [p for p in data.prices.slots(key) if p.all_in is not None]
        cur = price_at(slots, _now())
        return price_levels(slots).get(cur.start) if cur else None

    return value


def _extreme(key: str, fn, *, tomorrow: bool = False):  # noqa: ANN001, ANN202
    def value(data: PriceData) -> float | None:
        slots = (_tomorrow if tomorrow else _today)(data, key)
        return _round(fn(p.all_in for p in slots)) if slots else None

    return value


def _extreme_time(key: str, fn):  # noqa: ANN001, ANN202
    def value(data: PriceData) -> datetime | None:
        slots = _today(data, key)
        if not slots:
            return None
        best = fn(slots, key=lambda p: p.all_in)
        return best.start

    return value


def _extreme_attrs(key: str, fn):  # noqa: ANN001, ANN202
    def attrs(data: PriceData) -> dict[str, Any]:
        slots = _today(data, key)
        if not slots:
            return {}
        best = fn(slots, key=lambda p: p.all_in)
        return {
            "local_time": dt_util.as_local(best.start).strftime("%H:%M"),
            "price": best.all_in,
        }

    return attrs


def _average(key: str, *, tomorrow: bool = False):  # noqa: ANN202
    def value(data: PriceData) -> float | None:
        slots = (_tomorrow if tomorrow else _today)(data, key)
        return _round(sum(p.all_in for p in slots) / len(slots)) if slots else None

    return value


def _component(name: str):  # noqa: ANN202
    def value(data: PriceData) -> float | None:
        return _round(getattr(parse_tariff_components(data.components_raw, _now()), name))

    return value


def _price(key: str, unit_key: str, fn, *, tick: bool = True, **kw: Any) -> InsightsSensorDescription:  # noqa: ANN001
    return InsightsSensorDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=UNITS[unit_key],
        suggested_display_precision=4,
        state_class=SensorStateClass.MEASUREMENT if tick else None,
        value_fn=fn,
        available_fn=lambda data: fn(data) is not None,
        tick=tick,
        **kw,
    )


WINDOW_HOURS = (2, 3, 4)


def _window(hours: int):  # noqa: ANN202
    def best(data: PriceData):  # noqa: ANN202
        return cheapest_window(data.prices.electricity, hours, _now())

    def value(data: PriceData) -> datetime | None:
        w = best(data)
        return w.start if w else None

    def attrs(data: PriceData) -> dict[str, Any]:
        w = best(data)
        if not w:
            return {}
        now = _now()
        return {
            "hours": hours,
            "end": w.end.isoformat(),
            "average_price": round(w.average, 5),
            "local_start": dt_util.as_local(w.start).strftime("%H:%M"),
            "local_end": dt_util.as_local(w.end).strftime("%H:%M"),
            "active": w.start <= now < w.end,
        }

    return value, attrs


def _build() -> tuple[InsightsSensorDescription, ...]:
    d: list[InsightsSensorDescription] = []
    for k in ("electricity", "gas"):
        d += [
            _price(f"{k}_price_now", k, _now_price(k), attrs_fn=_series(k)),
            _price(f"{k}_price_next", k, _next_price(k)),
            _price(f"{k}_price_lowest_today", k, _extreme(k, min), tick=False),
            _price(f"{k}_price_highest_today", k, _extreme(k, max), tick=False),
            _price(f"{k}_price_average_today", k, _average(k), tick=False),
            _price(f"{k}_price_average_tomorrow", k, _average(k, tomorrow=True), tick=False),
        ]
        d += [
            InsightsSensorDescription(
                key=f"{k}_price_lowest_today_at",
                translation_key=f"{k}_price_lowest_today_at",
                device_class=SensorDeviceClass.TIMESTAMP,
                value_fn=_extreme_time(k, min),
                attrs_fn=_extreme_attrs(k, min),
                available_fn=lambda data, kk=k: bool(_today(data, kk)),
            ),
            InsightsSensorDescription(
                key=f"{k}_price_highest_today_at",
                translation_key=f"{k}_price_highest_today_at",
                device_class=SensorDeviceClass.TIMESTAMP,
                value_fn=_extreme_time(k, max),
                attrs_fn=_extreme_attrs(k, max),
                available_fn=lambda data, kk=k: bool(_today(data, kk)),
            ),
        ]
    for hours in WINDOW_HOURS:
        value, attrs = _window(hours)
        d.append(
            InsightsSensorDescription(
                key=f"electricity_cheapest_window_{hours}h",
                translation_key=f"electricity_cheapest_window_{hours}h",
                device_class=SensorDeviceClass.TIMESTAMP,
                value_fn=value,
                attrs_fn=attrs,
                available_fn=lambda data, v=value: v(data) is not None,
                tick=True,
            )
        )
    d.append(
        InsightsSensorDescription(
            key="electricity_price_level",
            translation_key="electricity_price_level",
            device_class=SensorDeviceClass.ENUM,
            options=["low", "normal", "high"],
            value_fn=_level("electricity"),
            attrs_fn=lambda data: {
                "label_nl": {"low": "Laag", "normal": "Normaal", "high": "Hoog"}.get(_level("electricity")(data))
            },
            available_fn=lambda data: _level("electricity")(data) is not None,
            tick=True,
        )
    )
    d.append(
        InsightsSensorDescription(
            key="electricity_market_plus_now",
            translation_key="electricity_market_plus_now",
            native_unit_of_measurement=UNITS["electricity"],
            suggested_display_precision=4,
            state_class=SensorStateClass.MEASUREMENT,
            value_fn=_now_price("electricity", "market_plus"),
            available_fn=lambda data: _now_price("electricity", "market_plus")(data) is not None,
            tick=True,
        )
    )
    for name in ("market", "market_tax", "markup", "energy_tax"):
        d.append(
            InsightsSensorDescription(
                key=f"tariff_{name}",
                translation_key=f"tariff_{name}",
                native_unit_of_measurement=UNITS["electricity"],
                suggested_display_precision=5,
                entity_category=EntityCategory.DIAGNOSTIC,
                value_fn=_component(name),
                available_fn=lambda data, n=name: _component(n)(data) is not None,
                tick=True,
            )
        )
    return tuple(d)


PRICE_SENSORS = _build()
