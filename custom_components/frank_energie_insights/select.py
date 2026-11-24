"""Select: the price interval (hourly or quarter-hourly), like the app's price-resolution screen.

Disabled by default: changing it changes how you are billed, so you enable it on purpose."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from python_frank_energie.exceptions import FrankEnergieException

from . import FrankInsightsConfigEntry
from .account import FrankAccountCoordinator
from .const import CONF_SITE_REFERENCE, DOMAIN
from .operations import OperationError, prepare
from .settings import write_allowed

OPTIONS = ["PT15M", "PT60M"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FrankInsightsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([PriceIntervalSelect(entry.runtime_data.account, entry)])


class PriceIntervalSelect(CoordinatorEntity[FrankAccountCoordinator], SelectEntity):
    """Choose between hourly (PT60M) and quarter-hourly (PT15M) prices."""

    _attr_has_entity_name = True
    _attr_translation_key = "price_interval_select"
    _attr_entity_registry_enabled_default = False
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = OPTIONS

    def __init__(self, coordinator: FrankAccountCoordinator, entry: FrankInsightsConfigEntry) -> None:
        super().__init__(coordinator)
        site = entry.data[CONF_SITE_REFERENCE]
        self._attr_unique_id = f"{site}_price_interval_select"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, site)}, name="Frank Insights", entry_type=DeviceEntryType.SERVICE
        )

    @property
    def available(self) -> bool:
        data = self.coordinator.data
        allowed = write_allowed(self.coordinator.config_entry.options, "ContractPriceResolutionRequestChange")
        return super().available and allowed and data is not None and data.resolution.active in OPTIONS

    @property
    def current_option(self) -> str | None:
        data = self.coordinator.data
        return data.resolution.active if data else None

    async def async_select_option(self, option: str) -> None:
        data = self.coordinator.data
        conn = next(
            (c for c in data.account.connections if c.segment == "ELECTRICITY" and c.connection_id),
            None,
        ) if data else None
        if conn is None:
            raise ServiceValidationError("No electricity connection found")
        try:
            name, doc, variables = prepare(
                "ContractPriceResolutionRequestChange",
                {"connectionId": conn.connection_id, "resolution": option},
                allow_mutation=True,
                options=self.coordinator.config_entry.options,
            )
            result = await self.coordinator.client._gql(name, doc, variables)  # noqa: SLF001
        except (OperationError, FrankEnergieException) as err:
            raise HomeAssistantError(f"Could not change the price interval: {err}") from err
        outcome = result.get("contractPriceResolutionRequestChange") or {}
        if outcome.get("success") is False:
            raise HomeAssistantError(f"Frank refused the change: {outcome.get('reason')}")
        await self.coordinator.async_request_refresh()
