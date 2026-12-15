#!/usr/bin/env python3
"""Read-only independent check; imports no stage producer or model code."""
import argparse
from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys


def need(ok,text):
    if not ok:raise ValueError(text)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);root=p.parse_args().root
    refs={};total=0
    def guard(event,args):
        need(not event.startswith(('socket.','subprocess.','os.exec','os.spawn')), 'Independent replay forbids execution/network')
        if event=='open':
            mode,flags=args[1:3]
            need(mode is None or not any(c in mode for c in 'wax+'), 'Independent replay is read-only')
            need(not flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND),'Independent replay is read-only')
    sys.addaudithook(guard)
    def raw(path,expected=None):
        nonlocal total
        path=Path(path);need(path.resolve()==path and path.is_file() and not path.is_symlink(),'Canonical evidence required')
        before=path.stat();need(before.st_size<=24*1024**2,'Finite independent read bound exceeded')
        data=path.read_bytes();after=path.stat();total+=len(data)
        need(total<=128*1024**2 and (before.st_ino,before.st_size,before.st_mtime_ns)==
            (after.st_ino,after.st_size,after.st_mtime_ns),'Changed or excessive independent evidence')
        ref=dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        need(expected is None or ref==expected,'Referenced evidence changed')
        need(str(path) not in refs or refs[str(path)]==ref,'Conflicting evidence identity')
        refs[str(path)]=ref;return data
    def read(path):return json.loads(raw(path))
    def checked(ref):return json.loads(raw(ref['path'],ref))
    handoff=read(root/'handoff.json');view=checked(handoff['source_view']);old=checked(view['supersedes'])
    release=checked(handoff['numerical_release']);decision=checked(handoff['gefs_candidate_recipe_exception'])
    revision=checked(handoff['usgs_revision_review']);probe=checked(revision['probe_closeout'])
    gates=read(root/'source_gate_checks.json');action=read(root/'usgs.revision_action_review.json')
    for k in ['source_adopted','input_release_promoted','fitting_authorized','historical_availability_established']:
        need(handoff[k] is False,'Handoff authority changed')
    need(view['accepted_for_model_inputs'] is False and view['diagnostic_only'] is True and
        view['accepted_source_decisions']==old['accepted_source_decisions'],'Source acceptance changed')
    criteria=['physical_status','attribution_status','numerical_edition_status','publication_status']
    for name,profile in view['profiles'].items():
        need(profile['accepted_for_model_inputs'] is False and all(profile[k]==old['profiles'][name][k] for k in criteria),
            'A numerical recipe decision changed a scientific criterion')
    need(len(view['origin_roles'])==len(release['origins'])==51 and
        all(view['profiles'][k]['complete_consumed_support'] is True for k in
            view['recipes']['nldas_prefix_gefs_recent']['required_profile_ids']), 'Full numerical support not represented')
    need(decision['decision']=='ACCEPTED_FOR_CANDIDATE_RECIPE' and decision['target']=='2021-02-06' and
        decision['selected_issue']=='2021-02-03' and decision['endpoints_hours']==[78,84,90,96] and
        decision['forecast_cases_changed']==0 and decision['source_adopted'] is False and
        decision['scores_or_observations_used_to_select'] is False,'Exception scope changed')
    overlay=checked(decision['overlay']);independent=checked(decision['independent_readback']);consumer=checked(decision['consumer'])
    need(overlay['changed_history_targets']==['2021-02-06'] and independent['native_candidate_fields_redecoded']==32 and
        independent['recovered_original_message_hashes']==16 and consumer['unchanged_forecast_cases']==1428,
        'Prior independent exception evidence differs')
    need(probe['requests']==2 and probe['observed_body_bytes']==6012 and probe['no_automatic_retry'] is True,
        'Exact bounded metadata collection differs')
    plan=read(root/'probe.plan.json');raw(plan['producer']['path'],plan['producer']);raw(plan['basis']['path'],plan['basis'])
    receipts=[checked(ref) for ref in probe['receipt_refs']]
    for item in receipts:
        need(item['status']==200 and item['complete'] is True and item['error_category'] is None and
            item['body']['bytes']==item['observed_body_bytes']<=1024**2,'Incomplete metadata capture')
    collection=checked(receipts[0]['body']);items=checked(receipts[1]['body'])
    need(collection['id']=='time-series-revisions' and items['type']=='FeatureCollection' and
        len(items['features'])==3 and not any(x.get('rel')=='next' for x in items['links']),'Revision collection scope differs')
    selected=[f['properties'] for f in items['features'] if f['properties']['time_series_id']=='81fdf73e98614040959b5c3b2dcc7423']
    need(len(selected)==1 and all(f['properties']['monitoring_location_id']=='USGS-11160500' for f in items['features']),
        'Gauge or consumed series differs')
    note=selected[0]['revision_note']
    need('Dec. 13, 2021' in note and 'Jul. 7, 2022' in note and
        action['source_note_text']==note and action['facts']['documented_revision_action_date']=='2022-07-07' and
        action['facts']['exact_revision_publication_time_established'] is False and
        action['original_values_recovered'] is False and action['observation_mask_changed'] is False,
        'Revision action confused with publication or recovered observations')
    native=json.loads(gzip.decompress(raw(action['native_archive']['path'],action['native_archive'])))
    marked=[f['properties']['time'] for f in native['features'] if
        f['properties']['time_series_id']==selected[0]['time_series_id'] and
        f['properties']['time'].startswith('2021-12-13') and f['properties'].get('qualifier')==['REVISED']]
    need(len(marked)==action['revised_native_samples']==38,'Independent native quality count differs')
    need(gates['status']=='PASS_SOURCE_GUARDS' and gates['origins']==51 and gates['actual_loader_refusals']==102 and
        gates['negative_controls']==3 and gates['physical_assets_read_or_attempted']==0 and gates['model_fits_started']==0,
        'Actual source-reader guard evidence incomplete')
    for ref in gates['code']+[gates['handoff'],gates['source_view']]:raw(ref['path'],ref)
    for ref in [handoff['operational_chronology'],view['new_evidence_refs']['public_source_review']]:raw(ref['path'],ref)
    need(sum(p['accepted_for_model_inputs'] for p in view['profiles'].values())==0 and handoff['accepted_full_model_bundles']==0,
        'Independent replay cannot grant source adoption')
    print(json.dumps(dict(kind='source_closeout_independent_readback_v1',status='PASS',input_files=len(refs),
        bytes_read=total,requests=2,observed_response_body_bytes=6012,revision_site_records=3,
        matching_consumed_series_records=1,revision_action_date='2022-07-07',native_revised_samples=38,
        candidate_gefs_exception_disposed=True,actual_loader_refusals=102,physical_assets_read_or_attempted=0,
        accepted_complete_model_bundles=0,model_fits_started=0,network_requests=0,files_written=0),sort_keys=True))


if __name__=='__main__':main()
