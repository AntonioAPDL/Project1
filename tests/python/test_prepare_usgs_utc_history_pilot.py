"""First UTC month: bounded capture, lossless storage and diagnostic masks."""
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
import prepare_usgs_utc_history_pilot as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Live network'))


def payload():
    start = m.modern.gauge.midnight('1993-01-01')
    features = [dict(type='Feature', id='fixture-'+str(h), geometry=None, properties=dict(
        time_series_id='81fdf73e98614040959b5c3b2dcc7423', monitoring_location_id='USGS-11160500',
        parameter_code='00060', statistic_id='00011', time=(start+timedelta(hours=h)).isoformat(),
        value=str(h+1), unit_of_measure='ft^3/s', approval_status='Approved', qualifier=None,
        last_modified='2026-12-10T00:00:00Z', method_category=None)) for h in range(31*24+1)]
    return dict(type='FeatureCollection', features=features, numberReturned=len(features), links=[])


def plan_for_analysis(tmp_path):
    manifest = tmp_path/'manifest.json'; m.save(manifest, m.make_manifest())
    return m.make_plan(manifest)


def test_actual_manifest_is_deterministic_361_chunks_and_only_a_proposal():
    a, b = m.make_manifest(), m.make_manifest()
    assert a == b and len(a['chunks']) == 361
    assert sum(r['days'] for r in a['chunks']) == 10979
    assert a['chunks'][0]['start_day'] == '1993-01-01'
    assert a['chunks'][-1]['end_exclusive'] == '2023-01-23'
    assert all(x['end_exclusive'] == y['start_day'] for x, y in zip(a['chunks'], a['chunks'][1:]))
    assert a['shared_chunk_boundary_timestamps'] == 360
    assert next(r for r in a['chunks'] if r['chunk'] == '199602')['days'] == 29
    assert not a['automatically_execute_chunks'] and not a['aggregate_allocation_selected']
    assert a['completion_eta'] is None and not a['full_history_acquisition_authorized']
    assert a['dense_scenarios'][0]['unique_points_if_dense'] == 1053985
    assert a['source_payload_measurements'][0]['native_bytes'] == 49399


def test_full_linear_month_has_31_analytic_unchanged_daily_means(tmp_path):
    p = plan_for_analysis(tmp_path); days, summary = m.analyze(payload(), p)
    assert len(days) == 31 and summary['numerically_complete_days'] == 31
    assert summary['approved_no_other_flag_candidate_days'] == 31
    assert summary['newly_requested_days'] == summary['newly_observed_diagnostic_days'] == 28
    for i, day in enumerate(days):
        assert day['mean_discharge_cms'] == pytest.approx((24*i+13)*m.modern.gauge.CFS_TO_CMS)
        assert day['actual_start_boundary'] and day['actual_end_boundary']
        assert not day['eligible_for_asof_release'] and day['historical_publication_status'] == 'UNKNOWN'
    assert not summary['previous_calendar_modified'] and not summary['source_adopted']


def test_missing_shared_midnight_masks_both_adjacent_days_without_interpolation(tmp_path):
    p = payload(); del p['features'][24]; p['numberReturned'] -= 1
    days, summary = m.analyze(p, plan_for_analysis(tmp_path))
    assert summary['numerically_complete_days'] == 29
    assert not days[0]['actual_end_boundary'] and not days[1]['actual_start_boundary']
    assert days[0]['mean_discharge_cms'] is None and days[1]['mean_discharge_cms'] is None


def test_null_point_is_preserved_and_prevents_bridging(tmp_path):
    p = payload(); p['features'][4]['properties']['value'] = None
    days, summary = m.analyze(p, plan_for_analysis(tmp_path))
    assert days[0]['samples_invalid'] == 1 and days[0]['mean_discharge_cms'] is None
    assert summary['numerically_complete_days'] == 30


def test_approved_with_unknown_other_flag_only_changes_unadopted_quality_mask(tmp_path):
    p = payload(); p['features'][4]['properties']['qualifier'] = '[91]'
    days, summary = m.analyze(p, plan_for_analysis(tmp_path))
    assert days[0]['numerically_complete'] and not days[0]['approved_no_other_flag_candidate_complete']
    assert summary['numerically_complete_days'] == 31 and not summary['legacy_91_meaning_resolved']
    assert summary['qualifier_counts']['[91]'] == 1 and not summary['quality_policy_adopted']


