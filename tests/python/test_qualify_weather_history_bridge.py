"""Independent calendar, source-proof and daily-arithmetic checks for the bridge."""
import copy
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_weather_history_bridge as mod
import test_stage1_gefs_overlap as fixture


ROOT = Path(__file__).resolve().parents[2]


def test_registered_calendar_and_observation_counts():
    config = json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())
    plan = mod.study_plan(config)
    assert plan['CFS_daily_targets'] == 10130
    # Three complete leap years plus remaining year days, computed separately.
    assert plan['GEFS_rolling_daily_targets'] == 821
    assert plan['GEFS_objects'] == 821*31*4 == 101804
    assert plan['GEFS_selected_fields'] == 203608
    assert plan['GEFS_first_issue'] == '2020-09-24'
    assert plan['GEFS_last_issue'] == '2022-12-23'
    assert plan['historical_lead_rule_production_approved'] is False
    tasks = list(mod.expected_tasks(plan))
    assert len({t['object_url'] for t in tasks}) == 101804
    assert tasks[0]['target_date'] == '2020-09-26'
    assert tasks[-1]['target_date'] == '2022-12-25'
    assert tasks[0]['weather_issue_date'] != '2021-01-22'  # one pilot is not all rolling history


@pytest.mark.parametrize('mutation', ['common_start', 'role', 'duplicate', 'order'])
def test_rejects_changed_study_definitions(mutation):
    config = json.loads((ROOT/'config/calibration_input_preparation_20261207.json').read_text())
    if mutation == 'common_start':
        config['common_start'] = '2010-01-01'
    elif mutation == 'role':
        config['origins'][0]['role'] = 'assessment'
    elif mutation == 'duplicate':
        config['origins'][1]['date'] = config['origins'][0]['date']
    else:
        config['origins'].reverse()
    with pytest.raises(ValueError):
        mod.study_plan(config)


@pytest.mark.parametrize('target,issue', [('2020-03-01', '2020-02-28'),
                                         ('2021-03-01', '2021-02-27'),
                                         ('2022-01-01', '2021-12-30')])
def test_exact_rolling_issue_and_utc_endpoints(target, issue):
    first = mod.task(target, 0, 54)
    last = mod.task(target, 30, 72)
    assert first['weather_issue_date'] == last['weather_issue_date'] == issue
    assert first['object_url'].endswith('gec00.t00z.pgrb2a.0p50.f054')
    assert last['object_url'].endswith('gep30.t00z.pgrb2a.0p50.f072')
    with pytest.raises(ValueError):
        mod.task(target, 0, 78)


def retained_fixture(tmp_path):
    rows = [r for r in fixture.native_rows() if r['target_date'] == '2020-09-26']
    for row in rows:
        issue, lead = row['weather_issue_date'].replace('-', ''), row['lead_hours']
        raw = (f'1:0:d={issue}00:SOILW:0-0.1 m below ground:{lead} hour fcst:\n'
               f'2:10:d={issue}00:APCP:surface:{lead-6}-{lead} hour acc fcst:\n'
               f'3:20:d={issue}00:TMP:surface:{lead} hour fcst:\n').encode()
        index = tmp_path/(hashlib.sha256(raw).hexdigest()+'.idx')
        index.write_bytes(raw)
        body = (b'soil000000' if row['short_name'] == 'SOILW' else b'rain000000')
        message = tmp_path/(hashlib.sha256(body).hexdigest()+'.grib')
        message.write_bytes(body)
        entries = mod.legacy.select_ranges(mod.legacy.parse_idx(raw.decode()), lead)
        selected = next(r for r in entries if r['short_name'] == row['short_name'])
        row.update(retained_index_path=str(index), retained_message_path=str(message),
                   index_sha256=hashlib.sha256(raw).hexdigest(), message_sha256=hashlib.sha256(body).hexdigest(),
                   index_line=selected['raw'], byte_start=selected['start'], byte_end=selected['end'])
    return rows


def test_all_members_independent_arithmetic_and_compact_result(tmp_path):
    result, checked = mod.qualified_day(retained_fixture(tmp_path), '2020-09-26')
    assert result['members'] == 31 and result['fields'] == len(checked) == 248
    assert result['ppt_mm'] == 66
    assert result['soil_m3_m3'] == pytest.approx(.13)
    assert result['independent_arithmetic_passed']
    assert result['first_publication_proven'] is False
    assert result['native_redecoded'] is False


@pytest.mark.parametrize('corruption', ['missing_member', 'duplicate_endpoint', 'changed_message', 'changed_index', 'longer_lead', 'wrong_target'])
def test_rejects_incomplete_or_altered_evidence(tmp_path, corruption):
    rows = retained_fixture(tmp_path)
    if corruption == 'missing_member':
        rows.pop()
    elif corruption == 'duplicate_endpoint':
        rows[-1] = copy.deepcopy(rows[-2])
    elif corruption == 'changed_message':
        Path(rows[0]['retained_message_path']).write_bytes(b'changed!!!')
    elif corruption == 'changed_index':
        Path(rows[0]['retained_index_path']).write_text('changed')
    elif corruption == 'longer_lead':
        rows[-1]['lead_hours'] = 78
    else:
        rows[-1]['target_date'] = '2020-09-27'
    with pytest.raises(ValueError):
        mod.qualified_day(rows, '2020-09-26')


def test_bounds_are_frozen_and_timestamp_is_not_first_publication(tmp_path):
    path = tmp_path/'record.json'
    path.write_text('{}')
    ref = mod.identity(path)
    assert mod.checked(ref) == path
    path.write_text('{"changed": true}')
    with pytest.raises(ValueError, match='Frozen input changed'):
        mod.checked(ref)
    assert mod.timestamp('2020-09-24T04:00:00.000Z').isoformat() == '2020-09-24T04:00:00+00:00'
    with pytest.raises(ValueError, match='timezone'):
        mod.timestamp('2020-09-24T04:00:00')
