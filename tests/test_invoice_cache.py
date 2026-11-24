import json
from pathlib import Path

import pytest

from custom_components.frank_energie_insights import invoice_cache as c

PDF = b"%PDF-1.7\n" + b"x" * 200 + b"\n%%EOF\n"


def test_write_then_read_roundtrip_and_atomic(tmp_path):
    c.write(str(tmp_path), "a.pdf", PDF, 12.5, "id1")
    assert c.read_valid(str(tmp_path), "a.pdf", 12.5) == PDF
    assert not list(tmp_path.glob("*.tmp"))
    assert json.loads((tmp_path / c.INDEX).read_text())["a.pdf"]["total"] == 12.5


def test_rejects_incomplete_or_foreign_data(tmp_path):
    with pytest.raises(ValueError):
        c.write(str(tmp_path), "a.pdf", b"%PDF-1.7 truncated", 1.0)
    with pytest.raises(ValueError):
        c.write(str(tmp_path), "a.pdf", b"<html>", 1.0)
    (tmp_path / "broken.pdf").write_bytes(b"%PDF-1.7 only the start")
    assert c.read_valid(str(tmp_path), "broken.pdf", None) is None


def test_changed_total_makes_the_cache_stale(tmp_path):
    c.write(str(tmp_path), "a.pdf", PDF, 100.0)
    assert c.read_valid(str(tmp_path), "a.pdf", 100.004) == PDF
    assert c.read_valid(str(tmp_path), "a.pdf", 101.0) is None
    assert c.valid_names(str(tmp_path), [("a.pdf", 100.0), ("a.pdf", 101.0)]) == {"a.pdf"}
    assert c.valid_names(str(tmp_path), [("a.pdf", 101.0)]) == set()


def test_unknown_older_file_is_adopted_and_missing_is_none(tmp_path):
    (tmp_path / "old.pdf").write_bytes(PDF)
    assert c.read_valid(str(tmp_path), "old.pdf", 5.0) == PDF
    assert json.loads((tmp_path / c.INDEX).read_text())["old.pdf"]["total"] == 5.0
    assert c.read_valid(str(tmp_path), "nope.pdf", 1.0) is None
    assert c.valid_names(str(tmp_path / "missing-folder"), [("a.pdf", 1.0)]) == set()


def test_corrupt_index_is_survivable(tmp_path):
    (tmp_path / c.INDEX).write_text("{not json")
    c.write(str(tmp_path), "a.pdf", PDF, 1.0)
    assert c.read_valid(str(tmp_path), "a.pdf", 1.0) == PDF


def test_read_many(tmp_path):
    c.write(str(tmp_path), "a.pdf", PDF, 1.0)
    assert c.read_many(str(tmp_path), ["a.pdf", "b.pdf"]) == {"a.pdf": PDF}
