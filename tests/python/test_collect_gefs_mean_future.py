"""Future-only durable boundaries using actual Budget and fake public HTTP."""
from fractions import Fraction
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import collect_gefs_mean_future as m
from test_gefs_mean_control_transport import environment, Response, INDEX
from test_prepare_weather_mean_campaign import cache, write_json
from test_gefs_mean_control_math import record


def test_future_only_exact_calendar_and_waves():
    tasks = m.tasks(); assert len(tasks) == len({x['url'] for x in tasks}) == 11424
    assert len({x['origin'] for x in tasks}) == 51
    assert {x['role'] for x in tasks} == {'provider_mean', 'control'}
    jan = [x for x in tasks if x['origin'] == '2021-01-23']
    assert len(jan) == 224 and {x['issue'] for x in jan} == {'2021-01-22'}
    assert min(x['target_day'] for x in jan) == '2021-01-24'
    assert max(x['target_day'] for x in jan) == '2021-02-20'
    assert all(sum(x['target_day'] == day for x in jan) == 8 for day in {x['target_day'] for x in jan})
    origins = [x for wave in m.waves() for x in wave['origins']]
    assert len(origins) == len(set(origins)) == 51
    assert origins[:3] == ['2021-01-23', '2021-10-05', '2022-12-25']
    assert all(wave['consumer'] == 'future' for wave in m.waves())


def test_actual_budget_and_transport_index_then_exact_range(environment, monkeypatch):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root'])
    task = env['task']; objects = env['objects'][task['origin']]['objects']
    env['queue'].extend([Response(task['url']+'.idx', INDEX), Response(task['url'], b'A'*10, native=True)])
    with m.candidate_transport.transport(m.original, m.core, [task], env['objects']) as payload:
        index, _ = m.reuse_or_fetch(task, objects[task['key']+'.idx'], env['budget'], payload, [])
        raw, evidence = m.reuse_or_fetch(task, objects[task['key']], env['budget'], payload, [], start=0, end=9)
        assert m.reuse_or_fetch(task, objects[task['key']], env['budget'], payload, [], start=0, end=9)[0] == raw
    assert index == INDEX and raw == b'A'*10
    assert env['budget'].request_attempts == 2 and env['budget'].bytes == len(INDEX)+10
    assert m.checked(evidence['payload']).read_bytes() == raw
    assert len(env['calls']) == 2 and not env['budget'].pending


def test_external_cached_index_receipt_links_enable_native_without_body_copy(environment, monkeypatch, tmp_path):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root'])
    external = tmp_path/'external'; task = env['task']; objects = env['objects'][task['origin']]['objects']
    receipt, body = cache(external, task['url']+'.idx', objects[task['key']+'.idx'], INDEX)
    prior_receipt, prior_body = receipt.read_bytes(), body.read_bytes()
    roots = [dict(name='external', root=str(external), layout='flat')]
    env['queue'].append(Response(task['url'], b'C'*10, native=True))
    with m.candidate_transport.transport(m.original, m.core, [task], env['objects']) as payload:
        _, evidence = m.reuse_or_fetch(task, objects[task['key']+'.idx'], env['budget'], payload, roots)
        assert m.checked(evidence['linked_receipt']).is_file()
        assert list((m.directory(task)/'indexes').iterdir()) == []
        assert m.reuse_or_fetch(task, objects[task['key']], env['budget'], payload, roots, start=0, end=9)[0] == b'C'*10
    assert env['budget'].request_attempts == 1 and env['budget'].bytes == 10
    assert env['calls'][0]['url'] == task['url']
    assert receipt.read_bytes() == prior_receipt and body.read_bytes() == prior_body


def test_invalid_external_cache_fails_without_http_fallback(environment, monkeypatch, tmp_path):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root']); task = env['task']
    objects = env['objects'][task['origin']]['objects']; external = tmp_path/'external'
    _, body = cache(external, task['url']+'.idx', objects[task['key']+'.idx'], INDEX)
    body.write_bytes(b'corrupt')
    with m.candidate_transport.transport(m.original, m.core, [task], env['objects']) as payload:
        with pytest.raises(ValueError, match='identity_changed'):
            m.reuse_or_fetch(task, objects[task['key']+'.idx'], env['budget'], payload,
                [dict(name='bad', root=str(external), layout='flat')])
    assert env['calls'] == [] and env['budget'].request_attempts == 0


