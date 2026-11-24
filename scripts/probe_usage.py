"""One-off probe: what does Frank return for today? Prints shapes and counts only, no secrets."""
import asyncio, json, base64, hashlib, sys, types, datetime as dt
from pathlib import Path
from cryptography.fernet import Fernet
import aiohttp
ROOT=Path('/root/frank-energie-today/custom_components/frank_energie_today')
for n,p in (('custom_components',ROOT.parent),('custom_components.frank_energie_today',ROOT)):
    m=types.ModuleType(n); m.__path__=[str(p)]; sys.modules[n]=m
from custom_components.frank_energie_today.api import TodayClient
from custom_components.frank_energie_today.models import parse_day_usage, parse_meter_readings, parse_period_summary
store=lambda n: json.load(open('/mnt/hacfg/.storage/'+n))
f=Fernet(base64.urlsafe_b64encode(hashlib.sha256(store('core.uuid')['data']['uuid'].encode()).digest()))
e=[x for x in store('core.config_entries')['data']['entries'] if x['domain']=='frank_energie' and x.get('options',{}).get('password')][0]
user=e['options']['username']; pw=f.decrypt(e['options']['password'].encode()).decode()
def describe(day,raw):
    d=parse_day_usage(raw)
    for k in ('electricity','gas','feed_in'):
        c=d.category(k)
        if c is None: print(f'  {k}: -'); continue
        gran={i.granularity for i in c.items}
        print(f'  {k}: items={len(c.items)} granularity={sorted(g for g in gran if g)} usage_slots={c.data_slots} usage={c.usage:.3f}{c.unit or ""} cost={c.cost:.3f} final={c.final_hours} provisional={c.provisional_hours} until={c.last_data_end} totals(cost/prov)={c.cost_total}/{c.cost_total_provisional}')
async def main():
    async with aiohttp.ClientSession() as s:
        c=TodayClient(s); await c.login(user,pw)
        ref=(await c.sites())[0]['reference']
        today=dt.date.today()
        for label,day in (('TODAY',today),('YESTERDAY',today-dt.timedelta(days=1)),('2 DAYS AGO',today-dt.timedelta(days=2))):
            print(label,day)
            try: describe(day,await c.usage_for_day(ref,day))
            except Exception as ex: print('  EXC',type(ex).__name__,str(ex)[:200])
        for label,day in (('TODAY',today),('YESTERDAY',today-dt.timedelta(days=1))):
            try:
                r=parse_meter_readings(await c.meter_readings_for_day(ref,day))
                print('meter readings',label,'actual hours:',r.actual_hours,'expected len',len(r.expected),'completeness',r.completeness)
            except Exception as ex: print('meter readings',label,'EXC',type(ex).__name__,str(ex)[:200])
        try:
            p=parse_period_summary(await c.current_period_summary(ref)); print('period:',p.start_date,'last reading',p.last_meter_reading_date,'compl',p.completeness,{k:v[0] for k,v in p.usage.items()})
        except Exception as ex: print('period EXC',type(ex).__name__,str(ex)[:200])
asyncio.run(main())
