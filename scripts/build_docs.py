"""Generates docs/operations-coverage.md (all 177 operations) and docs/write-operations.md from the decompile notes."""
import json, re, sys, types
from pathlib import Path
N = Path('/root/frank-re/notes'); OUT = Path('/root/frank-energie-insights/docs')
R = Path('/root/frank-energie-insights/custom_components/frank_energie_insights')
for n, p in (('custom_components', R.parent), ('custom_components.frank_energie_insights', R)):
    m = types.ModuleType(n); m.__path__ = [str(p)]; sys.modules[n] = m
from custom_components.frank_energie_insights.settings import category_of, WRITE_CATEGORIES

ops_bundled = json.load(open(R / 'operations.json'))
status = {**json.load(open(N / 'operation-status.json')), **json.load(open(N / 'operation-status-followups.json'))}
owners = json.load(open(N / 'op-owners.json'))
screens = {}
for line in open(N / 'screen-operations.md'):
    m = re.match(r'- \*\*(\w+)\*\*: (.*)', line)
    if m:
        for op in re.findall(r'(\w+) \((?:query|mutation)\)', m.group(2)):
            screens.setdefault(op, []).append(m.group(1))
all_ops = {}
for p in sorted((N / 'operations').glob('*.graphql')):
    if p.name.startswith('_'): continue
    doc = p.read_text(); m = re.match(r'\s*(query|mutation|subscription)\s+(\w+)', doc)
    if m: all_ops[m.group(2)] = m.group(1)

SENSOR = {
 'PeriodUsageAndCosts': 'sensors: usage, cost, net cost, hourly attributes', 'CostsDelta': 'sensors: month expected/actual/difference',
 'Invoices': 'sensors + invoices card', 'InvoicePdfUrl': 'invoices card, service get_invoice_pdf_url', 'InvoicingVolumes': 'sensors: yearly volumes',
 'MarketPrices': 'sensors: price now/next/low/high/average, level, charts', 'SessionPrices': 'sensors: price components',
 'WeightedAveragePrices': 'sensors + hourly attribute', 'Me': 'sensors: advance payment, contract, grid operator, meter (no personal fields)',
 'ContractPriceResolutionState': 'sensor + select price interval', 'SmartPvSystems': 'sensors', 'SmartPvSystemSummary': 'sensors',
 'SmartFeedInSessions': 'sensors: month result, bonus, savings, per-day chart', 'UserSmartFeedIn': 'sensor: feature availability',
 'UserSmartTrading': 'sensor: feature availability', 'UserSmartCharging': 'sensor: feature availability', 'UserSmartHvac': 'sensor: feature availability',
 'UserSmartPools': 'sensor: feature availability', 'InboxMessageStats': 'sensor', 'InboxMessages': 'sensor attributes', 'AppNotice': 'sensor',
 'TreeCertificates': 'sensor', 'EreCertificates': 'sensor', 'MyDevices': 'sensor', 'MeterReadingsExports': 'sensor',
 'SmartBatteries': 'device sensors (not verifiable here)', 'SmartBatterySummary': 'device sensors (not verifiable here)', 'SmartBatterySessions': 'device sensors (not verifiable here)',
 'SmartHvacs': 'device sensors (not verifiable here)', 'SmartHvacSummary': 'device sensors (not verifiable here)', 'SmartHvacSessions': 'device sensors (not verifiable here)',
 'SmartPools': 'device sensors (not verifiable here)', 'SmartPoolSummary': 'device sensors (not verifiable here)',
 'EnodeChargers': 'device sensors (not verifiable here)', 'EnodeVehicles': 'device sensors (not verifiable here)',
 'UserRewardsData': 'sensor: active friends (+ rewards as attributes)', 'UserGridCongestionConsent': 'sensor: congestion consent',
 'SmartPvSystem2': 'sensors: panel capacity and yearly estimate', 'SmartFeedInSession': 'sensor: result yesterday + quarter-hour chart',
 'InvoicingVolumeHistory': 'sensor: volume updates', 'AccountMenuLinks': 'sensor: links', 'QuickscanProductLinks': 'sensor: links',
 'SmartBatterySupportedBrands': 'feature sensor attribute', 'SmartHvacsSupportedBrands': 'feature sensor attribute', 'SmartPvSystemsSupportedBrands': 'feature sensor attribute',
 'SmartBatteryGetConnectRequests': 'feature sensor attribute', 'SmartHvacGetConnectRequests': 'feature sensor attribute', 'SmartPvSystemGetConnectRequests': 'feature sensor attribute',
 'SmartBatterySettings': 'read by the service update_battery_settings',
}
NAMED = {'ContractPriceResolutionRequestChange': 'select (off by default) + service set_price_resolution', 'InboxMarkMessagesAsRead': 'button + service mark_messages_read',
         'CreateMeterReadingsExport': 'service create_meter_export', 'DeleteMeterReadingsExport': 'service delete_meter_export',
         'GetMeterReadingsExportPresignedUrl': 'service get_meter_export_url', 'SmartHomeUpdateSettings': 'service set_power_peak_limit',
         'SmartBatteryUpdateSettings': 'service update_battery_settings (shape read from the app, unverified)',
         'SmartHvacUpdateSettings': 'service update_hvac_temperatures (shape read from the app, unverified)',
         'EnodeUpdateChargerChargeSettings': 'service update_charge_settings (shape from the Frank library, unverified)', 'EnodeUpdateVehicleChargeSettings': 'service update_charge_settings (shape from the Frank library, unverified)',
         'EnodeEnableSmartCharging': 'service set_smart_charging', 'EnodeDisableSmartCharging': 'service set_smart_charging',
         'InvoicingVolumeRequestUpdate': 'service update_invoicing_volumes (shape read from the app, unverified)'}