def test_replay_missing_cache_refuses_before_http(environment, monkeypatch):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root']); task = env['task']
    objects = env['objects'][task['origin']]['objects']
    with pytest.raises(ValueError, match='Replay requires'):
        m.reuse_or_fetch(task, objects[task['key']+'.idx'], env['budget'],
            lambda *args, **kwargs: pytest.fail('Replay attempted HTTP'), [], replay=True)


def test_native_full_parent_or_unknown_range_refused(environment, monkeypatch):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root']); task = env['task']
    objects = env['objects'][task['origin']]['objects']; cache(m.directory(task, create=True), task['url']+'.idx', objects[task['key']+'.idx'], INDEX)
    with m.candidate_transport.transport(m.original, m.core, [task], env['objects']) as payload:
        with pytest.raises(ValueError): payload(task['url'], env['budget'], m.directory(task), objects[task['key']])
        with pytest.raises(ValueError): payload(task['url'], env['budget'], m.directory(task), objects[task['key']], start=1, end=9)
    assert not env['calls'] and env['budget'].request_attempts == 0


def test_actual_ancestor_budget_restores_once(tmp_path):
    source = m.preflight.MEAN/'requests.jsonl'; (tmp_path/'requests.jsonl').write_bytes(source.read_bytes())
    store = m.original.Storage(tmp_path, m.LIMITS)
    budget = m.original.Budget(tmp_path, m.LIMITS, store, 'indices', settle_abandoned=False)
    assert m.counters(budget) == dict(bytes=5978908, observed_bytes=5978908,
        uncertain_bytes=0, request_attempts=90, index_bytes=160336)
    assert not budget.pending and budget.maximum == 8*m.GIB


def test_two_failed_native_attempts_remain_charged_after_restore(environment, monkeypatch):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root']); task = env['task']
    objects = env['objects'][task['origin']]['objects']
    cache(m.directory(task, create=True), task['url']+'.idx', objects[task['key']+'.idx'], INDEX)
    env['queue'].extend([Response(task['url'], b'A'*10, native=True, fail_after=3),
                         Response(task['url'], b'A'*10, native=True, fail_after=3)])
    with m.candidate_transport.transport(m.original, m.core, [task], env['objects']) as payload:
        with pytest.raises(ConnectionResetError):
            m.reuse_or_fetch(task, objects[task['key']], env['budget'], payload, [], start=0, end=9)
    assert env['budget'].request_attempts == 2 and env['budget'].bytes == 20
    assert env['budget'].observed_bytes == 6 and env['budget'].uncertain_bytes == 14
    store = m.original.Storage(env['root'], env['limits'])
    restored = m.original.Budget(env['root'], env['limits'], store, 'native', settle_abandoned=False)
    assert m.counters(restored) == m.counters(env['budget']) and not restored.pending
    with pytest.raises(ValueError, match='lifetime attempt cap'):
        restored.before_request(task['url'], 0, 9)


def test_qualified_chain_covers_actual_dynamic_helpers_and_detects_changed_hash(monkeypatch):
    assert m.qualified_source_chain()['original_source_freeze']['sha256']
    files = {p.name for p in m.source_modules()}
    assert all(Path(module.__file__).name in files for module in m.execution_dependencies().values())
    prior = m.identity
    def changed(path, *args, **kwargs):
        ref = prior(path, *args, **kwargs)
        if Path(path) == Path(m.original.legacy.__file__): ref['sha256'] = '0'*64
        return ref
    monkeypatch.setattr(m, 'identity', changed)
    with pytest.raises(ValueError, match='qualified transport chain: legacy'): m.qualified_source_chain()


def test_cumulative_native_gate_has_exact_two_attempt_boundary():
    seen = []; store = SimpleNamespace(guard=seen.append)
    plans = [{'selected_native_bytes': 17}, {'selected_native_bytes': 23}]
    budget = SimpleNamespace(bytes=m.LIMITS['source_body_bytes']-80, storage=store)
    assert m.native_gate(plans, budget) == 40
    assert seen == [40+2*32768+1024**2]
    budget.bytes += 1
    with pytest.raises(ValueError, match='cumulative body cap'): m.native_gate(plans, budget)


def test_index_gate_exact_two_attempt_body_and_index_boundaries(environment, monkeypatch):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root'])
    bound = 2*m.original.daily.INDEX_LIMIT
    seen = []; budget = SimpleNamespace(bytes=m.LIMITS['source_body_bytes']-bound,
        index_bytes=m.LIMITS['index_body_bytes']-bound, storage=SimpleNamespace(guard=seen.append))
    value = m.index_gate([env['task']], env['objects'], [], budget)
    assert value['missing_index_requests'] == 1 and value['two_attempt_index_body_bound'] == bound
    assert value['native_bodies_inspected'] is False and len(seen) == 1
    budget.index_bytes += 1
    with pytest.raises(ValueError, match='cumulative index cap'): m.index_gate([env['task']], env['objects'], [], budget)
    budget.index_bytes -= 1; budget.bytes += 1
    with pytest.raises(ValueError, match='cumulative body cap'): m.index_gate([env['task']], env['objects'], [], budget)


