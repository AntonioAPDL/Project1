#!/usr/bin/env python3
"""Bind the completed selected-reach NWM candidate to common numerical inputs.

This creates no fits, changes no original release, and grants no source
acceptance. Shared gauge/weather/verification objects are reused unchanged.
"""
import argparse
from collections import Counter
from copy import deepcopy
import csv
from datetime import date,timedelta,datetime,timezone
import hashlib
import json
import math
from pathlib import Path

import prepare_input_acceptance as parent_reader

REPO=Path(__file__).resolve().parents[1]
BASE=Path('/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01/release.json')
SOURCE_HANDOFF=Path('/home/jaguir26/project1_ucsc_phd_source_closeout_20261214_r01/handoff.json')
NWM=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_completion_20261215_r01')
ROOT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_candidate_20261215_r01')
FLAGS=dict(source_adopted=False,fitting_authorized=False,model_fits_started=0,
    historical_availability_established=False,input_release_promoted=False,article_changed=False)


def need(ok,message):
    if not ok:raise ValueError(message)


def ref(path):return parent_reader.ref(Path(path).resolve())
def load(reference):return json.loads(parent_reader.checked(reference))
def read(path):return json.loads(Path(path).read_bytes())


def save(path,obj):
    path=Path(path)
    with path.open('x') as f:json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    return ref(path)


def validate_nwm_report(report):
    need(report['status']=='PASS_COMPLETE_NUMERICAL_CANDIDATE_SOURCE_HELD'
        and report['states']=={'COMPLETE':197416} and report['complete_forecast_origins']==51
        and report['complete_forecast_member_days']==2856 and report['complete_history_fill_days']==1455
        and report['pinned_native_edition_candidate_exceptions']==168
        and report['source_adopted'] is False and report['accepted_for_model_inputs'] is False
        and report['fitting_authorized'] is False and report['model_fits_started']==0,
        'COMPLETE_HELD_NWM_PROOF_REQUIRED')


def identity_part(reference):
    return {k:reference[k] for k in ('path','bytes','sha256')}


def project_nwm_csv(native_reference,path,origin):
    """Only rename typed columns; preserve each physical value's exact text."""
    values=parent_reader.rows(native_reference)
    need(len(values)==8 and set(values[0])=={'date'}|{'member_'+str(i) for i in range(1,8)}
        and [r['date'] for r in values]==[(date.fromisoformat(origin)+timedelta(days=i)).isoformat() for i in range(1,9)],
        'NATIVE_NWM_MATRIX_DOMAIN')
    need(all(math.isfinite(float(r['member_'+str(i)])) and float(r['member_'+str(i)])>=0 for r in values for i in range(1,8)),
        'NATIVE_NWM_MATRIX_VALUES')
    with Path(path).open('x') as f:
        writer=csv.writer(f);writer.writerow(['target_date']+['member_%02d'%i for i in range(1,8)])
        for r in values:writer.writerow([r['date']]+[r['member_'+str(i)] for i in range(1,8)])
    return ref(path)


