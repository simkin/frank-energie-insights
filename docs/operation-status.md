# Operatiestatus (live getest 2026-11-24, NL-account, read-only queries)

Mutaties zijn nooit uitgevoerd. "ok" = antwoord ontvangen; velden staan in operations/<Naam>.graphql.

| Operatie | Status | Opmerking |
|---|---|---|
| AccountMenuLinks | ok |  |
| ActualAndExpectedMeterReadings | ok |  |
| AppNotice | ok |  |
| AppVersion | ok |  |
| ContactLinks | ok |  |
| ContractGetContractCancellationUrl | ok |  |
| ContractGetContractMovingUrl | ok |  |
| ContractPriceResolutionState | ok |  |
| CostsDelta | ok |  |
| CurrentPeriodSummary | error | Request not supported in the user's country |
| DocumentContract | error | Invalid data in response for DocumentContract |
| EnodeChargers | error | Smart charging is not enabled for this user. |
| EnodeLocations | error | Smart charging is not enabled for this user. |
| EnodeSessionDetails | skipped | needs sessionId:String! |
| EnodeSessions | error | Smart charging is not enabled for this user. |
| EnodeSummary | error | Smart charging is not enabled for this user. |
| EnodeVehicles | error | Smart charging is not enabled for this user. |
| EreCertificates | ok |  |
| EreCertificatesQuarters | ok |  |
| HelpSearch | skipped | needs query:String!, language:String! |
| HelpSearchSuggestions | skipped | needs prefix:String!, language:String! |
| InboxMessageStats | ok |  |
| InboxMessages | ok |  |
| InvoicePdfUrl | skipped | needs invoiceId:String! |
| InvoicePeriods | error | Invalid data in response for InvoicePeriods |
| Invoices | ok |  |
| InvoicingVolumeExpectedCosts | skipped | needs input:InvoicingVolumeExpectedCostsInput! |
| InvoicingVolumeHistory | ok |  |
| InvoicingVolumes | ok |  |
| MarketPrices | ok |  |
| MarketPricesAvailable | ok |  |
| Me | ok |  |
| MeterReadingsExports | ok |  |
| MonthInsights | ok |  |
| MonthSummary | ok |  |
| MyDevices | ok |  |
| NonDynamicContractPrices | error | Invalid data in response for NonDynamicContractPrices |
| PendingEmailChange | ok |  |
| PeriodUsageAndCosts | ok |  |
| PushNotificationPriceThresholdAlert | error | Request not supported in the user's country |
| QuickscanProductLinks | ok |  |
| RateCardDocument | error | Invalid data in response for RateCardDocument |
| SessionPrices | ok |  |
| SmartBatteries | error | Smart trading is not enabled for this user. |
| SmartBattery | skipped | needs deviceId:String! |
| SmartBatteryGetConnectRequestDevices | skipped | needs sessionId:String! |
| SmartBatteryGetConnectRequests | ok |  |
| SmartBatterySession | skipped | needs deviceId:String! |
| SmartBatterySessions | skipped | needs deviceId:String! |
| SmartBatterySettings | skipped | needs deviceId:String! |
| SmartBatteryStartConnectingBattery | skipped | needs provider:String! |
| SmartBatterySummary | skipped | needs deviceId:String! |
| SmartBatterySupportedBrands | ok |  |
| SmartFeedInSession | skipped | needs deviceId:String! |
| SmartFeedInSessions | skipped | needs deviceId:String! |
| SmartHomeSettings | error | Invalid data in response for SmartHomeSettings |
| SmartHvac | skipped | needs deviceId:String! |
| SmartHvacGetConnectRequestDevices | skipped | needs sessionId:String! |
| SmartHvacGetConnectRequests | ok |  |
| SmartHvacSession | skipped | needs deviceId:String! |
| SmartHvacSessions | skipped | needs deviceId:String! |
| SmartHvacSettings | skipped | needs deviceId:String! |
| SmartHvacStartConnectingHvac | skipped | needs provider:String! |
| SmartHvacSummary | skipped | needs deviceId:String! |
| SmartHvacs | error | Smart HVAC GraphQL operation failed |
| SmartHvacsSupportedBrands | ok |  |
| SmartPool | skipped | needs deviceId:String! |
| SmartPoolConnectRequestDevices | skipped | needs sessionId:String! |
| SmartPoolSession | skipped | needs deviceId:String! |
| SmartPoolSessions | skipped | needs deviceId:String! |
| SmartPoolSettings | skipped | needs deviceId:String! |
| SmartPoolStartConnecting | skipped | needs provider:String! |
| SmartPoolSummary | skipped | needs deviceId:String! |
| SmartPools | error | Invalid data in response for SmartPools |
| SmartPvSystem2 | ok |  |
| SmartPvSystemGetConnectRequestDevices | skipped | needs sessionId:String! |
| SmartPvSystemGetConnectRequests | ok |  |
| SmartPvSystemStartConnectingPvSystem | skipped | needs provider:String! |
| SmartPvSystemSummary | ok |  |
| SmartPvSystems | ok |  |
| SmartPvSystemsSupportedBrands | ok |  |
| SolarPanelsPrompt | ok |  |
| SubscriptionPropositions | skipped | needs product:String!, status:PropositionStatus! |
| TermsDocument | error | Request failed: Graphql validation error |
| TreeCertificates | ok |  |
| UserCountry | ok |  |
| UserGridCongestionConsent | ok |  |
| UserReviewLink | ok |  |
| UserRewardsData | ok |  |
| UserShouldAskForReview | ok |  |
| UserSites | ok |  |
| UserSmartCharging | ok |  |
| UserSmartFeedIn | ok |  |
| UserSmartHvac | ok |  |
| UserSmartPools | ok |  |
| UserSmartTrading | ok |  |
| VirtualWalletTransactions | skipped | needs walletId:String! |
| VirtualWallets | error | Invalid data in response for VirtualWallets |
| WeightedAveragePrices | ok |  |