def test_cached_index_gate_has_zero_body_reservation_and_rechecks_snapshot(environment, monkeypatch, tmp_path):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root'])
    task = env['task']; obj = env['objects'][task['origin']]['objects'][task['key']+'.idx']
    external = tmp_path/'external'; receipt, body = cache(external, task['url']+'.idx', obj, INDEX)
    roots = [dict(name='external', root=str(external), layout='flat')]
    budget = SimpleNamespace(bytes=m.LIMITS['source_body_bytes'], index_bytes=m.LIMITS['index_body_bytes'],
        storage=SimpleNamespace(guard=lambda _: None))
    gate = m.index_gate([task], env['objects'], roots, budget)
    assert gate['two_attempt_index_body_bound'] == 0 and gate['verified_cached_index_tasks'] == 1
    expected = gate['cached_index_evidence'][task['url']]
    body.unlink()
    with m.candidate_transport.transport(m.original, m.core, [task], env['objects']) as payload:
        with pytest.raises(ValueError, match='regular_file_required'):
            m.reuse_or_fetch(task, obj, env['budget'], payload, roots, required_cache=expected)
    assert env['calls'] == [] and env['budget'].request_attempts == 0


def test_corrupt_index_gate_fails_closed_without_native_cache_scan(environment, monkeypatch, tmp_path):
    env = environment; monkeypatch.setattr(m, 'RUNTIME', env['root'])
    task = env['task']; obj = env['objects'][task['origin']]['objects'][task['key']+'.idx']
    external = tmp_path/'external'; _, body = cache(external, task['url']+'.idx', obj, INDEX)
    body.write_bytes(b'changed')
    called = []; prior = m.preflight.cached_payload
    def index_only(directory, url, *args, **kwargs):
        called.append(url); assert url.endswith('.idx')
        return prior(directory, url, *args, **kwargs)
    monkeypatch.setattr(m.preflight, 'cached_payload', index_only)
    with pytest.raises(ValueError, match='identity_changed'):
        m.index_gate([task], env['objects'], [dict(name='external', root=str(external), layout='flat')], env['budget'])
    assert called and env['calls'] == []


def test_joint_space_guard_and_incremental_retention(tmp_path, monkeypatch):
    limits = {**m.LIMITS, 'retained_bytes': 200000}
    minimum = 74*m.GIB+320*1024**2
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda _: SimpleNamespace(free=minimum+100))
    store = m.Storage(tmp_path, limits); store.guard(100)
    with pytest.raises(ValueError, match='Joint original'): store.guard(101)
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda _: SimpleNamespace(free=100*m.GIB))
    store.bytes = 200000
    with pytest.raises(ValueError, match='Retained-byte cap'): store.guard(0)


def proofs(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'RUNTIME', tmp_path); (tmp_path/'requests.jsonl').write_bytes(b'')
    upstream = write_json(tmp_path/'upstream.json', {'status': 'strict_conditional_pass'})
    report = write_json(tmp_path/'report.json', dict(status='assessed_predictors_conditionally_compatible',
        complete_candidate_calendar=True, real_complete_production_design_assessed=True, model_fits_started=0))
    feature = write_json(tmp_path/'feature.json', dict(status='passed', scope='complete_jan28_diagnostic_only',
        practical_equivalence='UNDECIDED', source_qualified=False, upstream_analysis=upstream, report=report))
    decision = write_json(tmp_path/'decision.json', dict(status='accepted_for_bounded_preparation',
        permitted_representation='mean_plus_control', scope='future_candidate_only', source_adopted=False,
        fitting_authorized=False, feature_proof=feature))
    write_json(tmp_path/'manifest.json', {'fixture': True})
    write_json(tmp_path/'execution_authorization.json', dict(root_review_approved=True, phase='future_candidates',
        manifest=m.identity(tmp_path/'manifest.json'), source=m.identity(m.__file__), limits=m.LIMITS,
        ledger_before=m.identity(tmp_path/'requests.jsonl'), representation_decision=decision))
    return {'ancestor_analysis': upstream}


