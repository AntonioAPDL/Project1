#!/usr/bin/env python3
"""Immutable offline preparation snapshot; numerical success never adopts inputs."""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path

import physical_input_resources as resources
import weather_input_release_handoff as handoff

BASE = resources.BASE
ROOT = resources.ROOT
OLD = BASE/'terminal_reconciliation_20261210_r01'
QUAL = BASE/'common_input_release_20261209_r01/source_qualification_20261210_r01/offline_handoff_r01'
CAMPAIGN = BASE/'gefs_service_recovery_20261209_r01/future_mean'
MAXIMUM_OUTPUT = 128*1024
OLD_LEDGER_SHA = '7acdd60ff4c5f097517b5ad937ad9bf064d9afc49f48cef8b99717e31bede0e5'


def require(ok, reason):
    if not ok: raise ValueError(reason)


def capture(path, maximum=4*1024**2):
    """Hash and parse the same bounded bytes, including mutable progress files."""
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=maximum,
            'Bound compact regular evidence required')
    raw=path.read_bytes(); require(len(raw)<=maximum,'Evidence grew beyond bound')
    return dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),json.loads(raw)


def bound(ref):
    actual,value=capture(ref['path']); require(actual==ref,'Bound evidence changed'); return value


def not_adopted(value):
    require(value.get('source_adopted') is False and value.get('model_fits_started')==0,
            'Preparation evidence cannot elevate source acceptance or imply model fitting')


def forecast(record):
    not_adopted(record)
    require(record.get('kind') in ('gefs_future_mean_origin_candidate',
            'gefs_held_origin_composite_numerical_proof_v1') and record.get('status')=='complete' and
            record.get('mean_control_parents')==224 and record.get('native_fields')==448 and
            record.get('daily_rows')==28 and record.get('first_publication_proven') is False and
            record.get('fitting_authorized') is False,
            'Only complete scoped numerical forecast evidence is recognized')
    require(record.get('source_eligibility')=='UNRESOLVED', 'No source-qualified release is authorized by this snapshot')
    return record['origin']


def daily_forecast(ref, origin):
    path=Path(ref['path']); require(path.is_file() and not path.is_symlink(),'Regular daily evidence required')
    raw=path.read_bytes(); require(len(raw)<=32768 and dict(path=str(path.resolve()),bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest())==ref,'Daily forecast evidence identity differs')
    rows=list(csv.DictReader(io.StringIO(raw.decode())))
    require([r['date'] for r in rows]==[(date.fromisoformat(origin)+timedelta(days=k)).isoformat()
        for k in range(1,29)] and all(r['source_adopted']=='False' and
        all(math.isfinite(float(r[key])) and float(r[key])>=0 for key in ('ppt_mm','soil_m3_m3'))
        and float(r['soil_m3_m3'])<=1
        for r in rows),'Exact numerical forecast calendar/physical values required')


def origin_rows(matrix, readiness, numerical):
    roles=handoff.roles(); expected=set(handoff.gate.ORIGINS)
    require(matrix.get('kind')=='source_cohort_closing_matrix_v1' and matrix['origin_roles']==roles and
            matrix['shared_closing_groups']==22 and matrix['hydrological_criterion_instances']==408 and
            matrix['source_eligible_pairs']==0, 'Inherited cohort scope or eligibility changed')
    not_adopted(matrix)
    require(all(c['numerical_edition']==c['release_bound']=='UNKNOWN' for c in matrix['CFS_cells']),
            'New CFS acceptance requires a separate scoped release')
    require(len(matrix['CFS_cells'])==6 and len(readiness['required_source_ids'])==9 and
            len(set(readiness['required_source_ids']))==9,'Inherited source-cell scope changed')
    rows=readiness['rows']; require(len(rows)==51 and {r['origin'] for r in rows}==expected and
            len({r['origin'] for r in rows})==51, 'Missing or duplicate registered origins')
    require(readiness['accepted_origins']==0 and set(numerical)<=expected,
            'Unsupported source acceptance or forecast origin')
    not_adopted(readiness)
    by_origin={r['origin']:r for r in rows}; result=[]
    for origin,role in roles.items():
        row=by_origin[origin]
        require(row['role']==role and row['information_cutoff_utc']==origin+'T23:59:00Z' and
                set(row['source_status'])==set(readiness['required_source_ids']) and
                all(v=='HOLD_NO_ACCEPTED_SOURCE_RELEASE' for v in row['source_status'].values()) and
                row['all_nine_model_input_release']=='NOT_PREPARED_SOURCE_GATES_UNRESOLVED',
                'Registered roles or current source-release status changed')
        result.append(dict(origin=origin,study_role=role,history_start='1993-01-01',
            information_cutoff_utc=row['information_cutoff_utc'],
            future_weather_numerical_complete=origin in numerical,
            source_acceptance='HOLD_NO_ACCEPTED_SOURCE_RELEASE',
            all_nine_model_input_release=row['all_nine_model_input_release'],
            source_status=row['source_status']))
    return result


