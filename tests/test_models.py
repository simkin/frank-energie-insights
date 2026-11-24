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


def test_site_label_handles_address_lines_as_list():
    from custom_components.frank_energie_insights.models import site_label

    assert site_label({"reference": "r", "address": {"addressFormatted": ["Voorbeeldstraat 10", "1234 AB VOORBEELDSTAD"]}}) == "Voorbeeldstraat 10, 1234 AB VOORBEELDSTAD"
    assert site_label({"reference": "r", "address": {"addressFormatted": "Straat 1"}}) == "Straat 1"
    assert site_label({"reference": "r"}) == "r"


def test_invoices_and_volumes():
    from custom_components.frank_energie_insights.models import parse_invoices, parse_invoicing_volumes

    inv = parse_invoices(
        {
            "currentPeriodInvoice": {"id": "a", "invoiceDate": "2026-11-01", "periodDescription": "nov", "startDate": "2026-11-01", "totalAmount": 411.14},
            "upcomingPeriodInvoice": {"totalAmount": "537.83"},
            "allInvoices": [{"id": "x", "totalAmount": 1}, "junk"],
        }
    )
    assert inv.current.total == 411.14 and inv.upcoming.total == 537.83
    assert inv.previous is None and len(inv.all) == 1
    vol = parse_invoicing_volumes({"canBeUpdatedFrom": "2027-01-01", "feedIn": {"gridOperatorVolume": 3000, "invoicingVolume": 2500, "unit": "kWh"}, "gas": None})
    assert vol.categories["feed_in"].invoicing_volume == 2500 and "gas" not in vol.categories
    assert parse_invoices(None).current is None


def test_account_has_no_personal_fields_and_parses_contract():
    from custom_components.frank_energie_insights.models import parse_account

    acc = parse_account(
        {"me": {"advancedPaymentAmount": 250, "countryCode": "NL", "email": "x@y",
                "connections": [{"connectionId": "c1", "segment": "ELECTRICITY", "status": "ACTIVE",
                                 "externalDetails": {"contract": {"contractType": "DYNAMIC", "productName": "Marktprijs", "startDate": "2025-01-01"}}}]}}
    )
    assert acc.advance_payment == 250 and acc.connections[0].product_name == "Marktprijs"
    assert not hasattr(acc, "email")
    assert parse_account({}).connections == []


def test_feed_in_month_result_and_pv():
    from custom_components.frank_energie_insights.models import parse_feed_in_month, parse_pv_summary, parse_price_resolution

    m = parse_feed_in_month({"periodSavings": 12.5, "periodBonus": 1.25, "periodInjectedVolume": 100.0,
                             "sessions": [{"date": "2026-11-01", "result": 1.0, "bonus": 0.1, "status": "DONE"}, 3]})
    assert m.result == 13.75 and len(m.sessions) == 1
    assert parse_feed_in_month(None).result is None
    assert parse_pv_summary({"totalResult": 42, "operationalStatus": "OK"}).total_result == 42.0
    assert parse_price_resolution({"activeOption": "PT15M", "availableOptions": ["PT15M", "PT60M", 3]}).available == ["PT15M", "PT60M"]


def _slot(h, price, day=24):
    return {"from": f"2026-11-{day}T{h:02d}:00:00.000Z", "till": f"2026-11-{day}T{h+1:02d}:00:00.000Z",
            "marketPrice": price / 2, "marketPricePlus": price / 1.5, "allInPrice": price, "resolution": "PT60M"}


def test_prices_current_next_and_merge():
    from datetime import UTC, datetime
    from custom_components.frank_energie_insights import models as m

    p = m.parse_prices({"electricityPrices": [_slot(10, 0.30), _slot(11, 0.25), {"from": "bad"}], "gasPrices": [_slot(0, 1.1)]},
                       {"electricityPrices": [_slot(10, 0.20, day=25)]}, None)
    assert len(p.electricity) == 3 and len(p.gas) == 1
    now = datetime(2026, 11, 24, 10, 30, tzinfo=UTC)
    assert m.price_at(p.electricity, now).all_in == 0.30
    assert m.price_after(p.electricity, now).all_in == 0.25
    assert m.price_at(p.electricity, datetime(2026, 11, 24, 5, tzinfo=UTC)) is None
    day = m.day_slots(p.electricity, datetime(2026, 11, 24, tzinfo=UTC), datetime(2026, 11, 25, tzinfo=UTC))
    assert [s.all_in for s in day] == [0.30, 0.25]
    assert m.price_after(p.electricity, datetime(2026, 11, 25, 10, 30, tzinfo=UTC)) is None


