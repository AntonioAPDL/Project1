#!/usr/bin/env python3
"""Independent wire-ledger/native-endpoint replay; never imports the pilot producer."""
from collections import Counter
import argparse
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import gzip
import hashlib
import io
import json
from pathlib import Path

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'source_shared_release_20261210_r01/history/giovanni_pilot_r01'


def require(ok,reason):
    if not ok:raise ValueError(reason)


def identity(path):
    p=Path(path);require(p.is_file() and not p.is_symlink() and p.stat().st_size<=2*1024**2,'Bound regular pilot evidence required')
    raw=p.read_bytes();return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    require(identity(ref['path'])==ref,'Pilot evidence hash changed')
    return Path(ref['path']).read_bytes()


def ledger(raw,planned):
    require(raw.endswith(b'\n') and len(raw)<=64*1024,'Complete bounded wire ledger required')
    events=[json.loads(line) for line in raw.splitlines()];attempts=[];current=None;charges={};settled=[]
    for row in events:
        stamp=datetime.fromisoformat(row['recorded_at_utc'].replace('Z','+00:00'))
        require(stamp.utcoffset()==timedelta(0),'UTC ledger witness required')
        kind=row['event'];name=row['name']
        if kind=='request':
            require(current is None and len(attempts)<len(planned),'Unsettled or excessive request')
            task=planned[len(attempts)]
            require(name==task['name'] and row['method']==task['method'] and row['url']==task['url'] and
                    row['body_reservation']==task['max_body_bytes'] and row['header_reservation']==16*1024 and
                    row['private_response']==task['private_response'],'Exact request reservation differs')
            attempts.append(name);current=name;charges=dict(body=0,header=0,uncertain_body=0,uncertain_header=0)
        elif kind=='wire_charge':
            require(name==current and row['part'] in ('body','header'),'Wire charge has no current reservation')
            part=row['part'];observed=row['observed_bytes'];uncertain=row['uncertain_bytes']
            require(type(observed) is int and type(uncertain) is int and observed>=0 and uncertain>=0,'Finite wire witness required')
            charges[part]+=observed+uncertain;charges['uncertain_'+part]+=uncertain
        elif kind=='response_headers':
            require(name==current,'Headers outside active request')
            require(set(k.lower() for k in row['headers']) <= {'content-type','content-length','transfer-encoding',
                    'content-encoding','date','etag','last-modified'},'Private/unreviewed headers persisted')
        elif kind=='request_settled':
            require(name==current and row['body_wire_bytes']==charges['body'] and
                    row['header_bytes']==charges['header'] and row['uncertain_body_bytes']==charges['uncertain_body'] and
                    row['uncertain_header_bytes']==charges['uncertain_header'],'Per-fragment wire sum differs from settlement')
            task=planned[len(attempts)-1]
            require(charges['body']<=task['max_body_bytes'] and charges['header']<=16*1024,'Per-response cap exceeded')
            require(not row['clean'] or charges['uncertain_body']==charges['uncertain_header']==0,'Clean settlement has uncertainty')
            settled.append(row);current=None
        else:raise ValueError('Unreviewed ledger event')
        require(not any(key.lower() in {'authorization','cookie','set-cookie','token','access_token','password'} for key in row),
                'Private fields persisted')
    require(current is None and len(settled)==len(attempts),'Unsettled final request')
    totals={key:sum(row[key] for row in settled) for key in
            ('body_wire_bytes','header_bytes','uncertain_body_bytes','uncertain_header_bytes')}
    return attempts,totals


def csv_values(raw):
    result={}
    for cells in csv.reader(io.StringIO(raw.decode('utf-8-sig'))):
        if len(cells)!=2:continue
        try:when=datetime.fromisoformat(cells[0].strip().replace('Z','+00:00'))
        except ValueError:continue
        when=when.replace(tzinfo=timezone.utc) if when.tzinfo is None else when
        require(when.utcoffset()==timedelta(0) and when.isoformat() not in result,'Unique UTC service endpoint required')
        value=Decimal(cells[1]);require(value.is_finite(),'Finite native comparison value required')
        result[when.isoformat()]=value
    require(result,'No numerical CSV records');return result


