import asyncio, json, base64, hashlib, sys, types, datetime as dt
from pathlib import Path
from cryptography.fernet import Fernet
import aiohttp
ROOT=Path('/root/frank-energie-today/custom_components/frank_energie_today')
for n,p in (('custom_components',ROOT.parent),('custom_components.frank_energie_today',ROOT)):
    m=types.ModuleType(n); m.__path__=[str(p)]; sys.modules[n]=m
from custom_components.frank_energie_today.api import TodayClient
store=lambda n: json.load(open('/mnt/hacfg/.storage/'+n))
f=Fernet(base64.urlsafe_b64encode(hashlib.sha256(store('core.uuid')['data']['uuid'].encode()).digest()))
e=[x for x in store('core.config_entries')['data']['entries'] if x['domain']=='frank_energie' and x.get('options',{}).get('password')][0]
user=e['options']['username']; pw=f.decrypt(e['options']['password'].encode()).decode()
async def main():
    async with aiohttp.ClientSession() as s:
        c=TodayClient(s); await c.login(user,pw)
        ref=(await c.sites())[0]['reference']
        today=dt.date.today()
        for label,day in (('today',today),('yesterday',today-dt.timedelta(days=1))):
            raw=await c.meter_readings_for_day(ref,day.isoformat())
            for k in ('actualHourReadings','expectedHourReadings'):
                v=(raw or {}).get(k)
                print(label,k,type(v).__name__, len(v) if hasattr(v,'__len__') else '', '| first 4:', (v[:4] if isinstance(v,list) else str(v)[:80]), '| element types:', sorted({type(x).__name__ for x in v}) if isinstance(v,list) else '')
asyncio.run(main())
