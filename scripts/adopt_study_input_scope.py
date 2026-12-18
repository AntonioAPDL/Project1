#!/usr/bin/env python3
"""Record the approved source scope without changing data or enabling fits."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path

from prepare_calibration_decision_packet import validate as validate_proposal
from qualify_precalibration import checked, need, read, ref, write

REPO = Path(__file__).resolve().parents[1]
DECISIONS = ['nwm_crosswalk', 'glofas_later_generations', 'gefs_public_stream', 'weather_transition']
UNAUTHORIZED = ['calibration_agreed', 'numeric_priors_selected', 'fitting_authorized',
    'full_history_fitting_authorized', 'reference_replacement', 'article_changed']


def approval_record(record):
    need(record['kind'] == 'owner_source_scope_approval_v1' and
         record['answer'] == 'Adopt all four recommendations (Recommended)' and
         record['approved_decisions'] == DECISIONS and
         all(record[k] is False for k in UNAUTHORIZED), 'SOURCE_APPROVAL_SCOPE_MISMATCH')
    checked(record['proposal'])
    proposal = validate_proposal(read(record['proposal']['path']))
    for item in proposal['evidence']:
        checked(item)
    need([x['id'] for x in proposal['source_dispositions']] == DECISIONS,
         'APPROVED_PROPOSAL_DECISIONS_CHANGED')
    return proposal


def origin_register(proposal):
    return [dict(origin=x['origin'], planned_role=x['role'], season=x['season'],
        nwm_calendar_version=x['nwm_calendar_version'],
        input_scope_accepted=x['proposed_primary_included'],
        primary_input_eligible=x['proposed_primary_included'],
        exclusion_reason=x['proposed_exclusion_reason'], production_fit_ready=False)
        for x in proposal['origins']]


def summary(rows):
    included = [x for x in rows if x['primary_input_eligible']]
    return dict(catalogue_origins=len(rows), input_scope_accepted_origins=len(included),
        excluded_origins=[x['origin'] for x in rows if not x['primary_input_eligible']],
        accepted_planned_role_counts=dict(Counter(x['planned_role'] for x in included)),
        accepted_planned_assessment_seasons=dict(Counter(x['season'] for x in included
            if x['planned_role'] == 'assessment')),
        planned_roles_are_not_calibration_protocol_approval=True)


def validate(release, verify_references=True):
    need(release['kind'] == 'adopted_study_input_scope_v1' and
         release['status'] == 'SOURCE_SCOPE_ADOPTED_CALIBRATION_PENDING' and
         release['source_adopted'] is True and release['production_fit_ready'] is False and
         all(release[k] is False for k in UNAUTHORIZED), 'ADOPTION_SCOPE_PROMOTED')
    checked(release['approval'])
    proposal = approval_record(read(release['approval']['path']))
    need(release['proposal'] == read(release['approval']['path'])['proposal'],
         'APPROVAL_PROPOSAL_IDENTITY_MISMATCH')
    need(release['origins'] == origin_register(proposal) and
         release['summary'] == summary(release['origins']), 'ACCEPTED_CALENDAR_CHANGED')
    expected = deepcopy(proposal['source_dispositions'])
    for item in expected:
        item['status'] = 'ADOPTED_WITH_STATED_LIMITATIONS'
    need(release['source_dispositions'] == expected, 'APPROVED_ASSUMPTIONS_CHANGED')
    need(release['strict_historical_publication_reconstructed'] is False and
         release['automatic_weather_rescaling'] is False and
         release['data_values_changed'] is False and release['excluded_data_deleted'] is False and
         release['existing_gap_fills_and_quality_masks_preserved'] is True and
         release['model_fits_started'] == 0 and release['network_requests'] == 0,
         'UNSUPPORTED_EVIDENCE_OR_DATA_CHANGE')
    need(release['effective_input_definition'] == 'base numerical release + retrospective history policy + selected GloFAS spatial overlay',
         'EFFECTIVE_INPUT_DEFINITION_CHANGED')
    if verify_references:
        need(release['bindings']['base_numerical_release'] in proposal['evidence'],
             'UNAPPROVED_BASE_RELEASE')
        for item in release['bindings'].values():
            checked(item)
        base = read(release['bindings']['base_numerical_release']['path'])
        spatial = read(release['bindings']['glofas_spatial_handoff']['path'])
        policy = read(release['bindings']['retrospective_history_policy']['path'])
        maps = read(release['bindings']['effective_model_input_checks']['path'])
        paired = read(release['bindings']['glofas_selected_arrays']['path'])
        need(set(base['origins']) == {x['origin'] for x in release['origins']} and
             base['source_adopted'] is False and
             spatial['selected_cell'] == [37.05, -122.15] and
             spatial['paired_inputs'] == release['bindings']['glofas_selected_arrays'] and
             maps['status'] == 'PASS' and maps['origin_views'] == 51 and
             maps['actual_model_mappings'] == 9 and
             {x['origin'] for x in maps['records']} == set(base['origins']) and
             all(x['selected_cell'] == [37.05, -122.15] for x in maps['records']) and
             maps['handoff'] == release['bindings']['glofas_spatial_handoff'] and
             paired['base_release'] == release['bindings']['base_numerical_release'] and
             policy['retrospective_history_assumption_accepted'] is True and
             policy['history_start'] == '1993-01-01' and
             policy['input_release'] == release['bindings']['base_numerical_release'],
             'EFFECTIVE_INPUT_CHAIN_MISMATCH')
    return release


def build(repo, approval):
    proposal = approval_record(read(approval))
    preparation = read(repo / 'config/current_input_preparation.json')
    bindings = dict(base_numerical_release=preparation['numerical_release'],
        retrospective_history_policy=preparation['retrospective_training_preparation']['policy'],
        glofas_spatial_handoff=preparation['glofas_spatial_preparation']['handoff'],
        effective_model_input_checks=preparation['glofas_spatial_preparation']['model_input_checks'])
    for item in bindings.values():
        checked(item)
    spatial = read(bindings['glofas_spatial_handoff']['path'])
    bindings.update(glofas_selected_arrays=spatial['paired_inputs'],
                    glofas_independent_readback=spatial['independent_readback'])
    need(bindings['base_numerical_release'] in proposal['evidence'], 'UNAPPROVED_BASE_RELEASE')
    dispositions = deepcopy(proposal['source_dispositions'])
    for item in dispositions:
        item['status'] = 'ADOPTED_WITH_STATED_LIMITATIONS'
    rows = origin_register(proposal)
    result = dict(kind='adopted_study_input_scope_v1',
        status='SOURCE_SCOPE_ADOPTED_CALIBRATION_PENDING', source_adopted=True,
        **{k: False for k in UNAUTHORIZED}, production_fit_ready=False,
        approval=ref(approval), proposal=read(approval)['proposal'], bindings=bindings,
        effective_input_definition='base numerical release + retrospective history policy + selected GloFAS spatial overlay',
        source_dispositions=dispositions, origins=rows, summary=summary(rows),
        strict_historical_publication_reconstructed=False, automatic_weather_rescaling=False,
        data_values_changed=False, excluded_data_deleted=False,
        existing_gap_fills_and_quality_masks_preserved=True,
        model_fits_started=0, network_requests=0)
    return validate(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approval', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--validate-release', type=Path,
                        help='Read and validate an existing adoption; write nothing')
    args = parser.parse_args()
    if args.validate_release:
        need(args.approval is None and args.output is None, 'VALIDATION_IS_READ_ONLY')
        release = validate(read(args.validate_release))
        print(release['status'])
        raise SystemExit(0)
    need(args.approval is not None and args.output is not None, 'APPROVAL_AND_OUTPUT_REQUIRED')
    need(not args.output.exists(), 'PRESERVE_EXISTING_ADOPTION_RECORD')
    release = build(REPO, args.approval)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write(args.output, release, exclusive=True)
    print(release['status'])
    print(release['summary'])