def test_tariff_components_sum():
    from datetime import UTC, datetime
    from custom_components.frank_energie_insights.models import parse_tariff_components

    raw = {"electricityPrices": [{"from": "2026-11-24T10:00:00Z", "till": "2026-11-24T11:00:00Z", "marketPrice": 0.2, "marketPriceTax": 0.042, "consumptionSourcingMarkupPrice": 0.018, "energyTax": 0.11}]}
    c = parse_tariff_components(raw, datetime(2026, 11, 24, 10, 5, tzinfo=UTC))
    assert c.total == 0.37 and c.markup == 0.018
    assert parse_tariff_components(raw, datetime(2026, 11, 24, 12, tzinfo=UTC)).total is None
    assert parse_tariff_components(None, datetime.now(UTC)).market is None


def test_small_account_facts():
    from custom_components.frank_energie_insights import models as m

    assert m.parse_inbox({"totalMessages": 3, "unreadMessages": 1}, {"active": True, "title": "t"}).unread == 1
    assert m.parse_inbox(None, None).total is None
    c = m.parse_certificates([{"treesAmount": 2}, {"treesAmount": 3}, "x"], {"status": "NOT_STARTED", "isActivated": False})
    assert c.trees == 5 and c.tree_certificates == 2 and c.ere_activated is False
    assert m.parse_login_devices([{"id": "1", "deviceName": "Pixel", "isCurrentDevice": True}, 5])[0].current is True
    assert m.parse_meter_exports([{"id": "e", "status": "READY"}])[0].status == "READY"
    acc = m.parse_account({"me": {"connections": [{"segment": "GAS", "meterType": "SLM", "estimatedFeedIn": 10,
                           "externalDetails": {"gridOperator": "Enexis", "contract": {"productName": "p"}}}]}})
    assert acc.connections[0].grid_operator == "Enexis" and acc.connections[0].estimated_feed_in == 10.0


def test_feature_state():
    from custom_components.frank_energie_insights.models import parse_feature

    assert parse_feature({"isActivated": True}).state == "active"
    assert parse_feature({"isActivated": False, "isAvailableInCountry": True, "isAvailableOnSite": True}).state == "available"
    assert parse_feature({"isActivated": False, "isAvailableInCountry": False, "isAvailableOnSite": True}).state == "not_available"
    assert parse_feature(None).state is None and parse_feature({}).activated is None


def test_invoice_filename_and_credit():
    from custom_components.frank_energie_insights.models import Invoice, invoice_filename, is_credit

    inv = Invoice("1", "2026-10-11T00:00:00Z", "November 2026", "2026-10-01", 411.14)
    cr = Invoice("2", "2026-10-22", "September 2026 / bonus", None, -1.36)
    assert invoice_filename(inv) == "Frank-factuur-2026-10-11-November-2026.pdf"
    assert invoice_filename(cr) == "Frank-kortingsfactuur-2026-10-22-September-2026-bonus.pdf" and is_credit(cr)
    assert not is_credit(inv) and invoice_filename(Invoice(None, None, None, None, None)) == "Frank-factuur-onbekend.pdf"


def test_inbox_messages():
    from custom_components.frank_energie_insights.models import parse_inbox_messages

    msgs = parse_inbox_messages([{"id": "1", "title": "Hoi", "status": "UNREAD"}, {"id": "2", "status": "READ"}, {"title": "no id"}, 7])
    assert [m.id for m in msgs] == ["1", "2"] and msgs[0].unread and not msgs[1].unread
    assert parse_inbox_messages(None) == []


def test_price_levels_terciles_and_average_hourly():
    from datetime import UTC, datetime, timedelta
    from custom_components.frank_energie_insights import models as m

    t0 = datetime(2026, 11, 24, tzinfo=UTC)
    pts = [m.PricePoint(t0 + timedelta(hours=h), t0 + timedelta(hours=h + 1), None, None, v) for h, v in enumerate([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])]
    lv = m.price_levels(pts)
    assert [lv[p.start] for p in pts] == ["low", "low", "normal", "normal", "high", "high"]
    assert set(m.price_levels(pts[:2]).values()) == {"normal"}
    avg = m.parse_average_prices({"electricity": {"averageAllInPrice": 0.3, "averageMarketPricePlus": 0.2, "perUnit": "KWH",
                                                   "items": [{"from": "2026-11-23T00:00:00Z", "averageAllInPrice": 0.31, "averageMarketPricePlus": 0.21}, "x"]}})
    assert avg.market_plus["electricity"] == 0.2 and avg.hourly["electricity"][0]["all_in"] == 0.31


def test_enum_sensor_values_match_their_declared_options():
    from custom_components.frank_energie_insights import models as m

    options = {"active", "available", "not_available"}
    for raw in ({"isActivated": True}, {"isActivated": False, "isAvailableInCountry": True, "isAvailableOnSite": True},
                {"isActivated": False, "isAvailableInCountry": False, "isAvailableOnSite": True}):
        assert m.parse_feature(raw).state in options
    assert set(m.price_levels([]).values()) <= {"low", "normal", "high"}


