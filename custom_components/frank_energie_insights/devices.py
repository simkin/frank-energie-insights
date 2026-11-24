"""Smart devices: battery, HVAC, pool, EV charger and vehicle. Devices that the account does not
have simply produce nothing; they show up as devices as soon as Frank lists them."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from python_frank_energie.exceptions import (
    AuthException,
    AuthRequiredException,
    FrankEnergieException,
    RateLimitException,
)

from .api import TodayClient
from .const import CONF_SITE_REFERENCE, DOMAIN
from .settings import CONF_INTERVAL_DEVICES, option
from .coordinator import persist_tokens
from .devices_model import DeviceBundle, build_bundles
from .models import parse_feature

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(__name__)


@dataclass
class DevicesData:
    """All smart devices of the account."""

    bundles: list[DeviceBundle] = field(default_factory=list)


class FrankDevicesCoordinator(DataUpdateCoordinator[DevicesData]):
    """Poll the smart devices. A feature that is not enabled for the account answers with an error;
    that is expected and just means: no devices of that kind."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TodayClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_devices",
            update_interval=timedelta(minutes=option(entry.options, CONF_INTERVAL_DEVICES)),
        )
        self.client = client
        self.site_reference: str = entry.data[CONF_SITE_REFERENCE]

    async def _optional(self, label: str, call: Any) -> Any:
        try:
            return await call
        except (AuthException, AuthRequiredException, RateLimitException):
            raise
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            _LOGGER.debug("%s unavailable: %s", label, err)
            return None

    async def _per_device(self, label: str, devices: Any, fn) -> dict[str, Any]:  # noqa: ANN001
        out: dict[str, Any] = {}
        for raw in devices if isinstance(devices, list) else []:
            if isinstance(raw, dict) and raw.get("id"):
                out[str(raw["id"])] = await self._optional(f"{label} {raw['id']}", fn(str(raw["id"])))
        return out

    async def _async_update_data(self) -> DevicesData:
        c, site = self.client, self.site_reference
        today = dt_util.now().date()
        start = today.replace(day=1)
        bundles: list[DeviceBundle] = []

        async def wanted(feature: str) -> bool:
            """Only poll a kind of device when Frank says the feature is active (or does not say)."""
            f = parse_feature(await self._optional(f"feature {feature}", c.smart_feature(feature, site)))
            return f.activated is not False

        try:
            batteries = await self._optional("batteries", c.batteries(site)) if await wanted("trading") else None
            bundles += build_bundles(
                "battery",
                batteries,
                await self._per_device("battery summary", batteries, c.battery_summary),
                await self._per_device("battery sessions", batteries, lambda d: c.battery_sessions(d, start, today)),
            )
            hvacs = await self._optional("hvacs", c.hvacs(site)) if await wanted("hvac") else None
            bundles += build_bundles(
                "hvac",
                hvacs,
                await self._per_device("hvac summary", hvacs, c.hvac_summary),
                await self._per_device("hvac sessions", hvacs, lambda d: c.hvac_sessions(d, start, today)),
            )
            pools = await self._optional("pools", c.pools(site)) if await wanted("pools") else None
            bundles += build_bundles(
                "pool", pools, await self._per_device("pool summary", pools, c.pool_summary)
            )
            if await wanted("charging"):
                bundles += build_bundles("charger", await self._optional("chargers", c.chargers(site)))
                bundles += build_bundles("vehicle", await self._optional("vehicles", c.vehicles()))
        except (AuthException, AuthRequiredException) as err:
            raise ConfigEntryAuthFailed("Frank Energie login expired") from err
        except RateLimitException as err:
            raise UpdateFailed("Frank Energie rate limit") from err
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Error talking to Frank Energie: {err}") from err
        finally:
            persist_tokens(self.hass, self.config_entry, self.client)
        return DevicesData(bundles)
