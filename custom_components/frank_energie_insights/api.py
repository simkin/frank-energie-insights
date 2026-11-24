"""Client for the extra Frank Energie operations this integration needs.

Built on top of `python-frank-energie` (Apache-2.0, by HiDiHo01), which provides the
login, token renewal, rate-limit handling and the HTTP plumbing. This module adds the
GraphQL operations with the full field sets as used by the official Frank Energie app
(read from the public app package for interoperability), notably:

* ``PeriodUsageAndCosts`` with provisional costs and the slot granularity,
* ``ActualAndExpectedMeterReadings`` for a given date,
* ``CurrentPeriodSummary`` for the running invoice period.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from python_frank_energie import FrankEnergie
from python_frank_energie.exceptions import RequestException
from python_frank_energie.frank_energie import FrankEnergieQuery

from .const import CLIENT_NAME, CLIENT_VERSION

USER_SITES_QUERY = """
query UserSites {
  userSites {
    address { addressFormatted }
    reference
    status
    segments
    firstMeterReadingDate
    lastMeterReadingDate
  }
}
"""

PERIOD_USAGE_QUERY = """
query PeriodUsageAndCosts($date: String!, $siteReference: String!) {
  periodUsageAndCosts(date: $date, siteReference: $siteReference) {
    _id
    gas {
      usageTotal costsTotal costsTotalProvisional unit
      items { date from till granularity usage costs costsProvisional unit }
    }
    electricity {
      usageTotal costsTotal costsTotalProvisional unit
      items { date from till granularity usage costs costsProvisional unit }
    }
    feedIn {
      usageTotal costsTotal costsTotalProvisional unit
      items { date from till granularity usage costs costsProvisional unit }
    }
  }
}
"""

METER_READINGS_QUERY = """
query ActualAndExpectedMeterReadings($date: String!, $siteReference: String!) {
  actualAndExpectedMeterReadings(date: $date, siteReference: $siteReference) {
    _id
    actualHourReadings
    expectedHourReadings
    completenessPercentage
  }
}
"""

CURRENT_PERIOD_QUERY = """
query CurrentPeriodSummary($siteReference: String!) {
  currentPeriodSummary(siteReference: $siteReference) {
    currentPeriodStartDate
    electricity { unit usage }
    feedIn { unit usage }
    gas { unit usage }
    lastMeterReadingDate
    meterReadingDayCompleteness
  }
}
"""


COSTS_DELTA_QUERY = """
query CostsDelta($costsDeltaType: EnumCostsDeltaType!, $siteReference: String!) {
  costsDelta(type: $costsDeltaType, siteReference: $siteReference) {
    _id
    expectedCostsTotal
    actualCostsTotal
    items { _id date expectedCosts actualCosts }
    meterReadingDayCompleteness
    gasExcluded
  }
}
"""

# Values of EnumCostsDeltaType verified against the live API: CURRENT_MONTH works.
COSTS_DELTA_CURRENT_MONTH = "CURRENT_MONTH"


INVOICES_QUERY = """
query Invoices($siteReference: String!) {
  invoices(siteReference: $siteReference) {
    previousPeriodInvoice { id invoiceDate periodDescription startDate totalAmount }
    currentPeriodInvoice { id invoiceDate periodDescription startDate totalAmount }
    upcomingPeriodInvoice { id invoiceDate periodDescription startDate totalAmount }
    allInvoices { id invoiceDate periodDescription startDate totalAmount }
  }
}
"""

INVOICING_VOLUMES_QUERY = """
query InvoicingVolumes($siteReference: String!) {
  invoicingVolumes(siteReference: $siteReference) {
    canBeUpdatedFrom
    electricity { gridOperatorVolume invoicingVolume unit maxDeviationRange minVolume }
    feedIn { gridOperatorVolume invoicingVolume unit maxDeviationRange minVolume }
    gas { gridOperatorVolume invoicingVolume unit maxDeviationRange minVolume }
  }
}
"""


# Deliberately no personal fields (e-mail, address, bank account): only what the sensors need.
ACCOUNT_QUERY = """
query Me($siteReference: String) {
  me {
    countryCode
    advancedPaymentAmount(siteReference: $siteReference)
    connections(siteReference: $siteReference) {
      connectionId segment status contractStatus estimatedFeedIn meterType
      firstMeterReadingDate lastMeterReadingDate
      externalDetails { gridOperator contract { contractType productName startDate endDate } }
    }
  }
}
"""

PRICE_RESOLUTION_QUERY = """
query ContractPriceResolutionState($connectionId: String!) {
  contractPriceResolutionState(connectionId: $connectionId) {
    activeOption availableOptions changeRequestEffectiveDate isChangeRequestPossible
    upcomingChange upcomingChangeEffectiveDate
  }
}
"""

PV_SYSTEMS_QUERY = """
query SmartPvSystems($siteReference: String!) {
  smartPvSystems(siteReference: $siteReference) {
    id brand provider onboardingStatus steeringStatus
  }
}
"""

PV_SUMMARY_QUERY = """
query SmartPvSystemSummary($deviceId: String!) {
  smartPvSystemSummary(deviceId: $deviceId) {
    firstSessionDate lastSessionDate operationalStatus steeringStatus totalResult
  }
}
"""

FEED_IN_SESSIONS_QUERY = """
query SmartFeedInSessions($deviceId: String!, $startDate: String!, $endDate: String!) {
  smartFeedInSessions(deviceId: $deviceId, startDate: $startDate, endDate: $endDate) {
    periodStartDate periodEndDate periodGeneratedVolume periodGeneratedVolumeEstimate
    periodInjectedVolume periodSavings periodBonus
    sessions { date result bonus status }
  }
}
"""

AVERAGE_PRICES_QUERY = """
query WeightedAveragePrices($date: String!, $siteReference: String!) {
  weightedAveragePrices(date: $date, siteReference: $siteReference) {
    gas { averageMarketPrice averageMarketPricePlus averageAllInPrice perUnit
          items { from averageMarketPricePlus averageAllInPrice } }
    electricity { averageMarketPrice averageMarketPricePlus averageAllInPrice perUnit
          items { from averageMarketPricePlus averageAllInPrice } }
    feedIn { averageMarketPrice averageMarketPricePlus averageAllInPrice perUnit
          items { from averageMarketPricePlus averageAllInPrice } }
  }
}
"""


MARKET_PRICES_QUERY = """
query MarketPrices($date: String!, $siteReference: String!) {
  customerMarketPrices(date: $date, siteReference: $siteReference) {
    electricityPrices { from till resolution marketPrice marketPricePlus allInPrice }
    gasPrices { from till resolution marketPrice marketPricePlus allInPrice }
  }
}
"""

TARIFF_COMPONENTS_QUERY = """
query SessionPrices($date: String!, $siteReference: String!) {
  customerMarketPrices(date: $date, siteReference: $siteReference) {
    electricityPrices {
      from till marketPrice marketPriceTax consumptionSourcingMarkupPrice energyTax
    }
  }
}
"""

INBOX_STATS_QUERY = "query InboxMessageStats { inboxMessageStats { totalMessages unreadMessages } }"
APP_NOTICE_QUERY = "query AppNotice { appNotice { active message title } }"
TREE_CERTIFICATES_QUERY = "query TreeCertificates { treeCertificates { id createdAt treesAmount } }"
ERE_QUERY = """
query EreCertificates($siteReference: String!) {
  ereCertificates(siteReference: $siteReference) {
    status isActivated isAvailableInCountry lifetimeRealizedNetEur
  }
}
"""
MY_DEVICES_QUERY = """
query MyDevices {
  myDevices { id platform deviceName appVersion lastActiveAt isCurrentDevice }
}
"""
METER_EXPORTS_QUERY = """
query MeterReadingsExports($siteReference: String!) {
  meterReadingsExports(siteReference: $siteReference) {
    id segment period status createdAt filename
  }
}
"""
INVOICE_PDF_QUERY = """
query InvoicePdfUrl($invoiceId: String!) {
  invoicePdfUrl(invoiceId: $invoiceId) { url expiresAt }
}
"""


BATTERIES_QUERY = """
query SmartBatteries($siteReference: String!) {
  smartBatteries(siteReference: $siteReference) {
    id brand capacity maxChargePower maxDischargePower onboardingStatus provider
    settings { congestionSteeringEnabled }
  }
}
"""
BATTERY_SUMMARY_QUERY = """
query SmartBatterySummary($deviceId: String!) {
  smartBatterySummary(deviceId: $deviceId) {
    activityStatus gridCongestionStatus lastKnownStateOfCharge lastKnownStatus lastUpdate
    status totalResult firstSessionDate lastSessionDate
  }
}
"""
BATTERY_SESSIONS_QUERY = """
query SmartBatterySessions($startDate: String!, $endDate: String!, $deviceId: String!) {
  smartBatterySessions(startDate: $startDate, endDate: $endDate, deviceId: $deviceId) {
    periodBonus periodChargedVolume periodDischargedVolume periodResult periodSavings
    periodStartDate periodEndDate
    sessions { cumulativeResult date result status }
  }
}
"""
HVACS_QUERY = """
query SmartHvacs($siteReference: String!) {
  smartHvacs(siteReference: $siteReference) {
    id brand deviceType displayName model needsReauthentication provider
    settings { congestionSteeringEnabled temperatureLowerBound temperatureUpperBound }
  }
}
"""
HVAC_SUMMARY_QUERY = """
query SmartHvacSummary($deviceId: String!) {
  smartHvacSummary(deviceId: $deviceId) {
    gridCongestionStatus operationalStatus operationalStatusTimestamp steeringStatus totalResult
    firstSessionDate lastSessionDate
  }
}
"""
HVAC_SESSIONS_QUERY = """
query SmartHvacSessions($deviceId: String!, $startDate: String!, $endDate: String!) {
  smartHvacSessions(deviceId: $deviceId, startDate: $startDate, endDate: $endDate) {
    periodStartDate periodEndDate periodVolume periodCosts periodSavings periodBonus
    periodSmartHvacBonus
    sessions { date result cumulativeResult status }
  }
}
"""
POOLS_QUERY = """
query SmartPools($siteReference: String!) {
  smartPools(siteReference: $siteReference) { id provider classification }
}
"""
POOL_SUMMARY_QUERY = """
query SmartPoolSummary($deviceId: String!) {
  smartPoolSummary(deviceId: $deviceId) {
    firstSessionDate lastSessionDate operationalStatus operationalStatusTimestamp totalResult
  }
}
"""
_ENODE_STATE = """
    canSmartCharge gridCongestionStatus id isReachable lastSeen
    chargeSettings {
      id congestionSteeringEnabled deadline isSmartChargingEnabled isSolarChargingEnabled
      maxChargeLimit minChargeLimit
      hourMonday hourTuesday hourWednesday hourThursday hourFriday hourSaturday hourSunday
    }
    chargeState {
      batteryCapacity batteryLevel chargeLimit chargeRate chargeTimeRemaining isCharging
      isFullyCharged isPluggedIn lastUpdated powerDeliveryState range
    }
    interventions { description title }
