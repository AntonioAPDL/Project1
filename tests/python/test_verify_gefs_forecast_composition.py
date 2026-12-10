"""Union, spending and independent numerical safeguards without HTTP."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location('gefs_composition', SCRIPTS / 'verify_gefs_forecast_composition.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def ledger(path, events):
    path.write_text(''.join(json.dumps(event) + '\n' for event in events))
    return path


def test_partial_origin_overlap_adds_only_missing_fields():
    result = m.union_scope({'A': 'a', 'B': 'b'}, {'B': 'b', 'C': 'c'}, {'A', 'B', 'C'})
    assert result['union_fields'] == 3
    assert result['additional_fields'] == result['overlapping_fields'] == 1


@pytest.mark.parametrize('old,new,expected', [
    ({'A': 'a'}, {'A': 'changed'}, {'A'}),
    ({'A': 'a'}, {'B': 'b'}, {'A', 'B', 'missing'}),
    ({'A': 'a'}, {'B': 'b', 'extra': 'x'}, {'A', 'B'}),
])
def test_conflict_missing_and_extraneous_union_refused(old, new, expected):
    with pytest.raises(ValueError): m.union_scope(old, new, expected)


def test_ledger_replay_charges_partial_failure_without_inventing_success(tmp_path):
    events = [dict(event='request', request_id='x', reserved_bytes=10, url='native', byte_start=0, byte_end=9),
              dict(event='body_charge', request_id='x', read_bytes=4),
              dict(event='uncertain_body_bound_charge', request_id='x', charged_bytes=6),
              dict(event='request_error', request_id='x')]
    result = m.ledger_totals(ledger(tmp_path / 'ledger.jsonl', events))
    assert result['attempts'] == 1 and result['charged_body_bytes'] == 10
    assert result['observed_bytes'] == 4 and result['uncertain_bytes'] == 6


def test_short_complete_index_releases_unused_reservation_without_charging_it(tmp_path):
    events = [dict(event='request', request_id='idx', reserved_bytes=128 * 1024, url='native.idx'),
              dict(event='body_charge', request_id='idx', read_bytes=5207),
              dict(event='request_complete', request_id='idx', response_body_bytes=5207)]
    result = m.ledger_totals(ledger(tmp_path / 'index.jsonl', events))
    assert result['charged_body_bytes'] == result['observed_bytes'] == 5207
    assert result['uncertain_bytes'] == 0


@pytest.mark.parametrize('events', [
    [dict(event='request', request_id='x', reserved_bytes=10, url='native')],
    [dict(event='body_charge', request_id='x', read_bytes=10)],
    [dict(event='request', request_id='x', reserved_bytes=10, url='native'),
     dict(event='body_charge', request_id='x', read_bytes=11)],
    [dict(event='request', request_id='x', reserved_bytes=10, url='native'),
     dict(event='request_complete', request_id='x')],
])
def test_unsettled_unbound_excessive_and_false_success_accounting_refused(tmp_path, events):
    with pytest.raises(ValueError): m.ledger_totals(ledger(tmp_path / 'bad.jsonl', events))


def test_duplicate_scientific_field_record_refused():
    task = dict(url='native', origin='origin')
    record = dict(task=task, fields=[dict(variable=v, range={}, decoded={},
                                        evidence={'payload': {'sha256': v}}) for v in ('APCP', 'SOILW')])
    table = {}
    m.insert_fields(table, record, {'native': task})
    with pytest.raises(ValueError, match='Duplicate scientific field'):
        m.insert_fields(table, record, {'native': task})


def direct_fixture():
    records = [dict(task={'role': role, 'lead': lead}, fields=[
        dict(variable='APCP', decoded={'value': 10 if role == 'provider_mean' else 20}),
        dict(variable='SOILW', decoded={'value': .25 if role == 'provider_mean' else .5})])
        for role in ('provider_mean', 'control') for lead in range(54, 721, 6)]
    rows = [dict(date=(m.date(2022, 12, 25) + m.timedelta(days=i + 1)).isoformat(),
                 ppt_mm=str(float(m.Fraction(1280, 31))), soil_m3_m3=str(float(m.Fraction(8, 31))))
            for i in range(28)]
    return rows, records


def test_independent_direct_values_accept_csv_strings_and_all448_fields():
    rows, records = direct_fixture()
    assert m.direct_daily_check('2022-12-25', records, rows) == 56


@pytest.mark.parametrize('mutation', ['missing', 'duplicate', 'date', 'value'])
def test_direct_oracle_requires_exact_coverage_calendar_and_values(mutation):
    rows, records = direct_fixture()
    if mutation == 'missing': records.pop()
    elif mutation == 'duplicate': records[-1] = deepcopy(records[0])
    elif mutation == 'date': rows[0]['date'] = '2022-12-25'
    else: rows[-1]['soil_m3_m3'] = '999'
    with pytest.raises(ValueError): m.direct_daily_check('2022-12-25', records, rows)
