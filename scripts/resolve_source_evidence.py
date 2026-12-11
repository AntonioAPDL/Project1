#!/usr/bin/env python3
"""Versioned evidence reconciliation and finite source choices, wholly offline.

Reuse actual completed diagnostics; a sampled physical interpretation never
becomes historical numerical-edition/publication acceptance or fitting consent.
"""
import argparse
from collections import Counter
import copy
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

import source_resolution_resources as resources

BASE=resources.BASE
REPO=Path(__file__).resolve().parents[1]
PR44=BASE/'qualified_input_preparation_20261210_r01'
PR43=BASE/'source_shared_release_20261210_r01'
TRANSITION=BASE/'cfs_transition_20261208_r01'
PRIOR_VIEW=PR44/'release/source_evidence_view.r01.json'
C1C3=PR43/'control/cfs_soil_quantity.scoped_claim.r01.json'
OBSERVATIONS=TRANSITION/'transition_native_observations.r01.json'
INDEPENDENT=TRANSITION/'transition_independent_redecode.r01.json'
RESEARCH=REPO/'config/source_evidence_research_notes_20261210.json'
DRAFT=REPO/'docs/model_audit/nldas_scientific_cohort_inquiry_20261210.md'
EXPECTED_OBSERVATIONS='46e43b9c1f3cd04483b9c896896808967ef6cacf1c08072398d5a535ad832070'
EXPECTED_INDEPENDENT='86441fb8820ee694c0aa52ea892433719bf45a7afb34b02d4425c7dd26b22daa'
EXPECTED_C1C3='e4f7dd4161b917e6915c2039ab8e1573e84cbb35d6aab70789404e1680e28162'
EXPECTED_PRIOR_VIEW='fd2ce24037bfc1e0be17f75bef725e653f9996dc99d4234daf02d9f305b67e53'
EXPECTED_GLOFAS='19db46835d263782c0399f4cdf2424e76dc033f7b2e95638c4e771b7cd406a7e'
CRITERIA=('physical_status','attribution_status','numerical_edition_status','publication_status')
PARITY='NOT_ASSESSED_NO_BOUNDARY_NATIVE_REFERENCES'
require=resources.require


def identity(path):return resources.identity(path)


def read(path,sha=None):
    ref=identity(path)
    require(sha is None or ref['sha256']==sha,'Frozen evidence identity changed')
    return json.loads(Path(path).read_bytes()),ref


def checked(ref):
    require(identity(ref['path'])==ref,'Bound evidence changed')
    return Path(ref['path']).read_bytes()


def native_message_hashes(ref):
    raw=checked(ref);at=0;found=[]
    while at<len(raw):
        require(len(raw)-at>=20 and raw[at:at+4]==b'GRIB' and raw[at+7]==2,'Complete retained GRIB2 framing required')
        size=int.from_bytes(raw[at+8:at+16],'big')
        require(size>=20 and at+size<=len(raw) and raw[at+size-4:at+size]==b'7777','Truncated retained GRIB2 message')
        found.append(hashlib.sha256(raw[at:at+size]).hexdigest());at+=size
    return found


def validate_soil_header(header):
    expected=dict(centre=7,subCentre=0,edition=2,tablesVersion=2,localTablesVersion=1,
        discipline=2,parameterCategory=0,parameterNumber=192,topLevel=0.0,bottomLevel=0.1,
        units='Proportion',stepType='instant',startStep=6.0,endStep=6.0)
    require(all(header.get(k)==v for k,v in expected.items()),'Liquid/depth/operator/unit/parameter substitution refused')
    return {k:header[k] for k in expected}


