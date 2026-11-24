from _probe_common import run
from custom_components.frank_energie_insights import models as m
async def f(c, ref):
    r = await c.inbox_messages(); print('messages', m.parse_inbox_messages(r))
run(f)
