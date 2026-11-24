"""Config flow for Frank Energie Insights.

The password is only used to log in and is never stored: the entry keeps the tokens
(and renews them). If they cannot be renewed any more, Home Assistant asks for the
password again (re-authentication).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from aiohttp import ClientError
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectOptionDict, SelectSelector, SelectSelectorConfig
from python_frank_energie.exceptions import (
    AuthException,
    AuthRequiredException,
    FrankEnergieException,
    RateLimitException,
)

from .api import TodayClient
from .const import CONF_AUTH_TOKEN, CONF_EMAIL, CONF_REFRESH_TOKEN, CONF_SITE_REFERENCE, DOMAIN

_LOGGER = logging.getLogger(__name__)

CONF_SITE = "site"


class FrankInsightsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._email: str = ""
        self._tokens: dict[str, str] = {}
        self._sites: list[dict[str, Any]] = []

    async def _login(self, email: str, password: str) -> tuple[list[dict[str, Any]], str | None]:
        """Log in and return (sites, error)."""
        client = TodayClient(async_get_clientsession(self.hass))
        try:
            auth = await client.login(email, password)
            sites = await client.sites()
        except (AuthException, AuthRequiredException):
            return [], "invalid_auth"
        except RateLimitException:
            return [], "rate_limited"
        except (FrankEnergieException, ClientError, TimeoutError):
            _LOGGER.debug("Login failed", exc_info=True)
            return [], "cannot_connect"
        if auth is None:
            return [], "invalid_auth"
        self._tokens = {CONF_AUTH_TOKEN: auth.authToken, CONF_REFRESH_TOKEN: auth.refreshToken}
        return sites, None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the Frank Energie login."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._email = user_input[CONF_EMAIL].strip()
            sites, error = await self._login(self._email, user_input[CONF_PASSWORD])
            if error:
                errors["base"] = error
            else:
                self._sites = [s for s in sites if s.get("reference")]
                if not self._sites:
                    errors["base"] = "no_sites"
                elif len(self._sites) == 1:
                    return await self._create(self._sites[0])
                else:
                    return await self.async_step_site()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_EMAIL, default=self._email): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    async def async_step_site(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Let the user choose between several delivery sites."""
        if user_input is not None:
            site = next(s for s in self._sites if s["reference"] == user_input[CONF_SITE])
            return await self._create(site)
        options = [
            SelectOptionDict(
                value=s["reference"],
                label=((s.get("address") or {}).get("addressFormatted") or s["reference"]),
            )
            for s in self._sites
        ]
        return self.async_show_form(
            step_id="site",
            data_schema=vol.Schema(
                {vol.Required(CONF_SITE): SelectSelector(SelectSelectorConfig(options=options))}
            ),
        )

    async def _create(self, site: dict[str, Any]) -> ConfigFlowResult:
        reference = site["reference"]
        await self.async_set_unique_id(reference)
        self._abort_if_unique_id_configured()
        title = (site.get("address") or {}).get("addressFormatted") or "Frank Energie"
        return self.async_create_entry(
            title=title,
            data={CONF_EMAIL: self._email, CONF_SITE_REFERENCE: reference, **self._tokens},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Start re-authentication."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the password again."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            _, error = await self._login(entry.data[CONF_EMAIL], user_input[CONF_PASSWORD])
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data_updates=self._tokens)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            description_placeholders={"email": entry.data[CONF_EMAIL]},
            errors=errors,
        )