"""
ENODE_CHARGERS_QUERY = (
    "query EnodeChargers($siteReference: String!) { enodeChargers(siteReference: $siteReference) {"
    + _ENODE_STATE
    + " information { brand model year } } }"
)
ENODE_VEHICLES_QUERY = (
    "query EnodeVehicles { enodeVehicles {"
    + _ENODE_STATE
    + " information { brand model year displayName } } }"
)


FEATURE_FIELDS = "isActivated isAvailableInCountry isAvailableOnSite hasAcceptedTerms"
FEATURE_ROOTS = {
    "feed_in": ("UserSmartFeedIn", "userSmartFeedIn"),
    "trading": ("UserSmartTrading", "userSmartTrading"),
    "charging": ("UserSmartCharging", "userSmartCharging"),
    "hvac": ("UserSmartHvac", "userSmartHvac"),
    "pools": ("UserSmartPools", "userSmartPools"),
}


INBOX_MESSAGES_QUERY = """
query InboxMessages($limit: Int) {
  inboxMessages(limit: $limit) { inboxMessages { id title body status createdAt } }
}
"""


REWARDS_QUERY = """
query UserRewardsData {
  userRewardsData {
    activeConnectionsCount activeFriendsCount
    acceptedRewards { awardedDiscount awardedTreesAmount acceptedOn }
    upcomingRewards { awardedDiscount awardedTreesAmount availableForAcceptanceOn }
  }
}
"""
CONGESTION_QUERY = """
query UserGridCongestionConsent($siteReference: String!) {
  userGridCongestionConsent(siteReference: $siteReference) { isEligible hasConsented isAvailableInCountry }
}
"""
PV_DETAIL_QUERY = """
query SmartPvSystem2($deviceId: String!) {
  smartPvSystem(deviceId: $deviceId) {
    SmartPvSystemPanelGroups { position azimuth tilt capacityKwp annualKwh panelCount }
  }
}
"""
FEED_IN_DAY_QUERY = """
query SmartFeedInSession($deviceId: String!, $date: String!) {
  smartFeedInSession(deviceId: $deviceId, date: $date) {
    date status generatedVolume injectedVolume savings bonus intervalPriceType
    intervals { intervalStart generatedVolume price }
  }
}
"""
VOLUME_HISTORY_QUERY = """
query InvoicingVolumeHistory($siteReference: String!) {
  invoicingVolumeHistory(siteReference: $siteReference) {
    status submittedAt
    electricity { invoicingVolume } feedIn { invoicingVolume } gas { invoicingVolume }
  }
}
"""
LINKS_QUERY = "query AccountMenuLinks { accountMenuLinks { icon label subtitle url } }"
QUICKSCAN_QUERY = "query QuickscanProductLinks { quickscanProductLinks { icon label subtitle url } }"
BRANDS = {
    "battery": ("SmartBatterySupportedBrands", "smartBatterySupportedBrands"),
    "hvac": ("SmartHvacsSupportedBrands", "smartHvacSupportedBrands"),
    "pv": ("SmartPvSystemsSupportedBrands", "smartPvSystemSupportedBrands"),
}
CONNECT_REQUESTS = {
    "battery": ("SmartBatteryGetConnectRequests", "smartBatteryConnectRequests"),
    "hvac": ("SmartHvacGetConnectRequests", "smartHvacConnectRequests"),
    "pv": ("SmartPvSystemGetConnectRequests", "smartPvSystemConnectRequests"),
}


BATTERY_SETTINGS_QUERY = """
query SmartBatterySettings($deviceId: String!) {
  smartBatterySettings(deviceId: $deviceId) {
    batteryMode { current options { code selectable } }
    imbalanceTradingStrategy { current options { code } }
    selfConsumptionTradingThresholdPrice { current options { amount } }
  }
}
"""


class TodayClient(FrankEnergie):
    """`FrankEnergie` client with the extra operations of this integration."""

    async def _prepare_query_headers(self, query, extra_headers):  # type: ignore[no-untyped-def]
        """Identify this integration honestly instead of posing as the mobile app."""
        headers = await super()._prepare_query_headers(query, extra_headers)
        headers["x-graphql-client-name"] = CLIENT_NAME
        headers["x-graphql-client-version"] = CLIENT_VERSION
        headers.pop("x-graphql-client-os", None)
        return headers

    async def _gql(self, operation: str, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        """Run one operation and return its ``data`` object."""
        response = await self._query(FrankEnergieQuery(query, operation, variables))
        if not isinstance(response, dict):
            raise RequestException(f"Invalid response for {operation}")
        data = response.get("data", response)
        if not isinstance(data, dict):
            raise RequestException(f"Invalid data in response for {operation}")
        return data

    async def sites(self) -> list[dict[str, Any]]:
        """Return the delivery sites of the account."""
        data = await self._gql("UserSites", USER_SITES_QUERY, {})
        sites = data.get("userSites")
        return [s for s in sites if isinstance(s, dict)] if isinstance(sites, list) else []

    async def usage_for_day(self, site_reference: str, day: date | str) -> dict[str, Any] | None:
        """Usage and costs for one day, including provisional costs."""
        data = await self._gql(
            "PeriodUsageAndCosts",
            PERIOD_USAGE_QUERY,
            {"siteReference": site_reference, "date": str(day)},
        )
        value = data.get("periodUsageAndCosts")
        return value if isinstance(value, dict) else None

    async def meter_readings_for_day(
        self, site_reference: str, day: date | str
    ) -> dict[str, Any] | None:
        """Actual and expected hourly meter readings for one day."""
        data = await self._gql(
            "ActualAndExpectedMeterReadings",
            METER_READINGS_QUERY,
            {"siteReference": site_reference, "date": str(day)},
        )
        value = data.get("actualAndExpectedMeterReadings")
        return value if isinstance(value, dict) else None

    async def current_period_summary(self, site_reference: str) -> dict[str, Any] | None:
        """Usage of the running invoice period."""
        data = await self._gql(
            "CurrentPeriodSummary", CURRENT_PERIOD_QUERY, {"siteReference": site_reference}
        )
        value = data.get("currentPeriodSummary")
        return value if isinstance(value, dict) else None

    async def costs_delta(
        self, site_reference: str, period: str = COSTS_DELTA_CURRENT_MONTH
    ) -> dict[str, Any] | None:
        """Expected versus actual costs per day (default: the current month)."""
        data = await self._gql(
            "CostsDelta",
            COSTS_DELTA_QUERY,
            {"costsDeltaType": period, "siteReference": site_reference},
        )
        value = data.get("costsDelta")
        return value if isinstance(value, dict) else None

    async def _one(self, op: str, query: str, variables: dict[str, Any], key: str) -> Any:
        data = await self._gql(op, query, variables)
        return data.get(key)

    async def invoices(self, site: str) -> Any:
        """Previous, current, upcoming and all invoices (advance-payment terms)."""
        return await self._one("Invoices", INVOICES_QUERY, {"siteReference": site}, "invoices")

    async def invoicing_volumes(self, site: str) -> Any:
        """Yearly volumes behind the advance payment."""
        return await self._one(
            "InvoicingVolumes", INVOICING_VOLUMES_QUERY, {"siteReference": site}, "invoicingVolumes"
        )

    async def account(self, site: str) -> Any:
        """Advance payment and contract facts (no personal data)."""
        data = await self._gql("Me", ACCOUNT_QUERY, {"siteReference": site})
        return data

    async def price_resolution(self, connection_id: str) -> Any:
        """Whether the contract is priced per hour or per quarter hour."""
        return await self._one(
            "ContractPriceResolutionState",
            PRICE_RESOLUTION_QUERY,
            {"connectionId": connection_id},
            "contractPriceResolutionState",
        )

    async def pv_systems(self, site: str) -> Any:
        """Connected smart PV systems."""
        return await self._one(
            "SmartPvSystems", PV_SYSTEMS_QUERY, {"siteReference": site}, "smartPvSystems"
        )

    async def pv_summary(self, device_id: str) -> Any:
        """Lifetime summary of a smart PV system."""
        return await self._one(
            "SmartPvSystemSummary", PV_SUMMARY_QUERY, {"deviceId": device_id}, "smartPvSystemSummary"
        )

    async def feed_in_sessions(self, device_id: str, start: date | str, end: date | str) -> Any:
        """Smart feed-in sessions between two dates."""
        return await self._one(
            "SmartFeedInSessions",
            FEED_IN_SESSIONS_QUERY,
            {"deviceId": device_id, "startDate": str(start), "endDate": str(end)},
            "smartFeedInSessions",
        )

    async def average_prices(self, site: str, day: date | str) -> Any:
        """Weighted average prices of one day."""
        return await self._one(
            "WeightedAveragePrices",
            AVERAGE_PRICES_QUERY,
            {"siteReference": site, "date": str(day)},
            "weightedAveragePrices",
        )

    async def market_prices(self, site: str, day: date | str) -> Any:
        """Customer prices per slot (electricity and gas) for one day."""
        return await self._one(
            "MarketPrices",
            MARKET_PRICES_QUERY,
            {"siteReference": site, "date": str(day)},
            "customerMarketPrices",
        )

    async def tariff_components(self, site: str, day: date | str) -> Any:
        """Price components (market, tax, markup, energy tax) per electricity slot."""
        return await self._one(
            "SessionPrices",
            TARIFF_COMPONENTS_QUERY,
            {"siteReference": site, "date": str(day)},
            "customerMarketPrices",
        )

    async def inbox_stats(self) -> Any:
        """Number of inbox messages and unread messages."""
        return await self._one("InboxMessageStats", INBOX_STATS_QUERY, {}, "inboxMessageStats")

    async def app_notice(self) -> Any:
        """Service notice shown in the app, if any."""
        return await self._one("AppNotice", APP_NOTICE_QUERY, {}, "appNotice")

    async def tree_certificates(self) -> Any:
        """Tree certificates."""
        return await self._one("TreeCertificates", TREE_CERTIFICATES_QUERY, {}, "treeCertificates")

    async def ere_certificates(self, site: str) -> Any:
        """ERE (energy-return) certificate status."""
        return await self._one(
            "EreCertificates", ERE_QUERY, {"siteReference": site}, "ereCertificates"
        )

    async def login_devices(self) -> Any:
        """Devices that are logged in to this account."""
        return await self._one("MyDevices", MY_DEVICES_QUERY, {}, "myDevices")

    async def meter_exports(self, site: str) -> Any:
        """Meter-reading exports that were requested."""
        return await self._one(
            "MeterReadingsExports", METER_EXPORTS_QUERY, {"siteReference": site}, "meterReadingsExports"
        )

    async def invoice_pdf_url(self, invoice_id: str) -> Any:
        """Short-lived download link for an invoice PDF."""
        return await self._one(
            "InvoicePdfUrl", INVOICE_PDF_QUERY, {"invoiceId": invoice_id}, "invoicePdfUrl"
        )

    async def batteries(self, site: str) -> Any:
        """Smart batteries on the site."""
        return await self._one("SmartBatteries", BATTERIES_QUERY, {"siteReference": site}, "smartBatteries")

    async def battery_summary(self, device_id: str) -> Any:
        """Lifetime summary of a battery."""
        return await self._one("SmartBatterySummary", BATTERY_SUMMARY_QUERY, {"deviceId": device_id}, "smartBatterySummary")

    async def battery_sessions(self, device_id: str, start: date | str, end: date | str) -> Any:
        """Battery results between two dates."""
        return await self._one(
            "SmartBatterySessions",
            BATTERY_SESSIONS_QUERY,
            {"deviceId": device_id, "startDate": str(start), "endDate": str(end)},
            "smartBatterySessions",
        )

    async def hvacs(self, site: str) -> Any:
        """Smart HVAC devices (heat pump, air conditioning)."""
        return await self._one("SmartHvacs", HVACS_QUERY, {"siteReference": site}, "smartHvacs")

    async def hvac_summary(self, device_id: str) -> Any:
        """Lifetime summary of an HVAC device."""
        return await self._one("SmartHvacSummary", HVAC_SUMMARY_QUERY, {"deviceId": device_id}, "smartHvacSummary")

    async def hvac_sessions(self, device_id: str, start: date | str, end: date | str) -> Any:
        """HVAC results between two dates."""
        return await self._one(
            "SmartHvacSessions",
            HVAC_SESSIONS_QUERY,
            {"deviceId": device_id, "startDate": str(start), "endDate": str(end)},
            "smartHvacSessions",
        )

    async def pools(self, site: str) -> Any:
        """Smart pool heating devices."""
        return await self._one("SmartPools", POOLS_QUERY, {"siteReference": site}, "smartPools")

    async def pool_summary(self, device_id: str) -> Any:
        """Lifetime summary of a pool device."""
        return await self._one("SmartPoolSummary", POOL_SUMMARY_QUERY, {"deviceId": device_id}, "smartPoolSummary")

    async def chargers(self, site: str) -> Any:
        """EV chargers."""
        return await self._one("EnodeChargers", ENODE_CHARGERS_QUERY, {"siteReference": site}, "enodeChargers")

    async def vehicles(self) -> Any:
        """Electric vehicles."""
        return await self._one("EnodeVehicles", ENODE_VEHICLES_QUERY, {}, "enodeVehicles")

    async def smart_feature(self, name: str, site: str) -> Any:
        """Whether a smart feature (feed_in, trading, charging, hvac, pools) is available / active."""
        op, root = FEATURE_ROOTS[name]
        query = f"query {op}($siteReference: String!) {{ {root}(siteReference: $siteReference) {{ {FEATURE_FIELDS} }} }}"
        return await self._one(op, query, {"siteReference": site}, root)

    async def inbox_messages(self, limit: int = 20) -> Any:
        """The latest inbox messages."""
        data = await self._one("InboxMessages", INBOX_MESSAGES_QUERY, {"limit": limit}, "inboxMessages")
        return data.get("inboxMessages") if isinstance(data, dict) else None

    async def rewards(self) -> Any:
        """Friends and rewards (invite programme)."""
        return await self._one("UserRewardsData", REWARDS_QUERY, {}, "userRewardsData")

    async def congestion_consent(self, site: str) -> Any:
        """Consent for grid-congestion steering."""
        return await self._one(
            "UserGridCongestionConsent", CONGESTION_QUERY, {"siteReference": site}, "userGridCongestionConsent"
        )

    async def pv_detail(self, device_id: str) -> Any:
        """Panel groups of a smart PV system (no serial numbers)."""
        return await self._one("SmartPvSystem2", PV_DETAIL_QUERY, {"deviceId": device_id}, "smartPvSystem")

    async def feed_in_day(self, device_id: str, day: date | str) -> Any:
        """One smart feed-in session with its price intervals."""
        return await self._one(
            "SmartFeedInSession", FEED_IN_DAY_QUERY, {"deviceId": device_id, "date": str(day)}, "smartFeedInSession"
        )

    async def volume_history(self, site: str) -> Any:
        """Earlier updates of the invoicing volumes."""
        return await self._one(
            "InvoicingVolumeHistory", VOLUME_HISTORY_QUERY, {"siteReference": site}, "invoicingVolumeHistory"
        )

    async def links(self) -> Any:
        """Account menu and quick-scan product links shown in the app."""
        return [await self._one("AccountMenuLinks", LINKS_QUERY, {}, "accountMenuLinks"),
                await self._one("QuickscanProductLinks", QUICKSCAN_QUERY, {}, "quickscanProductLinks")]

    async def brands(self, kind: str) -> Any:
        """Brands that can be connected for battery, hvac or pv."""
        op, root = BRANDS[kind]
        return await self._one(op, f"query {op} {{ {root} {{ brand connectMode provider }} }}", {}, root)

    async def connect_requests(self, kind: str) -> Any:
        """Open requests to connect a device."""
        op, root = CONNECT_REQUESTS[kind]
        return await self._one(op, f"query {op} {{ {root} {{ brand error id status }} }}", {}, root)

    async def battery_settings(self, device_id: str) -> Any:
        """Current battery mode, strategy and threshold price with the allowed values."""
        return await self._one(
            "SmartBatterySettings", BATTERY_SETTINGS_QUERY, {"deviceId": device_id}, "smartBatterySettings"
        )
