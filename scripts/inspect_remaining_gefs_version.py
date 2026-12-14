#!/usr/bin/env python3
"""One bounded version-list probe for the remaining February parent."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import signal
import time
import urllib.parse
import recover_gefs_timing_exceptions as r


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prior',type=Path,required=True)
    p.add_argument('--output-directory',type=Path,required=True);a=p.parse_args()
    resource.setrlimit(resource.RLIMIT_AS,(512*r.MIB,)*2);signal.alarm(300)
    prior=json.loads(a.prior.read_text());r.need(prior['recovered_parents']==8 and prior['cumulative_requests']==115,'Unexpected remaining scope')
    for ref in prior['artifacts']:r.need(r.identity(ref['path'])==ref,'Prior continuation changed')
    original_path=Path(prior['prior']['path']);r.need(r.identity(original_path)==prior['prior'],'Original run changed')
    original=json.loads(original_path.read_text());root=original_path.parent
    for ref in original['artifacts']:r.need(r.identity(ref['path'])==ref,'Original artifact changed')
    seen=set()
    for owner in (original,prior):
        jr=owner['request_journal'];r.need(r.identity(jr['path'])==jr,'Request journal changed')
        ee=[json.loads(x) for x in Path(jr['path']).read_text().splitlines()]
        intents={x['key'] for x in ee if x['event']=='intent'};outcomes={x['key'] for x in ee if x['event']=='outcome'}
        r.need(intents==outcomes and not seen.intersection(intents),'Request ancestry incomplete');seen|=intents
    r.need(len(seen)==115,'Inherited request count differs')
    a.output_directory.mkdir(mode=0o700);run=r.Recovery(a.output_directory)
    run.requests=prior['cumulative_requests'];run.body_reserved=prior['cumulative_body_reservations']
    run.observed_body=prior['cumulative_observed_entity_bytes'];run.uncertain_body_reserved=prior['cumulative_uncertain_body_reservations'];run.seen=seen
    age=(r.datetime.now(r.timezone.utc)-r.datetime.fromisoformat(original['finished_utc'])).total_seconds()+original['elapsed_seconds']
    run.started=time.monotonic()-age
    run.write('authority.json',dict(prior=r.identity(a.prior),sources=[r.identity(Path(__file__).resolve()),
        r.identity(Path(r.__file__).resolve())],inherited_requests=115,maximum_total_requests=128,inherited_lifetime_seconds=age,**r.FLAGS))
    unresolved=[x for x in prior['results'] if not x['status'].startswith('PASS_')]
    r.need(len(unresolved)==1,'Exactly one unresolved parent required')
    item=unresolved[0];key=item['url'][len(r.HOST):]
    url=r.GCS+'storage/v1/b/'+r.BUCKET+'/o?versions=true&prefix='+urllib.parse.quote(key,safe='')+'&maxResults=5&fields=items(name,generation,size,timeCreated,updated),nextPageToken'
    got=run.fetch('GET',url,32768);versions=[];matches=[];status='HOLD_VERSION_LIST_UNAVAILABLE'
    if got['error'] is None and got['response']['status']==200:
        doc=json.loads(got['raw']);versions=doc.get('items',[])
        status='HOLD_NO_PRE_CUTOFF_GENERATION_IN_COMPLETE_LIST' if not doc.get('nextPageToken') else 'HOLD_VERSION_LIST_TRUNCATED'
        scope=json.loads((root/'scope.json').read_text());fields=[x for x in scope['fields'] if x['url']==item['url']]
        for ver in versions:
            if ver['name']!=key or r.utc(ver['timeCreated'])>min(r.utc(x['deadline']) for x in fields):continue
            for f in fields:
                raw=run.fetch('GET',r.GCS+r.BUCKET+'/'+key+'?generation='+ver['generation'],f['native_bytes'],
                    headers={'Range':f"bytes={f['start']}-{f['end']}"})
                r.need(raw['error'] is None,'Historical-generation GET failed')
                r.validate_range(raw['response'],raw['raw'],f['start'],f['end'],int(ver['size']),generation=ver['generation'])
                matches.append(dict(field_id=f['field_id'],identical_native_bytes=hashlib.sha256(raw['raw']).hexdigest()==f['native_sha256'],receipt=raw['receipt']))
            status='PASS_PRE_CUTOFF_VERSION_IDENTICAL_MESSAGES' if len(matches)==2 and all(x['identical_native_bytes'] for x in matches) else 'HOLD_HISTORICAL_VERSION_NATIVE_DIFFERENCE'
            break
    run.journal.close()
    result=dict(kind='gefs_remaining_version_probe_v1',prior=r.identity(a.prior),status=status,version_metadata=versions,
        listing_receipt=got['receipt'],native_matches=matches,cumulative_requests=run.requests,new_requests=run.requests-115,
        cumulative_body_reservations=run.body_reserved,cumulative_observed_entity_bytes=run.observed_body,
        cumulative_uncertain_body_reservations=run.uncertain_body_reserved,
        request_journal=r.identity(run.root/'requests.jsonl'),artifacts=run.outputs,**r.FLAGS)
    r.need(r.allocations(root)<16*r.MIB and r.allocations(root.parent)<32*r.MIB,'Retained cap exceeded')
    run.write('final.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ('version_metadata','artifacts')},sort_keys=True))


if __name__=='__main__':main()
