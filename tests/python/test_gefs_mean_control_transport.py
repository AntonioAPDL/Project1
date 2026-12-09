"""Actual legacy Budget/Storage/payload with fake public HTTP responses only."""
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import Request

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_mean_control_transport as m
import gefs_transport_recovery as core
import prepare_gefs_remaining_origins as original


INDEX = (b'1:0:d=2021012200:SOILW:0-0.1 m below ground:54 hour fcst:ENS=mean\n'
         b'2:10:d=2021012200:APCP:surface:48-54 hour acc fcst:ENS=mean\n'
         b'3:20:d=2021012200:TMP:2 m above ground:54 hour fcst:ENS=mean\n')
STAMP = 'Fri, 22 Jan 2021 04:00:00 GMT'


def item(role='provider_mean'):
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = f'gefs.20210122/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f054'
    return {'origin': '2021-01-23', 'issue': '2021-01-22', 'role': role,
        'lead': 54, 'key': key, 'url': m.HTTP+key}


def inventory(task):
    return {task['origin']: {'objects': {
        task['key']: {'size': 30, 'etag': '"parent-etag"', 'last_modified': '2021-01-22T04:00:00Z'},
        task['key']+'.idx': {'size': len(INDEX), 'etag': '"index-etag"', 'last_modified': '2021-01-22T04:00:00Z'}}}}


class Raw:
    def __init__(self, data, fail_after=None):
        self.data, self.offset, self.fail_after, self.reads = data, 0, fail_after, 0
    def read(self, count, decode_content=False):
        assert decode_content is False
        self.reads += 1
        if self.fail_after is not None and self.offset >= self.fail_after:
            raise ConnectionResetError('fixture partial connection failure')
        end = min(self.offset+count, len(self.data))
        if self.fail_after is not None:
            end = min(end, self.fail_after)
        value = self.data[self.offset:end]; self.offset = end
        return value


class Response:
    def __init__(self, url, data, *, native=False, status=None, headers=None, fail_after=None):
        self.url, self.closed = url, False
        self.status_code = (206 if native else 200) if status is None else status
        self.headers = {'Content-Length': str(len(data)), 'ETag': '"parent-etag"' if native else '"index-etag"',
            'Last-Modified': STAMP, 'Content-Encoding': None, 'Content-Range': 'bytes 0-9/30' if native else None}
        self.headers.update(headers or {})
        self.raw = Raw(data, fail_after)
    def close(self):
        self.closed = True


@pytest.fixture
def environment(tmp_path, monkeypatch):
    task = item(); objects = inventory(task)
    queue, sessions, calls = [], [], []
    class Cookies:
        def clear(self):
            pass
    class Session:
        def __init__(self):
            self.trust_env, self.cookies, self.closed, self.adapters = True, Cookies(), False, []
            sessions.append(self)
        def mount(self, prefix, adapter):
            self.adapters.append((prefix, adapter))
        def get(self, url, *, headers, timeout, allow_redirects, stream):
            assert self.trust_env is False
            assert allow_redirects is False and stream is True and timeout == 30
            assert len(self.adapters) == 1 and self.adapters[0][1].max_retries.total == 0
            calls.append({'url': url, 'headers': headers})
            assert queue, 'Unplanned fake wire request'
            response = queue.pop(0)
            return response
        def close(self):
            self.closed = True
    monkeypatch.setattr(original.pooled.requests, 'Session', Session)
    for name in ('indexes', 'native_messages', 'responses'):
        (tmp_path/name).mkdir()
    (tmp_path/'requests.jsonl').touch()
    limits = {'source_body_bytes': 4*1024**2, 'index_body_bytes': 1024**2,
        'retained_bytes': 16*1024**2, 'workers': 1, 'maximum_attempts_per_request': 2,
        'maximum_total_attempts': 6, 'minimum_free_bytes': 0}
    storage = original.Storage(tmp_path, limits)
    budget = original.Budget(tmp_path, limits, storage, 'native')
    return {'task': task, 'objects': objects, 'queue': queue, 'sessions': sessions,
        'calls': calls, 'root': tmp_path, 'limits': limits, 'budget': budget}


