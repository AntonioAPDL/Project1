"""Finite contrasting-month captures: dates, quadrature, evidence and exposure."""
import copy
from datetime import datetime, timedelta, timezone
import gzip
import io
import json
from pathlib import Path
import random
import socket
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_usgs_contrasting_months as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *args, **kwargs: pytest.fail('Live network'))


def payload(task):
    start, end = [m.modern.gauge.midnight(task[key]) for key in ('start_day','end_exclusive')]
    hours = int((end-start).total_seconds()/3600)
    features = [dict(type='Feature', id=task['name']+'-'+str(h), geometry=None, properties=dict(
        time_series_id='81fdf73e98614040959b5c3b2dcc7423', monitoring_location_id='USGS-11160500',
        parameter_code='00060', statistic_id='00011', time=(start+timedelta(hours=h)).isoformat(),
        value=str(h+1), unit_of_measure='ft^3/s', approval_status='Approved', qualifier=None,
        last_modified='2026-12-10T00:00:00Z', method_category=None)) for h in range(hours+1)]
    return dict(type='FeatureCollection', features=features, numberReturned=len(features), links=[])


class FakeSocket:
    def __init__(self, wire): self.wire = wire
    def makefile(self, *args, **kwargs): return io.BytesIO(self.wire)


class FakeConnection:
    wire = b''
    calls = []
    def __init__(self, *args, **kwargs): self.closed = False
    def request(self, *args, **kwargs): self.calls.append((args, kwargs))
    def getresponse(self):
        response = self.response_class(FakeSocket(self.wire)); response.begin(); return response
    def close(self): self.closed = True


def budget(task, event=lambda *args, **kwargs: None):
    return dict(task=task, attempts=0, body=0, header=0, uncertain_body=0,
                uncertain_header=0, deadline=time.monotonic()+30, event=event)


def transport(mutate=None, failure=None):
    def send(task, packet):
        if failure:
            FakeConnection.wire = failure
        else:
            value = payload(task)
            if mutate: mutate(task, value)
            raw = json.dumps(value).encode()
            FakeConnection.wire = b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return m.request_once(task, packet, FakeConnection)
    return send


def setup_run(tmp_path, monkeypatch):
    root = tmp_path/'runtime'; root.mkdir()
    monkeypatch.setattr(m, 'STAGE', root/'usgs_contrasting_months_r01')
    plan = root/'plan.json'; m.save(plan, m.make_plan())
    a = dict(kind=m.AUTH_KIND, root_review_approved=True,
        network_token='root_serial_usgs_contrasting_months_r01', plan=m.identity(plan),
        source_bindings=m.sources(), limits=m.LIMITS, maximum_full_history_gets=0,
        maximum_retained_bytes=512*1024, output=str(m.STAGE),
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat())
    auth = root/'auth.json'; m.save(auth, a)
    return root, plan, auth, a


def test_frozen_tasks_cover_two_contrasting_months_with_shared_midnight_and_no_full_history():
    p = m.make_plan()
    assert [task['name'] for task in p['tasks']] == ['201001','202212']
    assert all(task['max_body_bytes'] == 8*1024**2 and 'limit=10000' in task['url'] for task in p['tasks'])
    assert p['limits']['attempts'] == 2 and p['maximum_full_history_gets'] == 0
    assert p['january1993_receipt']['sha256']
    assert p['earlier_scopes'][1]['costs']['body_wire_bytes'] == 1473416
    assert not p['source_adopted'] and p['historical_publication_status'] == 'UNKNOWN'


@pytest.mark.parametrize('index', [0, 1])
def test_qualified_utc_operator_matches_analytic_linear_means_for_each_month(index):
    p = m.make_plan(); task = p['tasks'][index]
    days, summary = m.analyze_month(payload(task), p, task)
    assert len(days) == 31 and summary['numerically_complete_days'] == 31
    assert summary['observed_spacing_seconds_counts'] == {'3600.0':744}
    for i, day in enumerate(days):
        assert day['mean_discharge_cms'] == pytest.approx((24*i+13)*m.modern.gauge.CFS_TO_CMS)
        assert day['native_samples_including_boundaries'] == 25
        assert not day['eligible_for_asof_release']


