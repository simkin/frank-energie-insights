from _probe_common import run
import json
Q = "query IntrospectionQuery { __schema { queryType{name} mutationType{name} types { kind name fields { name args { name type { kind name ofType { kind name ofType { kind name ofType { kind name } } } } } type { kind name ofType { kind name ofType { kind name ofType { kind name } } } } } enumValues { name } inputFields { name type { kind name ofType { kind name ofType { kind name } } } } } } }"
async def f(c, ref):
    try:
        d = await c._gql("IntrospectionQuery", Q, {})
        json.dump(d, open('/root/frank-re/notes/schema-introspection.json', 'w'))
        print('OK types:', len(d['__schema']['types']))
    except Exception as e:
        print('FAIL', type(e).__name__, str(e)[:300])
run(f)
