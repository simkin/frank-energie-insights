"""Pure data models and calculations for Frank Energie usage and costs.

No Home Assistant imports here, so this module can be tested on its own.

The shapes follow the GraphQL operations of the official Frank Energie app
(`PeriodUsageAndCosts`, `ActualAndExpectedMeterReadings`, `CurrentPeriodSummary`).
Every field is treated as optional: Frank publishes usage a while after the fact,
and costs only become final once the data has been invoiced. Until then the API
can give a provisional cost (`costsProvisional`) per hour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

CATEGORIES = ("electricity", "gas", "feedIn")


def _num(value: Any) -> float | None:
    """Return a float, or None for missing / non-numeric values."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _time(value: Any) -> datetime | None:
    """Parse an ISO timestamp (with Z or offset) into an aware datetime."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


@dataclass(frozen=True)
class UsageItem:
    """One slot (hour or quarter-hour) of usage and costs."""

    start: datetime | None
    end: datetime | None
    granularity: str | None
    usage: float | None
    cost: float | None
    cost_provisional: float | None

    @property
    def has_usage(self) -> bool:
        """True when Frank reported a usage figure for this slot."""
        return self.usage is not None

    @property
    def best_cost(self) -> float | None:
        """Final cost when available, otherwise the provisional estimate."""
        return self.cost if self.cost is not None else self.cost_provisional

    @property
    def is_provisional(self) -> bool:
        """True when only a provisional cost is known."""
        return self.cost is None and self.cost_provisional is not None


@dataclass(frozen=True)
class CategoryUsage:
    """Usage and costs of one category (electricity, gas or feed-in) for a day."""

    unit: str | None
    usage_total: float | None
    cost_total: float | None
    cost_total_provisional: float | None
    items: tuple[UsageItem, ...] = ()

    @property
    def usage(self) -> float:
        """Usage of the day so far, from the items when the total is missing."""
        if self.usage_total is not None:
            return self.usage_total
        return sum(i.usage for i in self.items if i.usage is not None)

    @property
    def cost(self) -> float:
        """Best known cost of the day so far (final where known, else provisional)."""
        hours = [i.best_cost for i in self.items if i.best_cost is not None]
        if hours:
            return sum(hours)
        if self.cost_total is not None:
            return self.cost_total
        return self.cost_total_provisional or 0.0

    @property
    def provisional_hours(self) -> int:
        """Number of slots that only have a provisional cost."""
        return sum(1 for i in self.items if i.is_provisional)

    @property
    def final_hours(self) -> int:
        """Number of slots with a final cost."""
        return sum(1 for i in self.items if i.cost is not None)

    @property
    def data_slots(self) -> int:
        """Number of slots with a usage figure."""
        return sum(1 for i in self.items if i.has_usage)

    @property
    def last_data_end(self) -> datetime | None:
        """End of the latest slot that has usage."""
        ends = [i.end for i in self.items if i.has_usage and i.end is not None]
        return max(ends) if ends else None


@dataclass(frozen=True)
class DayUsage:
    """Usage and costs of one day for all categories."""

    electricity: CategoryUsage | None = None
    gas: CategoryUsage | None = None
    feed_in: CategoryUsage | None = None

    def category(self, key: str) -> CategoryUsage | None:
        """Return a category by its key (`electricity`, `gas`, `feed_in`)."""
        return {"electricity": self.electricity, "gas": self.gas, "feed_in": self.feed_in}.get(key)

    @property
    def net_cost(self) -> float:
        """Electricity plus gas, minus feed-in revenue.

        Frank reports feed-in as a positive amount of revenue (verified against the
        'gains feed-in yesterday' sensor of the existing integration), so it is
        subtracted. Absolute value is used so a negative sign does not flip the result.
        """
        total = 0.0
        if self.electricity:
            total += self.electricity.cost
        if self.gas:
            total += self.gas.cost
        if self.feed_in:
            total -= abs(self.feed_in.cost)
        return total


def parse_category(raw: Any) -> CategoryUsage | None:
    """Parse one category block of `periodUsageAndCosts`."""
    if not isinstance(raw, dict):
        return None
    items = []
    for item in raw.get("items") or []:
        if not isinstance(item, dict):
            continue
        items.append(
            UsageItem(
                start=_time(item.get("from")),
                end=_time(item.get("till")),
                granularity=item.get("granularity"),
                usage=_num(item.get("usage")),
                cost=_num(item.get("costs")),
                cost_provisional=_num(item.get("costsProvisional")),
            )
        )
    return CategoryUsage(
        unit=raw.get("unit"),
        usage_total=_num(raw.get("usageTotal")),
        cost_total=_num(raw.get("costsTotal")),
        cost_total_provisional=_num(raw.get("costsTotalProvisional")),
        items=tuple(items),
    )


def parse_day_usage(raw: Any) -> DayUsage:
    """Parse the `periodUsageAndCosts` object into a `DayUsage`."""
    if not isinstance(raw, dict):
        return DayUsage()
    return DayUsage(
        electricity=parse_category(raw.get("electricity")),
        gas=parse_category(raw.get("gas")),
        feed_in=parse_category(raw.get("feedIn")),
    )


@dataclass(frozen=True)
class MeterReadings:
    """Hourly meter readings of a day (`actualAndExpectedMeterReadings`)."""

    actual: tuple[float | None, ...] = ()
    expected: tuple[float | None, ...] = ()
    completeness: float | None = None

    @property
    def actual_hours(self) -> int:
        """Number of hours with an actual reading."""
        return sum(1 for v in self.actual if v is not None)


def parse_meter_readings(raw: Any) -> MeterReadings:
    """Parse the `actualAndExpectedMeterReadings` object."""
    if not isinstance(raw, dict):
        return MeterReadings()

    def series(key: str) -> tuple[float | None, ...]:
        value = raw.get(key)
        return tuple(_num(v) for v in value) if isinstance(value, list) else ()

    return MeterReadings(
        actual=series("actualHourReadings"),
        expected=series("expectedHourReadings"),
        completeness=_num(raw.get("completenessPercentage")),
    )


@dataclass(frozen=True)
class PeriodSummary:
    """Usage of the running invoice period (`currentPeriodSummary`)."""

    start_date: str | None = None
    last_meter_reading_date: str | None = None
    completeness: float | None = None
    usage: dict[str, tuple[float | None, str | None]] = field(default_factory=dict)


def parse_period_summary(raw: Any) -> PeriodSummary:
    """Parse the `currentPeriodSummary` object."""
    if not isinstance(raw, dict):
        return PeriodSummary()
    usage: dict[str, tuple[float | None, str | None]] = {}
    for key, name in (("electricity", "electricity"), ("gas", "gas"), ("feedIn", "feed_in")):
        block = raw.get(key)
        if isinstance(block, dict):
            usage[name] = (_num(block.get("usage")), block.get("unit"))
    return PeriodSummary(
        start_date=raw.get("currentPeriodStartDate"),
        last_meter_reading_date=raw.get("lastMeterReadingDate"),
        completeness=_num(raw.get("meterReadingDayCompleteness")),
        usage=usage,
    )