def gauge_summary(receipts):
    dates=set(); numerical=set(); candidate=set()
    for record in receipts:
        not_adopted(record)
        require(record.get('full_1993_history_qualified') is False and
                record.get('historical_publication_status','UNKNOWN')=='UNKNOWN',
                'Native month pilots cannot certify full history or publication')
        ref=record['daily_table']; path=Path(ref['path']); raw=path.read_bytes()
        require(len(raw)<=32768 and dict(path=str(path.resolve()),bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())==ref,'Pilot daily table identity changed')
        for day in csv.DictReader(io.StringIO(raw.decode())):
            require(day['date'] not in dates,'Pilot dates overlap; deduplicate explicitly')
            dates.add(day['date'])
            if day['numerically_complete']=='True': numerical.add(day['date'])
            if day['approved_no_other_flag_candidate_complete']=='True': candidate.add(day['date'])
    require(len(dates)==93 and len(numerical)==93 and len(candidate)==92,
            'Reviewed three-month pilot scope changed')
    return dict(measured_months=['1993-01','2010-01','2022-12'], distinct_pilot_dates=len(dates),
        numerically_complete_pilot_dates=len(numerical),unadopted_quality_candidate_dates=len(candidate),
        full_history_days=10979,full_history_monthly_chunks=361,full_history_qualified=False,
        historical_publication='UNKNOWN',source_acceptance='HOLD',quality_policy_adopted=False)


def geography_summary(record):
    if record is None: return dict(status='NOT_CAPTURED_AT_SNAPSHOT',source_acceptance='HOLD')
    not_adopted(record)
    require(record['kind']=='one_gauge_split_basin_geometry_v1' and
            record['gauge_specific_boundary_qualified'] is False and
            record['historical_edition_certified'] is False and
            record['historical_publication_certified'] is False,
            'Current geometry capture cannot qualify a basin or historical source')
    costs=record['costs']
    require(set(costs)=={'attempts','body','header','uncertain_body','uncertain_header'} and
            all(type(n) is int and n>=0 for n in costs.values()) and costs['attempts']<=1 and
            costs['uncertain_body']<=costs['body']<=1024**2 and
            costs['uncertain_header']<=costs['header']<=16*1024,'Finite geometry receipt costs required')
    accounting=record.get('accounting',{})
    return dict(status=record['status'],response_status=record.get('response_status'),costs=costs,
        accounting_settled=accounting.get('status')=='SETTLED' and accounting.get('costs')==costs,
        unsettled_cap_exposure=record.get('unsettled_cap_exposure'),
        full_native_response_retained=record['full_native_response_retained'],
        assessment_classification=record.get('assessment',{}).get('status'),
        gauge_specific_boundary_qualified=False,historical_edition_certified=False,
        historical_publication_certified=False,source_acceptance='HOLD')


