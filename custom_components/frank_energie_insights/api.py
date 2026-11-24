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

MONTH_SUMMARY_QUERY = """
query MonthSummary($siteReference: String!) {
  monthSummary(siteReference: $siteReference) {
    lastMeterReadingDate
    expectedCostsUntilLastMeterReadingDate
    actualCostsUntilLastMeterReadingDate
    meterReadingDayCompleteness
    gasExcluded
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
      connectionId segment status contractStatus
      externalDetails { contract { contractType productName startDate endDate } }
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
    gas { averageMarketPrice averageAllInPrice perUnit }
    electricity { averageMarketPrice averageAllInPrice perUnit }
    feedIn { averageMarketPrice averageAllInPrice perUnit }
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

    async def month_summary(self, site: str) -> Any:
        """Expected versus actual costs of the month so far."""
        return await self._one(
            "MonthSummary", MONTH_SUMMARY_QUERY, {"siteReference": site}, "monthSummary"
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
