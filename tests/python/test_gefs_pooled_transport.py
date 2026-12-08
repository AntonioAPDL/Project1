"""Transport parity and fail-closed checks; no network requests."""
import importlib.util
import json
from pathlib import Path
import sys
from urllib.request import Request

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('pooled_gefs_transport', ROOT / 'scripts/prepare_gefs_pooled_transport.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
daily = mod.preparation.daily
URL = mod.preparation.legacy.object_url('2021-01-22', 0, 54)


class Raw:
    def __init__(self, body=b'0123456789', fail=False):
        self.body, self.fail, self.calls = body, fail, 0
        self.decode_options = []

    def read(self, count, *, decode_content=False):
        self.calls += 1
        self.decode_options.append(decode_content)
        if self.fail:
            if self.calls == 1:
                return b'abc'
            raise OSError('unknown partial native stream')
        out, self.body = self.body[:count], self.body[count:]
        return out


class Response:
    def __init__(self, *, status=206, headers=None, body=b'0123456789', fail=False):
        self.status_code, self.closed = status, False
        self.headers = {'Content-Length': '10', 'Content-Range': 'bytes 20-29/100', **(headers or {})}
        self.raw = Raw(body, fail=fail)

    def close(self):
        self.closed = True


class Cookies:
    def clear(self):
        pass


class Session:
    def __init__(self, responses):
        self.responses, self.calls, self.mounts = list(responses), [], []
        self.cookies, self.closed = Cookies(), False

    def mount(self, scheme, adapter):
        self.mounts.append((scheme, adapter))

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)

    def close(self):
        self.closed = True


def test_pooled_opener_preserves_native_bytes_and_budget_and_reuses_session(tmp_path):
    responses = [Response(), Response()]
    session = Session(responses)
    opener = mod.PooledOpener(session)
    budget = daily.prior.AuditedBudget(1000, tmp_path / 'ledger')
    first = daily.fetch_exact(URL, budget, start=20, end=29, opener=opener)
    second = daily.fetch_exact(URL, budget, start=20, end=29, opener=opener)
    assert first == second and first[0] == b'0123456789'
    assert budget.bytes == budget.observed_bytes == 20 and budget.uncertain_bytes == 0
    assert len(session.calls) == opener.requests_opened == 2
    assert session.trust_env is False
    adapter = session.mounts[0][1]
    assert adapter.max_retries.total == 0 and adapter.max_retries.read == 0
    assert adapter.max_retries.redirect == 0 and adapter._pool_maxsize == 1
    for response in responses:
        assert response.closed and response.raw.decode_options == [False]
    for _, options in session.calls:
        assert options['allow_redirects'] is False and options['stream'] is True
        assert options['timeout'] == 30
        assert next(v for k, v in options['headers'].items() if k.lower() == 'accept-encoding') == 'identity'
    opener.close()
    assert session.closed


@pytest.mark.parametrize('status,headers', [
    (200, {}), (302, {}), (503, {}),
    (206, {'Content-Range': 'bytes 0-9/100'}),
    (206, {'Content-Length': '11'}),
    (206, {'Content-Encoding': 'gzip'}),
])
def test_unchanged_exact_fetcher_refuses_bad_status_range_length_or_encoding_before_read(tmp_path, status, headers):
    response = Response(status=status, headers=headers)
    opener = mod.PooledOpener(Session([response]))
    budget = daily.prior.AuditedBudget(1000, tmp_path / 'ledger')
    with pytest.raises(ValueError):
        daily.fetch_exact(URL, budget, start=20, end=29, opener=opener)
    assert response.raw.calls == budget.bytes == 0 and response.closed


def test_unknown_partial_pooled_read_is_charged_to_original_reserved_bound(tmp_path):
    response = Response(fail=True)
    opener = mod.PooledOpener(Session([response]))
    budget = daily.prior.AuditedBudget(1000, tmp_path / 'ledger')
    with pytest.raises(OSError):
        daily.fetch_exact(URL, budget, start=20, end=29, opener=opener)
    assert budget.bytes == 10 and budget.observed_bytes == 3 and budget.uncertain_bytes == 7
    assert not budget.reservations and response.closed


def test_truncated_pooled_response_keeps_cumulative_conservative_charge(tmp_path):
    response = Response(body=b'abc')
    budget = daily.prior.AuditedBudget(1000, tmp_path / 'ledger')
    with pytest.raises(ValueError, match='Truncated'):
        daily.fetch_exact(URL, budget, start=20, end=29, opener=mod.PooledOpener(Session([response])))
    assert budget.bytes == 10 and budget.observed_bytes == 3 and budget.uncertain_bytes == 7


