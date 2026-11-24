from datetime import UTC, datetime

from custom_components.frank_energie_insights.models import (
    DayUsage,
    parse_category,
    parse_costs_delta,
    parse_day_usage,
    parse_meter_readings,
    parse_period_summary,
)


def item(start_h, usage, costs=None, prov=None):
    return {
        "date": "2026-11-24",
        "from": f"2026-11-24T{start_h:02d}:00:00.000Z",
        "till": f"2026-11-24T{start_h + 1:02d}:00:00.000Z",
        "granularity": "HOUR",
        "usage": usage,
        "costs": costs,
        "costsProvisional": prov,
        "unit": "KWH",
    }


def test_final_and_provisional_costs_are_combined():
    cat = parse_category(
        {
            "unit": "KWH",
            "usageTotal": 1.5,
            "costsTotal": None,
            "costsTotalProvisional": None,
            "items": [item(0, 0.5, costs=0.10), item(1, 0.5, prov=0.20), item(2, 0.5, prov=0.30)],
        }
    )
    assert cat.usage == 1.5
    assert round(cat.cost, 4) == 0.60
    assert cat.final_hours == 1
    assert cat.provisional_hours == 2
    assert cat.data_slots == 3


def test_slots_without_usage_are_ignored_for_last_data():
    cat = parse_category(
        {"unit": "KWH", "items": [item(0, 0.4, costs=0.1), item(1, 0.3, prov=0.1), item(2, None), item(3, None)]}
    )
    assert cat.data_slots == 2
    assert cat.last_data_end == datetime(2026, 11, 24, 2, tzinfo=UTC)
    assert round(cat.usage, 3) == 0.7  # falls back to summing the items


def test_totals_used_when_no_items():
    cat = parse_category({"unit": "M3", "usageTotal": 2.0, "costsTotal": 3.76, "items": []})
    assert cat.cost == 3.76 and cat.usage == 2.0


def test_empty_and_garbage_inputs():
    assert parse_day_usage(None) == DayUsage()
    assert parse_day_usage({"electricity": "x"}).electricity is None
    cat = parse_category({"items": [None, 5, {"usage": "abc", "costs": True}]})
    assert cat.data_slots == 0 and cat.cost == 0.0


def test_net_cost_subtracts_feed_in_whatever_the_sign():
    day = parse_day_usage(
        {
            "electricity": {"items": [item(0, 1, costs=2.0)]},
            "gas": {"items": [item(0, 1, costs=1.0)]},
            "feedIn": {"items": [item(0, 1, costs=0.25)]},
        }
    )
    assert round(day.net_cost, 4) == 2.75
    day2 = parse_day_usage(
        {"electricity": {"items": [item(0, 1, costs=2.0)]}, "feedIn": {"items": [item(0, 1, costs=-0.25)]}}
    )
    assert round(day2.net_cost, 4) == 1.75


def test_net_cost_can_go_negative_with_solar_surplus():
    day = parse_day_usage(
        {"electricity": {"items": [item(0, 1, costs=0.1)]}, "feedIn": {"items": [item(0, 9, costs=1.4)]}}
    )
    assert day.net_cost < 0


def test_meter_readings_are_counts():
    # verified against the live API: plain counts, 0 for a day that has no data yet
    r = parse_meter_readings({"actualHourReadings": 48, "expectedHourReadings": 48, "completenessPercentage": 1})
    assert (r.actual, r.expected, r.completeness) == (48, 48, 1.0)
    assert parse_meter_readings({"actualHourReadings": 0}).actual == 0
    assert parse_meter_readings({"actualHourReadings": [1, None, 3]}).actual == 2  # tolerates a list
    assert parse_meter_readings(None).actual == 0


def test_costs_delta():
    delta = parse_costs_delta(
        {
            "expectedCostsTotal": 289.34,
            "actualCostsTotal": 321.27,
            "meterReadingDayCompleteness": 1,
            "gasExcluded": False,
            "items": [
                {"date": "2026-11-22", "expectedCosts": 12.0, "actualCosts": 13.0},
                {"date": "2026-11-23", "expectedCosts": 12.5, "actualCosts": None},
            ],
        }
    )
    assert delta.difference == 31.93
    assert delta.last_date == "2026-11-22"  # the 23rd has no actual cost yet
    assert delta.gas_excluded is False and len(delta.items) == 2
    empty = parse_costs_delta(None)
    assert empty.difference is None and empty.last_date is None


def test_period_summary():
    p = parse_period_summary(
        {
            "currentPeriodStartDate": "2026-11-01",
            "lastMeterReadingDate": "2026-11-23",
            "meterReadingDayCompleteness": 1,
            "electricity": {"unit": "KWH", "usage": 123.4},
            "gas": {"unit": "M3", "usage": 56},
            "feedIn": None,
        }
    )
    assert p.usage["electricity"] == (123.4, "KWH")
    assert "feed_in" not in p.usage
    assert p.last_meter_reading_date == "2026-11-23"
