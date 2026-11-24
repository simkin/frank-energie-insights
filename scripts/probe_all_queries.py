"""Run every read-only (query) operation of the app against the live API; record status + response shape (no values)."""
import re, json, glob, os, datetime as dt
from _probe_common import run
OPS = '/root/frank-re/notes/operations'
today = dt.date.today(); y = today - dt.timedelta(days=1)
def shape(v, d=0):
    if isinstance(v, dict): return {k: shape(x, d+1) for k, x in list(v.items())[:25]} if d < 4 else '{…}'
    if isinstance(v, list): return [shape(v[0], d+1), f'(+{len(v)} items)'] if v else []
    return type(v).__name__ if v is not None else None
def guess(name, typ, ref):
    t = typ.replace('!', '')
    n = name.lower()
    if name == 'siteReference': return ref
    if t == 'String' and 'date' in n: return str(y) if 'end' not in n else str(today)
    if name in ('startDate', 'from'): return str(today.replace(day=1))
    if name in ('endDate', 'till', 'to'): return str(today)
    if name == 'resolution': return 'PT60M'
    if name == 'type' and 'Delta' in typ: return 'CURRENT_MONTH'
    if t == 'Int': return 1
    if t == 'Boolean': return False
    return None
async def f(c, ref):
    res = {}
    for p in sorted(glob.glob(OPS + '/*.graphql')):
        name = os.path.basename(p)[:-8]
        if name.startswith('_') or name == 'IntrospectionQuery': continue
        q = open(p).read()
        if not q.lstrip().startswith('query'): continue
        decl = re.findall(r'\$(\w+):\s*([\[\]\w!]+)', q.split('{', 1)[0])
        vars_, missing = {}, []
        for n, t in decl:
            v = guess(n, t, ref)
            if v is None:
                if t.endswith('!'): missing.append(f'{n}:{t}')
            else: vars_[n] = v
        if missing: res[name] = dict(status='skipped', reason='needs ' + ', '.join(missing)); continue
        frag = ''.join(open(x).read() for x in glob.glob(OPS + '/_fragment_*.graphql') if re.search(r'\.\.\.(\w+)', q) and re.search(os.path.basename(x)[10:-8], q))
        try:
            d = await c._gql(name, q + '\n' + frag, vars_)
            res[name] = dict(status='ok', shape=shape(d))
        except Exception as e:
            res[name] = dict(status='error', reason=str(e)[:160])
    json.dump(res, open('/root/frank-re/notes/operation-status.json', 'w'), indent=1, default=str)
    from collections import Counter
    print(Counter(v['status'] for v in res.values()))
run(f)