def test_reservation_failure_precedes_pooled_network_open(tmp_path):
    opener = mod.PooledOpener(Session([]))
    budget = daily.prior.AuditedBudget(9, tmp_path / 'ledger')
    with pytest.raises(RuntimeError, match='budget'):
        daily.fetch_exact(URL, budget, start=20, end=29, opener=opener)
    assert opener.requests_opened == 0


@pytest.mark.parametrize('source_request', [
    Request('https://example.com/a', headers={'Accept-Encoding': 'identity'}),
    Request(URL, method='POST', headers={'Accept-Encoding': 'identity'}),
    Request(URL, headers={'Accept-Encoding': 'gzip'}),
    Request(URL, headers={'Accept-Encoding': 'identity', 'Authorization': 'fixture'}),
])
def test_adapter_scope_cannot_expand_or_send_credentials(source_request):
    opener = mod.PooledOpener(Session([]))
    with pytest.raises(ValueError):
        opener(source_request)
    assert opener.requests_opened == 0


def amendment_fixture(tmp_path, monkeypatch):
    config = mod.preparation.load_configuration()
    monkeypatch.setattr(mod.preparation, 'runtime_root', lambda path: Path(path))
    monkeypatch.setattr(daily, 'verify_source_freeze', lambda output: {})
    output = tmp_path / 'preparation'
    output.mkdir()
    (output / 'specification.json').write_text(json.dumps(mod.preparation.make_plan(config)))
    (output / 'source_freeze.json').write_text('{"fixture":true}\n')
    (output / 'pilot').mkdir()
    (output / 'pilot/receipt.json').write_text(json.dumps({'status': 'incomplete', 'completed_tasks': 10}))
    return output, config


def test_transport_amendment_freezes_adapter_and_prior_receipt_before_resume(tmp_path, monkeypatch):
    output, config = amendment_fixture(tmp_path, monkeypatch)
    directory, manifest = mod.freeze_amendment(output, config)
    assert manifest['policy']['native_payload_selection_changed'] is False
    assert manifest['policy']['cumulative_allowance_reset'] is False
    mod.preparation.checked_identity(manifest['retained_adapter_source'])
    initial = mod.preparation.read_json(manifest['initial_pilot_receipt']['path'])
    assert initial['completed_tasks'] == 10
    (output / 'pilot/receipt.json').write_text(json.dumps({'status': 'incomplete', 'completed_tasks': 20}))
    _, resumed = mod.freeze_amendment(output, config)
    assert resumed == manifest


def test_active_original_pilot_cannot_be_amended(tmp_path, monkeypatch):
    output, config = amendment_fixture(tmp_path, monkeypatch)
    (output / 'pilot/receipt.json').write_text(json.dumps({'status': 'running'}))
    with pytest.raises(ValueError, match='interrupt handler'):
        mod.freeze_amendment(output, config)


def test_execution_failure_restores_original_opener_and_keeps_amendment_receipt(tmp_path, monkeypatch):
    output, config = amendment_fixture(tmp_path, monkeypatch)
    original = mod.preparation.metadata.open_metadata
    opener = mod.PooledOpener(Session([]))
    monkeypatch.setattr(mod, 'PooledOpener', lambda: opener)
    def failed_pilot(*args, **kwargs):
        assert (output / 'transport_amendments/pooled_http_r01/manifest.json').exists()
        assert mod.preparation.metadata.open_metadata is opener
        raise KeyboardInterrupt()
    monkeypatch.setattr(mod.preparation, 'pilot', failed_pilot)
    with pytest.raises(KeyboardInterrupt):
        mod.execute(config, output)
    assert mod.preparation.metadata.open_metadata is original and opener.session.closed
    receipt = mod.preparation.read_json(output / 'transport_amendments/pooled_http_r01/receipt.json')
    assert receipt['status'] == 'incomplete' and receipt['amendment_sources_verified']


def test_default_plan_has_no_network_and_execution_requires_explicit_resume(monkeypatch):
    monkeypatch.setattr(mod.requests, 'Session', lambda: pytest.fail('default plan initialized HTTP'))
    assert mod.main([]) == 0
    with pytest.raises(SystemExit):
        mod.main(['--execute'])
