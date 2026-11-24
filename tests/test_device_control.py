import pytest

from custom_components.frank_energie_insights import device_control as dc

RAW = {"batteryMode": {"current": "SELF_CONSUMPTION", "options": [{"code": "SELF_CONSUMPTION", "selectable": True}, {"code": "TRADING", "selectable": True}, {"code": "MANUAL", "selectable": False}]},
       "imbalanceTradingStrategy": {"current": "STRAT_A", "options": [{"code": "STRAT_A"}, {"code": "STRAT_B"}]},
       "selfConsumptionTradingThresholdPrice": {"current": 0.2, "options": [{"amount": 0.1}, {"amount": 0.2}, {"amount": 0.3}]}}


def test_battery_changes_only_what_was_asked_and_sends_strategy_only_for_trading_modes():
    cur = dc.parse_battery_settings(RAW)
    assert dc.build_battery_settings(cur, threshold=0.3) == {"batteryMode": "SELF_CONSUMPTION", "selfConsumptionTradingThresholdPrice": 0.3}
    s = dc.build_battery_settings(cur, mode="TRADING")
    assert s == {"batteryMode": "TRADING", "selfConsumptionTradingThresholdPrice": 0.2, "imbalanceTradingStrategy": "STRAT_A"}
    assert dc.build_battery_settings(cur, mode="TRADING", strategy="STRAT_B")["imbalanceTradingStrategy"] == "STRAT_B"


def test_battery_refuses_unselectable_or_unknown_values_and_missing_data():
    cur = dc.parse_battery_settings(RAW)
    for kw in ({"mode": "MANUAL"}, {"mode": "NOPE"}, {"strategy": "X"}, {"threshold": 0.25}):
        with pytest.raises(dc.ControlError):
            dc.build_battery_settings(cur, **kw)
    with pytest.raises(dc.ControlError):
        dc.build_battery_settings({}, mode="TRADING")
    assert dc.parse_battery_settings(None) == {}


def test_hvac_bounds():
    assert dc.build_hvac_settings(18, 24, upper=26) == {"temperatureLowerBound": 18.0, "temperatureUpperBound": 26.0}
    for args in ((None, None, None, None), (18, 24, 25, None), (18, 24, 2, None), (18, 24, None, 40)):
        with pytest.raises(dc.ControlError):
            dc.build_hvac_settings(*args)


def test_volume_update_validates_range_and_keeps_other_categories():
    cur = {"electricity": {"volume": 4475.0, "min": 500, "grid": 4141.0, "deviation": 25}, "gas": {"volume": 1216.0}, "feed_in": {"volume": 1600.0}}
    out = dc.build_volume_input("S", cur, electricity=4300)
    assert out == {"siteReference": "S", "electricity": 4300.0, "gas": 1216.0, "feedIn": 1600.0}
    for kw in ({"electricity": 100}, {"electricity": 9000}, {"gas": -1}, {}):
        with pytest.raises(dc.ControlError):
            dc.build_volume_input("S", cur, **kw)
