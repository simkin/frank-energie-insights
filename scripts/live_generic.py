import json
from _probe_common import run
from custom_components.frank_energie_insights.operations import prepare, operation_names
async def f(c, ref):
    ok = bad = 0
    for name, vars_ in (('MonthSummary', {}), ('Invoices', {}), ('Me', {}), ('UserSmartFeedIn', {}), ('AppNotice', {}),
                        ('InvoicingVolumes', {}), ('ContractGetContractCancellationUrl', {}), ('TreeCertificates', {}),
                        ('UserSmartTrading', {}), ('SmartPvSystems', {})):
        try:
            n, doc, v = prepare(name, vars_, site_reference=ref)
            d = await c._gql(n, doc, v); ok += 1; print('ok ', name, list(d)[:2])
        except Exception as e: bad += 1; print('ERR', name, str(e)[:100])
    print(ok, 'ok', bad, 'failed; total ops', len(operation_names()))
run(f)
