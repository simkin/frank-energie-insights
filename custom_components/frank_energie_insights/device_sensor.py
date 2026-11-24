"""Sensors for smart devices. Entities are added as devices appear."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .devices import DevicesData, FrankDevicesCoordinator
from .devices_model import DeviceBundle, Spec, specs_for, value

CLASSES = {
    "monetary": SensorDeviceClass.MONETARY,
    "battery": SensorDeviceClass.BATTERY,
    "temperature": SensorDeviceClass.TEMPERATURE,
    "timestamp": SensorDeviceClass.TIMESTAMP,
    "date": SensorDeviceClass.DATE,
}


class DeviceSensor(CoordinatorEntity[FrankDevicesCoordinator], SensorEntity):
    """One value of one smart device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FrankDevicesCoordinator, bundle: DeviceBundle, spec: Spec) -> None:
        super().__init__(coordinator)
        self._bundle_id = bundle.id
        self._kind = bundle.kind
        self._spec = spec
        self._attr_unique_id = f"{bundle.id}_{spec.key}"
        self._attr_translation_key = f"{bundle.kind}_{spec.key}"
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_device_class = CLASSES.get(spec.device_class or "")
        if spec.measurement:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if spec.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if spec.device_class == "monetary":
            self._attr_suggested_display_precision = 2
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, bundle.id)},
            name=bundle.name,
            manufacturer="Frank Energie (unofficial)",
            model=bundle.kind,
            entry_type=DeviceEntryType.SERVICE,
        )

    def _bundle(self) -> DeviceBundle | None:
        data: DevicesData | None = self.coordinator.data
        return next((b for b in data.bundles if b.id == self._bundle_id), None) if data else None

    @property
    def available(self) -> bool:
        b = self._bundle()
        return super().available and b is not None and value(b, self._spec) is not None

    @property
    def native_value(self) -> Any:
        b = self._bundle()
        return value(b, self._spec) if b else None


def async_setup_devices(
    coordinator: FrankDevicesCoordinator, async_add_entities: AddConfigEntryEntitiesCallback
) -> Any:
    """Add the sensors of the devices that exist now and of those that appear later."""
    known: set[str] = set()

    @callback
    def add_new() -> None:
        data = coordinator.data
        if not data:
            return
        new: list[DeviceSensor] = []
        for bundle in data.bundles:
            for spec in specs_for(bundle.kind):
                uid = f"{bundle.id}_{spec.key}"
                if uid not in known:
                    known.add(uid)
                    new.append(DeviceSensor(coordinator, bundle, spec))
        if new:
            async_add_entities(new)

    add_new()
    return coordinator.async_add_listener(add_new)
