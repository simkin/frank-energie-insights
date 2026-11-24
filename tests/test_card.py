"""Renders the invoices card in node (no browser) and fails on unresolved template text."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CARD = ROOT / "custom_components/frank_energie_insights/www/frank-invoices-card.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_card_renders_in_both_languages_without_unresolved_text():
    out = subprocess.run(["node", str(ROOT / "tests/card_render.js"), str(CARD)], capture_output=True, text=True, check=True).stdout
    lines = [line for line in out.splitlines() if line.strip()]
    assert len(lines) == 4, out
    for line in lines:
        assert "unresolved: 0" in line, line
    assert "true" in lines[0] and "true" in lines[2], "credit-invoice label missing"
