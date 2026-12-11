#!/usr/bin/env python3
"""Source-aware diagnostic view of existing cohort facts; never adopts inputs.

Keep the established22-group register immutable. Native product IDs, quantity,
physical support, attribution, numerical edition and publication have distinct
fields. A documented sample cannot authorize an unprepared complete history.
"""
import argparse
from collections import Counter
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

import qualified_input_resources as resources

BASE=resources.BASE
REPO=Path(__file__).parents[1]
COMMON=BASE/'common_input_release_20261209_r01'
MATRIX=COMMON/'source_qualification_20261210_r01/offline_handoff_r01/cohort_matrix.r01.json'
PREVIOUS=BASE/'source_shared_release_20261210_r01'
PHYSICAL=BASE/'physical_input_readiness_20261210_r01'
ORIGINAL=BASE/'origin_input_bundles_20261206_r01'
EXTRA=BASE/'calibration_preparation_20261207_r01/inputs'
NWM_CONTROLS=ORIGINAL/'nwm_pilot/remote_scalar_controls.json'
CRITERIA=('physical_status','attribution_status','numerical_edition_status','publication_status')
DEFAULT_PROFILE_IDS=['gauge_utc_history','nldas_fora_rainf_prefix','nldas_noah_soil0_10_prefix',
    'gefs_recent_ppt','gefs_recent_soil','gefs_future_ppt','gefs_future_soil',
    'nwm_history','nwm_future','glofas_history','glofas_future']


def require(ok,message):
    if not ok:raise ValueError(message)


def identity(path):return resources.identity(path)


def read_ref(ref):
    require(identity(ref['path'])==ref,'Source evidence identity changed')
    return json.loads(Path(ref['path']).read_bytes())


def ref(path):
    item=identity(path);read_ref(item);return item


def existing_register():
    record=ref(MATRIX);data=read_ref(record)
    require(data['kind']=='source_cohort_closing_matrix_v1'
        and data['shared_closing_groups']==len(data['cohorts'])==22
        and data['hydrological_criterion_instances']==408
        and sum(x['criterion_instances'] for x in data['cohorts'])==408
        and len(data['origin_roles'])==51 and len(data['CFS_cells'])==6,
        'Exact existing22group/408instance/51origin scope required')
    require(dict(Counter(data['origin_roles'].values()))==dict(calibration=21,separation=3,assessment=23,illustration=4),
        'Registered origin roles changed')
    return data,record


def profile(name,dataset,field,role,physical,evidence,scope,**extra):
    return dict(profile_id=name,provider_dataset_id=dataset,native_field_id=field,role=role,
        physical_status=physical,attribution_status='UNKNOWN',numerical_edition_status='UNKNOWN',
        publication_status='UNKNOWN',complete_consumed_support=False,
        accepted_for_model_inputs=False,accepted_source_decisions=[],diagnostic_only=True,
        evidence=evidence,scope=scope,**extra)


def nwm_probe_manifest(controls_path=NWM_CONTROLS):
    controls_ref=ref(controls_path);data=read_ref(controls_ref)
    require(data['all_passed'] is True and len(data['controls'])==2,'Two retained native control reports required')
    rows=[];known_body=0
    for control in data['controls']:
        receipt=control['receipt'];headers=receipt['headers'];ranges=receipt['ranges']
        require(control['passed'] is True and control['absolute_difference_cms']==0.0
            and control['expected_local_archive_value_cms']==control['remote_value_cms']
            and receipt['feature_id']==17684066 and receipt['units']=='m3 s-1',
            'Retained exact scalar comparison changed')
        require(receipt['url']=='https://storage.googleapis.com/national-water-model/'+control['key']
            and headers['x-goog-generation'].isdecimal() and int(headers['Content-Length'])>0,
            'Exact retained NWM parent metadata required')
        require(len({(r['start'],r['end']) for r in ranges})==len(ranges)
            and all(type(r['start']) is int and type(r['end']) is int and 0<=r['start']<=r['end']
                <int(headers['Content-Length']) and len(r['sha256'])==64 for r in ranges),
            'Native range descriptors invalid')
        bytes_reserved=sum(r['end']-r['start']+1 for r in ranges);known_body+=bytes_reserved
        rows.append(dict(native_object_key=control['key'],url=receipt['url'],
            object_generation=headers['x-goog-generation'],etag=headers['ETag'],
            last_modified=headers['Last-Modified'],object_bytes=int(headers['Content-Length']),
            candidate_feature_ids=[17682474,17684066],
            previously_reported_feature_id=receipt['feature_id'],
            previously_reported_feature_index=receipt['feature_index'],
            reported_native_integer=receipt['native_value'],
            reported_scale_factor=receipt['scale_factor'],reported_add_offset=receipt['add_offset'],
            reported_archive_value_cms=control['expected_local_archive_value_cms'],
            reported_exact_scalar_match=True,reported_native_ranges=ranges,
            reported_range_body_bytes=bytes_reserved,
            full_range_bytes_retained_in_this_manifest=False,
            independent_native_redecode_performed_here=False))
    require(known_body==data['network_bytes_reserved'],'Reported native range cost does not reconcile')
    return dict(kind='finite_nwm_native_attribution_probe_manifest_v1',schema_version=1,
        retained_control_report=controls_ref,parents=rows,
        positive_scope='Two recorded scalar/native comparisons at17684066; not whole-archive attribution',
        native_range_bytes_available_from_report=False,
        retention_finding='Report contains range hashes, not native bodies; recorded HTTPRangeFile cached blocks only in memory and no matching retained range bodies were found in recorded nwm_pilot tree',
        original_archive_generation_identity='34bf8c085190afcde6afd71a70f2644eb904f923a42d48f624cf86b94159b947',
        whole_archive_reach_attribution_certified=False,
        prospective_discriminating_test='Read both feature IDs from exactly these pinned parent generations; retain HDF5 metadata and all actually consumed native chunks once; compare both decoded values with the archived scalar and distinguish ties',
        full_51_origin_source_utc_8x7_proofs_reused_separately=True,
        known_measurement_cost=dict(reported_range_reservation_bytes=known_body,
            reported_range_requests=sum(len(x['reported_native_ranges']) for x in rows),
            inferred_prior_parent_heads=2,prior_header_bytes_not_measured=True,
            additional_bytes_for_other_feature_unknown=True),
        future_native_package_requires_prospective_request_budget_and_retention_admission=True,
        native_acquisition_authorized=False,new_network_requests=0,model_fits_started=0,
        source_adopted=False,archive_unpickled=False)


