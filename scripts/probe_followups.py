import json, glob, os, re, datetime as dt
from _probe_common import run
OPS='/root/frank-re/notes/operations'
def doc(name):
    q=open(f'{OPS}/{name}.graphql').read()
    for m in set(re.findall(r'\.\.\.(\w+)',q)):
        p=f'{OPS}/_fragment_{m}.graphql'
        if os.path.exists(p): q+='\n'+open(p).read()
    return q
def shape(v,d=0):
    if isinstance(v,dict): return {k:shape(x,d+1) for k,x in list(v.items())[:30]} if d<4 else '{…}'
    if isinstance(v,list): return [shape(v[0],d+1),f'(+{len(v)})'] if v else []
    return type(v).__name__ if v is not None else None
async def f(c, ref):
    out={}
    async def go(name, vars_):
        q=doc(name)
        try: out[name]=dict(status='ok',shape=shape(await c._gql(name,q,vars_)))
        except Exception as e: out[name]=dict(status='error',reason=str(e)[:160])
    pv=(await c._gql('SmartPvSystems',open(f'{OPS}/SmartPvSystems.graphql').read(),{'siteReference':ref}))['smartPvSystems']
    me=(await c._gql('Me',doc('Me'),{}))['me']
    conn=[x['connectionId'] for x in me['connections']]
    print('pv systems',len(pv),'connections',len(conn))
    for p in pv[:2]:
        for op in ('SmartPvSystem2','SmartPvSystemSummary'):
            await go(op,{'deviceId':p['id'],'siteReference':ref})
    for cid in conn[:1]:
        await go('ContractPriceResolutionState',{'connectionId':cid,'siteReference':ref})
        await go('DocumentContract',{'connectionId':cid})
    await go('CostsDelta',{'siteReference':ref,'costsDeltaType':'CURRENT_MONTH'})
    await go('TermsDocument',{'category':'GENERAL'})
    json.dump(out,open('/root/frank-re/notes/operation-status-followups.json','w'),indent=1)
    for k,v in out.items(): print(k,v['status'],json.dumps(v.get('shape',v.get('reason')))[:300])
run(f)
