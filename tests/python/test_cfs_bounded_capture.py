"""Offline transport, lifetime accounting and crash-recovery fixtures."""
import copy
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import sys
import threading

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import cfs_bounded_capture as mod


class Response(io.BytesIO):
    def __init__(self, body=b'abcd', status=200, headers=None):
        super().__init__(body)
        self.status = status
        self.headers = {'Content-Length': str(len(body)), **(headers or {})}
        self.reads = 0
    def read(self, count):
        self.reads += 1
        return super().read(count)


def task(**changes):
    return {'id': 'catalog', 'url': 'https://www.ncei.noaa.gov/thredds/catalog/model-cfs_reanl_ts/catalog.html',
            'category': 'metadata', 'metadata_only': True, 'expected_status': 200, 'max_body_bytes': 8, **changes}


def capture(tmp_path, opener=None, prior=None):
    return mod.BoundedCapture(tmp_path/'fixture_runtime'/'capture', opener=opener or (lambda *a, **k: Response()),
                              prior_capture=prior, pace_seconds=0)


def register(c, t=None, phase='initial', policy='A'):
    t = task() if t is None else t
    c.register_manifest(phase, [t], policy)
    return t


def test_registration_and_constructor_never_request_and_unregistered_fetch_is_blocked(tmp_path):
    c = capture(tmp_path, lambda *a, **k: pytest.fail('Network before registration'))
    with pytest.raises(mod.CaptureError, match='registered'):
        c.fetch(task())
    register(c)
    assert c.summary()['attempts'] == 0


def test_success_cache_and_response_path_do_not_repeat_request(tmp_path):
    calls = []
    c = capture(tmp_path, lambda *a, **k: (calls.append(1), Response())[1])
    t = register(c)
    assert c.fetch(t)[0] == c.fetch(t)[0] == b'abcd'
    assert len(calls) == 1 and c.response_path(t).read_bytes() == b'abcd'
    assert c.summary()['charged_bytes'] == 4 and c.summary()['attempts'] == 1
    c.response_path(t).write_bytes(b'edit')
    with pytest.raises(mod.CaptureError, match='identity'):
        c.fetch(t)


@pytest.mark.parametrize('field,value', [('id', 'changed'), ('category', 'access'), ('max_body_bytes', 10),
                                      ('timeout_seconds', 20), ('phase', 'other')])
def test_stable_transport_key_excludes_policy_and_display_fields(field, value):
    changed = task(**{field: value})
    assert mod.transport_key(changed) == mod.transport_key(task())


def test_transport_key_distinguishes_method_range_and_representation():
    keys = {mod.transport_key(task()), mod.transport_key(task(method='HEAD')),
            mod.transport_key(task(headers={'Range': 'bytes=0-3'})),
            mod.transport_key(task(headers={'Accept': 'application/xml'}))}
    assert len(keys) == 4
    assert mod.transport_key(task(headers={'Accept-Encoding': 'identity'})) == mod.transport_key(task())


def test_cap_and_phase_amendments_retain_lifetime_attempt_ceiling(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(status=503))
    first = register(c)
    with pytest.raises(mod.CaptureError, match='503'): c.fetch(first)
    second = register(c, task(id='larger', max_body_bytes=10), 'amendment')
    with pytest.raises(mod.CaptureError, match='503'): c.fetch(second)
    third = register(c, task(id='third', max_body_bytes=12), 'third')
    with pytest.raises(mod.CaptureError, match='lifetime'): c.fetch(third)
    assert c.summary()['attempts'] == 2


def test_head_length_is_parent_metadata_not_response_body(tmp_path):
    response = Response(b'', headers={'Content-Length': '9000000000'})
    c = capture(tmp_path, lambda *a, **k: response)
    t = register(c, task(method='HEAD'))
    body, headers = c.fetch(t)
    assert body == b'' and headers['Content-Length'] == '9000000000'
    assert response.reads == c.summary()['charged_bytes'] == 0
    assert c.response_path(t).read_bytes() == b''


@pytest.mark.parametrize('content_range,length', [('bytes 0-3/100', '4'), ('bytes 1-4/100', '4'),
    ('bytes 0-3/bad', '4'), ('bytes 0-3/3', '4'), ('bytes 0-3/100', '3')])
