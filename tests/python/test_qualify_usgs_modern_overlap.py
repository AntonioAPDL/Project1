"""Modern historical-interface qualification: isolated, no live network."""
import copy
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import socket
import sys
import time

import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_usgs_modern_overlap as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Unexpected network'))


def metadata():
    return dict(type='FeatureCollection', features=[dict(type='Feature', id='series-42',
        properties=dict(id='series-42', monitoring_location_id='USGS-11160500',
            parameter_code='00060', statistic_id=None, unit_of_measure='ft^3/s',
            computation_identifier='Instantaneous', computation_period_identifier='Points',
            begin='1987-01-01T00:00:00Z', end='2026-12-01T00:00:00Z', primary='Primary'))],
        numberReturned=1, numberMatched=1, links=[])


def points(day='2021-01-20', *, invalid=()):
    start = m.gauge.midnight(day)
    features = [dict(type='Feature', id='reading-'+str(h), properties=dict(
        time_series_id='series-42', monitoring_location_id='USGS-11160500',
        parameter_code='00060', statistic_id=None,
        time=(start+timedelta(hours=h)).isoformat(), value=None if h in invalid else str(h+1),
        unit_of_measure='ft^3/s', approval_status='Approved', qualifier=None,
        last_modified='2026-12-01T00:00:00Z')) for h in range(25)]
    return dict(type='FeatureCollection', features=features, links=[], numberReturned=25,
                numberMatched=25)


def legacy(tmp_path, day='2021-01-20', value_shift=0, qualifiers=('A',)):
    start = m.gauge.midnight(day)
    raw = dict(value=dict(timeSeries=[dict(sourceInfo=dict(siteCode=[dict(value='11160500')]),
        variable=dict(variableCode=[dict(value='00060')], unit=dict(unitCode='ft3/s')),
        values=[dict(qualifier=[dict(qualifierCode='A', qualifierDescription=m.quality.APPROVED_DESCRIPTION)],
            value=[dict(dateTime=(start+timedelta(hours=h)).isoformat(), value=str(h+1+value_shift),
                        qualifiers=list(qualifiers)) for h in range(25)])])]))
    path = tmp_path/(day+'.legacy.json')
    path.write_text(json.dumps(raw))
    return dict(response=m.identity(path), start_day=day,
                end_exclusive=(start+timedelta(days=1)).date().isoformat())


def parsed(day='2021-01-20', **kwargs):
    return m.parse_observations(points(day, **kwargs), day, m.select_series(metadata()))


def test_real_plan_freezes_two_retained_days_and_exhausted_ancestry():
    p = m.plan()
    assert [(r['name'], r['day']) for r in p['overlaps']] == [
        ('early_unresolved_qualifier', '1993-01-01'), ('ordinary_approved', '2021-01-20')]
    assert p['old_legacy_attempts_exhausted'] and len(p['legacy_ancestry']) == 3
    assert p['additional_coverage_days'] == 0 and p['model_fits_started'] == 0
    assert p['limits']['attempts'] == 4 and p['limits']['body_wire_bytes'] == 304*1024


def test_series_selected_from_metadata_not_sample_or_name_guess():
    result = m.select_series(metadata())
    assert result['time_series_id'] == 'series-42'
    assert result['metadata']['computation_period_identifier'] == 'Points'


@pytest.mark.parametrize('field,value', [
    ('parameter_code', '00065'), ('monitoring_location_id', 'USGS-00000000'),
    ('computation_identifier', 'Mean'), ('computation_period_identifier', 'Daily'),
    ('statistic_id', '00003'), ('unit_of_measure', 'unknown'),
    ('begin', '2001-01-01T00:00:00Z'), ('end', '2010-01-01T00:00:00Z')])
def test_wrong_or_insufficient_series_metadata_rejected(field, value):
    p = metadata(); p['features'][0]['properties'][field] = value
    with pytest.raises(ValueError):
        m.select_series(p)


