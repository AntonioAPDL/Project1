#!/usr/bin/env python3
"""Completed numerical release and explicit remaining scientific decisions.

No provider access, parameter selection, model fitting or source-gate override.
Large native and hydrological input objects are reused by hash-bound reference.
"""
import argparse
from copy import deepcopy
import csv
from datetime import date, timedelta
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import statistics

import gauge_history_continuation as c
import gauge_observation_release as observation

ROOT = Path('/home/jaguir26/project1_ucsc_phd_input_acceptance_20261214_r01')
REPO = Path(__file__).resolve().parents[1]
HYDRO = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/independent_input_20261209_r01/hydrological_sources.r04/audit.json')
FLAGS = dict(source_adopted=False, input_release_promoted=False, fitting_authorized=False,
             model_fits_started=0, article_changed=False, historical_availability_established=False)


def ref(path, cap=24*1024**2):
    path = Path(path)
    c.runtime.need(path.resolve() == path and path.is_file() and not path.is_symlink(), 'Canonical regular source required')
    before = path.stat()
    c.runtime.need(before.st_size <= cap, 'Public input exceeds bound')
    raw = path.read_bytes(); after = path.stat()
    c.runtime.need((before.st_ino,before.st_size,before.st_mtime_ns) == (after.st_ino,after.st_size,after.st_mtime_ns), 'Source changed during read')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(reference):
    c.runtime.need(ref(reference['path']) == reference, 'Referenced input changed')
    return Path(reference['path']).read_bytes()


def rows(reference):
    return list(csv.DictReader(io.StringIO(checked(reference).decode())))


def write_table(path, values):
    observation.table(path, values)
    return ref(path)


def summary(values):
    values = sorted(values)
    if not values:
        return None
    def quantile(p):
        k = (len(values)-1)*p; lo = int(k); hi = min(lo+1,len(values)-1)
        return values[lo] + (k-lo)*(values[hi]-values[lo])
    return dict(n=len(values),mean=statistics.mean(values),median=statistics.median(values),
        q10=quantile(.1),q90=quantile(.9),minimum=values[0],maximum=values[-1])