def hydrolocation_summary(record):
    if record is None:return dict(status='NOT_CAPTURED_AT_SNAPSHOT',source_acceptance='HOLD',drainage_basin_recovered=False)
    not_adopted(record)
    require(record['kind']=='one_gauge_hydrolocation_diagnostic_v1' and
        all(record.get(key) is False for key in ('gauge_specific_boundary_qualified','historical_edition_certified',
            'historical_publication_certified','snapped_point_split_post_authorized',
            'full_history_acquisition_authorized','calibration_authorized')),
        'Indexed point capture cannot qualify a basin, source or subsequent request')
    costs=record['costs']
    require(set(costs)=={'attempts','body','header','uncertain_body','uncertain_header'} and
        all(type(n) is int and n>=0 for n in costs.values()) and costs['attempts']<=1 and
        costs['uncertain_body']<=costs['body']<=64*1024 and
        costs['uncertain_header']<=costs['header']<=16*1024,'Finite hydrolocation receipt costs required')
    assessment=record.get('assessment',{});accounting=record.get('accounting',{})
    return dict(status=record['status'],response_status=record.get('response_status'),costs=costs,
        full_native_response_retained=record['full_native_response_retained'],
        accounting_settled=accounting.get('status')=='SETTLED' and accounting.get('costs')==costs,
        assessment={key:assessment[key] for key in ('status','provided_lon_lat','indexed_lon_lat','comid',
            'reachcode','indexed_measure','retained_station_measure','measure_difference','geodesic_displacement_m',
            'coordinate_crs','no_distance_or_measure_threshold_used_for_physical_qualification',
            'station_coordinate_datum_accuracy_not_independently_certified','current_network_link_consistency',
            'hydrolocation_is_not_a_drainage_basin') if key in assessment},
        drainage_basin_recovered=False,gauge_specific_boundary_qualified=False,source_acceptance='HOLD',
        subsequent_split_request_authorized=False)


def nldas_summary(provider,view=None):
    result=dict(policy='require_recovered_original_editions',source_acceptance='HOLD',
        corresponding_GRIB_conversion_documentarily_supported=True,original_recovery_proved=False,
        documented_later_rerun=provider['documented_rerun'],earlier_provider_assessment_preserved=True)
    if view is not None:
        not_adopted(view)
        require(view['kind']=='nldas_provider_supported_equivalence_policy_view_v1' and
                view['effective_policy']['older_nldas_edition_policy']=='provider_supported_equivalence_for_fixed_prefix' and
                all(value=='UNKNOWN' for value in view['effective_policy']['remaining_required_qualification'].values()),
                'Scoped criterion amendment cannot waive remaining source qualifications')
        result.update(policy='provider_supported_equivalence_for_fixed_prefix',
            policy_scope=view['effective_policy']['scope'],
            outside_scope_policy=view['effective_policy']['outside_scope_policy'],
            remaining_qualification=view['effective_policy']['remaining_required_qualification'],
            status='OWNER_CRITERION_AMENDED_SCIENTIFIC_GATES_HELD')
    return result


def policy_readback(decision_path,stored_view):
    """Use the receipt-bound frozen adapter, preserving paths after a MAIN merge."""
    ref=stored_view['adapter_source']
    require(resources.identity(ref['path'])==ref,'Receipt-bound NLDAS policy adapter changed')
    spec=importlib.util.spec_from_file_location('_bound_nldas_physical_handoff_policy',ref['path'])
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    computed=module.effective_policy_view(decision_path=decision_path)
    require(computed==stored_view,'Stored effective NLDAS policy differs from its frozen owner-decision adapter')
    return computed


def composition_verified(proof,extra):
    not_adopted(proof)
    require(proof['kind']=='gefs_forecast51_composite_independent_verification_v1' and proof['status']=='PASS' and
        proof['origin_count']==51 and proof['complete_registered_origin_calendar'] is True and
        {key:proof['scope'][key] for key in ('inherited_fields','last_origin_fields','overlapping_fields',
            'additional_fields','union_fields')}==dict(inherited_fields=22776,last_origin_fields=448,overlapping_fields=376,
            additional_fields=72,union_fields=22848) and proof['independent_rational_daily_means_checked']==56 and
        proof['last_origin_native_fields_redecoded_in_qualified_environment']==448 and
        proof['qualified_replay_environment_matches_original'] is True and proof['composite_uncertain_bytes']==0 and
        proof['composite_attempts']==extra['composite_request_attempts'] and
        proof['composite_charged_body_bytes']==extra['composite_body_charge'],
        'Independent full51 numerical composition proof is incomplete')
    require(resources.identity(proof['source']['path'])==proof['source'],'Independent numerical verifier changed')
    return True