BLOCK = {
 'Login': 'security', 'Logout': 'security', 'RenewToken': 'handled by the library', 'CreatePassword': 'security', 'UpdatePassword': 'security', 'RequestResetPassword': 'security',
 'CheckResetPasswordToken': 'security', 'RequestEmailChange': 'security', 'UpdatePhoneNumber': 'security', 'UpdateMailingAddress': 'personal data', 'PendingEmailChange': 'personal data',
 'AddPushNotificationToken': 'phone-specific', 'RemovePushNotificationToken': 'phone-specific', 'ReportPushNotificationPermission': 'phone-specific',
 'TermsAccept': 'legal consent', 'SubscriptionEndSubscription': 'irreversible contract change', 'SubscriptionConfirmSubscription': 'legal consent',
 'HelpSearchTrackEvent': 'app analytics', 'HelpSearchOpenSuggestedArticle': 'app analytics', 'UserLogAppActivity': 'app analytics', 'SubmitFeedback': 'app feedback',
 'IntrospectionQuery': 'disabled by the server', 'UserUpsertInviteLink': 'marketing', 'UpdateUserSettings': 'app preferences',
}
def ha(op, kind):
    if op in BLOCK: return f'not ported: {BLOCK[op]}'
    if op in NAMED: return NAMED[op]
    if op in SENSOR: return SENSOR[op]
    if kind == 'mutation':
        return f'service call_operation (needs confirm and the "{category_of(op)}" category)' if op in ops_bundled else 'n/a'
    return 'service call_operation' if op in ops_bundled else 'n/a'
def live(op, kind):
    if kind == 'mutation': return 'executed once, harmlessly (success)' if op == 'InboxMarkMessagesAsRead' else 'not executed'
    s = status.get(op); 
    if not s: return 'not run'
    return {'ok': 'works (NL account)', 'error': 'error: ' + s.get('reason', '')[:50], 'skipped': 'not run (needs ' + s.get('reason', '').replace('needs ', '')[:40] + ')'}[s['status']]
def where(op):
    sc = screens.get(op, [])
    if sc: return ', '.join(sc[:3]) + (' …' if len(sc) > 3 else '')
    ow = [o for o in owners.get(op, []) if not o.startswith('_')][:3]
    return ('via ' + ', '.join(ow)) if ow else 'no direct use found (static analysis)'
rows = ['# Coverage of all %d operations of the Frank app (4.37.0)\n' % len(all_ops),
        'Generated by `scripts/build_docs.py`. *In the app*: screens that reach the operation, otherwise the hooks/components that use it. '
        '*Live*: verified against a Dutch account. *In HA*: where it ended up.\n', '| Operation | Kind | In the app | Live | In HA |', '|---|---|---|---|---|']
