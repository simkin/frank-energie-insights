import datetime as dt
from _probe_common import run
from custom_components.frank_energie_insights import models as m
async def f(c, ref):
    t = dt.date.today()
    r = m.parse_rewards(await c.rewards()); print('rewards', r.friends, r.connections, len(r.accepted), len(r.upcoming))
    print('congestion', m.parse_congestion_consent(await c.congestion_consent(ref)))
    pv = m.parse_pv_systems(await c.pv_systems(ref))[0].id
    g = m.parse_panel_groups(await c.pv_detail(pv)); print('panel groups', [(x.position, x.azimuth, x.tilt, x.capacity_kwp, x.annual_kwh, x.panel_count) for x in g])
    d = m.parse_feed_in_day(await c.feed_in_day(pv, t - dt.timedelta(days=1))); print('feed-in day', d.date, d.status, d.result, d.price_type, len(d.intervals), d.intervals[:1])
    print('volume history', m.parse_volume_history(await c.volume_history(ref)))
    links = m.parse_links(*(await c.links())); print('links', len(links), [l['label'] for l in links][:6])
    for k in ('battery', 'hvac', 'pv'):
        b = m.parse_brands(await c.brands(k)); q = m.parse_connect_requests(await c.connect_requests(k)); print('brands', k, len(b), [x['brand'] for x in b][:4], '| requests', q)
run(f)
