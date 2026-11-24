from _probe_common import run
async def f(c, ref):
    for q in ("query IntrospectionQuery { __schema { queryType { name } } }", "query IntrospectionQuery { __type(name:\"Query\") { fields { name } } }"):
        try:
            d = await c._gql("IntrospectionQuery", q, {}); print('OK', str(d)[:300])
        except Exception as e: print('FAIL', str(e)[:200])
run(f)