def c2_quantity_review(observations=OBSERVATIONS,independent=INDEPENDENT,prior_claim=C1C3):
    old,oldref=read(prior_claim,EXPECTED_C1C3)
    require(old['physical_product_interpretation_supported'] is True and old['C2_transition_native_sample_qualified'] is False
        and old['exact_parent_export_conversion_lineage']=='UNKNOWN' and old['source_adopted'] is False,
        'Exact C1/C3-only product interpretation required')
    a,aref=read(observations,EXPECTED_OBSERVATIONS);b,bref=read(independent,EXPECTED_INDEPENDENT)
    require(a['all_expected_messages_qualified'] is True and len(a['observations'])==8 and b['passed'] is True
        and b['native_messages']==8 and len(b['observations'])==8,'Eight actual independent structural samples required')
    native_refs={};soil=[];all_headers=[]
    for row in a['observations']:
        ref=row['source_export_identity'];native_refs[ref['path']]=ref
        require(row['message_sha256'] in native_message_hashes(ref),'Observed message absent from bound native export')
        matching=[x for x in b['observations'] if x['sample_id']==row['sample_id'] and x['variable']==row['variable']]
        require(len(matching)==1 and matching[0]['message_sha256']==row['message_sha256']
            and matching[0]['reference_utc']==row['time']['reference_utc'] and matching[0]['valid_utc']==row['time']['valid_utc']
            and matching[0]['value']==row['point']['value'],'Actual observations disagree with independent structural decode')
        if row['variable']!='soil':continue
        header=validate_soil_header(row['headers'])
        all_headers.append(dict(sample_id=row['sample_id'],dataset=row['dataset'],reference_utc=row['time']['reference_utc'],
            valid_utc=row['time']['valid_utc'],message_sha256=row['message_sha256'],source_export=ref,
            selected_headers=header))
        if row['sample_id'] in ('year_start_after','march_before'):
            require(row['dataset']=='d094001' and row['announced_operational_timing']=='before_announced_operational_handoff'
                and row['operational_model_ancestry']=='UNKNOWN' and row['original_monthly_parent_identity']=='UNKNOWN',
                'C2 structural sample must not silently establish stream/parent ancestry')
            soil.append(all_headers[-1])
    require(len(native_refs)==6 and len(all_headers)==4 and len(soil)==2,'Exact six exports/four soil/two C2 sample scope required')
    for proof in old['pinned_NOAA_source_evidence']:checked(proof['identity'])
    return dict(kind='supporting_scoped_cfs_C2_soil_quantity_review_v1',
        status='DOCUMENTED_TOTAL_WATER_PRODUCT_INTERPRETATION_SUPPORTED_FOR_TWO_RETAINED_C2_SAMPLES',
        source=identity(Path(__file__).resolve()),prior_C1_C3_claim=oldref,transition_observations=aref,independent_structural_decode=bref,
        complete_native_exports=list(native_refs.values()),structural_messages_already_checked=8,
        soil_structural_samples_already_checked=4,C2_soil_samples_reviewed=soil,
        native_parameter_layer_operator_supported=True,
        documented_product_quantity='Total volumetric soil water, liquid plus frozen, native0-0.1m layer',
        product_interpretation_basis='Same declared NCEP SOILW identifier versus distinct SOILL and previously accepted pinned NOAA/Noah product semantics',
        pinned_source_context=old['pinned_NOAA_source_evidence'],primary_quantity_references=old['primary_references'],
        exact_C2_deployed_executable_proven=False,exact_parent_export_conversion_lineage='UNKNOWN',
        C2_original_operational_or_parallel_stream_ancestry='UNKNOWN',C2_whole_cohort_qualified=False,
        native_structural_checks_repeated=False,native_decoder_runs=0,
        historical_numerical_edition_qualified=False,historical_publication_qualified=False,
        source_stability_assumption_adopted=False,original_register_modified=False,
        source_adopted=False,network_requests=0,model_fits_started=0,fitting_authorized=False,article_changed=False)


def diagnostic_boundaries():
    context,context_ref=read(PR44/'control/history_independent_closeout.r01.json')
    require(context['status']=='PASS' and context['hourly_values_checked']==2678
        and context['daily_variable_partitions_checked']==112 and context['cumulative_attempts']==7
        and context['native_parity_assessment']==PARITY and context['boundary_native_reference_count']==0
        and context['source_adopted'] is False,'Exact completed boundary closeout required')
    refs=[context_ref]
    for row in context['replays']:
        require(row['status']=='PASS' and row['native_parity_assessment']==PARITY and row['boundary_native_reference_count']==0,
            'Boundary closeout overstates native parity')
        for key in ('producer_receipt','preserved_independent_replay'):
            checked(row[key]);refs.append(row[key])
    require(len(refs)==5,'Two boundary source/replay pairs required')
    return refs


