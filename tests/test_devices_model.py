from custom_components.frank_energie_insights.devices_model import (
    SPECS, KINDS, DeviceBundle, build_bundles, get_path, specs_for, value,
)


def _spec(kind, key):
    return next(s for s in SPECS if s.kind == kind and s.key == key)


def test_get_path_is_forgiving():
    assert get_path({"a": {"b": 1}}, "a.b") == 1
    assert get_path({"a": 1}, "a.b") is None and get_path(None, "a") is None and get_path({}, "x.y") is None


def test_battery_values_and_missing_fields():
    b = DeviceBundle("battery", "1", "Zonneplan", summary={"lastKnownStateOfCharge": 63.5, "totalResult": 12.345678, "lastKnownStatus": "CHARGING"},
                     sessions={"periodResult": 3.2}, device={"capacity": 10})
    assert value(b, _spec("battery", "battery_level")) == 63.5
    assert value(b, _spec("battery", "total_result")) == 12.3457
    assert value(b, _spec("battery", "status")) == "CHARGING"
    assert value(b, _spec("battery", "month_result")) == 3.2
    assert value(b, _spec("battery", "month_bonus")) is None


def test_ev_booleans_and_nested_paths():
    v = DeviceBundle("vehicle", "v", "Tesla", device={"chargeState": {"batteryLevel": 80, "isCharging": True, "isPluggedIn": False},
                                                       "chargeSettings": {"isSmartChargingEnabled": True}})
    assert value(v, _spec("vehicle", "battery_level")) == 80
    assert value(v, _spec("vehicle", "charging")) == "yes" and value(v, _spec("vehicle", "plugged_in")) == "no"
    assert value(v, _spec("vehicle", "smart_charging")) == "yes"


def test_build_bundles_names_and_filters():
    raw = [{"id": "abc123456", "brand": "Sonnen", "model": "Evo"}, {"brand": "no id"}, "x"]
    b = build_bundles("battery", raw, {"abc123456": {"totalResult": 1}})
    assert len(b) == 1 and b[0].name == "Sonnen Evo" and b[0].summary == {"totalResult": 1}
    assert build_bundles("battery", None) == []
    ev = build_bundles("charger", [{"id": "c1", "information": {"brand": "Wallbox", "model": "Pulsar"}}])
    assert ev[0].name == "Wallbox Pulsar"


def test_every_kind_has_specs_and_keys_are_unique():
    for k in KINDS:
        assert specs_for(k)
        keys = [s.key for s in specs_for(k)]
        assert len(keys) == len(set(keys)), k
