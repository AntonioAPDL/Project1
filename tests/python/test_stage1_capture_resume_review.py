"""Regression evidence for retained partials and interrupted body accounting."""
import io
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from stage1_weather_capture import BoundedCapture, CaptureError, canonical, sha
import replay_stage1_gefs as offline_replay


TASK = {'url': 'https://gdex.ucar.edu/datasets/d093000/', 'category': 'metadata',
        'max_body_bytes': 8, 'expected_status': 200}


class Response(io.BytesIO):
    def __init__(self, body=b'abcd'):
        super().__init__(body)
        self.status = 200
        self.headers = {'Content-Length': str(len(body))}


class PartialResponse(Response):
    def __init__(self):
        super().__init__()
        self.reads = 0

    def read(self, count):
        self.reads += 1
        if self.reads == 1:
            return b'ab'
        raise OSError('Interrupted after a retained partial body')


def test_successful_second_attempt_binds_full_body_and_preserves_first_partial(tmp_path):
    replies = iter((PartialResponse(), Response()))
    calls = []
    def opener(*args, **kwargs):
        calls.append(1)
        return next(replies)
    capture = BoundedCapture(tmp_path/'fixture_runtime'/'capture', opener=opener, pace_seconds=0)
    with pytest.raises(CaptureError):
        capture.fetch(TASK)
    body, headers = capture.fetch(TASK)
    assert body == b'abcd' and len(calls) == 2
    ident = sha(canonical(TASK))
    record = capture.summary()['requests'][ident]
    actual = capture.root / record['body_path']
    assert actual.name == ident + '.attempt2.response'
    assert actual.read_bytes() == b'abcd'
    assert capture.response_path(TASK) == actual
    assert (capture.root/'responses'/(ident+'.response')).read_bytes() == b'ab'
    assert record['bytes'] == 4 and record['sha256'] == sha(b'abcd')
    bindings = {}
    verified, _, retained = offline_replay._read_response(capture.root, capture.summary(), TASK, bindings)
    assert verified == b'abcd' and retained == actual
    assert bindings[ident]['response']['sha256'] == sha(b'abcd')
    assert capture.fetch(TASK)[0] == b'abcd' and len(calls) == 2
    state = capture.summary()
    assert state['charged_bytes'] == 12 and state['observed_bytes'] == 6
    assert state['active'] == state['reserved_bytes'] == 0


class InterruptAfterRead(bytes):
    """The stream returned bytes; interruption precedes caller bookkeeping."""
    def __len__(self):
        raise KeyboardInterrupt('After successful read, before append/count')


class InterruptAfterReadResponse(Response):
    def read(self, count):
        return InterruptAfterRead(b'abcd')


def test_interruption_after_read_return_conservatively_charges_unrecorded_bytes(tmp_path):
    capture = BoundedCapture(tmp_path/'fixture_runtime'/'capture',
        opener=lambda *args, **kwargs: InterruptAfterReadResponse(), pace_seconds=0)
    with pytest.raises(CaptureError):
        capture.fetch(TASK)
    state = capture.summary()
    assert state['charged_bytes'] == 8
    assert state['observed_bytes'] == 0
    assert state['category_charged']['metadata'] == 8
    assert state['active'] == state['reserved_bytes'] == state['category_reserved']['metadata'] == 0
    assert state['requests'][sha(canonical(TASK))]['error']['type'] == 'KeyboardInterrupt'


@pytest.mark.parametrize('change', ['sha', 'length', 'task', 'status', 'http_status', 'escape'])
def test_offline_reader_rejects_corrupt_or_rebound_retained_response(tmp_path, change):
    capture = BoundedCapture(tmp_path/'fixture_runtime'/'capture',
        opener=lambda *args, **kwargs: Response(), pace_seconds=0)
    capture.fetch(TASK)
    state = capture.summary()
    record = state['requests'][sha(canonical(TASK))]
    if change == 'sha': record['sha256'] = '0'*64
    elif change == 'length': record['bytes'] = 3
    elif change == 'task': record['task']['url'] += '?another=1'
    elif change == 'status': record['status'] = 'failed'
    elif change == 'http_status': record['http_status'] = 206
    elif change == 'escape': record['body_path'] = '../outside.response'
    with pytest.raises(ValueError):
        offline_replay._read_response(capture.root, state, TASK, {})


def test_offline_reader_requires_complete_unchanged_frozen_dependency_set(tmp_path):
    import json
    root = tmp_path/'fixture_runtime'/'execution'
    directory = root/'frozen_gefs'/'scripts'
    directory.mkdir(parents=True)
    names = ['stage1_gefs_overlap.py', 'qualify_gefs_daily_comparison.py',
        'origin_bundle_gefs_prior_cycle.py', 'origin_bundle_gefs.py',
        'capture_historical_source_metadata.py', 'stage1_weather_capture.py', 'execute_stage1_gefs.py']
    records = []
    for name in names:
        path = directory/name
        path.write_bytes(b'# retained fixture source\n')
        records.append({'frozen_path': str(path), 'bytes': path.stat().st_size,
                        'sha256': sha(path.read_bytes())})
    freeze = root/'gefs_source_freeze.json'
    freeze.write_text(json.dumps({'files': records, 'plan': {}}))
    assert len(offline_replay._frozen_sources(root)[2]) == 7
    (directory/names[0]).write_bytes(b'# changed source\n')
    with pytest.raises(ValueError, match='identity'):
        offline_replay._frozen_sources(root)
    freeze.write_text(json.dumps({'files': records[1:], 'plan': {}}))
    with pytest.raises(ValueError, match='dependency'):
        offline_replay._frozen_sources(root)


@pytest.mark.parametrize('text', ['{"bytes":4,"bytes":5}', '{"value":NaN}'])
def test_offline_reader_rejects_ambiguous_or_nonfinite_json(tmp_path, text):
    path = tmp_path/'evidence.json'
    path.write_text(text)
    with pytest.raises(ValueError):
        offline_replay._json(path)