def get_index(env, payload):
    task = env['task']; obj = env['objects'][task['origin']]['objects'][task['key']+'.idx']
    return payload(task['url']+'.idx', env['budget'], env['root'], obj)


def get_native(env, payload, *, start=0, end=9):
    task = env['task']; obj = env['objects'][task['origin']]['objects'][task['key']]
    return payload(task['url'], env['budget'], env['root'], obj, start=start, end=end)


def test_actual_geavg_url_index_and_range_use_legacy_accounting(environment):
    env = environment; task = env['task']
    before_fetch, before_opener = original.daily.fetch_exact, original.metadata.open_metadata
    index = Response(task['url']+'.idx', INDEX)
    native = Response(task['url'], b'S'*10, native=True)
    env['queue'].extend([index, native])
    with m.transport(original, core, [task], env['objects']) as payload:
        assert isinstance(payload.opener, core.FreshOpener)
        assert get_index(env, payload)[0] == INDEX
        assert get_native(env, payload)[0] == b'S'*10
        # Cache hits retain actual payload and perform no new wire request.
        assert get_native(env, payload)[0] == b'S'*10
    assert original.daily.fetch_exact is before_fetch
    assert original.metadata.open_metadata is before_opener
    assert env['budget'].bytes == env['budget'].observed_bytes == len(INDEX)+10
    assert env['budget'].request_attempts == env['budget'].new_requests == 2
    assert env['budget'].index_bytes == len(INDEX)
    assert env['budget'].uncertain_bytes == 0
    assert not env['budget'].pending and not env['budget'].reservations
    assert len(env['calls']) == 2
    headers = [{k.lower(): v for k, v in call['headers'].items()} for call in env['calls']]
    assert headers[0]['if-match'] == '"index-etag"' and 'range' not in headers[0]
    assert headers[1]['if-match'] == '"parent-etag"' and headers[1]['range'] == 'bytes=0-9'
    assert all(response.closed for response in (index, native))
    assert all(session.closed for session in env['sessions'])


def test_control_uses_the_same_isolated_exact_transport(environment):
    env = environment; task = item('control'); objects = inventory(task)
    env.update(task=task, objects=objects)
    env['queue'].append(Response(task['url']+'.idx', INDEX))
    with m.transport(original, core, [task], objects) as payload:
        assert get_index(env, payload)[0] == INDEX
    assert env['calls'][0]['url'] == task['url']+'.idx'


@pytest.mark.parametrize('failure', ['unknown_url', 'full_parent', 'no_index', 'metadata'])
def test_unplanned_requests_refused_before_wire(environment, failure):
    env = environment; task = env['task']; parent = env['objects'][task['origin']]['objects'][task['key']]
    with m.transport(original, core, [task], env['objects']) as payload:
        with pytest.raises(ValueError):
            if failure == 'unknown_url':
                payload(task['url'].replace('f054', 'f060')+'.idx', env['budget'], env['root'], {})
            elif failure == 'full_parent':
                get_native(env, payload, start=None, end=None)
            elif failure == 'no_index':
                get_native(env, payload)
            else:
                payload(task['url']+'.idx', env['budget'], env['root'], parent)
    assert env['calls'] == [] and env['budget'].request_attempts == env['budget'].bytes == 0


def test_wrong_selected_range_refused_even_with_valid_index(environment):
    env = environment; env['queue'].append(Response(env['task']['url']+'.idx', INDEX))
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        get_index(env, payload)
        with pytest.raises(ValueError, match='not selected'):
            get_native(env, payload, start=1, end=9)
    assert len(env['calls']) == 1


@pytest.mark.parametrize('bad_headers', [
    {'Authorization': 'fixture'}, {'Cookie': 'fixture'}, {'Proxy-Authorization': 'fixture'},
    {'Accept-Encoding': 'gzip'}, {'If-Match': '"wrong"'}, {'Range': 'bytes=0-9'}])