def test_dutch_labels_never_hide_unknown_values():
    import sys, types
    from pathlib import Path

    # account_sensors imports Home Assistant, so test the pure label helpers by source
    src = (Path(__file__).parent.parent / "custom_components/frank_energie_insights/account_sensors.py").read_text()
    ns: dict = {}
    start = src.index("NL_FEATURE")
    end = src.index("def _contract_attrs(")
    exec(src[start:end], ns)  # noqa: S102 - our own source, only the dict/function definitions
    assert ns["nl_label"](ns["NL_FEATURE"], "active") == "Actief"
    assert ns["nl_label"](ns["NL_ERE"], "SOMETHING_NEW") == "SOMETHING_NEW"
    assert ns["nl_label"](ns["NL_METER"], None) is None
    assert ns["nl_write"]("off") == "Uit" and ns["nl_write"]("billing, smart") == "facturering, slimme apparaten"


def test_cheapest_window_hourly_quarterly_gaps_and_not_before():
    from datetime import UTC, datetime, timedelta
    from custom_components.frank_energie_insights import models as m

    t0 = datetime(2026, 11, 24, tzinfo=UTC)
    def hourly(vals, start=0):
        return [m.PricePoint(t0 + timedelta(hours=start + h), t0 + timedelta(hours=start + h + 1), None, None, v) for h, v in enumerate(vals)]
    pts = hourly([0.5, 0.4, 0.1, 0.1, 0.3, 0.9])
    w = m.cheapest_window(pts, 2)
    assert w.start == t0 + timedelta(hours=2) and w.end == t0 + timedelta(hours=4) and abs(w.average - 0.1) < 1e-9
    assert m.cheapest_window(pts, 2, expensive=True).start == t0 + timedelta(hours=4)
    # windows that already ended are skipped
    later = m.cheapest_window(pts, 2, not_before=t0 + timedelta(hours=4))  # the best window ends at 4:00, so it is skipped
    assert later.start == t0 + timedelta(hours=3) and abs(later.average - 0.2) < 1e-9
    # a gap breaks a window: 2h needs two adjacent slots
    gapped = hourly([0.1], 0) + hourly([0.1], 2) + hourly([0.5, 0.5], 4)
    assert m.cheapest_window(gapped, 2).start == t0 + timedelta(hours=4)
    # quarter-hour slots
    q = [m.PricePoint(t0 + timedelta(minutes=15 * n), t0 + timedelta(minutes=15 * (n + 1)), None, None, v) for n, v in enumerate([0.9, 0.1, 0.1, 0.1, 0.1, 0.9])]
    qw = m.cheapest_window(q, 1)
    assert qw.start == t0 + timedelta(minutes=15) and abs(qw.average - 0.1) < 1e-9
    assert m.cheapest_window(pts, 10) is None and m.cheapest_window([], 1) is None


def test_rewards_congestion_panels_brands_links_feed_in_day_history():
    from custom_components.frank_energie_insights import models as m

    r = m.parse_rewards({"activeFriendsCount": 2, "activeConnectionsCount": 3, "acceptedRewards": [{"awardedDiscount": 5, "awardedTreesAmount": 1, "acceptedOn": "2026-01-01"}, "x"], "upcomingRewards": None})
    assert (r.friends, r.connections, len(r.accepted), r.upcoming) == (2, 3, 1, []) and m.parse_rewards(None).friends is None
    assert m.parse_congestion_consent({"isEligible": True, "hasConsented": True}) == "consented"
    assert m.parse_congestion_consent({"isEligible": True, "hasConsented": False}) == "not_consented"
    assert m.parse_congestion_consent({"isEligible": False}) == "not_eligible" and m.parse_congestion_consent(None) is None
    g = m.parse_panel_groups({"SmartPvSystemPanelGroups": [{"position": "roof", "azimuth": 180, "tilt": 35, "capacityKwp": 4.2, "annualKwh": 3900, "panelCount": 12}, 5]})
    assert g[0].capacity_kwp == 4.2 and g[0].panel_count == 12 and len(g) == 1 and m.parse_panel_groups({}) == []
    b = m.parse_brands([{"brand": "Zeta", "connectMode": "OAUTH", "provider": "p"}, {"brand": "alpha"}, {"x": 1}])
    assert [x["brand"] for x in b] == ["alpha", "Zeta"]
    assert m.parse_connect_requests([{"id": "1", "brand": "b", "status": "PENDING", "error": None}, 3])[0]["status"] == "PENDING"
    assert len(m.parse_links([{"label": "a", "url": "https://x"}, {"label": "no url"}], None, [{"url": "https://y"}])) == 2
    d = m.parse_feed_in_day({"date": "2026-11-23", "savings": 1.0, "bonus": 0.5, "intervals": [{"intervalStart": "2026-11-23T00:00:00Z", "generatedVolume": 0.1, "price": 0.2}, {}]})
    assert d.result == 1.5 and len(d.intervals) == 1 and m.parse_feed_in_day(None).result is None
    h = m.parse_volume_history([{"submittedAt": "2026-06-01", "status": "OK", "electricity": {"invoicingVolume": 3000}, "gas": None}])
    assert h[0]["electricity"] == 3000.0 and h[0]["gas"] is None and m.parse_volume_history(None) == []