def glofas_documentary_claim(path,prior_view):
    data,ref=read(path,EXPECTED_GLOFAS)
    scope=data['scope']
    require(data['kind']=='glofas_minor_release_documentary_scope_v1' and data['status']=='PASS_DOCUMENTARY_SCOPE'
        and data['root_review_approved'] is True and data['prior_source_view']==prior_view,
        'Reviewed GloFAS claim must bind the same prior source view')
    require(scope==dict(minor_boundary='v3.3_to_v3.4',study_origin='2022-12-14',native_quantity='dis24',
        documentary_no_modelling_or_data_production_change=True,exact_UI_release_cycle_established=False,
        exact_UI_cycle_alone_does_not_establish_numerical_discontinuity=True),
        'Exact minor-release materiality scope required')
    require(data['numerical_edition_status']==data['publication_status']=='UNKNOWN'
        and all(data[k] is False for k in ('complete_consumed_support','source_adopted','fitting_authorized','original_register_overwritten'))
        and data['model_fits_started']==data['scientific_source_requests']==0,
        'Minor-release document cannot promote file edition/publication or adoption')
    observations=json.loads(checked(data['primary_observations']))
    require(observations['kind']=='glofas_minor_release_primary_observations_v1'
        and observations['minor_release']['documented_modelling_or_data_production_change'] is False
        and observations['minor_release']['exact_release_UTC_cycle_established'] is False
        and data['current_entry_access']['global_unavailability_established'] is False,
        'Documentary observation scope differs')
    return data,ref


def updated_view(c2_ref,glofas_claim=None):
    old,oldref=read(PRIOR_VIEW,EXPECTED_PRIOR_VIEW)
    require(old['kind']=='scoped_source_evidence_view_v1' and old['schema_version']==1 and len(old['profiles'])==15
        and old['origin_count']==51 and old['shared_closing_groups']==22 and old['source_origin_rows']==102
        and old['hydrological_criterion_instances']==408 and old['diagnostic_only'] is True
        and old['accepted_for_model_inputs'] is False and old['accepted_source_decisions']==[],
        'Exact PR44 diagnostic source-view scope required')
    require(dict(Counter(old['origin_roles'].values()))==dict(calibration=21,separation=3,assessment=23,illustration=4),
        'Registered roles changed')
    c2=json.loads(checked(c2_ref));require(c2['C2_whole_cohort_qualified'] is False and len(c2['C2_soil_samples_reviewed'])==2,
        'Narrow C2 review required')
    view=copy.deepcopy(old);boundaries=diagnostic_boundaries()
    for name in ('nldas_fora_rainf_prefix','nldas_noah_soil0_10_prefix'):
        view['profiles'][name]['evidence']+=boundaries
        view['profiles'][name]['new_boundary_scope']=dict(periods=['1993-01-01/1993-01-31','2020-09-01/2020-09-25'],
            hourly_and_daily_support_checked=True,full_prefix_prepared=False,native_parity_assessment=PARITY,
            boundary_native_reference_count=0,historical_edition_or_publication_inferred=False)
    for name in ('cfs_d093001_ppt','cfs_d093001_soil','cfs_d094001_ppt','cfs_d094001_soil'):
        p=view['profiles'][name];p['evidence']+=[c2['transition_observations'],c2['independent_structural_decode']]
        p['transition_scoped_evidence']=dict(shared_transition_packet_structural_messages=8,
            shared_transition_packet_soil_samples=4,matching_collection_quantity_samples=1 if 'd093001' in name else 3,
            no_repeat_native_requests_or_decoding=True,whole_cohort_qualification=False)
    view['profiles']['cfs_d094001_soil']['evidence'].append(c2_ref)
    view['profiles']['cfs_d094001_soil']['C2_quantity_scope_update']=dict(supporting_review=c2_ref,
        product_interpretation_supported_for_two_samples=True,exact_parent_export_ancestry='UNKNOWN',
        numerical_edition_and_publication_inferred=False,
        original_broad_C2_qualified_flag_remains_false=True)
    conversion=[]
    for name in ('execution.receipt.json','readback.json'):
        data,ref=read(PR44/'conversion/final_origin_r01'/name);conversion.append(ref)
        require(data.get('status')=='PASS','Completed final-origin typed adapter required')
    for name in ('gefs_future_ppt','gefs_future_soil'):
        view['profiles'][name]['evidence']+=conversion
        view['profiles'][name]['typed_composite_reader_checked']=True
    glofas_ref=None
    if glofas_claim is not None:
        glofas,glofas_ref=glofas_documentary_claim(glofas_claim,oldref)
        for name in ('glofas_history','glofas_future'):
            view['profiles'][name]['evidence']+=[glofas_ref,glofas['primary_observations']]
            view['profiles'][name]['minor_release_scoped_interpretation']=dict(
                v3_4_modelling_or_data_production_change_documented=False,
                exact_UI_cycle_alone_is_numerical_discontinuity_requirement=False,
                actual_file_edition_and_publication_still_required=True)
        view['profiles']['glofas_future']['current_entry_access_notice']=glofas['current_entry_access']
        # Preserve the unresolved UI date, but remove its misleading generic name.
        future=view['profiles']['glofas_future']['scope']
        future['unresolved_UI_release_cycle']=future.pop('unresolved_release_cycle')
    view.update(created_utc=datetime.now(timezone.utc).isoformat(),source=identity(Path(__file__).resolve()),evidence_revision='r02',
        supersedes=oldref,new_evidence_refs=dict(nldas_boundaries=boundaries,C2_quantity_review=c2_ref,GEFS_final_reader=conversion),
        no_existing_artifact_rewritten=True,source_adopted=False,network_requests=0,model_fits_started=0,fitting_authorized=False)
    if glofas_ref is not None:view['new_evidence_refs']['GloFAS_minor_release']=glofas_ref
    require(view['recipes']==old['recipes'] and view['origin_roles']==old['origin_roles'],'Recipe or role protocol changed')
    for name,p in view['profiles'].items():
        require(p['accepted_for_model_inputs'] is False and p['complete_consumed_support'] is False
            and p['accepted_source_decisions']==[] and all(p[k]==old['profiles'][name][k] for k in CRITERIA),
            'Scoped evidence cannot automatically change source dispositions')
    return view