def weather_review(weather):
    indexed = {r['date']:r for r in weather}
    c.runtime.need(len(indexed) == len(weather) == 10951, 'Unexpected shared weather calendar')
    for r in weather:
        for physical, transformed in [('ppt_mm','log1p_ppt_mm'),('soil_m3_m3','log1p_soil_m3_m3')]:
            v=float(r[physical]);c.runtime.need(math.isfinite(v) and v>=0 and math.isclose(math.log1p(v),float(r[transformed]),rel_tol=1e-14,abs_tol=1e-14),'Weather scale mismatch')
        c.runtime.need(float(r['soil_m3_m3']) <= 1, 'Invalid volumetric soil fraction')
    windows=[]
    for start,end in [('2020-06-28','2020-09-25'),('2020-09-26','2020-12-24')]+[(f'{y}-09-26',f'{y}-12-24') for y in range(2010,2020)]:
        selected=[r for r in weather if start<=r['date']<=end]
        windows.append(dict(start=start,end=end,days=len(selected),ppt_sum_mm=sum(float(r['ppt_mm']) for r in selected),
            soil=summary([float(r['soil_m3_m3']) for r in selected]),
            source='GEFS' if start>='2020-09-26' else 'NLDAS'))
    monthly=[]
    for source,start,end in [('NLDAS','2010-01-01','2020-09-25'),('GEFS','2020-09-26','2022-12-25')]:
        for month in range(1,13):
            selected=[r for r in weather if start<=r['date']<=end and int(r['date'][5:7])==month]
            monthly.append(dict(source=source,month=month,days=len(selected),
                ppt=summary([float(r['ppt_mm']) for r in selected]),soil=summary([float(r['soil_m3_m3']) for r in selected])))
    change=float(indexed['2020-09-26']['soil_m3_m3'])-float(indexed['2020-09-25']['soil_m3_m3'])
    return dict(kind='physical_weather_transition_review_v1',join_date='2020-09-26',
        physical_contract=dict(
            nldas_point=dict(latitude=37.0625,longitude=-122.0625),
            gefs_point=dict(latitude=37.0,longitude=-122.0),
            precipitation='NLDAS FORA Rainf total precipitation; GEFS APCP; physical daily total in mm',
            nldas_soil='NOAH SoilM_0_10cm total layer water kg/m2 divided by 100 to obtain m3/m3',
            gefs_soil='SOILW 0-0.1m volumetric proportion; retained variable-definition evidence applies',
            precipitation_support='four 6-hour GEFS intervals or 24 NLDAS hourly intervals ending next midnight',
            soil_support='06,12,18 and next 00 UTC instantaneous values averaged',
            exact_spatial_support_equal=False,distinct_land_models=True,
            supporting_records=[ref(REPO/'docs/model_audit/nldas_gefs_point_comparison_requirements_20261207.md'),
                ref(REPO/'docs/model_audit/nldas_provider_response_assessment_20261210.md')]),
        soil_one_day_difference_m3_m3=change,soil_one_day_relative_difference=change/float(indexed['2020-09-25']['soil_m3_m3']),
        seam_rows=[indexed[(date(2020,9,23)+timedelta(days=i)).isoformat()] for i in range(6)],
        descriptive_windows=windows,month_stratified_summaries=monthly,
        causal_source_bias_estimated=False,reason='The consumed sources do not overlap; season and interannual variation confound source comparisons.',
        overlap_calibration_performed=False,automatic_rescaling_performed=False,
        unit_depth_and_spatial_support_decisions_remain_explicit=True,**FLAGS)


def hydrology(catalog):
    report = c.read(HYDRO)
    c.runtime.need(report['status']=='NUMERICAL_SUPPORT_VERIFIED_SOURCE_ELIGIBILITY_HELD' and
        report['origins']==51 and report['source_origin_rows']==102,'Qualified retained hydrological audit required')
    audit_ref=ref(HYDRO)
    out={o:{} for o in catalog['origin_views']}; components={}; manifests={}; matrices={}
    for r in report['rows']:
        origin=r['origin'];source=r['source_id'].split('_')[0];support=r['native_support']
        c.runtime.need(origin in out and source in ('nwm','glofas') and source not in out[origin], 'Source-origin duplication')
        component=support['history']['component'];matrix=support['matrix']
        for reference, cache in [(component,components),(matrix,matrices),(r['origin_view'],manifests)]:
            if reference['path'] not in cache:
                checked(reference);cache[reference['path']]=reference
        out[origin][source]=dict(history=component,history_component_id=support['history']['component_id'],
            forecast=matrix,source_origin_proof=audit_ref,
            expected_operational_version=support['version']['expected_from_registered_chronology'],
            declared_operational_version=support['version']['declared'],
            scientific_acceptance=False,publication_status='UNKNOWN',numerical_edition_status='UNKNOWN',
            spatial_status='DECLARED_HISTORY_FORECAST_REACH_MISMATCH_UNRESOLVED' if source=='nwm' else 'FIXED_NATIVE_CELL_CANDIDATE',
            nwm_history_reach='17682474' if source=='nwm' else None,
            nwm_declared_forecast_reach='17684066' if source=='nwm' else None,
            historical_composite_note='Registered version-matched composite uses labelled issued-forecast gap fills; the old component identifier contains synthetic but is not a simulated dataset.' if source=='nwm' else None)
    c.runtime.need(len(out)==51 and all(set(v)=={'nwm','glofas'} for v in out.values()), 'Incomplete hydrological origin set')
    return out,dict(audit=audit_ref,components=list(components.values()),matrices=list(matrices.values()),origin_manifests=list(manifests.values()))


