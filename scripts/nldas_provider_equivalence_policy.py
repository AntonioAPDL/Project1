#!/usr/bin/env python3
"""Versioned NLDAS criterion amendment; never rewrites the original contract.

This small view applies one explicit owner decision. It is not a readiness
checker, scientific qualification, source adoption or acquisition permission.
"""
import argparse
from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01')
CONTRACT = REPOSITORY / 'config/weather_to_refit_mean_control_contract_20261209.json'
ASSESSMENT = RUNTIME / 'provider/assessment.json'
DECISION = RUNTIME / 'provider/equivalence.owner_decision.json'
CONTRACT_SHA256 = '9f4fff6b975dcc3c1f3e5e6b140b6d941c377dc016767481e413d5d590acaf06'
ASSESSMENT_SHA256 = '10c66ff3653e6b2b96bb47ac00e5a383cc05d989b265de2cd441d6c46c496486'
RESPONSE_SHA256 = '212fa25e7d9155a0be3dadd63c74a5104389b8daeb290869cdde427e15296f92'
POLICY_ID = 'nldas_provider_supported_equivalence_fixed_prefix_20261210_v1'
MESSAGE_REFERENCE = 'send_user_message_question_reply/request_user_input_async/call_9fdd0709681a4972926898a642ae0dcb/question0'
QUESTION = ('NASA confirms that the original GRIB files cannot be recovered. You previously chose '
            '“Require recovered original editions.” Should we replace that file-recovery requirement '
            'with a provider-supported equivalence criterion for the older NLDAS prefix '
            '(1993–September 25, 2020)? I recommend this revision: physical definitions and historical '
            'edition/publication evidence would still need to pass before adoption, and no fits would be authorized.')
ANSWER = 'Use provider-supported equivalence criterion (Recommended)'
SCOPE = {
    'valid_start_inclusive': '1993-01-01', 'valid_end_inclusive': '2020-09-25',
    'product_fields': [
        {'product': 'NLDAS_FORA0125_H', 'field': 'Rainf', 'quantity': 'total_precipitation'},
        {'product': 'NLDAS_NOAH0125_H', 'field': 'SoilM_0_10cm', 'quantity': 'total_soil_water_0_10cm'},
    ],
    'representation': 'NETCDF_2_0_CONVERTED_FROM_CORRESPONDING_GRIB_002',
}
PRESERVED_GATES = ['physical_quantity_spatial_temporal_qualification',
                   'historical_numerical_edition', 'historical_publication_by_cutoff']
