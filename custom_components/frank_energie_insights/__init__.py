"""Frank Energie Insights: today's usage and costs from Frank Energie."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TodayClient
from .const import CONF_AUTH_TOKEN, CONF_REFRESH_TOKEN
from dataclasses import dataclass

from .account import FrankAccountCoordinator
from .coordinator import FrankInsightsCoordinator

PLATFORMS = [Platform.SENSOR]


@dataclass
class FrankRuntime:
    """The coordinators of one entry."""

    insights: FrankInsightsCoordinator
    account: FrankAccountCoordinator


type FrankInsightsConfigEntry = ConfigEntry[FrankRuntime]


async def async_setup_entry(hass: HomeAssistant, entry: FrankInsightsConfigEntry) -> bool:
    """Set up from a config entry."""
    client = TodayClient(
        async_get_clientsession(hass),
        auth_token=entry.data[CONF_AUTH_TOKEN],
        refresh_token=entry.data[CONF_REFRESH_TOKEN],
    )
    coordinator = FrankInsightsCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    account = FrankAccountCoordinator(hass, entry, client)
    await account.async_config_entry_first_refresh()
    entry.runtime_data = FrankRuntime(coordinator, account)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FrankInsightsConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
