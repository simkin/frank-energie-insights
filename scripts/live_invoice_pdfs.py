from _probe_common import run
from custom_components.frank_energie_insights import models as m
import urllib.request
async def f(c, ref):
    inv = m.parse_invoices(await c.invoices(ref))
    for i in inv.all:
        try:
            d = await c.invoice_pdf_url(i.id)
            url = d['url']; r = urllib.request.urlopen(urllib.request.Request(url, method='GET'), timeout=20)
            b = r.read(); print(i.date[:10] if i.date else None, i.description, i.total, 'pdf', r.headers.get('Content-Type'), len(b), b[:4])
        except Exception as e: print(i.date and i.date[:10], i.description, i.total, 'NO PDF', str(e)[:70])
run(f)
