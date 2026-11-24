from datetime import UTC, date, datetime, timedelta

from custom_components.frank_energie_insights import stats_model as s
from custom_components.frank_energie_insights.models import CategoryUsage, DayUsage, UsageItem

T0 = datetime(2026, 11, 23, 23, 0, tzinfo=UTC)


def item(offset_min, usage, cost=None, prov=None):
    st = T0 + timedelta(minutes=offset_min)
    return UsageItem(st, st + timedelta(minutes=60), "PT60M", usage, cost, prov)


def cat(*items):
    return CategoryUsage("kWh", None, None, None, tuple(items))


def test_hourly_values_sum_quarters_skip_missing_and_use_provisional():
    c = cat(item(0, 1.0, cost=0.5), item(60, 2.0, prov=0.9), item(120, None, cost=1.0), item(180, 0.5, cost=-0.2))
    assert s.hourly_values(c, "usage") == {T0: 1.0, T0 + timedelta(hours=1): 2.0, T0 + timedelta(hours=3): 0.5}
    cost = s.hourly_values(c, "cost")
    assert cost[T0 + timedelta(hours=1)] == 0.9 and cost[T0 + timedelta(hours=3)] == 0.2  # provisional used, revenue positive
    quarters = cat(item(0, 0.25), item(15, 0.25), item(30, 0.25), item(45, 0.25))
    assert s.hourly_values(quarters, "usage") == {T0: 1.0}
    assert s.hourly_values(None, "usage") == {}


def test_accumulate_continues_from_base_and_respects_not_before():
    vals = {T0 + timedelta(hours=h): 1.0 + h for h in range(3)}
    rows = s.accumulate(vals, base_sum=10.0)
    assert [r.total for r in rows] == [11.0, 13.0, 16.0] and [r.value for r in rows] == [1.0, 2.0, 3.0]
    assert [r.total for r in s.accumulate(vals, 10.0, not_before=T0 + timedelta(hours=1))] == [12.0, 15.0]
    assert s.accumulate({}, 5.0) == []


def test_merge_days_and_every_series_is_defined_once():
    d1 = DayUsage(electricity=cat(item(0, 1.0, cost=0.1)))
    d2 = DayUsage(electricity=cat(item(1440, 2.0, cost=0.2)), gas=None)
    assert len(s.merge_days([d1, d2], "electricity", "usage")) == 2 and s.merge_days([d1, d2], "gas", "usage") == {}
    keys = [x[0] for x in s.SERIES]
    assert len(keys) == len(set(keys)) == 6 and {x[1] for x in s.SERIES} == {"electricity", "gas", "feed_in"}


def test_days_to_import_first_run_incremental_and_edges():
    today = date(2026, 11, 24)
    first = s.days_to_import(today, None, 5)
    assert first[0] == date(2026, 11, 19) and first[-1] == date(2026, 11, 23) and len(first) == 5
    inc = s.days_to_import(today, date(2026, 11, 23), 60)
    assert inc == [date(2026, 11, 21), date(2026, 11, 22), date(2026, 11, 23)]  # re-checks the last 3 days
    assert s.days_to_import(today, date(2026, 11, 23), 2) == [date(2026, 11, 22), date(2026, 11, 23)]  # never older than the backfill window
    assert s.days_to_import(today, None, 0) == [date(2026, 11, 23)]  # at least yesterday
    assert s.days_to_import(today, date(2026, 11, 30), 10)[-1] == date(2026, 11, 23)  # never today or later
