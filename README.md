# Frank Energie Insights (unofficial)

Home Assistant integration that brings what the Frank Energie app shows about your **usage and costs**
into Home Assistant: today, yesterday and the running invoice period, including Frank's **provisional**
costs for hours that are not invoiced yet.

> **Status: 0.1.0, experimental.** Runs locally in a test setup. Whether Frank already has data for
> *today* depends on your meter and is decided by the Frank servers. Check the sensor
> *Latest data from Frank* and the diagnostics download to see what you get.

## What it does

| Sensor group | Source operation (as used by the app) |
|---|---|
| Usage, cost and provisional cost **today / yesterday** for electricity, gas, feed-in, plus **net cost** (electricity + gas − feed-in) | `periodUsageAndCosts(date)` |
| Hours with meter data today, completeness | `actualAndExpectedMeterReadings(date)` |
| Usage of the running invoice period | `currentPeriodSummary` |

* Costs are *final* where Frank has them, otherwise Frank's *provisional* estimate (kWh × all-in price).
  Attributes show how many slots are final or provisional and until when there is data.
* Net cost can be **negative** with a solar surplus.
* Polls every 30 minutes (2-4 requests), so well within Frank's rate limits.

## Install (local test)

1. Copy `custom_components/frank_energie_insights` to `<config>/custom_components/`.
2. Restart Home Assistant.
3. *Settings → Devices & services → Add integration → Frank Energie Insights*, and log in.

The **password is never stored**. Only the tokens are, and they are renewed automatically; if renewal
ever fails, Home Assistant asks for the password again.

The integration identifies itself as `ha-frank-energie-insights` towards the API and does not pose as the
mobile app. It runs next to the existing *Frank Energie* integration without sharing anything with it.

## Roadmap (port from the app)

1. **Done:** usage and costs today/yesterday, provisional costs, meter readings, current period.
2. Costs delta (expected vs actual per day), invoices and PDF links, month and year insights.
3. Price alerts thresholds, `SessionPrices`, non-dynamic contract prices.
4. Smart features that already exist elsewhere (battery, EV charging, heating, PV, pool): only if useful
   beyond the existing integration; account/admin operations of the app are intentionally out of scope.

## Development

```sh
python -m venv .venv && .venv/bin/pip install pytest pytest-asyncio python-frank-energie==2026.11.13 python-dateutil
.venv/bin/python -m pytest
```

The pure parts (`models.py`, `api.py`) are tested without Home Assistant. See [NOTICE.md](NOTICE.md) for
attribution. Licence: MIT.
