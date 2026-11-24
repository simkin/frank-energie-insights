"""Data update coordinator for Frank Energie Today."""

from __future__ import annotations

import logging
from collections.abc import Awaitable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, TypeVar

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
from .const import CONF_AUTH_TOKEN, CONF_REFRESH_TOKEN, CONF_SITE_REFERENCE, DOMAIN, UPDATE_INTERVAL
from .models import (
    DayUsage,
    MeterReadings,
    PeriodSummary,
    parse_day_usage,
    parse_meter_readings,
    parse_period_summary,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(__name__)
T = TypeVar("T")


@dataclass
class TodayData:
    """Everything the sensors need."""

    today: DayUsage
    yesterday: DayUsage
    readings_today: MeterReadings
    period: PeriodSummary
    day: str
    day_start: datetime
    raw: dict[str, Any] = field(default_factory=dict)


class FrankTodayCoordinator(DataUpdateCoordinator[TodayData]):
    """Fetch today's and yesterday's usage and costs from Frank Energie."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TodayClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        self.site_reference: str = entry.data[CONF_SITE_REFERENCE]

    async def _optional(self, label: str, call: Awaitable[T]) -> T | None:
        """Run a call whose failure must not fail the whole update."""
        try:
            return await call
        except (AuthException, AuthRequiredException, RateLimitException):
            raise
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            _LOGGER.debug("%s unavailable: %s", label, err)
            return None

    async def _async_update_data(self) -> TodayData:
        now = dt_util.now()
        today = now.date()
        yesterday = today - timedelta(days=1)
        site = self.site_reference
        try:
            raw_today = await self._optional("usage today", self.client.usage_for_day(site, today))
            raw_yesterday = await self.client.usage_for_day(site, yesterday)
            raw_readings = await self._optional(
                "meter readings today", self.client.meter_readings_for_day(site, today)
            )
            raw_period = await self._optional(
                "current period summary", self.client.current_period_summary(site)
            )
        except (AuthException, AuthRequiredException) as err:
            raise ConfigEntryAuthFailed("Frank Energie login expired") from err
        except RateLimitException as err:
            raise UpdateFailed(
                f"Frank Energie rate limit, retry after {getattr(err, 'retry_after', None)}"
            ) from err
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Error talking to Frank Energie: {err}") from err

        self._persist_tokens()
        return TodayData(
            today=parse_day_usage(raw_today),
            yesterday=parse_day_usage(raw_yesterday),
            readings_today=parse_meter_readings(raw_readings),
            period=parse_period_summary(raw_period),
            day=today.isoformat(),
            day_start=dt_util.start_of_local_day(now),
            raw={
                "usage_today": raw_today,
                "usage_yesterday": raw_yesterday,
                "meter_readings_today": raw_readings,
                "current_period_summary": raw_period,
            },
        )

    def _persist_tokens(self) -> None:
        """Save renewed tokens, so a restart does not need a new login."""
        auth = getattr(self.client, "_auth", None)
        entry = self.config_entry
        if auth is None or entry is None:
            return
        new = {CONF_AUTH_TOKEN: auth.auth_token, CONF_REFRESH_TOKEN: auth.refresh_token}
        if any(entry.data.get(k) != v for k, v in new.items()):
            self.hass.config_entries.async_update_entry(entry, data={**entry.data, **new})