def test_exact_range_status_start_end_total_and_length(tmp_path, content_range, length):
    response = Response(status=206, headers={'Content-Range': content_range, 'Content-Length': length})
    c = capture(tmp_path, lambda *a, **k: response)
    t = register(c, task(headers={'Range': 'bytes=0-3'}, expected_status=206, max_body_bytes=4))
    if (content_range, length) == ('bytes 0-3/100', '4'):
        assert c.fetch(t)[0] == b'abcd'
    else:
        with pytest.raises(mod.CaptureError): c.fetch(t)
        assert response.reads == 0


@pytest.mark.parametrize('status', [301, 302, 403, 429, 500])
def test_rejected_status_does_not_read_error_body(tmp_path, status):
    response = Response(b'x'*100, status=status)
    c = capture(tmp_path, lambda *a, **k: response)
    with pytest.raises(mod.CaptureError): c.fetch(register(c))
    assert response.reads == c.summary()['charged_bytes'] == c.summary()['active'] == 0


class InterruptChunk(bytes):
    def __len__(self):
        raise KeyboardInterrupt('after read before caller bookkeeping')


def test_interruption_after_read_return_charges_full_reservation(tmp_path):
    response = Response()
    response.read = lambda n: InterruptChunk(b'abcd')
    c = capture(tmp_path, lambda *a, **k: response)
    with pytest.raises(KeyboardInterrupt): c.fetch(register(c))
    s = c.summary()
    assert s['charged_bytes'] == 8 and s['observed_bytes'] == 0
    assert s['active'] == s['reserved_bytes'] == 0


def test_successful_retry_preserves_partial_and_uses_actual_body_path(tmp_path):
    first = Response()
    pieces = iter((b'ab', OSError('interrupted')))
    def read(count):
        part = next(pieces)
        if isinstance(part, Exception): raise part
        return part
    first.read = read
    responses = iter((first, Response()))
    c = capture(tmp_path, lambda *a, **k: next(responses))
    t = register(c)
    with pytest.raises(mod.CaptureError): c.fetch(t)
    assert c.fetch(t)[0] == b'abcd'
    assert c.response_path(t).name.endswith('attempt0002.response')
    assert len(list((c.root/'responses').iterdir())) == 2
    assert c.summary()['charged_bytes'] == 12


def make_prior(tmp_path):
    root = tmp_path/'prior'
    (root/'responses').mkdir(parents=True)
    body = root/'responses'/'catalog.response'
    body.write_bytes(b'abcd')
    old = task(id='old', max_body_bytes=4)
    tds = task(url='https://tds.gdex.ucar.edu/thredds/catalog/cfs/catalog.xml')
    records = {
        'small': {'task': task(id='small', max_body_bytes=2), 'attempts': 1, 'status': 'failed',
                  'http_status': 200, 'charged_bytes': 0},
        'old': {'task': old, 'attempts': 1, 'status': 'complete', 'http_status': 200,
                'body_path': 'responses/catalog.response', 'bytes': 4, 'sha256': mod.sha(b'abcd'),
                'headers': {'Content-Length': '4'}, 'charged_bytes': 4},
        'tds': {'task': tds, 'attempts': 2, 'status': 'failed', 'http_status': 429,
                'charged_bytes': 0, 'finished_at_utc': '2020-01-01T00:00:00+00:00'}}
    (root/'state.json').write_text(json.dumps({'active': 0, 'reserved_bytes': 0, 'requests': records,
                                               'category_charged': {'metadata': 4}}))
    return root, tds


def test_prior_caps_merge_attempts_and_verified_cache_without_new_charge(tmp_path):
    prior, _ = make_prior(tmp_path)
    c = capture(tmp_path, lambda *a, **k: pytest.fail('Imported cache made a request'), prior)
    t = register(c)
    assert c.fetch(t)[0] == b'abcd'
    state = c.snapshot()
    assert state['requests'][mod.transport_key(t)]['lifetime_attempts'] == 2
    assert c.summary()['attempts'] == c.summary()['charged_bytes'] == 0
    assert c.summary()['imported']['metadata_attempts'] == 4


