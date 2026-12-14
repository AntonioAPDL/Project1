#!/usr/bin/env python3
"""Independent no-network replay, native redecoding and provisional overlay check."""
import argparse
from collections import Counter
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_gefs_native_daily as native
import shared_gefs_weather as shared


def historical_record(catalog,target):
    rows=[x for x in catalog['records'] if x['core']['target_date']==target
          and any(l['role']=='history' for l in x['lineage'])]
    assert len(rows)==1,'Exactly one historical row required, separately from forecasts at the same valid date'
    return rows[0]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);a=p.parse_args()
    resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,)*2);resource.setrlimit(resource.RLIMIT_CPU,(120,)*2);signal.alarm(180)
    def guard(event,args):
        assert not event.startswith(('socket.','subprocess.','os.exec','os.spawn'))
        if event=='open':
            mode,flags=args[1:3];assert mode is None or not any(c in mode for c in 'wax+')
            assert not flags&(1|2|64|512|1024)
    sys.addaudithook(guard);start=time.monotonic();e=shared.Evidence()
    def doc(path):return e.document(path)[0]
    def checked(ref):return e.checked(ref)
    def instant(v):
        d=datetime.fromisoformat(v.replace('Z','+00:00')) if v[:4].isdigit() else parsedate_to_datetime(v)
        assert d.tzinfo is not None;return d.astimezone(timezone.utc)
    root=a.root;r1=doc(root/'final.json');r2=doc(root/'mirror_corrected_r02/final.json');r3=doc(root/'remaining_versions_r03/final.json')
    for run in (r1,r2,r3):
        assert all(run[k] is False for k in ('source_adopted','input_release_promoted','historical_publication_proven','fitting_authorized','article_changed'))
        assert run['model_fits_started']==0
    assert r2['prior']==e.refs[str(root/'final.json')] and r3['prior']==e.refs[str(root/'mirror_corrected_r02/final.json')]
    all_keys=set();request_counter=Counter();status_counts=Counter();body=observed=uncertain=0;receipt_by_path={}
    for run in (r1,r2,r3):
        for ref in run['artifacts']:e.raw(ref['path'],ref)
        jr=run['request_journal'];raw,_=e.raw(jr['path'],jr);events=[json.loads(x) for x in raw.splitlines()]
        intents={};outcomes={}
        for event in events:
            key=event['key']
            if event['event']=='intent':
                assert key not in all_keys and key not in intents
                assert event['number']==len(all_keys)+len(intents)+1 and len(intents)==len(outcomes)
                assert key==hashlib.sha256(shared.canonical([event['method'],event['url'],event['headers']])).hexdigest()
                assert event['header_reservation']==32768;intents[key]=event
            else:
                assert event['event']=='outcome' and key in intents and key not in outcomes
                receipt=checked(event['receipt']);assert receipt['request']=={k:v for k,v in intents[key].items() if k!='event'}
                assert receipt['error']==event['error'];observed+=receipt['observed_body_bytes'];uncertain+=receipt['uncertain_body_reservation']
                if receipt['payload']:
                    raw2,_=e.raw(receipt['payload']['path'],receipt['payload']);assert len(raw2)==receipt['observed_body_bytes']
                assert receipt['observed_body_bytes']<=intents[key]['body_reservation']
                receipt_by_path[event['receipt']['path']]=receipt
                status_counts[receipt['response']['status'] if receipt['response'] else 'NO_RESPONSE']+=1
                request_counter[intents[key]['method']]+=1;outcomes[key]=event
        assert set(intents)==set(outcomes);all_keys|=set(intents);body+=sum(x['body_reservation'] for x in intents.values())
    assert len(all_keys)==r3['cumulative_requests']==116<=128
    assert body==r3['cumulative_body_reservations']<=16*1024**2
    assert observed==r3['cumulative_observed_entity_bytes'] and uncertain==r3['cumulative_uncertain_body_reservations']==0
    for path in (root/'sources.json',root/'mirror_corrected_r02/continuation.authority.json',root/'remaining_versions_r03/authority.json'):
        d=doc(path)
        for ref in d if isinstance(d,list) else d['sources']:e.raw(ref['path'],ref)
    scope=doc(root/'scope.json');fields={x['field_id']:x for x in scope['fields']};assert len(fields)==18
    recovered=set();mirror_rows=[]
    for item in r2['results']:
        receipt=checked(item['corrected_metadata']);assert receipt['response']['status']==200
        meta=doc(receipt['payload']['path']);assert meta['bucket']=='gfs-ensemble-forecast-system'
        assert meta['name']==item['url'].split('.com/',1)[1]
        group=[x for x in fields.values() if x['url']==item['url']]
        earlier=instant(meta['timeCreated'])<=min(instant(x['deadline']) for x in group)
        assert earlier==item['metadata']['created_before_deadline']
        if item['status']=='PASS_PRE_CUTOFF_GENERATION_IDENTICAL_MESSAGES':
            assert earlier and len(item['fields'])==2
            for match in item['fields']:
                f=fields[match['field_id']];rr=checked(match['receipt']);payload=checked_payload=match['payload']
                raw,_=e.raw(payload['path'],payload)
                assert rr['payload']==payload
                assert rr['request']['url']=='https://storage.googleapis.com/gfs-ensemble-forecast-system/'+meta['name']+'?generation='+meta['generation']
                assert hashlib.sha256(raw).hexdigest()==f['native_sha256'] and len(raw)==f['native_bytes']
                assert match['identical_native_bytes'] is True and rr['response']['status']==206
                h={k.lower():v for k,v in rr['response']['headers'].items()}
                assert h['x-goog-generation']==meta['generation']
                assert h['content-length']==str(len(raw))
                assert h['content-range']=='bytes '+rr['request']['headers']['Range'].split('=',1)[1]+'/'+meta['size']
                recovered.add(f['field_id'])
            mirror_rows.append(dict(url=item['url'],generation=meta['generation'],created=meta['timeCreated'],fields=2))
        else:assert not earlier
    assert len(recovered)==16 and len(mirror_rows)==r2['recovered_parents']==8
    ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
    for item in r1['original_issue']:
        rr=checked(item['s3_versions_receipt']);assert rr['response']['status']==200
        xml_raw,_=e.raw(rr['payload']['path'],rr['payload'])
        tree=ET.fromstring(xml_raw);assert tree.findtext('s:IsTruncated',namespaces=ns)=='false'
        versions=[x for x in tree.findall('s:Version',ns) if x.findtext('s:Key',namespaces=ns)==item['url'].split('.com/',1)[1]]
        assert len(versions)==1 and versions[0].findtext('s:VersionId',namespaces=ns)=='null'
    rr=checked(r3['listing_receipt']);listing=doc(rr['payload']['path']);assert not listing.get('nextPageToken')
    feb=[x for x in fields.values() if x['field_id'] not in recovered];assert len(feb)==2
    assert all(instant(x['timeCreated'])>instant(feb[0]['deadline']) for x in listing['items'] if x['name']==feb[0]['url'].split('.com/',1)[1])
    decoded=[]
    for pth in sorted(root.glob('*.qualified.json')):
        q=doc(pth);d=q['native'];receipt=checked(q['receipt']);raw,_=e.raw(q['payload']['path'],q['payload'])
        assert q['payload']==receipt['payload']
        binding=d['metadata_plan_binding'];assert native.qualify_field(raw,binding,response=receipt['response'])==d
        head=checked(binding['parent_record']);hh={k.lower():v for k,v in head['response']['headers'].items()}
        assert head['request']['method']=='HEAD' and head['request']['url']==binding['url'] and head['response']['status']==200
        assert hh['etag']==binding['parent']['etag'] and int(hh['content-length'])==binding['parent']['size']
        assert instant(hh['last-modified'])==instant(binding['parent']['last_modified'])
        idx_raw,_=e.raw(binding['index_payload']['path'],binding['index_payload'])
        lines=idx_raw.decode('ascii').splitlines();literal=binding['range']['raw'];assert literal in lines
        i=lines.index(literal);end=int(lines[i+1].split(':')[1])-1 if i+1<len(lines) else binding['parent']['size']-1
        assert int(literal.split(':')[1])==binding['range']['start'] and end==binding['range']['end']
        assert d['lead_hours'] in (78,84,90,96)
        assert d['cell']=={'lat':37.0,'lon':238.0,'index':106*720+476}
        assert d['metadata']['productionStatusOfProcessedData']==0
        assert instant(binding['task']['weather_issue_date']+'T00:00:00Z')<=instant(binding['parent']['last_modified'])
        day=d['target_date'];deadline='2021-02-07' if day=='2021-02-06' else '2021-03-09'
        assert instant(binding['parent']['last_modified'])<=instant(deadline+'T23:59:00Z')
        decoded.append(d)
    assert len(decoded)==32
    daily=native.aggregate_days(decoded)
    for d in daily:
        owner=next(x for x in r1['candidate_days'] if x['target']==d['target_date'])
        assert checked(owner['daily'])==[d] and d['native_endpoints_hours']==[78,84,90,96]
        dd=[x for x in decoded if x['target_date']==d['target_date']]
        for variable,divisor,column in [('APCP',1,'ppt_mm'),('SOILW',4,'soil_m3_m3')]:
            total=Fraction()
            for lead in (78,84,90,96):
                mean=next(x for x in dd if x['lead_hours']==lead and x['role']=='provider_perturbed_mean' and x['variable']==variable)
                ctl=next(x for x in dd if x['lead_hours']==lead and x['role']=='control' and x['variable']==variable)
                total+=(30*Fraction(mean['value'])+Fraction(ctl['value']))/31
            assert d[column]==float(total/divisor) and d['log1p_'+column]==math.log1p(d[column])
    previous_summary=checked(scope['prior_summary'])
    catalog=checked(previous_summary['catalog'])
    replacement=next(x for x in daily if x['target_date']=='2021-02-06')
    asset=next(x['daily'] for x in r1['candidate_days'] if x['target']=='2021-02-06')
    rec=shared.row(replacement['weather_issue_date'],replacement['target_date'],replacement['ppt_mm'],replacement['soil_m3_m3'],
        replacement['encoding_absolute_bounds']['APCP'],replacement['encoding_absolute_bounds']['SOILW'],replacement['source_fields'])
    rec['lineage']=[dict(role='history',asset=asset,row=0)]
    indices=[i for i,x in enumerate(catalog['records']) if x['core']['target_date']=='2021-02-06' and any(z['role']=='history' for z in x['lineage'])]
    assert len(indices)==1;old=catalog['records'][indices[0]]
    assert all(z['role']=='history' for z in old['lineage'])
    old_ids={x['field_id'] for x in old['source_fields']};new_ids={x['field_id'] for x in rec['source_fields']}
    all_ids={f['field_id'] for x in catalog['records'] for f in x['source_fields']}
    assert len(new_ids)==len(old_ids)==16 and not new_ids.intersection(all_ids)
    assert {x['field_id'] for x in feb}<=old_ids
    records=list(catalog['records']);records[indices[0]]=rec;provisional=dict(catalog,records=records)
    affected=[];future_cases=0
    for origin in catalog['origins']:
        before=shared.origin_view(catalog,origin);after=shared.origin_view(provisional,origin)
        assert before['future']==after['future'];future_cases+=len(after['future'])
        differences=[(a,b) for a,b in zip(before['history'],after['history']) if a!=b]
        if differences:
            assert len(differences)==1 and differences[0][0]['target_date']==differences[0][1]['target_date']=='2021-02-06';affected.append(origin)
    assert len(affected)==50 and future_cases==1428
    comparison=[]
    for d in daily:
        orig=historical_record(catalog,d['target_date'])['core']
        comparison.append(dict(target_date=d['target_date'],original_issue=orig['weather_issue_date'],candidate_issue=d['weather_issue_date'],
            original_ppt_mm=orig['ppt_mm'],candidate_ppt_mm=d['ppt_mm'],original_soil_m3_m3=orig['soil_m3_m3'],candidate_soil_m3_m3=d['soil_m3_m3'],
            original_log1p_ppt_mm=orig['log1p_ppt_mm'],candidate_log1p_ppt_mm=d['log1p_ppt_mm'],
            original_log1p_soil_m3_m3=orig['log1p_soil_m3_m3'],candidate_log1p_soil_m3_m3=d['log1p_soil_m3_m3']))
    print(json.dumps(dict(kind='gefs_exception_recovery_independent_replay_v1',status='PASS_INDEPENDENT_RECOVERY_AND_NATIVE_PILOT',
        runs=[e.refs[str(root/'final.json')],e.refs[str(root/'mirror_corrected_r02/final.json')],e.refs[str(root/'remaining_versions_r03/final.json')]],
        sources_verified=True,input_files=len(e.refs),bytes_read=e.bytes,unique_requests=len(all_keys),request_methods=dict(request_counter),
        response_statuses=dict(status_counts),body_reservations=body,observed_entity_bytes=observed,uncertain_body_reservations=uncertain,
        recovered_parents=8,recovered_original_message_hashes=16,mirror_generations=mirror_rows,native_candidate_fields_redecoded=32,
        candidate_days_verified=2,daily_comparison=comparison,
        provisional_overlay=dict(kind='held_shared_gefs_history_overlay_v1',base_catalog=previous_summary['catalog'],
            replacement_record_index=indices[0],replacement_record=rec,changed_history_targets=['2021-02-06'],
            changed_origin_histories=50,forecast_views_unchanged=51,forecast_cases_unchanged=1428,
            source_field_count=35184,remaining_unsupported_object_date_fields=0,mirror_evidence_fields=16,
            scientific_source_decision_required=True,accepted_for_model_inputs=False,source_adopted=False,input_release_promoted=False),
        source_adopted=False,input_release_promoted=False,historical_public_access_proven=False,accepted_complete_model_bundles=0,
        network_requests=0,model_fits_started=0,article_changed=False,elapsed_seconds=time.monotonic()-start),sort_keys=True))


if __name__=='__main__':main()
