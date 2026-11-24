"""Slow-moving account data: invoices, volumes, contract, month summary, smart feed-in / PV."""

from __future__ import annotations

import logging
from collections.abc import Awaitable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, TypeVar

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
from .invoices import cached_names, downloaded_names, save_invoices
from .models import invoice_filename
from .settings import CONF_AUTO_ARCHIVE, CONF_INTERVAL_ACCOUNT, option, write_summary
from .coordinator import persist_tokens
from .models import (
    FEATURES,
    FeedInDay,
    PanelGroup,
    Rewards,
    Account,
    AveragePrices,
    Certificates,
    Feature,
    Inbox,
    LoginDevice,
    MeterExport,
    FeedInMonth,
    Invoices,
    InvoicingVolumes,
    PriceResolution,
    PvSummary,
    PvSystem,
    parse_account,
    parse_certificates,
    parse_inbox,
    parse_inbox_messages,
    parse_login_devices,
    parse_meter_exports,
    parse_average_prices,
    parse_brands,
    parse_congestion_consent,
    parse_connect_requests,
    parse_feature,
    parse_feed_in_day,
    parse_links,
    parse_panel_groups,
    parse_rewards,
    parse_volume_history,
    parse_feed_in_month,
    parse_invoices,
    parse_invoicing_volumes,
    parse_price_resolution,
    parse_pv_summary,
    parse_pv_systems,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(__name__)
T = TypeVar("T")


@dataclass
class AccountData:
    """Everything the account sensors need."""

    invoices: Invoices = field(default_factory=Invoices)
    volumes: InvoicingVolumes = field(default_factory=InvoicingVolumes)
    account: Account = field(default_factory=Account)
    resolution: PriceResolution = field(default_factory=PriceResolution)
    pv_systems: list[PvSystem] = field(default_factory=list)
    pv_summary: PvSummary = field(default_factory=PvSummary)
    feed_in: FeedInMonth = field(default_factory=FeedInMonth)
    average_prices: AveragePrices = field(default_factory=AveragePrices)
    inbox: Inbox = field(default_factory=Inbox)
    certificates: Certificates = field(default_factory=Certificates)
    login_devices: list[LoginDevice] = field(default_factory=list)
    meter_exports: list[MeterExport] = field(default_factory=list)
    features: dict[str, Feature] = field(default_factory=dict)
    rewards: Rewards = field(default_factory=Rewards)
    congestion: str | None = None
    panels: list[PanelGroup] = field(default_factory=list)
    brands: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    connect_requests: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    links: list[dict[str, Any]] = field(default_factory=list)
    feed_in_day: FeedInDay = field(default_factory=FeedInDay)
    volume_history: list[dict[str, Any]] = field(default_factory=list)
    entry_id: str = ""
    cached: set[str] = field(default_factory=set)
    downloaded: set[str] = field(default_factory=set)
    write_access: str = "off"
    raw: dict[str, Any] = field(default_factory=dict)


def _with_messages(inbox: Inbox, raw: Any) -> Inbox:
    inbox.messages = parse_inbox_messages(raw)
    return inbox


class FrankAccountCoordinator(DataUpdateCoordinator[AccountData]):
    """Fetch the slow-moving account data. Every call is optional: a country or contract
    without a feature (no solar, no smart feed-in) simply leaves those sensors unavailable."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TodayClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_account",
            update_interval=timedelta(minutes=option(entry.options, CONF_INTERVAL_ACCOUNT)),
        )
        self.client = client
        self.site_reference: str = entry.data[CONF_SITE_REFERENCE]
        self._archiving = False
        self._static: dict[str, Any] = {}
        self._static_at: datetime | None = None

    async def _optional(self, label: str, call: Awaitable[T]) -> T | None:
        try:
            return await call
        except (AuthException, AuthRequiredException, RateLimitException):
            raise
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            _LOGGER.debug("%s unavailable: %s", label, err)
            return None

    async def _async_update_data(self) -> AccountData:
        site = self.site_reference
        c = self.client
        today = dt_util.now().date()
        try:
            raw_account = await self._optional("account", c.account(site))
            account = parse_account(raw_account)
            raw_invoices = await self._optional("invoices", c.invoices(site))
            raw_volumes = await self._optional("invoicing volumes", c.invoicing_volumes(site))
            raw_prices = await self._optional(
                "average prices", c.average_prices(site, today - timedelta(days=1))
            )
            raw_resolution = None
            # The price resolution belongs to the electricity connection (or the first one).
            conn = next(
                (x for x in account.connections if x.segment == "ELECTRICITY" and x.connection_id),
                next((x for x in account.connections if x.connection_id), None),
            )
            if conn and conn.connection_id:
                raw_resolution = await self._optional(
                    "price resolution", c.price_resolution(conn.connection_id)
                )
            raw_inbox = await self._optional("inbox", c.inbox_stats())
            raw_notice = await self._optional("app notice", c.app_notice())
            raw_messages = await self._optional("inbox messages", c.inbox_messages())
            raw_trees = await self._optional("tree certificates", c.tree_certificates())
            raw_ere = await self._optional("ere certificates", c.ere_certificates(site))
            raw_devices = await self._optional("login devices", c.login_devices())
            raw_exports = await self._optional("meter exports", c.meter_exports(site))
            features = {
                n: parse_feature(await self._optional(f"feature {n}", c.smart_feature(n, site)))
                for n in FEATURES
            }
            raw_rewards = await self._optional("rewards", c.rewards())
            raw_congestion = await self._optional("congestion consent", c.congestion_consent(site))
            raw_history = await self._optional("volume history", c.volume_history(site))
            requests = {k: await self._optional(f"connect requests {k}", c.connect_requests(k)) for k in ("battery", "hvac", "pv")}
            # Lists that hardly ever change (brands, links) are refreshed twice a day only.
            now_ = dt_util.utcnow()
            if self._static_at is None or now_ - self._static_at > timedelta(hours=12):
                self._static = {
                    "links": await self._optional("links", c.links()),
                    **{f"brands_{k}": await self._optional(f"brands {k}", c.brands(k)) for k in ("battery", "hvac", "pv")},
                }
                self._static_at = now_
            raw_pv = await self._optional("pv systems", c.pv_systems(site))
            systems = parse_pv_systems(raw_pv)
            raw_summary = raw_feed_in = raw_detail = raw_day = None
            if systems and systems[0].id:
                raw_summary = await self._optional("pv summary", c.pv_summary(systems[0].id))
                raw_feed_in = await self._optional(
                    "feed-in sessions",
                    c.feed_in_sessions(systems[0].id, today.replace(day=1), today),
                )
                raw_detail = await self._optional("pv detail", c.pv_detail(systems[0].id))
                raw_day = await self._optional("feed-in day", c.feed_in_day(systems[0].id, today - timedelta(days=1)))
        except (AuthException, AuthRequiredException) as err:
            raise ConfigEntryAuthFailed("Frank Energie login expired") from err
        except RateLimitException as err:
            raise UpdateFailed("Frank Energie rate limit") from err
        except (FrankEnergieException, ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Error talking to Frank Energie: {err}") from err
        finally:
            persist_tokens(self.hass, self.config_entry, self.client)

        data = AccountData(
            invoices=parse_invoices(raw_invoices),
            volumes=parse_invoicing_volumes(raw_volumes),
            account=account,
            resolution=parse_price_resolution(raw_resolution),
            pv_systems=systems,
            pv_summary=parse_pv_summary(raw_summary),
            feed_in=parse_feed_in_month(raw_feed_in),
            average_prices=parse_average_prices(raw_prices),
            inbox=_with_messages(parse_inbox(raw_inbox, raw_notice), raw_messages),
            certificates=parse_certificates(raw_trees, raw_ere),
            login_devices=parse_login_devices(raw_devices),
            meter_exports=parse_meter_exports(raw_exports),
            features=features,
            rewards=parse_rewards(raw_rewards),
            congestion=parse_congestion_consent(raw_congestion),
            panels=parse_panel_groups(raw_detail),
            brands={k: parse_brands(self._static.get(f"brands_{k}")) for k in ("battery", "hvac", "pv")},
            connect_requests={k: parse_connect_requests(v) for k, v in requests.items()},
            links=parse_links(*(self._static.get("links") or [])),
            feed_in_day=parse_feed_in_day(raw_day),
            volume_history=parse_volume_history(raw_history),
            entry_id=self.config_entry.entry_id if self.config_entry else "",
            raw={"resolution": raw_resolution, "pv_summary": raw_summary},
        )
        data.write_access = write_summary(self.config_entry.options if self.config_entry else None)
        data.cached = await cached_names(self.hass, data.invoices.all)
        data.downloaded = await downloaded_names(self.hass, self.config_entry.entry_id) if self.config_entry else set()
        missing = [i for i in data.invoices.all if invoice_filename(i) not in data.cached]
        if (
            missing
            and self.config_entry
            and option(self.config_entry.options, CONF_AUTO_ARCHIVE)
            and not self._archiving
        ):
            self._archiving = True
            self.config_entry.async_create_background_task(
                self.hass, self._auto_archive(data.invoices.all), f"{DOMAIN}_auto_archive"
            )
        return data

    async def _auto_archive(self, invoices: list[Any]) -> None:
        """Save new invoice PDFs in the background, then refresh so the card shows 'read'."""
        try:
            result = await save_invoices(self.hass, self.client, invoices)
            if result["saved"]:
                _LOGGER.info("Archived %d new invoice(s)", len(result["saved"]))
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Automatic invoice archiving failed", exc_info=True)
        finally:
            self._archiving = False
        await self.async_request_refresh()