def source_view(parent,complete,observation_ref,transition_ref):
    view=deepcopy(parent);view['supersedes']=c.read(c.ROOT/'permission.json')['source_view']
    view['created_utc']=c.now();view['evidence_revision']='completed_numerical_scope_20261214_r01'
    view.setdefault('new_evidence_refs',{}).update(completed_observation_review=observation_ref,
        weather_transition_review=transition_ref,completed_collection=c.identity(c.ROOT/'completion.json'),
        completed_independent_review=c.identity(c.ROOT/'independent.final.json'))
    gauge=view['profiles']['gauge_utc_history']
    gauge.update(physical_status='CURRENT_CAPTURE_UTC_OPERATOR_AND_ALL_NATIVE_QUALITY_REVIEWED',
        complete_consumed_support=True,full_history_prepared=True,observation_operator_adopted=True,
        attribution_status='ALL_CURRENT_NATIVE_SERIES_SITE_PARAMETER_AND_UNITS_VERIFIED',
        numerical_edition_status='UNKNOWN',publication_status='UNKNOWN')
    for name in ['nldas_fora_rainf_prefix','nldas_noah_soil0_10_prefix']:
        view['profiles'][name].update(native_prefix_files_prepared=True,complete_consumed_support=True,
            full_history_prepared=True,physical_status='CURRENT_NATIVE_333_MONTH_FIXED_POINT_DAILY_SCOPE_VERIFIED',
            historical_edition_or_publication_inferred=False)
    for name in view['profiles']:
        view['profiles'][name]['accepted_for_model_inputs']=False
    view.update(accepted_for_model_inputs=False,source_adopted=False,model_fits_started=0,
        fitting_authorized=False,network_requests=0,observation_definition_qualified_separately=True,
        nwm_operational_reply=ref(REPO/'docs/model_audit/nwm_operational_reply_20261214.json'))
    return view