def test_multiple_valid_series_not_silently_ranked():
    p = metadata(); p['features'].append(copy.deepcopy(p['features'][0]))
    p['features'][1]['id'] = p['features'][1]['properties']['id'] = 'second'
    p['numberMatched'] = p['numberReturned'] = 2
    with pytest.raises(ValueError, match='exactly one'):
        m.select_series(p)


@pytest.mark.parametrize('where', ['metadata', 'observations'])
def test_pagination_is_held_without_network_follow(where):
    p = metadata() if where == 'metadata' else points()
    p['links'] = [dict(rel='next', href='https://evil.example/next')]
    with pytest.raises(ValueError, match='Pagination'):
        m.collection(p)


@pytest.mark.parametrize('key,value', [('numberMatched', 26), ('numberReturned', 24), ('numberMatched', 'unknown')])
def test_incomplete_or_ambiguous_page_counts_rejected(key, value):
    p = points(); p[key] = value
    with pytest.raises(ValueError):
        m.collection(p)


def test_hourly_linear_discharge_has_analytic_mean_and_same_unchanged_quadrature(tmp_path):
    samples, meta = parsed()
    result = m.compare_day(samples, '2021-01-20', legacy(tmp_path))
    assert result['current_numeric_agreement'] and result['common_timestamps'] == 25
    assert result['modern_daily']['mean_discharge_cms'] == pytest.approx(13*m.gauge.CFS_TO_CMS)
    assert float(result['independent_decimal_mean_cms']) == pytest.approx(13*m.gauge.CFS_TO_CMS)
    assert result['modern_approved_no_other_flag_candidate_complete']
    assert not result['quality_policy_adopted'] and meta['historical_publication_status'] == 'UNKNOWN'


def test_unknown_legacy_91_not_decoded_when_modern_omits_it(tmp_path):
    samples, _ = parsed('1993-01-01')
    r = m.compare_day(samples, '1993-01-01', legacy(tmp_path, '1993-01-01', qualifiers=('A', '[91]')))
    assert r['current_numeric_agreement'] and r['legacy_unknown_91_samples'] == 25
    assert r['quality_encoding_differences'] == 25
    assert not r['legacy_91_meaning_resolved'] and not r['source_policy_adopted']
    assert not r['legacy_approved_only_candidate_complete']
    assert r['modern_approved_no_other_flag_candidate_complete']


def test_revision_is_preserved_as_separate_edition_not_false_equality(tmp_path):
    samples, _ = parsed()
    r = m.compare_day(samples, '2021-01-20', legacy(tmp_path, value_shift=2))
    assert r['changed_native_values'] == 25 and not r['current_numeric_agreement']
    assert r['numerical_edition_assessment'] == 'different_current_response_retained_as_separate_edition'
    assert r['modern_daily']['qualification_complete']


def test_null_native_reading_is_retained_and_masks_day(tmp_path):
    samples, meta = parsed(invalid=(3,))
    r = m.compare_day(samples, '2021-01-20', legacy(tmp_path))
    assert len(samples) == 25 and meta['invalid_native_samples'] == 1
    assert not r['modern_daily']['qualification_complete']
    assert r['independent_decimal_mean_cms'] is None


@pytest.mark.parametrize('field,value', [
    ('time_series_id', 'wrong'), ('parameter_code', '00065'),
    ('monitoring_location_id', 'USGS-00000000'), ('statistic_id', '00003'),
    ('time', '2021-01-20'), ('time', '2021-01-20T00:00:00'),
    ('time', '2021-01-20T00:00:00-08:00'), ('time', '2021-01-19T23:59:00Z'),
    ('unit_of_measure', 'm3/s'), ('value', 3.5), ('approval_status', 'Unverified'),
    ('qualifier', ['A'])])
def test_mismatched_identity_time_unit_or_ambiguous_encoding_rejected(field, value):
    p = points(); p['features'][0]['properties'][field] = value
    with pytest.raises(ValueError):
        m.parse_observations(p, '2021-01-20', m.select_series(metadata()))