def build():
    register,register_ref=existing_register()
    # References link prior actual scope; reports do not become new full-source passes.
    references=dict(
        nldas_policy=ref(PHYSICAL/'provider/effective_policy_view.json'),
        nldas_provider=ref(PHYSICAL/'provider/assessment.json'),
        nldas_regional=ref(PREVIOUS/'history/nldas_fixed_regional_rule.r01.json'),
        nldas_wet=ref(PREVIOUS/'history/giovanni_pilot_r01/independent_replay.json'),
        nldas_month=ref(PREVIOUS/'history/giovanni_month_r01/independent_replay.json'),
        nldas_month_metadata=ref(PREVIOUS/'history/giovanni_month_r01/native_metadata.independent_replay.json'),
        gauge=ref(PHYSICAL/'gauge/receipt.json'),
        gauge_overlap=ref(COMMON/'source_qualification_20261210_r01/usgs_r01/capture.r02/receipt.json'),
        gauge_verification=ref(PREVIOUS/'history/verification_policy_r01/receipt.json'),
        cfs_soil=ref(PREVIOUS/'control/cfs_soil_quantity.scoped_claim.r01.json'),
        cfs_history=ref(BASE/'cfs_source_decision_20261208_r01/history_bridge_r03/qualification.json'),
        gefs_future=ref(PHYSICAL/'control/gefs_forecast51.verification.json'),
        nwm_controls=ref(NWM_CONTROLS),
        nwm_crosswalk=ref(PREVIOUS/'control/nwm_crosswalk.qualification.r01.json'),
        nwm_28=ref(ORIGINAL/'evidence/nwm_independent_forecast_daily/receipt.json'),
        nwm_23=ref(EXTRA/'evidence/nwm_independent_forecast_daily/receipt.json'),
        glofas_28=ref(ORIGINAL/'evidence/glofas_native_provenance/receipt.json'),
        glofas_23=ref(EXTRA/'evidence/glofas_native_provenance/receipt.json'),
        glofas_geographic=ref(PREVIOUS/'geography/glofas_fixed_candidate.scoped_claim.r01.json'))
    require(read_ref(references['gefs_future'])['status']=='PASS','GEFS51 numerical proof required')
    for key,expected in [('nwm_28',28),('nwm_23',23)]:
        data=read_ref(references[key]);require(data['passed'] is True and data['origins_checked']==expected,
            'NWM complete8x7 retained proof scope differs')
    policy=read_ref(references['nldas_policy'])
    require(policy['source_adopted'] is False and policy['effective_policy']['scope']['valid_start_inclusive']=='1993-01-01'
        and policy['effective_policy']['scope']['valid_end_inclusive']=='2020-09-25', 'Scoped NLDAS owner policy differs')
    profiles={}
    def put(p):
        require(p['profile_id'] not in profiles,'Duplicate profile ID');profiles[p['profile_id']]=p
    put(profile('gauge_utc_history','USGS:11160500','00060','historical_gauge',
        'SAMPLED_UTC_SUPPORT_AND_INTERFACE_VERIFIED',[references['gauge'],references['gauge_overlap']],
        dict(history_start='1993-01-01',origin_specific_information_cutoff='T23:59UTC',full_history_prepared=False),
        physical_operator='UTC-day integration of actual subdaily discharge; state calendarthroughT, missing endpoint not fabricated',
        physical_units='m3 s-1',verification_is_a_separate_role=True))
    prefix=dict(daily_target_start='1993-01-01',daily_target_end='2020-09-25',
        closing_support_end_utc='2020-09-26T00:00:00Z',carry_in_before1993_covered=False)
    for name,dataset,field,quantity,units,operator in [
        ('nldas_fora_rainf_prefix','NLDAS_FORA0125_H.2.0','Rainf','total_precipitation','mm',
         'Sum24 hourlykg/m2 amounts endingd01..d+1T00; no3600 multiplier'),
        ('nldas_noah_soil0_10_prefix','NLDAS_NOAH0125_H.2.0','SoilM_0_10cm','total_soil_water_0_10cm','m3 m-3',
         'Mean statesd06,d12,d18,d+1T00 afterkg/m2 dividedby100')]:
        p=profile(name,dataset,field,'historical_weather_prefix','SAMPLED_PHYSICAL_SUPPORT_AND_REGIONAL_RULE_VERIFIED',
            [references[k] for k in ('nldas_policy','nldas_provider','nldas_regional','nldas_wet','nldas_month','nldas_month_metadata')],
            dict(prefix),quantity=quantity,physical_units=units,physical_operator=operator,
            fixed_native_point=dict(latitude=37.0625,longitude=-122.0625),
            native_prefix_files_prepared=False,
            source_family_not_CFS=True,owner_criterion='provider_supported_equivalence_for_fixed_prefix')
        p['attribution_status']='PRODUCT_IDENTIFIERS_VERIFIED_FOR_SAMPLES';put(p)
    for historical in (True,False):
        for variable,field,unit in [('ppt','APCP_surface','mm'),('soil','SOILW_0_0.1m','m3 m-3')]:
            name='gefs_'+('recent_' if historical else 'future_')+variable
            p=profile(name,'NOAA_GEFS:v12:mean_and_control',field,
                'historical_recent_weather' if historical else 'future_weather',
                'FIVE_RETAINED_DAYS_NUMERICALLY_CHECKED' if historical else 'NUMERICAL_51_ORIGIN_PROOF_VERIFIED',
                [references['cfs_history' if historical else 'gefs_future']],
                dict(daily_start='2020-09-26',required_unique_daily_targets=821,issue_rule='d-2T00UTC',
                    complete_daily_targets_prepared=False) if historical else
                dict(origins=51,horizon_days=28,issue_rule='T-1T00UTC',latest_lead_hour=720),
                physical_units=unit,ensemble_summary='(30*provider_perturbed_mean+control)/31 on physical scale',
                all_individual_member_participation_independently_proven=False)
            p['attribution_status']='NATIVE_SOURCE_SELECTORS_AND_HASHES_VERIFIED_FOR_NUMERICAL_SCOPE';put(p)
    for historical in (True,False):
        name='nwm_'+('history' if historical else 'future')
        p=profile(name,'NOAA_NWM:version_matched_history_and_issued_medium_range','streamflow',
            'historical_hydrological_product' if historical else 'future_hydrological_product',
            'VERSION_MATCHED_HISTORY_CANDIDATE_PREPARED' if historical else 'NUMERICAL_51_ORIGIN_SOURCE_UTC_8X7_PROOF_VERIFIED',
            [references[k] for k in ('nwm_28','nwm_23','nwm_crosswalk','nwm_controls')],
            dict(history_start='1993-01-01',components='Version-specific retrospectives plus labelled earlier-issued forecast gapfills') if historical else
            dict(origins=51,members=7,complete_UTC_days=8,time_policy='source_utc',aggregation='raw_cms_arithmetic'),
            physical_units='m3 s-1',candidate_feature_ids=[17682474,17684066],
            gauge_11160500_crosswalk_feature_id=17682474,
            gauge_crosswalk_scope='PublishedNWMv2.1.6crosswalk only; not all earlier patches or sixv2.0origins',
            recorded_scalar_archive_feature_declaration=17684066,
            whole_scalar_archive_native_feature_attribution_proven=False)
        p['attribution_status']='REPORTED_TWO_RECORD_NATIVE_MATCH_NOT_FULL_ARCHIVE_ATTRIBUTION';put(p)
    for historical in (True,False):
        p=profile('glofas_'+('history' if historical else 'future'),
            'CEMS_GloFAS:historical' if historical else 'CEMS_GloFAS:operational','dis24',
            'historical_hydrological_product' if historical else 'future_hydrological_product',
            'FIXED_GEOGRAPHIC_CANDIDATE_AND_HISTORY_SCOPE_RETAINED' if historical else
            'NUMERICAL_51_ORIGIN_PROOF_AND_FIXED_GEOGRAPHIC_CANDIDATE_VERIFIED',
            [references[k] for k in ('glofas_28','glofas_23','glofas_geographic')],
            dict(history_start='1993-01-01',edition_matched_history_required=True) if historical else
            dict(origins=51,horizon_days=28,members=51,unresolved_release_cycle='2022-12-14T00UTC'),
            fixed_native_point=dict(latitude=37.05,longitude=-122.05),physical_units='m3 s-1',
            exact_observed_model_catchment_equality_required=False,production_mainstem_correspondence_proven=False)
        p['attribution_status']='FIXED_GEOGRAPHIC_PREPARATION_CANDIDATE_RETAINED';put(p)
    # Alternatives retain their real source IDs; they do not disguise NLDAS asCFS.
    for collection,cohorts in [('d093001',['C1']),('d094001',['C2','C3'])]:
        for quantity,field in [('ppt','PRATE'),('soil','SOILM1')]:
            p=profile('cfs_'+collection+'_'+quantity,'NCAR_GDEX:'+collection,field,'alternative_historical_weather_prefix',
                'DOCUMENTED_PRODUCT_MEANING_AND_SAMPLED_OPERATOR_SUPPORTED',
                [references['cfs_soil']] if quantity=='soil' else [register_ref],
                dict(cohorts=cohorts,daily_start='1993-01-01' if collection=='d093001' else '2011-01-01',
                    daily_end='2010-12-31' if collection=='d093001' else '2020-09-25',
                    C2_native_transition_qualified=False),
                full_history_prepared=False,source_stability_assumption_adopted=False)
            p['attribution_status']='EXACT_PARENT_EXPORT_LINEAGE_UNKNOWN';put(p)
    require(set(DEFAULT_PROFILE_IDS)<=set(profiles) and len(profiles)==15,'Required sourceunion scope differs')
    for p in profiles.values():
        require(not p['accepted_for_model_inputs'] and not p['complete_consumed_support']
            and p['accepted_source_decisions']==[] and all(p[k]!='QUALIFIED' for k in CRITERIA),
            'Diagnostic facts cannot become accepted sources')
    return dict(kind='scoped_source_evidence_view_v1',schema_version=1,
        created_utc=datetime.now(timezone.utc).isoformat(),source=identity(__file__),
        diagnostic_only=True,accepted_for_model_inputs=False,accepted_source_decisions=[],
        source_adopted=False,fitting_authorized=False,model_fits_started=0,network_requests=0,
        existing_cohort_register=register_ref,existing_register_overwritten=False,
        origin_count=51,origin_roles=register['origin_roles'],source_origin_rows=102,
        hydrological_criterion_instances=408,shared_closing_groups=22,
        scientific_status_fields=list(CRITERIA),profiles=profiles,
        recipes=dict(nldas_prefix_gefs_recent=dict(required_profile_ids=DEFAULT_PROFILE_IDS,
            state_history_start='1993-01-01',provider_prefix_choice='NLDAS_FIXED_PREFIX_CANDIDATE',
            raw_covariate_forecasts=True,PC1_included=False,source_recipe_adopted=False,
            pre1993_carry_in_requires_separate_qualification=True),
            cfs_prefix_gefs_recent=dict(required_profile_ids=[x for x in DEFAULT_PROFILE_IDS if not x.startswith('nldas_')]
                +['cfs_d093001_ppt','cfs_d093001_soil','cfs_d094001_ppt','cfs_d094001_soil'],
                source_recipe_adopted=False)),
        future_acceptance_contract=dict(required_decision_kind='qualified_source_cohort_decision_v1',
            decision='ACCEPTED',root_review_approved=True,
            required_coverage='ExactprofileIDs,nativeproduct/fieldIDs,consumedorigin/date/roleandnonemptyevidence_refs',
            all_four_scientific_statuses_must_be='QUALIFIED',complete_consumed_support_required=True,
            manual_boolean_alone_is_insufficient=True),
        references=references)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--nwm-probe-output',type=Path,required=True)
    args=parser.parse_args();view=build();probe=nwm_probe_manifest()
    resources.save(args.output,view,packet='release')
    resources.save(args.nwm_probe_output,probe,packet='control')
    print(json.dumps(dict(kind=view['kind'],profiles=len(view['profiles']),
        accepted_for_model_inputs=False,nwm_probe_parents=len(probe['parents']),network_requests=0),sort_keys=True))


if __name__=='__main__':main()
