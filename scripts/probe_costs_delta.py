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
COSTS="""query CostsDelta($costsDeltaType: EnumCostsDeltaType!, $siteReference: String!) {
  costsDelta(type: $costsDeltaType, siteReference: $siteReference) {
    _id expectedCostsTotal actualCostsTotal items { _id date expectedCosts actualCosts } meterReadingDayCompleteness gasExcluded } }"""
async def main():
    async with aiohttp.ClientSession() as s:
        c=TodayClient(s); await c.login(user,pw)
        ref=(await c.sites())[0]['reference']
        y=(dt.date.today()-dt.timedelta(days=1)).isoformat()
        raw=await c.meter_readings_for_day(ref,y)
        print('meter readings raw (yesterday):',{k:(v if not isinstance(v,list) else f'list[{len(v)}]') for k,v in (raw or {}).items() if k!='_id'})
        try:
            await c._gql('CostsDelta',COSTS,{'costsDeltaType':'NOPE','siteReference':ref})
        except Exception as ex: print('costsDelta bad enum ->',str(ex).replace(ref,'<site>')[:400])
        for t in ('MONTH','WEEK','DAY','YEAR','CURRENT_MONTH','LAST_30_DAYS'):
            try:
                d=await c._gql('CostsDelta',COSTS,{'costsDeltaType':t,'siteReference':ref})
                cd=d.get('costsDelta') or {}
                print('costsDelta',t,'OK: items',len(cd.get('items') or []),'expected',cd.get('expectedCostsTotal'),'actual',cd.get('actualCostsTotal'),'compl',cd.get('meterReadingDayCompleteness'))
                break
            except Exception as ex: print('costsDelta',t,'->',str(ex).replace(ref,'<site>')[:140])
asyncio.run(main())