def test_explicit_provisional_and_unknown_flags_remain_unadopted(tmp_path):
    p = points(); p['features'][8]['properties'].update(approval_status='Provisional', qualifier='ice')
    samples, meta = m.parse_observations(p, '2021-01-20', m.select_series(metadata()))
    r = m.compare_day(samples, '2021-01-20', legacy(tmp_path))
    assert r['modern_daily']['qualification_complete']
    assert not r['modern_approved_no_other_flag_candidate_complete']
    assert meta['qualifier_counts']['ice'] == 1


@pytest.mark.parametrize('mutation', ['timestamp', 'feature_id'])
def test_duplicate_readings_rejected_even_when_values_agree(mutation):
    p = points()
    if mutation == 'timestamp':
        p['features'][1]['properties']['time'] = p['features'][0]['properties']['time']
    else:
        p['features'][1]['id'] = p['features'][0]['id']
    with pytest.raises(ValueError, match='Duplicate'):
        m.parse_observations(p, '2021-01-20', m.select_series(metadata()))


def test_unordered_points_are_sorted_with_order_disclosed():
    p = points(); p['features'].reverse()
    samples, meta = m.parse_observations(p, '2021-01-20', m.select_series(metadata()))
    assert not meta['original_order_was_monotone']
    assert samples[0]['timestamp_utc'] == '2021-01-20T00:00:00+00:00'


def test_missing_actual_boundary_stays_incomplete(tmp_path):
    p = points(); p['features'].pop(); p['numberMatched'] = p['numberReturned'] = 24
    samples, _ = m.parse_observations(p, '2021-01-20', m.select_series(metadata()))
    r = m.compare_day(samples, '2021-01-20', legacy(tmp_path))
    assert 'missing_actual_end_boundary' in r['modern_daily']['unqualified_reasons']


def budget(task=None):
    task = m.metadata_task() if task is None else task
    return dict(deadline=time.monotonic()+30, header=0, body=0, uncertain_header=0,
        uncertain_body=0, tasks=[task], attempt_urls=set(), attempts=0, event=lambda *a, **k: None)


class FakeSocket:
    def __init__(self, wire):
        self.wire = wire
    def makefile(self, *a, **k):
        return io.BytesIO(self.wire)


class FakeConnection:
    wire = b''
    requests = []
    def __init__(self, *a, **k):
        pass
    def request(self, *a, **k):
        self.requests.append((a, k))
    def getresponse(self):
        r = self.response_class(FakeSocket(self.wire)); r.begin(); return r
    def close(self):
        pass


def wire_run(wire):
    task = m.metadata_task(); b = budget(task)
    FakeConnection.wire = wire; FakeConnection.requests = []
    return m.request_once(task, b, FakeConnection), b


