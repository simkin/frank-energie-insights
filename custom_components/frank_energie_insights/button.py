"""Buttons: mark inbox messages as read, and archive invoice PDFs."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from python_frank_energie.exceptions import FrankEnergieException

from . import FrankInsightsConfigEntry
from .account import FrankAccountCoordinator
from .const import CONF_SITE_REFERENCE, DOMAIN
from .invoices import save_invoices
from .operations import OperationError, prepare
from .settings import write_allowed


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FrankInsightsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    async_add_entities(
        [MarkMessagesReadButton(runtime.account, entry), SaveInvoicesButton(runtime.account, entry, runtime)]
    )


class _Base(CoordinatorEntity[FrankAccountCoordinator], ButtonEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: FrankAccountCoordinator, entry: FrankInsightsConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        site = entry.data[CONF_SITE_REFERENCE]
        self._attr_translation_key = key
        self._attr_unique_id = f"{site}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, site)}, name="Frank Insights", entry_type=DeviceEntryType.SERVICE
        )


class MarkMessagesReadButton(_Base):
    """Mark all unread inbox messages as read (like opening them in the app)."""

    def __init__(self, coordinator: FrankAccountCoordinator, entry: FrankInsightsConfigEntry) -> None:
        super().__init__(coordinator, entry, "mark_messages_read")

    @property
    def available(self) -> bool:
        data = self.coordinator.data
        allowed = write_allowed(self.coordinator.config_entry.options, "InboxMarkMessagesAsRead")
        return super().available and allowed and data is not None and any(m.unread for m in data.inbox.messages)

    async def async_press(self) -> None:
        ids = [m.id for m in self.coordinator.data.inbox.messages if m.unread and m.id]
        try:
            name, doc, variables = prepare(
                "InboxMarkMessagesAsRead", {"ids": ids}, allow_mutation=True, options=self.coordinator.config_entry.options
            )
            await self.coordinator.client._gql(name, doc, variables)  # noqa: SLF001
        except (OperationError, FrankEnergieException) as err:
            raise HomeAssistantError(f"Could not mark messages as read: {err}") from err
        await self.coordinator.async_request_refresh()


class SaveInvoicesButton(_Base):
    """Archive all invoice PDFs in <config>/frank_invoices."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: FrankAccountCoordinator, entry: FrankInsightsConfigEntry, runtime) -> None:  # noqa: ANN001
        super().__init__(coordinator, entry, "save_invoices")
        self._runtime = runtime

    async def async_press(self) -> None:
        await save_invoices(self.hass, self.coordinator.client, self.coordinator.data.invoices.all)
        await self.coordinator.async_request_refresh()