def verification_summary(record,replay=None):
    if record is None:return dict(status='NOT_CAPTURED_AT_SNAPSHOT',expected_dates=729,expected_origin_targets=1428,
        training_use_permitted=False,verification_truth_adopted=False)
    not_adopted(record)
    require(record['kind']=='current_vintage_gauge_verification_only_v1' and record['verification_only'] is True and
        record['training_use_permitted'] is False and record['verification_truth_adopted'] is False and
        record['quality_policy_adopted'] is False and record['full_1993_training_history_prepared'] is False,
        'Verification outcomes cannot become training or an adopted quality policy')
    require(record['status'] in ('HOLD','VERIFICATION_NUMERICAL_PREPARATION_COMPLETE',
        'VERIFICATION_CAPTURED_WITH_NUMERICAL_GAPS'),'Unknown verification preparation status')
    costs=record['costs'];require(set(costs)=={'attempts','body','header','uncertain_body','uncertain_header'} and
        all(type(n) is int and n>=0 for n in costs.values()) and costs['attempts']<=24 and
        costs['uncertain_body']<=costs['body']<=96*1024**2 and
        costs['uncertain_header']<=costs['header']<=384*1024,'Finite verification charged costs required')
    if record['status']!='HOLD':
        require(record['calendar_days']==729 and record['origin_target_pairs']==1428 and
            0<=record['unadopted_quality_candidate_days']<=record['numerically_complete_days']<=729 and
            0<=record['numerically_eligible_pairs']<=1428,'Verification calendar or masks differ')
    result=dict(status=record['status'],calendar_days=record.get('calendar_days'),
        origin_target_pairs=record.get('origin_target_pairs'),numerically_complete_days=record.get('numerically_complete_days'),
        unadopted_quality_candidate_days=record.get('unadopted_quality_candidate_days'),
        numerically_eligible_pairs=record.get('numerically_eligible_pairs'),charged_costs=record['costs'],
        captured_or_reused_chunks=record['captured_or_reused_chunks'],expected_dates=729,expected_origin_targets=1428,
        expected_calendar_overlap_with_pilot_dates=31,counts_not_additive_to_93_pilots=True,
        independent_decimal_calendar_replay='PENDING',training_use_permitted=False,verification_truth_adopted=False)
    if replay is not None:
        not_adopted(replay)
        require(replay['kind']=='independent_verification_gauge_decimal_replay_v1' and replay['status']=='PASS' and
            replay['unique_days']==729 and replay['origin_target_pairs']==1428 and
            replay['independent_decimal_means_checked']==record['numerically_complete_days'] and
            replay['unadopted_quality_days']==record['unadopted_quality_candidate_days'] and
            replay['numerically_eligible_origin_target_pairs']==record['numerically_eligible_pairs'] and
            replay['aggregate_charged_costs']==costs and replay['training_use_permitted'] is False,
            'Verification-outcome independent replay differs from producer scope')
        require(resources.identity(replay['source']['path'])==replay['source'],'Independent gauge verifier changed')
        result['independent_decimal_calendar_replay']='PASS'
    return result


