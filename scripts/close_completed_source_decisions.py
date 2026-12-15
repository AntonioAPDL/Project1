#!/usr/bin/env python3
"""Finite metadata research and candidate-recipe decisions, without model fits."""
import argparse
from copy import deepcopy
import http.client
import json
from pathlib import Path
import shutil
import time
from urllib.parse import urlencode

import prepare_input_acceptance as inputs
import gefs_history_overlay as overlay_reader

ROOT=Path('/home/jaguir26/project1_ucsc_phd_source_closeout_20261214_r01')
RECOVERY=Path('/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/gefs_exception_recovery_r01')
FALSE=inputs.FLAGS
MIB=1024**2


def need(ok,message):
    if not ok:raise ValueError(message)


def load_ref(ref):return json.loads(inputs.checked(ref))
def put(path,value):return inputs.c.save(path,value)


def validate_exception(overlay,independent,consumer):
    need(overlay['kind']=='held_shared_gefs_history_overlay_v1' and overlay['changed_history_targets']==['2021-02-06'] and
        overlay['changed_origin_histories']==50 and overlay['forecast_cases_unchanged']==1428 and
        overlay['forecast_views_unchanged']==51 and overlay['remaining_unsupported_object_date_fields']==0 and
        overlay['mirror_evidence_fields']==16 and overlay['source_field_count']==35184,'Exact reviewed exception scope required')
    need(all(overlay[k] is False for k in ['accepted_for_model_inputs','source_adopted','input_release_promoted',
        'historical_publication_proven','fitting_authorized','article_changed']) and overlay['model_fits_started']==0,
        'Recipe decision cannot promote source acceptance or fitting')
    core=overlay['replacement_record']['core'];lineage=overlay['replacement_record']['lineage']
    need(core['target_date']=='2021-02-06' and core['weather_issue_date']=='2021-02-03' and
        core['day_start_lead_hours']==72 and len(lineage)==1 and lineage[0]['role']=='history',
        'Only the preceding complete historical issue may be selected')
    need(independent['status']=='PASS_INDEPENDENT_RECOVERY_AND_NATIVE_PILOT' and
        independent['native_candidate_fields_redecoded']==32 and independent['recovered_original_message_hashes']==16 and
        independent['historical_public_access_proven'] is False and
        consumer['status']=='PASS_HELD_OVERLAY_PREVIEW' and consumer['origins']==51 and
        consumer['changed_origin_histories']==50 and consumer['unchanged_forecast_cases']==1428,
        'Independent numerical, generation and consumer evidence required')
    row=next(r for r in independent['daily_comparison'] if r['target_date']=='2021-02-06')
    need(core['ppt_mm']==row['candidate_ppt_mm']==0 and core['soil_m3_m3']==row['candidate_soil_m3_m3']==.24325 and
        row['original_issue']=='2021-02-04' and row['candidate_issue']=='2021-02-03', 'Native-day value or issue differs')
    return dict(kind='gefs_historical_candidate_recipe_exception_v1',schema_version=1,
        decision='ACCEPTED_FOR_CANDIDATE_RECIPE',root_review_approved=True,
        authority='Owner authorized implementing the reviewed next-stage plan; this records a bounded data-recipe choice, not source or fitting approval.',
        target='2021-02-06',ordinary_issue='2021-02-04',selected_issue='2021-02-03',
        endpoints_hours=[78,84,90,96],spatial_point=dict(latitude=37,longitude=-122),
        selection_rule='Use the immediately preceding complete issued cycle when ordinary-issue object evidence remains unresolved after finite recovery.',
        scores_or_observations_used_to_select=False,affected_histories=50,forecast_cases_changed=0,
        publication_disposition='HOLD_PENDING_SEPARATE_PUBLIC_AVAILABILITY_REVIEW',
        data_already_present_in_numerical_release=True,older_overlay_or_catalog_modified=False,**FALSE)


