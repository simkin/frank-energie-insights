"""Renders the invoices card in node (no browser): no unresolved template text, a logical order, one button per invoice."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CARD = ROOT / "custom_components/frank_energie_insights/www/frank-invoices-card.js"


@pytest.fixture(scope="module")
def renders():
    out = subprocess.run(["node", str(ROOT / "tests/card_render.js"), str(CARD)], capture_output=True, text=True, check=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def test_nothing_unresolved_in_any_language_or_state(renders):
    assert len(renders) == 4 and all(r["unresolved"] == 0 for r in renders)


def test_order_is_by_the_period_an_invoice_is_for_not_by_its_date(renders):
    nl = next(r for r in renders if r["lang"] == "nl" and r["scenario"] == "full")
    # featured (November 2026) and upcoming (December 2026) come first; the list then runs newest period first, regular before credit
    rest = [s for s in nl["sequence"] if s not in ("November 2026", "December 2026")]
    assert rest == ["Oktober 2026", "September 2026", "September 2026 [credit]", "Augustus 2026", "Augustus 2026 [credit]", "Januari 2026", "December 2025"]
    # years follow the period, so "Januari 2026" (invoiced in December 2025) sits under 2026
    assert nl["headings"][0] == "Aankomende factuur" and nl["headings"][1:] == ["2026", "2025"]


def test_every_invoice_has_exactly_one_button_and_read_means_cached(renders):
    for r in renders:
        if r["scenario"] == "full":
            assert all(n == 1 for n in r["perRow"]), r["perRow"]
            assert r["zip"] is True
    full = next(r for r in renders if r["lang"] == "en" and r["scenario"] == "full")
    assert full["actions"].count("fetch") == 1 and full["actions"].count("read") == len(full["actions"]) - 1  # only 'c' is not cached
