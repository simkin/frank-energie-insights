"""Customer prices per slot (electricity and gas). The coordinator fetches the slots; the
sensors pick the current slot from the cache at every slot boundary, so no extra API calls."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from python_frank_energie.exceptions import (
    AuthException,
    AuthRequiredException,
    FrankEnergieException,
    RateLimitException,
)

from .api import TodayClient
from .const import CONF_SITE_REFERENCE, DOMAIN
from .settings import CONF_INTERVAL_PRICES, option
from .coordinator import persist_tokens
from .models import Prices, parse_prices

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(__name__)


@dataclass
class PriceData:
    """Slots for today and (once published) tomorrow, plus the tariff components of 'now'."""

    prices: Prices = field(default_factory=Prices)
    components_raw: Any = None
    tomorrow_available: bool = False
    day_start: datetime | None = None


class FrankPricesCoordinator(DataUpdateCoordinator[PriceData]):
    """Fetch today's and tomorrow's prices."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TodayClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_prices",
            update_interval=timedelta(minutes=option(entry.options, CONF_INTERVAL_PRICES)),
        )
        self.client = client
        self.site_reference: str = entry.data[CONF_SITE_REFERENCE]

    async def _async_update_data(self) -> PriceData:
        now = dt_util.now()
        today = now.date()
        site = self.site_reference
        try:
            raw_today = await self.client.market_prices(site, today)
            raw_tomorrow = None
            try:
                raw_tomorrow = await self.client.market_prices(site, today + timedelta(days=1))
            except (FrankEnergieException, ClientError, TimeoutError) as err:
                if isinstance(err, (AuthException, AuthRequiredException, RateLimitException)):
                    raise
                _LOGGER.debug("Tomorrow's prices not available yet: %s", err)
            raw_components = None
            try:
                raw_components = await self.client.tariff_components(site, today)
            except (FrankEnergieException, ClientError, TimeoutError) as err:
                if isinstance(err, (AuthException, AuthRequiredException, RateLimitException)):
                    raise
                _LOGGER.debug("Tariff components unavailable: %s", err)
        except (AuthException, AuthRequiredException) as err:
            raise ConfigEntryAuthFailed("Frank Energie login expired") from err
        except RateLimitException as err:
            raise UpdateFailed("Frank Energie rate limit") from err
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Error talking to Frank Energie: {err}") from err
        finally:
            persist_tokens(self.hass, self.config_entry, self.client)

        prices = parse_prices(raw_today, raw_tomorrow)
        tomorrow_start = dt_util.start_of_local_day(today + timedelta(days=1))
        return PriceData(
            prices=prices,
            components_raw=raw_components,
            tomorrow_available=any(p.start >= tomorrow_start for p in prices.electricity),
            day_start=dt_util.start_of_local_day(today),
        )
