"""Diagnostics for Frank Energie Insights (secrets and address removed)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import FrankInsightsConfigEntry
from .const import CONF_AUTH_TOKEN, CONF_EMAIL, CONF_REFRESH_TOKEN, CONF_SITE_REFERENCE

TO_REDACT = {CONF_EMAIL, CONF_AUTH_TOKEN, CONF_REFRESH_TOKEN, CONF_SITE_REFERENCE, "_id", "title"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FrankInsightsConfigEntry
) -> dict[str, Any]:
    """Return diagnostics: the raw API answers show what Frank has for today."""
    data = entry.runtime_data.insights.data
    account = entry.runtime_data.account.data
    return async_redact_data(
        {
            "entry": entry.as_dict(),
            "day": data.day if data else None,
            "raw": data.raw if data else None,
            "account_raw": account.raw if account else None,
        },
        TO_REDACT,
    )
