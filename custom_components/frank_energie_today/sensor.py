"""Sensors for Frank Energie Today."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import FrankTodayConfigEntry
from .const import CONF_SITE_REFERENCE, DOMAIN
from .coordinator import FrankTodayCoordinator, TodayData
from .models import CategoryUsage, DayUsage

EUR = "EUR"
KWH = UnitOfEnergy.KILO_WATT_HOUR
M3 = UnitOfVolume.CUBIC_METERS


@dataclass(frozen=True, kw_only=True)
class FrankTodaySensorDescription(SensorEntityDescription):
    """Sensor description with a value function and optional attributes."""

    value_fn: Callable[[TodayData], float | datetime | None]
    attrs_fn: Callable[[TodayData], dict[str, Any]] | None = None
    available_fn: Callable[[TodayData], bool] = lambda data: True
    resets_daily: bool = False


def _category(day: Callable[[TodayData], DayUsage], key: str) -> Callable[[TodayData], CategoryUsage | None]:
    return lambda data: day(data).category(key)


def _usage(day: Callable[[TodayData], DayUsage], key: str) -> Callable[[TodayData], float | None]:
    getter = _category(day, key)
    return lambda data: (c.usage if (c := getter(data)) else None)


def _cost(day: Callable[[TodayData], DayUsage], key: str) -> Callable[[TodayData], float | None]:
    getter = _category(day, key)
    return lambda data: (round(c.cost, 4) if (c := getter(data)) else None)


def _cost_attrs(day: Callable[[TodayData], DayUsage], key: str) -> Callable[[TodayData], dict[str, Any]]:
    getter = _category(day, key)

    def attrs(data: TodayData) -> dict[str, Any]:
        c = getter(data)
        if c is None:
            return {}
        return {
            "final_slots": c.final_hours,
            "provisional_slots": c.provisional_hours,
            "slots_with_usage": c.data_slots,
            "data_until": c.last_data_end.isoformat() if c.last_data_end else None,
        }

    return attrs


def _has(day: Callable[[TodayData], DayUsage], key: str) -> Callable[[TodayData], bool]:
    getter = _category(day, key)
    return lambda data: getter(data) is not None


def _today(data: TodayData) -> DayUsage:
    return data.today


def _yesterday(data: TodayData) -> DayUsage:
    return data.yesterday


def _last_data(data: TodayData) -> datetime | None:
    ends = [
        c.last_data_end
        for c in (data.today.electricity, data.today.gas, data.today.feed_in)
        if c is not None and c.last_data_end is not None
    ]
    return max(ends) if ends else None


def _period(key: str) -> Callable[[TodayData], float | None]:
    return lambda data: (data.period.usage.get(key) or (None, None))[0]


def _period_attrs(data: TodayData) -> dict[str, Any]:
    return {
        "period_start": data.period.start_date,
        "last_meter_reading_date": data.period.last_meter_reading_date,
    }


def _build() -> tuple[FrankTodaySensorDescription, ...]:
    d: list[FrankTodaySensorDescription] = []
    for key, name_key, energy_unit, device_class in (
        ("electricity", "electricity", KWH, SensorDeviceClass.ENERGY),
        ("gas", "gas", M3, SensorDeviceClass.GAS),
        ("feed_in", "feed_in", KWH, SensorDeviceClass.ENERGY),
    ):
        d.append(
            FrankTodaySensorDescription(
                key=f"{key}_usage_today",
                translation_key=f"{name_key}_usage_today",
                device_class=device_class,
                native_unit_of_measurement=energy_unit,
                state_class=SensorStateClass.TOTAL,
                resets_daily=True,
                suggested_display_precision=2,
                value_fn=_usage(_today, key),
                available_fn=_has(_today, key),
            )
        )
        d.append(
            FrankTodaySensorDescription(
                key=f"{key}_cost_today",
                translation_key=f"{name_key}_cost_today",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                state_class=SensorStateClass.TOTAL,
                resets_daily=True,
                suggested_display_precision=2,
                value_fn=_cost(_today, key),
                attrs_fn=_cost_attrs(_today, key),
                available_fn=_has(_today, key),
            )
        )
        d.append(
            FrankTodaySensorDescription(
                key=f"{key}_cost_yesterday",
                translation_key=f"{name_key}_cost_yesterday",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                suggested_display_precision=2,
                value_fn=_cost(_yesterday, key),
                attrs_fn=_cost_attrs(_yesterday, key),
                available_fn=_has(_yesterday, key),
            )
        )
        d.append(
            FrankTodaySensorDescription(
                key=f"{key}_usage_yesterday",
                translation_key=f"{name_key}_usage_yesterday",
                device_class=device_class,
                native_unit_of_measurement=energy_unit,
                suggested_display_precision=2,
                value_fn=_usage(_yesterday, key),
                available_fn=_has(_yesterday, key),
            )
        )
    d.extend(
        (
            FrankTodaySensorDescription(
                key="net_cost_today",
                translation_key="net_cost_today",
                device_class=SensorDeviceClass.MONETARY,
                native_unit_of_measurement=EUR,
                state_class=SensorStateClass.TOTAL,
                resets_daily=True,
                suggested_display_precision=2,
                value_fn=lambda data: round(data.today.net_cost, 4),
                available_fn=lambda data: any(
                    c is not None for c in (data.today.electricity, data.today.gas, data.today.feed_in)
                ),
            ),
            FrankTodaySensorDescription(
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
            FrankTodaySensorDescription(
                key="last_data_time",
                translation_key="last_data_time",
                device_class=SensorDeviceClass.TIMESTAMP,
                entity_category=EntityCategory.DIAGNOSTIC,
                value_fn=_last_data,
                available_fn=lambda data: _last_data(data) is not None,
            ),
            FrankTodaySensorDescription(
                key="meter_hours_today",
                translation_key="meter_hours_today",
                entity_category=EntityCategory.DIAGNOSTIC,
                state_class=SensorStateClass.MEASUREMENT,
                value_fn=lambda data: data.readings_today.actual_hours,
            ),
            FrankTodaySensorDescription(
                key="meter_completeness_today",
                translation_key="meter_completeness_today",
                entity_category=EntityCategory.DIAGNOSTIC,
                native_unit_of_measurement=PERCENTAGE,
                state_class=SensorStateClass.MEASUREMENT,
                value_fn=lambda data: data.readings_today.completeness,
                available_fn=lambda data: data.readings_today.completeness is not None,
            ),
        )
    )
    for key, unit, device_class in (
        ("electricity", KWH, SensorDeviceClass.ENERGY),
        ("gas", M3, SensorDeviceClass.GAS),
        ("feed_in", KWH, SensorDeviceClass.ENERGY),
    ):
        d.append(
            FrankTodaySensorDescription(
                key=f"{key}_usage_period",
                translation_key=f"{key}_usage_period",
                device_class=device_class,
                native_unit_of_measurement=unit,
                suggested_display_precision=1,
                value_fn=_period(key),
                attrs_fn=_period_attrs,
                available_fn=lambda data, k=key: k in data.period.usage,
            )
        )
    return tuple(d)


SENSORS = _build()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FrankTodayConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(FrankTodaySensor(coordinator, entry, desc) for desc in SENSORS)


class FrankTodaySensor(CoordinatorEntity[FrankTodayCoordinator], SensorEntity):
    """A Frank Energie Today sensor."""

    _attr_has_entity_name = True
    entity_description: FrankTodaySensorDescription

    def __init__(
        self,
        coordinator: FrankTodayCoordinator,
        entry: FrankTodayConfigEntry,
        description: FrankTodaySensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        site = entry.data[CONF_SITE_REFERENCE]
        self._attr_unique_id = f"{site}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, site)},
            name=entry.title,
            manufacturer="Frank Energie (unofficial)",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        """Available when the update worked and Frank has this data."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.entity_description.available_fn(self.coordinator.data)
        )

    @property
    def native_value(self) -> float | datetime | None:
        """Return the value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def last_reset(self) -> datetime | None:
        """Daily counters restart at local midnight."""
        if self.entity_description.resets_daily:
            return self.coordinator.data.day_start
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes."""
        fn = self.entity_description.attrs_fn
        return fn(self.coordinator.data) if fn else None
