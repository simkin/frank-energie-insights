"""Data update coordinator for Frank Energie Insights."""

from __future__ import annotations

import logging
from collections.abc import Awaitable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, TypeVar

from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from python_frank_energie.exceptions import (
    AuthException,
    AuthRequiredException,
    FrankEnergieException,
    RateLimitException,
)

from .api import TodayClient
from .const import (
    CONF_AUTH_TOKEN,
    CONF_REFRESH_TOKEN,
    CONF_SITE_REFERENCE,
    DOMAIN,
    UPDATE_INTERVAL_COMPLETE,
    UPDATE_INTERVAL_WAITING,
)
from .models import (
    CostsDelta,
    DayUsage,
    parse_costs_delta,
    parse_day_usage,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(__name__)
T = TypeVar("T")
CATEGORIES = ("electricity", "gas", "feed_in")
STORE_VERSION = 1
KEEP_DAYS = 21


@dataclass
class InsightsData:
    """Everything the sensors need."""

    today: DayUsage
    yesterday: DayUsage
    costs_delta: CostsDelta
    day: str
    yesterday_date: str
    arrivals: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)


class FrankInsightsCoordinator(DataUpdateCoordinator[InsightsData]):
    """Fetch usage and costs from Frank Energie and note when each day's data arrives."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TodayClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL_WAITING,
        )
        self.client = client
        self.site_reference: str = entry.data[CONF_SITE_REFERENCE]
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}.arrivals")
        self._arrivals: dict[str, dict[str, dict[str, str]]] = {}

    async def _async_setup(self) -> None:
        """Load the remembered arrival times."""
        stored = await self._store.async_load()
        if isinstance(stored, dict) and isinstance(stored.get("arrivals"), dict):
            self._arrivals = stored["arrivals"]

    async def _optional(self, label: str, call: Awaitable[T]) -> T | None:
        """Run a call whose failure must not fail the whole update."""
        try:
            return await call
        except (AuthException, AuthRequiredException, RateLimitException):
            raise
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            _LOGGER.debug("%s unavailable: %s", label, err)
            return None

    async def _async_update_data(self) -> InsightsData:
        now = dt_util.now()
        today = now.date()
        yesterday = today - timedelta(days=1)
        site = self.site_reference
        try:
            raw_today = await self._optional("usage today", self.client.usage_for_day(site, today))
            raw_yesterday = await self.client.usage_for_day(site, yesterday)
            raw_delta = await self._optional("costs delta", self.client.costs_delta(site))
        except (AuthException, AuthRequiredException) as err:
            raise ConfigEntryAuthFailed("Frank Energie login expired") from err
        except RateLimitException as err:
            raise UpdateFailed(
                f"Frank Energie rate limit, retry after {getattr(err, 'retry_after', None)}"
            ) from err
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Error talking to Frank Energie: {err}") from err
        finally:
            # Every renewal issues a new refresh token, so save it even when this update
            # failed later on: otherwise a restart would use a token that is already replaced.
            self._persist_tokens()

        day_today = parse_day_usage(raw_today)
        day_yesterday = parse_day_usage(raw_yesterday)
        self._note_arrivals(today.isoformat(), day_today, now)
        self._note_arrivals(yesterday.isoformat(), day_yesterday, now)
        await self._save_arrivals(now)

        # Poll quickly while yesterday is still incomplete, slowly once it is all there.
        complete = all(
            (c := day_yesterday.category(k)) is None or c.data_slots >= 23
            for k in ("electricity", "gas")
        ) and day_yesterday.electricity is not None
        self.update_interval = UPDATE_INTERVAL_COMPLETE if complete else UPDATE_INTERVAL_WAITING

        return InsightsData(
            today=day_today,
            yesterday=day_yesterday,
            costs_delta=parse_costs_delta(raw_delta),
            day=today.isoformat(),
            yesterday_date=yesterday.isoformat(),
            arrivals=self._arrivals,
            raw={
                "usage_today": raw_today,
                "usage_yesterday": raw_yesterday,
                "costs_delta": raw_delta,
            },
        )

    def _note_arrivals(self, day: str, usage: DayUsage, now: datetime) -> None:
        """Remember when data for a day first showed up, and when it was complete."""
        for key in CATEGORIES:
            cat = usage.category(key)
            if cat is None or cat.data_slots == 0:
                continue
            entry = self._arrivals.setdefault(day, {}).setdefault(key, {})
            entry.setdefault("first_seen", now.isoformat())
            entry["slots"] = str(cat.data_slots)
            if cat.data_slots >= 23 and "complete_seen" not in entry:
                entry["complete_seen"] = now.isoformat()

    async def _save_arrivals(self, now: datetime) -> None:
        cutoff = (now.date() - timedelta(days=KEEP_DAYS)).isoformat()
        for day in [d for d in self._arrivals if d < cutoff]:
            del self._arrivals[day]
        self._store.async_delay_save(lambda: {"arrivals": self._arrivals}, 30)

    def _persist_tokens(self) -> None:
        """Save renewed tokens, so a restart does not need a new login."""
        persist_tokens(self.hass, self.config_entry, self.client)


def persist_tokens(hass: HomeAssistant, entry: ConfigEntry | None, client: TodayClient) -> None:
    """Store renewed tokens in the config entry (shared by all coordinators)."""
    auth = getattr(client, "_auth", None)
    if auth is None or entry is None:
        return
    new = {CONF_AUTH_TOKEN: auth.authToken, CONF_REFRESH_TOKEN: auth.refreshToken}
    if any(entry.data.get(k) != v for k, v in new.items()):
        hass.config_entries.async_update_entry(entry, data={**entry.data, **new})
