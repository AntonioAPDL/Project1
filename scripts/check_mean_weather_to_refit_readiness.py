#!/usr/bin/env python3
"""Opt-in mean/control policy using the unchanged established stage evaluator.

This selects a versioned input policy, not a source, input release or fitting
approval. The legacy contract and evaluator retain their original behavior.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_ID = 'weather_to_refit_20261209_mean_control_v2'
LEGACY_SHA256 = 'fcc85d99b0799741d459421cd79d0dd4230e4c5125e5447bc63be2f13870169c'
REPRESENTATION = dict(
    policy_id='gefs_mean_control_daily_physical_v1',
    kind='provider_mean30_plus_control_physical_daily',
    formula='(30*provider_perturbed_mean+control)/31',
    provider_mean_perturbed_count=30, nominal_combined_count=31,
    member_paths_available=False, ensemble_spread_available=False,
    actual_all30_participation_proven=False,
    numerical_bounds='conditional_discrepancy_not_forecast_uncertainty',
    precipitation_operator='sum_four_disjoint_six_hour_accumulations',
    soil_operator='six_hour_right_endpoint_mean',
    source_adoption_inferred=False, fitting_authorization_inferred=False)


def engine(repository=ROOT):
    """A private evaluator namespace keeps legacy imports and constants intact."""
    source = Path(repository)/'scripts/check_weather_to_refit_readiness.py'
    if hashlib.sha256(source.read_bytes()).hexdigest() != LEGACY_SHA256:
        raise ValueError('Established evaluator changed; review the policy adapter')
    spec = importlib.util.spec_from_file_location('_mean_weather_stage_evaluator', source)
    gate = importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)
    gate.CONTRACT_ID = CONTRACT_ID
    gate.INVARIANTS = copy.deepcopy(gate.INVARIANTS)
    gate.INVARIANTS.update(gefs_members=None,
        gefs_daily_mean_order='physical_mean30_plus_control_then_daily_operator',
        gefs_representation=copy.deepcopy(REPRESENTATION))
    gate.QUALIFICATIONS = copy.deepcopy(gate.QUALIFICATIONS)
    claims = gate.QUALIFICATIONS['source_edition_availability']['claims']
    claims[claims.index('original_older_NLDAS_editions_recovered')] = 'consumed_historical_editions_qualified'
    gate.QUALIFICATIONS['versioned_input_release']['claims'].append('mean_control_representation_bound')
    original_contract = gate.validate_contract
    original_decision = gate.validate_decision
    original_qualification = gate.validate_qualification
    helper_path = Path(__file__).with_name('mean_preservation_streaming.py')
    helper_spec = importlib.util.spec_from_file_location('_mean_preservation_streaming', helper_path)
    helper = importlib.util.module_from_spec(helper_spec); helper_spec.loader.exec_module(helper)

    def validate_contract(contract):
        original_contract(contract)
        gate.require(gate.equal(contract.get('representation_policy'), REPRESENTATION),
                     'mean_control_representation_policy_changed')
        gate.require(contract.get('legacy_evaluator_sha256') == LEGACY_SHA256,
                     'legacy_evaluator_binding_changed')
        gate.require(contract.get('supersedes_contract_id') == 'weather_to_refit_20261207_v1',
                     'legacy_policy_lineage_missing')

    def validate_decision(identifier, slot, roots):
        record = original_decision(identifier, slot, roots)
        if identifier == 'weather_conditioning':
            gate.require(gate.equal(record['choice'], dict(
                mode='deterministic_mean_control', representation=REPRESENTATION)),
                'mean_control_conditioning_requires_explicit_policy')
        return record

    def validate_qualification(identifier, slot, decisions, roots, qualifications=None):
        # Explicit selection belongs to the reviewed qualification receipt.
        # Ordinary receipts retain the established reader and all its limits.
        if identifier == 'reference_preservation_snapshot' and slot.get('status') == 'qualified':
            record = gate.read_ref(slot['receipt'], roots)
            if isinstance(record, dict) and 'preservation_profile_id' in record:
                gate.require(record['preservation_profile_id'] == helper.PROFILE_ID,
                             'unknown_streamed_preservation_profile')
                try:
                    return helper.validate_qualification(identifier, slot, decisions, roots, qualifications or {}, gate)
                except gate.ContractError:
                    raise
                except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
                    raise gate.ContractError('invalid_streamed_preservation_evidence:' + str(error)) from error
        return original_qualification(identifier, slot, decisions, roots, qualifications)

    gate.validate_contract = validate_contract
    gate.validate_decision = validate_decision
    gate.validate_qualification = validate_qualification
    gate.streamed_preservation_helper = helper
    return gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository-root', type=Path, default=ROOT)
    parser.add_argument('--runtime-root', type=Path)
    parser.add_argument('--contract', type=Path,
        default=ROOT/'config/weather_to_refit_mean_control_contract_20261209.json')
    parser.add_argument('--stage', default='versioned_input_preparation')
    parser.add_argument('--candidate-plan-identity', type=Path)
    args = parser.parse_args()
    try:
        gate = engine(args.repository_root)
        raw = args.contract.read_bytes()
        gate.require(len(raw) <= gate.MAX_DOCUMENT_BYTES, 'contract_too_large')
        roots = dict(repository=args.repository_root)
        if args.runtime_root is not None: roots['runtime'] = args.runtime_root
        candidate = None
        if args.candidate_plan_identity:
            raw_candidate = args.candidate_plan_identity.read_bytes()
            gate.require(len(raw_candidate) <= gate.MAX_DOCUMENT_BYTES, 'candidate_identity_too_large')
            candidate = gate.parse_json(raw_candidate)
        report = gate.evaluate(gate.parse_json(raw), roots, target=args.stage, candidate_plan=candidate)
        report.update(representation_policy=REPRESENTATION,
            legacy_evaluator_sha256=LEGACY_SHA256, legacy_contract_modified=False)
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
        return 0 if report['ready_for_requested_stage'] else 2
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as error:
        print(json.dumps(dict(kind='weather_to_refit_readiness_error', contract_id=CONTRACT_ID,
            ready_for_requested_stage=False, reason=str(error), model_runs_launched=0,
            source_requests_made=0, checker_never_launches_work=True)))
        return 2


if __name__ == '__main__': raise SystemExit(main())
