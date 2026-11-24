"""Constants for Frank Energie Today."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "frank_energie_today"

CLIENT_NAME = "ha-frank-energie-today"
CLIENT_VERSION = "0.1.0"

CONF_EMAIL = "email"
CONF_SITE_REFERENCE = "site_reference"
CONF_AUTH_TOKEN = "auth_token"
CONF_REFRESH_TOKEN = "refresh_token"

# Frank publishes usage with a delay, so there is nothing to gain from polling fast.
UPDATE_INTERVAL = timedelta(minutes=30)
