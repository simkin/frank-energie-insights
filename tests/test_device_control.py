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


def test_charge_settings_send_all_fields_and_apply_only_the_change():
    cur = {"id": "cs1", "deadline": "2026-11-25T07:00:00Z", "isSmartChargingEnabled": True, "isSolarChargingEnabled": False,
           "minChargeLimit": 20, "maxChargeLimit": 80, "hourMonday": 7, "hourTuesday": 7, "hourWednesday": 7, "hourThursday": 7,
           "hourFriday": 7, "hourSaturday": 9, "hourSunday": 9}
    out = dc.build_charge_settings(cur, "vehicleId", max_limit=90)
    assert out["vehicleId"] == "cs1" and out["maxChargeLimit"] == 90 and out["minChargeLimit"] == 20
    assert out["isSmartChargingEnabled"] is True and out["hourSaturday"] == 9 and len(out) == 13 and "id" not in out
    assert dc.build_charge_settings(cur, "chargerId", smart=False)["isSmartChargingEnabled"] is False
    for kw in ({"min_limit": 95}, {"max_limit": 120}, {"min_limit": -1}):
        with pytest.raises(dc.ControlError):
            dc.build_charge_settings(cur, "vehicleId", **kw)
    with pytest.raises(dc.ControlError):
        dc.build_charge_settings({}, "vehicleId", smart=True)
    with pytest.raises(dc.ControlError):
        dc.build_charge_settings(cur, "otherId")


def test_hvac_mode_is_optional():
    assert "mode" not in dc.build_hvac_settings(18, 24)
    assert dc.build_hvac_settings(18, 24, mode="SMART")["mode"] == "SMART"
