import datetime as dt, json
from _probe_common import run
from custom_components.frank_energie_insights import models as m
async def f(c, ref):
    t = dt.date.today(); now = dt.datetime.now(dt.UTC)
    r0 = await c.market_prices(ref, t); r1 = None
    try: r1 = await c.market_prices(ref, t + dt.timedelta(days=1))
    except Exception as e: print('tomorrow', str(e)[:80])
    p = m.parse_prices(r0, r1); print('slots', len(p.electricity), len(p.gas), p.electricity[0].resolution)
    cur = m.price_at(p.electricity, now); nxt = m.price_after(p.electricity, now); g = m.price_at(p.gas, now)
    print('now', cur and cur.all_in, 'next', nxt and nxt.all_in, 'gas', g and g.all_in)
    comp = m.parse_tariff_components(await c.tariff_components(ref, t), now); print('components', comp, 'sum', comp.total)
    print('inbox', m.parse_inbox(await c.inbox_stats(), await c.app_notice()))
    print('cert', m.parse_certificates(await c.tree_certificates(), await c.ere_certificates(ref)))
    print('devices', [(d.name, d.platform, d.current) for d in m.parse_login_devices(await c.login_devices())])
    print('exports', m.parse_meter_exports(await c.meter_exports(ref)))
    inv = m.parse_invoices(await c.invoices(ref)); i = inv.all[0]
    try: print('pdf', {k: ('<url>' if k == 'url' else v) for k, v in (await c.invoice_pdf_url(i.id)).items()})
    except Exception as e: print('pdf ERR', str(e)[:100])
    acc = m.parse_account(await c.account(ref)); print('contract', [(x.segment, x.grid_operator, x.meter_type, x.estimated_feed_in) for x in acc.connections])
run(f)
