"""Offline chained-policy, original-route and frozen-execution checks."""
import copy
import io
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import run_cfs_fixed_day_campaign as base
import source_parent_recovery_capture as runner
import test_source_evidence_policy as prior


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def denied(*a, **k): pytest.fail('Original-parent test attempted real network')
    monkeypatch.setattr(socket.socket, 'connect', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)


def put(path, value):
    path.write_bytes(capture.canonical(value)); return access.identity(path)


def setup(tmp_path):
    old, args, _ = prior.fixture(tmp_path)
    old.amend_source_evidence_policy(**args)
    old.register_manifest('two_named', [prior.task(0), prior.task(1)])
    old.fetch(prior.task(0)); old.fetch(prior.task(1))
    parent = old.root.parent
    target = tmp_path / 'recovery_runtime' / 'capture_stage'
    base.fork_preserved(parent, target, preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    c = capture.BoundedCapture(target / 'capture', policy=capture.SOURCE_EVIDENCE_POLICY,
                              opener=lambda *a, **k: prior.Response(), pace_seconds=0)
    html = target / 'C00765.html'
    html.write_text('<html>C00765<a href="' + capture.ORIGINAL_PARENT_URL + '">Original archive</a></html>')
    links = put(target / 'links.json', [{'href': capture.ORIGINAL_PARENT_URL}])
    received = put(target / 'metadata_receipt.json', {'kind': 'cfs_targeted_source_evidence_capture',
        'complete': True, 'records': [{'url': 'https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC00765',
                                    'complete': True, 'body': access.identity(html)}]})
    task = {'id': 'original_archive_index', 'url': capture.ORIGINAL_PARENT_URL, 'method': 'GET',
            'category': 'metadata', 'metadata_only': True, 'expected_status': 200,
            'max_body_bytes': 256 * 1024, 'timeout_seconds': 30, 'automatic_retries': 0}
    manifest = put(target / 'manifest.json', {'kind': 'cfs_original_parent_recovery_manifest',
        'tasks': [task], 'maximum_new_requests': 1, 'maximum_new_body_bytes': 256 * 1024,
        'automatic_retries': 0, 'redirects_followed': False, 'automatic_child_requests': False,
        'historical_eligibility': 'UNKNOWN', 'source_adopted': False, 'model_fits_started': 0,
        'parent_runtime': str(parent), 'parent_state': access.identity(parent / 'capture/state.json'),
        'parent_journal': access.identity(parent / 'capture/journal.jsonl'),
        'route_evidence': {'source_body': access.identity(html), 'explicit_link_extraction': links,
                           'capture_receipt': received}})
    auth = put(target / 'auth.json', {'kind': 'cfs_original_parent_capture_authorization',
        'scope_urls': [capture.ORIGINAL_PARENT_URL], 'maximum_new_requests': 1,
        'maximum_new_body_bytes': 256 * 1024, 'old_A_logical_requests': 42,
        'new_A_logical_requests': 43, 'source_adopted': False, 'model_fits_started': 0})
    kwargs = {'expected_state': access.identity(target / 'capture/state.json'),
              'expected_journal': access.identity(target / 'capture/journal.jsonl'),
              'parent': access.identity(target / 'capture_fork.json'), 'authorization': auth,
              'manifest': manifest, 'reason': 'One literal original-archive holdings index'}
    return c, kwargs, task, old


def test_chained_amendment_changes_only_policy_revision_and_amendment(tmp_path):
    c, kwargs, task, parent = setup(tmp_path)
    before = c.snapshot(); parent_identity = access.identity(parent.root / 'state.json')
    c.amend_original_parent_policy(**kwargs)
    after = c.snapshot(); comparison = copy.deepcopy(after)
    for key in ('policy', 'policy_amendments', 'revision'): comparison[key] = before[key]
    assert comparison == before
    assert after['packages'] == before['packages'] and after['attempts'] == 3
    assert after['hosts']['tds.gdex.ucar.edu']['blocked']
    assert access.identity(parent.root / 'state.json') == parent_identity
    assert capture.BoundedCapture(c.root, policy=capture.ORIGINAL_PARENT_POLICY).snapshot() == after
    c.register_manifest('archive_index', [task])
    assert len(c.snapshot()['packages']['A']['logical_keys']) == 43
    assert c.fetch(task)[0] == b'abcd'
    assert c.summary()['attempts'] == 4


@pytest.mark.parametrize('fault', ['url', 'third_party', 'native', 'bytes', 'timeout', 'retry', 'child', 'redirect', 'two_tasks', 'eligible', 'anchor', 'receipt', 'boolean_request_count'])
def test_unapproved_or_unbound_scope_refused_without_state_change(tmp_path, fault):
    c, kwargs, _, _ = setup(tmp_path); before = access.identity(c.root / 'state.json')
    p = Path(kwargs['manifest']['path']); value = json.loads(p.read_bytes())
    if fault == 'url': value['tasks'][0]['url'] += 'time-series/'
    if fault == 'third_party': value['tasks'][0]['url'] = 'https://gdex.ucar.edu/example'
    if fault == 'native': value['tasks'][0]['metadata_only'] = False
    if fault == 'bytes': value['tasks'][0]['max_body_bytes'] += 1
    if fault == 'timeout': value['tasks'][0]['timeout_seconds'] = 31
    if fault == 'retry': value['tasks'][0]['automatic_retries'] = 1
    if fault == 'child': value['automatic_child_requests'] = True
    if fault == 'redirect': value['redirects_followed'] = True
    if fault == 'two_tasks': value['tasks'].append(copy.deepcopy(value['tasks'][0]))
    if fault == 'boolean_request_count': value['maximum_new_requests'] = True
    if fault == 'eligible': value['historical_eligibility'] = 'PASS'
    if fault == 'anchor':
        Path(value['route_evidence']['source_body']['path']).write_text('missing original link')
    if fault == 'receipt':
        ref = value['route_evidence']['capture_receipt']; body = json.loads(Path(ref['path']).read_bytes())
        body['records'][0]['body']['sha256'] = '0' * 64
        value['route_evidence']['capture_receipt'] = put(Path(ref['path']), body)
    kwargs['manifest'] = put(p, value)
    with pytest.raises((ValueError, capture.CaptureError, KeyError)):
        c.amend_original_parent_policy(**kwargs)
    assert access.identity(c.root / 'state.json') == before


def test_original_parent_cannot_be_replaced_by_older_fork(tmp_path):
    c, kwargs, _, _ = setup(tmp_path)
    p = Path(kwargs['manifest']['path']); d = json.loads(p.read_bytes())
    d['parent_state'] = kwargs['expected_state']; kwargs['manifest'] = put(p, d)
    before = access.identity(c.root / 'state.json')
    with pytest.raises(capture.CaptureError, match='latest closed parent'):
        c.amend_original_parent_policy(**kwargs)
    assert access.identity(c.root / 'state.json') == before


def test_new_or_unamended_namespace_cannot_claim_A43(tmp_path):
    c, _, _, _ = setup(tmp_path)
    with pytest.raises(capture.CaptureError): capture.BoundedCapture(c.root, policy=capture.ORIGINAL_PARENT_POLICY)
    with pytest.raises(capture.CaptureError):
        capture.BoundedCapture(tmp_path / 'fresh_runtime/capture', policy=capture.ORIGINAL_PARENT_POLICY)


def test_A43_scope_preserves_old_document_limits_and_refuses_children(tmp_path):
    c, kwargs, task, _ = setup(tmp_path); c.amend_original_parent_policy(**kwargs)
    before = access.identity(c.root / 'state.json')
    for illegal in (dict(task, url=task['url'] + '1993/'), dict(task, max_body_bytes=262145),
                    dict(prior.task(0), max_body_bytes=99)):
        with pytest.raises(capture.CaptureError): c.register_manifest('illegal', [illegal])
        assert access.identity(c.root / 'state.json') == before


def test_explicit_A43_fork_preserves_exhausted_requests_and_default_refuses(tmp_path):
    c, kwargs, task, _ = setup(tmp_path); c.amend_original_parent_policy(**kwargs)
    c.register_manifest('original_archive', [task]); c.fetch(task)
    class Failed(io.BytesIO):
        status = 404
        def __init__(self): super().__init__(b''); self.headers = {'Content-Length': '0'}
    c.opener = lambda *a, **k: Failed()
    for _ in range(2):
        with pytest.raises(capture.CaptureError): c.fetch(prior.task(101))
    state = c.snapshot()
    with pytest.raises(ValueError): base.fork_preserved(c.root.parent, tmp_path / 'future_runtime/default')
    target = tmp_path / 'future_runtime/explicit'
    base.fork_preserved(c.root.parent, target, preserved_policy=capture.ORIGINAL_PARENT_POLICY)
    def no_wire(*a, **k): pytest.fail('Exhausted or cached request reached wire')
    future = capture.BoundedCapture(target / 'capture', policy=capture.ORIGINAL_PARENT_POLICY,
                                    opener=no_wire, pace_seconds=0)
    assert future.snapshot()['attempts'] == state['attempts']
    assert future.snapshot()['packages'] == state['packages']
    assert future.fetch(task)[0] == b'abcd'
    with pytest.raises(capture.CaptureError, match='lifetime-attempt'):
        future.fetch(prior.task(101))
    assert future.snapshot()['attempts'] == state['attempts']


def test_old_document_authorization_tampering_is_detected_in_A43_chain(tmp_path):
    c, kwargs, _, _ = setup(tmp_path); c.amend_original_parent_policy(**kwargs)
    old = c.snapshot()['policy_amendments'][-2]['authorization']
    Path(old['path']).write_text('{}')
    with pytest.raises(capture.CaptureError): capture.BoundedCapture(c.root, policy=capture.ORIGINAL_PARENT_POLICY)


def test_failed_original_index_get_cannot_retry_after_preserved_fork(tmp_path):
    c, kwargs, task, _ = setup(tmp_path); c.amend_original_parent_policy(**kwargs)
    c.register_manifest('original_archive', [task])
    calls = []
    class Failed(io.BytesIO):
        status = 404
        def __init__(self): super().__init__(b''); self.headers = {'Content-Length': '0'}
    def once(*a, **k): calls.append(1); return Failed()
    c.opener = once
    with pytest.raises(capture.CaptureError): c.fetch(task)
    with pytest.raises(capture.CaptureError, match='single-request authorization exhausted'): c.fetch(task)
    target = tmp_path / 'future_runtime/after_failed_index'
    base.fork_preserved(c.root.parent, target, preserved_policy=capture.ORIGINAL_PARENT_POLICY)
    def no_wire(*a, **k): pytest.fail('One-request authorization retried after a fork')
    future = capture.BoundedCapture(target / 'capture', policy=capture.ORIGINAL_PARENT_POLICY, opener=no_wire)
    with pytest.raises(capture.CaptureError, match='single-request authorization exhausted'): future.fetch(task)
    assert calls == [1]
    assert future.snapshot()['attempts'] == c.snapshot()['attempts'] == 4


def test_original_policy_cannot_change_other_limits():
    for package, key in [('A', 'bytes'), ('A', 'attempts'), ('B', 'workers'), ('C', 'retained_bytes')]:
        policy = copy.deepcopy(capture.ORIGINAL_PARENT_POLICY); policy[package][key] += 1
        with pytest.raises(ValueError): capture.validate_policy(policy)


def test_runner_requires_frozen_entrypoint_before_any_transport(tmp_path):
    with pytest.raises(ValueError, match='frozen_entrypoint_required'): runner.execute(tmp_path)


def test_preimport_freeze_rejects_changed_core(tmp_path, monkeypatch):
    folder = tmp_path / 'sources'; folder.mkdir()
    for name in (*runner.SOURCE_NAMES, 'campaign.json'): (folder / name).write_text('fixture')
    (tmp_path / 'source_freeze.json').write_bytes(capture.canonical([access.identity(p) for p in folder.iterdir()]))
    monkeypatch.setattr(runner, '__file__', str(folder / 'source_parent_recovery_capture.py'))
    runner._bootstrap(tmp_path)
    (folder / 'cfs_bounded_capture.py').write_text('changed')
    with pytest.raises(ValueError): runner._bootstrap(tmp_path)
