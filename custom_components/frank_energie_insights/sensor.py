"""Sensors for Frank Energie Insights."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import FrankInsightsConfigEntry
from .const import CONF_SITE_REFERENCE, DOMAIN
from .coordinator import FrankInsightsCoordinator, InsightsData
from .models import CategoryUsage

EUR = "EUR"
KWH = UnitOfEnergy.KILO_WATT_HOUR
M3 = UnitOfVolume.CUBIC_METERS

CATEGORY_UNITS = {
    "electricity": (KWH, SensorDeviceClass.ENERGY),
    "gas": (M3, SensorDeviceClass.GAS),
    "feed_in": (KWH, SensorDeviceClass.ENERGY),
}


@dataclass(frozen=True, kw_only=True)
class InsightsSensorDescription(SensorEntityDescription):
    """Sensor description with a value function and optional attributes."""

    value_fn: Callable[[Any], float | str | datetime | date | None]
    attrs_fn: Callable[[Any], dict[str, Any]] | None = None
    available_fn: Callable[[Any], bool] = lambda data: True
    tick: bool = False


def _yesterday_cat(key: str) -> Callable[[InsightsData], CategoryUsage | None]:
    return lambda data: data.yesterday.category(key)


def _cost_attrs(key: str) -> Callable[[InsightsData], dict[str, Any]]:
    getter = _yesterday_cat(key)

    def attrs(data: InsightsData) -> dict[str, Any]:
        c = getter(data)
        if c is None:
            return {}
        return {
            "date": data.yesterday_date,
            "final_slots": c.final_hours,
            "provisional_slots": c.provisional_hours,
            "slots_with_usage": c.data_slots,
            "data_until": c.last_data_end.isoformat() if c.last_data_end else None,
            "hours": [
                {
                    "start": i.start.isoformat() if i.start else None,
                    "usage": i.usage,
                    "cost": i.cost if i.cost is not None else i.cost_provisional,
                }
                for i in c.items
                if i.start is not None
            ],
        }

    return attrs


def _arrival(key: str, field_name: str) -> Callable[[InsightsData], datetime | None]:
    def value(data: InsightsData) -> datetime | None:
        raw = data.arrivals.get(data.yesterday_date, {}).get(key, {}).get(field_name)
        return dt_util.parse_datetime(raw) if raw else None

    return value


def _arrival_attrs(key: str) -> Callable[[InsightsData], dict[str, Any]]:
    def attrs(data: InsightsData) -> dict[str, Any]:
        day = data.arrivals.get(data.yesterday_date, {}).get(key, {})
        history = {
            d: {k: v.get("first_seen") for k, v in cats.items() if k == key}
            for d, cats in sorted(data.arrivals.items())
            if key in cats
        }
        first = dt_util.parse_datetime(day["first_seen"]) if day.get("first_seen") else None
        return {
            "local_time": dt_util.as_local(first).strftime("%d-%m %H:%M") if first else None,
            "date": data.yesterday_date,
            "complete_seen": day.get("complete_seen"),
            "slots": day.get("slots"),
            "first_seen_per_day": {d: v.get(key) for d, v in history.items()},
        }

    return attrs


def _delta_attrs(data: InsightsData) -> dict[str, Any]:
    delta = data.costs_delta
    return {
        "last_day_with_data": delta.last_date,
        "completeness": delta.completeness,
        "gas_excluded": delta.gas_excluded,
        "days": [
            {"date": i.date, "expected": i.expected, "actual": i.actual} for i in delta.items
        ],
    }


def _last_date(data: InsightsData) -> date | None:
    raw = data.costs_delta.last_date
    try:
        return date.fromisoformat(raw[:10]) if raw else None
    except ValueError:
        return None


def _build() -> tuple[InsightsSensorDescription, ...]:
    d: list[InsightsSensorDescription] = []
    for key, (unit, device_class) in CATEGORY_UNITS.items():
        has = lambda data, k=key: data.yesterday.category(k) is not None  # noqa: E731
        d.append(
            InsightsSensorDescription(
                key=f"{key}_usage_yesterday",
                translation_key=f"{key}_usage_yesterday",
                device_class=device_class,
                native_unit_of_measurement=unit,
                suggested_display_precision=2,
                value_fn=lambda data, k=key: (c.usage if (c := data.yesterday.category(k)) else None),
                available_fn=has,
            )
        )
        d.append(
            InsightsSensorDescription(
                key=f"{key}_cost_yesterday",
                translation_key=f"{key}_cost_yesterday",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                suggested_display_precision=2,
                value_fn=lambda data, k=key: (
                    round(c.cost, 4) if (c := data.yesterday.category(k)) else None
                ),
                attrs_fn=_cost_attrs(key),
                available_fn=has,
            )
        )
        if key != "feed_in":
            d.append(
                InsightsSensorDescription(
                    key=f"{key}_data_arrived",
                    translation_key=f"{key}_data_arrived",
                    device_class=SensorDeviceClass.TIMESTAMP,
                    entity_category=EntityCategory.DIAGNOSTIC,
                    value_fn=_arrival(key, "first_seen"),
                    attrs_fn=_arrival_attrs(key),
                    available_fn=lambda data, k=key: _arrival(k, "first_seen")(data) is not None,
                )
            )
    d.extend(
        (
            InsightsSensorDescription(
                key="net_cost_yesterday",
                translation_key="net_cost_yesterday",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                suggested_display_precision=2,
                value_fn=lambda data: round(data.yesterday.net_cost, 4),
                available_fn=lambda data: any(
                    c is not None
                    for c in (data.yesterday.electricity, data.yesterday.gas, data.yesterday.feed_in)
                ),
            ),
            InsightsSensorDescription(
                key="month_cost_expected",
                translation_key="month_cost_expected",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                suggested_display_precision=2,
                value_fn=lambda data: data.costs_delta.expected_total,
                attrs_fn=_delta_attrs,
                available_fn=lambda data: data.costs_delta.expected_total is not None,
            ),
            InsightsSensorDescription(
                key="month_cost_actual",
                translation_key="month_cost_actual",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                suggested_display_precision=2,
                value_fn=lambda data: data.costs_delta.actual_total,
                attrs_fn=_delta_attrs,
                available_fn=lambda data: data.costs_delta.actual_total is not None,
            ),
            InsightsSensorDescription(
                key="month_cost_difference",
                translation_key="month_cost_difference",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                suggested_display_precision=2,
                value_fn=lambda data: data.costs_delta.difference,
                available_fn=lambda data: data.costs_delta.difference is not None,
            ),
            InsightsSensorDescription(
                key="last_day_with_data",
                translation_key="last_day_with_data",
                device_class=SensorDeviceClass.DATE,
                entity_category=EntityCategory.DIAGNOSTIC,
                value_fn=_last_date,
                available_fn=lambda data: _last_date(data) is not None,
            ),
            InsightsSensorDescription(
                key="data_completeness",
                translation_key="data_completeness",
                entity_category=EntityCategory.DIAGNOSTIC,
                native_unit_of_measurement=PERCENTAGE,
                suggested_display_precision=0,
                state_class=SensorStateClass.MEASUREMENT,
                value_fn=lambda data: (
                    round(data.costs_delta.completeness * 100, 1)
                    if data.costs_delta.completeness is not None
                    else None
                ),
                available_fn=lambda data: data.costs_delta.completeness is not None,
            ),
        )
    )
    return tuple(d)


SENSORS = _build()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FrankInsightsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    from .account_sensors import ACCOUNT_SENSORS
    from .price_sensors import PRICE_SENSORS

    runtime = entry.runtime_data
    async_add_entities(InsightsSensor(runtime.insights, entry, desc) for desc in SENSORS)
    async_add_entities(InsightsSensor(runtime.account, entry, desc) for desc in ACCOUNT_SENSORS)
    async_add_entities(InsightsSensor(runtime.prices, entry, desc) for desc in PRICE_SENSORS)
    from .device_sensor import async_setup_devices

    entry.async_on_unload(async_setup_devices(runtime.devices, async_add_entities))


class InsightsSensor(CoordinatorEntity[Any], SensorEntity):
    """A Frank Energie Insights sensor."""

    _attr_has_entity_name = True
    entity_description: InsightsSensorDescription

    def __init__(
        self,
        coordinator: Any,
        entry: FrankInsightsConfigEntry,
        description: InsightsSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        site = entry.data[CONF_SITE_REFERENCE]
        self._attr_unique_id = f"{site}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, site)},
            name="Frank Insights",
            model=entry.title,
            manufacturer="Frank Energie (unofficial)",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Re-evaluate at every quarter hour for slot-based values (no API calls)."""
        await super().async_added_to_hass()
        if self.entity_description.tick:
            from homeassistant.helpers.event import async_track_time_change

            self.async_on_remove(
                async_track_time_change(
                    self.hass, self._tick, minute=(0, 15, 30, 45), second=2
                )
            )

    @callback
    def _tick(self, _now: datetime) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Available when the update worked and Frank has this data."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.entity_description.available_fn(self.coordinator.data)
        )

    @property
    def native_value(self) -> float | datetime | date | None:
        """Return the value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes."""
        fn = self.entity_description.attrs_fn
        return fn(self.coordinator.data) if fn else None
