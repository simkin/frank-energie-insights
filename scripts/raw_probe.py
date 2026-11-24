"""Raw GraphQL calls (no library error masking) to see what the server says on *invalid* input. Nothing valid is sent."""
import asyncio, json, sys, aiohttp
from _probe_common import run, TodayClient
async def f(c, ref):
    import python_frank_energie.frank_energie as fe
    url = getattr(fe, 'DATA_URL', None) or 'https://frank-graphql-prod.graphcdn.app/'
    print('url', url)
    headers = await c._prepare_query_headers(None, None) if False else {}
    tok = c._auth.authToken
    h = {'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json', 'x-graphql-client-name': 'ha-frank-energie-insights'}
    async with aiohttp.ClientSession() as s:
        async def post(label, query, variables=None, op=None):
            async with s.post(url, json={'query': query, 'variables': variables or {}, 'operationName': op}, headers=h) as r:
                t = await r.text(); print(f'--- {label}: HTTP {r.status}\n{t[:700]}')
        await post('introspection __schema', 'query IntrospectionQuery { __schema { queryType { name } } }', op='IntrospectionQuery')
        await post('__type', '{ __type(name: "SmartBatteryUpdateSettingsInput") { name inputFields { name } } }')
        await post('bad variable shape (invalid on purpose)', 'mutation SmartBatteryUpdateSettings($deviceId: String!, $settings: SmartBatteryUpdateSettingsInput!) { smartBatteryUpdateSettings(deviceId: $deviceId, settings: $settings) { updatedAt } }',
                   {'deviceId': 'x', 'settings': {'zzzNotAField': 1}}, 'SmartBatteryUpdateSettings')
run(f)
