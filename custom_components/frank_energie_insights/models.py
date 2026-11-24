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
from datetime import UTC, datetime, timedelta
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
    """How many hourly readings Frank has for a day (`actualAndExpectedMeterReadings`).

    Verified against the live API: both fields are plain counts (for example 48 for a full
    day with electricity and gas), and 0 for a day that has not been processed yet.
    """

    actual: int = 0
    expected: int = 0
    completeness: float | None = None


def parse_meter_readings(raw: Any) -> MeterReadings:
    """Parse the `actualAndExpectedMeterReadings` object."""
    if not isinstance(raw, dict):
        return MeterReadings()

    def count(key: str) -> int:
        value = raw.get(key)
        if isinstance(value, list):  # tolerate a list form
            return sum(1 for v in value if v is not None)
        number = _num(value)
        return int(number) if number is not None else 0

    return MeterReadings(
        actual=count("actualHourReadings"),
        expected=count("expectedHourReadings"),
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


@dataclass(frozen=True)
class CostsDeltaItem:
    """Expected and actual cost of one day."""

    date: str | None
    expected: float | None
    actual: float | None


@dataclass(frozen=True)
class CostsDelta:
    """Expected versus actual costs over a period (`costsDelta`)."""

    expected_total: float | None = None
    actual_total: float | None = None
    completeness: float | None = None
    gas_excluded: bool | None = None
    items: tuple[CostsDeltaItem, ...] = ()

    @property
    def difference(self) -> float | None:
        """Actual minus expected; positive means you spent more than expected."""
        if self.expected_total is None or self.actual_total is None:
            return None
        return round(self.actual_total - self.expected_total, 4)

    @property
    def last_date(self) -> str | None:
        """The latest day in the period that has an actual cost."""
        dates = [i.date for i in self.items if i.date and i.actual is not None]
        return max(dates) if dates else None


def parse_costs_delta(raw: Any) -> CostsDelta:
    """Parse the `costsDelta` object."""
    if not isinstance(raw, dict):
        return CostsDelta()
    items = tuple(
        CostsDeltaItem(date=i.get("date"), expected=_num(i.get("expectedCosts")), actual=_num(i.get("actualCosts")))
        for i in (raw.get("items") or [])
        if isinstance(i, dict)
    )
    gas_excluded = raw.get("gasExcluded")
    return CostsDelta(
        expected_total=_num(raw.get("expectedCostsTotal")),
        actual_total=_num(raw.get("actualCostsTotal")),
        completeness=_num(raw.get("meterReadingDayCompleteness")),
        gas_excluded=gas_excluded if isinstance(gas_excluded, bool) else None,
        items=items,
    )


def site_label(site: dict[str, Any]) -> str:
    """Readable name for a site; Frank returns addressFormatted as a list of lines."""
    raw = (site.get("address") or {}).get("addressFormatted")
    if isinstance(raw, (list, tuple)):
        raw = ", ".join(str(p) for p in raw if p)
    return str(raw) if raw else str(site.get("reference") or "Frank Energie")



# ---------------------------------------------------------------------------
# Account-level data: invoices, invoicing volumes, month summary, price resolution,
# contract and smart feed-in / PV. All fields are treated as optional.
# ---------------------------------------------------------------------------


def _f(value: Any) -> float | None:
    """Number or None (also accepts numeric strings)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


@dataclass
class Invoice:
    """One invoice (or advance-payment term) as listed by Frank."""

    id: str | None
    date: str | None
    description: str | None
    start_date: str | None
    total: float | None


def _invoice(raw: Any) -> Invoice | None:
    if not isinstance(raw, dict):
        return None
    return Invoice(
        id=raw.get("id"),
        date=raw.get("invoiceDate"),
        description=raw.get("periodDescription"),
        start_date=raw.get("startDate"),
        total=_f(raw.get("totalAmount")),
    )


@dataclass
class Invoices:
    """Previous, current and upcoming invoice plus the full list."""

    previous: Invoice | None = None
    current: Invoice | None = None
    upcoming: Invoice | None = None
    all: list[Invoice] = field(default_factory=list)


def parse_invoices(raw: Any) -> Invoices:
    if not isinstance(raw, dict):
        return Invoices()
    items = raw.get("allInvoices")
    return Invoices(
        previous=_invoice(raw.get("previousPeriodInvoice")),
        current=_invoice(raw.get("currentPeriodInvoice")),
        upcoming=_invoice(raw.get("upcomingPeriodInvoice")),
        all=[i for i in (_invoice(x) for x in items) if i] if isinstance(items, list) else [],
    )


@dataclass
class VolumeSetting:
    """Yearly volume used for the advance payment, for one category."""

    grid_operator_volume: float | None
    invoicing_volume: float | None
    unit: str | None
    max_deviation_range: float | None
    min_volume: float | None


@dataclass
class InvoicingVolumes:
    can_be_updated_from: str | None = None
    categories: dict[str, VolumeSetting] = field(default_factory=dict)


def parse_invoicing_volumes(raw: Any) -> InvoicingVolumes:
    if not isinstance(raw, dict):
        return InvoicingVolumes()
    cats: dict[str, VolumeSetting] = {}
    for key, src in (("electricity", "electricity"), ("gas", "gas"), ("feed_in", "feedIn")):
        c = raw.get(src)
        if isinstance(c, dict):
            cats[key] = VolumeSetting(
                grid_operator_volume=_f(c.get("gridOperatorVolume")),
                invoicing_volume=_f(c.get("invoicingVolume")),
                unit=c.get("unit"),
                max_deviation_range=_f(c.get("maxDeviationRange")),
                min_volume=_f(c.get("minVolume")),
            )
    return InvoicingVolumes(raw.get("canBeUpdatedFrom"), cats)


@dataclass
class PriceResolution:
    """Whether the contract is priced per hour or per quarter hour."""

    active: str | None = None
    available: list[str] = field(default_factory=list)
    change_possible: bool | None = None
    upcoming: str | None = None
    upcoming_effective: str | None = None


def parse_price_resolution(raw: Any) -> PriceResolution:
    if not isinstance(raw, dict):
        return PriceResolution()
    opts = raw.get("availableOptions")
    return PriceResolution(
        active=raw.get("activeOption"),
        available=[o for o in opts if isinstance(o, str)] if isinstance(opts, list) else [],
        change_possible=raw.get("isChangeRequestPossible"),
        upcoming=raw.get("upcomingChange"),
        upcoming_effective=raw.get("upcomingChangeEffectiveDate"),
    )


@dataclass
class Contract:
    """Contract facts of one connection (no personal data)."""

    connection_id: str | None = None
    segment: str | None = None
    status: str | None = None
    contract_status: str | None = None
    contract_type: str | None = None
    product_name: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    grid_operator: str | None = None
    meter_type: str | None = None
    estimated_feed_in: float | None = None
    first_reading: str | None = None
    last_reading: str | None = None


@dataclass
class Account:
    """Account-level facts that are not personal data."""

    advance_payment: float | None = None
    country: str | None = None
    connections: list[Contract] = field(default_factory=list)


def parse_account(raw: Any) -> Account:
    me = raw.get("me") if isinstance(raw, dict) else None
    if not isinstance(me, dict):
        return Account()
    conns: list[Contract] = []
    for c in me.get("connections") or []:
        if not isinstance(c, dict):
            continue
        contract = ((c.get("externalDetails") or {}).get("contract")) or {}
        conns.append(
            Contract(
                connection_id=c.get("connectionId"),
                segment=c.get("segment"),
                status=c.get("status"),
                contract_status=c.get("contractStatus"),
                contract_type=contract.get("contractType"),
                product_name=contract.get("productName"),
                start_date=contract.get("startDate"),
                end_date=contract.get("endDate"),
                grid_operator=(c.get("externalDetails") or {}).get("gridOperator"),
                meter_type=c.get("meterType"),
                estimated_feed_in=_f(c.get("estimatedFeedIn")),
                first_reading=c.get("firstMeterReadingDate"),
                last_reading=c.get("lastMeterReadingDate"),
            )
        )
    return Account(_f(me.get("advancedPaymentAmount")), me.get("countryCode"), conns)


@dataclass
class PvSystem:
    id: str | None
    brand: str | None
    provider: str | None
    onboarding_status: str | None
    steering_status: str | None


@dataclass
class PvSummary:
    first_session_date: str | None = None
    last_session_date: str | None = None
    operational_status: str | None = None
    steering_status: str | None = None
    total_result: float | None = None


def parse_pv_systems(raw: Any) -> list[PvSystem]:
    if not isinstance(raw, list):
        return []
    return [
        PvSystem(
            x.get("id"),
            x.get("brand"),
            x.get("provider"),
            x.get("onboardingStatus"),
            x.get("steeringStatus"),
        )
        for x in raw
        if isinstance(x, dict)
    ]


def parse_pv_summary(raw: Any) -> PvSummary:
    if not isinstance(raw, dict):
        return PvSummary()
    return PvSummary(
        raw.get("firstSessionDate"),
        raw.get("lastSessionDate"),
        raw.get("operationalStatus"),
        raw.get("steeringStatus"),
        _f(raw.get("totalResult")),
    )


@dataclass
class FeedInSession:
    date: str | None
    result: float | None
    bonus: float | None
    status: str | None


@dataclass
class FeedInMonth:
    """Smart feed-in result of a period (default: this month)."""

    period_start: str | None = None
    period_end: str | None = None
    generated: float | None = None
    generated_estimate: float | None = None
    injected: float | None = None
    savings: float | None = None
    bonus: float | None = None
    sessions: list[FeedInSession] = field(default_factory=list)

    @property
    def result(self) -> float | None:
        """Savings plus bonus, when both are known."""
        if self.savings is None and self.bonus is None:
            return None
        return (self.savings or 0.0) + (self.bonus or 0.0)


def parse_feed_in_month(raw: Any) -> FeedInMonth:
    if not isinstance(raw, dict):
        return FeedInMonth()
    sess = raw.get("sessions")
    return FeedInMonth(
        period_start=raw.get("periodStartDate"),
        period_end=raw.get("periodEndDate"),
        generated=_f(raw.get("periodGeneratedVolume")),
        generated_estimate=_f(raw.get("periodGeneratedVolumeEstimate")),
        injected=_f(raw.get("periodInjectedVolume")),
        savings=_f(raw.get("periodSavings")),
        bonus=_f(raw.get("periodBonus")),
        sessions=[
            FeedInSession(s.get("date"), _f(s.get("result")), _f(s.get("bonus")), s.get("status"))
            for s in sess
            if isinstance(s, dict)
        ]
        if isinstance(sess, list)
        else [],
    )


@dataclass
class AveragePrices:
    """Weighted average price of one day per category (EUR per unit)."""

    per_unit: dict[str, str | None] = field(default_factory=dict)
    market: dict[str, float | None] = field(default_factory=dict)
    market_plus: dict[str, float | None] = field(default_factory=dict)
    all_in: dict[str, float | None] = field(default_factory=dict)
    hourly: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


def parse_average_prices(raw: Any) -> AveragePrices:
    out = AveragePrices()
    if not isinstance(raw, dict):
        return out
    for key, src in (("electricity", "electricity"), ("gas", "gas"), ("feed_in", "feedIn")):
        c = raw.get(src)
        if isinstance(c, dict):
            out.per_unit[key] = c.get("perUnit")
            out.market[key] = _f(c.get("averageMarketPrice"))
            out.all_in[key] = _f(c.get("averageAllInPrice"))
            out.market_plus[key] = _f(c.get("averageMarketPricePlus"))
            items = c.get("items")
            out.hourly[key] = [
                {
                    "start": i.get("from"),
                    "market_plus": _f(i.get("averageMarketPricePlus")),
                    "all_in": _f(i.get("averageAllInPrice")),
                }
                for i in (items if isinstance(items, list) else [])
                if isinstance(i, dict) and i.get("from")
            ]
    return out


# ---------------------------------------------------------------------------
# Prices (customer market prices per slot, electricity and gas)
# ---------------------------------------------------------------------------


@dataclass
class PricePoint:
    """One price slot. ``all_in`` is what the customer pays (incl. markup and taxes)."""

    start: datetime
    end: datetime
    market: float | None
    market_plus: float | None
    all_in: float | None
    resolution: str | None = None


def _dt(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def parse_price_points(raw: Any) -> list[PricePoint]:
    """Parse a list of price slots; slots without a valid time range are dropped."""
    out: list[PricePoint] = []
    if not isinstance(raw, list):
        return out
    for x in raw:
        if not isinstance(x, dict):
            continue
        start, end = _dt(x.get("from")), _dt(x.get("till"))
        if start is None or end is None:
            continue
        out.append(
            PricePoint(
                start,
                end,
                _f(x.get("marketPrice")),
                _f(x.get("marketPricePlus")),
                _f(x.get("allInPrice")),
                x.get("resolution"),
            )
        )
    return sorted(out, key=lambda p: p.start)


@dataclass
class Prices:
    """Slots for a few days, per category."""

    electricity: list[PricePoint] = field(default_factory=list)
    gas: list[PricePoint] = field(default_factory=list)

    def slots(self, key: str) -> list[PricePoint]:
        return self.electricity if key == "electricity" else self.gas


def parse_prices(*raws: Any) -> Prices:
    """Merge several MarketPrices answers (e.g. today and tomorrow) into one list per category."""
    seen: dict[str, dict[datetime, PricePoint]] = {"electricity": {}, "gas": {}}
    for raw in raws:
        if not isinstance(raw, dict):
            continue
        for key, src in (("electricity", "electricityPrices"), ("gas", "gasPrices")):
            for p in parse_price_points(raw.get(src)):
                seen[key][p.start] = p
    return Prices(
        electricity=sorted(seen["electricity"].values(), key=lambda p: p.start),
        gas=sorted(seen["gas"].values(), key=lambda p: p.start),
    )


def price_at(points: list[PricePoint], moment: datetime) -> PricePoint | None:
    """The slot that contains ``moment``."""
    for p in points:
        if p.start <= moment < p.end:
            return p
    return None


def price_after(points: list[PricePoint], moment: datetime) -> PricePoint | None:
    """The first slot that starts after the current one."""
    cur = price_at(points, moment)
    after = [p for p in points if cur is not None and p.start >= cur.end]
    return after[0] if after else None


def day_slots(points: list[PricePoint], day_start: datetime, day_end: datetime) -> list[PricePoint]:
    """Slots that start within [day_start, day_end)."""
    return [p for p in points if day_start <= p.start < day_end and p.all_in is not None]


# ---------------------------------------------------------------------------
# Smaller account facts
# ---------------------------------------------------------------------------


@dataclass
class TariffComponents:
    """Per-kWh components of the current electricity price (from the customer price slots)."""

    market: float | None = None
    market_tax: float | None = None
    markup: float | None = None
    energy_tax: float | None = None

    @property
    def total(self) -> float | None:
        parts = (self.market, self.market_tax, self.markup, self.energy_tax)
        return None if any(p is None for p in parts) else round(sum(parts), 5)  # type: ignore[arg-type]


def parse_tariff_components(raw: Any, moment: datetime) -> TariffComponents:
    """Components of the slot containing ``moment`` in a SessionPrices-style answer."""
    items = None
    if isinstance(raw, dict):
        items = raw.get("electricityPrices")
    if not isinstance(items, list):
        return TariffComponents()
    for x in items:
        if not isinstance(x, dict):
            continue
        start, end = _dt(x.get("from")), _dt(x.get("till"))
        if start and end and start <= moment < end:
            return TariffComponents(
                _f(x.get("marketPrice")),
                _f(x.get("marketPriceTax")),
                _f(x.get("consumptionSourcingMarkupPrice")),
                _f(x.get("energyTax")),
            )
    return TariffComponents()


@dataclass
class InboxMessage:
    id: str | None
    title: str | None
    body: str | None
    status: str | None
    created: str | None

    @property
    def unread(self) -> bool:
        return (self.status or "").upper() in ("UNREAD", "NEW")


def parse_inbox_messages(raw: Any) -> list[InboxMessage]:
    if not isinstance(raw, list):
        return []
    return [
        InboxMessage(x.get("id"), x.get("title"), x.get("body"), x.get("status"), x.get("createdAt"))
        for x in raw
        if isinstance(x, dict) and x.get("id")
    ]


@dataclass
class Inbox:
    total: int | None = None
    unread: int | None = None
    messages: list[InboxMessage] = field(default_factory=list)
    notice_active: bool | None = None
    notice_title: str | None = None
    notice_message: str | None = None


def parse_inbox(stats: Any, notice: Any) -> Inbox:
    out = Inbox()
    if isinstance(stats, dict):
        t, u = _f(stats.get("totalMessages")), _f(stats.get("unreadMessages"))
        out.total = int(t) if t is not None else None
        out.unread = int(u) if u is not None else None
    if isinstance(notice, dict):
        out.notice_active = notice.get("active") if isinstance(notice.get("active"), bool) else None
        out.notice_title = notice.get("title")
        out.notice_message = notice.get("message")
    return out


@dataclass
class Certificates:
    trees: int = 0
    tree_certificates: int = 0
    ere_status: str | None = None
    ere_activated: bool | None = None
    ere_lifetime_eur: float | None = None


def parse_certificates(trees: Any, ere: Any) -> Certificates:
    out = Certificates()
    if isinstance(trees, list):
        out.tree_certificates = len([t for t in trees if isinstance(t, dict)])
        out.trees = int(sum(_f(t.get("treesAmount")) or 0 for t in trees if isinstance(t, dict)))
    if isinstance(ere, dict):
        out.ere_status = ere.get("status")
        out.ere_activated = ere.get("isActivated") if isinstance(ere.get("isActivated"), bool) else None
        out.ere_lifetime_eur = _f(ere.get("lifetimeRealizedNetEur"))
    return out


@dataclass
class LoginDevice:
    id: str | None
    name: str | None
    platform: str | None
    app_version: str | None
    last_active: str | None
    current: bool


def parse_login_devices(raw: Any) -> list[LoginDevice]:
    if not isinstance(raw, list):
        return []
    return [
        LoginDevice(
            x.get("id"),
            x.get("deviceName"),
            x.get("platform"),
            x.get("appVersion"),
            x.get("lastActiveAt"),
            bool(x.get("isCurrentDevice")),
        )
        for x in raw
        if isinstance(x, dict)
    ]


@dataclass
class MeterExport:
    id: str | None
    segment: str | None
    period: str | None
    status: str | None
    created: str | None
    filename: str | None


def parse_meter_exports(raw: Any) -> list[MeterExport]:
    if not isinstance(raw, list):
        return []
    return [
        MeterExport(
            x.get("id"), x.get("segment"), x.get("period"), x.get("status"),
            x.get("createdAt"), x.get("filename"),
        )
        for x in raw
        if isinstance(x, dict)
    ]


# ---------------------------------------------------------------------------
# Which smart features the account has (used to decide what to poll)
# ---------------------------------------------------------------------------

FEATURES = ("feed_in", "trading", "charging", "hvac", "pools")


@dataclass
class Feature:
    activated: bool | None = None
    available_in_country: bool | None = None
    available_on_site: bool | None = None

    @property
    def state(self) -> str | None:
        """active / available / not_available (None when unknown)."""
        if self.activated:
            return "active"
        if self.available_in_country is None and self.available_on_site is None:
            return None
        return "available" if (self.available_in_country and self.available_on_site) else "not_available"


def parse_feature(raw: Any) -> Feature:
    if not isinstance(raw, dict):
        return Feature()
    b = lambda k: raw.get(k) if isinstance(raw.get(k), bool) else None  # noqa: E731
    return Feature(b("isActivated"), b("isAvailableInCountry"), b("isAvailableOnSite"))


# ---------------------------------------------------------------------------
# Invoice helpers (file names, kind)
# ---------------------------------------------------------------------------


def is_credit(invoice: Invoice) -> bool:
    """A negative total is a discount/credit invoice (the app calls these 'kortingsfactuur')."""
    return invoice.total is not None and invoice.total < 0


def invoice_filename(invoice: Invoice) -> str:
    """A readable, filesystem-safe file name, e.g. ``Frank-factuur-2026-10-11-November-2026.pdf``."""
    import re

    kind = "kortingsfactuur" if is_credit(invoice) else "factuur"
    day = (invoice.date or invoice.start_date or "")[:10] or "onbekend"
    period = re.sub(r"[^A-Za-z0-9]+", "-", invoice.description or "").strip("-")
    parts = ["Frank", kind, day] + ([period] if period else [])
    return "-".join(parts) + ".pdf"


# ---------------------------------------------------------------------------
# Price level (cheap / normal / expensive) and hourly series for charts
# ---------------------------------------------------------------------------


def price_levels(points: list[PricePoint]) -> dict[datetime, str]:
    """Classify each slot as low / normal / high using the terciles of the given slots."""
    values = sorted(p.all_in for p in points if p.all_in is not None)
    if len(values) < 3:
        return {p.start: "normal" for p in points}
    low = values[len(values) // 3]
    high = values[(2 * len(values)) // 3]
    out: dict[datetime, str] = {}
    for p in points:
        if p.all_in is None:
            continue
        out[p.start] = "low" if p.all_in < low else "high" if p.all_in >= high else "normal"
    return out


# ---------------------------------------------------------------------------
# Cheapest window
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PriceWindow:
    """A run of consecutive slots and its average price."""

    start: datetime
    end: datetime
    average: float


def cheapest_window(
    points: list[PricePoint], hours: float, not_before: datetime | None = None, *, expensive: bool = False
) -> PriceWindow | None:
    """The cheapest (or most expensive) run of consecutive slots covering at least ``hours``.

    Slots may be hourly or quarter-hourly; a window must be gap-free. Only windows that have not ended before
    ``not_before`` are considered, so this answers "when should I run it next".
    """
    slots = sorted((p for p in points if p.all_in is not None), key=lambda p: p.start)
    need = timedelta(hours=hours)
    best: PriceWindow | None = None
    for i in range(len(slots)):
        total = timedelta()
        weighted = 0.0
        j = i
        while j < len(slots) and total < need:
            if j > i and slots[j].start != slots[j - 1].end:
                break  # a gap: not a continuous window
            length = slots[j].end - slots[j].start
            total += length
            weighted += slots[j].all_in * length.total_seconds()  # type: ignore[operator]
            j += 1
        if total < need:
            continue
        window = PriceWindow(slots[i].start, slots[j - 1].end, weighted / total.total_seconds())
        if not_before is not None and window.end <= not_before:
            continue
        if best is None or (window.average > best.average if expensive else window.average < best.average):
            best = window
    return best


# ---------------------------------------------------------------------------
# More account facts the app shows: rewards, grid congestion, PV details, brands, links, feed-in day
# ---------------------------------------------------------------------------


@dataclass
class Rewards:
    friends: int | None = None
    connections: int | None = None
    accepted: list[dict[str, Any]] = field(default_factory=list)
    upcoming: list[dict[str, Any]] = field(default_factory=list)


def _rewards(items: Any) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        return []
    return [
        {
            "discount": _f(x.get("awardedDiscount")),
            "trees": _f(x.get("awardedTreesAmount")),
            "accepted_on": x.get("acceptedOn"),
            "available_on": x.get("availableForAcceptanceOn"),
        }
        for x in items
        if isinstance(x, dict)
    ]


def parse_rewards(raw: Any) -> Rewards:
    if not isinstance(raw, dict):
        return Rewards()
    f, c = _f(raw.get("activeFriendsCount")), _f(raw.get("activeConnectionsCount"))
    return Rewards(
        int(f) if f is not None else None,
        int(c) if c is not None else None,
        _rewards(raw.get("acceptedRewards")),
        _rewards(raw.get("upcomingRewards")),
    )


def parse_congestion_consent(raw: Any) -> str | None:
    """consented / not_consented / not_eligible (None when unknown)."""
    if not isinstance(raw, dict):
        return None
    if raw.get("isEligible") is False or raw.get("isAvailableInCountry") is False:
        return "not_eligible"
    if raw.get("hasConsented") is True:
        return "consented"
    return "not_consented" if raw.get("hasConsented") is False else None


@dataclass
class PanelGroup:
    position: str | None
    azimuth: float | None
    tilt: float | None
    capacity_kwp: float | None
    annual_kwh: float | None
    panel_count: int | None


def parse_panel_groups(raw: Any) -> list[PanelGroup]:
    groups = raw.get("SmartPvSystemPanelGroups") if isinstance(raw, dict) else None
    if not isinstance(groups, list):
        return []
    out = []
    for g in groups:
        if not isinstance(g, dict):
            continue
        n = _f(g.get("panelCount"))
        out.append(
            PanelGroup(
                g.get("position"),
                _f(g.get("azimuth")),
                _f(g.get("tilt")),
                _f(g.get("capacityKwp")),
                _f(g.get("annualKwh")),
                int(n) if n is not None else None,
            )
        )
    return out


def parse_brands(raw: Any) -> list[dict[str, Any]]:
    """Brands that can be connected: brand, how (connect mode) and through which provider."""
    if not isinstance(raw, list):
        return []
    return sorted(
        (
            {"brand": x.get("brand"), "mode": x.get("connectMode"), "provider": x.get("provider")}
            for x in raw
            if isinstance(x, dict) and x.get("brand")
        ),
        key=lambda b: str(b["brand"]).lower(),
    )


def parse_connect_requests(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    return [
        {"id": x.get("id"), "brand": x.get("brand"), "status": x.get("status"), "error": x.get("error")}
        for x in raw
        if isinstance(x, dict)
    ]


def parse_links(*raws: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in raws:
        if isinstance(raw, list):
            out += [
                {"label": x.get("label"), "subtitle": x.get("subtitle"), "url": x.get("url"), "icon": x.get("icon")}
                for x in raw
                if isinstance(x, dict) and x.get("url")
            ]
    return out


@dataclass
class FeedInDay:
    """One smart feed-in session (a day) with its price/volume intervals."""

    date: str | None = None
    status: str | None = None
    generated: float | None = None
    injected: float | None = None
    savings: float | None = None
    bonus: float | None = None
    price_type: str | None = None
    intervals: list[dict[str, Any]] = field(default_factory=list)

    @property
    def result(self) -> float | None:
        if self.savings is None and self.bonus is None:
            return None
        return (self.savings or 0.0) + (self.bonus or 0.0)


def parse_feed_in_day(raw: Any) -> FeedInDay:
    if not isinstance(raw, dict):
        return FeedInDay()
    iv = raw.get("intervals")
    return FeedInDay(
        raw.get("date"),
        raw.get("status"),
        _f(raw.get("generatedVolume")),
        _f(raw.get("injectedVolume")),
        _f(raw.get("savings")),
        _f(raw.get("bonus")),
        raw.get("intervalPriceType"),
        [
            {"start": i.get("intervalStart"), "generated": _f(i.get("generatedVolume")), "price": _f(i.get("price"))}
            for i in (iv if isinstance(iv, list) else [])
            if isinstance(i, dict) and i.get("intervalStart")
        ],
    )


def parse_volume_history(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out = []
    for x in raw:
        if not isinstance(x, dict):
            continue
        out.append(
            {
                "submitted_at": x.get("submittedAt"),
                "status": x.get("status"),
                **{
                    k: (_f((x.get(src) or {}).get("invoicingVolume")) if isinstance(x.get(src), dict) else None)
                    for k, src in (("electricity", "electricity"), ("gas", "gas"), ("feed_in", "feedIn"))
                },
            }
        )
    return out
