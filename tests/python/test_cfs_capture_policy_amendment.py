"""Offline explicit-C amendment tests; fake responses, no credentials or network."""
import copy
import fcntl
import io
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import cfs_bounded_capture as mod
import gdex_authenticated_metadata as gdex


class Response(io.BytesIO):
    def __init__(self, body=b'abcd', status=200):
        super().__init__(body)
        self.status = status
        self.headers = {'Content-Length': str(len(body))}


def policy():
    return copy.deepcopy(dict(mod.POLICY, C=mod.PACKAGE_C_POLICY))


def task(index=0, **changes):
    return {'id': 'selector_' + str(index), 'method': 'GET',
        'url': 'https://gdex.ucar.edu/api/metadata/fixture' + str(index) + '/',
        'category': 'metadata', 'metadata_only': True,
        'expected_status': 200, 'max_body_bytes': 8, **changes}


def write(path, value):
    path.write_bytes(mod.canonical(value))


def fork(tmp_path):
    source = tmp_path / 'source_runtime' / 'metadata'
    original = mod.BoundedCapture(source / 'capture', pace_seconds=0,
        opener=lambda *a, **k: Response())
    original.register_manifest('prior', [task()])
    original.fetch(task())
    with original._state() as state:
        state['hosts']['tds.gdex.ucar.edu'] = {'blocked': True, 'reason': 'HTTP429',
            'recovery': {'used': 1, 'authorization': {'max_attempts': 1}}}
    target = tmp_path / 'target_runtime' / 'metadata'
    target.mkdir(parents=True)
    gdex.fork_capture(source, target)
    collector = mod.BoundedCapture(target / 'capture', pace_seconds=0,
        opener=lambda *a, **k: pytest.fail('Amendment opened a network request'))
    arguments = {'expected_state': gdex.identity(target / 'capture/state.json'),
        'expected_journal': gdex.identity(target / 'capture/journal.jsonl'),
        'parent': gdex.identity(target / 'capture_fork.json'),
        'reason': 'Explicit finite selector-metadata package; no subset submission.'}
    return collector, arguments, source


@pytest.mark.parametrize('change', ['A_increase', 'A_decrease', 'B_workers', 'C_increase',
    'extra_package', 'extra_field', 'float', 'bool', 'missing_B'])
def test_only_the_exact_extension_is_accepted(change):
    value = policy()
    if change == 'A_increase': value['A']['bytes'] += 1
    if change == 'A_decrease': value['A']['attempts'] -= 1
    if change == 'B_workers': value['B']['workers'] = 1
    if change == 'C_increase': value['C']['logical_requests'] += 1
    if change == 'extra_package': value['D'] = value['C']
    if change == 'extra_field': value['C']['retries'] = 0
    if change == 'float': value['C']['bytes'] = float(value['C']['bytes'])
    if change == 'bool': value['C']['workers'] = True
    if change == 'missing_B': del value['B']
    with pytest.raises(ValueError, match='fixed A/B'):
        mod.validate_policy(value)


def test_default_policy_is_unchanged_and_returned_policy_is_detached():
    assert mod.validate_policy() == mod.POLICY and set(mod.POLICY) == {'A', 'B'}
    value = policy()
    checked = mod.validate_policy(value)
    checked['C']['bytes'] = 0
    assert value['C']['bytes'] == 8388608 and mod.PACKAGE_C_POLICY['bytes'] == 8388608


def test_explicit_C_cannot_start_a_fresh_or_unamended_namespace(tmp_path):
    root = tmp_path / 'fresh_runtime' / 'capture'
    with pytest.raises(mod.CaptureError, match='amended preserved fork'):
        mod.BoundedCapture(root, policy=policy())
    assert not root.exists()
    collector, _, _ = fork(tmp_path)
    before = gdex.identity(collector.root / 'state.json')
    with pytest.raises(mod.CaptureError, match='policy changed'):
        mod.BoundedCapture(collector.root, policy=policy())
    assert gdex.identity(collector.root / 'state.json') == before


def test_amendment_preserves_every_prior_field_and_records_its_proof(tmp_path):
    collector, arguments, source = fork(tmp_path)
    before = collector.snapshot()
    source_before = gdex.identity(source / 'capture/state.json')
    amendment = collector.amend_policy(policy(), **arguments)
    after = collector.snapshot()
    comparison = copy.deepcopy(after)
    comparison['policy'] = before['policy']
    del comparison['packages']['C']
    del comparison['policy_amendments']
    comparison['revision'] = before['revision']
    assert comparison == before
    assert after['packages']['C'] == {'attempts': 0, 'charged_bytes': 0,
        'observed_bytes': 0, 'reserved_bytes': 0, 'active': 0, 'logical_keys': []}
    assert amendment['prior_policy'] == mod.POLICY and amendment['new_policy'] == policy()
    assert amendment['parent'] == arguments['parent'] and amendment['network_requests'] == 0
    record = json.loads((collector.root / 'journal.jsonl').read_bytes().splitlines()[-1])
    assert record['state']['policy_amendments'] == [amendment]
    assert record['state_sha256'] == mod.sha(mod.canonical(record['state']))
    assert gdex.identity(source / 'capture/state.json') == source_before
    assert mod.BoundedCapture(collector.root, policy=policy()).snapshot() == after
    with pytest.raises(mod.CaptureError, match='policy changed'):
        mod.BoundedCapture(collector.root)
    with pytest.raises(mod.CaptureError, match='first preserved'):
        collector.amend_policy(policy(), **arguments)