def build():
    evidence={}
    def take(name,path):
        ref,value=capture(path); evidence[name]=ref; return value
    matrix=take('existing_22_group_cohort_matrix',QUAL/'cohort_matrix.r01.json')
    readiness=take('existing_51_origin_source_readiness',QUAL/'origin_readiness.r01.json')
    original=take('closed_original_gefs_campaign',CAMPAIGN/'campaign_receipt.json'); not_adopted(original)
    require(original['closed'] is True and original['counters']['request_attempts']==30397 and
            original['ledger']['sha256']==OLD_LEDGER_SHA and len(original['completed_origins'])==50,
            'Closed original GEFS scope changed')
    terminal=take('original_numerical_terminal_completion',OLD/'terminal_audit_r02/completion.json')
    assessment=bound(terminal['assessment']); evidence['original_numerical_terminal_assessment']=terminal['assessment']
    require(terminal['status']==assessment['status']=='PASS' and terminal['numerical_terminal_accepted'] is True,
            'Original numerical replay not accepted')
    numerical={forecast(bound(ref)) for ref in original['completed_origins']}
    require(len(numerical)==50 and '2022-12-25' not in numerical,'Original fifty origins changed')
    evidence['original_forecast_completions']=original['completed_origins']
    last=ROOT/'gefs/completion.json'; extra=None
    if last.exists():
        extra=take('supplemental_gefs_numerical_completion',last)
        require(forecast(extra)=='2022-12-25' and extra['old_ledger']==original['ledger'] and
                extra['old_counters']==original['counters'],'Supplemental ancestry or origin changed')
        require(len(extra['parent_records'])==224,'Supplemental numerical proof is incomplete')
        daily_forecast(extra['daily_means'],'2022-12-25')
    composition_path=ROOT/'control/gefs_forecast51.verification.json';composition_status='PENDING'
    if extra is not None and composition_path.exists():
        proof=take('independent_global51_numerical_composition',composition_path)
        require(proof['supplemental_completion']==evidence['supplemental_gefs_numerical_completion'],
                'Independent composition proof refers to another supplemental completion')
        composition_verified(proof,extra);composition_status='PASS';numerical.add('2022-12-25')
    monthly=[take('gauge_199301',BASE/'overnight_input_preparation_20261210_r01/usgs_month_r01/receipt.json'),
        take('gauge_201001_offline',ROOT/'gauge/array_qualifier_reconciliation_r01/receipt.json'),
        take('gauge_202212',ROOT/'gauge/202212/receipt.json')]
    verification_path=ROOT/'gauge/verification_r01/receipt.json';verification=None
    if verification_path.exists():
        verification=take('verification_only_gauge_outcomes',verification_path)
        require(verification['reused_december_receipt']==evidence['gauge_202212'],
                'Verification December reuse refers to another diagnostic month')
    verification_replay=None;vreplay_path=ROOT/'control/verification_gauge.independent_replay.json'
    if vreplay_path.exists():
        require(verification is not None,'Independent outcome replay lacks its producer receipt')
        verification_replay=take('independent_verification_gauge_replay',vreplay_path)
        require(verification_replay['parent_receipt']==evidence['verification_only_gauge_outcomes'],
                'Independent outcome replay refers to another verification packet')
    provider=take('provider_scoped_public_assessment',ROOT/'provider/assessment.json'); not_adopted(provider)
    require(provider['policy_modified'] is False and all(row['policy']=='require_recovered_original_editions'
        and row['disposition']=='HOLD_FOR_ORIGINAL_EDITION_REQUIREMENT'
        for row in provider['historical_prefix_candidates']), 'Provider format statements cannot change original-edition policy')
    policy_view=None;decision=ROOT/'provider/equivalence.owner_decision.json'
    if decision.exists():
        take('scoped_NLDAS_owner_decision',decision)
        effective_path=ROOT/'provider/effective_policy_view.json'
        stored=take('scoped_NLDAS_effective_policy_view',effective_path)
        policy_view=policy_readback(decision,stored)
        evidence['NLDAS_policy_overlay_source']=stored['adapter_source']
    atlas=take('retained_river_atlas',ROOT/'atlas/audit.json'); not_adopted(atlas)
    require(atlas['status']=='OFFLINE_ATLAS_VERIFIED_PHYSICAL_CORRESPONDENCE_HELD' and
            atlas['candidate_rule']['selected_cell'] is None and
            atlas['nwm_context']['production_versions_certified'] is False,
            'Physical correspondence requires a separate qualified disposition')
    geo_path=ROOT/'geography/receipt.json'
    geography=geography_summary(take('current_gauge_basin_diagnostic',geo_path) if geo_path.exists() else None)
    point_path=ROOT/'geography/hydrolocation_r01/receipt.json'
    point=hydrolocation_summary(take('current_gauge_hydrolocation_diagnostic',point_path) if point_path.exists() else None)
    older=take('older_index_progress_at_snapshot',BASE/'gefs_partial_index_inventory_20261209_r01/progress.json')
    metadata=take('metadata_waiter_status_at_snapshot',OLD/'metadata_continuation_r01/status.json')
    auth=take('metadata_waiter_frozen_authority',OLD/'metadata_continuation.authorization.r01.json')
    require(older['total_tasks']==173600 and 0<=older['visited_tasks']<=173600 and
            older['model_fits_started']==0 and older['native_authorized'] is False and
            older['source_recipe_adopted'] is False and metadata['source_adopted'] is False and
            metadata['model_fits_started']==0 and metadata['registered_historical_metadata_parents']==960 and
            auth['metadata_maximum_parents']==9 and auth['metadata_maximum_new_attempts']==18 and
            auth['review_utc']=='2026-12-11T16:00:00+00:00' and auth['until_utc']=='2026-12-11T20:00:00+00:00',
            'Existing inventory or finite metadata authority changed')
    return dict(kind='physical_input_preparation_dated_handoff_v1',recorded_utc=datetime.now(timezone.utc).isoformat(),
        status='PREPARATION_PROGRESS_SOURCE_RELEASE_HELD',origin_count=51,role_counts=handoff.ROLE_COUNTS,
        origins=origin_rows(matrix,readiness,numerical),future_weather_numerically_complete_origins=len(numerical),
        supplemental_numerical_candidate_complete=extra is not None,
        independent_51_origin_numerical_composition=composition_status,
        future_weather_remaining_origins=sorted(set(handoff.gate.ORIGINS)-numerical),
        gauge=gauge_summary(monthly),verification_gauge=verification_summary(verification,verification_replay),
        CFS=dict(edition='UNKNOWN',publication='UNKNOWN',source_acceptance='HOLD'),
        NLDAS=nldas_summary(provider,policy_view),
        GloFAS=dict(physical_correspondence='HOLD',source_acceptance='HOLD'),
        NWM=dict(production_reach_correspondence='HOLD',source_acceptance='HOLD'),
        current_gauge_basin_diagnostic=geography,
        current_gauge_hydrolocation_diagnostic=point,
        existing_jobs=dict(older_index_snapshot=older,metadata_waiter_snapshot=metadata,
            snapshots_are_not_live_health_claims=True,older_fullmember_forecast_index_tasks=173600,
            registered_historical_metadata_parents=960,maximum_next_metadata_sample_parents=9,
            maximum_next_metadata_sample_attempts=18,
            distinct_historical_weather_issues=(date(2022,12,25)-date(2020,9,26)).days+1,
            inventories_are_not_native_histories=True,review_pacific='2026-12-11 08:00 PST',
            stop_pacific='2026-12-11 12:00 PST'),
        fixture_scope=dict(new_day_T_preparation_cases=3,all_nine_input_mappers_checked=True,
            actual_source_release_qualified=False,model_fits_started=0),evidence=evidence,
        producer=resources.identity(__file__),source_bindings=[resources.identity(m.__file__)
            for m in (resources,handoff,handoff.gate)],network_requests=0,model_fits_started=0,
        source_adopted=False,full_history_prepared=False,accepted_common_input_release=False,
        fitting_authorized=False,article_changed=False,reference_results_modified=False)


