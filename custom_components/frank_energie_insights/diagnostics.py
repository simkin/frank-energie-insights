"""Diagnostics for Frank Energie Insights (secrets and address removed)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import FrankInsightsConfigEntry
from .const import CONF_AUTH_TOKEN, CONF_EMAIL, CONF_REFRESH_TOKEN, CONF_SITE_REFERENCE
from .privacy import scrub

TO_REDACT = {CONF_EMAIL, CONF_AUTH_TOKEN, CONF_REFRESH_TOKEN, CONF_SITE_REFERENCE, "_id", "title", "unique_id"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FrankInsightsConfigEntry
) -> dict[str, Any]:
    """Return diagnostics: the raw API answers show what Frank has for today."""
    data = entry.runtime_data.insights.data
    account = entry.runtime_data.account.data
    report = async_redact_data(
        {
            "entry": entry.as_dict(),
            "options": dict(entry.options),
            "update_interval_minutes": {
                name: round(coordinator.update_interval.total_seconds() / 60)
                for name, coordinator in (
                    ("usage", entry.runtime_data.insights),
                    ("account", entry.runtime_data.account),
                    ("prices", entry.runtime_data.prices),
                    ("devices", entry.runtime_data.devices),
                )
                if coordinator.update_interval
            },
            "statistics_last_run": str(entry.runtime_data.stats_last_run),
            "day": data.day if data else None,
            "raw": data.raw if data else None,
            "account_raw": account.raw if account else None,
        },
        TO_REDACT,
    )
    # belt and braces: whatever a new field contains, the address id and the login never leave
    return scrub(report, [entry.data.get(CONF_SITE_REFERENCE, ""), entry.data.get(CONF_EMAIL, ""), entry.title])