@pytest.mark.parametrize('mutation', ['pagination', 'duplicate', 'wrong_series', 'wrong_unit', 'local_time'])
def test_unqualified_month_page_or_reading_is_rejected(tmp_path, mutation):
    p = payload()
    if mutation == 'pagination': p['links'] = [dict(rel='next', href='https://example.org')]
    elif mutation == 'duplicate': p['features'][1] = copy.deepcopy(p['features'][0])
    elif mutation == 'wrong_series': p['features'][5]['properties']['time_series_id'] = 'wrong'
    elif mutation == 'wrong_unit': p['features'][5]['properties']['unit_of_measure'] = 'degC'
    else: p['features'][5]['properties']['time'] = '1993-01-01T00:00:00-08:00'
    with pytest.raises(ValueError): m.analyze(p, plan_for_analysis(tmp_path))


def test_current_revision_is_reported_without_silently_overwriting_either_edition():
    p = m.parent(); raw = m.read(p['overlap_modern']['path']); raw['features'][0]['properties']['value'] = '99999'
    rows = m.compare_overlaps(raw, p)
    assert rows[0]['changed_values'] == 1 and rows[1]['changed_values'] == 1
    assert rows[0]['numeric_revision_policy'].startswith('Retain both')
    assert all(r['omitted_modern_flag_does_not_decode_legacy_91'] for r in rows)


class FakeSocket:
    def __init__(self, wire): self.wire = wire
    def makefile(self, *a, **k): return io.BytesIO(self.wire)


class FakeConnection:
    wire = b''
    calls = []
    instances = []
    def __init__(self, *a, **k):
        self.closed = False; self.instances.append(self)
    def request(self, *a, **k): self.calls.append((a, k))
    def getresponse(self):
        result = self.response_class(FakeSocket(self.wire)); result.begin(); return result
    def close(self): self.closed = True


def budget():
    return dict(task=m.request_task(), attempts=0, body=0, header=0, uncertain_body=0,
        uncertain_header=0, deadline=time.monotonic()+30, event=lambda *a, **k: None)


def test_wire_adapter_reuses_private_reader_without_changing_old_caps():
    old = copy.deepcopy(m.modern.LIMITS); b = budget()
    FakeConnection.wire = b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\ndata\r\n0\r\n\r\n'
    body, _ = m.request_once(m.request_task(), b, FakeConnection)
    assert body == b'data' and b['body'] == 14 and m.modern.LIMITS == old
    with pytest.raises(ValueError, match='retry'):
        m.request_once(m.request_task(), b, FakeConnection)


def setup_run(tmp_path, monkeypatch):
    root = tmp_path/'fixture_runtime'; root.mkdir()
    monkeypatch.setattr(m, 'STAGE', root/'usgs_month_r01')
    manifest = root/'manifest.json'; m.save(manifest, m.make_manifest())
    p = m.make_plan(manifest); path = root/'plan.json'; m.save(path, p)
    a = dict(kind=m.AUTH_KIND, root_review_approved=True, network_token='root_serial_usgs_utc_month_r01',
        plan=m.identity(path), source_bindings=m.sources(), limits=m.LIMITS,
        maximum_full_history_gets=0, maximum_retained_bytes=512*1024,
        output=str(m.STAGE), expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat())
    return root, path, a


def transport(raw):
    def send(task, b):
        FakeConnection.wire = b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return m.request_once(task, b, FakeConnection)
    return send


def test_actual_worker_path_retains_only_lossless_gzip_and_compact_days(tmp_path, monkeypatch):
    root, path, a = setup_run(tmp_path, monkeypatch); auth = root/'auth.json'; m.save(auth, a)
    raw = json.dumps(payload()).encode()
    r = m.execute(path, auth, guard=lambda **k: None, transport=transport(raw))
    assert r['status'] == 'DIAGNOSTIC_MONTH_CAPTURED' and r['request_attempts'] == 1
    assert r['summary']['numerically_complete_days'] == 31 and r['summary']['newly_observed_diagnostic_days'] == 28
    ref = r['native_archive']['gzip']; recovered = gzip.decompress(m.checked(ref).read_bytes())
    assert recovered == raw and m.raw_sha(recovered) == r['native_archive']['uncompressed_sha256']
    assert not list(m.STAGE.glob('*.response.json'))
    assert r['combined_diagnostic_costs']['attempts'] == 4 and r['full_history_requests_started'] == 0
    assert m.retained() <= 512*1024 and not r['source_adopted']
    assert r['retained_limit'] == 512*1024
    assert m.checked(r['accounting']['ledger']) == m.STAGE/'requests.jsonl'


