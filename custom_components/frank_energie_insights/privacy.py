"""Scrubbing secrets and personal identifiers out of diagnostics (pure, no Home Assistant imports)."""

from __future__ import annotations

from typing import Any

REDACTED = "**redacted**"


def scrub(obj: Any, secrets: list[str]) -> Any:
    """Replace every occurrence of the given secrets (and the pieces of them that identify an address) in all strings.

    ``secrets`` may contain whole values (an address id such as ``1234AB 10 9999999``); each is also split on spaces so the
    postcode and house number are caught on their own. Values shorter than 4 characters are ignored (too many false hits).
    """
    needles: set[str] = set()
    for secret in secrets:
        if not secret:
            continue
        needles.add(secret)
        needles.update(part for part in secret.split() if len(part) >= 4)
    ordered = sorted((n for n in needles if len(n) >= 4), key=len, reverse=True)

    def walk(value: Any) -> Any:
        if isinstance(value, dict):
            return {walk(k) if isinstance(k, str) else k: walk(v) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, str):
            for needle in ordered:
                value = value.replace(needle, REDACTED)
        return value

    return walk(obj)