for op in sorted(all_ops):
    k = all_ops[op]; rows.append(f'| {op} | {k} | {where(op)} | {live(op,k)} | {ha(op,k)} |')
n_sens = sum(1 for o in all_ops if o in SENSOR or o in NAMED); n_block = sum(1 for o in all_ops if o in BLOCK)
rows.append(f'\n{len(all_ops)} operations: {n_sens} have a dedicated sensor/entity/service, {n_block} are deliberately not ported, '
            f'the rest ({len(all_ops)-n_sens-n_block}) are reachable through `call_operation`.')
(OUT / 'operations-coverage.md').write_text('\n'.join(rows) + '\n')

# write operations
def ret_fields(doc):
    m = re.search(r'\)\s*\{\s*([^{}]*?)\s*\}\s*\}\s*$', re.sub(r'\s+', ' ', doc))
    return m.group(1) if m else ''
w = ['# Write operations\n', 'All changing operations that can be run with `frank_energie_insights.call_operation` (with `confirm: true`). '
     'Each belongs to a category that must be enabled under *Configure* first (everything is off by default).\n',
     '**Input objects:** the server does not allow introspection, so the field names inside `input`/`settings` objects cannot be read from it. '
     'Where the app uses an object, the table lists the fields of the response; the input usually mirrors those (an inference, not verified). '
     'Only `InboxMarkMessagesAsRead` (empty list) has been executed against a real account.\n',
     '| Operation | Category | Variables | Response fields (hint for input objects) |', '|---|---|---|---|']
for op, o in sorted(ops_bundled.items()):
    if o['type'] != 'mutation': continue
    vs = ', '.join(f'`{k}`: {t}' for k, t in o['variables'].items()) or '-'
    w.append(f'| {op} | {category_of(op)} | {vs} | {ret_fields(o["document"])[:110] or "-"} |')
w.append('''
## Request shapes read from the app

The server hides its schema, so these come from the Frank app's own code. **None has been run against a real device or
contract change**; the named services start from the current values and change only what you ask. Sources: the app's code, and where noted the `python-frank-energie` library (the same shape in two independent implementations is the best evidence available without schema access).

| Operation | Variables as the app builds them | Service |
|---|---|---|
| SmartBatteryUpdateSettings | `deviceId`, `settings: {batteryMode, selfConsumptionTradingThresholdPrice, imbalanceTradingStrategy}`; the strategy is only sent for the modes `IMBALANCE_TRADING` and `TRADING` | `update_battery_settings` |
| SmartHvacUpdateSettings | `deviceId`, `settings: {temperatureLowerBound, temperatureUpperBound}` (the library also lists `mode`) | `update_hvac_temperatures` |
| EnodeUpdateChargerChargeSettings / EnodeUpdateVehicleChargeSettings | `input: {chargerId \\| vehicleId (= id of the charge settings), deadline, isSmartChargingEnabled, isSolarChargingEnabled, minChargeLimit, maxChargeLimit, hourMonday … hourSunday}`; all 13 fields every time (no partial updates; library) | `update_charge_settings` |
| EnodeEnableSmartCharging / EnodeDisableSmartCharging | no variables | `set_smart_charging` |
| InvoicingVolumeRequestUpdate | `input: {siteReference, electricity, gas, feedIn}` | `update_invoicing_volumes` |
| SmartHomeUpdateSettings | `siteReference`, `powerPeakLimit` | `set_power_peak_limit` |

Not found anywhere: the input of `SmartPoolUpdateSettings` and `EnodeUpdateAllVehicleChargeSettings`; use `call_operation` with the response fields above as a hint.
''')
w.append('\nExample:\n\n```yaml\nservice: frank_energie_insights.call_operation\ndata:\n  operation: SmartHomeUpdateSettings\n  confirm: true\n  variables:\n    powerPeakLimit: 5.5\n```\n')
(OUT / 'write-operations.md').write_text('\n'.join(w))
print(len(all_ops), 'ops;', n_sens, 'dedicated;', n_block, 'blocked;', sum(1 for o in ops_bundled.values() if o['type']=='mutation'), 'write ops documented')