def test_actual_http_parser_counts_chunk_framing_without_global_limit_mutation():
    old = copy.deepcopy(m.previous.LIMITS)
    (body, _), b = wire_run(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\ndata\r\n0\r\n\r\n')
    assert body == b'data' and b['body'] == 14
    assert b['attempts'] == 1 and m.previous.LIMITS == old


@pytest.mark.parametrize('wire', [
    b'HTTP/1.1 302 Moved\r\nLocation: https://other.example\r\nContent-Length: 0\r\n\r\n',
    b'HTTP/1.1 503 Busy\r\nContent-Length: 0\r\n\r\n',
    b'HTTP/1.1 429 Limited\r\nRetry-After: 2\r\nContent-Length: 0\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 4\r\n\r\ndata',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nContent-Length: 8\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\na',
    b'HTTP/1.1 200 OK\r\nContent-Length: 20000\r\n\r\n'])
def test_unqualified_response_stops_without_retry(wire):
    with pytest.raises((ValueError, m.http.client.IncompleteRead)):
        wire_run(wire)
    assert len(FakeConnection.requests) == 1


def test_repeated_url_and_expired_deadline_refused_before_connection():
    task = m.metadata_task(); b = budget(task); b['attempt_urls'].add(task['url'])
    with pytest.raises(ValueError, match='retry'):
        m.request_once(task, b, FakeConnection)
    b = budget(task); b['deadline'] = 0
    with pytest.raises(ValueError, match='wall-time'):
        m.request_once(task, b, FakeConnection)


def test_interrupted_wire_read_charges_uncertain_remainder_once():
    class Broken:
        def read(self, n):
            raise OSError('unknown partial body')
    b = budget(); r = m.WireReader(Broken(), b, 4096); r.header = False
    with pytest.raises(OSError):
        r.read(3)
    assert b['body'] == b['uncertain_body'] == 4096


def setup_execution(tmp_path, monkeypatch):
    p = m.plan(); stage = tmp_path/'fixture_runtime'/'usgs_r01'; stage.mkdir(parents=True)
    monkeypatch.setattr(m, 'STAGE', stage)
    monkeypatch.setattr(m, 'plan', lambda: copy.deepcopy(p))
    path = stage/'plan.json'; m.save(path, p)
    output = stage/'capture'
    a = dict(kind=m.KIND, root_review_approved=True, plan=m.identity(path), source_bindings=m.sources(),
        output=str(output), limits=m.LIMITS,
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat())
    return p, path, a, output


@pytest.mark.parametrize('mutation', ['approval', 'limits', 'sources', 'expired'])
def test_changed_authority_refused_before_guard_or_output(tmp_path, monkeypatch, mutation):
    _, path, a, out = setup_execution(tmp_path, monkeypatch)
    if mutation == 'approval': a['root_review_approved'] = False
    elif mutation == 'limits': a['limits'] = dict(m.LIMITS, attempts=5)
    elif mutation == 'sources': a['source_bindings'] = []
    else: a['expires_utc'] = '2000-01-01T00:00:00Z'
    auth = path.parent/'auth.json'; m.save(auth, a)
    with pytest.raises(ValueError):
        m.execute(path, auth, out, lambda **k: pytest.fail('premature guard'),
                  lambda *a: pytest.fail('unauthorized HTTP'))
    assert not out.exists()


def test_resource_refusal_does_not_consume_packet_marker(tmp_path, monkeypatch):
    _, path, a, out = setup_execution(tmp_path, monkeypatch)
    auth = path.parent/'auth.json'; m.save(auth, a)
    def refuse(**kwargs):
        raise ValueError('Shared reserve reached')
    with pytest.raises(ValueError, match='Shared reserve'):
        m.execute(path, auth, out, refuse, lambda *a: pytest.fail('unauthorized HTTP'))
    assert not out.exists() and not (path.parent/'modern_overlap_authorization_used.json').exists()


def test_failed_packet_cannot_be_restarted_under_new_output_alias(tmp_path, monkeypatch):
    _, path, a, out = setup_execution(tmp_path, monkeypatch)
    auth = path.parent/'auth.json'; m.save(auth, a)
    FakeConnection.wire = b'HTTP/1.1 503 Busy\r\nContent-Length: 0\r\n\r\n'
    transport = lambda task, b: m.request_once(task, b, FakeConnection)
    report = m.execute(path, auth, out, lambda **k: None, transport)
    assert report['status'] == 'HOLD' and report['request_attempts'] == 1
    assert report['uncertain_body_bytes'] == 16*1024
    a['output'] = str(out.parent/'alias')
    auth2 = path.parent/'auth2.json'; m.save(auth2, a)
    with pytest.raises(FileExistsError):
        m.execute(path, auth2, out.parent/'alias', lambda **k: None,
                  lambda *a: pytest.fail('alias retry'))


def mock_live_transport(*, incomplete=False, pagination=False):
    def run(task, b):
        if task['name'] == 'series_metadata':
            payload = metadata()
        else:
            payload = points(task['day'])
            if incomplete:
                payload['features'].pop()
                payload['numberMatched'] = payload['numberReturned'] = 24
            if pagination:
                payload['links'] = [dict(rel='next', href=task['url']+'&offset=25')]
        raw = json.dumps(payload).encode()
        FakeConnection.wire = b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        return m.request_once(task, b, FakeConnection)
    return run


def test_complete_execution_records_both_source_editions_without_adopting_policy(tmp_path, monkeypatch):
    _, path, a, out = setup_execution(tmp_path, monkeypatch)
    auth = path.parent/'auth.json'; m.save(auth, a)
    report = m.execute(path, auth, out, lambda **k: None, mock_live_transport())
    assert report['status'] == 'passed_interface_overlap_qualification'
    assert report['request_attempts'] == 3 and len(report['observations']) == 2
    assert report['observations'][0]['comparison']['legacy_unknown_91_samples'] == 97
    assert not report['quality_policy_adopted'] and not report['legacy_91_meaning_resolved']
    assert not report['historical_source_release'] and report['additional_coverage_days'] == 0
    assert report['response_body_wire_bytes'] <= m.LIMITS['body_wire_bytes']
    assert sum(p.stat().st_size for p in path.parent.rglob('*') if p.is_file()) < m.LIMITS['retained_bytes']


@pytest.mark.parametrize('failure', ['incomplete', 'pagination'])
def test_raw_first_day_evidence_retained_on_parsing_or_boundary_failure(tmp_path, monkeypatch, failure):
    _, path, a, out = setup_execution(tmp_path, monkeypatch)
    auth = path.parent/'auth.json'; m.save(auth, a)
    report = m.execute(path, auth, out, lambda **k: None,
                       mock_live_transport(**{failure: True}))
    assert report['status'] == 'HOLD' and report['request_attempts'] == 2
    assert len(report['observations']) == 1
    m.previous.checked(report['observations'][0]['response'])
    assert not (out/'ordinary_approved.response.json').exists()


def test_shared_packet_lock_refuses_competing_packet_before_http(tmp_path, monkeypatch):
    _, path, a, out = setup_execution(tmp_path, monkeypatch)
    auth = path.parent/'auth.json'; m.save(auth, a)
    with (path.parent.parent/'packet.lock').open('a+b') as handle:
        m.fcntl.flock(handle, m.fcntl.LOCK_EX | m.fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            m.execute(path, auth, out, lambda **k: pytest.fail('Premature resource guard'),
                      lambda *a: pytest.fail('Competing HTTP'))
    assert not out.exists()


def test_actual_retained_modern_metadata_selects_00011_points_without_second_metadata_get():
    p = m.continuation_plan()
    assert p['selected_series']['time_series_id'] == '81fdf73e98614040959b5c3b2dcc7423'
    assert p['selected_series']['metadata']['statistic_id'] == '00011'
    assert p['prior_costs'] == dict(attempts=1, body=4075, header=1040,
                                  uncertain_body=0, uncertain_header=0)
    assert p['maximum_new_attempts'] == 2 and p['metadata_request_must_not_repeat']
    assert len(p['tasks']) == 2
    assert all(t['url'] not in p['prior_attempt_urls'] for t in p['tasks'])
    assert sum(t['max_body_bytes'] for t in p['tasks']) == 256*1024


def test_modern_00011_observations_require_exact_metadata_statistic():
    meta = metadata(); meta['features'][0]['properties']['statistic_id'] = '00011'
    selected = m.select_series(meta)
    p = points()
    for row in p['features']:
        row['properties']['statistic_id'] = '00011'
    samples, _ = m.parse_observations(p, '2021-01-20', selected)
    assert len(samples) == 25
    p['features'][2]['properties']['statistic_id'] = '00000'
    with pytest.raises(ValueError, match='differs'):
        m.parse_observations(p, '2021-01-20', selected)


@pytest.mark.parametrize('mutation', ['negative', 'unsettled', 'duplicate', 'wrong_total', 'unknown'])
def test_continuation_ancestral_exposure_cannot_be_reset_or_ignored(mutation):
    rows = [json.loads(line) for line in (m.STAGE/'capture.r01/requests.jsonl').read_bytes().splitlines()]
    if mutation == 'negative':
        next(row for row in rows if row['event'] == 'wire_charge')['observed_bytes'] = -1
    elif mutation == 'unsettled': rows.pop()
    elif mutation == 'duplicate': rows.extend(copy.deepcopy(rows))
    elif mutation == 'wrong_total': rows[-1]['cumulative_body_wire_bytes'] = 0
    else: rows.insert(1, dict(event='ignored'))
    with pytest.raises(ValueError):
        m.cumulative_spend(rows)


def setup_continuation(tmp_path, monkeypatch):
    p = m.continuation_plan()
    stage = tmp_path/'fixture_runtime'/'usgs_r01'; stage.mkdir(parents=True)
    monkeypatch.setattr(m, 'STAGE', stage)
    monkeypatch.setattr(m, 'continuation_plan', lambda: copy.deepcopy(p))
    path = stage/'continuation_plan.json'; m.save(path, p)
    out = stage/'capture.r02'
    a = dict(kind=m.CONTINUATION_KIND, root_review_approved=True, plan=m.identity(path),
        source_bindings=m.sources(), limits=m.LIMITS, maximum_new_attempts=2,
        output=str(out), expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat())
    auth = stage/'authorization.r02.json'; m.save(auth, a)
    return p, path, auth, out


def continuation_transport(task, b):
    assert task['name'] != 'series_metadata'
    payload = points(task['day'])
    for row in payload['features']:
        row['properties'].update(time_series_id='81fdf73e98614040959b5c3b2dcc7423', statistic_id='00011')
    raw = json.dumps(payload).encode()
    FakeConnection.wire = b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
    return m.request_once(task, b, FakeConnection)


def test_continuation_completes_unattempted_days_without_resetting_cumulative_costs(tmp_path, monkeypatch):
    p, path, auth, out = setup_continuation(tmp_path, monkeypatch)
    result = m.continue_unattempted(path, auth, out, lambda **k: None, continuation_transport)
    assert result['status'] == 'passed_interface_overlap_qualification'
    assert result['request_attempts'] == 3 and result['new_request_attempts'] == 2
    assert result['response_body_wire_bytes'] > p['prior_costs']['body']
    assert result['response_header_bytes'] > p['prior_costs']['header']
    assert not result['metadata_request_repeated'] and not result['legacy_91_meaning_resolved']
    ancestry = [json.loads(line) for line in Path(p['parent_ledger']['path']).read_bytes().splitlines()]
    current = [json.loads(line) for line in (out/'requests.jsonl').read_bytes().splitlines()]
    costs, urls = m.cumulative_spend(ancestry+current)
    assert costs['attempts'] == 3 and costs['body'] == result['response_body_wire_bytes']
    assert urls[0] == m.metadata_task()['url']


def test_failed_continuation_does_not_try_second_day_or_allow_alias(tmp_path, monkeypatch):
    p, path, auth, out = setup_continuation(tmp_path, monkeypatch)
    FakeConnection.wire = b'HTTP/1.1 503 Busy\r\nContent-Length: 0\r\n\r\n'
    result = m.continue_unattempted(path, auth, out, lambda **k: None,
        lambda task, b: m.request_once(task, b, FakeConnection))
    assert result['status'] == 'HOLD' and result['new_request_attempts'] == 1
    assert result['request_attempts'] == 2 and result['uncertain_body_bytes'] == 128*1024
    a = m.read(auth); a['output'] = str(out.parent/'alias')
    second = out.parent/'second_auth.json'; m.save(second, a)
    with pytest.raises(FileExistsError):
        m.continue_unattempted(path, second, out.parent/'alias', lambda **k: None,
                              lambda *a: pytest.fail('Alias restart'))


def test_continuation_shared_resource_refusal_precedes_single_use(tmp_path, monkeypatch):
    _, path, auth, out = setup_continuation(tmp_path, monkeypatch)
    def refuse(**kwargs):
        raise ValueError('Shared reserve reached')
    with pytest.raises(ValueError, match='Shared reserve'):
        m.continue_unattempted(path, auth, out, refuse, lambda *a: pytest.fail('HTTP'))
    assert not out.exists() and not (out.parent/'modern_overlap_continuation_used.json').exists()
