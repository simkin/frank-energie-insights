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


def _files():
    return ("strings.json", "translations/en.json", "translations/nl.json")


def test_options_page_is_complete_in_every_language():
    from custom_components.frank_energie_insights.settings import DEFAULTS, SECTIONS

    for f in _files():
        d = json.loads((BASE / f).read_text())
        step = d["options"]["step"]["init"]
        assert step["title"] and step["description"], f
        assert set(step["sections"]) == set(SECTIONS), f
        for name, keys in SECTIONS.items():
            sec = step["sections"][name]
            assert sec["name"] and sec["description"], (f, name)
            assert set(sec["data"]) == set(keys), (f, name, "labels")
            assert set(sec["data_description"]) == set(keys), (f, name, "help text under every field")
        all_keys = {k for keys in SECTIONS.values() for k in keys}
        assert all_keys == set(DEFAULTS), "every option is on the page"
        assert "write_access" in d["entity"]["sensor"], f


def test_no_translation_contains_markup_that_home_assistant_would_parse():
    """<config> once showed up as 'Translation error: UNCLOSED_TAG'. Only the {email} placeholder is allowed."""
    problems = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, path + [k])
        elif isinstance(o, str):
            if re.search(r"[<>]", o) or re.search(r"\{(?!email\})[^}]*\}", o) or re.search(r"'\s*[{<]", o):
                problems.append((".".join(path), o[:60]))

    for f in _files():
        walk(json.loads((BASE / f).read_text()), [f])
    assert not problems, problems


def test_every_service_field_has_a_name_and_description():
    import yaml

    spec = yaml.safe_load((BASE / "services.yaml").read_text())
    for f in _files():
        services = json.loads((BASE / f).read_text())["services"]
        for svc, body in spec.items():
            assert services[svc]["name"] and services[svc]["description"], (f, svc)
            for field in body.get("fields", {}):
                text = services[svc].get("fields", {}).get(field, {})
                assert text.get("name") and text.get("description"), (f, svc, field)
