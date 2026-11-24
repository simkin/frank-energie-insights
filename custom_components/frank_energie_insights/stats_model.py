"""Hourly usage and costs as long-term statistics rows (pure, no Home Assistant imports).

Frank delivers a day's usage a day late, in hourly (or quarter-hourly) slots. Home Assistant's Energy dashboard needs
cumulative ``sum`` statistics per hour, so the slots are aggregated per hour and accumulated on top of a base sum.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from .models import CategoryUsage, DayUsage

# key, category, field, unit, english name, device class of the quantity (for unit_class)
SERIES: tuple[tuple[str, str, str, str, str], ...] = (
    ("electricity_consumption", "electricity", "usage", "kWh", "Electricity consumption"),
    ("electricity_cost", "electricity", "cost", "EUR", "Electricity cost"),
    ("gas_consumption", "gas", "usage", "m³", "Gas consumption"),
    ("gas_cost", "gas", "cost", "EUR", "Gas cost"),
    ("feed_in_return", "feed_in", "usage", "kWh", "Electricity fed back"),
    ("feed_in_revenue", "feed_in", "cost", "EUR", "Feed-in revenue"),
)


@dataclass(frozen=True)
class Row:
    """One statistics row: the hour, the value of that hour and the running total."""

    start: datetime
    value: float
    total: float


def floor_hour(moment: datetime) -> datetime:
    """The start of the hour, in UTC."""
    return moment.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def hourly_values(category: CategoryUsage | None, field: str) -> dict[datetime, float]:
    """Sum the slots of a category per hour. Slots without usage (not delivered yet) are skipped.

    ``field`` is ``usage`` or ``cost`` (final cost, otherwise Frank's provisional estimate). Revenue is a positive number.
    """
    out: dict[datetime, float] = {}
    if category is None:
        return out
    for item in category.items:
        if item.start is None or not item.has_usage:
            continue
        value = item.usage if field == "usage" else item.best_cost
        if value is None:
            continue
        hour = floor_hour(item.start)
        out[hour] = out.get(hour, 0.0) + abs(value)
    return out


def merge_days(days: Iterable[DayUsage], category: str, field: str) -> dict[datetime, float]:
    """Hourly values of several days for one category and field."""
    merged: dict[datetime, float] = {}
    for day in days:
        merged.update(hourly_values(day.category(category), field))
    return merged


def accumulate(values: dict[datetime, float], base_sum: float = 0.0, *, not_before: datetime | None = None) -> list[Row]:
    """Rows in time order with a running total that continues from ``base_sum``."""
    total = base_sum
    rows: list[Row] = []
    for start in sorted(values):
        if not_before is not None and start < not_before:
            continue
        total += values[start]
        rows.append(Row(start, round(values[start], 6), round(total, 6)))
    return rows


def days_to_import(
    today: date, last_imported: date | None, backfill_days: int, recheck_days: int = 3
) -> list[date]:
    """Which days to (re)fetch: from the first missing day, always re-checking the last few days
    (provisional costs become final later), up to yesterday. Today has no data at Frank."""
    yesterday = today - timedelta(days=1)
    oldest_allowed = today - timedelta(days=max(1, backfill_days))
    if last_imported is None:
        first = oldest_allowed
    else:
        first = max(oldest_allowed, last_imported - timedelta(days=recheck_days - 1))
    first = min(first, yesterday)
    return [first + timedelta(days=n) for n in range((yesterday - first).days + 1)]
