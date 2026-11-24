import pytest
from python_frank_energie.exceptions import RequestException

from custom_components.frank_energie_insights.api import TodayClient


class Recorder(TodayClient):
    def __init__(self, response):
        super().__init__()
        self.response = response
        self.calls = []

    async def _query(self, query, *args, **kwargs):
        self.calls.append(query)
        return self.response


@pytest.mark.asyncio
async def test_usage_asks_for_provisional_fields_and_the_given_day():
    client = Recorder({"data": {"periodUsageAndCosts": {"electricity": {"items": []}}}})
    out = await client.usage_for_day("SITE1", "2026-11-24")
    q = client.calls[0]
    assert q.operation_name == "PeriodUsageAndCosts"
    assert q.variables == {"siteReference": "SITE1", "date": "2026-11-24"}
    assert "costsProvisional" in q.query and "granularity" in q.query
    assert out == {"electricity": {"items": []}}


@pytest.mark.asyncio
async def test_data_envelope_is_optional_and_nulls_become_none():
    assert await Recorder({"periodUsageAndCosts": None}).usage_for_day("S", "2026-11-24") is None
    assert await Recorder({"data": {}}).current_period_summary("S") is None


@pytest.mark.asyncio
async def test_meter_readings_pass_the_date():
    client = Recorder({"data": {"actualAndExpectedMeterReadings": {"actualHourReadings": [1]}}})
    assert (await client.meter_readings_for_day("S", "2026-11-24"))["actualHourReadings"] == [1]
    assert client.calls[0].variables["date"] == "2026-11-24"


@pytest.mark.asyncio
async def test_sites_filters_garbage():
    client = Recorder({"data": {"userSites": [{"reference": "A"}, "x", None]}})
    assert await client.sites() == [{"reference": "A"}]


@pytest.mark.asyncio
async def test_non_dict_response_is_an_error():
    with pytest.raises(RequestException):
        await Recorder(None).sites()


@pytest.mark.asyncio
async def test_headers_identify_this_integration_not_the_app():
    client = TodayClient()
    headers = await client._prepare_query_headers(
        type("Q", (), {"operation_name": "UserSites"})(), None
    )
    assert headers["x-graphql-client-name"] == "ha-frank-energie-insights"
    assert "x-graphql-client-os" not in headers


def test_library_token_attributes_contract():
    """The pinned library release exposes authToken / refreshToken (the repo's main differs)."""
    from python_frank_energie.authentication import Authentication

    auth = Authentication("a.b.c", "d.e.f")
    assert auth.authToken == "a.b.c" and auth.refreshToken == "d.e.f"
