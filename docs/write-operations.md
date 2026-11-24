# Write operations

All changing operations that can be run with `frank_energie_insights.call_operation` (with `confirm: true`). Each belongs to a category that must be enabled under *Configure* first (everything is off by default).

**Input objects:** the server does not allow introspection, so the field names inside `input`/`settings` objects cannot be read from it. Where the app uses an object, the table lists the fields of the response; the input usually mirrors those (an inference, not verified). Only `InboxMarkMessagesAsRead` (empty list) has been executed against a real account.

| Operation | Category | Variables | Response fields (hint for input objects) |
|---|---|---|---|
| ContractPriceResolutionRequestChange | billing | `connectionId`: String!, `resolution`: PriceResolution! | - |
| CreateMeterReadingsExport | messages | `EAN`: String!, `format`: ExportFormat, `period`: String! | EAN createdAt filename id key period segment status updatedAt |
| CreatePushNotificationPriceAlert | messages | `input`: CreatePushNotificationPriceAlertInput! | - |
| DeleteMeterReadingsExport | messages | `id`: String! | - |
| DeleteSmartBattery | smart | `deviceId`: String! | success |
| DisableSmartTrading | smart | - | - |
| EnodeDeleteCharger | smart | `chargerId`: String! | - |
| EnodeDeleteVehicle | smart | `vehicleId`: String! | - |
| EnodeDisableSmartCharging | smart | - | - |
| EnodeEnableSmartCharging | smart | - | - |
| EnodeLinkCharger | smart | - | - |
| EnodeLinkVehicle | smart | - | - |
| EnodeUpdateAllVehicleChargeSettings | smart | `input`: EnodeUpdateAllVehicleChargeSettingsInputType! | - |
| EnodeUpdateChargerChargeSettings | smart | `input`: EnodeUpdateChargerChargeSettingsInputType! | - |
| EnodeUpdateVehicleChargeSettings | smart | `input`: EnodeUpdateVehicleChargeSettingsInputType! | - |
| EreCertificatesAuthLink | billing | - | - |
| EreCertificatesRegister | billing | `agreed`: Boolean!, `siteReference`: String! | authUrl copyKey failureReason notClaimableReason retryable status |
| EreCertificatesWithdrawConsent | billing | - | - |
| GetMeterReadingsExportPresignedUrl | messages | `id`: String! | url |
| GridCongestionSaveConsent | billing | `agreed`: Boolean! | success |
| InboxMarkMessagesAsRead | messages | `ids`: [String!]! | success updatedIds |
| InvoicingVolumeRequestUpdate | billing | `input`: RequestUpdateInvoicingVolumesInput! | message status |
| RevokeAllOtherDevices | account | `currentInstallationId`: String! | - |
| RevokeDevice | account | `appDeviceId`: String! | - |
| SmartBatteryCompleteConnectingBattery | smart | `brand`: String, `checkCode`: String, `deviceId`: String, `ean`: String!, `provider`: String!, `redirectUrl`: String, `sessionId`: String | reason sessionId success |
| SmartBatteryDismissConnectRequest | smart | `connectRequestId`: String! | reason success |
| SmartBatterySendMessage | smart | `body`: String!, `brand`: String, `cluster`: String, `context`: String!, `ean`: String | reason success |
| SmartBatteryUpdateSettings | smart | `deviceId`: String!, `settings`: SmartBatteryUpdateSettingsInput! | batteryMode congestionSteeringEnabled createdAt imbalanceTradingStrategy selfConsumptionTradingThresholdPrice  |
| SmartFeedInDisable | smart | - | - |
| SmartHomeUpdateSettings | smart | `powerPeakLimit`: Float, `siteReference`: String! | powerPeakLimit |
| SmartHvacCompleteConnectingHvac | smart | `brand`: String, `deviceId`: String, `ean`: String!, `provider`: String!, `redirectUrl`: String, `sessionId`: String | reason sessionId success |
| SmartHvacDelete | smart | `deviceId`: String! | success |
| SmartHvacDisable | smart | - | - |
| SmartHvacDismissConnectRequest | smart | `connectRequestId`: String! | reason success |
| SmartHvacSendMessage | smart | `body`: String!, `brand`: String, `cluster`: String, `context`: String!, `ean`: String | reason success |
| SmartHvacUpdateSettings | smart | `deviceId`: String!, `settings`: SmartHvacUpdateSettingsInput! | congestionSteeringEnabled createdAt mode temperatureLowerBound temperatureUpperBound updatedAt |
| SmartPoolCompleteConnecting | smart | `connectionId`: String!, `deviceId`: String, `provider`: String!, `redirectUrl`: String, `sessionId`: String | reason sessionId success |
| SmartPoolDelete | smart | `deviceId`: String! | success reason |
| SmartPoolUpdateSettings | smart | `deviceId`: String!, `settings`: SmartPoolUpdateSettingsInput! | heatingHoursJanuary heatingHoursFebruary heatingHoursMarch heatingHoursApril heatingHoursMay heatingHoursJune  |
| SmartPvSystemAddPanelGroup | smart | `input`: SmartPvSystemPanelGroupInput!, `pvSystemId`: ID! | id position azimuth tilt capacityKwp annualKwh panelCount installationDate |
| SmartPvSystemCompleteConnectingPvSystem | smart | `brand`: String, `deviceId`: String, `ean`: String!, `provider`: String!, `redirectUrl`: String, `sessionId`: String | - |
| SmartPvSystemCompleteOnboarding | smart | `panelGroups`: [SmartPvSystemPanelGroupInput!]!, `pvSystemId`: ID! | id onboardingStatus |
| SmartPvSystemDelete | smart | `deviceId`: String! | success |
| SmartPvSystemDeletePanelGroup | smart | `groupId`: ID! | success reason |
| SmartPvSystemDismissConnectRequest | smart | `connectRequestId`: String! | reason success |
| SmartPvSystemLinkNoneToProvider | smart | `externalReference`: String!, `inverterSerialNumbers`: [String!], `provider`: String!, `pvSystemId`: ID! | id brand provider onboardingStatus |
| SmartPvSystemSendMessage | smart | `body`: String!, `brand`: String, `cluster`: String, `context`: String!, `ean`: String | reason success |
| SmartPvSystemUpdate | smart | `input`: UpdateSmartPvSystemInput!, `pvSystemId`: ID! | id installationDate |
| SmartPvSystemUpdatePanelGroup | smart | `groupId`: ID!, `input`: SmartPvSystemPanelGroupInput! | id position azimuth tilt capacityKwp annualKwh panelCount installationDate |
| SolarPanelsPromptAnswer | smart | `answer`: HasSolarPanels! | success |
| UpdatePushNotificationPriceAlert | messages | `id`: String!, `input`: UpdatePushNotificationPriceAlertInput! | - |
| UpdatePushNotificationPriceThresholdAlert | messages | `input`: UpdatePushNotificationPriceThresholdAlertInput! | id isEnabled threshold |
| VirtualWalletLinkContract | billing | `contractId`: String!, `virtualWalletId`: String! | reason success |
| VirtualWalletUnlinkContract | billing | `contractId`: String!, `virtualWalletId`: String! | reason success |
| VirtualWalletUpdateContract | billing | `contractId`: String!, `virtualWalletId`: String!, `weight`: Float! | reason success |

