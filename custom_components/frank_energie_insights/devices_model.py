"""Smart devices (battery, HVAC, pool, EV charger / vehicle): which values become sensors.

Pure module. A *bundle* is one device with its raw list entry, its summary and its period sessions.
Sensors are described by a path into those parts, so a field that Frank does not send simply leaves
that sensor unavailable. Units are only set where the API makes them certain (EUR, percent, degrees).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

KINDS = ("battery", "hvac", "pool", "charger", "vehicle")


@dataclass
class DeviceBundle:
    """One smart device and the answers that describe it."""

    kind: str
    id: str
    name: str
    device: dict[str, Any] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)
    sessions: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Spec:
    """One sensor of a device kind. ``path`` starts with d. (device), s. (summary) or p. (period)."""

    kind: str
    key: str
    path: str
    unit: str | None = None
    device_class: str | None = None  # "monetary" | "battery" | "temperature" | "timestamp" | "date"
    measurement: bool = False
    diagnostic: bool = False
    scale: float = 1.0  # multiply numeric values (e.g. fraction -> percent)


def get_path(obj: Any, path: str) -> Any:
    """Follow a dotted path through dicts; anything missing gives None."""
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def value(bundle: DeviceBundle, spec: Spec) -> Any:
    """Value of a spec for a bundle (numbers are scaled, booleans become on/off words)."""
    src, _, rest = spec.path.partition(".")
    root = {"d": bundle.device, "s": bundle.summary, "p": bundle.sessions}.get(src)
    raw = get_path(root, rest)
    if isinstance(raw, bool):
        return "yes" if raw else "no"
    if isinstance(raw, (int, float)):
        return round(raw * spec.scale, 4)
    if isinstance(raw, str) and spec.device_class in ("timestamp", "date"):
        return raw
    return raw


EUR = "EUR"
PCT = "%"
DEG = "°C"

SPECS: tuple[Spec, ...] = (
    # --- home battery ---
    Spec("battery", "battery_level", "s.lastKnownStateOfCharge", PCT, "battery", True),
    Spec("battery", "status", "s.lastKnownStatus"),
    Spec("battery", "activity_status", "s.activityStatus", diagnostic=True),
    Spec("battery", "grid_congestion_status", "s.gridCongestionStatus", diagnostic=True),
    Spec("battery", "total_result", "s.totalResult", EUR, "monetary"),
    Spec("battery", "month_result", "p.periodResult", EUR, "monetary"),
    Spec("battery", "month_savings", "p.periodSavings", EUR, "monetary"),
    Spec("battery", "month_bonus", "p.periodBonus", EUR, "monetary"),
    Spec("battery", "month_charged", "p.periodChargedVolume", diagnostic=True),
    Spec("battery", "month_discharged", "p.periodDischargedVolume", diagnostic=True),
    Spec("battery", "capacity", "d.capacity", diagnostic=True),
    Spec("battery", "max_charge_power", "d.maxChargePower", diagnostic=True),
    Spec("battery", "max_discharge_power", "d.maxDischargePower", diagnostic=True),
    Spec("battery", "last_update", "s.lastUpdate", None, "timestamp", diagnostic=True),
    # --- HVAC (heat pump / air conditioning) ---
    Spec("hvac", "operational_status", "s.operationalStatus"),
    Spec("hvac", "steering_status", "s.steeringStatus", diagnostic=True),
    Spec("hvac", "grid_congestion_status", "s.gridCongestionStatus", diagnostic=True),
    Spec("hvac", "total_result", "s.totalResult", EUR, "monetary"),
    Spec("hvac", "month_result", "p.periodSmartHvacBonus", EUR, "monetary"),
    Spec("hvac", "month_costs", "p.periodCosts", EUR, "monetary"),
    Spec("hvac", "month_savings", "p.periodSavings", EUR, "monetary"),
    Spec("hvac", "month_bonus", "p.periodBonus", EUR, "monetary"),
    Spec("hvac", "temperature_lower_bound", "d.settings.temperatureLowerBound", DEG, "temperature", diagnostic=True),
    Spec("hvac", "temperature_upper_bound", "d.settings.temperatureUpperBound", DEG, "temperature", diagnostic=True),
    Spec("hvac", "needs_reauthentication", "d.needsReauthentication", diagnostic=True),
    # --- pool ---
    Spec("pool", "operational_status", "s.operationalStatus"),
    Spec("pool", "total_result", "s.totalResult", EUR, "monetary"),
    Spec("pool", "classification", "d.classification", diagnostic=True),
    # --- EV charger and vehicle (same shape) ---
    *(
        spec
        for kind in ("charger", "vehicle")
        for spec in (
            Spec(kind, "battery_level", "d.chargeState.batteryLevel", PCT, "battery", True),
            Spec(kind, "charge_limit", "d.chargeState.chargeLimit", PCT, None, False, True),
            Spec(kind, "range", "d.chargeState.range", diagnostic=True),
            Spec(kind, "charge_rate", "d.chargeState.chargeRate", diagnostic=True),
            Spec(kind, "charging", "d.chargeState.isCharging"),
            Spec(kind, "plugged_in", "d.chargeState.isPluggedIn"),
            Spec(kind, "fully_charged", "d.chargeState.isFullyCharged", diagnostic=True),
            Spec(kind, "power_delivery_state", "d.chargeState.powerDeliveryState", diagnostic=True),
            Spec(kind, "smart_charging", "d.chargeSettings.isSmartChargingEnabled"),
            Spec(kind, "solar_charging", "d.chargeSettings.isSolarChargingEnabled", diagnostic=True),
            Spec(kind, "reachable", "d.isReachable", diagnostic=True),
            Spec(kind, "last_seen", "d.lastSeen", None, "timestamp", diagnostic=True),
        )
    ),
)


def specs_for(kind: str) -> tuple[Spec, ...]:
    return tuple(s for s in SPECS if s.kind == kind)


def _name(raw: dict[str, Any], fallback: str) -> str:
    info = raw.get("information") if isinstance(raw.get("information"), dict) else {}
    parts = [raw.get("displayName"), raw.get("brand") or info.get("brand"), raw.get("model") or info.get("model")]
    label = " ".join(str(p) for p in parts if p)
    return label or fallback


def build_bundles(
    kind: str,
    devices: Any,
    summaries: dict[str, Any] | None = None,
    sessions: dict[str, Any] | None = None,
) -> list[DeviceBundle]:
    """Bundles for a list answer; entries without an id are dropped."""
    out: list[DeviceBundle] = []
    if not isinstance(devices, list):
        return out
    for raw in devices:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        did = str(raw["id"])
        out.append(
            DeviceBundle(
                kind=kind,
                id=did,
                name=_name(raw, f"{kind.title()} {did[:6]}"),
                device=raw,
                summary=(summaries or {}).get(did) or {},
                sessions=(sessions or {}).get(did) or {},
            )
        )
    return out
