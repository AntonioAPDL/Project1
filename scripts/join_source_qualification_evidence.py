#!/usr/bin/env python3
"""Append scoped preparation evidence to the existing candidate schema, offline."""
import copy
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
STAGE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_qualification_20261210_r01')
REPOSITORY=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPOSITORY/'scripts'))
import prepare_source_qualification_handoff as helper
import assess_mean_weather_release as validator


def build_candidate(parent, reports, refs):
    helper.require(len(parent['records'])==9,'Nine required first-origin rows must remain visible')
    for report in reports.values():
        helper.require(report['source_adopted'] is False and report['model_fits_started']==0,
                       'New preparation report cannot adopt sources or fit models')
    gauge=reports['usgs']
    helper.require(gauge['status']=='passed_interface_overlap_qualification' and
        gauge['additional_coverage_days']==0 and len(gauge['observations'])==2,
        'Gauge evidence must remain a two-day interface qualification')
    result=copy.deepcopy(parent)
    result['supersedes_candidate_register']=helper.PARENT_REFS['candidate']
    result['source_qualification_execution']=dict(kind='source_qualification_scoped_evidence_join_v1',
        reports=refs, qualified_source_release=False,
        first_origin_only=True, full_51_origin_readiness='Conservative separate matrix, not 51 complete bundles')
    for row in result['records']:
        helper.require(row['availability_by_cutoff_established'] is False and
            row['accepted_source_register_record'] is False,'Inherited unsupported source acceptance')
        source=row['source_id']
        if source=='usgs_discharge':
            row['native_support_evidence'].append(refs['usgs'])
            row['native_support_criteria']['modern_interface_overlap']='TWO_RETAINED_DAYS_194_EXACT_MATCHING_SAMPLES'
            row['blockers'].append('Modern interface is qualified on two overlap days; full eligible UTC history, historical publication and the legacy[91] quality meaning remain unresolved.')
        elif source=='nwm_discharge':
            row['native_support_evidence'].append(refs['nwm'])
            row['native_support_criteria']['versioned_metadata_discovery']='CATALOGUE_AND_README_CAPTURED_PRODUCTION_FILE_APPLICABILITY_UNKNOWN'
        elif source=='glofas_discharge':
            row['native_support_evidence'].append(refs['glofas'])
            row['native_support_criteria']['native_range_packet']='HELD_BEFORE_NATIVE_GET_NO_STRONG_ETAG'
        row['status']='held'
        helper.require(row['publication_evidence']==next(old['publication_evidence'] for old in parent['records']
            if old['source_id']==source),'Publication evidence must not be manufactured')
    helper.require(result['release_scope']==parent['release_scope'],'Release scope changed')
    return result


def execute(materialize=False):
    parent=helper.checked(helper.PARENT_REFS['candidate'])
    files=dict(usgs=STAGE/'usgs_r01/capture.r02/receipt.json',
        nwm=STAGE/'nwm_r01/receipt.r01.json',glofas=STAGE/'glofas_r01/receipt.json')
    refs={key:helper.identity(path) for key,path in files.items()}
    reports={key:json.loads(path.read_text()) for key,path in files.items()}
    candidate=build_candidate(parent,reports,refs)
    candidate['source_qualification_execution'].update(producer=helper.identity(__file__),
        cohort_matrix=helper.identity(STAGE/'offline_handoff_r01/cohort_matrix.r01.json'),
        origin_readiness=helper.identity(STAGE/'offline_handoff_r01/origin_readiness.r01.json'))
    raw=(json.dumps(candidate,sort_keys=True,separators=(',',':'))+'\n').encode()
    output=STAGE/'source_register_candidate.r06.json'
    reader=validator.Reader(dict(repository=Path('/data/muscat_data/jaguir26/project1_ucsc_phd'),runtime=STAGE.parent.parent))
    result=validator.source_register(candidate,candidate['release_scope'],reader)
    helper.require(result['status']=='HOLD' and result['established_source_origin_pairs']==0,
                   'Component schema validation must not promote the source release')
    if materialize:
        helper.resource_guard(len(raw)+8192)
        with output.open('xb') as stream:stream.write(raw)
    report=dict(kind='existing_candidate_register_component_validation_v1',
        candidate_materialized=materialize,
        candidate=helper.identity(output) if materialize else None,
        reconstructed_candidate_sha256=hashlib.sha256(raw).hexdigest(),
        reconstruction=dict(parent=helper.PARENT_REFS['candidate'],reports=refs,producer=helper.identity(__file__)),
        validator=helper.identity(validator.__file__),
        result=result,scope='Component schema only; current-reader byte-identity and source acceptance remain separate',
        network_requests=0,model_fits_started=0,source_adopted=False)
    payload=(json.dumps(report,separators=(',',':'))+'\n').encode()
    # This bounded local diagnostic uses the declared root reporting allocation.
    # It starts no acquisition and never materializes a consumable input bundle.
    # Actual hard ceilings still apply; materialization above retains the full
    # acquisition/terminal joint-reservation check.
    helper.resource_guard(len(payload)+4096,report_only=True)
    with (STAGE/'source_register_validation.r02.json').open('xb') as stream:stream.write(payload)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--materialize',action='store_true',help='Write the complete candidate only when its joint reservation fits')
    print(json.dumps(execute(parser.parse_args().materialize),sort_keys=True))
