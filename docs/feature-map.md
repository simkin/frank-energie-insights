# Frank Energie app 4.37.0: feature map and port status

Clean-room: this lists *what the app does* (operation names, field names, behaviour observed against the live API
for an NL account). No app code, assets or texts. Live status per operation: `operation-status.md`.

## Ported as sensors (verified live)
Usage/costs (`PeriodUsageAndCosts`, `CostsDelta`, `MonthSummary`), prices and components (`MarketPrices`, `SessionPrices`,
`WeightedAveragePrices`), invoices (`Invoices`, `InvoicePdfUrl` as service), contract and account facts (`Me` without
personal fields, `ContractPriceResolutionState`, `InvoicingVolumes`), smart feed-in and PV (`SmartPvSystems`,
`SmartPvSystemSummary`, `SmartFeedInSessions`), feature availability (`UserSmart*`), inbox, service notice, certificates,
logged-in devices, meter exports.

## Ported, built from the operation descriptions, NOT verifiable with this account
Smart battery, HVAC, pool, EV charger and vehicle sensors (`devices_model.py`; synthetic-data tests only; units left
off where the API does not make them certain).

## Ported as services
All 153 bundled operations through `call_operation` (reads run directly, writes need `confirm: true`), plus named
services for the common ones. Writes were never executed against a real account.

## Deliberately blocked
Login, token renewal, password, e-mail, phone, mailing address, push tokens, legal consent, subscription ending/confirming,
help/feedback tracking, invite links, user settings. Reason: account security, phone-specific, or irreversible without the user at the screen.

## Not available (verified)
`CurrentPeriodSummary`, `PushNotificationPriceThresholdAlert`, `VirtualWallets`: not supported in NL.
`IntrospectionQuery`: disabled on the server. `DocumentContract`/`RateCardDocument`/`NonDynamicContractPrices`: empty for a switched dynamic contract.

## Not portable by nature
Live usage today (Frank has no data for today), push/biometrics, payments.
