#!/usr/bin/env python3
"""Current preparation health from the explicit release pointer; no requests/fits."""
import argparse
import json
from pathlib import Path
import shutil

import prepare_common_input_successor as inputs


def check(pointer):
    pointer=Path(pointer);handoff=inputs.read(pointer)
    inputs.need(handoff['kind']=='current_common_input_preparation_v1' and
        handoff['fitting_authorized'] is False and handoff['model_fits_started']==0,
        'EXPLICIT_CURRENT_PREPARATION_POINTER_REQUIRED')
    release=inputs.load(handoff['numerical_release'])
    root=Path(handoff['numerical_release']['path']).parent
    verified=inputs.verify(root)
    for key in ('nwm_independent_readback','mapping_checks','source_guard_checks','calibration_decisions'):
        inputs.load(handoff[key])
    mapping=inputs.load(handoff['mapping_checks']);guards=inputs.load(handoff['source_guard_checks'])
    for reference in release['producer_sources']+mapping['code']+guards['code']:
        inputs.parent_reader.checked(reference)
    decisions=inputs.load(handoff['calibration_decisions'])
    native=inputs.load(handoff['nwm_independent_readback']);inputs.validate_nwm_report(native)
    inputs.need(mapping['status']=='PASS_INPUT_MAPPING_ONLY' and mapping['mapped_configurations']==918
        and guards['status']=='PASS_SOURCE_GUARDS' and guards['actual_loader_refusals']==102,
        'COMPLETE_CHANGED_INPUT_AND_SOURCE_CHECKS_REQUIRED')
    inputs.need(mapping['input_release']==handoff['numerical_release']
        and decisions['input_release']==handoff['numerical_release']
        and guards['source_view']==release['source_evidence_view']
        and guards['handoff']==inputs.ref(root/'handoff.json')
        and handoff['nwm_independent_readback']==inputs.load(release['nwm_numerical_completion'])['independent'],
        'RECEIPTS_MUST_BIND_THIS_EXACT_RELEASE')
    result=dict(status='PASS_CURRENT_NUMERICAL_PREPARATION_SOURCE_HELD',
        origins=51,nwm_forecast_origins=51,nwm_history_fill_days=1455,
        remaining_acquisition_objects=0,mapped_configurations=918,
        scientifically_accepted_full_bundles=verified['accepted_full_model_bundles'],
        source_acceptance_complete=False,calibration_protocol_frozen=False,
        calibration_decisions=handoff['calibration_decisions']['path'],
        retained_release=handoff['numerical_release']['path'],
        available_data_GiB=round(shutil.disk_usage(root).free/1024**3,2),
        acquisition_jobs_needed=0,model_fits_started=0,fitting_authorized=False,
        article_changed=False,network_requests_here=0)
    if 'glofas_spatial_preparation' in handoff:
        spatial=handoff['glofas_spatial_preparation']
        spec=inputs.load(spatial['handoff']);report=inputs.load(spec['paired_inputs'])
        independent=inputs.load(spec['independent_readback']);maps=inputs.load(spatial['model_input_checks'])
        decision=inputs.load(report['decision'])
        inputs.need(spec['kind']=='glofas_spatial_input_preparation_handoff_v1'
            and report['status']=='PASS_PAIRED_LOCAL_EXTRACTION' and independent['status']=='PASS'
            and independent['report']==spec['paired_inputs']
            and report['base_release']==handoff['numerical_release']
            and maps['handoff']==spatial['handoff'] and maps['status']=='PASS'
            and maps['origin_views']==51 and maps['actual_model_mappings']==9
            and report['selected_cell']==[37.05,-122.15]
            and decision['forecast_scores_used'] is False
            and len(report['history'])==2 and len(report['forecasts'])==51
            and spec['fitting_authorized'] is False and spec['source_adopted'] is False,
            'COMPLETE_BOUND_SPATIAL_PREPARATION_REQUIRED')
        for record in report['history']+report['forecasts']:
            inputs.parent_reader.checked(record['output'])
        for reference in maps['code']+[report['code'],independent['code'],
                                      independent['inherited_extractor'],decision['code']]:
            inputs.parent_reader.checked(reference)
        result.update(base_glofas_cell=report['old_cell'],prepared_glofas_cell=report['selected_cell'],
            glofas_spatial_overlay_ready=True,glofas_overlay_origin_views=maps['origin_views'],
            mapped_configurations_scope='BASE_RELEASE_EVIDENCE_REUSED',
            spatial_overlay_actual_model_maps=maps['actual_model_mappings'],
            effective_input_definition='Immutable base release plus explicit GloFAS spatial overlay',
            preparation_adapter=spec['adapter'],scientific_source_acceptance_inferred=False)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--pointer',type=Path,default=inputs.REPO/'config/current_input_preparation.json')
    p.add_argument('--require-accepted',action='store_true');args=p.parse_args()
    result=check(args.pointer);print(json.dumps(result,indent=2,sort_keys=True))
    if args.require_accepted and not result['source_acceptance_complete']:raise SystemExit(2)
