# Frank Energie app 4.37.0: feature map and port status

Clean-room: this lists *what the app does* (operation names, field names, behaviour observed against the live API
for an NL account). No app code, assets or texts are included. Live status per operation: `operation-status.md`.

## Ported (read-only sensors + dashboard)
| App feature | Operations | In this integration |
|---|---|---|
| Insights: yesterday usage and costs | PeriodUsageAndCosts | usage/cost per category, net cost, data-arrival times |
| Month costs expected vs actual | CostsDelta, MonthSummary | month expected/actual/difference + per-day chart |
| Invoices | Invoices | previous / current / upcoming invoice |
| Advance payment, contract | Me (no personal fields), ContractPriceResolutionState | termijnbedrag, contract, price interval (PT15M/PT60M) |
| Invoicing volumes | InvoicingVolumes | yearly volume per category (+ grid-operator volume) |
| Average prices | WeightedAveragePrices | yesterday's weighted average per category |
| Smart feed-in (solar) | SmartPvSystems, SmartPvSystemSummary, SmartFeedInSessions | month result/bonus/savings/injected, total result, status, per-day chart |

## Works for NL but not ported (low value as sensors, or write operations)
Prices per slot (`MarketPrices`, `SessionPrices`: covered by the existing `frank_energie` integration), meter-reading exports,
inbox messages, tree/ERE certificates, push-notification settings, price alerts, devices/sessions, help search.

## Not available for this account / country (verified)
- `CurrentPeriodSummary`, `PushNotificationPriceThresholdAlert`, `VirtualWallets`: not supported in NL.
- Smart charging (Enode), smart trading/battery, smart HVAC, smart pool: not enabled for the account. Operations exist and
  would need a device id; `SmartHvacsSupportedBrands` etc. answer, so connecting a device is possible in the app.
- `IntrospectionQuery`: disabled on the server; field sets come from the app's own documents.

## Not portable (by nature)
Live usage today (Frank has no data for today), push/biometrics, contract change/moving/payments, any mutation.

## Candidate next features (need a device the account does not have)
Smart battery sessions/summary, smart HVAC sessions, EV charging sessions: parsers can be written from the operation
documents, but cannot be verified without a device. Left out on purpose.
