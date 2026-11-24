"""Live: which smart device lists answer for this account (expected: only PV)."""
import datetime as dt
from _probe_common import run
from custom_components.frank_energie_insights import devices_model as dm
async def f(c, ref):
    for label, call in (('batteries', c.batteries(ref)), ('hvacs', c.hvacs(ref)), ('pools', c.pools(ref)), ('chargers', c.chargers(ref)), ('vehicles', c.vehicles())):
        try:
            r = await call; print(label, 'answered', len(r) if isinstance(r, list) else r)
        except Exception as e: print(label, 'error:', str(e)[:80])
run(f)