MAXIMUM_INPUT_BYTES = 128 * 1024


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAXIMUM_INPUT_BYTES,
            'Bounded regular policy evidence required')
    raw = path.read_bytes()
    return dict(path=str(path.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_bound(path, expected_sha256=None):
    ref = identity(path)
    require(expected_sha256 is None or ref['sha256'] == expected_sha256, 'Policy evidence digest changed')
    return json.loads(Path(path).read_text()), ref


def original_lineage(contract_path=CONTRACT, assessment_path=ASSESSMENT):
    contract, contract_ref = read_bound(contract_path, CONTRACT_SHA256)
    require(contract['kind'] == 'weather_to_refit_stage_contract'
            and contract['settled_invariants']['older_nldas_edition_policy'] == 'recovered_original_editions_only'
            and contract['settled_invariants']['historical_publication_policy'] == 'reconstruct_original_availability',
            'Expected unchanged original study policy')
    declared = contract['decisions']['historical_edition_policy']['receipt']
    require(declared['root'] == 'repository', 'Original decision must retain its repository binding')
    prior, prior_ref = read_bound(REPOSITORY / declared['path'], declared['sha256'])
    require(prior_ref['bytes'] == declared['bytes'] and prior['status'] == 'approved'
            and prior['choice']['accepted_policy'] == 'recovered_original_editions_only'
            and prior['approval_basis']['quote'] == 'Require recovered original editions',
            'Original owner decision changed')
    assessment, assessment_ref = read_bound(assessment_path, ASSESSMENT_SHA256)
    require(assessment['kind'] == 'nldas_provider_response_scope_assessment_v1'
            and assessment['private_response_binding']['sha256'] == RESPONSE_SHA256
            and assessment['provider_claim_scope'] == 'SCIENCE_VALUES_OF_CONVERSION_FROM_CORRESPONDING_GRIB_FILES'
            and assessment['provider_supplied_reprocessing_provenance'] is False
            and assessment['provider_supplied_original_checksums'] is False
            and assessment['provider_supplied_historical_release_evidence'] is False,
            'Reviewed provider response or its claim scope is unbound')
    require(assessment['source_adopted'] is False and assessment['policy_modified'] is False
            and assessment['model_fits_started'] == 0, 'Earlier assessment was silently promoted')
    require(len(assessment['historical_prefix_candidates']) == 2, 'Wrong provider candidate scope')
    expected = {(row['product'], row['field']) for row in SCOPE['product_fields']}
    rows = assessment['historical_prefix_candidates']
    require({(row['product'], row['field']) for row in rows} == expected and
            all(row['valid_start_inclusive'] == SCOPE['valid_start_inclusive']
                and row['valid_end_inclusive'] == SCOPE['valid_end_inclusive']
                and row['historical_numerical_edition'] == row['historical_publication_by_cutoff'] == 'UNKNOWN'
                and row['original_edition_recovered_by_this_packet'] is False
                and row['policy'] == 'require_recovered_original_editions'
                for row in rows), 'Earlier scope or historical uncertainty changed')
    return contract, contract_ref, prior_ref, assessment_ref


def make_owner_decision(contract_path=CONTRACT, assessment_path=ASSESSMENT, *, recorded_at_utc=None):
    contract, contract_ref, prior_ref, assessment_ref = original_lineage(contract_path, assessment_path)
    stamp = recorded_at_utc or datetime.now(timezone.utc).isoformat()
    parsed = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    require(parsed.tzinfo is not None and parsed.utcoffset() is not None, 'Curation timestamp requires timezone')
    require(parsed.astimezone(timezone.utc).date() >= date(2026, 12, 10), 'Decision record predates the received answer')
    return dict(kind='nldas_provider_supported_equivalence_owner_decision_v1', schema_version=1,
        status='approved_criterion_change_only', policy_id=POLICY_ID, root_review_approved=True,
        decision_recorded_at_utc=stamp, timestamp_meaning='CURATION_TIME_NOT_USER_MESSAGE_TIMESTAMP',
        approval_basis=dict(authority='user', message_reference=MESSAGE_REFERENCE, question=QUESTION, answer=ANSWER),
        base_contract=contract_ref, superseded_original_decision=prior_ref,
        provider_assessment=assessment_ref, private_provider_response_sha256=RESPONSE_SHA256,
        scope=deepcopy(SCOPE), amendment=dict(file_recovery_criterion_superseded=True,
            effective_criterion='provider_supported_equivalence_for_fixed_prefix',
            historical_numerical_edition_requirement_waived=False,
            historical_publication_requirement_waived=False,
            physical_definition_requirement_waived=False),
        preserved_gate_status={name: 'UNKNOWN' for name in PRESERVED_GATES},
        preserved_contract_id=contract['contract_id'], original_contract_rewritten=False,
        original_assessment_rewritten=False, registered_origin_roles_changed=False,
        source_adopted=False, source_qualification_inferred=False,
        full_history_acquisition_authorized=False, network_requests_authorized=False,
        input_release_accepted=False, fitting_authorized=False, reference_replacement_authorized=False)


def effective_policy_view(decision_path=DECISION, contract_path=CONTRACT, assessment_path=ASSESSMENT):
    decision, decision_ref = read_bound(decision_path)
    expected = make_owner_decision(contract_path, assessment_path,
                                  recorded_at_utc=decision['decision_recorded_at_utc'])
    require(decision == expected, 'Explicit scoped owner decision differs from reviewed amendment')
    return dict(kind='nldas_provider_supported_equivalence_policy_view_v1', schema_version=1,
        policy_id=POLICY_ID, owner_decision=decision_ref, base_contract=decision['base_contract'],
        original_decision_preserved=decision['superseded_original_decision'],
        provider_assessment_preserved=decision['provider_assessment'],
        effective_policy=dict(older_nldas_edition_policy='provider_supported_equivalence_for_fixed_prefix',
            scope=deepcopy(SCOPE), file_recovery_requirement='SUPERSEDED_WITHIN_SCOPE_ONLY',
            outside_scope_policy='recovered_original_editions_only',
            provider_format_evidence='DOCUMENTARILY_SUPPORTED_FOR_CORRESPONDING_EDITION',
            remaining_required_qualification={name: 'UNKNOWN' for name in PRESERVED_GATES}),
        adapter_source=identity(__file__),
        application='SCOPED_OVERLAY_ONLY;LEGACY_CONTRACT_AND_CHECKER_PRESERVED',
        legacy_readiness_result_under_amended_policy_recomputed=False,
        source_acceptance='HOLD_PENDING_SEPARATE_SCIENTIFIC_QUALIFICATION',
        original_contract_rewritten=False, source_adopted=False,
        input_release_accepted=False, network_requests_authorized=False,
        full_history_acquisition_authorized=False, fitting_authorized=False,
        model_fits_started=0, article_changed=False)


def candidate_policy(view, product, field, valid_start, valid_end):
    require(view['kind'] == 'nldas_provider_supported_equivalence_policy_view_v1'
            and view['source_adopted'] is False and view['network_requests_authorized'] is False,
            'Verified preparation-only policy view required')
    start, end = date.fromisoformat(valid_start), date.fromisoformat(valid_end)
    require(start <= end, 'Reversed candidate dates')
    pairs = {(row['product'], row['field']) for row in SCOPE['product_fields']}
    applies = ((product, field) in pairs and date.fromisoformat(SCOPE['valid_start_inclusive']) <= start
               and end <= date.fromisoformat(SCOPE['valid_end_inclusive']))
    return dict(effective_criterion=('provider_supported_equivalence_for_fixed_prefix' if applies
                                    else 'recovered_original_editions_only'), amendment_applies=applies,
                historical_numerical_edition='UNKNOWN', historical_publication_by_cutoff='UNKNOWN',
                physical_definition_qualification='UNKNOWN', source_acceptance='HOLD',
                network_request_authorized=False, fitting_authorized=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['propose-decision', 'view'])
    parser.add_argument('--contract', type=Path, default=CONTRACT)
    parser.add_argument('--assessment', type=Path, default=ASSESSMENT)
    parser.add_argument('--decision', type=Path, default=DECISION)
    args = parser.parse_args()
    result = (make_owner_decision(args.contract, args.assessment) if args.action == 'propose-decision'
              else effective_policy_view(args.decision, args.contract, args.assessment))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
