"""Shared helper for probes: logged-in TodayClient using the password stored by the old frank_energie entry.
Never prints credentials. Usage: from _probe_common import run; run(async_fn(client, site_ref))"""
import asyncio, json, base64, hashlib, sys, types
from pathlib import Path
from cryptography.fernet import Fernet
import aiohttp
ROOT = Path('/root/frank-energie-insights/custom_components/frank_energie_insights')
for n, p in (('custom_components', ROOT.parent), ('custom_components.frank_energie_insights', ROOT)):
    m = types.ModuleType(n); m.__path__ = [str(p)]; sys.modules[n] = m
from custom_components.frank_energie_insights.api import TodayClient
store = lambda n: json.load(open('/mnt/hacfg/.storage/' + n))
def creds():
    f = Fernet(base64.urlsafe_b64encode(hashlib.sha256(store('core.uuid')['data']['uuid'].encode()).digest()))
    e = [x for x in store('core.config_entries')['data']['entries'] if x['domain'] == 'frank_energie' and x.get('options', {}).get('password')][0]
    return e['options']['username'], f.decrypt(e['options']['password'].encode()).decode()
async def _main(fn):
    user, pw = creds()
    async with aiohttp.ClientSession() as s:
        c = TodayClient(s); await c.login(user, pw)
        ref = (await c.sites())[0]['reference']
        return await fn(c, ref)
def run(fn): return asyncio.run(_main(fn))
