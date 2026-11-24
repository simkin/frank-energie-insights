"""Live check of the new api methods + parsers (mirrors FrankAccountCoordinator)."""
import datetime as dt
from _probe_common import run
from custom_components.frank_energie_insights import models as m
async def f(c, ref):
    t = dt.date.today()
    acc = m.parse_account(await c.account(ref)); print('account', acc.advance_payment, acc.country, [(x.segment, x.product_name, x.contract_type) for x in acc.connections])
    inv = m.parse_invoices(await c.invoices(ref)); print('invoices', inv.previous and inv.previous.total, inv.current and inv.current.total, inv.upcoming and inv.upcoming.total, len(inv.all))
    v = m.parse_invoicing_volumes(await c.invoicing_volumes(ref)); print('volumes', {k: (x.invoicing_volume, x.grid_operator_volume, x.unit) for k, x in v.categories.items()})
    print('month', m.parse_month_summary(await c.month_summary(ref)))
    p = m.parse_average_prices(await c.average_prices(ref, t - dt.timedelta(days=1))); print('avg', p.all_in, p.per_unit)
    conn = next(x for x in acc.connections if x.segment == 'ELECTRICITY') if any(x.segment == 'ELECTRICITY' for x in acc.connections) else acc.connections[0]
    print('resolution', m.parse_price_resolution(await c.price_resolution(conn.connection_id)))
    sy = m.parse_pv_systems(await c.pv_systems(ref)); print('pv', [(s.brand, s.steering_status) for s in sy])
    print('pv summary', m.parse_pv_summary(await c.pv_summary(sy[0].id)))
    fm = m.parse_feed_in_month(await c.feed_in_sessions(sy[0].id, t.replace(day=1), t)); print('feed-in', fm.period_start, fm.injected, fm.savings, fm.bonus, fm.result, len(fm.sessions))
run(f)
