"""Live audit of every setting of the integration against a running Home Assistant (reads credentials from the stored
entry, prints no secrets). Sets each option, measures its effect, and restores the defaults at the end.
Nothing here changes anything at Frank: the write-category checks use operations that fail on missing variables."""
import base64, datetime as dt, hashlib, json, os, sys, time, urllib.request
sys.path.insert(0, '/root/homelab-api')
from cryptography.fernet import Fernet
from ha_api import rest, token, BASE

DEFAULTS = dict(write_billing=False, write_smart=False, write_messages=False, write_account=False, auto_archive_invoices=False,
                import_statistics=True, statistics_backfill_days=60, interval_account=60, interval_prices=30, interval_devices=15)
SECTIONS = {'changes': ('write_billing', 'write_smart', 'write_messages', 'write_account'),
            'invoices': ('auto_archive_invoices', 'import_statistics', 'statistics_backfill_days'),
            'refresh': ('interval_account', 'interval_prices', 'interval_devices')}
results = []
def check(name, ok, detail=''):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)

c, entries = rest('/api/config/config_entries/entry'); EID = [x['entry_id'] for x in entries if x['domain'] == 'frank_energie_insights'][0]
def ready(minimum=75, timeout=120):
    t0 = time.time(); time.sleep(4)
    while time.time() - t0 < timeout:
        st = [x for x in rest('/api/states')[1] if 'frank_insights' in x['entity_id']]
        ent = [x for x in rest('/api/config/config_entries/entry')[1] if x['entry_id'] == EID][0]
        if ent['state'] == 'loaded' and sum(1 for x in st if x['state'] not in ('unavailable', 'unknown')) >= minimum: return True
        time.sleep(3)
    return False
def set_options(**changes):
    opts = {**DEFAULTS, **changes}
    c, f = rest('/api/config/config_entries/options/flow', 'POST', {'handler': EID})
    c, r = rest('/api/config/config_entries/options/flow/' + f['flow_id'], 'POST', {s: {k: opts[k] for k in ks} for s, ks in SECTIONS.items()})
    assert r.get('type') == 'create_entry', r
    assert ready(), 'entry did not come back'
def diag():
    req = urllib.request.Request(f'{BASE}/api/diagnostics/config_entry/{EID}', headers={'Authorization': 'Bearer ' + token()})
    return json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
def svc(name, data):
    c, r = rest(f'/api/services/frank_energie_insights/{name}?return_response', 'POST', data)
    return c, (r.get('message') if isinstance(r, dict) and 'message' in r else r)

try:
    # 1. diagnostics: content and redaction
    d = diag(); blob = json.dumps(d)
    store = lambda n: json.load(open('/mnt/hacfg/.storage/' + n))
    f = Fernet(base64.urlsafe_b64encode(hashlib.sha256(store('core.uuid')['data']['uuid'].encode()).digest()))
    old = [x for x in store('core.config_entries')['data']['entries'] if x['domain'] == 'frank_energie' and x.get('options', {}).get('password')][0]
    email = old['options']['username']; mine = [x for x in store('core.config_entries')['data']['entries'] if x['domain'] == 'frank_energie_insights'][0]
    secrets = [email, mine['data'].get('auth_token', 'x'), mine['data'].get('refresh_token', 'x'), mine['data'].get('site_reference', 'x')] + [x for x in os.environ.get("FRANK_AUDIT_SECRETS", "").split(",") if x]
    leaked = [s[:6] + '…' for s in secrets if s and s in blob]
    check('diagnostics redact email, tokens, site reference and address', not leaked, ','.join(leaked))
    check('diagnostics show the options and update intervals', 'options' in d['data'] and set(d['data']['update_interval_minutes']) == {'usage', 'account', 'prices', 'devices'})
    check('defaults are in force', all(d['data']['options'].get(k, v) == v for k, v in DEFAULTS.items()), str(d['data']['options']))

    # 2. write categories: a matrix of 4 categories x 4 operations (each operation fails on missing variables once its category is on)
    OPS = {'write_billing': 'ContractPriceResolutionRequestChange', 'write_smart': 'SmartBatteryUpdateSettings', 'write_messages': 'InboxMarkMessagesAsRead', 'write_account': 'RevokeDevice'}
    ok_matrix = True
    for on in OPS:
        set_options(**{on: True})
        for key, op in OPS.items():
            c, msg = svc('call_operation', {'operation': op, 'variables': {}, 'confirm': True}); msg = str(msg)
            expect_open = key == on
            got_open = 'missing required' in msg; got_closed = 'switched off' in msg
            good = (got_open if expect_open else got_closed)
            ok_matrix &= good
            if not good: print('   mismatch:', on, 'on ->', op, ':', msg[:110])
    check('each write category opens exactly its own operations (4x4 matrix)', ok_matrix)
    set_options()
    c, msg = svc('call_operation', {'operation': 'RevokeDevice', 'variables': {}, 'confirm': True}); check('all categories off: even a confirmed change is refused', 'switched off' in str(msg))

    # 3. update intervals reach the coordinators
    set_options(interval_prices=45, interval_account=90, interval_devices=20)
    iv = diag()['data']['update_interval_minutes']; check('update intervals are applied (prices 45, account 90, devices 20)', (iv['prices'], iv['account'], iv['devices']) == (45, 90, 20), str(iv))
    set_options()

    # 4. statistics: on -> runs after a reload, off -> does not, backfill days drive a full import
    set_options(import_statistics=True); time.sleep(70)
    last = diag()['data']['statistics_last_run']; check('import_statistics on: the daily import ran after the reload', last == str(dt.date.today()), last)
    set_options(import_statistics=False); time.sleep(45)
    last = diag()['data']['statistics_last_run']; check('import_statistics off: no import after the reload', last == 'None', last)
    set_options(statistics_backfill_days=7)
    c, r = rest('/api/services/frank_energie_insights/import_statistics?return_response', 'POST', {'full': True})
    sr = r.get('service_response', {}) if isinstance(r, dict) else {}
    want = str(dt.date.today() - dt.timedelta(days=7)); check('statistics_backfill_days=7 is the default span of a full import', sr.get('first_day') == want and sr.get('days_fetched') == 7, f"{sr.get('first_day')} / {sr.get('days_fetched')} days")
    c, r = rest('/api/services/frank_energie_insights/import_statistics?return_response', 'POST', {'full': True, 'days': 3})
    sr = r.get('service_response', {}); check('the service argument days overrides the setting', sr.get('days_fetched') == 3, str(sr.get('days_fetched')))
    set_options()

    # 5. auto-save of invoices
    folder = '/mnt/hacfg/frank_invoices'; victim = sorted(x for x in os.listdir(folder) if x.endswith('.pdf'))[5]; path = f'{folder}/{victim}'
    def refresh(): rest('/api/services/homeassistant/update_entity', 'POST', {'entity_id': 'sensor.frank_insights_number_of_invoices'})
    set_options(auto_archive_invoices=True); os.remove(path); time.sleep(1); refresh()
    back = any(time.sleep(3) or os.path.exists(path) for _ in range(15)); check('auto-save on: a missing PDF is fetched again by itself', back)
    set_options(auto_archive_invoices=False); os.remove(path) if os.path.exists(path) else None; time.sleep(1); refresh(); time.sleep(30)
    check('auto-save off: a missing PDF stays missing until you ask', not os.path.exists(path))
    svc('save_invoices', {}); time.sleep(8); check('save_invoices restores it', os.path.exists(path))
finally:
    try: set_options(); print('defaults restored')
    except Exception as e: print('RESTORE FAILED', e)
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
