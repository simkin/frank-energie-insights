"""Every sensor key must have a translation, in every language file."""
import json, pathlib, re

BASE = pathlib.Path(__file__).parent.parent / "custom_components/frank_energie_insights"


def _keys():
    src = (BASE / "sensor.py").read_text() + (BASE / "account_sensors.py").read_text()
    keys = set(re.findall(r'translation_key="([a-z_]+)"', src))
    keys |= set(re.findall(r'translation_key=f"\{key\}_([a-z_]+)"', src))
    keys |= set(re.findall(r'_money\(\s*"([a-z_]+)"', src))
    return keys


def test_all_sensor_keys_are_translated():
    base = {k for k in _keys() if "{" not in k}
    for f in ("strings.json", "translations/en.json", "translations/nl.json"):
        have = set(json.loads((BASE / f).read_text())["entity"]["sensor"])
        missing = {k for k in base if k not in have and not any(h.endswith("_" + k) for h in have)}
        assert not missing, (f, missing)
