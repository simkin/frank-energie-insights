"""Frank Energie Insights: today's usage and costs from Frank Energie."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TodayClient
from .const import CONF_AUTH_TOKEN, CONF_REFRESH_TOKEN
import asyncio
from dataclasses import dataclass, field
from datetime import date

from .account import FrankAccountCoordinator
from .prices import FrankPricesCoordinator
from .const import DOMAIN
from .coordinator import FrankInsightsCoordinator
from .devices import FrankDevicesCoordinator

PLATFORMS = [Platform.SENSOR, Platform.SELECT, Platform.BUTTON]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass
class FrankRuntime:
    """The coordinators of one entry."""

    insights: FrankInsightsCoordinator
    account: FrankAccountCoordinator
    prices: FrankPricesCoordinator
    devices: FrankDevicesCoordinator
    stats_last_run: date | None = None
    stats_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


type FrankInsightsConfigEntry = ConfigEntry[FrankRuntime]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the services once."""
    from .services import async_setup_services

    await async_setup_services(hass)
    from .invoices import async_setup_invoices

    await async_setup_invoices(hass)
    return True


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
    prices = FrankPricesCoordinator(hass, entry, client)
    await prices.async_config_entry_first_refresh()
    devices = FrankDevicesCoordinator(hass, entry, client)
    await devices.async_config_entry_first_refresh()
    entry.runtime_data = FrankRuntime(coordinator, account, prices, devices)
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    from .stats_import import schedule_if_due

    runtime = entry.runtime_data
    entry.async_on_unload(coordinator.async_add_listener(lambda: schedule_if_due(hass, runtime)))
    schedule_if_due(hass, runtime)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _options_changed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload when the settings change (intervals are read at start)."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: FrankInsightsConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
