import json, re, os, datetime as dt
from _probe_common import run
OPS='/root/frank-re/notes/operations'
def shape(v,d=0):
    if isinstance(v,dict): return {k:shape(x,d+1) for k,x in list(v.items())[:30]} if d<4 else '{…}'
    if isinstance(v,list): return [shape(v[0],d+1),f'(+{len(v)})'] if v else []
    return type(v).__name__ if v is not None else None
async def f(c, ref):
    pv=(await c._gql('SmartPvSystems',open(f'{OPS}/SmartPvSystems.graphql').read(),{'siteReference':ref}))['smartPvSystems'][0]['id']
    t=dt.date.today()
    for name,v in (('SmartFeedInSessions',{'deviceId':pv,'startDate':str(t.replace(day=1)),'endDate':str(t)}),
                   ('SmartFeedInSession',{'deviceId':pv,'date':str(t-dt.timedelta(days=1))})):
        try:
            d=await c._gql(name,open(f'{OPS}/{name}.graphql').read(),v); print(name,'ok',json.dumps(shape(d))[:600])
        except Exception as e: print(name,'ERR',str(e)[:150])
run(f)
