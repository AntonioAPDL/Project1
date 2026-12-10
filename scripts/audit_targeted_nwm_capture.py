#!/usr/bin/env python3
"""Independent native/hash/wire-ledger replay of a finite crosswalk capture."""
import argparse
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path


def require(ok, reason):
    if not ok:raise ValueError(reason)


def checked(ref, maximum):
    p=Path(ref['path'])
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=maximum,'Bound regular evidence required')
    raw=p.read_bytes()
    require(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'Evidence identity differs')
    return raw


def replay_rows(rows, authority):
    totals=dict(body=0,header=0,uncertain_body=0,uncertain_header=0)
    request_count=settlements=0;active=False;headers=[];times=[]
    for row in rows:
        times.append(datetime.fromisoformat(row['at_utc']))
        event=row['event']
        if event=='request':
            require(not active and request_count==0 and row['method']=='GET' and
                row['url']==authority['url'] and row['body_wire_reservation']==authority['body_cap'] and
                row['header_reservation']==authority['header_cap'],'Request scope or count differs')
            request_count+=1;active=True
        elif event=='wire_charge':
            require(active and row['part'] in ('body','header'),'Unowned wire charge')
            part=row['part'];observed=row['observed_bytes'];unknown=row['uncertain_bytes']
            require(type(observed) is int and type(unknown) is int and min(observed,unknown)>=0,'Invalid wire charge')
            totals[part]+=observed+unknown;totals['uncertain_'+part]+=unknown
        elif event=='response_headers':
            require(active and not headers,'Missing ownership or duplicate response headers')
            headers.append(row)
        elif event=='settled':
            require(active and all(row[k]==v for k,v in totals.items()),'Settlement differs from durable charges')
            active=False;settlements+=1
        else:raise ValueError('Unknown ledger event')
    require(request_count==settlements==1 and not active,'Exactly one settled request required')
    require(times==sorted(times) and times[0]<datetime.fromisoformat(authority['expires_utc']),'Chronology differs')
    require(totals['body']<=authority['body_cap'] and totals['header']<=authority['header_cap'],'Finite caps exceeded')
    return totals,headers


def audit(receipt_path):
    p=Path(receipt_path);r=json.loads(p.read_text())
    a=json.loads(checked(r['authority'],16384))
    require(a['kind'] in ('targeted_nwm_crosswalk_single_capture_v1','targeted_nwm_crosswalk_canonical_capture_v1',
        'targeted_nwm_crosswalk_delivery_capture_v1','targeted_nwm_crosswalk_cloud_capture_v1',
        'targeted_nwm_crosswalk_cloud_slow_capture_v1') and a['attempts']==1 and
        a['redirects'] is False and a['retries'] is False and a['fitting_authorized'] is False,'Wrong authority scope')
    checked(a['source'],2*1024**2);checked(a['wire'],2*1024**2);checked(a['resource_authority'],16384)
    if a['kind']!='targeted_nwm_crosswalk_single_capture_v1':
        checked(a['transport_source'],2*1024**2)
        prior=json.loads(checked(a['prior_redirect'],16384))
        expected_status=301 if a['kind']=='targeted_nwm_crosswalk_canonical_capture_v1' else 302
        require(prior['response']['status']==expected_status and prior['accounting_settled'] is True,'Redirect prerequisite differs')
        if expected_status==302:checked(a['prior_redirect_authority'],16384)
        if 'delivery_adapter_source' in a:checked(a['delivery_adapter_source'],2*1024**2)
        if 'cloud_adapter_source' in a:
            checked(a['cloud_adapter_source'],2*1024**2)
            failed=json.loads(checked(a['prior_failed_capture'],16384));checked(a['prior_failed_authority'],16384)
            require(failed['status']=='HOLD' and failed['costs']==a['prior_failed_costs'] and
                failed['full_native_response_retained'] is False,'Earlier failed exposure was changed')
    raw_ledger=checked(r['ledger'],a['ledger_cap'])
    require(raw_ledger.endswith(b'\n'),'Incomplete ledger line')
    costs,headers=replay_rows([json.loads(line) for line in raw_ledger.splitlines()],a)
    require(r['accounting_settled'] is True and costs==r['costs'],'Producer settlement differs')
    packed=checked(r['native'],a['body_cap']+1024);raw=gzip.decompress(packed)
    require(len(raw)==r['body_bytes']<=a['body_cap'],'Native size differs')
    complete=r['full_native_response_retained']
    require(type(complete) is bool and complete==(r['failure'] is None),'Incomplete native mislabeled')
    if headers:
        require(headers[0]['status']==r['response']['status'] and headers[0]['headers']==r['response']['headers'],'Response metadata differs')
        length={k.lower():v for k,v in r['response']['headers'].items()}.get('content-length')
        if complete and length is not None:require(int(length)==len(raw),'Native entity length differs')
    require(r['status']==('CAPTURED' if complete and r['response']['status']==200 else 'HOLD'),'Capture disposition differs')
    return dict(kind='targeted_nwm_capture_independent_replay_v1',status='PASS',
        receipt=dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()),
        source=dict(path=str(Path(__file__).resolve()),bytes=Path(__file__).stat().st_size,
                    sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
        costs=costs,body_bytes=len(raw),capture_status=r['status'],native_complete=complete,
        requests_replayed=1,new_network_requests=0,source_adopted=False,model_fits_started=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('receipt',type=Path);args=parser.parse_args()
    print(json.dumps(audit(args.receipt),indent=2,sort_keys=True))
