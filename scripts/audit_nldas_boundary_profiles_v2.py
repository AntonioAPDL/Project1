#!/usr/bin/env python3
"""Independent native separator repair, composite calendar and cumulative costs."""
import argparse
from datetime import date
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path

import audit_nldas_boundary_profiles as prior
import qualified_input_resources as resources

require=prior.require


def read_native(raw,name,start,end):
    # Independent formatting repair: no nonblank row is rewritten or ignored.
    lines=raw.decode('utf-8-sig').splitlines()
    kept=[line for line in lines if line.strip()]
    return (*prior.read_native(('\n'.join(kept)+'\n').encode(),name,start,end),len(lines)-len(kept))


def verify(path):
    e=prior.evidence;ref=e.identity(path);r=json.loads(e.checked(ref));p=json.loads(e.checked(r['plan']))
    name=r['profile'];require(name in prior.PERIODS and r['kind']=='nldas_giovanni_old_prefix_boundary_v2:'+name,
        'Exact repaired boundary kind required')
    require(r['status'] in (prior.CAPTURED,'HOLD'),'Closed repaired boundary disposition required')
    require(all(r[k] is False for k in ('source_adopted','spatial_definition_changed','historical_publication_proven',
        'fitting_authorized','article_changed','full_history_acquired','auth_body_retained','credentials_retained','token_retained'))
        and r['model_fits_started']==0 and r['native_parity_assessment']==prior.PARITY and r['boundary_native_reference_count']==0,
        'Repaired boundary scope promoted')
    for source in r['source_bindings']:e.checked(source)
    for key in ('authority','resource_authorization'):e.checked(r[key])
    for key in ('spatial_proof','effective_prefix_policy','superseded_plan','superseded_authority'):e.checked(p[key])
    for source in p['prior_interface_context']:e.checked(source)
    old_plan=json.loads(e.checked(p['superseded_plan']));old_authority=json.loads(e.checked(p['superseded_authority']))
    require(old_authority['plan']==p['superseded_plan'] and old_plan['profile']==name,'Superseded profile lineage differs')
    expected_tasks=[old_plan['tasks'][0],old_plan['tasks'][2]] if name=='january1993' else old_plan['tasks']
    require(p['tasks']==expected_tasks and p['native_references']==[] and p['native_parity_assessment']==prior.PARITY,
        'Exact continuation selectors/native-reference scope differ')
    attempts,costs=e.ledger(e.checked(r['ledger']),p['tasks'])
    require(r['attempts']==len(attempts) and r['costs']==costs,'New boundary costs differ')
    previous_attempts=[];previous_costs={key:0 for key in costs};records=[]
    if name=='january1993':
        old=json.loads(e.checked(p['prior_attempt_receipt']))
        previous_attempts,previous_costs=e.ledger(e.checked(old['ledger']),old_plan['tasks'])
        require(old['status']=='HOLD' and old['attempts']==len(previous_attempts)==2 and old['costs']==previous_costs and
            p['reused_native_records']==old['records'] and len(old['records'])==1 and
            old['records'][0]['name']=='precipitation' and old['records'][0]['status']==200,
            'Original failed native Rainf/charges were not preserved')
        require(p['cumulative_january_attempt_ceiling']==4 and len(attempts)+len(previous_attempts)<=4,
            'Cumulative January attempts exceeded')
        require(resources.measure(Path(p['prior_attempt_receipt']['path']).parent)['logical_bytes']==
            p['previous_packet_bytes'],'Previous packet accounting changed')
        require(p['limits']['retained_bytes']+p['previous_packet_bytes']+p['previous_preparation_bytes']+
            p['new_plan_and_authority_reserved_bytes']==p['cumulative_retained_bytes_ceiling']==512*1024,
            'Cumulative January retention allocation differs')
        require(e.identity(path)['bytes']+sum(x['native_gzip']['bytes'] for x in r['records'])+
            r['ledger']['bytes']<=p['limits']['retained_bytes'],'New January output exceeds reduced cap')
        records+=old['records']
    else:require(p['prior_attempts_preserved']==0 and p['reused_native_records']==[],'September has unexpected spent ancestry')
    records+=r['records'];start,end=[date.fromisoformat(x) for x in prior.PERIODS[name]]
    require(p['target_start']==start.isoformat() and p['target_end']==end.isoformat(),'Repaired target period changed')
    checks=[];daily={}
    for record in records:
        raw=gzip.decompress(e.checked(record['native_gzip']))
        require(record['status']==200 and len(raw)==record['uncompressed_bytes']<=65536 and
            hashlib.sha256(raw).hexdigest()==record['uncompressed_sha256'],'Native repaired/composite body differs')
        assessments=[a for a in r['comparisons'] if a['variable']==record['name']]
        meta,values,days,blanks=read_native(raw,record['name'],start,end)
        if assessments:
            require(len(assessments)==1,'Duplicate repaired assessment');a=assessments[0]
            require(a['metadata']==meta and a['daily']==days and a['service_rows']==len(values) and
                a['status']==prior.CAPTURED and a['empty_csv_rows_skipped']==blanks and a['native_parity_assessment']==prior.PARITY
                and a['boundary_native_reference_count']==0,'Independent repaired arithmetic/metadata differs')
            resolutions=sorted({str(Decimal(1).scaleb(v.as_tuple().exponent)) for v in values.values()})
            require(a['literal_reported_decimal_resolutions']==resolutions,'Native literal precision differs')
        else:require(name=='january1993' and record['name']=='precipitation' or r['status']=='HOLD',
            'Successful repaired capture lacks assessment')
        require(record['name'] not in daily,'Duplicate composite quantity');daily[record['name']]=days
        checks.append(dict(variable=record['name'],native=record['native_gzip'],hourly_values=len(values),
            daily_partitions=len(days),selected_endpoints=sum(x['native_endpoints'] for x in days),blank_separator_rows=blanks,
            first_endpoint=next(iter(values)),last_endpoint=next(reversed(values))))
    require(r['status']=='HOLD' or {x['variable'] for x in checks}=={'precipitation','soil'} and len(attempts)==(2 if name=='january1993' else 3),
        'Repaired success lacks complete composite support')
    cumulative={key:costs[key]+previous_costs[key] for key in costs}
    return dict(kind='independent_nldas_repaired_boundary_replay_v1',status='PASS',pilot_status=r['status'],profile=name,
        source=e.identity(__file__),parent_receipt=ref,attempts=len(attempts),costs=costs,
        preserved_previous_attempts=len(previous_attempts),preserved_previous_costs=previous_costs,
        cumulative_attempts=len(attempts)+len(previous_attempts),cumulative_costs=cumulative,native_checks=checks,
        daily=daily,hourly_values_checked=sum(x['hourly_values'] for x in checks),
        daily_variable_partitions_checked=sum(x['daily_partitions'] for x in checks),
        raw_metadata_independently_reparsed=True,wire_fragment_sums_replayed=True,
        native_parity_assessment=prior.PARITY,boundary_native_reference_count=0,source_adopted=False,
        historical_publication_proven=False,network_requests=0,model_fits_started=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('profile',choices=prior.PERIODS)
    parser.add_argument('--write',action='store_true');args=parser.parse_args()
    root=resources.ROOT/'history'/('nldas_boundary_'+args.profile+'_r02');report=verify(root/'receipt.json')
    if args.write:
        with resources.packet_lock():resources.save(root/'independent_replay.json',report,packet='history')
    print(json.dumps({k:report[k] for k in ('status','pilot_status','hourly_values_checked','daily_variable_partitions_checked','cumulative_attempts','cumulative_costs')}))