def test_prior_throttle_requires_explicit_one_probe_recovery_without_counter_reset(tmp_path):
    prior, old_tds = make_prior(tmp_path)
    c = capture(tmp_path, prior=prior)
    fresh = register(c, task(url=old_tds['url']+'?new-catalog=1'), 'recovery_probe')
    with pytest.raises(mod.CaptureError, match='blocked'): c.fetch(fresh)
    c.register_recovery('tds.gdex.ucar.edu', 'approved lightweight catalogue recovery', '2020-01-01T00:10:00Z', probe_task=fresh)
    assert c.fetch(fresh)[0] == b'abcd'
    c.register_recovery('tds.gdex.ucar.edu', 'approved lightweight catalogue recovery', '2020-01-01T00:10:00Z', probe_task=fresh)
    assert c.snapshot()['hosts']['tds.gdex.ucar.edu']['recovery']['used'] == 1
    assert c.snapshot()['requests'][mod.transport_key(old_tds)]['lifetime_attempts'] == 2
    with pytest.raises(mod.CaptureError, match='lifetime'):
        c.fetch(register(c, old_tds, 'old_exhausted'))


def test_journal_is_authoritative_and_torn_journal_fails_closed(tmp_path):
    c = capture(tmp_path)
    t = register(c)
    c.fetch(t)
    cached = json.loads((c.root/'state.json').read_text())
    cached['charged_bytes'] = 0
    (c.root/'state.json').write_text(json.dumps(cached))
    assert capture(tmp_path).summary()['charged_bytes'] == 4
    with (c.root/'journal.jsonl').open('ab') as stream: stream.write(b'{torn')
    with pytest.raises(mod.CaptureError, match='Torn'): capture(tmp_path)


def test_offline_reconciliation_charges_abandoned_reservation_once(tmp_path):
    c = capture(tmp_path)
    t = register(c)
    key = mod.transport_key(t)
    with c._state() as s:
        s['requests'][key] = {'identity': mod.transport_identity(t), 'lifetime_attempts': 1,
            'prior_attempts': 0, 'cache': None, 'attempt_records': [{'status': 'inflight',
            'attempt': 1, 'reserved_bytes': 8, 'package': 'A'}]}
        for target in (s, s['packages']['A']):
            target['active'] = 1
            target['reserved_bytes'] = 8
    with pytest.raises(mod.CaptureError, match='Inflight'): c.fetch(t)
    assert c.reconcile()['settled'][0]['charged_bytes'] == 8
    assert c.reconcile()['settled'] == []
    assert c.summary()['charged_bytes'] == 8 and c.summary()['reserved_bytes'] == 0


def test_registration_is_immutable_and_package_A_rejects_physical_data(tmp_path):
    c = capture(tmp_path)
    register(c)
    with pytest.raises(mod.CaptureError, match='changed'):
        register(c, task(max_body_bytes=9))
    with pytest.raises(ValueError, match='metadata'):
        register(c, task(category='cfs', metadata_only=False), 'native')


@pytest.mark.parametrize('retry_after,early,permitted', [
    ('3600', '2020-01-01T00:10:00Z', '2020-01-01T01:00:00Z'),
    ('Wed, 01 Jan 2020 02:00:00 GMT', '2020-01-01T01:00:00Z', '2020-01-01T02:00:00Z'),
])
def test_recovery_honors_longer_retry_after_from_imported_failure(tmp_path, retry_after, early, permitted):
    prior, _ = make_prior(tmp_path)
    path = prior/'state.json'
    state = json.loads(path.read_text())
    state['requests']['tds']['headers'] = {'Retry-After': retry_after}
    path.write_text(json.dumps(state))
    c = capture(tmp_path, prior=prior)
    probe = register(c, task(url='https://tds.gdex.ucar.edu/thredds/catalog/cfs/recovery.xml'))
    with pytest.raises(mod.CaptureError, match='Retry-After'):
        c.register_recovery('tds.gdex.ucar.edu', 'registered provider recovery', early, probe_task=probe)
    c.register_recovery('tds.gdex.ucar.edu', 'registered provider recovery', permitted, probe_task=probe)
    assert c.summary()['attempts'] == 0


def test_ambiguous_retry_after_cannot_be_silently_ignored(tmp_path):
    prior, _ = make_prior(tmp_path)
    path = prior/'state.json'
    state = json.loads(path.read_text())
    state['requests']['tds']['headers'] = {'Retry-After': 'not a duration or date'}
    path.write_text(json.dumps(state))
    c = capture(tmp_path, prior=prior)
    probe = register(c, task(url='https://tds.gdex.ucar.edu/thredds/catalog/cfs/recovery.xml'))
    with pytest.raises(mod.CaptureError, match='Ambiguous'):
        c.register_recovery('tds.gdex.ucar.edu', 'registered provider recovery', '2020-01-02T00:00:00Z', probe_task=probe)