def test_incompressible_body_holds_at_narrowed_retention_cap_with_hash_and_full_wire_charge(tmp_path, monkeypatch):
    root, path, a = setup_run(tmp_path, monkeypatch); auth = root/'auth.json'; m.save(auth, a)
    raw = random.Random(17).randbytes(600*1024)
    r = m.execute(path, auth, guard=lambda **k: None, transport=transport(raw))
    assert r['status'] == 'HOLD' and 'retention' in r['error']
    assert r['native_content_seen']['uncompressed_sha256'] == m.raw_sha(raw)
    assert not r['native_content_seen']['full_archive_retained']
    assert 'native_archive' not in r and r['response_body_wire_bytes'] == len(raw)
    assert m.retained() < 512*1024 and not r['source_adopted']


def test_parser_failure_still_preserves_bit_exact_native_archive(tmp_path, monkeypatch):
    root, path, a = setup_run(tmp_path, monkeypatch); auth = root/'auth.json'; m.save(auth, a)
    p = payload(); p['features'][12]['properties']['unit_of_measure'] = 'invalid'; raw = json.dumps(p).encode()
    r = m.execute(path, auth, guard=lambda **k: None, transport=transport(raw))
    assert r['status'] == 'HOLD'
    assert gzip.decompress(m.checked(r['native_archive']['gzip']).read_bytes()) == raw


@pytest.mark.parametrize('mutation', ['unapproved', 'full_history', 'widened_retention', 'expired'])
def test_unauthorized_execution_stops_before_storage_or_http(tmp_path, monkeypatch, mutation):
    root, path, a = setup_run(tmp_path, monkeypatch)
    if mutation == 'unapproved': a['root_review_approved'] = False
    elif mutation == 'full_history': a['maximum_full_history_gets'] = 361
    elif mutation == 'widened_retention': a['maximum_retained_bytes'] = 3*1024**2+1
    else: a['expires_utc'] = '2000-01-01T00:00:00Z'
    auth = root/'auth.json'; m.save(auth, a)
    with pytest.raises(ValueError):
        m.execute(path, auth, guard=lambda **k: pytest.fail('Unapproved guard'),
                  transport=lambda *a: pytest.fail('Unapproved HTTP'))
    assert not m.STAGE.exists() and not (root/'usgs_month.used.json').exists()


def test_resource_hold_precedes_campaign_marker_and_http(tmp_path, monkeypatch):
    root, path, a = setup_run(tmp_path, monkeypatch); auth = root/'auth.json'; m.save(auth, a)
    def refuse(**kwargs): raise ValueError('Shared ancillary64MiB retention exceeded')
    with pytest.raises(ValueError, match='ancillary'):
        m.execute(path, auth, guard=refuse, transport=lambda *a: pytest.fail('Guard bypassed'))
    assert not m.STAGE.exists() and not (root/'usgs_month.used.json').exists()


def test_failed_http_spends_one_attempt_without_retry_and_preserves_exhaustion_marker(tmp_path, monkeypatch):
    root, path, a = setup_run(tmp_path, monkeypatch); auth = root/'auth.json'; m.save(auth, a)
    def failure(task, b):
        FakeConnection.wire = b'HTTP/1.1 503 Busy\r\nContent-Length: 0\r\n\r\n'
        return m.request_once(task, b, FakeConnection)
    r = m.execute(path, auth, guard=lambda **k: None, transport=failure)
    assert r['status'] == 'HOLD' and r['request_attempts'] == 1
    assert r['response_body_wire_bytes'] == r['uncertain_body_bytes'] == 2*1024**2
    with pytest.raises(ValueError, match='Fresh'):
        m.execute(path, auth, guard=lambda **k: None, transport=lambda *a: pytest.fail('Retry'))


def test_request_reservation_delay_cannot_send_after_deadline():
    b = budget(); FakeConnection.calls = []; FakeConnection.instances = []
    def slow_event(event, **fields):
        if event == 'request': b['deadline'] = 0
    b['event'] = slow_event
    with pytest.raises(ValueError, match='Deadline'):
        m.request_once(m.request_task(), b, FakeConnection)
    assert FakeConnection.calls == [] and FakeConnection.instances == []
    assert b['body'] == b['uncertain_body'] == 2*1024**2
    assert b['header'] == b['uncertain_header'] == 16*1024


def test_completed_ssl_setup_is_rechecked_before_http_send():
    b = budget()
    class SlowTLS(FakeConnection):
        calls = []; instances = []
        def connect(self): b['deadline'] = 0
    with pytest.raises(ValueError, match='before HTTP'):
        m.request_once(m.request_task(), b, SlowTLS)
    assert SlowTLS.calls == [] and SlowTLS.instances[0].closed


