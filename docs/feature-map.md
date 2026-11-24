# Frank Energie app 4.37.0: feature map and port status

Clean-room: this lists *what the app does* (operation names, field names, behaviour observed against the live API for an NL
account). No app code, assets or texts. Per-operation detail: `operations-coverage.md` (all 177), `operation-status.md`,
`write-operations.md`, per screen: `app-parity.md`.

## Ported as sensors / entities (verified live)
Usage and costs, month costs, prices with components and level, invoices (+ PDF view/download/zip/cache), contract and
account facts (no personal fields), price interval (sensor + select), invoicing volumes, smart feed-in and PV, feature
availability, inbox, service notice, certificates, logged-in devices, meter exports.

## Ported, built from the operation descriptions, NOT verifiable with this account
Smart battery, HVAC, pool, EV charger and vehicle sensors (`devices_model.py`; synthetic-data tests only; units left off
where the API does not make them certain).

## Ported as services
All 153 bundled operations through `call_operation` (reads run directly; writes need `confirm: true` **and** their category
enabled in the settings), plus named services for the common ones. One harmless write was executed live
(`InboxMarkMessagesAsRead`, empty list). Input-object field names cannot be read from the server (introspection is off).

## Deliberately not ported
Login, token renewal, password, e-mail, phone, mailing address, push tokens, legal consent, subscription ending/confirming,
help/feedback tracking, invite links, user settings: account security, phone-specific, or needing the user at the screen.

## Not available (verified)
`CurrentPeriodSummary`, `PushNotificationPriceThresholdAlert`, `VirtualWallets`: not supported in NL. `IntrospectionQuery`:
disabled on the server. `DocumentContract`, `RateCardDocument`, `NonDynamicContractPrices`: empty for a switched dynamic contract.

## Not portable by nature
Live usage today (Frank has no data for today), push/biometrics, payments.
