import json, datetime as dt
from _probe_common import run
async def f(c, ref):
    me = await c._gql('Me', """query Me($siteReference: String){ me { connections(siteReference:$siteReference){ id connectionId segment status contractStatus estimatedFeedIn firstMeterReadingDate lastMeterReadingDate meterType externalDetails { gridOperator contract { startDate endDate contractType productName tariffChartId } } } } }""", {'siteReference': ref})
    conns = me['me']['connections']
    for x in conns:
        x = json.loads(json.dumps(x)); x.pop('id', None); x['connectionId'] = '…'
        print(json.dumps(x, ensure_ascii=False))
    for x in conns:
        for op, q, key in (('DocumentContract', 'query DocumentContract($connectionId: String!){ documentContract(connectionId:$connectionId){ id url expiresAt } }', 'documentContract'),):
            try:
                d = (await c._gql(op, q, {'connectionId': x['connectionId']}))[key]
                print(x['segment'], op, 'ok', {k: ('<url>' if k == 'url' else v) for k, v in (d or {}).items()})
            except Exception as e: print(x['segment'], op, 'ERR', str(e)[:90])
    y = dt.date.today()
    try:
        d = (await c._gql('SessionPrices', open('/root/frank-re/notes/operations/SessionPrices.graphql').read(), {'date1': str(y), 'date2': str(y + dt.timedelta(days=1)), 'siteReference': ref}))
        for k in ('customerMarketPricesDate1', 'customerMarketPricesDate2'):
            p = d[k]['electricityPrices']; print(k, len(p), p[0] if p else None)
    except Exception as e: print('SessionPrices ERR', str(e)[:100])
    for q, key in (('query NonDynamicContractPrices($siteReference:String!,$date:String){ nonDynamicContractPrices(siteReference:$siteReference,date:$date){ electricity{price perUnit} gas{price perUnit} } }', 'nonDynamicContractPrices'),):
        try: print(key, (await c._gql('NonDynamicContractPrices', q, {'siteReference': ref, 'date': str(y)}))[key])
        except Exception as e: print(key, 'ERR', str(e)[:100])
run(f)