def test_exact_representation_and_actual_feature_proofs_required(tmp_path, monkeypatch):
    manifest = proofs(tmp_path, monkeypatch); assert m.authorize(manifest)['root_review_approved']
    (tmp_path/'report.json').write_text('{}')
    with pytest.raises(ValueError, match='identity_changed'): m.authorize(manifest)


def test_new_requests_invalidate_prelaunch_authorization(tmp_path, monkeypatch):
    manifest = proofs(tmp_path, monkeypatch)
    (tmp_path/'requests.jsonl').write_bytes(b'changed\n')
    with pytest.raises(ValueError, match='execution authorization'): m.authorize(manifest)


def test_exclusive_worker_marker_blocks_automatic_restart_before_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    monkeypatch.setattr(m, 'verify', lambda **kwargs: {})
    monkeypatch.setattr(m, 'authorize', lambda _: {})
    (tmp_path/'worker_started.json').write_text('{}')
    monkeypatch.setattr(m.original, 'Budget', lambda *args, **kwargs: pytest.fail('Restart reached accounting or HTTP'))
    with pytest.raises(FileExistsError): m.run()


def test_no_reference_envelope_is_exact_outward_and_conditional():
    mean = record(value=.2)
    result = m.conditional_envelope(mean)
    alpha = m.arithmetic.float32_alpha(); E = Fraction(mean['encoding_bound']['absolute_bound_exact'])
    expected = Fraction(30, 31)*(E+alpha*Fraction(.2))/(1-alpha)
    assert Fraction(result['absolute_bound_exact']) == expected
    assert Fraction(result['absolute_bound']) >= expected
    assert result['observed_member_comparison'] is False and result['forecast_uncertainty'] is False
    assert result['historical_producer_algorithm_proven'] is False
    # Envelope covers the exact algebraic upper/lower admissible A, without
    # manufacturing unobserved individual-member values or a parity pass.
    A = (Fraction(.2)+E)/(1-alpha)
    assert Fraction(30, 31)*abs(Fraction(.2)-A) <= expected


def origin_records():
    values = []
    for task in m.tasks():
        if task['origin'] != '2021-01-23': continue
        fields = []
        for variable in ('SOILW', 'APCP'):
            role = 'provider_perturbed_mean' if task['role'] == 'provider_mean' else 'control'
            value = (.2 if role == 'provider_perturbed_mean' else .4) if variable == 'SOILW' else (1. if role == 'provider_perturbed_mean' else 2.)
            fields.append(dict(variable=variable, decoded=record(role=role, variable=variable, value=value, lead=task['lead'])))
        values.append(dict(task=task, fields=fields))
    return values


def test_daily_reconstruction_four_endpoints_and_separate_discrepancy_envelopes():
    records = origin_records(); rows = m.daily_rows('2021-01-23', records)
    assert len(rows) == 28 and rows[0]['date'] == '2021-01-24' and rows[-1]['date'] == '2021-02-20'
    assert all(x['ppt_mm'] == pytest.approx(128/31) and x['soil_m3_m3'] == pytest.approx(6.4/31) for x in rows)
    assert all(x['ppt_conditional_bound_mm'] > x['soil_conditional_bound_m3_m3'] > 0 for x in rows)
    assert all(x['nominal_ensemble_count'] == 31 and not x['observed_member_comparison'] for x in rows)
    with pytest.raises(ValueError, match='Complete origin224'): m.daily_rows('2021-01-23', records[:-1])


def test_origin_completion_binds_manifest_producer_and_full_native_provenance(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'RUNTIME', tmp_path)
    write_json(tmp_path/'manifest.json', {'fixture': 'bound_producer'})
    store = m.original.Storage(tmp_path, m.LIMITS)
    ref = m.complete_origin('2021-01-23', origin_records(), store)
    completion = m.read(m.checked(ref))
    assert completion['manifest'] == m.identity(tmp_path/'manifest.json')
    assert completion['producer_source'] == m.identity(m.__file__)
    assert len(m.read(m.checked(completion['native_provenance']))['records']) == 224
    assert m.checked(completion['daily_means']).read_text().count('\n') == 29


def test_offline_replay_restores_sockets_on_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(m, 'RUNTIME', tmp_path); original = socket.socket.connect
    def failing(**kwargs):
        with pytest.raises(RuntimeError, match='offline'): socket.create_connection(('example.com', 443))
        raise ValueError('fixture')
    monkeypatch.setattr(m, 'verify', failing)
    with pytest.raises(ValueError, match='fixture'): m.replay()
    assert socket.socket.connect is original
