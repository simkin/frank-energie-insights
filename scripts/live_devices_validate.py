import datetime as dt
from _probe_common import run
async def f(c, ref):
    t = dt.date.today()
    for label, call in (('battery_summary', c.battery_summary('x')), ('battery_sessions', c.battery_sessions('x', t, t)),
                        ('hvac_summary', c.hvac_summary('x')), ('hvac_sessions', c.hvac_sessions('x', t, t)), ('pool_summary', c.pool_summary('x'))):
        try: print(label, 'ANSWERED', await call)
        except Exception as e:
            m = str(e); print(label, 'VALIDATION ERROR (query wrong)' if 'validation' in m.lower() else 'ok-ish: ' + m[:70])
run(f)