def test_missing_actual_failure_time_uses_conservative_closed_source_bound(tmp_path):
    prior, _ = make_prior(tmp_path)
    path = prior/'state.json'
    state = json.loads(path.read_text())
    state['requests']['tds'].pop('finished_at_utc')
    path.write_text(json.dumps(state))
    c = capture(tmp_path, prior=prior)
    probe = register(c, task(url='https://tds.gdex.ucar.edu/thredds/catalog/cfs/recovery.xml'))
    host = c.summary()['hosts']['tds.gdex.ucar.edu']
    assert host['failure_time_evidence'] == 'prior_closed_state_file_mtime_upper_bound'
    failed = datetime.fromisoformat(host['last_failure_utc'])
    with pytest.raises(mod.CaptureError, match='quiet'):
        c.register_recovery('tds.gdex.ucar.edu', 'registered provider recovery', failed.isoformat(), probe_task=probe)
    c.register_recovery('tds.gdex.ucar.edu', 'registered provider recovery', (failed+timedelta(minutes=10)).isoformat(), probe_task=probe)


def test_existing_v1_import_is_enriched_without_reset_or_double_charge(tmp_path):
    prior, _ = make_prior(tmp_path)
    path = prior/'state.json'
    old = json.loads(path.read_text())
    old['requests']['tds']['headers'] = {'Retry-After': '3600'}
    path.write_text(json.dumps(old))
    c = capture(tmp_path, prior=prior)
    before = c.summary()
    with c._state() as state:
        state['hosts']['tds.gdex.ucar.edu'].pop('headers')
        state['hosts']['tds.gdex.ucar.edu'].pop('failure_time_evidence')
    resumed = capture(tmp_path, prior=prior)
    probe = register(resumed, task(url='https://tds.gdex.ucar.edu/thredds/catalog/cfs/recovery.xml'))
    after = resumed.summary()
    assert after['imported'] == before['imported']
    assert after['attempts'] == after['charged_bytes'] == 0
    assert resumed.snapshot()['requests'][mod.transport_key(task())]['lifetime_attempts'] == 2
    with pytest.raises(mod.CaptureError, match='Retry-After'):
        resumed.register_recovery('tds.gdex.ucar.edu', 'registered provider recovery', '2020-01-01T00:10:00Z', probe_task=probe)


def test_second_throttle_closes_one_authorized_recovery_without_regrant(tmp_path):
    prior, old = make_prior(tmp_path)
    c = capture(tmp_path, lambda *a, **k: Response(status=429), prior)
    t = register(c, task(url=old['url']+'?catalog-probe=1'))
    c.register_recovery('tds.gdex.ucar.edu', 'one approved recovery', '2020-01-01T00:10:00Z', probe_task=t)
    with pytest.raises(mod.CaptureError, match='429'): c.fetch(t)
    c.register_recovery('tds.gdex.ucar.edu', 'one approved recovery', '2020-01-01T00:10:00Z', probe_task=t)
    with pytest.raises(mod.CaptureError, match='blocked'): c.fetch(t)
    with pytest.raises(mod.CaptureError, match='cannot be reset'):
        c.register_recovery('tds.gdex.ucar.edu', 'another label', '2020-01-02T00:00:00Z', probe_task=t)
    assert c.summary()['attempts'] == 1


@pytest.mark.parametrize('body,length,complete', [(b'abcd', None, True), (b'abcdefgh', None, False),
                                               (b'ab', '4', False)])
def test_unknown_length_and_truncation_are_bounded_and_truthful(tmp_path, body, length, complete):
    response = Response(body, headers={'Content-Length': length})
    c = capture(tmp_path, lambda *a, **k: response)
    t = register(c)
    if complete:
        assert c.fetch(t)[0] == body
    else:
        with pytest.raises(mod.CaptureError): c.fetch(t)
    assert c.summary()['charged_bytes'] == len(body)
    assert c.summary()['active'] == c.summary()['reserved_bytes'] == 0