def test_direct_opener_auth_encoding_and_range_guards(environment, bad_headers):
    env = environment; task = env['task']
    headers = {'Accept-Encoding': 'identity', 'If-Match': '"index-etag"', **bad_headers}
    with m.transport(original, core, [task], env['objects']) as payload:
        with pytest.raises(ValueError):
            payload.opener(Request(task['url']+'.idx', headers=headers))
    assert env['calls'] == [] and env['sessions'] == []


def test_redirect_rejected_without_body_or_retry(environment):
    env = environment; response = Response(env['task']['url']+'.idx', INDEX, status=302)
    env['queue'].append(response)
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        with pytest.raises(ValueError, match='HTTP status'):
            get_index(env, payload)
    assert response.raw.reads == 0 and response.closed
    assert env['budget'].request_attempts == 1 and env['budget'].bytes == 0
    assert len(env['calls']) == 1


@pytest.mark.parametrize('header,value', [('ETag', '"changed"'),
    ('Last-Modified', 'Fri, 22 Jan 2021 04:00:01 GMT'), ('Content-Length', '999999'),
    ('Content-Length', '0'), ('Content-Length', '1.5'), ('Content-Encoding', 'gzip')])
def test_header_disagreement_rejected_before_body(environment, header, value):
    env = environment; response = Response(env['task']['url']+'.idx', INDEX, headers={header: value})
    env['queue'].append(response)
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        with pytest.raises(ValueError):
            get_index(env, payload)
    assert response.raw.reads == 0 and response.closed
    assert env['budget'].request_attempts == 1 and env['budget'].bytes == 0


def test_wrong_parent_content_range_rejected_before_native_body(environment):
    env = environment; response = Response(env['task']['url'], b'S'*10, native=True,
                                          headers={'Content-Range': 'bytes 0-9/31'})
    env['queue'].extend([Response(env['task']['url']+'.idx', INDEX), response])
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        get_index(env, payload)
        with pytest.raises(ValueError, match='size or exact range'):
            get_native(env, payload)
    assert response.raw.reads == 0 and env['budget'].bytes == len(INDEX)


def test_body_reservation_refuses_insufficient_remaining_budget(environment):
    env = environment; env['queue'].append(Response(env['task']['url']+'.idx', INDEX))
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        get_index(env, payload)
        env['budget'].maximum = env['budget'].bytes+9
        with pytest.raises(RuntimeError, match='Insufficient unreserved'):
            get_native(env, payload)
    assert len(env['calls']) == env['budget'].request_attempts == 1
    assert not env['budget'].reservations


def test_partial_failure_charges_uncertainty_retry_once_and_restores_lifetime(environment):
    env = environment; task = env['task']
    bad = Response(task['url'], b'S'*10, native=True, fail_after=3)
    good = Response(task['url'], b'S'*10, native=True)
    env['queue'].extend([Response(task['url']+'.idx', INDEX), bad, good])
    with m.transport(original, core, [task], env['objects']) as payload:
        payload.sleep = lambda seconds: None
        get_index(env, payload)
        assert get_native(env, payload)[0] == b'S'*10
        assert payload.retries_started == payload.retries_succeeded == 1
    budget = env['budget']
    assert budget.request_attempts == 3
    assert budget.bytes == len(INDEX)+20
    assert budget.observed_bytes == len(INDEX)+13 and budget.uncertain_bytes == 7
    assert bad.closed and good.closed and not budget.pending and not budget.reservations
    restored = original.Budget(env['root'], env['limits'], original.Storage(env['root'], env['limits']), 'native')
    assert (restored.bytes, restored.observed_bytes, restored.uncertain_bytes, restored.request_attempts) == (
        budget.bytes, budget.observed_bytes, budget.uncertain_bytes, budget.request_attempts)
    env['budget'] = restored
    with m.transport(original, core, [task], env['objects']) as payload:
        assert get_native(env, payload)[0] == b'S'*10
        assert restored.new_requests == 0
        core.response_receipt(env['root'], task['url'], 0, 9).unlink()
        with pytest.raises(ValueError, match='lifetime attempt cap'):
            get_native(env, payload)
    assert len(env['calls']) == 3


