"""Small fictional counterexamples; no runtime packet or network access."""
import importlib.util
import json
from pathlib import Path

import pytest


SOURCE = Path(__file__).resolve().parents[2] / 'scripts/audit_gefs_capacity_partial_closeout.py'
SPEC = importlib.util.spec_from_file_location('partial_closeout_test_subject', SOURCE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def task(role='provider_mean'):
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = 'gefs.20201204/00/atmos/pgrb2ap5/' + stem + '.t00z.pgrb2a.0p50.f066'
    return dict(weather_issue_date='2020-12-04', cycle_hour_utc=0, role=role,
                lead_hours=66, variables=['SOILW', 'APCP'], source_key=key,
                url=AUDIT.HTTP_ROOT + key)


def events():
    return [
        dict(event='metadata_request', request_id='1', at_utc='2026-12-12T08:00:00+00:00',
             method='HEAD', url=task()['url'], body_reservation=0, header_reservation=16384),
        dict(event='metadata_header_charge', request_id='1', observed_bytes=100, uncertain_bytes=0),
        dict(event='metadata_response', request_id='1', status=200,
             headers={'Content-Length': '300'}),
        dict(event='metadata_settled', request_id='1'),
    ]


def encoded(rows):
    return b''.join(AUDIT.canonical(row) for row in rows)


def index(role='provider_mean'):
    token = 'ens mean' if role == 'provider_mean' else 'ENS=low-res ctl'
    return ('1:0:d=2020120400:SOILW:0-0.1 m below ground:66 hour fcst:' + token + '\n'
            '2:100:d=2020120400:APCP:surface:60-66 hour acc fcst:' + token + '\n'
            '3:200:d=2020120400:TMP:surface:66 hour fcst:' + token + '\n').encode()


def test_settled_trailing_head_keeps_missing_get():
    domain = [('HEAD', task()['url']), ('GET', task()['url'] + '.idx')]
    result = AUDIT.replay_ledger(encoded(events()), domain)
    assert result['costs'] == dict(attempts=1, body=0, header=100,
                                  uncertain_body=0, uncertain_header=0)
    assert domain[len(result['order']):] == [('GET', task()['url'] + '.idx')]


@pytest.mark.parametrize('change', ['missing_settlement', 'repeated_query', 'body_on_head',
                                    'unbound_charge', 'wrong_url', 'late_request', 'bad_response'])
def test_rejects_incomplete_or_changed_expenditure(change):
    rows = events()
    if change == 'missing_settlement':
        rows.pop()
    elif change == 'repeated_query':
        for row in events():
            rows.append(dict(row, request_id='2'))
    elif change == 'body_on_head':
        rows.insert(2, dict(event='metadata_body_charge', request_id='1', observed_bytes=1,
                            uncertain_bytes=0))
    elif change == 'unbound_charge':
        rows[1]['request_id'] = '9'
    elif change == 'wrong_url':
        rows[0]['url'] += '?changed=1'
    elif change == 'late_request':
        rows[0]['at_utc'] = '2026-12-12T20:00:00+00:00'
    else:
        rows[2]['status'] = 503
    with pytest.raises(ValueError):
        AUDIT.replay_ledger(encoded(rows), [('HEAD', task()['url'])])


def test_charge_uncertainty_is_preserved():
    rows = events()
    rows[1]['uncertain_bytes'] = 11
    result = AUDIT.replay_ledger(encoded(rows), [('HEAD', task()['url'])])
    assert result['costs']['header'] == 111
    assert result['costs']['uncertain_header'] == 11


def test_boolean_head_reservation_does_not_mean_integer_zero():
    rows = events()
    rows[0]['body_reservation'] = False
    with pytest.raises(ValueError, match='ceiling changed'):
        AUDIT.replay_ledger(encoded(rows), [('HEAD', task()['url'])])


@pytest.mark.parametrize('role', ['provider_mean', 'control'])
def test_exact_index_ranges_without_role_text_normalization(role):
    rows = AUDIT.independent_ranges(task(role), index(role), {'size': 300})
    assert [(row['short_name'], row['start'], row['end']) for row in rows] == [
        ('SOILW', 0, 99), ('APCP', 100, 199)]
    assert rows[0]['raw'].endswith(':ens mean' if role == 'provider_mean' else ':ENS=low-res ctl')


def test_boolean_cycle_hour_does_not_mean_midnight():
    selected = task()
    selected['cycle_hour_utc'] = False
    with pytest.raises(ValueError, match='cycle'):
        AUDIT.independent_ranges(selected, index(), {'size': 300})


@pytest.mark.parametrize('change', ['wrong_role', 'wrong_issue', 'wrong_interval',
                                    'duplicate_range', 'unordered_offsets', 'wrong_task_url'])
def test_rejects_scientifically_different_index(change):
    raw, selected = index(), task()
    if change == 'wrong_role':
        raw = index('control')
    elif change == 'wrong_issue':
        raw = raw.replace(b'd=2020120400', b'd=2020120300')
    elif change == 'wrong_interval':
        raw = raw.replace(b'60-66 hour', b'54-66 hour')
    elif change == 'duplicate_range':
        raw = raw.replace(b'TMP:surface', b'APCP:surface').replace(
            b'TMP:surface:66 hour fcst', b'APCP:surface:60-66 hour acc fcst')
        raw = raw.replace(b'3:200:d=2020120400:APCP:surface:66 hour fcst',
                          b'3:200:d=2020120400:APCP:surface:60-66 hour acc fcst')
    elif change == 'unordered_offsets':
        raw = raw.replace(b'2:100:', b'2:0:')
    else:
        selected['url'] += '.idx'
    with pytest.raises(ValueError):
        AUDIT.independent_ranges(selected, raw, {'size': 300})


def test_reader_refuses_tamper_and_total_ceiling(tmp_path):
    path = tmp_path / 'small.json'
    path.write_bytes(b'{}')
    reader = AUDIT.Reader(total_cap=2)
    _, ref = reader.read(path, cap=10)
    with pytest.raises(ValueError, match='Total input-read ceiling'):
        reader.read(path, cap=10)
    with pytest.raises(ValueError, match='identity differs'):
        AUDIT.Reader().read(path, cap=10, reference=dict(ref, sha256='0' * 64))


def test_reader_refuses_symlink_and_oversized_input(tmp_path):
    path = tmp_path / 'source.json'
    path.write_bytes(b'{}')
    alias = tmp_path / 'alias.json'
    alias.symlink_to(path)
    with pytest.raises(ValueError):
        AUDIT.Reader().read(alias, cap=10)
    with pytest.raises(ValueError):
        AUDIT.Reader().read(path, cap=1)


def test_final_recheck_detects_early_input_changed_during_later_reads(tmp_path):
    early, later = tmp_path / 'early.json', tmp_path / 'later.json'
    early.write_bytes(b'{}')
    later.write_bytes(b'[]')
    reader = AUDIT.Reader()
    reader.read(early, cap=10)
    reader.read(later, cap=10)
    assert reader.recheck_consumed() == 2
    assert reader.content_bytes == 8
    early.write_bytes(b'[]')
    with pytest.raises(ValueError, match='identity differs'):
        reader.recheck_consumed()


@pytest.mark.parametrize('raw', [b'{"x":1,"x":2}', b'{"x":NaN}'])
def test_strict_json_refuses_ambiguous_values(raw):
    with pytest.raises(ValueError):
        AUDIT.strict_json(raw)
