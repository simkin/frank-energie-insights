# App-pariteit per scherm

Gegenereerd uit de decompile (`screen-operations.md`) en `operations.json`. Login/Logout/UserSites/UserLogAppActivity zijn weggelaten (gedeelde auth-ruis).

| Scherm | Toont (leesoperaties) | Acties (schrijfoperaties) | In HA |
|---|---|---|---|
| AboutTheAppScreen | Me, TermsDocument | - | sensor/kaart; service (call_operation) |
| AcceptedRewardsScreen | UserRewardsData | - | sensor/kaart |
| AccountScreen | AccountMenuLinks, Me, TreeCertificates, UserCountry | - | sensor/kaart |
| BatteryModeSettingsScreen | SmartBattery, SmartBatterySettings, UserSmartTrading | - | sensor/kaart; service (call_operation) |
| BatterySessionsOverviewScreen | SmartBatterySessions, SmartBatterySummary, UserSmartTrading | - | sensor/kaart |
| BatterySettingsScreen | UserSmartCharging, UserSmartFeedIn, UserSmartHvac, UserSmartTrading | - | sensor/kaart |
| ChargingSessionDetailScreen | EnodeSessionDetails, UserSmartCharging | - | sensor/kaart |
| ChargingSessionsOverviewScreen | EnodeSessions, UserSmartCharging | - | sensor/kaart |
| ConnectionsScreen | Me, UserCountry | - | sensor/kaart |
| ConsumptionHistoryScreen | InvoicingVolumeHistory | - | sensor/kaart |
| DeveloperInfoScreen | Me | - | sensor/kaart |
| DevicesScreen | MyDevices | RevokeAllOtherDevices, RevokeDevice | sensor/kaart; service (call_operation) |
| ExpectedConsumptionExpectedCostsScreen | InvoicingVolumeExpectedCosts, UserCountry | - | sensor/kaart |
| ExpectedConsumptionScreen | InvoicingVolumes | - | sensor/kaart |
| ExportDataScreen | Me | CreateMeterReadingsExport, DeleteMeterReadingsExport | sensor/kaart; service (call_operation) |
| FeedInResultsDetailsScreen | SmartFeedInSessions, SmartPvSystemSummary, UserSmartFeedIn | - | sensor/kaart |
| FeedInResultsHomeScreen | Me, SmartPvSystemSummary, UserSmartFeedIn | - | sensor/kaart |
| FeedbackScreen | - | SubmitFeedback | blocked |
| GridCongestionOptInScreen | Me, UserGridCongestionConsent | GridCongestionSaveConsent | sensor/kaart; service (call_operation) |
| GridCongestionSteeringScreen | EnodeChargers, EnodeVehicles, SmartBatteries, SmartHvacs, UserGridCongestionConsent, UserSmartCharging, UserSmartHvac, UserSmartTrading | EnodeUpdateChargerChargeSettings, EnodeUpdateVehicleChargeSettings | sensor/kaart; service (call_operation) |
| HeatingDetailsScreen | UserSmartCharging, UserSmartFeedIn, UserSmartHvac, UserSmartTrading | - | sensor/kaart |
| HeatingResultsDetailsScreen | SmartHvacSessions, SmartHvacSummary, UserSmartHvac | - | sensor/kaart |
| HeatingResultsHomeScreen | SmartHvac, SmartHvacSummary, UserSmartHvac | SmartHvacDelete | sensor/kaart; service (call_operation) |
| HeatingTemperatureSettingsScreen | SmartHvacSettings | - | service (call_operation) |
| HelpSearchScreen | HelpSearch, HelpSearchSuggestions | - | service (call_operation) |
| HomeScreen | Me | - | sensor/kaart |
| InboxScreen | InboxMessages | InboxMarkMessagesAsRead | sensor (berichten als attribuut) + knop |
| InsightsScreen | Me, MonthInsights, PeriodUsageAndCosts, UserCountry, WeightedAveragePrices | - | sensor/kaart |
| InvoicesScreen | Invoices, InvoicePdfUrl | - | **kaart** (uitgelicht, aankomend, oudere per jaar, bekijken/downloaden) + save_invoices |
| MarketPriceChartSettingsScreen | ContractPriceResolutionState, Me, UserCountry | - | sensor/kaart |
| MarketPriceResolutionScreen | ContractPriceResolutionState | ContractPriceResolutionRequestChange | select + service; sensor/kaart |
| PanelGroupDetailsScreen | UserSmartFeedIn | - | sensor/kaart |
| PaymentDetailsScreen | Me, UserCountry | - | sensor/kaart |
| PeakLimitScreen | Me, SmartHomeSettings | SmartHomeUpdateSettings | sensor/kaart; service (call_operation) |
| PersonalInformationScreen | Me | - | sensor/kaart |
| PoolHomeScreen | SmartPoolSummary | - | sensor/kaart |
| PoolRuntimeScreen | SmartPools, UserSmartPools | SmartPoolUpdateSettings | sensor/kaart; service (call_operation) |
| PoolSessionsScreen | SmartPoolSessions, SmartPoolSummary | - | sensor/kaart |
| RequestUpdateScreen | InvoicingVolumes | - | sensor/kaart |
| SelectBrandScreen | UserSmartFeedIn | - | sensor/kaart |
| SmartBatteryDetailsScreen | Me, SmartBatterySession, UserSmartTrading | - | sensor/kaart; service (call_operation) |
| SmartBatteryScreen | SmartBattery, SmartBatterySession, SmartBatterySessions, SmartBatterySummary, UserSmartTrading | - | sensor/kaart; service (call_operation) |
| SmartChargerOnboardingScreen | - | EnodeLinkCharger | service (call_operation) |
| SmartChargingNotPossibleScreen | UserSmartCharging | - | sensor/kaart |
| SmartChargingVehicleInformationScreen | EnodeChargers, EnodeVehicles, SolarPanelsPrompt, UserSmartCharging | EnodeDeleteCharger, EnodeDeleteVehicle, EnodeUpdateAllVehicleChargeSettings, EnodeUpdateChargerChargeSettings, EnodeUpdateVehicleChargeSettings | sensor/kaart; service (call_operation) |
| SmartChargingVehicleOrChargerScreen | EnodeChargers, EnodeVehicles, Me, UserSmartCharging | EnodeDeleteCharger, EnodeDeleteVehicle, EnodeUpdateAllVehicleChargeSettings, EnodeUpdateChargerChargeSettings, EnodeUpdateVehicleChargeSettings | sensor/kaart; service (call_operation) |
| SmartFeedInDetailsScreen | SmartFeedInSession, UserSmartFeedIn | - | sensor/kaart |
| SmartHomeScreen | EnodeChargers, EnodeVehicles, EreCertificates, QuickscanProductLinks, SmartBatteries, SmartHvacs, SmartPools, SmartPvSystems, UserSmartCharging, UserSmartFeedIn, UserSmartHvac, UserSmartPools, UserSmartTrading | EnodeDeleteCharger, EnodeDeleteVehicle, EnodeUpdateAllVehicleChargeSettings, EnodeUpdateChargerChargeSettings, EnodeUpdateVehicleChargeSettings | sensor/kaart; service (call_operation) |
| SmartHvacDetailsScreen | Me, SmartHvacSession, UserSmartHvac | - | sensor/kaart; service (call_operation) |
| SmartOnboardingLoadingScreen | EnodeChargers, EnodeVehicles, SolarPanelsPrompt, UserSmartCharging | EnodeDeleteCharger, EnodeDeleteVehicle, EnodeUpdateAllVehicleChargeSettings, EnodeUpdateChargerChargeSettings, EnodeUpdateVehicleChargeSettings | sensor/kaart; service (call_operation) |
| SmartPoolDaySessionScreen | SmartPoolSession | - | sensor/kaart |
| SolarDetailsScreen | UserSmartCharging, UserSmartFeedIn, UserSmartHvac, UserSmartTrading | - | sensor/kaart |
| SolarWalletSettingsScreen | Me, VirtualWallets | - | sensor/kaart |
| SolarWalletsScreen | VirtualWalletTransactions, VirtualWallets | - | sensor/kaart |
| TreeCertificatesDetailScreen | TreeCertificates | - | sensor/kaart |
| TreeCertificatesScreen | TreeCertificates | - | sensor/kaart |
| UpcomingRewardsScreen | UserRewardsData | - | sensor/kaart |
| UpdateMailingAddressScreen | Me | - | sensor/kaart |
| UpdatePhoneScreen | Me | - | sensor/kaart |
| UpdateUsageScreen | InvoicingVolumes | - | sensor/kaart |
| UserSettingsScreen | Me, UserCountry | - | sensor/kaart |
