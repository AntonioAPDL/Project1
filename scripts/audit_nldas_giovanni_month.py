#!/usr/bin/env python3
"""Independent January native calendars/56-reference/physical-daily replay."""
import argparse
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path

import audit_nldas_giovanni_pilot as prior
import shared_release_resources as resources

ROOT=resources.ROOT/'history/giovanni_month_r01'
require=prior.require


def verify(path=ROOT/'receipt.json'):
    ref=prior.identity(path);r=json.loads(prior.checked(ref));plan=json.loads(prior.checked(r['plan']))
    require(r['kind']=='nldas_giovanni_January2021_interface_month_v1' and r['status'] in
            ('HOLD','PILOT_CAPTURED_REQUIRES_SOURCE_METADATA_REVIEW'),'Closed January profile required')
    require(all(r[k] is False for k in ('source_adopted','spatial_definition_changed','historical_publication_proven',
        'fitting_authorized','article_changed','full_history_acquired','auth_body_retained','credentials_retained','token_retained'))
        and r['model_fits_started']==0,'January profile scope promoted')
    attempts,costs=prior.ledger(prior.checked(r['ledger']),plan['tasks'])
    require(r['attempts']==len(attempts) and r['costs']==costs,'January ledger costs differ')
    for source in r['source_bindings']:prior.checked(source)
    for evidence in ('authority','resource_authorization'):prior.checked(r[evidence])
    prior.checked(plan['spatial_proof']);prior.checked(plan['reference_receipt'])
    endpoints=hourly=days=0
    for record in r['records']:
        raw=gzip.decompress(prior.checked(record['native_gzip']))
        require(len(raw)==record['uncompressed_bytes']<=65536 and hashlib.sha256(raw).hexdigest()==record['uncompressed_sha256'],
                'Month native response changed')
        assessed=[a for a in r['comparisons'] if a['variable']==record['name']]
        if not assessed:
            require(r['status']=='HOLD','Successful capture lacks month assessment');continue
        a=assessed[0];name=record['name'];values=prior.csv_values(raw)
        start=datetime(2021,1,1,1 if name=='precipitation' else 6,tzinfo=timezone.utc)
        count=744 if name=='precipitation' else 739
        require(list(values)==[(start+timedelta(hours=h)).isoformat() for h in range(count)],'Independent hourly calendar differs')
        literal=[]
        for day in ('2021-01-01','2021-01-02'):
            literal.extend(prior.comparisons(raw,name,[x for x in plan['native_references'] if x['target_day']==day]))
        require(a['comparison']==literal and a['service_rows']==count and a['required_endpoints']==len(literal),
                'Independent56 endpoint comparison differs')
        product='NLDAS_FORA0125_H.2.0' if name=='precipitation' else 'NLDAS_NOAH0125_H.2.0'
        field='Rainf' if name=='precipitation' else 'SoilM_0_10cm';m=a['metadata']
        require(m['prod_name']==product and m['param_short_name']==field and m['unit']=='kg m-2' and
            m['undef']=='-9999' and Decimal(m['lat'])==Decimal('37.0625') and Decimal(m['lon'])==Decimal('-122.0625') and
            Decimal(m['lat_resolution'])==Decimal('.125') and Decimal(m['lon_resolution'])==Decimal('.125'),
            'Source/quantity/units/point/resolution differ')
        require(all(v>=0 and (name=='precipitation' or v<=100) for v in values.values()),'Missing or invalid month value')
        expected=[]
        for number in range(1,32):
            date=datetime(2021,1,number,tzinfo=timezone.utc);hours=range(1,25) if name=='precipitation' else (6,12,18,24)
            native=[values[(date+timedelta(hours=h)).isoformat()] for h in hours]
            result=sum(native,Decimal(0))/(1 if name=='precipitation' else 400)
            expected.append(dict(date=date.date().isoformat(),physical_value=str(result),
                                 units='mm' if name=='precipitation' else 'volumetric_fraction',native_endpoints=len(native)))
        require(a['daily']==expected and a['exact_hourly_calendar_qualified'] is True and a['all31_daily_partitions_checked'] is True,
                'Independent31 daily partitions differ')
        endpoints+=len(literal);hourly+=count;days+=31
    require(r['status']=='HOLD' or len(attempts)==3 and endpoints==56 and hourly==1483 and days==62,
            'Month success lacks both complete native calendars')
    return dict(kind='independent_nldas_January_interface_replay_v1',status='PASS',pilot_status=r['status'],
        source=prior.identity(__file__),parent_receipt=ref,attempts=len(attempts),costs=costs,
        native_endpoint_comparisons_checked=endpoints,hourly_values_checked=hourly,daily_variable_partitions_checked=days,
        wire_fragment_sums_replayed=True,source_adopted=False,historical_publication_proven=False,network_requests=0,model_fits_started=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write',action='store_true');args=parser.parse_args()
    report=verify()
    if args.write:
        with resources.packet_lock():resources.save(ROOT/'independent_replay.json',report,packet='history')
    print(json.dumps({k:report[k] for k in ('status','pilot_status','native_endpoint_comparisons_checked','hourly_values_checked')}))
