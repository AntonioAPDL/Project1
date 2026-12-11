"""Finite synthetic provenance fixtures; no HTTP, native decoder or fitting."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2] / 'scripts/prepare_composite_weather_summary.py'
spec = importlib.util.spec_from_file_location('composite_adapter', SOURCE)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


def put(path, value):
    path.write_text(json.dumps(value))
    return adapter.identity(path)


def ledger(path, requests, uncertain=False):
    events = []
    for i, (url, start, end) in enumerate(requests):
        size = end - start + 1
        events += [dict(event='request', request_id=i, reserved_bytes=size, url=url, byte_start=start, byte_end=end),
            dict(event='response_headers', request_id=i, status=206),
            dict(event='uncertain_body_bound_charge' if uncertain else 'body_charge', request_id=i,
                **({'charged_bytes': size} if uncertain else {'read_bytes': size})),
            dict(event='request_error', request_id=i) if uncertain else
                dict(event='request_complete', request_id=i, response_body_bytes=size)]
    path.write_text(''.join(json.dumps(e) + '\n' for e in events))
    return adapter.identity(path)


@pytest.fixture
def fixture(tmp_path):
    source = tmp_path / 'synthetic_source.py'
    source.write_text('# synthetic provenance fixture only\n')
    source = adapter.identity(source)
    catalogue = put(tmp_path / 'catalogue.json', dict(synthetic_fixture=True))
    tasks, refs = [], []
    for role in ('provider_mean', 'control'):
        for lead in range(54, 721, 6):
            task = dict(origin=adapter.ORIGIN, issue='2022-12-24', role=role, lead=lead,
                url=f'https://example.invalid/{role}/{lead}')
            tasks.append(task)
            refs.append(put(tmp_path / f'parent{len(refs)}.json', dict(task=task,
                fields=[dict(variable='APCP'), dict(variable='SOILW')])))
    manifest = put(tmp_path / 'manifest.json', dict(catalogue=catalogue, tasks=tasks))
    old_ledger = ledger(tmp_path / 'old.jsonl', [('https://example.invalid/old', 0, 2)])
    needed = [dict(task_index=188 + i // 2, start=(i % 2)*10, end=(i % 2)*10 + 2) for i in range(72)]
    supplemental = ledger(tmp_path / 'new.jsonl', [(tasks[n['task_index']]['url'], n['start'], n['end']) for n in needed])
    old_counts = dict(request_attempts=1, bytes=3, observed_bytes=3, uncertain_bytes=0)
    new_counts = dict(request_attempts=72, bytes=216, observed_bytes=216, uncertain_bytes=0)
    old_receipt = put(tmp_path / 'old.receipt.json', dict(manifest=manifest, ledger=old_ledger,
        closed=True, pending_requests=0, active_reservations=0, parent_records=refs[:188]))
    inventory = put(tmp_path / 'inventory.json', dict(kind='gefs_held_origin_exact_cache_inventory_v1',
        origin=adapter.ORIGIN, complete_parent_records=188, missing_parent_count=36,
        reusable_field_slots=376, missing_field_slots=72, old_ledger=old_ledger,
        old_counters=old_counts, prior_exhausted_request_overrides=[], old_manifest=manifest,
        old_receipt=old_receipt, catalogue=catalogue, tasks_sha256=adapter.canonical(tasks), needed=needed))
    daily = tmp_path / 'daily.csv'
    daily.write_text('synthetic daily placeholder; numerical oracle is tested separately\n')
    p = dict(kind='gefs_held_origin_composite_numerical_proof_v1', status='complete', origin=adapter.ORIGIN,
        mean_control_parents=224, native_fields=448, daily_rows=28, independently_recomputed_daily_means=56,
        old_originals_preserved=True, first_publication_proven=False, current_reader_release_qualified=False,
        article_changed=False, source_eligibility='UNRESOLVED', **adapter.FLAGS)
    p.update(old_inventory=inventory, old_ledger=old_ledger, old_counters=old_counts,
        supplemental_ledger=supplemental, supplemental_counters=new_counts,
        prior_exhausted_request_overrides=[], parent_records=refs, daily_means=adapter.identity(daily),
        composite_request_attempts=73, composite_body_charge=219, counter_scope='SYNTHETIC_BODY_ACCOUNTING')
    proof_path = tmp_path / 'proof.json'
    proof = put(proof_path, p)
    auth = put(tmp_path / 'authority.json', dict(kind='gefs_held_origin_supplemental_authority_v1',
        root_review_approved=True, origin=adapter.ORIGIN, inventory=inventory, source=source, dependencies=[source]))
    run_path = tmp_path / 'run.receipt.json'
    put(run_path, dict(status='complete', result=proof, old_counters_reset=False, authorization=auth))
    v = dict(kind='gefs_forecast51_composite_independent_verification_v1', status='PASS',
        supplemental_completion=proof, old_ledger=old_ledger, supplemental_ledger=supplemental,
        origin_count=51, scope=dict(last_origin_fields=448, overlapping_fields=376, additional_fields=72, union_fields=22848),
        composite_attempts=73, composite_charged_body_bytes=219,
        last_origin_native_fields_redecoded_in_qualified_environment=448,
        qualified_replay_environment_matches_original=True, independent_rational_daily_means_checked=56,
        source=source, original_terminal_completion=source, original_terminal_assessment=source,
        network_requests=0, model_fits_started=0, source_adopted=False)
    verification = tmp_path / 'verification.json'
    put(verification, v)
    return dict(root=tmp_path, proof=proof_path, verification=verification, run=run_path)


def run(x):
    return adapter.validate_composite(x['proof'], x['verification'], x['run'])


def edit_proof(x, edit):
    p = adapter.read(x['proof'])
    edit(p)
    ref = put(x['proof'], p)
    for path, key in ((x['verification'], 'supplemental_completion'), (x['run'], 'result')):
        value = adapter.read(path)
        value[key] = ref
        put(path, value)


def test_complete_union_preserves_actual_ledger_costs_and_kind(fixture):
    result = run(fixture)
    assert result['proof']['kind'] == 'gefs_held_origin_composite_numerical_proof_v1'
    assert result['counts'] == dict(inherited_parents=188, supplemental_parents=36, native_fields=448,
        attempts=73, charged_body_bytes=219, uncertain_body_bytes=0, counter_scope='SYNTHETIC_BODY_ACCOUNTING')
    assert len(result['records']) == 224


@pytest.mark.parametrize('edit', [
    lambda p: p.update(kind='gefs_future_mean_origin_candidate'),
    lambda p: p.update(origin='2022-12-24'),
    lambda p: p.update(source_adopted=True),
    lambda p: p.update(current_reader_release_qualified=True),
    lambda p: p.update(composite_body_charge=0),
    lambda p: p.update(parent_records=p['parent_records'][:-1]),
    lambda p: p['parent_records'].__setitem__(-1, p['parent_records'][-2]),
])
def test_rewritten_hashes_do_not_hide_wrong_kind_scope_or_duplicate(fixture, edit):
    edit_proof(fixture, edit)
    with pytest.raises(ValueError):
        run(fixture)


def test_changed_native_parent_bytes_refuse(fixture):
    ref = adapter.read(fixture['proof'])['parent_records'][0]
    Path(ref['path']).write_text('{}')
    with pytest.raises(ValueError, match='identity changed'):
        run(fixture)


def test_even_rehashed_wrong_native_role_refuses(fixture):
    p = adapter.read(fixture['proof'])
    ref = p['parent_records'][200]
    record = adapter.read(ref['path'])
    record['task']['role'] = 'provider_mean'
    new_ref = put(Path(ref['path']), record)
    edit_proof(fixture, lambda p: p['parent_records'].__setitem__(200, new_ref))
    with pytest.raises(ValueError, match='Wrong origin/task'):
        run(fixture)


def test_changed_original_ledger_cannot_be_hidden(fixture):
    p = adapter.read(fixture['proof'])
    with open(p['old_ledger']['path'], 'a') as f:
        f.write('{}\n')
    with pytest.raises(ValueError, match='identity changed'):
        run(fixture)


@pytest.mark.parametrize('mode', ['unsettled', 'overcharge', 'unbound', 'unknown'])
def test_ledger_rejects_unsettled_excess_and_unknown_events(tmp_path, mode):
    events = [dict(event='request', request_id=1, reserved_bytes=3, url='u')]
    if mode == 'overcharge':
        events.append(dict(event='body_charge', request_id=1, read_bytes=4))
    if mode == 'unbound':
        events.append(dict(event='response_headers', request_id=2))
    if mode == 'unknown':
        events.append(dict(event='new_unreviewed_policy'))
    path = tmp_path / 'ledger'
    path.write_text(''.join(json.dumps(e) + '\n' for e in events))
    with pytest.raises(ValueError):
        adapter.ledger_totals(path)


def test_ledger_retains_uncertain_charges(tmp_path):
    ref = ledger(tmp_path / 'uncertain', [('u', 0, 6)], uncertain=True)
    result = adapter.ledger_totals(adapter.checked(ref))
    assert result['bytes'] == result['uncertain_bytes'] == 7
    assert result['observed_bytes'] == 0


def test_existing_independent_report_must_bind_exact_proof(fixture):
    v = adapter.read(fixture['verification'])
    v['supplemental_completion'] = v['old_ledger']
    put(fixture['verification'], v)
    with pytest.raises(ValueError, match='qualified native replay'):
        run(fixture)


def test_changed_executed_producer_bytes_refuse(fixture):
    r = adapter.read(fixture['run'])
    source = adapter.read(r['authorization']['path'])['source']
    Path(source['path']).write_text('# changed source\n')
    with pytest.raises(ValueError, match='identity changed'):
        run(fixture)


def test_r_child_capture_and_output_bound():
    code, out, err = adapter.bounded_child([sys.executable, '-c', 'print("finite");'], seconds=5)
    assert code == 0 and out == b'finite\n' and err == b''
    with pytest.raises(ValueError, match='output exceeded'):
        adapter.bounded_child([sys.executable, '-c', 'print("x"*10000)'], seconds=5, cap=32)


def test_r_child_timeout_kills_without_retry():
    with pytest.raises(ValueError, match='exceeded'):
        adapter.bounded_child([sys.executable, '-c', 'import time;time.sleep(10)'], seconds=.02)


def test_existing_output_refuses_before_resources_or_child(fixture, tmp_path, monkeypatch):
    # The real resource-root restriction is checked before any source work.
    monkeypatch.setitem(sys.modules, 'qualified_input_resources', SimpleNamespace(ROOT=tmp_path / 'allocation'))
    with pytest.raises(ValueError, match='exclusive conversion output'):
        adapter.execute(fixture['proof'], fixture['verification'], fixture['run'],
            tmp_path / 'env', tmp_path, SOURCE.parents[1])
