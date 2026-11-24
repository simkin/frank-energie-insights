from _probe_common import run
from custom_components.frank_energie_insights.models import FEATURES, parse_feature
async def f(c, ref):
    for n in FEATURES: print(n, parse_feature(await c.smart_feature(n, ref)))
run(f)