def comparisons(raw,name,refs):
    import netCDF4
    values=csv_values(raw);product,field=('FORA','Rainf') if name=='precipitation' else ('NOAH','SoilM_0_10cm')
    selected=[r for r in refs if r['product']==product];rows=[]
    for r in selected:
        native=checked(r['native_subset'])
        with netCDF4.Dataset('independent_native',memory=native) as ds:
            require(float(ds['lat'][1])==37.0625 and float(ds['lon'][1])==-122.0625,'Native point differs')
            value=float(ds[field][0,1,1]);units=ds[field].units
        time=datetime.fromisoformat(r['endpoint_utc']).isoformat();require(time in values,'Service lacks required native endpoint')
        actual=values[time];difference=abs(Decimal.from_float(value)-actual);resolution=Decimal(1).scaleb(actual.as_tuple().exponent)
        rows.append(dict(endpoint_utc=time,native=value,service_reported_decimal=str(actual),absolute_difference=str(difference),
                         reported_decimal_resolution=str(resolution),native_units=units,exactly_equal=difference==0,
                         consistent_with_round_to_nearest_last_decimal=difference<=resolution/2))
    require(len(rows)==(24 if name=='precipitation' else 4),'Expected native day support')
    return rows


def verify(path=ROOT/'receipt.json'):
    ref=identity(path);r=json.loads(checked(ref));plan=json.loads(checked(r['plan']))
    require(r['kind']=='nldas_giovanni_wet_day_interface_pilot_v1' and r['status'] in
            ('HOLD','PILOT_CAPTURED_REQUIRES_SOURCE_METADATA_REVIEW'),'Closed pilot disposition required')
    require(all(r[k] is False for k in ('source_adopted','spatial_definition_changed','historical_publication_proven',
            'fitting_authorized','article_changed','full_history_acquired','auth_body_retained','credentials_retained','token_retained'))
            and r['model_fits_started']==0,'Pilot scope was promoted')
    attempts,costs=ledger(checked(r['ledger']),plan['tasks'])
    require(r['attempts']==len(attempts) and r['costs']==costs,'Actual ledger totals differ')
    checked(r['authority']);checked(r['resource_authorization']);checked(plan['reference_receipt'])
    for source in r['source_bindings']:checked(source)
    endpoints=0
    for record in r['records']:
        body=gzip.decompress(checked(record['native_gzip']))
        require(len(body)==record['uncompressed_bytes']<=64*1024 and
                hashlib.sha256(body).hexdigest()==record['uncompressed_sha256'],'Retained native service body differs')
        assessed=[a for a in r['comparisons'] if a['variable']==record['name']]
        if not assessed:
            require(r['status']=='HOLD','Successful pilot lacks native comparison');continue
        require(len(assessed)==1,'Unique source comparison required')
        actual=comparisons(body,record['name'],plan['native_references'])
        require(assessed[0]['comparison']==actual,'Independent CSV/native decimal comparison differs')
        endpoints+=len(actual)
    require(r['status']=='HOLD' or len(attempts)==3 and len(r['records'])==len(r['comparisons'])==2 and endpoints==28,
            'Full diagnostic capture lacks both declared variables')
    return dict(kind='independent_nldas_giovanni_interface_replay_v1',status='PASS',pilot_status=r['status'],
                source=identity(__file__),parent_receipt=ref,attempts=len(attempts),costs=costs,
                endpoint_comparisons_checked=endpoints,wire_fragment_sums_replayed=True,
                authentication_payload_intentionally_unretained=True,source_adopted=False,
                historical_publication_proven=False,network_requests=0,model_fits_started=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write',action='store_true');args=parser.parse_args()
    report=verify()
    if args.write:
        import shared_release_resources as resources
        with resources.packet_lock():resources.save(ROOT/'independent_replay.json',report,packet='history')
    print(json.dumps(dict(status=report['status'],pilot_status=report['pilot_status'],attempts=report['attempts'])))