def execute(output):
    output=Path(output)
    require(output.is_absolute() and output.parent==ROOT and not output.exists(), 'Fresh direct-child output required')
    resources.guard(MAXIMUM_OUTPUT,packet='control'); report=build()
    slim=[dict({key:value for key,value in row.items() if key!='source_status'},
               **{'source_status.'+key:value for key,value in row['source_status'].items()})
          for row in report['origins']]
    table=io.StringIO(newline=''); writer=csv.DictWriter(table,fieldnames=list(slim[0]));writer.writeheader();writer.writerows(slim)
    csv_bytes=table.getvalue().encode(); json_bytes=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode()
    require(len(csv_bytes)+len(json_bytes)<=MAXIMUM_OUTPUT and len(json_bytes)<=96*1024,'Bound compact handoff exceeded')
    resources.guard(len(csv_bytes)+len(json_bytes),packet='control'); output.mkdir()
    resources.save(output/'readiness.json',report,packet='control')
    with (output/'readiness.csv').open('xb') as stream:
        stream.write(csv_bytes);stream.flush();os.fsync(stream.fileno())
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args(); result=execute(args.output)
    print(json.dumps({key:result[key] for key in ('status','origin_count','future_weather_numerically_complete_origins',
                                               'accepted_common_input_release','model_fits_started')}))