def inspect_revisions(document,series='81fdf73e98614040959b5c3b2dcc7423'):
    need(document.get('type')=='FeatureCollection' and isinstance(document.get('features'),list), 'Revision FeatureCollection required')
    need(not any(l.get('rel')=='next' for l in document.get('links',[])), 'Incomplete revision page cannot establish coverage')
    rows=[]
    for f in document['features']:
        p=f['properties']
        need(p['monitoring_location_id']=='USGS-11160500', 'Revision response contains a different gauge')
        need(isinstance(p.get('time_series_id'),str) and isinstance(p.get('revision_note'),str), 'Revision series and explanation required')
        rows.append(dict(time_series_id=p['time_series_id'],matches_consumed_series=p['time_series_id']==series,
            begin=p.get('begin'),end=p.get('end'),revision_note=p['revision_note'],
            publication_time_established=False))
    return dict(status='PUBLIC_REVISION_EXPLANATIONS_RETRIEVED',rows=rows,
        site_records=len(rows),matching_series_records=sum(r['matches_consumed_series'] for r in rows),
        revision_intervals_are_publication_dates=False,absence_certifies_no_revisions=False,
        pre_2017_explanation_completeness_established=False,historical_training_vintage_established=False)


def capture():
    need(not ROOT.exists(),'Fresh source-closeout namespace required')
    need(shutil.disk_usage(ROOT.parent).free>=32*1024**3+448*MIB,'Preserve floor and outstanding home obligations')
    ROOT.mkdir(mode=0o700)
    put(ROOT/'probe.plan.json',dict(kind='bounded_public_revision_probe_v1',requests=2,
        maximum_response_body_bytes=MIB,retained_header_metadata_bytes=16384,credentials=False,
        automatic_pagination=False,automatic_retry=False,redirects_followed=False,
        producer=inputs.ref(Path(__file__).resolve()),basis=inputs.ref(inputs.REPO/'docs/model_audit/source_decision_closeout_plan_20261214.md'),**FALSE))
    paths=['/ogcapi/v1/collections/time-series-revisions?f=json',
        '/ogcapi/v1/collections/time-series-revisions/items?'+urlencode(dict(f='json',monitoring_location_id='USGS-11160500',limit=1000))]
    deadline=time.monotonic()+120;receipts=[]
    for index,path in enumerate(paths):
        if index:
            if receipts[0]['status']!=200 or not receipts[0]['complete']:break
            try:metadata=json.loads(inputs.checked(receipts[0]['body']))
            except (ValueError,TypeError):break
            if metadata.get('id')!='time-series-revisions':break
        need(time.monotonic()<deadline,'Finite metadata deadline exceeded')
        conn=http.client.HTTPSConnection('api.waterdata.usgs.gov',timeout=min(30,deadline-time.monotonic()))
        body=bytearray();status=None;headers={};error=None;complete=False
        put(ROOT/f'request.{index}.intent.json',dict(method='GET',url='https://api.waterdata.usgs.gov'+path,
            body_limit=MIB,started_utc=inputs.c.now()))
        try:
            conn.request('GET',path,headers={'User-Agent':'UCSC-hydrology-source-review/1.0','Accept':'application/json',
                'Accept-Encoding':'identity','Connection':'close'})
            response=conn.getresponse();status=response.status
            headers={k.lower():v for k,v in response.getheaders() if k.lower() in
                ('content-type','content-length','content-encoding','date','etag','last-modified','retry-after')}
            need(len(json.dumps(headers).encode())<=16384,'Retained public headers exceeded bound')
            while len(body)<MIB:
                conn.sock.settimeout(min(30,max(.001,deadline-time.monotonic()))) if conn.sock else None
                chunk=response.read(min(16384,MIB-len(body)))
                if not chunk:complete=True;break
                body.extend(chunk)
                need(time.monotonic()<deadline,'Metadata deadline exceeded')
        except Exception as e:
            error=type(e).__name__
        finally:conn.close()
        body_path=ROOT/f'response.{index}.body'
        inputs.c.runtime.owned._new(body_path,bytes(body))
        item=dict(url='https://api.waterdata.usgs.gov'+path,status=status,headers=headers,
            body=inputs.ref(body_path),complete=complete,error_category=error,observed_body_bytes=len(body),
            ended_utc=inputs.c.now(),historical_publication_proven=False)
        put(ROOT/f'request.{index}.receipt.json',item);receipts.append(item)
        if status in (429,500,502,503,504):break
    return put(ROOT/'probe.closeout.json',dict(kind='bounded_public_revision_probe_closeout_v1',
        requests=len(receipts),observed_body_bytes=sum(r['observed_body_bytes'] for r in receipts),
        receipt_refs=[inputs.ref(ROOT/f'request.{i}.receipt.json') for i in range(len(receipts))],
        no_automatic_retry=True,**FALSE))


