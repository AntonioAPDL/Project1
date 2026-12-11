#!/usr/bin/env python3
"""Independent native boundary metadata/calendar/daily and wire-charge replay."""
import argparse
import csv
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal
import gzip
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlencode

import audit_nldas_giovanni_pilot as evidence
import qualified_input_resources as resources

PERIODS={'january1993':('1993-01-01','1993-01-31'),'september2020':('2020-09-01','2020-09-25')}
CAPTURED='BOUNDARY_CALENDAR_METADATA_CAPTURED_NATIVE_PARITY_NOT_ASSESSED'
PARITY='NOT_ASSESSED_NO_BOUNDARY_NATIVE_REFERENCES'
require=evidence.require


def read_native(raw,name,start,end):
    meta={};values={};in_values=False
    for row in csv.reader(io.StringIO(raw.decode('utf-8-sig'))):
        require(len(row)==2,'Native CSV must have two columns')
        key=row[0].strip()
        try:stamp=datetime.fromisoformat(key.replace('Z','+00:00'))
        except ValueError:
            require(not in_values and key and key not in meta,'Metadata mixed/duplicated in native CSV')
            meta[key]=row[1].strip();continue
        in_values=True
        stamp=stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp
        require(stamp.utcoffset()==timedelta(0) and stamp.isoformat() not in values,'Unique UTC native record required')
        value=Decimal(row[1]);require(value.is_finite() and value>=0 and (name=='precipitation' or value<=100),
            'Native missing or physically invalid value')
        values[stamp.isoformat()]=value
    rain=name=='precipitation';days=(end-start).days+1
    first=datetime.combine(start,datetime.min.time(),timezone.utc)+timedelta(hours=1 if rain else 6)
    count=24*days-(0 if rain else 5)
    require(list(values)==[(first+timedelta(hours=h)).isoformat() for h in range(count)],'Native hourly calendar differs')
    expected=dict(prod_name='NLDAS_FORA0125_H.2.0' if rain else 'NLDAS_NOAH0125_H.2.0',
        doi='10.5067/THUF4J1RLSYG' if rain else '10.5067/T4OW83T8EXDO',
        param_short_name='Rainf' if rain else 'SoilM_0_10cm',unit='kg m-2',undef='-9999',
        begin_time=first.strftime('%Y-%m-%d %H:%M:%S'),end_time=(end+timedelta(days=1)).isoformat()+' 00:00:00',
        **{'Timestamp (UTC)':'Data'})
    require(all(meta.get(k)==v for k,v in expected.items()),'Raw source/DOI/quantity/range metadata differs')
    require(all(Decimal(meta[k])==v for k,v in dict(lat=Decimal('37.0625'),lon=Decimal('-122.0625'),
        lat_resolution=Decimal('.125'),lon_resolution=Decimal('.125')).items()),'Raw point/resolution differs')
    daily=[]
    for offset in range(days):
        day=start+timedelta(days=offset);base=datetime.combine(day,datetime.min.time(),timezone.utc)
        hours=range(1,25) if rain else (6,12,18,24)
        selected=[values[(base+timedelta(hours=h)).isoformat()] for h in hours]
        daily.append(dict(date=day.isoformat(),physical_value=str(sum(selected,Decimal(0))/(1 if rain else 400)),
            units='mm' if rain else 'volumetric_fraction',native_endpoints=len(selected)))
    return meta,values,daily