@pytest.mark.parametrize('failure', ['response_headers', 'request_settled', 'all_after_request'])
def test_durable_log_failure_bills_full_open_reservation_and_closes_connection(tmp_path, monkeypatch, failure):
    root, path, a = setup_run(tmp_path, monkeypatch); auth = root/'auth.json'; m.save(auth, a)
    original = m.append_event
    def broken(path, event, fields, retain_limit):
        if event == failure or failure == 'all_after_request' and event != 'request':
            # Simulate an append/fsync failure leaving an unparseable durable tail.
            with Path(path).open('ab') as handle: handle.write(b'{"event":"partial')
            raise OSError('Injected durable write failure')
        original(path, event, fields, retain_limit)
    monkeypatch.setattr(m, 'append_event', broken)
    FakeConnection.instances = []
    r = m.execute(path, auth, guard=lambda **k: None, transport=transport(b'{"small":true}'))
    assert r['status'] == 'HOLD_ACCOUNTING'
    assert r['response_body_wire_bytes'] == r['uncertain_body_bytes'] == 2*1024**2
    assert r['response_header_bytes'] == r['uncertain_header_bytes'] == 16*1024
    assert r['accounting']['unsettled_or_ambiguous'] and r['request_attempts'] == 1
    assert FakeConnection.instances and all(instance.closed for instance in FakeConnection.instances)


def test_one_byte_tcp_fragments_produce_only_three_durable_records(tmp_path, monkeypatch):
    root, path, a = setup_run(tmp_path, monkeypatch); auth = root/'auth.json'; m.save(auth, a)
    class Fragmented(io.BytesIO):
        def read(self, n=-1): return super().read(min(n, 1) if n >= 0 else 1)
    class Socket:
        def makefile(self, *a, **k): return Fragmented(FakeConnection.wire)
    class TinyConnection(FakeConnection):
        def getresponse(self):
            response = self.response_class(Socket()); response.begin(); return response
    raw = b'x'*5000
    def send(task, b):
        FakeConnection.wire = b'HTTP/1.1 200 OK\r\nContent-Length: 5000\r\n\r\n'+raw
        return m.request_once(task, b, TinyConnection)
    r = m.execute(path, auth, guard=lambda **k: None, transport=send)
    assert r['status'] == 'HOLD'  # Native bytes retained; intentionally not JSON.
    assert r['response_body_wire_bytes'] == 5000 and r['uncertain_body_bytes'] == 0
    rows = [json.loads(line) for line in (m.STAGE/'requests.jsonl').read_bytes().splitlines()]
    assert [row['event'] for row in rows] == ['request', 'response_headers', 'request_settled']
    assert (m.STAGE/'requests.jsonl').stat().st_size < 2048


def test_truncated_ledger_cannot_hide_unsettled_native_exposure(tmp_path):
    path = tmp_path/'requests.jsonl'
    path.write_bytes(b'{"event":"request"')
    report = m.reconcile_ledger(path, request_started=True)
    assert report['conservative_full_reservation_charged']
    assert report['costs'] == dict(attempts=1, body=2*1024**2, header=16384,
                                   uncertain_body=2*1024**2, uncertain_header=16384)


def test_oversized_ledger_stops_before_unbounded_read_and_marks_limits_unproven(tmp_path):
    path = tmp_path/'requests.jsonl'; path.write_bytes(b'x'*65537)
    report = m.reconcile_ledger(path, request_started=True)
    assert report['error'] == 'ledger_exceeds64KiB_ceiling' and not report['within_limits']
    assert report['costs']['uncertain_body'] == 2*1024**2


@pytest.mark.parametrize('header_case', ['missing', 'not200', 'duplicate'])
def test_clean_settlement_needs_one_owned_successful_http_status(tmp_path, header_case):
    url = m.request_task()['url']
    rows = [dict(event='request', method='GET', url=url, body_reservation=2*1024**2, header_reservation=16384)]
    if header_case != 'missing':
        rows.append(dict(event='response_headers', url=url, status=503 if header_case == 'not200' else 200))
    if header_case == 'duplicate': rows.append(copy.deepcopy(rows[-1]))
    rows.append(dict(event='request_settled', url=url, attempts=1, clean=True,
        cumulative_body_wire_bytes=99, cumulative_header_bytes=43, uncertain_body_bytes=0, uncertain_header_bytes=0))
    path = tmp_path/'requests.jsonl'; path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    report = m.reconcile_ledger(path, request_started=True)
    assert report['unsettled_or_ambiguous'] and report['costs']['uncertain_body'] == 2*1024**2
    assert m.checked(report['ledger']) == path
