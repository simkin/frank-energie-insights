"""On-disk cache of invoice PDFs (pure, no Home Assistant imports).

The cache lives in one folder: ``<name>.pdf`` files plus ``.index.json`` that remembers the total each file was
fetched for. A cached file is only used when it is a complete PDF and the invoice total still matches, so a re-issued
invoice is fetched again. Writes are atomic (temporary file, then rename) so an interrupted download never leaves a
broken file behind.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

INDEX = ".index.json"
TOLERANCE = 0.005


def looks_complete(body: bytes) -> bool:
    """A PDF that starts and ends like one."""
    return body.startswith(b"%PDF") and b"%%EOF" in body[-1024:]


def _load(folder: Path) -> dict[str, Any]:
    try:
        data = json.loads((folder / INDEX).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(folder: Path, index: dict[str, Any]) -> None:
    tmp = folder / (INDEX + ".tmp")
    tmp.write_text(json.dumps(index, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, folder / INDEX)


def _total_matches(meta: dict[str, Any] | None, total: float | None) -> bool:
    if meta is None or total is None or meta.get("total") is None:
        return True  # nothing to compare: trust the file
    return abs(float(meta["total"]) - total) <= TOLERANCE


def read_valid(folder: str, name: str, total: float | None) -> bytes | None:
    """The cached bytes, or None when missing, incomplete or stale. Unknown (older) files are adopted."""
    base = Path(folder)
    path = base / name
    if not path.is_file():
        return None
    body = path.read_bytes()
    if not looks_complete(body):
        return None
    index = _load(base)
    meta = index.get(name)
    if meta is None:
        index[name] = {"total": total, "bytes": len(body)}
        _save(base, index)
        return body
    return body if _total_matches(meta, total) else None


def write(folder: str, name: str, body: bytes, total: float | None, invoice_id: str | None = None) -> None:
    """Store a PDF atomically and remember its total."""
    if not looks_complete(body):
        raise ValueError("Refusing to cache something that is not a complete PDF")
    base = Path(folder)
    base.mkdir(parents=True, exist_ok=True)
    tmp = base / (name + ".tmp")
    tmp.write_bytes(body)
    os.replace(tmp, base / name)
    index = _load(base)
    index[name] = {"total": total, "bytes": len(body), "id": invoice_id}
    _save(base, index)


def valid_names(folder: str, wanted: list[tuple[str, float | None]]) -> set[str]:
    """Which of the wanted (name, total) pairs have a usable cached file (cheap: sizes and index only)."""
    base = Path(folder)
    if not base.exists():
        return set()
    index = _load(base)
    out: set[str] = set()
    for name, total in wanted:
        path = base / name
        if path.is_file() and path.stat().st_size > 0 and _total_matches(index.get(name), total):
            out.add(name)
    return out


def read_many(folder: str, names: list[str]) -> dict[str, bytes]:
    """Raw bytes of cached files (for the zip)."""
    base = Path(folder)
    return {n: (base / n).read_bytes() for n in names if (base / n).is_file()}