def verify(path):
    ref=evidence.identity(path);r=json.loads(evidence.checked(ref));p=json.loads(evidence.checked(r['plan']))
    require(r['profile'] in PERIODS and r['kind']=='nldas_giovanni_old_prefix_boundary_v1:'+r['profile'],
        'Declared exact boundary profile required')
    require(r['status'] in (CAPTURED,'HOLD'),'Closed boundary disposition required')
    require(all(r[k] is False for k in ('source_adopted','spatial_definition_changed','historical_publication_proven',
        'fitting_authorized','article_changed','full_history_acquired','auth_body_retained','credentials_retained','token_retained'))
        and r['model_fits_started']==0,'Boundary scope promoted')
    require(r['native_parity_assessment']==PARITY and r['boundary_native_reference_count']==0 and
        p['native_references']==[] and p['native_parity_assessment']==PARITY,'Unsupported boundary native parity claim')
    attempts,costs=evidence.ledger(evidence.checked(r['ledger']),p['tasks'])
    require(r['attempts']==len(attempts) and r['costs']==costs,'Boundary accounting differs')
    for source in r['source_bindings']:evidence.checked(source)
    for field in ('authority','resource_authorization'):evidence.checked(r[field])
    for field in ('spatial_proof','effective_prefix_policy'):evidence.checked(p[field])
    for source in p['prior_interface_context']:evidence.checked(source)
    start,end=[date.fromisoformat(x) for x in PERIODS[r['profile']]]
    require(p['target_start']==start.isoformat() and p['target_end']==end.isoformat(),'Boundary period changed')
    expected_tasks=[dict(name='earthdata_auth',method='POST',url='https://urs.earthdata.nasa.gov/api/users/find_or_create_token',
        max_body_bytes=16*1024,private_response=True)]
    for name,identifier,hour in [('precipitation','NLDAS_FORA0125_H_2_0_Rainf',1),
                                 ('soil','NLDAS_NOAH0125_H_2_0_SoilM_0_10cm',6)]:
        expected_tasks.append(dict(name=name,method='GET',url='https://api.giovanni.earthdata.nasa.gov/timeseries?'+
            urlencode(dict(data=identifier,location='[37.0625,-122.0625]',time=start.isoformat()+f'T{hour:02d}:00:00/'+
                (end+timedelta(days=1)).isoformat()+'T00:00:00')),max_body_bytes=64*1024,private_response=False))
    require(p['tasks']==expected_tasks and p['target_days']==(end-start).days+1 and
        p['expected_hourly_rows']==dict(precipitation=24*((end-start).days+1),soil=24*((end-start).days+1)-5) and
        p['expected_selected_soil_endpoints']==4*((end-start).days+1),'Independent native request/support plan differs')
    checked=[]
    for record in r['records']:
        raw=gzip.decompress(evidence.checked(record['native_gzip']))
        require(len(raw)==record['uncompressed_bytes']<=65536 and hashlib.sha256(raw).hexdigest()==record['uncompressed_sha256'],
            'Native boundary response changed')
        assessments=[a for a in r['comparisons'] if a['variable']==record['name']]
        if not assessments:
            require(r['status']=='HOLD','Successful capture lacks assessment');continue
        require(len(assessments)==1 and record['status']==200,'Unique HTTP200 boundary assessment required')
        a=assessments[0];metadata,values,daily=read_native(raw,record['name'],start,end)
        require(a['metadata']==metadata and a['daily']==daily and a['service_rows']==len(values) and
            a['status']==CAPTURED and a['native_parity_assessment']==PARITY and a['boundary_native_reference_count']==0 and
            a['exact_hourly_calendar_qualified'] is True and a['all_daily_partitions_checked'] is True,
            'Independent native boundary arithmetic/metadata differs')
        resolutions=sorted({str(Decimal(1).scaleb(v.as_tuple().exponent)) for v in values.values()})
        require(a['literal_reported_decimal_resolutions']==resolutions,'Literal service precision differs')
        checked.append(dict(variable=record['name'],hourly_values=len(values),daily_partitions=len(daily),
            selected_endpoints=sum(d['native_endpoints'] for d in daily),first_endpoint=next(iter(values)),
            last_endpoint=next(reversed(values))))
    require(r['status']=='HOLD' or len(attempts)==3 and {x['variable'] for x in checked}=={'precipitation','soil'},
        'Successful boundary capture lacks both variables')
    return dict(kind='independent_nldas_old_prefix_boundary_replay_v1',status='PASS',pilot_status=r['status'],
        profile=r['profile'],source=evidence.identity(__file__),parent_receipt=ref,attempts=len(attempts),costs=costs,
        native_checks=checked,hourly_values_checked=sum(x['hourly_values'] for x in checked),
        daily_variable_partitions_checked=sum(x['daily_partitions'] for x in checked),
        raw_metadata_independently_reparsed=True,wire_fragment_sums_replayed=True,
        native_parity_assessment=PARITY,boundary_native_reference_count=0,source_adopted=False,
        historical_publication_proven=False,network_requests=0,model_fits_started=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('profile',choices=PERIODS)
    parser.add_argument('--write',action='store_true');args=parser.parse_args()
    root=resources.ROOT/'history'/('nldas_boundary_'+args.profile+'_r01');report=verify(root/'receipt.json')
    if args.write:
        with resources.packet_lock():resources.save(root/'independent_replay.json',report,packet='history')
    print(json.dumps({k:report[k] for k in ('status','pilot_status','hourly_values_checked','daily_variable_partitions_checked')}))
