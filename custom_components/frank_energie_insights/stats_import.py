"""Import Frank's hourly usage and costs as long-term statistics, for the Energy dashboard.

Home Assistant keeps no history of Frank's numbers by itself (usage arrives a day late and is a total per hour), so
this writes *external statistics* (``frank_energie_insights:<series>_<site>``). They show up in the Energy dashboard's
pickers ("Frank electricity consumption" with "Frank electricity cost") and in the statistics graph card.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticData, StatisticMetaData
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    get_last_statistics,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from python_frank_energie.exceptions import (
    AuthException,
    AuthRequiredException,
    FrankEnergieException,
    RateLimitException,
)

from .const import DOMAIN
from .settings import CONF_IMPORT_STATS, CONF_STATS_DAYS, option
from .models import DayUsage, parse_day_usage
from .stats_model import SERIES, accumulate, days_to_import, merge_days

if TYPE_CHECKING:
    from .coordinator import FrankInsightsCoordinator

_LOGGER = logging.getLogger(__name__)
PAUSE = 0.4  # seconds between days when backfilling: friendly to Frank's rate limit

try:  # Home Assistant 2025.4+ describes the kind of statistic with mean_type
    from homeassistant.components.recorder.models import StatisticMeanType
except ImportError:  # pragma: no cover - older Home Assistant
    StatisticMeanType = None  # type: ignore[assignment,misc]

_META_KEYS = set(getattr(StatisticMetaData, "__annotations__", {}))
_UNIT_CLASS = {"kWh": "energy", "m³": "volume", "EUR": None}


def statistic_id(site_reference: str, key: str) -> str:
    """Stable id: tied to the delivery site, so removing and re-adding the entry keeps the history."""
    return f"{DOMAIN}:{key}_{hashlib.sha1(site_reference.encode()).hexdigest()[:6]}"  # noqa: S324 - not a secret


def _metadata(site: str, key: str, name: str, unit: str) -> StatisticMetaData:
    meta: dict[str, Any] = {
        "has_sum": True,
        "name": f"Frank {name}",
        "source": DOMAIN,
        "statistic_id": statistic_id(site, key),
        "unit_of_measurement": unit,
    }
    if StatisticMeanType is not None and "mean_type" in _META_KEYS:
        meta["mean_type"] = StatisticMeanType.NONE
    if "has_mean" in _META_KEYS and "mean_type" not in meta:
        meta["has_mean"] = False
    if "unit_class" in _META_KEYS:
        meta["unit_class"] = _UNIT_CLASS.get(unit)
    return meta  # type: ignore[return-value]


async def _last_start(hass: HomeAssistant, stat_id: str) -> datetime | None:
    """When the newest imported hour of a series starts (None when nothing was imported yet)."""
    rows = await get_instance(hass).async_add_executor_job(
        get_last_statistics, hass, 1, stat_id, True, {"sum"}
    )
    last = (rows.get(stat_id) or [None])[0]
    if not last:
        return None
    return dt_util.utc_from_timestamp(last["start"]) if isinstance(last["start"], (int, float)) else last["start"]


async def _sum_before(hass: HomeAssistant, stat_id: str, moment: datetime) -> float:
    """The running total just before ``moment`` (0 for a series that starts there)."""
    rows = await get_instance(hass).async_add_executor_job(
        lambda: statistics_during_period(
            hass, moment - timedelta(days=4), moment, {stat_id}, "hour", None, {"sum"}
        )
    )
    series = [r for r in rows.get(stat_id, []) if r.get("sum") is not None]
    return float(series[-1]["sum"]) if series else 0.0


async def async_sync(
    hass: HomeAssistant,
    coordinator: FrankInsightsCoordinator,
    *,
    backfill_days: int,
    full: bool = False,
) -> dict[str, Any]:
    """Fetch the missing days and (re)write the statistics. ``full`` ignores what was imported before."""
    client, site = coordinator.client, coordinator.site_reference
    today = dt_util.now().date()
    last_dates: list[date] = []
    if not full:
        for key, *_ in SERIES:
            last = await _last_start(hass, statistic_id(site, key))
            if last is not None:
                last_dates.append(dt_util.as_local(last).date())
    last_imported = min(last_dates) if len(last_dates) == len(SERIES) else None
    days = days_to_import(today, last_imported, backfill_days)

    fetched: list[DayUsage] = []
    note = None
    for day in days:
        try:
            fetched.append(parse_day_usage(await client.usage_for_day(site, day)))
        except (AuthException, AuthRequiredException, RateLimitException) as err:
            note = f"stopped at {day}: {type(err).__name__}"
            break
        except (FrankEnergieException, TimeoutError) as err:
            _LOGGER.debug("No usage for %s: %s", day, err)
        await asyncio.sleep(PAUSE)

    written: dict[str, int] = {}
    for key, category, field, unit, name in SERIES:
        values = merge_days(fetched, category, field)
        if not values:
            continue
        stat_id = statistic_id(site, key)
        base = await _sum_before(hass, stat_id, min(values))
        rows = accumulate(values, base)
        async_add_external_statistics(
            hass,
            _metadata(site, key, name, unit),
            [StatisticData(start=r.start, state=r.total, sum=r.total) for r in rows],
        )
        written[key] = len(rows)
    result = {
        "days_fetched": len(fetched),
        "first_day": days[0].isoformat() if days else None,
        "last_day": days[-1].isoformat() if days else None,
        "rows": written,
        "note": note,
    }
    _LOGGER.info("Statistics import: %s", result)
    return result


async def async_run(hass: HomeAssistant, runtime: Any, *, days: int | None = None, full: bool = False) -> dict[str, Any]:
    """Run one import (one at a time) and remember that today's import is done."""
    entry = runtime.insights.config_entry
    async with runtime.stats_lock:
        result = await async_sync(
            hass,
            runtime.insights,
            backfill_days=days or option(entry.options, CONF_STATS_DAYS),
            full=full,
        )
        if not result.get("note"):
            runtime.stats_last_run = dt_util.now().date()
        return result


def schedule_if_due(hass: HomeAssistant, runtime: Any) -> None:
    """Start the daily import in the background once yesterday's numbers are there."""
    entry = runtime.insights.config_entry
    data = runtime.insights.data
    if (
        entry is None
        or not option(entry.options, CONF_IMPORT_STATS)
        or runtime.stats_lock.locked()
        or runtime.stats_last_run == dt_util.now().date()
        or data is None
        or data.yesterday.electricity is None
    ):
        return
    entry.async_create_background_task(hass, async_run(hass, runtime), f"{DOMAIN}_statistics")
