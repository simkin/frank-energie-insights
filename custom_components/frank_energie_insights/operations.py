"""The operations of the Frank Energie API as data, plus validation of the variables.

Pure module (no Home Assistant imports) so it can be tested on its own. ``operations.json`` holds the
signature and selection set of each operation (interface descriptions, for interoperability). Operations that
change login, password, e-mail, phone, address, push tokens or legal consent are left out on purpose.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .settings import WRITE_CATEGORIES, category_of, write_allowed

_PATH = Path(__file__).with_name("operations.json")


class OperationError(ValueError):
    """Raised when an operation or its variables are not acceptable."""


@lru_cache(maxsize=1)
def load_operations() -> dict[str, dict[str, Any]]:
    """Return ``{name: {type, variables, document}}``."""
    return json.loads(_PATH.read_text(encoding="utf-8"))


def operation_names(kind: str | None = None) -> list[str]:
    """Sorted operation names, optionally only ``query`` or ``mutation``."""
    ops = load_operations()
    return sorted(n for n, o in ops.items() if kind is None or o["type"] == kind)


def prepare(
    name: str,
    variables: dict[str, Any] | None,
    *,
    site_reference: str | None = None,
    allow_mutation: bool = False,
    options: dict[str, Any] | None = None,
) -> tuple[str, str, dict[str, Any]]:
    """Validate ``variables`` against the operation and return ``(name, document, variables)``.

    ``siteReference`` is filled in when the operation declares it and it is not given.
    Unknown variables and missing required variables are errors. A changing operation also needs its write
    category to be enabled in ``options``.
    """
    ops = load_operations()
    op = ops.get(name)
    if op is None:
        raise OperationError(f"Unknown or blocked operation: {name}")
    if op["type"] != "query" and not allow_mutation:
        raise OperationError(f"{name} changes data: pass confirm: true to run it")
    if op["type"] != "query" and not write_allowed(options, name):
        cat = category_of(name)
        raise OperationError(
            f"{name} is switched off. Enable the '{cat}' write category under Settings > Devices & services > "
            f"Frank Energie Insights > Configure ({WRITE_CATEGORIES.get(cat or '', '?')})"
        )
    declared: dict[str, str] = op["variables"]
    given = dict(variables or {})
    if "siteReference" in declared and "siteReference" not in given and site_reference:
        given["siteReference"] = site_reference
    unknown = sorted(set(given) - set(declared))
    if unknown:
        raise OperationError(f"{name}: unknown variables {unknown}; accepted: {sorted(declared)}")
    missing = sorted(v for v, t in declared.items() if t.endswith("!") and v not in given)
    if missing:
        raise OperationError(f"{name}: missing required variables {missing}")
    return name, op["document"], given