def test_declared_overflow_and_package_allowance_fail_before_read_or_open(tmp_path):
    response = Response(b'x'*20)
    calls = []
    c = capture(tmp_path, lambda *a, **k: (calls.append(1), response)[1])
    t = register(c)
    with pytest.raises(mod.CaptureError, match='exceeds'): c.fetch(t)
    assert response.reads == 0
    with c._state() as state:
        state['packages']['A']['charged_bytes'] = mod.POLICY['A']['bytes']-4
    with pytest.raises(mod.CaptureError, match='allowance'): c.fetch(t)
    assert len(calls) == 1


def test_prior_cache_and_imported_source_cannot_change_unnoticed(tmp_path):
    prior, _ = make_prior(tmp_path)
    c = capture(tmp_path, prior=prior)
    t = register(c)
    (prior/'responses/catalog.response').write_bytes(b'edit')
    with pytest.raises(mod.CaptureError, match='identity'): c.fetch(t)
    (prior/'state.json').write_text('{}')
    with pytest.raises(mod.CaptureError, match='changed'): capture(tmp_path, prior=prior)


def test_package_switch_keeps_one_lifetime_counter_and_separate_new_costs(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(status=503))
    first = register(c)
    with pytest.raises(mod.CaptureError): c.fetch(first)
    second = register(c, task(id='native', category='cfs', metadata_only=False), 'native', 'B')
    with pytest.raises(mod.CaptureError): c.fetch(second)
    third = register(c, task(id='third', category='cfs', metadata_only=False), 'third', 'B')
    with pytest.raises(mod.CaptureError, match='lifetime'): c.fetch(third)
    assert c.summary()['packages']['A']['attempts'] == c.summary()['packages']['B']['attempts'] == 1


def test_reconciliation_refuses_a_live_fetch_even_in_another_instance(tmp_path):
    began, finish = threading.Event(), threading.Event()
    def opener(*args, **kwargs):
        began.set()
        assert finish.wait(timeout=5)
        return Response()
    c = capture(tmp_path, opener)
    t = register(c)
    errors = []
    def run():
        try: c.fetch(t)
        except BaseException as exc: errors.append(exc)
    worker = threading.Thread(target=run)
    worker.start()
    try:
        assert began.wait(timeout=5)
        other = capture(tmp_path)
        with pytest.raises(mod.CaptureError, match='active'):
            other.reconcile()
    finally:
        finish.set()
        worker.join(timeout=5)
    assert not errors and c.summary()['active'] == 0


def test_cached_range_rechecks_parent_total_without_network_or_new_charge(tmp_path):
    calls = []
    c = capture(tmp_path, lambda *a, **k: (calls.append(1), Response(
        status=206, headers={'Content-Range': 'bytes 0-3/100'}))[1])
    original = register(c, task(headers={'Range': 'bytes=0-3'}, expected_status=206,
                                max_body_bytes=4, expected_total_bytes=100))
    assert c.fetch(original)[0] == b'abcd'
    amended = register(c, {**original, 'id': 'new_parent', 'expected_total_bytes': 101}, 'parent_change')
    assert mod.transport_key(original) == mod.transport_key(amended)
    with pytest.raises(mod.CaptureError, match='total'):
        c.fetch(amended)
    with pytest.raises(mod.CaptureError, match='total'):
        c.response_path(amended)
    assert calls == [1] and c.summary()['charged_bytes'] == 4


@pytest.mark.parametrize('header,value', [('Content-Range', 'bytes 1-4/100'),
    ('Content-Length', '3'), ('Content-Encoding', 'gzip'), ('Content-Range', 'bytes 0-3/*')])
def test_cached_range_revalidates_headers_independently_of_body_hash(tmp_path, header, value):
    c = capture(tmp_path, lambda *a, **k: Response(status=206,
        headers={'Content-Range': 'bytes 0-3/100'}))
    t = register(c, task(headers={'Range': 'bytes=0-3'}, expected_status=206, max_body_bytes=4))
    c.fetch(t)
    with c._state() as state:
        state['requests'][mod.transport_key(t)]['cache']['headers'][header] = value
    with pytest.raises(mod.CaptureError):
        c.fetch(t)
    assert c.summary()['attempts'] == 1