def decision_packet(view_ref,c2_ref):
    view=json.loads(checked(view_ref));notes,notes_ref=read(RESEARCH)
    require(notes['kind']=='finite_primary_source_research_observations_v1' and notes['scientific_data_requests']==0
        and notes['provider_messages_sent']==0 and notes['no_new_positive_historical_edition_or_publication_record_recovered'] is True,
        'Finite primary-document scope required')
    ids=view['recipes']['nldas_prefix_gefs_recent']['required_profile_ids'];require(len(ids)==11,'Default source union changed')
    rows=[dict(profile_id=name,scientific_status={k:view['profiles'][name][k] for k in CRITERIA},
        complete_consumed_support=False,accepted_for_model_inputs=False) for name in ids]
    return dict(kind='finite_source_evidence_decision_packet_v1',status='SCIENTIFIC_SOURCE_DECISIONS_REMAIN_REQUIRED',
        source=identity(Path(__file__).resolve()),source_view=view_ref,C2_scoped_review=c2_ref,primary_research_notes=notes_ref,
        scientific_inquiry_draft=identity(DRAFT),default_required_profiles=rows,
        glofas_documentary_scope=view['new_evidence_refs'].get('GloFAS_minor_release'),
        scoped_physical_progress='Two retained C2 soil messages now support documented total-water product interpretation; full parent/cohort eligibility remains unresolved',
        minor_release_requirement_disposition='Exact Dec14 UI cycle alone is not a numerical-discontinuity requirement' if
            'GloFAS_minor_release' in view['new_evidence_refs'] else 'Not assessed by this packet',
        legacy_GloFAS_delivery_option=dict(
            scope='Forecast versions2.1/3.1 withdrawn from the current EWDS entry; not global destruction or historical-product withdrawal',
            route='Official Model Output documentation offers an ECMWF support ticket for FTP/ecBox delivery',
            new_explicit_contact_instruction_required=True,contact_or_legacy_retrieval_attempted=False,
            retained_sources_preserved=True) if 'GloFAS_minor_release' in view['new_evidence_refs'] else None,
        no_positive_historical_edition_or_publication_decision_created=True,
        minimum_sufficient_cohort_evidence=['Actual product/field and consumed period',
            'Identified numerical/processing cohort with candidate ancestry and relevant corrections',
            'Authoritative publication/access upper bound before each consuming origin deadline'],
        not_required=['Per-hour historical checksums','Obsolete deployed executable','Guarantees against every hypothetical revision'],
        source_qualification_acquisition_admission_complete_input_acceptance_are_distinct=True,
        finite_leads=[dict(id='nldas_scientific_construction_contact',kind='DISTINCT_REVIEWABLE_INQUIRY',
            question='Candidate FORA/NOAH prefix correspondence to science available by2021-01-23T23:59UTC and known later replacements',
            official_contact_evidence=[x for x in notes['observations'] if x['id'] in ('nasa_scientific_contact','nasa_noaa_nldas_scientists')],
            draft=identity(DRAFT),send_authorized=False,send_requires_new_explicit_instruction=True,
            stopping_rule='Assess one substantive cohort answer; absent record becomes explicit evidence limit, not a reason to repeat original-file recovery'),
            dict(id='ncar_existing_DATAHELP_6314',kind='EXISTING_REQUEST_AWAITING_SUBSTANTIVE_RESPONSE',
                question='Exact C1/C2/C3 candidate-parent/export ancestry, revisions/custody semantics and pre-origin release bound',
                duplicate_message_proposed=False,stopping_rule='Evaluate substantive response against only the named cohort scope; acknowledgement alone is not a source pass'),
            dict(id='retained_parent_and_export_records',kind='OFFLINE_CUSTODY_CORRESPONDENCE_REVIEW',
                question='Do retained request/job/parent records bind the gdas subset exports to the consumed cdas1 parents and a released cohort?',
                stopping_rule='A filename/process code without identified parent ancestry is inconclusive; no generic archive search or repeated transition sampling')],
        exhausted_or_nondiscriminating_routes=[dict(id='nasa_original_GRIB_recovery',disposition='ANSWERED_UNAVAILABLE_POLICY_ALREADY_AMENDED'),
            dict(id='present_day_value_probes_as_publication_proof',disposition='NOT_DISCRIMINATING'),
            dict(id='NCEI2016_additional_perturbed_CFS_forecast_members',disposition='DIFFERENT_SOURCE_SCOPE_NOT_PREFIX_CERTIFICATION')],
        alternatives=[dict(choice='QUALIFIED_NLDAS_PREFIX',condition='Positive prefix cohort/publication evidence',
                remaining='Prospective acquisition budget, complete support and independent first-origin checks'),
            dict(choice='QUALIFIED_CFS_PREFIX',condition='Cohort/parent/release criteria close for required C1/C2/C3 quantities',
                remaining='Separate compatible physical-source recipe, seam and acquisition pricing'),
            dict(choice='OTHER_COMPATIBLE_ARCHIVE',condition='Identified archive with recoverable provenance and matching physical support',
                remaining='Source-specific quantity/day/edition/availability review; ERA5/PRISM are not automatic solutions'),
            dict(choice='EXPLICIT_RETROSPECTIVE_EDITION_ASSUMPTION',condition='Owner explicitly changes historical-availability protocol',
                remaining='State exact affected prefix and assumptions; do not label reconstructed editions as originally issued'),
            dict(choice='NARROWER_QUALIFIED_SCOPE',condition='The new scope actually removes the unsupported consumed dependency',
                remaining='Dropping some origins alone does not remove the historical prefix shared by all51')],
        numerical_controls_selected=False,source_adopted=False,full_history_acquisition_authorized=False,
        scientific_data_requests=0,provider_messages_sent=0,model_fits_started=0,fitting_authorized=False,article_changed=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write',action='store_true')
    p.add_argument('--glofas-claim',type=Path);args=p.parse_args()
    c2=c2_quantity_review()
    if not args.write:
        print(json.dumps(dict(status=c2['status'],C2_samples=len(c2['C2_soil_samples_reviewed']),scientific_data_requests=0,
            source_adopted=False,provider_messages_sent=0)));return
    with resources.packet_lock():
        resources.guard(256*1024,packet='evidence')
        c2_ref=resources.save(resources.ROOT/'evidence/cfs_C2_quantity_review.r01.json',c2,packet='evidence')
        view_ref=resources.save(resources.ROOT/'evidence/source_evidence_view.r02.json',updated_view(c2_ref,args.glofas_claim),packet='evidence')
        decision=decision_packet(view_ref,c2_ref)
        decision_ref=resources.save(resources.ROOT/'evidence/finite_source_decision.r01.json',decision,packet='evidence')
    print(json.dumps(dict(status=decision['status'],C2_review=c2_ref,source_view=view_ref,decision=decision_ref,
        scientific_data_requests=0,provider_messages_sent=0,model_fits_started=0)))


if __name__=='__main__':main()
