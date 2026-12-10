"""Policy metadata fixtures only; no scientific approval, network or model fits."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    return value


m = load('mean_policy', ROOT/'scripts/check_mean_weather_to_refit_readiness.py')


def contract():
    return json.loads((ROOT/'config/weather_to_refit_mean_control_contract_20261209.json').read_bytes())


def test_optional_contract_stays_closed_and_does_not_modify_legacy():
    legacy = load('untouched_legacy', ROOT/'scripts/check_weather_to_refit_readiness.py')
    original = copy.deepcopy(legacy.INVARIANTS); digest = legacy.invariant_digest()
    gate = m.engine(); c = contract(); gate.validate_contract(c)
    report = gate.evaluate(c, dict(repository=ROOT, runtime=ROOT.parent.parent/'project1_ucsc_phd_runtime'),
                           target='versioned_input_preparation')
    assert report['contract_id'] == m.CONTRACT_ID
    assert not report['production_ready'] and not report['ready_for_requested_stage']
    assert report['source_requests_made'] == report['model_runs_launched'] == 0
    assert legacy.INVARIANTS == original and legacy.invariant_digest() == digest
    assert legacy.INVARIANTS['gefs_members'] == list(range(31))
    assert gate.INVARIANTS['gefs_members'] is None
    with pytest.raises(legacy.ContractError, match='wrong_contract'): legacy.validate_contract(c)
    with pytest.raises(gate.ContractError, match='wrong_contract'):
        gate.validate_contract(json.loads((ROOT/'config/weather_to_refit_stage_contract_20261207.json').read_bytes()))


@pytest.mark.parametrize('change', ['members', 'count', 'formula', 'spread', 'historical_start',
    'editions', 'models', 'source_adoption', 'fitting', 'base_hash', 'lineage'])
def test_representation_and_scientific_invariants_cannot_be_weakened(change):
    gate=m.engine();c=contract()
    if change=='members':c['settled_invariants']['gefs_members']=[0]*31
    if change=='count':c['representation_policy']['provider_mean_perturbed_count']=31
    if change=='formula':c['representation_policy']['formula']='provider_perturbed_mean'
    if change=='spread':c['settled_invariants']['gefs_representation']['ensemble_spread_available']=True
    if change=='historical_start':c['settled_invariants']['historical_calendar_start']='2010-01-01'
    if change=='editions':c['settled_invariants']['older_nldas_edition_policy']='current_reconstruction'
    if change=='models':c['settled_invariants']['models'].pop()
    if change=='source_adoption':c['representation_policy']['source_adoption_inferred']=True
    if change=='fitting':c['representation_policy']['fitting_authorization_inferred']=True
    if change=='base_hash':c['legacy_evaluator_sha256']='0'*64
    if change=='lineage':c['supersedes_contract_id']='unknown'
    with pytest.raises(gate.ContractError):gate.validate_contract(c)


def fixture(tmp_path):
    # Reuse the established evaluator's synthetic metadata fixture generator.
    world_module=load('mean_policy_fixture_world',ROOT/'tests/python/test_weather_to_refit_readiness.py')
    world_module.m=m.engine();w=world_module.World(tmp_path)
    c=contract()
    for key in ('contract_id','settled_invariants','qualification_requirements','representation_policy',
                'legacy_evaluator_sha256','supersedes_contract_id'):w.contract[key]=c[key]
    return world_module,w


def test_scalar_conditioning_requires_its_exact_policy(tmp_path):
    _,w=fixture(tmp_path);gate=m.engine()
    w.decision('weather_conditioning',dict(mode='deterministic_mean_control',representation=m.REPRESENTATION))
    assert gate.validate_decision('weather_conditioning',w.contract['decisions']['weather_conditioning'],w.roots)
    w.decision('weather_conditioning',dict(mode='mean31',members=[0]*31))
    with pytest.raises(gate.ContractError,match='explicit_policy'):
        gate.validate_decision('weather_conditioning',w.contract['decisions']['weather_conditioning'],w.roots)


def test_one_origin_release_remains_possible_but_a_fit_requires_named_approval(tmp_path):
    module,w=fixture(tmp_path);gate=module.m
    for key in ['bounded_comparison_scope',*gate.INPUT_DECISIONS,
                'numerical_method_and_controls','statistical_selection_and_assessment']:
        if key=='weather_conditioning':
            w.decision(key,dict(mode='deterministic_mean_control',representation=m.REPRESENTATION))
        elif key=='weather_recipe_support_and_boundary':
            w.decision(key,dict(source_ids=['cfs_precipitation','cfs_soil']))
        else:w.decision(key)
    for key in ['reference_preservation_snapshot','daily_weather_comparison','source_edition_availability',
                'versioned_input_release','all9_observation_mask_preparation','all9_compact_preparation',
                'final_production_method']:w.qualification(key)
    assert w.qualifications['versioned_input_release']['release_scope']['origins']==['2021-01-23']
    assert w.qualifications['source_edition_availability']['claims']['consumed_historical_editions_qualified']
    report=w.report()
    assert report['production_ready'] and not report['ready_for_requested_stage']
    plan=w.approve_plan(w.plan())
    assert w.report(candidate_plan=plan)['ready_for_requested_stage']
    assert not w.report()['ready_for_requested_stage']


def test_source_eligibility_is_not_implied_by_a_valid_representation(tmp_path):
    _,w=fixture(tmp_path)
    w.decision('weather_conditioning',dict(mode='deterministic_mean_control',representation=m.REPRESENTATION))
    result=w.report(target='versioned_input_preparation')
    assert not result['target_stage_completed'] and not result['ready_for_requested_stage']
    assert result['qualifications']['source_edition_availability']['status']=='blocked'
