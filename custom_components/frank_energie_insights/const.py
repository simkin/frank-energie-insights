"""Constants for Frank Energie Insights."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "frank_energie_insights"

CLIENT_NAME = "ha-frank-energie-insights"
CLIENT_VERSION = "0.2.0"

CONF_EMAIL = "email"
CONF_SITE_REFERENCE = "site_reference"
CONF_AUTH_TOKEN = "auth_token"
CONF_REFRESH_TOKEN = "refresh_token"

# Frank publishes a day's usage some time after midnight (verified: nothing for today, all 24 hours
# for yesterday). Poll often while yesterday is incomplete, rarely once it is all there.
UPDATE_INTERVAL_WAITING = timedelta(minutes=15)
UPDATE_INTERVAL_COMPLETE = timedelta(minutes=60)

# Account data (invoices, volumes, smart feed-in results) changes slowly.
UPDATE_INTERVAL_ACCOUNT = timedelta(hours=1)