def test_missing_shared_midnight_and_qualifier_change_separate_numerical_and_quality_masks():
    p = m.make_plan(); task = p['tasks'][1]; raw = payload(task)
    del raw['features'][24]; raw['numberReturned'] -= 1
    raw['features'][48]['properties']['qualifier'] = '[91]'
    days, summary = m.prior.analyze(raw, dict(task=task,parent=p['parent']))
    assert summary['numerically_complete_days'] == 29
    assert days[0]['mean_discharge_cms'] is None and days[1]['mean_discharge_cms'] is None
    assert days[2]['numerically_complete'] and not days[2]['approved_no_other_flag_candidate_complete']
    assert not summary['legacy_91_meaning_resolved']


def test_packet_retains_lossless_native_before_analysis_and_uses_separate_finite_allowance(tmp_path, monkeypatch):
    root, plan, auth, a = setup_run(tmp_path, monkeypatch)
    old_limits = copy.deepcopy(m.modern.LIMITS)
    result = m.execute(plan, auth, guard=lambda **kwargs: None, transport=transport())
    assert result['status'] == 'DIAGNOSTIC_MONTHS_CAPTURED'
    assert result['costs']['attempts'] == 2 and result['costs']['uncertain_body'] == 0
    assert result['diagnostic_summary']['days_numerically_complete'] == 62
    assert result['prior_allowances_not_reset'] and result['full_history_requests_started'] == 0
    assert m.modern.LIMITS == old_limits
    assert m.retained() < a['maximum_retained_bytes']
    for task in m.request_tasks():
        row = m.read(m.STAGE/task['name']/'receipt.json')
        raw = gzip.decompress(m.checked(row['native_archive']['gzip']).read_bytes())
        assert json.loads(raw) == payload(task)
        assert len(raw) == row['native_archive']['uncompressed_bytes']
        assert row['summary']['numerically_complete_days'] == 31
    assert not list(m.STAGE.rglob('native.response.json'))
    assert len(result['cost_proposal']['scenarios']) == 3
    assert not result['cost_proposal']['scenarios'][-1]['one_page_10000_limit_sufficient']


@pytest.mark.parametrize('mutation', ['pagination','count','unit','series','duplicate','local_time'])
def test_unqualified_native_is_preserved_without_adopting_or_following_pages(tmp_path, monkeypatch, mutation):
    root, plan, auth, _ = setup_run(tmp_path, monkeypatch)
    def mutate(task, raw):
        if task['name'] != '201001': return
        if mutation == 'pagination': raw['links'] = [dict(rel='next',href='https://example.org/next')]
        elif mutation == 'count': raw['numberMatched'] = len(raw['features'])+1
        elif mutation == 'unit': raw['features'][2]['properties']['unit_of_measure'] = 'degC'
        elif mutation == 'series': raw['features'][2]['properties']['time_series_id'] = 'wrong'
        elif mutation == 'duplicate': raw['features'][1] = copy.deepcopy(raw['features'][0])
        else: raw['features'][2]['properties']['time'] = '2010-01-01T02:00:00-08:00'
    result = m.execute(plan, auth, guard=lambda **kwargs: None, transport=transport(mutate))
    assert result['status'] == 'HOLD' and result['costs']['attempts'] == 2
    row = m.read(m.STAGE/'201001/receipt.json')
    assert row['status'] == 'HOLD' and row['native_content_seen']['full_archive_retained']
    assert gzip.decompress(m.checked(row['native_archive']['gzip']).read_bytes())
    assert not result['source_adopted']


