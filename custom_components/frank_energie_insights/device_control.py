"""Builders for the settings changes of smart devices (pure, no Home Assistant imports).

The request shapes were read from the Frank app's own code (the server does not allow introspection) and are **not
verified against a real device**: the account used for development has none. Every builder starts from the current
values and changes only what was asked, like the app does, so one change never resets the other settings.
"""

from __future__ import annotations

from typing import Any

IMBALANCE_TRADING = "IMBALANCE_TRADING"
TRADING = "TRADING"
STRATEGY_MODES = (IMBALANCE_TRADING, TRADING)  # the app only sends a strategy for these modes


class ControlError(ValueError):
    """The requested change cannot be made (nothing is sent)."""


def _codes(options: Any) -> list[str]:
    return [o["code"] for o in (options or []) if isinstance(o, dict) and o.get("code")]


def parse_battery_settings(raw: Any) -> dict[str, Any]:
    """Current mode, strategy and threshold price plus the allowed values."""
    if not isinstance(raw, dict):
        return {}

    def current(key: str) -> Any:
        block = raw.get(key)
        return block.get("current") if isinstance(block, dict) else None

    def options(key: str) -> Any:
        block = raw.get(key)
        return block.get("options") if isinstance(block, dict) else None

    return {
        "mode": current("batteryMode"),
        "mode_options": [o["code"] for o in (options("batteryMode") or []) if isinstance(o, dict) and o.get("selectable", True)],
        "strategy": current("imbalanceTradingStrategy"),
        "strategy_options": _codes(options("imbalanceTradingStrategy")),
        "threshold": current("selfConsumptionTradingThresholdPrice"),
        "threshold_options": [o["amount"] for o in (options("selfConsumptionTradingThresholdPrice") or []) if isinstance(o, dict) and "amount" in o],
    }


def build_battery_settings(
    current: dict[str, Any], mode: str | None = None, threshold: float | None = None, strategy: str | None = None
) -> dict[str, Any]:
    """The ``settings`` object of ``SmartBatteryUpdateSettings``."""
    if not current:
        raise ControlError("The current battery settings could not be read")
    new_mode = mode or current.get("mode")
    if new_mode is None:
        raise ControlError("No battery mode known")
    if current.get("mode_options") and new_mode not in current["mode_options"]:
        raise ControlError(f"Mode {new_mode} is not selectable; choose one of {current['mode_options']}")
    new_strategy = strategy or current.get("strategy")
    if strategy and current.get("strategy_options") and strategy not in current["strategy_options"]:
        raise ControlError(f"Strategy {strategy} is not available; choose one of {current['strategy_options']}")
    new_threshold = threshold if threshold is not None else current.get("threshold")
    if threshold is not None and current.get("threshold_options") and threshold not in current["threshold_options"]:
        raise ControlError(f"Threshold price {threshold} is not available; choose one of {current['threshold_options']}")
    settings: dict[str, Any] = {"batteryMode": new_mode, "selfConsumptionTradingThresholdPrice": new_threshold}
    if new_mode in STRATEGY_MODES and new_strategy is not None:
        settings["imbalanceTradingStrategy"] = new_strategy
    return settings


def build_hvac_settings(
    current_lower: float | None, current_upper: float | None, lower: float | None = None, upper: float | None = None
) -> dict[str, float]:
    """The ``settings`` object of ``SmartHvacUpdateSettings`` (temperature bounds in degrees Celsius)."""
    new_lower = lower if lower is not None else current_lower
    new_upper = upper if upper is not None else current_upper
    if new_lower is None or new_upper is None:
        raise ControlError("Both temperature bounds are needed (current values unknown)")
    if new_lower >= new_upper:
        raise ControlError("The lower bound must be below the upper bound")
    if not (5 <= new_lower <= 35 and 5 <= new_upper <= 35):
        raise ControlError("Temperatures must be between 5 and 35 degrees")
    return {"temperatureLowerBound": float(new_lower), "temperatureUpperBound": float(new_upper)}


def build_volume_input(
    site: str,
    current: dict[str, dict[str, float | None]],
    electricity: float | None = None,
    gas: float | None = None,
    feed_in: float | None = None,
) -> dict[str, Any]:
    """The ``input`` of ``InvoicingVolumeRequestUpdate``: the expected yearly volume per category.

    ``current`` maps electricity/gas/feed_in to ``{"volume": ..., "min": ..., "deviation": ...}`` (deviation in percent
    of the grid operator's volume, as Frank reports it); changes outside the allowed range are refused.
    """
    wanted = {"electricity": electricity, "gas": gas, "feed_in": feed_in}
    if all(v is None for v in wanted.values()):
        raise ControlError("Give at least one volume to change")
    out: dict[str, Any] = {"siteReference": site}
    for key, new in wanted.items():
        cur = current.get(key) or {}
        if new is None:
            if cur.get("volume") is not None:
                out[{"feed_in": "feedIn"}.get(key, key)] = cur["volume"]
            continue
        if new < 0:
            raise ControlError(f"{key}: the volume cannot be negative")
        if cur.get("min") is not None and new < cur["min"]:
            raise ControlError(f"{key}: at least {cur['min']}")
        grid, dev = cur.get("grid"), cur.get("deviation")
        if grid and dev is not None and abs(new - grid) > grid * dev / 100:
            raise ControlError(f"{key}: must stay within {dev}% of {grid}")
        out[{"feed_in": "feedIn"}.get(key, key)] = float(new)
    return out