def edition_review(root):
    """Generation bounds are recorded without treating archive copies as releases."""
    import nwm_candidate_checkpoint as checkpoint
    c=checkpoint.connect(NWM);origins={};history=Counter();by_origin={}
    # One scan, rather than repeatedly joining a multi-GiB referenced checkpoint.
    for row in c.execute("SELECT u.origin,t.record FROM uses u JOIN tasks t USING(key) WHERE u.role='forecast'"):
        origin=row['origin'];r=json.loads(row['record'])
        summary=by_origin.setdefault(origin,dict(versions=Counter(),late=0,latest=None))
        summary['versions'][r['point']['native_attributes']['NWM_version_number']]+=1
        generated=datetime.fromtimestamp(int(r['parent']['generation'])/1e6,tz=timezone.utc)
        summary['latest']=max(summary['latest'],generated) if summary['latest'] else generated
        if generated>datetime.fromisoformat(origin+'T23:59:00+00:00'):summary['late']+=1
    for origin,summary in sorted(by_origin.items()):
        need(len(summary['versions'])==1,'MIXED_FORECAST_NATIVE_COHORT')
        origins[origin]=dict(native_versions=dict(summary['versions']),archive_generations_after_study_deadline=summary['late'],
            latest_archive_generation_utc=summary['latest'].isoformat(),publication_time_certified=False)
    for row in c.execute("SELECT DISTINCT u.target,t.key,t.record FROM uses u JOIN tasks t USING(key) WHERE u.role='history' AND u.target='2022-06-02'"):
        r=json.loads(row['record']);history[r['point']['native_attributes']['NWM_version_number']]+=1
    c.close()
    return dict(kind='nwm_native_edition_and_archive_generation_review_v1',origins=origins,
        june_2_fill_native_versions=dict(history),operational_calendar=ref(REPO/'docs/model_audit/nwm_operational_reply_20261214.json'),
        notice=ref(NWM/'nws.notice.reference.json'),native_diagnosis=ref(NWM/'diagnosis.metadata.json'),
        notice_interpretation='NWS SCN 22-40 documents June 1 and June 14 tests running as production; the native June 1 v2.2 files are consistent with that announcement. It does not certify every historical numerical edition or publication time.',
        generation_interpretation='A later archive generation can be a copy/replacement. It does not establish when that numerical forecast first became public; an earlier generation alone is likewise not a complete publication certificate.',
        **FLAGS)


def remaining_source_requirements():
    return {
        'gauge_utc_history':'Recover or otherwise establish pre-origin numerical discharge editions and publication bounds; current approved values and revision flags do not supply all earlier editions.',
        'nldas_fora_rainf_prefix':'Establish the pre-2021 FORA numerical cohort and publication bound under the approved provider-supported equivalence criterion; retain documented corrections separately from format conversion.',
        'nldas_noah_soil0_10_prefix':'Establish the corresponding Noah soil cohort/corrections and publication bound, independently of precipitation corrections.',
        'gefs_recent_ppt':'Conclude the scoped public-stream reconstruction using dated dissemination notices, native generations and the selected February historical exception; exact first-publication timestamps remain unrecovered.',
        'gefs_recent_soil':'Same public-stream reconstruction, including fixed 0–10 cm land-cell definition and provider-mean/control representation.',
        'gefs_future_ppt':'Conclude previous-day 00 UTC dissemination and source-edition qualification for all 51 origin views; preserve existing numerical bounds as conditional bounds, not forecast uncertainty.',
        'gefs_future_soil':'Same previous-day forecast source review with explicit soil depth, cell and temporal operator.',
        'nwm_history':'Retrospective edition/publication and version-scoped gauge association remain. All 1,455 issued gapfill days now have reach-specific native proof, including the June 1 production-test edition.',
        'nwm_future':'Version-scoped gauge correspondence and historical publication/replacement interpretation remain; all 51 selected-reach forecast matrices have native member/time/edition proof.',
        'glofas_history':'Conclude fixed-cell physical representation, historical numerical cohorts and retrospective publication bounds in the existing release-cycle evidence.',
        'glofas_future':'Conclude issued native-cycle attribution and historical dissemination for the 51 28-day ensembles; existing numerical UTC evidence remains reusable.'}