def test_callbacks_restored_when_caller_raises(environment):
    env = environment; before = original.daily.fetch_exact, original.metadata.open_metadata
    with pytest.raises(RuntimeError, match='fixture abort'):
        with m.transport(original, core, [env['task']], env['objects']):
            raise RuntimeError('fixture abort')
    assert (original.daily.fetch_exact, original.metadata.open_metadata) == before


def test_unexpected_response_url_closed_without_body(environment):
    env = environment
    response = Response(env['task']['url'].replace('f054', 'f060')+'.idx', INDEX)
    env['queue'].append(response)
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        with pytest.raises(ValueError, match='response URL changed'):
            get_index(env, payload)
    assert response.closed and response.raw.reads == 0
    assert env['budget'].request_attempts == 1 and env['budget'].bytes == 0


def test_non_get_request_rejected_before_session_creation(environment):
    env = environment
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        request = Request(env['task']['url']+'.idx', method='POST',
                          headers={'Accept-Encoding': 'identity', 'If-Match': '"index-etag"'})
        with pytest.raises(ValueError, match='GETs only'):
            payload.opener(request)
    assert env['sessions'] == env['calls'] == []


def test_unmodified_two_mib_field_limit(environment):
    env = environment; env['queue'].append(Response(env['task']['url']+'.idx', INDEX))
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        get_index(env, payload)
        with pytest.raises(ValueError, match='bounded selected-field range'):
            get_native(env, payload, start=0, end=2*1024**2)
    assert len(env['calls']) == 1


def test_tampered_index_cache_blocks_native_before_wire(environment):
    env = environment; env['queue'].append(Response(env['task']['url']+'.idx', INDEX))
    with m.transport(original, core, [env['task']], env['objects']) as payload:
        get_index(env, payload)
        receipt = core.response_receipt(env['root'], env['task']['url']+'.idx', None, None)
        record = json.loads(receipt.read_text())
        Path(record['payload']['path']).write_bytes(INDEX+b'\n')
        with pytest.raises(ValueError, match='identity changed'):
            get_native(env, payload)
    assert len(env['calls']) == 1


def test_abandoned_native_reservation_is_charged_on_actual_budget_restore(environment):
    env = environment; budget = env['budget']; url = env['task']['url']
    budget.before_request(url, 0, 9)
    budget.reserve(10)
    request_id = hashlib.sha256(f'{url}:0:9'.encode()).hexdigest()[:24]
    budget.local.request_id = request_id
    budget.event({'event': 'request', 'request_id': request_id, 'url': url,
                  'byte_start': 0, 'byte_end': 9, 'reserved_bytes': 10})
    budget.record(3)
    # The original process would have died without its finally block. The
    # separately constructed actual legacy Budget closes that pending charge.
    restored = original.Budget(env['root'], env['limits'], original.Storage(env['root'], env['limits']), 'native')
    assert restored.bytes == 10 and restored.observed_bytes == 3 and restored.uncertain_bytes == 7
    assert restored.request_attempts == 1 and restored.new_requests == 0
    assert not restored.pending and not restored.reservations
    again = original.Budget(env['root'], env['limits'], original.Storage(env['root'], env['limits']), 'native')
    assert (again.bytes, again.observed_bytes, again.uncertain_bytes) == (10, 3, 7)
    assert env['calls'] == []


def test_caller_mutation_cannot_expand_context_scope(environment):
    env = environment; task = env['task']
    with m.transport(original, core, [task], env['objects']) as payload:
        env['objects'][task['origin']]['objects'][task['key']+'.idx']['etag'] = '"changed"'
        with pytest.raises(ValueError, match='outside the frozen'):
            get_index(env, payload)
    assert env['calls'] == []