def build():
    c.runtime.need(not ROOT.exists(), 'A release is immutable; choose a separately reviewed successor')
    free=shutil.disk_usage(ROOT.parent).free
    c.runtime.need(free>=30*c.runtime.GIB+2*c.runtime.GIB+320*c.runtime.MIB+128*c.runtime.MIB, 'Existing shared home obligations must fit')
    ROOT.mkdir(mode=0o700)
    policy=c.read(REPO/'config/input_observation_policy_20261214.json')
    obs,obs_rows=observation.build(policy,ROOT/'observations')
    obs_ref=c.save(ROOT/'observation.review.json',obs)
    complete=c.read(c.ROOT/'completion.json');catalog=c.runtime.document(complete['catalog'])
    transition=weather_review(rows(catalog['outputs']['weather']))
    transition_ref=c.save(ROOT/'weather.transition.json',transition)
    sources,source_refs=hydrology(catalog)
    classification=c.read(REPO/'config/calibration_input_preparation_20261207.json')
    roles={r['date']:r['role'] for r in classification['origins']}
    indexed={r['date']:r for r in obs_rows};cases=[];origins={}
    for origin,old in catalog['origin_views'].items():
        t=date.fromisoformat(origin);state_days=(t-date(1993,1,1)).days+1
        training=[r for r in obs_rows if r['date']<origin]
        for lead in range(1,29):
            target=(t+timedelta(days=lead)).isoformat();r=indexed[target]
            cases.append(dict(origin=origin,role=roles[origin],lead=lead,target_date=target,
                observed=r['gauge_observed'],gauge_cms=r['gauge_cms'],gauge_log1p_cms=r['gauge_log1p_cms'],
                within_eight_day_comparison=lead<=8,reason=r['unavailable_reason']))
        origins[origin]=dict(role=roles[origin],history_start='1993-01-01',state_end=origin,state_days=state_days,
            gauge_training_last_target=(t-timedelta(days=1)).isoformat(),gauge_training_observed_days=sum(r['gauge_observed'] for r in training),
            gauge_training_missing_days=sum(not r['gauge_observed'] for r in training),
            gauge_observation_source=obs['output'],gauge_training_mask='global gauge_observed AND date < origin; gauge at origin always absent',
            weather_history=catalog['outputs']['weather'],weather_forecast_reference=old['weather_forecast_reference'],
            hydrological_sources=sources[origin],input_preparation_only=True,full_model_bundle_accepted=False)
    case_ref=write_table(ROOT/'verification_cases.csv',cases)
    view=source_view(c.runtime.document(c.read(c.ROOT/'permission.json')['source_view']),complete,obs_ref,transition_ref)
    view_ref=c.save(ROOT/'source_evidence_view.json',view)
    unresolved=['NWM gauge/forecast reach decision and native version-specific correspondence',
        'Historical training numerical editions and publication evidence',
        'GloFAS physical representation and per-origin edition/publication scope',
        'Explicit disposition of held GEFS historical-day overlay',
        'Final calibration specification and separate replacement-fit approval']
    release=dict(kind='completed_shared_input_numerical_release_v1',schema_version=1,created_utc=c.now(),
        status='NUMERICAL_OBSERVATION_RELEASE_COMPLETE_SCIENTIFIC_SOURCE_ACCEPTANCE_HELD',
        producer_sources=[ref(Path(__file__).resolve()),ref(Path(observation.__file__).resolve())],
        source_collection=c.identity(c.ROOT/'completion.json'),source_independent_review=c.identity(c.ROOT/'independent.final.json'),
        observation_review=obs_ref,observation_policy=obs['policy'],gauge=obs['output'],weather=catalog['outputs']['weather'],
        verification_cases=case_ref,weather_transition=transition_ref,hydrological_evidence=source_refs,
        source_evidence_view=view_ref,gefs_held_overlay=catalog['gefs_held_overlay'],
        origin_role_definition=ref(REPO/'config/calibration_input_preparation_20261207.json'),
        origins=origins,origin_count=len(origins),
        source_eligibility_qualified=False,nwm_reach_choice='PENDING_OWNER_RESPONSE',
        gauge_observation_operator_adopted=True,strict_daily_values_overwritten=False,
        calibration_parameter_selection_performed=False,unresolved=unresolved,**FLAGS)
    c.save(ROOT/'release.json',release)
    return verify()


def validate_cases(gauge, cases, origins):
    """Recompute case masks, target times and training counts independently."""
    indexed={r['date']:r for r in gauge}
    c.runtime.need(len(indexed)==len(gauge), 'Duplicate observation dates')
    actual={}
    for r in cases:
        key=(r['origin'],int(r['lead']))
        c.runtime.need(key not in actual and key[0] in origins and 1<=key[1]<=28, 'Unexpected or duplicate verification case')
        target=(date.fromisoformat(key[0])+timedelta(days=key[1])).isoformat()
        day=indexed[target]
        c.runtime.need(r['target_date']==target and r['role']==origins[key[0]]['role'], 'Verification target/role differs')
        c.runtime.need(r['within_eight_day_comparison']==str(key[1]<=8).upper(), 'Comparison horizon differs')
        for case_key,gauge_key in [('observed','gauge_observed'),('gauge_cms','gauge_cms'),
                ('gauge_log1p_cms','gauge_log1p_cms'),('reason','unavailable_reason')]:
            c.runtime.need(r[case_key]==day[gauge_key], 'Common verification mask or value differs')
        actual[key]=r
    c.runtime.need(set(actual)=={(o,k) for o in origins for k in range(1,29)}, 'Incomplete verification grid')
    for origin,view in origins.items():
        t=date.fromisoformat(origin);start=date(1993,1,1)
        c.runtime.need(view['state_end']==origin and view['history_start']==str(start) and
            view['state_days']==(t-start).days+1 and view['gauge_training_last_target']==str(t-timedelta(days=1)),
            'Training/state endpoint differs')
        history=[r for r in gauge if str(start)<=r['date']<origin]
        count=sum(r['gauge_observed']=='TRUE' for r in history)
        c.runtime.need(view['gauge_training_observed_days']==count and
            view['gauge_training_missing_days']==len(history)-count and
            len(history)==view['state_days']-1 and view['full_model_bundle_accepted'] is False,
            'Training mask/count or authority differs')