def test_http_failure_conservatively_spends_one_attempt_and_stops_second_month(tmp_path, monkeypatch):
    root, plan, auth, _ = setup_run(tmp_path, monkeypatch)
    result = m.execute(plan, auth, guard=lambda **kwargs: None,
        transport=transport(failure=b'HTTP/1.1 503 Busy\r\nRetry-After: 30\r\nContent-Length: 0\r\n\r\n'))
    assert result['status'] == 'HOLD' and result['costs']['attempts'] == 1
    assert result['costs']['body'] == result['costs']['uncertain_body'] == 8*1024**2
    assert len(result['months']) == 1 and not (m.STAGE/'202212').exists()
    assert (root/'usgs_contrasting.used.json').exists()


def test_resource_refusal_precedes_marker_and_any_http(tmp_path, monkeypatch):
    root, plan, auth, _ = setup_run(tmp_path, monkeypatch)
    def refuse(**kwargs): raise ValueError('Combined capacity unavailable')
    with pytest.raises(ValueError, match='capacity'):
        m.execute(plan, auth, guard=refuse, transport=lambda *args: pytest.fail('Network bypass'))
    assert not m.STAGE.exists() and not (root/'usgs_contrasting.used.json').exists()


def test_expired_or_repeated_packet_cannot_launch(tmp_path, monkeypatch):
    root, plan, auth, a = setup_run(tmp_path, monkeypatch)
    a['expires_utc'] = '2000-01-01T00:00:00Z'; auth.unlink(); m.save(auth, a)
    with pytest.raises(ValueError, match='Expired'):
        m.execute(plan, auth, guard=lambda **kwargs: pytest.fail('Expired admission'),
                  transport=lambda *args: pytest.fail('Expired HTTP'))


def test_torn_durable_request_is_charged_full_without_retry(tmp_path):
    task = m.request_tasks()[0]; ledger = tmp_path/'requests.jsonl'
    ledger.write_bytes(json.dumps(dict(event='request', method='GET',url=task['url'],
        body_reservation=task['max_body_bytes'],header_reservation=16*1024)).encode())
    account = m.reconcile(ledger, task, True)
    assert account['unsettled_or_ambiguous'] and not account['within_limits']
    assert account['costs']['body'] == account['costs']['uncertain_body'] == 8*1024**2


def test_chunk_framing_is_charged_and_original_wire_caps_are_unchanged():
    task = m.request_tasks()[0]; b = budget(task)
    before = copy.deepcopy(m.modern.LIMITS)
    FakeConnection.wire = b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\ndata\r\n0\r\n\r\n'
    raw, _ = m.request_once(task, b, FakeConnection)
    assert raw == b'data' and b['body'] == 14 and m.modern.LIMITS == before
    with pytest.raises(ValueError, match='retry'): m.request_once(task, b, FakeConnection)


@pytest.mark.parametrize('wire', [
    b'HTTP/1.1 200 OK\r\nContent-Length: 8388609\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nshort',
])
def test_oversized_or_truncated_native_response_exhausts_reserved_body(wire):
    task = m.request_tasks()[0]; b = budget(task)
    FakeConnection.wire = wire
    with pytest.raises((ValueError, m.http.client.IncompleteRead)):
        m.request_once(task, b, FakeConnection)
    assert b['attempts'] == 1 and b['body'] == task['max_body_bytes']
    assert b['uncertain_body'] > 0


def test_incompressible_native_keeps_hash_and_wire_charge_when_retention_is_insufficient(tmp_path, monkeypatch):
    root, plan, auth, _ = setup_run(tmp_path, monkeypatch)
    raw = random.Random(291).randbytes(600*1024)
    def send(task, packet):
        FakeConnection.wire = b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return m.request_once(task, packet, FakeConnection)
    result = m.execute(plan, auth, guard=lambda **kwargs: None, transport=send)
    assert result['status'] == 'HOLD' and result['costs']['body'] == 2*len(raw)
    row = m.read(m.STAGE/'201001/receipt.json')
    assert 'retention ceiling' in row['error']
    assert row['native_content_seen']['uncompressed_sha256'] == m.hashlib.sha256(raw).hexdigest()
    assert not row['native_content_seen']['full_archive_retained']
    assert 'native_archive' not in row and m.retained() < 512*1024
