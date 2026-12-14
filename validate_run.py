"""Validate the structure of a captured exercise. This cannot attest a remote account."""
import json,re,argparse
from pathlib import Path
def validate(events,live=False):
    def need(value):
        if not value:raise ValueError('Unverified run. Inspect raw events and provider console.')
    names=['mode','sandbox','capture','stopped','restarted','recovery','replay','exceptions','removed','summary'] if live else ['mode','capture','boundary','recovery','replay','exceptions','summary']
    need([x['event'] for x in events]==names)
    d={x['event']:x['value'] for x in events}
    need(d['mode']==('ARCHIL' if live else 'LOCAL'))
    if live:need(re.fullmatch('receipt-[a-f0-9]{12}',d['sandbox']) and d['sandbox']==d['stopped']==d['restarted']==d['removed'])
    need(d['capture']['committed'] is True and d['capture']['writes']==1 and d['capture']['response']=='lost')
    a,b=d['recovery'],d['replay']
    need(a['status']=='RESUME' and b['status']=='ALREADY_RELEASED' and a['release'] is True and b['release'] is False)
    need(a['proof']==b['proof']=='rcpt-017' and a['operation']==b['operation']=='report-17')
    need(a['trace']==b['trace']==d['summary']['trace'] and re.fullmatch('[a-f0-9]{64}',a['trace']))
    need(a['newWrites']==b['newWrites']==0 and a['reportHash']==b['reportHash'])
    need([x['failed'][0] for x in d['exceptions']]==['transactionId','amount','currency','staleEvidence','scope','content','missing-proof','scope'])
    need(all(x['status']=='HOLD' and x['release'] is False for x in d['exceptions']))
    need(d['summary']==dict(commits=1,additionalPurchases=0,handoffs=1,exceptionsHeld=8,trace=a['trace']))
    return d['mode']
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('log',type=Path);p.add_argument('--live',action='store_true')
    args=p.parse_args()
    events=[json.loads(s) for s in args.log.read_text('utf-8-sig').splitlines() if s.strip()]
    print(validate(events,args.live),'event checks passed')
