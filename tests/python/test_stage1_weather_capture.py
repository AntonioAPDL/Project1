import hashlib
import io
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from stage1_weather_capture import BoundedCapture, CaptureError, LIMITS


class Response(io.BytesIO):
    def __init__(self, body=b'abcd', *, status=200, headers=None, fail=False):
        super().__init__(body)
        self.status = status
        self.headers = {'Content-Length': str(len(body)), **(headers or {})}
        self.fail = fail

    def read(self, n=-1):
        if self.fail:
            raise OSError('fixture interrupted read')
        return super().read(n)


def task(**changes):
    return {'url': 'https://gdex.ucar.edu/datasets/d093000/', 'category': 'metadata',
            'max_body_bytes': 8, 'expected_status': 200, **changes}


def capture(tmp_path, opener):
    return BoundedCapture(tmp_path / 'fixture_runtime' / 'stage1' / 'capture',
                          opener=opener, pace_seconds=0)


def test_success_cache_and_identity(tmp_path):
    calls = []
    def opener(*a, **k):
        calls.append(1)
        return Response()
    c = capture(tmp_path, opener)
    assert c.fetch(task())[0] == b'abcd'
    assert c.fetch(task())[0] == b'abcd'
    assert len(calls) == 1
    assert c.summary()['charged_bytes'] == 4
    response = next((c.root / 'responses').iterdir())
    response.write_bytes(b'edit')
    with pytest.raises(CaptureError, match='identity'):
        c.fetch(task())


@pytest.mark.parametrize('status', [301, 302, 429, 500])
def test_wrong_status_does_not_read_unbounded_body(tmp_path, status):
    c = capture(tmp_path, lambda *a, **k: Response(b'x' * 100, status=status))
    with pytest.raises(CaptureError, match='status'):
        c.fetch(task())
    assert c.summary()['charged_bytes'] == 0
    assert c.summary()['active'] == 0


def test_declared_oversize_stops_without_body(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(b'x' * 10))
    with pytest.raises(CaptureError, match='cap'):
        c.fetch(task())
    assert c.summary()['observed_bytes'] == 0


def test_uncertain_read_charges_reservation(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(fail=True))
    with pytest.raises(CaptureError):
        c.fetch(task())
    s = c.summary()
    assert s['observed_bytes'] == 0 and s['charged_bytes'] == 8
    assert s['active'] == s['reserved_bytes'] == 0


def test_request_ceiling_includes_prior_failures(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(status=503))
    with c.state() as s:
        s['attempts'] = LIMITS['requests']
    with pytest.raises(CaptureError, match='ceiling'):
        c.fetch(task())


def test_per_request_attempt_ceiling(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(status=503))
    for _ in range(2):
        with pytest.raises(CaptureError, match='status'):
            c.fetch(task())
    with pytest.raises(CaptureError, match='attempt ceiling'):
        c.fetch(task())
    assert c.summary()['attempts'] == 2


def test_exact_range_header_and_length(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(status=206, headers={'Content-Range': 'bytes 10-13/50'}))
    assert c.fetch(task(headers={'Range': 'bytes=10-13'}, expected_status=206, max_body_bytes=4))[0] == b'abcd'


def test_wrong_range_is_unread(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response(status=206, headers={'Content-Range': 'bytes 0-3/50'}))
    with pytest.raises(CaptureError, match='range'):
        c.fetch(task(headers={'Range': 'bytes=10-13'}, expected_status=206, max_body_bytes=4))
    assert c.summary()['charged_bytes'] == 0


def test_category_and_total_are_cumulative(tmp_path):
    c = capture(tmp_path, lambda *a, **k: Response())
    with c.state() as s:
        s['category_charged']['metadata'] = LIMITS['metadata'] - 4
    with pytest.raises(CaptureError, match='Category'):
        c.fetch(task())


def test_public_host_and_runtime_restrictions(tmp_path):
    with pytest.raises(ValueError, match='runtime'):
        BoundedCapture(tmp_path / 'repo')
    c = capture(tmp_path, lambda *a, **k: Response())
    with pytest.raises(ValueError, match='hosts'):
        c.fetch(task(url='https://unknown.example/data'))