def calibration_decisions(base,release_ref):
    return dict(kind='calibration_prelaunch_decision_register_v1',status='PREPARATION_READY_DECISIONS_AND_PRODUCTION_QUALIFICATION_PENDING',
        input_release=release_ref,existing_plan=ref(REPO/'docs/model_audit/calibration_validation_plan.md'),
        earlier_qualification=ref(REPO/'docs/model_audit/calibration_preparation_release.json'),
        selected=dict(history_start='1993-01-01',origin_roles=dict(Counter(v['role'] for v in base['origins'].values())),
            information_deadline='23:59:00 UTC on T',gauge_last_target='T-1',
            real_data_diagnostic_start='2010-01-01',common_forecast_inputs_for_all_variants=True,
            direct_regression_and_transfer_both_retained=True,near_static_direct_coefficients_configurable=True,
            quantile_univariate_forecast_rule='recursive historical discount evolution',
            nwm_horizon_days=8,glofas_horizon_days=28,probabilities=[.05,.2,.35,.5,.65,.8,.95]),
        pending=[dict(id='source_acceptance',reason='The accepted-source reader must accept evidence-backed source decisions before physical production loading.'),
            dict(id='feature_recipe',reason='Choose transformations, antecedents/interactions, lag initialization and any physical history-to-forecast mapping.'),
            dict(id='lambda_and_discount_grid',reason='Owner will specify the selection strategy; record requested and effective values for every block.'),
            dict(id='prior_and_covariance_grid',reason='Choose family-appropriate priors and c/epsilon; these are not interchangeable between Gaussian and quantile routes.'),
            dict(id='method_support',reason='Qualify selected quantile method and support in a separately authorized production route; retain current structured synthetic guard.'),
            dict(id='selection_score',reason='Confirm final predictive quantile/WIS target, lead weights, baselines, practical ties and numerical eligibility before ranking.'),
            dict(id='compact_producer',reason='Qualify route-specific forecast-focused output production and exact rescoring; full restart remains unsupported unless demonstrated.'),
            dict(id='bounded_pilots',reason='Agree explicit synthetic/2010-subset diagnostic cases and measured time/memory/storage limits before any solver launch.'),
            dict(id='full_fit_approval',reason='Separate explicit owner approval remains required for full-data replacement fitting of all Gaussian, AL and exAL variants.')],
        cost_accounting=dict(solver_constituents_per_all_variant_origin=45,
            assessment_origins=23,assessment_constituents_one_specification=1035,
            calibration_origins=21,separation_origins_not_fitted=3,illustration_origins=4),
        outputs=dict(required=['lossless final forecasts','final predictive quantiles','per-target scores','endpoint summaries','numerical diagnostics','data/source/config/seed identities','attempt and resource ledger'],
            avoid=['history-by-draw cubes by default','duplicate input histories per cutoff','unbounded checkpoints','automatic broad RData deletion'],
            routine_target_MiB_per_variant_origin=5,scope='Planning target to be measured, not an implemented or approved producer cap.'),
        candidates_selected=False,fit_queue_created=False,**FLAGS)