def test_conditional_parent_guard_is_part_of_transport_identity_and_verified(tmp_path):
    guarded = task(headers={'If-Match': '"edition-a"'})
    other = task(headers={'If-Match': '"edition-b"'})
    assert mod.transport_key(guarded) != mod.transport_key(other)
    assert mod.transport_key(task(headers={'If-Unmodified-Since': 'Wed, 01 Jan 2020 00:00:00 GMT'})) != mod.transport_key(task())
    response = Response(headers={'ETag': '"edition-b"'})
    c = capture(tmp_path, lambda *a, **k: response)
    with pytest.raises(mod.CaptureError, match='ETag'):
        c.fetch(register(c, guarded))
    assert response.reads == 0


@pytest.mark.parametrize('etag', ['*', 'W/"weak"', '"one", "two"'])
def test_conditional_guard_requires_one_explicit_strong_etag(tmp_path, etag):
    with pytest.raises(ValueError, match='strong'):
        register(capture(tmp_path), task(headers={'If-Match': etag}))


def test_recovery_only_permits_the_exact_registered_probe(tmp_path):
    prior, old = make_prior(tmp_path)
    calls = []
    c = capture(tmp_path, lambda *a, **k: (calls.append(1), Response())[1], prior)
    probe = register(c, task(url=old['url']+'?declared_probe=1'), 'declared_probe')
    other = register(c, task(url=old['url']+'?undeclared=1'), 'other_probe')
    native = register(c, task(url=old['url']+'?native=1', category='cfs', metadata_only=False), 'native_probe', 'B')
    c.register_recovery('tds.gdex.ucar.edu', 'one named metadata probe', '2020-01-01T00:10:00Z', probe_task=probe)
    for forbidden in (other, native):
        with pytest.raises(mod.CaptureError, match='blocked'):
            c.fetch(forbidden)
    assert calls == [] and c.snapshot()['hosts']['tds.gdex.ucar.edu']['recovery']['used'] == 0
    assert c.fetch(probe)[0] == b'abcd'
    assert calls == [1] and c.snapshot()['hosts']['tds.gdex.ucar.edu']['recovery']['used'] == 1


@pytest.mark.parametrize('changes', [{'metadata_only': False}, {'metadata_only': None},
    {'category': 'cfs'}, {'max_body_bytes': 1024**2+1},
    {'url': 'https://www.ncei.noaa.gov/catalog.xml'}])
def test_recovery_rejects_nonmetadata_large_or_different_host_probe(tmp_path, changes):
    prior, old = make_prior(tmp_path)
    c = capture(tmp_path, prior=prior)
    probe = register(c, task(**{'url': old['url']+'?probe=1', **changes}), 'probe', 'B')
    with pytest.raises(ValueError, match='metadata-only'):
        c.register_recovery('tds.gdex.ucar.edu', 'not a valid probe', '2020-01-01T00:10:00Z', probe_task=probe)
    assert c.summary()['attempts'] == 0


def test_recovery_rejects_missing_or_unregistered_descriptor(tmp_path):
    prior, old = make_prior(tmp_path)
    c = capture(tmp_path, prior=prior)
    with pytest.raises(ValueError, match='declared'):
        c.register_recovery('tds.gdex.ucar.edu', 'no probe', '2020-01-01T00:10:00Z')
    with pytest.raises(mod.CaptureError, match='registered'):
        c.register_recovery('tds.gdex.ucar.edu', 'unregistered probe', '2020-01-01T00:10:00Z',
            probe_task=task(url=old['url']+'?unregistered=1'))


def test_legacy_used_recovery_cannot_be_reset_or_consume_a_new_request(tmp_path):
    prior, old = make_prior(tmp_path)
    c = capture(tmp_path, lambda *a, **k: pytest.fail('Legacy authorization caused a request'), prior)
    t = register(c, task(url=old['url']+'?new=1'))
    legacy = {'reason': 'historic recovery', 'not_before': '2020-01-01T00:10:00+00:00', 'max_attempts': 1}
    with c._state() as state:
        state['hosts']['tds.gdex.ucar.edu']['recovery'] = {'authorization': legacy, 'used': 1}
    with pytest.raises(mod.CaptureError, match='blocked'):
        c.fetch(t)
    with pytest.raises(mod.CaptureError, match='cannot be reset'):
        c.register_recovery('tds.gdex.ucar.edu', 'historic recovery', '2020-01-01T00:10:00Z', probe_task=t)
    saved = c.snapshot()['hosts']['tds.gdex.ucar.edu']['recovery']
    assert saved == {'authorization': legacy, 'used': 1} and c.summary()['attempts'] == 0
