#!/usr/bin/env python3
"""Supporting scoped claims for the existing cohort register; no new gate system.

Accept a fixed geographic preparation candidate and documented soil quantity.
Do not infer matched model drainage, historical editions/publication, adoption,
new cell weights or authorization to fit from either claim.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

import replay_indexed_gauge_basin as verify
import shared_release_resources as resources

COMMON=resources.BASE/'common_input_release_20261209_r01'
MATRIX=COMMON/'source_qualification_20261210_r01/offline_handoff_r01/cohort_matrix.r01.json'
CONTEXT=resources.ROOT/'geography/current_basin_context.acceptance.r01.json'
INVENTORY=Path(__file__).parents[1]/'docs/model_audit/cfs_soil_export_eligibility_20261208.json'
FIXED_POINT=[37.05,-122.05]
FLAGS=dict(network_requests=0,model_fits_started=0,article_changed=False,
    reference_results_modified=False,source_adopted=False,
    historical_edition_certified=False,historical_publication_certified=False,
    production_weights_authorized=False,fitting_authorized=False)
PRIMARY=dict(
    river_mapping='https://confluence.ecmwf.int/spaces/CEMS/pages/242067529/Mapping%2Blocations%2Bonto%2BCEMS-Flood%2Briver%2Bnetworks',
    glofas_auxiliary='https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary%2BData',
    soilw='https://www.nco.ncep.noaa.gov/pmb/docs/grib2/grib2_doc/grib2_table4-2-2-0.shtml',
    soill='https://www.nco.ncep.noaa.gov/pmb/docs/grib2/grib2_doc/grib2_table4-2-2-3.shtml',
    noah='https://www.emc.ncep.noaa.gov/mmb/gcp/noahlsm/Noah_LSM_USERGUIDE_2.7.1.htm')


def matrix(path=MATRIX):
    ref=verify.identity(path);data=json.loads(verify.read_ref(ref))
    verify.require(data['kind']=='source_cohort_closing_matrix_v1'
        and data['shared_closing_groups']==len(data['cohorts'])==22
        and data['hydrological_criterion_instances']==408
        and sum(row['criterion_instances'] for row in data['cohorts'])==408,
        'Existing22group408instance register required')
    verify.require(data['source_adopted'] is False and data['source_eligible_pairs']==0
        and len(data['CFS_cells'])==6,'Register scientific scope changed')
    return data,ref


def geographic_claim(context,atlas,register_ref,cohorts):
    verify.require(context['accepted_current_gauge_associated_upstream_context'] is True
        and context['source_adopted'] is False and context['production_weights_authorized'] is False,
        'Scoped current basin context required')
    cells=atlas['candidates']
    verify.require(len(cells)==81 and atlas['status']=='OFFLINE_ATLAS_VERIFIED_PHYSICAL_CORRESPONDENCE_HELD',
        'Retained81cell atlas required')
    matches=[row for row in cells if row['contains_nominal_gauge']]
    channel=[row for row in cells if row['intersects_gauge_reach_anchor']]
    verify.require(len(matches)==len(channel)==1 and matches[0]==channel[0]
        and [matches[0]['latitude'],matches[0]['longitude']]==FIXED_POINT
        and [matches[0]['row'],matches[0]['column']]==[4,4]
        and matches[0]['ldd'] is not None, 'Frozen gauge-footprint candidate changed or ambiguous')
    selected=matches[0]
    diagnostic=next(row for row in context['known_retained_routing_footprint_diagnostics']
        if row['role']=='FROZEN_GAUGE_FOOTPRINT_CELL')
    verify.require(diagnostic['native_upstream_area_km2']==selected['upstream_area_km2'],
        'Retained native upstream area differs')
    return dict(kind='supporting_scoped_geographic_candidate_claim_v1',
        status='FIXED_GEOGRAPHIC_PREPARATION_CANDIDATE_RETAINED_WITH_DRAINAGE_MISMATCH_FLAG',
        related_existing_cohort_register=register_ref,
        related_existing_source_groups=[{k:row[k] for k in ('source','component','criterion')}
            for row in cohorts if row['source']=='glofas_discharge'],
        existing_register_overwritten=False,existing_edition_publication_claims_promoted=False,
        retained_preparation_candidate_latitude_longitude=FIXED_POINT,
        rule='Preserve frozen geographic cell containing gauge and uniquely intersecting retained gauge-linked channel footprint',
        candidate_replaced=False,new_weights_assigned=False,
        static_atlas= context['retained_atlas'],current_context=verify.identity(CONTEXT),
        native_cell_area_km2=selected['upstream_area_km2'],
        accepted_current_observed_basin_area_km2=context['current_basin_area_km2'],
        relative_area_difference=diagnostic['relative_native_area_difference'],
        drainage_mismatch_flag=True,
        exact_observed_model_catchment_equality_required_for_statistical_correction=False,
        equality_requirement_disposition='NOT_A_NECESSARY_MODEL_OR_PREPARATION_CONDITION',
        same_glofas_mainstem_proven=False,
        channel_evidence_scope='Unique footprint intersection with671m retainedNHDgauge-linked segment; not proof of nativeGloFASmainstem identity',
        production_static_edition_certified=False,
        incomplete_native_routing_frontier=selected['routing']['missing_frontier'],
        preparation_permission='Retain fixed candidate for input organization and later eligible historical diagnostics; no final product adoption',
        interpretation='Geographically specified hydrological predictor; statistical correction does not require exact contributing-polygon equality',
        later_check='Investigate gross hydrograph timing/river incompatibility using eligible training-only records; do not select cells from assessment scores',
        primary_references={k:PRIMARY[k] for k in ('river_mapping','glofas_auxiliary')},**FLAGS)


def validate_soil_header(header):
    expected=dict(centre=7,subCentre=0,edition=2,tablesVersion=2,localTablesVersion=1,
        discipline=2,parameterCategory=0,parameterNumber=192,topLevel=0.0,bottomLevel=0.1,
        units='Proportion',stepType='instant',startStep=6.0,endStep=6.0)
    verify.require(all(header.get(key)==value for key,value in expected.items()),
        'NativeNCEP SOILW0-0.1m instantaneous proportion required; liquid/depth/operator substitutions refused')


def grib_message_identities(refs):
    """Bind selected decoded headers to complete retained GRIB2 message bytes."""
    result=set()
    for ref in refs:
        raw=verify.read_ref(ref);offset=0
        while offset<len(raw):
            verify.require(len(raw)-offset>=16 and raw[offset:offset+4]==b'GRIB' and raw[offset+7]==2,
                'Complete nativeGRIB2 framing required')
            length=int.from_bytes(raw[offset+8:offset+16],'big')
            verify.require(length>=20 and offset+length<=len(raw)
                and raw[offset+length-4:offset+length]==b'7777','Truncated nativeGRIB2 message')
            result.add(hashlib.sha256(raw[offset:offset+length]).hexdigest());offset+=length
    return result


def soil_claim(inventory,register_ref):
    inspection_ref=inventory['retained_native_headers']['inspection']
    inspection=json.loads(verify.read_ref(inspection_ref))
    selected=inventory['retained_native_headers']['selected_soil_messages']
    verify.require({row['dataset'] for row in selected}=={'d093001','d094001'} and len(selected)==2,
        'Exact early and modern native sample set required')
    samples=[];native_refs=[]
    for selected_row in selected:
        validate_soil_header(selected_row['headers'])
        report=next(row for row in inspection['reports']
            if row['dataset']==selected_row['dataset'] and row['variable']=='soil')
        obs=[row['observation'] for row in report['observations'] if row['exact_target_time']]
        verify.require(len(obs)==1 and obs[0]['message_sha256']==selected_row['message_sha256'],
            'Selected header/message identity differs from retained inspection')
        native_refs.extend(report['source_files'])
        verify.require(selected_row['message_sha256'] in grib_message_identities(report['source_files']),
            'Selected decoded message not found in native bytes')
        validate_soil_header(obs[0]['headers'])
        verify.require(all(obs[0]['headers'].get(k)==v for k,v in selected_row['headers'].items()),
            'Selected header summary differs from actual retained header')
        samples.append(selected_row)
    documents={row['id']:row for row in inventory['direct_document_evidence']}
    evidence=[]
    for name in ('cdas_sfc_drv_20200903','cdas_wrtsfc_20200903','cgrib2_params_20200903','cdas_tser_anl_20200903'):
        ref={k:documents[name][k] for k in ('path','bytes','sha256')}
        lines=verify.read_ref(ref).decode().splitlines()
        for anchor in inventory['source_anchors'][name]:
            verify.require(any(anchor['selector'] in lines[n-1] for n in anchor['lines']),
                'Pinned NOAA physical export/conversion source anchor changed')
        evidence.append(dict(id=name,identity=ref,url=documents[name]['url']))
    return dict(kind='supporting_scoped_cfs_soil_quantity_claim_v1',
        status='DOCUMENTED_PRODUCT_LEVEL_TOTAL_SOIL_QUANTITY_SUPPORTED_EXACT_PARENT_LINEAGE_HELD',
        related_existing_cohort_register=register_ref,
        related_existing_CFS_cells=[dict(cohort_id='C1',variable='soilm1'),dict(cohort_id='C3',variable='soilm1')],
        existing_register_overwritten=False,existing_edition_publication_claims_promoted=False,
        retained_inventory=verify.identity(INVENTORY),retained_inspection=inspection_ref,
        selected_native_messages=samples,complete_native_files= native_refs,pinned_NOAA_source_evidence=evidence,
        documented_product_quantity='Total volumetric soil water, liquid plus frozen, native0-0.1m layer',
        physical_product_interpretation_supported=True,
        inference_basis='NativeSOILW versus separateSOILL identifiers, archivedNCEPmodel/export/conversion semantics and documentedNoahSMC distinction',
        source_code_exactly_deployed_for_early_parent_proven=False,
        source_code_exactly_deployed_for_modern_parent_proven=False,
        exact_parent_export_conversion_lineage='UNKNOWN',
        all_cohort_native_messages_verified=False,
        C2_transition_native_sample_qualified=False,
        product_level_interpretation_does_not_imply_current_bytes_were_published_before_cutoffs=True,
        ordinary_physical_interpretation_does_not_require_recovered_deployed_executable=True,
        source_stability_assumption_adopted=False,
        primary_references={k:PRIMARY[k] for k in ('soilw','soill','noah')},**FLAGS)


def build():
    register,register_ref=matrix()
    context=json.loads(CONTEXT.read_bytes());verify.read_ref(context['retained_atlas'])
    atlas=json.loads(verify.read_ref(context['retained_atlas']))
    inventory=json.loads(INVENTORY.read_bytes())
    common=dict(recorded_utc=datetime.now(timezone.utc).isoformat(),source=verify.identity(__file__),
        root_review_decision='Retain fixed geographic preparationcandidate and support documented productquantity; no historical source adoption or changed edition/publication requirement')
    return (dict(geographic_claim(context,atlas,register_ref,register['cohorts']),**common),
        dict(soil_claim(inventory,register_ref),**common))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geographic-output',type=Path,required=True)
    parser.add_argument('--soil-output',type=Path,required=True)
    args=parser.parse_args();geographic,soil=build()
    resources.save(args.geographic_output,geographic,packet='geography')
    resources.save(args.soil_output,soil,packet='control')
    print(json.dumps(dict(geographic=geographic['status'],soil=soil['status'],network_requests=0),sort_keys=True))


if __name__=='__main__':main()