def build(root=ROOT):
    root=Path(root);need(not root.exists(),'FRESH_IMMUTABLE_RELEASE_REQUIRED')
    completion=read(NWM/'completion.json');proof=load(completion['independent']);validate_nwm_report(proof)
    parent_reader.verify()
    base=read(BASE);old_source_handoff=read(SOURCE_HANDOFF)
    source=deepcopy(load(old_source_handoff['source_view']))
    overlay=read(NWM/'products/history_candidate_overlay.json')
    by_component={c['component']:c for c in overlay['components']}
    chronology=read(REPO/'docs/model_audit/nwm_operational_reply_20261214.json')['expected_calendar_version_by_origin']
    root.mkdir(mode=0o700)
    edition=edition_review(root);edition_ref=save(root/'nwm.edition.review.json',edition)
    source.update(supersedes=old_source_handoff['source_view'],evidence_revision='selected_reach_numerical_completion_20261215_r01',
        created_utc=datetime.now(timezone.utc).isoformat())
    for name in ('nwm_history','nwm_future'):
        p=source['profiles'][name]
        p.update(selected_feature_id=17682474,complete_consumed_support=True,
            physical_status='REACH_SPECIFIC_NATIVE_UTC_PHYSICAL_MEANS_NUMERICALLY_VERIFIED',
            attribution_status='ALL_ISSUED_FORECAST_AND_GAPFILL_KEYS_NATIVE_FEATURE_VERIFIED',
            numerical_edition_status='ISSUED_NATIVE_EDITIONS_VERIFIED_RETROSPECTIVE_COHORT_REVIEW_PENDING',
            publication_status='UNKNOWN',accepted_for_model_inputs=False,
            version_scoped_gauge_association_certified=False,native_completion_evidence=completion['independent'],
            edition_review=edition_ref,original_scalar_archive_feature_declaration_retained_as_legacy_provenance=True)
        p['evidence'].append(completion['independent'])
    source['new_evidence_refs'].update(nwm_completion=ref(NWM/'completion.json'),nwm_edition_review=edition_ref,
        nwm_owner_reach_choice=ref(REPO/'docs/model_audit/nwm_reach_candidate_decision_20261214.json'))
    requirements=remaining_source_requirements()
    need(set(requirements)==set(source['recipes']['nldas_prefix_gefs_recent']['required_profile_ids']),'SOURCE_REQUIREMENTS_SCOPE')
    source['remaining_requirements_by_profile']=requirements
    source_ref=save(root/'source_evidence_view.json',source)
    release=deepcopy(base)
    release.update(created_utc=datetime.now(timezone.utc).isoformat(),
        status='ALL_SELECTED_REACH_NUMERICAL_INPUTS_COMPLETE_SOURCE_ACCEPTANCE_HELD',
        supersedes=ref(BASE),source_evidence_view=source_ref,nwm_reach_choice='OWNER_SELECTED_17682474_CANDIDATE',
        nwm_numerical_completion=ref(NWM/'completion.json'),nwm_edition_review=edition_ref,
        gefs_candidate_recipe_decision=old_source_handoff['gefs_candidate_recipe_exception'],
        unresolved=list(requirements.values())+['Final calibration choices, production-method/output qualification and separate full-fit approval'])
    release['producer_sources'].append(ref(Path(__file__).resolve()))
    release['producer_sources'].extend(ref(Path(__file__).with_name(name)) for name in
        ('nwm_candidate_checkpoint.py','audit_nwm_recovery.py'))
    matrices=[];components=[];(root/'nwm_forecast_views').mkdir()
    for origin,meta in release['origins'].items():
        nwm=meta['hydrological_sources']['nwm'];component=by_component[nwm['history_component_id']]
        native_forecast=ref(NWM/'products'/('origin='+origin)/'nwm_members_cms.csv')
        forecast=project_nwm_csv(native_forecast,root/'nwm_forecast_views'/(origin+'.csv'),origin)
        history=ref(component['path']);matrices.append(forecast)
        if history not in components:components.append(history)
        nwm['superseded_nwm_source']=deepcopy(nwm)
        nwm.update(history=history,forecast=forecast,source_origin_proof=completion['independent'],
            native_forecast_product=native_forecast,forecast_projection='Only date/member column names changed; physical numeric strings unchanged.',
            expected_operational_version=chronology[origin].removeprefix('v'),
            declared_operational_version=next(iter(edition['origins'][origin]['native_versions'])).removeprefix('v'),
            nwm_history_reach='17682474',nwm_declared_forecast_reach='17682474',
            spatial_status='NATIVE_HISTORY_FILL_AND_FORECAST_FEATURE_MATCH_CROSSWALK_SCOPE_PENDING',
            numerical_edition_status='ISSUED_NATIVE_VERSION_VERIFIED_RETROSPECTIVE_COHORT_PENDING',
            publication_status='UNKNOWN',scientific_acceptance=False,archive_generation_review=edition_ref)
    release['new_hydrological_evidence']=dict(independent=completion['independent'],
        history_overlay=ref(NWM/'products/history_candidate_overlay.json'),components=components,matrices=matrices)
    release_ref=save(root/'release.json',release)
    handoff=dict(kind='completed_input_source_closeout_handoff_v1',schema_version=1,
        numerical_release=release_ref,source_view=source_ref,
        gefs_candidate_recipe_exception=old_source_handoff['gefs_candidate_recipe_exception'],
        nwm_spatial_choice='OWNER_SELECTED_17682474_NATIVE_CANDIDATE_PREPARED',accepted_full_model_bundles=0,
        source_gates_must_precede_physical_loading=True,**FLAGS)
    save(root/'handoff.json',handoff)
    save(root/'calibration.decisions.json',calibration_decisions(base,release_ref))
    result=verify(root);save(root/'independent.release.readback.json',result);return result