def build():
    result=inputs.verify();base=inputs.c.read(inputs.ROOT/'release.json')
    old=load_ref(base['source_evidence_view']);probe=inputs.c.read(ROOT/'probe.closeout.json')
    refs=base['gefs_held_overlay'];overlay=load_ref(refs['overlay'])
    independent=load_ref(overlay['independent_readback']);consumer=inputs.c.read(RECOVERY/'overlay_consumer_checks.r02.json')
    decision=validate_exception(overlay,independent,consumer)
    # Existing independent reader and preview keep all native lineage and dates.
    preview,_=overlay_reader.prepare_preview(refs['overlay']['path'])
    need(len(preview['origins'])==51,'Complete unchanged origin calendar required')
    decision.update(overlay=refs['overlay'],independent_readback=overlay['independent_readback'],
        consumer=inputs.ref(RECOVERY/'overlay_consumer_checks.r02.json'),numerical_release=result['release'])
    decision_ref=put(ROOT/'gefs.recipe_decision.json',decision)
    last=load_ref(probe['receipt_refs'][-1])
    if probe['requests']==2 and last['status']==200 and last['complete']:
        try:revision=inspect_revisions(json.loads(inputs.checked(last['body'])))
        except (ValueError,KeyError,TypeError) as e:
            revision=dict(status='HOLD_REVISION_RESPONSE_SCOPE',error_category=type(e).__name__,historical_training_vintage_established=False)
    else:revision=dict(status='HOLD_REVISION_SERVICE_UNAVAILABLE',http_status=last['status'],error_category=last['error_category'],
        absence_certifies_no_revisions=False,historical_training_vintage_established=False)
    revision['probe_closeout']=inputs.ref(ROOT/'probe.closeout.json')
    revision_ref=put(ROOT/'usgs.revision_review.json',revision)
    view=deepcopy(old);view['supersedes']=base['source_evidence_view'];view['created_utc']=inputs.c.now()
    view['evidence_revision']='source_decision_closeout_20261214_r01'
    view['new_evidence_refs'].update(gefs_candidate_recipe_exception=decision_ref,usgs_revision_review=revision_ref,
        operational_version_decisions=inputs.ref(inputs.REPO/'docs/model_audit/input_source_decisions_20261214.json'))
    for name in ['gefs_recent_ppt','gefs_recent_soil']:
        view['profiles'][name]['candidate_recipe_exception_decision']=decision_ref
        view['profiles'][name]['object_date_exception_disposition']='RECOVERED_IDENTICAL_MARCH_MESSAGES_AND_SELECTED_PRECEDING_FEBRUARY_ISSUE'
        view['profiles'][name]['scope']['ordinary_issue_rule']='d-2T00UTC'
        view['profiles'][name]['scope']['issue_rule']='d-2T00UTC_except_2021-02-06_uses_2021-02-03T00UTC'
    for name in ['gefs_recent_ppt','gefs_recent_soil','gefs_future_ppt','gefs_future_soil',
                 'nwm_history','nwm_future','glofas_history','glofas_future']:
        view['profiles'][name]['complete_consumed_support']=True
        view['profiles'][name]['complete_support_is_numerical_not_publication_qualification']=True
    view['new_evidence_refs']['public_source_review']=inputs.ref(inputs.REPO/'docs/model_audit/public_source_evidence_review_20261214.json')
    view['profiles']['gauge_utc_history']['revision_explanation_review']=revision_ref
    need(view['accepted_for_model_inputs'] is False and all(p['accepted_for_model_inputs'] is False for p in view['profiles'].values()),'No source may be promoted by a recipe choice')
    view_ref=put(ROOT/'source_evidence_view.r01.json',view)
    return put(ROOT/'handoff.json',dict(kind='completed_input_source_closeout_handoff_v1',schema_version=1,
        numerical_release=result['release'],source_view=view_ref,gefs_candidate_recipe_exception=decision_ref,
        usgs_revision_review=revision_ref,nwm_spatial_choice='PENDING_OWNER_RESPONSE',
        operational_chronology=inputs.ref(inputs.REPO/'docs/model_audit/input_source_decisions_20261214.json'),
        accepted_full_model_bundles=0,source_gates_must_precede_physical_loading=True,
        metadata_probe_requests=probe['requests'],new_measurement_or_native_forecast_requests=0,**FALSE))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['capture','build'])
    action=p.parse_args().action
    print(json.dumps(capture() if action=='capture' else build(),sort_keys=True))