@pytest.mark.parametrize('field', ['expected_state', 'expected_journal', 'parent'])
def test_changed_bound_evidence_refuses_without_mutation(tmp_path, field):
    collector, arguments, _ = fork(tmp_path)
    before = gdex.identity(collector.root / 'state.json')
    arguments[field]['sha256'] = '0' * 64
    with pytest.raises(mod.CaptureError, match='identity changed'):
        collector.amend_policy(policy(), **arguments)
    assert gdex.identity(collector.root / 'state.json') == before


def test_moved_evidence_and_changed_original_parent_are_refused(tmp_path):
    collector, arguments, source = fork(tmp_path)
    wrong = dict(arguments, expected_state=arguments['parent'])
    with pytest.raises(mod.CaptureError, match='outside the bound fork'):
        collector.amend_policy(policy(), **wrong)
    with (source / 'capture/state.json').open('ab') as stream:
        stream.write(b' ')
    with pytest.raises(mod.CaptureError, match='identity changed'):
        collector.amend_policy(policy(), **arguments)


def test_active_operation_blocks_amendment_before_any_change(tmp_path):
    collector, arguments, _ = fork(tmp_path)
    with (collector.root / 'operation.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        with pytest.raises(mod.CaptureError, match='no active writer'):
            collector.amend_policy(policy(), **arguments)
    assert collector.snapshot()['policy'] == mod.POLICY


@pytest.mark.parametrize('field', ['active', 'reserved_bytes'])
def test_nonclosed_fork_is_refused_even_with_rebound_fixture_identities(tmp_path, field):
    collector, arguments, _ = fork(tmp_path)
    with collector._state() as state:
        state[field] = 1
    record = json.loads((collector.root.parent / 'capture_fork.json').read_bytes())
    arguments['expected_state'] = gdex.identity(collector.root / 'state.json')
    arguments['expected_journal'] = gdex.identity(collector.root / 'journal.jsonl')
    record['fork_initial_state'] = arguments['expected_state']
    write(collector.root.parent / 'capture_fork.json', record)
    arguments['parent'] = gdex.identity(collector.root.parent / 'capture_fork.json')
    with pytest.raises(mod.CaptureError, match='unchanged closed fork'):
        collector.amend_policy(policy(), **arguments)


def test_C_registration_is_metadata_only_GET_HEAD_and_bounded_to24keys(tmp_path):
    collector, arguments, _ = fork(tmp_path)
    collector.amend_policy(policy(), **arguments)
    for changes in [{'category': 'native'}, {'metadata_only': False}, {'method': 'POST'}, {'body': b'payload'}]:
        with pytest.raises(ValueError):
            collector.register_manifest('bad', [task(1, **changes)], policy='C')
    collector.register_manifest('selectors', [task(i) for i in range(1, 25)], policy='C')
    before = collector.snapshot()
    with pytest.raises(mod.CaptureError, match='planned-logical-request'):
        collector.register_manifest('overflow', [task(25)], policy='C')
    assert collector.snapshot() == before and before['attempts'] == 1


def test_C_fetch_uses_separate_costs_and_retains_global_lifetime_limits(tmp_path):
    collector, arguments, _ = fork(tmp_path)
    collector.amend_policy(policy(), **arguments)
    calls = []
    collector.opener = lambda *a, **k: (calls.append(1), Response())[1]
    collector.register_manifest('selector', [task(1)], policy='C')
    assert collector.fetch(task(1))[0] == b'abcd'
    assert collector.fetch(task(1))[0] == b'abcd'
    state = collector.snapshot()
    assert len(calls) == 1 and state['attempts'] == 2
    assert state['packages']['A']['attempts'] == state['packages']['C']['attempts'] == 1
    assert state['packages']['C']['charged_bytes'] == 4
    assert state['hosts']['tds.gdex.ucar.edu']['recovery']['used'] == 1
    collector.register_manifest('blocked_tds', [task(2, url='https://tds.gdex.ucar.edu/thredds/catalog/blocked')], policy='C')
    with pytest.raises(mod.CaptureError, match='blocked after HTTP429'):
        collector.fetch(task(2, url='https://tds.gdex.ucar.edu/thredds/catalog/blocked'))
    assert len(calls) == 1


def test_C_attempt_allowance_stops_after32_without_resetting_failed_endpoints(tmp_path):
    collector, arguments, _ = fork(tmp_path)
    collector.amend_policy(policy(), **arguments)
    calls = []
    collector.opener = lambda *a, **k: (calls.append(1), Response(status=503))[1]
    collector.register_manifest('failure_fixture', [task(i) for i in range(1, 18)], policy='C')
    for index in range(1, 17):
        for _ in range(2):
            with pytest.raises(mod.CaptureError, match='503'):
                collector.fetch(task(index))
        with pytest.raises(mod.CaptureError, match='lifetime-attempt'):
            collector.fetch(task(index))
    with pytest.raises(mod.CaptureError, match='total-attempt'):
        collector.fetch(task(17))
    assert len(calls) == 32 and collector.snapshot()['packages']['C']['attempts'] == 32
