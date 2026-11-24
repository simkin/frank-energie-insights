"""The generated dashboards: up to date, valid, every entity they use exists, no Dutch left in the English build."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
NAMES = json.loads((ROOT / "custom_components/frank_energie_insights/strings.json").read_text())["entity"]


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


SENSORS = {slug(v["name"]) for v in NAMES["sensor"].values()}
OTHER = {f"{d}.frank_insights_{slug(v['name'])}" for d in ("button", "select") for v in NAMES.get(d, {}).values()}


def build(lang, tmp_path, *extra):
    env = {**os.environ, "DASHBOARD_OUT": str(tmp_path)}
    subprocess.run([sys.executable, str(ROOT / "dashboards/build_dashboard.py"), lang, *extra], check=True, env=env, capture_output=True)
    return json.loads((tmp_path / ("frank-energie.json" if lang == "nl" else "frank-energie.en.json")).read_text())


@pytest.mark.parametrize("lang", ["nl", "en"])
def test_committed_dashboard_is_up_to_date(lang, tmp_path):
    name = "frank-energie.json" if lang == "nl" else "frank-energie.en.json"
    assert build(lang, tmp_path) == json.loads((ROOT / "dashboards" / name).read_text()), f"run build_dashboard.py {lang}"


@pytest.mark.parametrize("lang", ["nl", "en"])
def test_every_referenced_entity_exists(lang, tmp_path):
    text = json.dumps(build(lang, tmp_path, "--stats=abc123"))
    refs = set(re.findall(r"sensor\.frank_insights_([a-z0-9_]+)", text))
    assert refs, "no references found"
    assert not (refs - SENSORS), f"unknown sensors: {sorted(refs - SENSORS)}"
    for ref in set(re.findall(r"\"((?:button|select)\.frank_insights_[a-z0-9_]+)\"", text)):
        assert ref in OTHER, ref


def test_english_build_has_no_dutch_labels_and_dutch_build_uses_labels(tmp_path):
    en = build("en", tmp_path / "en") if (tmp_path / "en").mkdir() is None else None
    nl = build("nl", tmp_path)
    dutch = re.compile(r"\b(vandaag|gisteren|facturen|factuur|kosten|verbruik|slim|vrienden|merken|goedkoopste)\b", re.I)
    labels = []
    def walk(o, key=None):
        if isinstance(o, dict):
            [walk(v, k) for k, v in o.items()]
        elif isinstance(o, list):
            [walk(x, key) for x in o]
        elif isinstance(o, str) and key in ("name", "heading", "title", "content"):
            labels.append(re.sub(r"\{\{.*?\}\}|\{%.*?%\}", "", o))
    walk(en)
    assert not [x for x in labels if dutch.search(x)], [x for x in labels if dutch.search(x)][:5]
    assert "label_nl" in json.dumps(nl) and "label_nl" not in json.dumps(en)