## Request shapes read from the app

The server hides its schema, so these come from the Frank app's own code. **None has been run against a real device or
contract change**; the named services start from the current values and change only what you ask. Sources: the app's code, and where noted the `python-frank-energie` library (the same shape in two independent implementations is the best evidence available without schema access).

| Operation | Variables as the app builds them | Service |
|---|---|---|
| SmartBatteryUpdateSettings | `deviceId`, `settings: {batteryMode, selfConsumptionTradingThresholdPrice, imbalanceTradingStrategy}`; the strategy is only sent for the modes `IMBALANCE_TRADING` and `TRADING` | `update_battery_settings` |
| SmartHvacUpdateSettings | `deviceId`, `settings: {temperatureLowerBound, temperatureUpperBound}` (the library also lists `mode`) | `update_hvac_temperatures` |
| EnodeUpdateChargerChargeSettings / EnodeUpdateVehicleChargeSettings | `input: {chargerId \| vehicleId (= id of the charge settings), deadline, isSmartChargingEnabled, isSolarChargingEnabled, minChargeLimit, maxChargeLimit, hourMonday … hourSunday}`; all 13 fields every time (no partial updates; library) | `update_charge_settings` |
| EnodeEnableSmartCharging / EnodeDisableSmartCharging | no variables | `set_smart_charging` |
| InvoicingVolumeRequestUpdate | `input: {siteReference, electricity, gas, feedIn}` | `update_invoicing_volumes` |
| SmartHomeUpdateSettings | `siteReference`, `powerPeakLimit` | `set_power_peak_limit` |

Not found anywhere: the input of `SmartPoolUpdateSettings` and `EnodeUpdateAllVehicleChargeSettings`; use `call_operation` with the response fields above as a hint.


Example:

```yaml
service: frank_energie_insights.call_operation
data:
  operation: SmartHomeUpdateSettings
  confirm: true
  variables:
    powerPeakLimit: 5.5
```