def verify():
    release=c.read(ROOT/'release.json')
    obs=json.loads(checked(release['observation_review']));gauge=rows(release['gauge']);cases=rows(release['verification_cases'])
    c.runtime.need(len(gauge)==10979 and len(cases)==1428 and len(release['origins'])==51, 'Release scope differs')
    c.runtime.need(all(release[k] is False for k in ('source_adopted','input_release_promoted','fitting_authorized','historical_availability_established')), 'Numerical release cannot adopt scientific sources')
    for key in ['observation_policy','weather','weather_transition','source_evidence_view','source_collection',
                'source_independent_review','origin_role_definition']:checked(release[key])
    for reference in release['producer_sources']:checked(reference)
    observation.validate_policy(json.loads(checked(release['observation_policy'])))
    for key in ['base_catalog','overlay']:checked(release['gefs_held_overlay'][key])
    c.runtime.need(release['gefs_held_overlay']['technical_preview_only'] is True and
        release['gefs_held_overlay']['source_adopted'] is False, 'Held weather exception cannot be promoted')
    source=json.loads(checked(release['source_evidence_view']))
    c.runtime.need(source['accepted_for_model_inputs'] is False and
        all(p['accepted_for_model_inputs'] is False for p in source['profiles'].values()), 'Unresolved sources cannot be accepted')
    checked(release['hydrological_evidence']['audit'])
    for name in ['components','matrices','origin_manifests']:
        for reference in release['hydrological_evidence'][name]:checked(reference)
    expected=[str(date(1993,1,1)+timedelta(days=k)) for k in range(10979)]
    c.runtime.need([r['date'] for r in gauge]==expected, 'Observation calendar is not consecutive')
    for r in gauge:
        c.runtime.need(all(r[k] in ('TRUE','FALSE') for k in ['gauge_observed','numerically_complete',
            'approved_unflagged_used_samples','midnight_interpolation_applied']), 'Invalid observation mask encoding')
        present=r['gauge_observed']=='TRUE'
        c.runtime.need(present==bool(r['gauge_cms'])==bool(r['gauge_log1p_cms']), 'Missing observation encoding differs')
        if present:c.runtime.need(float(r['gauge_cms'])>=0 and r['numerically_complete']=='TRUE' and
            r['approved_unflagged_used_samples']=='TRUE' and not r['unavailable_reason'] and
            math.isclose(math.log1p(float(r['gauge_cms'])),float(r['gauge_log1p_cms']),abs_tol=1e-14), 'Gauge transform/quality differs')
    validate_cases(gauge,cases,release['origins'])
    return dict(kind='completed_input_release_readback_v1',status='PASS_NUMERICAL_RELEASE_SCIENCE_HELD',
        release=ref(ROOT/'release.json'),days=len(gauge),observed_days=sum(r['gauge_observed']=='TRUE' for r in gauge),
        numerically_incomplete_days=len(obs['numerically_incomplete_dates']),additional_quality_exclusions=len(obs['additional_quality_exclusions']),
        origins=51,eight_day_usable_cases=sum(r['observed']=='TRUE' and int(r['lead'])<=8 for r in cases),
        twenty_eight_day_usable_cases=sum(r['observed']=='TRUE' for r in cases),
        accepted_full_model_bundles=0,unresolved=release['unresolved'],**FLAGS)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['build','verify'])
    action=parser.parse_args().action
    result=build() if action=='build' else verify()
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
