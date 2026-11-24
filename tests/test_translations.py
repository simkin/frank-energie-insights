"""Every sensor key must have a translation, in every language file."""
import json, pathlib, re

BASE = pathlib.Path(__file__).parent.parent / "custom_components/frank_energie_insights"


def _keys():
    src = "".join((BASE / f).read_text() for f in ("sensor.py", "account_sensors.py", "price_sensors.py"))
    keys = set(re.findall(r'translation_key="([a-z_]+)"', src))
    keys |= set(re.findall(r'translation_key=f"\{key\}_([a-z_]+)"', src))
    keys |= set(re.findall(r'_money\(\s*"([a-z_]+)"', src))
    keys |= {f"{k}_{n}" for k in ("electricity", "gas") for n in re.findall(r'_price\(f"\{k\}_([a-z_]+)"', src)}
    keys |= {f"{k}_{n}" for k in ("electricity", "gas") for n in re.findall(r'key=f"\{k\}_([a-z_]+)"', src)}
    keys |= {f"smart_{n}" for n in ("feed_in", "trading", "charging", "hvac", "pools")}
    keys |= {f"electricity_cheapest_window_{h}h" for h in (2, 3, 4)}
    keys |= {f"tariff_{n}" for n in ("market", "market_tax", "markup", "energy_tax")}
    keys |= set(re.findall(r'_(?:text|count|enum)\(\s*"([a-z_]+)"', src))
    keys |= set(re.findall(r'key="([a-z_]+)",\s*translation_key', src))
    return keys


def test_all_sensor_keys_are_translated():
    base = {k for k in _keys() if "{" not in k}
    for f in ("strings.json", "translations/en.json", "translations/nl.json"):
        have = set(json.loads((BASE / f).read_text())["entity"]["sensor"])
        missing = {k for k in base if k not in have and not any(h.endswith("_" + k) for h in have)}
        assert not missing, (f, missing)


def test_device_sensors_are_translated():
    import sys

    from custom_components.frank_energie_insights.devices_model import SPECS

    for f in ("strings.json", "translations/en.json", "translations/nl.json"):
        have = set(json.loads((BASE / f).read_text())["entity"]["sensor"])
        missing = {f"{s.kind}_{s.key}" for s in SPECS} - have
        assert not missing, (f, missing)


def test_options_and_write_access_are_translated():
    from custom_components.frank_energie_insights.settings import DEFAULTS

    for f in ("strings.json", "translations/en.json", "translations/nl.json"):
        d = json.loads((BASE / f).read_text())
        assert set(DEFAULTS) <= set(d["options"]["step"]["init"]["data"]), f
        assert "write_access" in d["entity"]["sensor"], f
