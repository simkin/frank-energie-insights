"""Settings of the integration (the options page) and the write-permission rules.

Pure module (no Home Assistant imports). Everything that *changes* something at Frank is off until the
user switches the matching category on in the integration's options.
"""

from __future__ import annotations

from typing import Any

CONF_WRITE_BILLING = "write_billing"
CONF_WRITE_SMART = "write_smart"
CONF_WRITE_MESSAGES = "write_messages"
CONF_WRITE_ACCOUNT = "write_account"
CONF_AUTO_ARCHIVE = "auto_archive_invoices"
CONF_INTERVAL_ACCOUNT = "interval_account"
CONF_INTERVAL_PRICES = "interval_prices"
CONF_INTERVAL_DEVICES = "interval_devices"
CONF_IMPORT_STATS = "import_statistics"
CONF_STATS_DAYS = "statistics_backfill_days"

WRITE_CATEGORIES = {
    "billing": CONF_WRITE_BILLING,
    "smart": CONF_WRITE_SMART,
    "messages": CONF_WRITE_MESSAGES,
    "account": CONF_WRITE_ACCOUNT,
}

DEFAULTS: dict[str, Any] = {
    CONF_WRITE_BILLING: False,
    CONF_WRITE_SMART: False,
    CONF_WRITE_MESSAGES: False,
    CONF_WRITE_ACCOUNT: False,
    CONF_AUTO_ARCHIVE: False,
    CONF_INTERVAL_ACCOUNT: 60,
    CONF_INTERVAL_PRICES: 30,
    CONF_INTERVAL_DEVICES: 15,
    CONF_IMPORT_STATS: True,
    CONF_STATS_DAYS: 60,
}

# minutes: (minimum, maximum)
INTERVAL_LIMITS = {
    CONF_INTERVAL_ACCOUNT: (15, 720),
    CONF_INTERVAL_PRICES: (15, 240),
    CONF_INTERVAL_DEVICES: (5, 120),
    CONF_STATS_DAYS: (1, 365),
}

# Which category a change belongs to. Matching is by prefix; the first hit wins.
_PREFIXES: tuple[tuple[str, str], ...] = (
    ("ContractPriceResolution", "billing"),
    ("InvoicingVolume", "billing"),
    ("EreCertificates", "billing"),
    ("GridCongestion", "billing"),
    ("VirtualWallet", "billing"),
    ("Enode", "smart"),
    ("SmartBattery", "smart"),
    ("SmartHvac", "smart"),
    ("SmartPool", "smart"),
    ("SmartPv", "smart"),
    ("SmartFeedIn", "smart"),
    ("SmartHome", "smart"),
    ("DisableSmartTrading", "smart"),
    ("DeleteSmartBattery", "smart"),
    ("SolarPanelsPrompt", "smart"),
    ("InboxMark", "messages"),
    ("CreateMeterReadingsExport", "messages"),
    ("DeleteMeterReadingsExport", "messages"),
    ("GetMeterReadingsExport", "messages"),
    ("CreatePushNotification", "messages"),
    ("UpdatePushNotification", "messages"),
    ("Revoke", "account"),
)


def category_of(operation: str) -> str | None:
    """Category of a changing operation, or None when it has none (queries)."""
    for prefix, category in _PREFIXES:
        if operation.startswith(prefix):
            return category
    return None


def option(options: dict[str, Any] | None, key: str) -> Any:
    """An option with its default."""
    return (options or {}).get(key, DEFAULTS[key])


def write_allowed(options: dict[str, Any] | None, operation: str) -> bool:
    """Whether the options allow this changing operation. Unknown operations are never allowed."""
    category = category_of(operation)
    return category is not None and bool(option(options, WRITE_CATEGORIES[category]))


def write_summary(options: dict[str, Any] | None) -> str:
    """'off' or a comma separated list of the enabled categories."""
    on = [c for c, key in WRITE_CATEGORIES.items() if option(options, key)]
    return ", ".join(on) if on else "off"


def clean_intervals(options: dict[str, Any]) -> dict[str, Any]:
    """Clamp interval options to their limits."""
    out = dict(options)
    for key, (low, high) in INTERVAL_LIMITS.items():
        if key in out:
            out[key] = max(low, min(high, int(out[key])))
    return out


# The settings page is shown in sections; the stored options stay flat.
SECTIONS: dict[str, tuple[str, ...]] = {
    "changes": (CONF_WRITE_BILLING, CONF_WRITE_SMART, CONF_WRITE_MESSAGES, CONF_WRITE_ACCOUNT),
    "invoices": (CONF_AUTO_ARCHIVE, CONF_IMPORT_STATS, CONF_STATS_DAYS),
    "refresh": (CONF_INTERVAL_ACCOUNT, CONF_INTERVAL_PRICES, CONF_INTERVAL_DEVICES),
}
COLLAPSED = {"changes": False, "invoices": False, "refresh": True}


def flatten(user_input: dict[str, Any]) -> dict[str, Any]:
    """Turn the sectioned form answer into flat options (a flat answer is accepted as well)."""
    out: dict[str, Any] = {}
    for key, value in user_input.items():
        if key in SECTIONS and isinstance(value, dict):
            out.update(value)
        else:
            out[key] = value
    return out


def nest(options: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """The current values per section, defaults filled in (to prefill the form)."""
    return {name: {k: option(options, k) for k in keys} for name, keys in SECTIONS.items()}


def import_due(options: dict[str, Any] | None, today: Any, last_run: Any, running: bool, has_yesterday: bool) -> bool:
    """Whether the daily statistics import should start now."""
    return bool(option(options, CONF_IMPORT_STATS)) and not running and last_run != today and has_yesterday