def verify(root=ROOT):
    root=Path(root);release=read(root/'release.json');base=load(release['supersedes'])
    need(release['kind']==base['kind']=='completed_shared_input_numerical_release_v1'
        and set(release['origins'])==set(base['origins']) and release['origin_count']==51,
        'PRESERVED_ORIGIN_CALENDAR_REQUIRED')
    for k in FLAGS:need(release[k]==FLAGS[k],'PREPARATION_CANNOT_AUTHORIZE_SCIENCE_OR_FITS')
    for name in ('gauge','weather','verification_cases','observation_policy','observation_review','origin_role_definition','weather_transition'):
        need(release[name]==base[name],'UNCHANGED_SHARED_SOURCE_REQUIRED');parent_reader.checked(release[name])
    source=load(release['source_evidence_view'])
    need(source['accepted_for_model_inputs'] is False and all(p['accepted_for_model_inputs'] is False for p in source['profiles'].values()),'NO_SILENT_SOURCE_ACCEPTANCE')
    completion=load(release['nwm_numerical_completion']);proof=load(completion['independent']);validate_nwm_report(proof)
    overlay=load(release['new_hydrological_evidence']['history_overlay'])
    components={r['component']:r for r in overlay['components']}
    total_forecast=0;changed=0
    for origin,meta in release['origins'].items():
        old=base['origins'][origin]
        for name in old:
            if name!='hydrological_sources':need(meta[name]==old[name],'ORIGIN_DEFINITION_CHANGED')
        need(meta['hydrological_sources']['glofas']==old['hydrological_sources']['glofas'],'GLOFAS_CHANGED')
        nwm=meta['hydrological_sources']['nwm'];previous=old['hydrological_sources']['nwm']
        need(nwm['superseded_nwm_source']==previous and nwm['nwm_history_reach']==nwm['nwm_declared_forecast_reach']=='17682474'
            and nwm['scientific_acceptance'] is False,'NEW_NWM_SELECTOR_OR_LINEAGE_DIFFERS')
        component=components[nwm['history_component_id']]
        need(nwm['history']==ref(component['path']) and identity_part(component['base'])==previous['history'],'HISTORY_OVERLAY_BINDING')
        rows=parent_reader.rows(nwm['forecast']);total_forecast+=len(rows)*7
        need(len(rows)==8 and set(rows[0])=={'target_date'}|{'member_%02d'%i for i in range(1,8)}
            and [r['target_date'] for r in rows]==[(date.fromisoformat(origin)+timedelta(days=i)).isoformat() for i in range(1,9)],'FORECAST_DATES_OR_MEMBERS')
        need(all(math.isfinite(float(r['member_%02d'%i])) and float(r['member_%02d'%i])>=0 for r in rows for i in range(1,8)), 'INVALID_FORECAST_FLOW')
        native=parent_reader.rows(nwm['native_forecast_product'])
        need(nwm['native_forecast_product']['path']==str(NWM/'products'/('origin='+origin)/'nwm_members_cms.csv')
            and all(a['target_date']==b['date'] and all(a['member_%02d'%i]==b['member_'+str(i)] for i in range(1,8)) for a,b in zip(rows,native)),
            'UNBOUND_OR_CHANGED_FORECAST_PROJECTION')
        if nwm['forecast']['sha256']!=previous['forecast']['sha256']:changed+=1
    parent_reader.validate_cases(parent_reader.rows(release['gauge']),parent_reader.rows(release['verification_cases']),release['origins'])
    return dict(kind='selected_reach_common_candidate_readback_v1',status='PASS_ALL_NUMERICAL_INPUTS_SOURCE_HELD',
        release=ref(root/'release.json'),origins=51,nwm_forecast_member_days=total_forecast,
        nwm_history_fill_days=1455,replaced_nwm_forecast_references=changed,
        shared_tables_and_case_masks_unchanged=True,origin_roles=dict(Counter(v['role'] for v in release['origins'].values())),
        accepted_full_model_bundles=0,network_requests_here=0,**FLAGS)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','verify']);p.add_argument('--root',type=Path,default=ROOT);a=p.parse_args()
    print(json.dumps(build(a.root) if a.action=='build' else verify(a.root),sort_keys=True))
