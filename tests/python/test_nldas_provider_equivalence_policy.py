"""Explicit owner amendment must not manufacture historical source eligibility."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / 'scripts/nldas_provider_equivalence_policy.py'
SPEC = importlib.util.spec_from_file_location('nldas_policy_amendment', PATH)
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


@pytest.fixture
def lineage(tmp_path, monkeypatch):
    # The actual unchanged public contract and original decision are read-only.
    assessment = dict(kind='nldas_provider_response_scope_assessment_v1',
        private_response_binding={'sha256': m.RESPONSE_SHA256},
        provider_claim_scope='SCIENCE_VALUES_OF_CONVERSION_FROM_CORRESPONDING_GRIB_FILES',
        provider_supplied_reprocessing_provenance=False,
        provider_supplied_original_checksums=False,
        provider_supplied_historical_release_evidence=False,
        source_adopted=False, policy_modified=False, model_fits_started=0,
        historical_prefix_candidates=[dict(product=row['product'], field=row['field'],
            valid_start_inclusive='1993-01-01', valid_end_inclusive='2020-09-25',
            historical_numerical_edition='UNKNOWN', historical_publication_by_cutoff='UNKNOWN',
            original_edition_recovered_by_this_packet=False, policy='require_recovered_original_editions')
            for row in m.SCOPE['product_fields']])
    path = tmp_path / 'assessment.json'
    path.write_text(json.dumps(assessment))
    monkeypatch.setattr(m, 'ASSESSMENT_SHA256', m.identity(path)['sha256'])
    decision = m.make_owner_decision(m.CONTRACT, path, recorded_at_utc='2026-12-10T21:20:00Z')
    owner = tmp_path / 'decision.json'
    owner.write_text(json.dumps(decision))
    return path, owner, decision, assessment


def test_only_file_recovery_requirement_is_changed(lineage):
    assessment, owner, decision, _ = lineage
    before_contract = m.identity(m.CONTRACT)
    prior_path = m.REPOSITORY / 'docs/model_audit/original_nldas_policy_record_20261209.json'
    before_prior = m.identity(prior_path)
    before_assessment = m.identity(assessment)
    view = m.effective_policy_view(owner, m.CONTRACT, assessment)
    assert view['effective_policy']['file_recovery_requirement'] == 'SUPERSEDED_WITHIN_SCOPE_ONLY'
    assert set(view['effective_policy']['remaining_required_qualification'].values()) == {'UNKNOWN'}
    assert view['source_acceptance'] == 'HOLD_PENDING_SEPARATE_SCIENTIFIC_QUALIFICATION'
    assert not any(view[key] for key in ('source_adopted', 'input_release_accepted',
        'network_requests_authorized', 'full_history_acquisition_authorized', 'fitting_authorized',
        'article_changed', 'legacy_readiness_result_under_amended_policy_recomputed'))
    assert m.identity(m.CONTRACT) == before_contract
    assert m.identity(prior_path) == before_prior
    assert m.identity(assessment) == before_assessment
    assert decision['approval_basis']['answer'] == m.ANSWER
    assert decision['timestamp_meaning'] == 'CURATION_TIME_NOT_USER_MESSAGE_TIMESTAMP'


@pytest.mark.parametrize('product,field,start,end,applies', [
    ('NLDAS_FORA0125_H', 'Rainf', '1993-01-01', '2020-09-25', True),
    ('NLDAS_NOAH0125_H', 'SoilM_0_10cm', '2000-01-01', '2000-01-02', True),
    ('NLDAS_FORA0125_H', 'Rainf', '1992-12-31', '2020-09-25', False),
    ('NLDAS_FORA0125_H', 'Rainf', '1993-01-01', '2020-09-26', False),
    ('NLDAS_NOAH0125_H', 'SoilM_0_10cm', '2022-08-01', '2022-08-01', False),
    ('NLDAS_NOAH0125_H', 'SMLiq_0_10cm', '1993-01-01', '2020-09-25', False),
    ('NLDAS_NOAH0125_M', 'SoilM_0_10cm', '1993-01-01', '2020-09-25', False),
])
def test_no_silent_date_quantity_or_frequency_extension(lineage, product, field, start, end, applies):
    assessment, owner, _, _ = lineage
    view = m.effective_policy_view(owner, m.CONTRACT, assessment)
    result = m.candidate_policy(view, product, field, start, end)
    assert result['amendment_applies'] is applies
    assert result['source_acceptance'] == 'HOLD'
    assert result['historical_numerical_edition'] == result['historical_publication_by_cutoff'] == 'UNKNOWN'
    assert result['network_request_authorized'] is result['fitting_authorized'] is False


@pytest.mark.parametrize('change', ['extended_date', 'extra_field', 'waive_publication', 'waive_edition',
    'pub_pass', 'source_adopted', 'network', 'full_history', 'fits', 'unknown_extra',
    'different_answer', 'unbound_response', 'different_base', 'missing_prior'])
def test_mutated_decision_cannot_promote_scope_or_scientific_criteria(lineage, change):
    assessment, owner, original, _ = lineage
    decision = deepcopy(original)
    if change == 'extended_date': decision['scope']['valid_end_inclusive'] = '2020-09-26'
    elif change == 'extra_field': decision['scope']['product_fields'].append({'product': 'CFS', 'field': 'SOIL'})
    elif change == 'waive_publication': decision['amendment']['historical_publication_requirement_waived'] = True
    elif change == 'waive_edition': decision['amendment']['historical_numerical_edition_requirement_waived'] = True
    elif change == 'pub_pass': decision['preserved_gate_status']['historical_publication_by_cutoff'] = 'PASS'
    elif change == 'source_adopted': decision['source_adopted'] = True
    elif change == 'network': decision['network_requests_authorized'] = True
    elif change == 'full_history': decision['full_history_acquisition_authorized'] = True
    elif change == 'fits': decision['fitting_authorized'] = True
    elif change == 'unknown_extra': decision['claims'] = {'eligible_for_production': True}
    elif change == 'different_answer': decision['approval_basis']['answer'] = 'approved'
    elif change == 'unbound_response': decision['private_provider_response_sha256'] = 'different'
    elif change == 'different_base': decision['base_contract']['sha256'] = 'different'
    else: decision.pop('superseded_original_decision')
    owner.write_text(json.dumps(decision))
    with pytest.raises(ValueError, match='reviewed amendment'):
        m.effective_policy_view(owner, m.CONTRACT, assessment)


def test_changed_provider_assessment_is_refused_before_readback(lineage):
    assessment, owner, _, content = lineage
    content['provider_supplied_historical_release_evidence'] = True
    assessment.write_text(json.dumps(content))
    with pytest.raises(ValueError, match='digest changed'):
        m.effective_policy_view(owner, m.CONTRACT, assessment)


def test_changed_original_contract_is_not_a_valid_replacement(lineage, tmp_path):
    assessment, _, _, _ = lineage
    contract = json.loads(m.CONTRACT.read_text())
    contract['settled_invariants']['older_nldas_edition_policy'] = 'provider_equivalence'
    rewritten = tmp_path / 'contract.json'
    rewritten.write_text(json.dumps(contract))
    with pytest.raises(ValueError, match='digest changed'):
        m.make_owner_decision(rewritten, assessment)


def test_returned_scope_mutation_cannot_rewrite_global_policy(lineage):
    assessment, _, _, _ = lineage
    decision = m.make_owner_decision(m.CONTRACT, assessment)
    decision['scope']['valid_end_inclusive'] = '2030-01-01'
    fresh = m.make_owner_decision(m.CONTRACT, assessment)
    assert fresh['scope']['valid_end_inclusive'] == '2020-09-25'
