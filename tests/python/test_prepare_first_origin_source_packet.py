"""Offline boundary and provenance tests for the first-origin candidate packet."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_first_origin_source_packet as packet


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Source-packet preparation must not use network')
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(socket, 'getaddrinfo', forbidden)
    monkeypatch.setattr(socket.socket, 'connect', forbidden)


def test_fixed_calendar_reuses_registered_origins_and_roles():
    config = json.loads((packet.ROOT/'config/calibration_input_preparation_20261207.json').read_text())
    assert len(packet.validate_calendar(config)) == 51
    altered = deepcopy(config)
    altered['origins'][0]['role'] = 'assessment'
    with pytest.raises(ValueError, match='roles'):
        packet.validate_calendar(altered)
    altered = deepcopy(config); altered['common_start'] = '1987-01-01'
    with pytest.raises(ValueError, match='start'):
        packet.validate_calendar(altered)


def test_rolling_dependencies_are_distinct_issues_and_mean_control_only():
    rows = packet.rolling_tasks()
    assert len(rows) == len({r['url'] for r in rows}) == 960
    assert len({r['weather_issue_date'] for r in rows}) == 120
    assert rows[0]['weather_issue_date'] == '2020-09-24'
    assert rows[-1]['weather_issue_date'] == '2021-01-21'
    assert {r['lead_hours'] for r in rows} == {54, 60, 66, 72}
    assert {r['role'] for r in rows} == {'provider_mean', 'control'}
    assert all(('geavg.' in r['url']) == (r['role'] == 'provider_mean') for r in rows)
    assert all(len(r['historical_targets']) == 1 and r['future_origins'] == [] for r in rows)
    assert all(r['variables'] == ['SOILW', 'APCP'] for r in rows)


def test_other_origin_is_not_silently_substituted():
    with pytest.raises(ValueError, match='only the first'):
        packet.rolling_tasks('2021-02-07')


def test_cfs_prefix_and_next_midnight_are_explicit():
    prefix = packet.days(packet.START, packet.SPLICE-packet.timedelta(days=1))
    assert len(prefix) == 10130
    assert prefix[-1].isoformat() == '2020-09-25'
    assert (prefix[-1]+packet.timedelta(days=1)).isoformat() == '2020-09-26'
    assert len(packet.days(packet.SPLICE, packet.date(2022, 12, 25))) == 821


def test_unselected_carry_in_is_unknown_not_zero():
    value = packet.carry_in_scope()
    assert value['days'] is None and value['dates'] is None
    assert value['policy'] == 'UNSELECTED'
    assert value['initial_values_invented'] is False
    assert value['acquisition_cost_bytes'] is None


def test_declared_carry_in_does_not_change_the_state_calendar():
    value = packet.carry_in_scope(3)
    assert value['dates'] == ['1992-12-29', '1992-12-30', '1992-12-31']
    assert value['state_calendar_start'] == '1993-01-01'
    assert value['scientific_feature_policy_qualified'] is False
    assert packet.carry_in_scope(0)['dates'] == []


@pytest.mark.parametrize('bad', [-1, 367, True, 1.5])
def test_invalid_carry_in_refused(bad):
    with pytest.raises(ValueError, match='Carry-in'):
        packet.carry_in_scope(bad)


@pytest.mark.parametrize('raw', [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'])
def test_ambiguous_or_nonfinite_json_refused(raw):
    with pytest.raises(ValueError):
        packet.parse_json(raw)


def test_bound_identity_cannot_survive_a_changed_source(tmp_path):
    path = tmp_path/'source.json'; path.write_text('{}')
    _, ref = packet.bound_bytes(path)
    path.write_text('{"changed":true}')
    with pytest.raises(ValueError, match='identity changed'):
        packet.checked(ref)


def test_duplicate_object_identity_does_not_accumulate_or_shadow():
    store = {}; obj = dict(size=123, etag='original', last_modified='before-origin')
    packet.merge_metadata(store, 'object', obj)
    packet.merge_metadata(store, 'object', dict(obj))
    assert len(store) == 1
    with pytest.raises(ValueError, match='Conflicting'):
        packet.merge_metadata(store, 'object', dict(obj, size=124))


def empty_cache(n=960):
    return dict(totals=dict(index_tasks_not_verified_in_snapshot=n,
        selected_native_bytes_for_verified_indexes=0, verified_native_cache_bytes=0),
        all_native_costs_known=False)


def test_missing_indexes_never_become_zero_full_history_cost_or_new_budget():
    value = packet.cost_scope(empty_cache())
    assert value['rolling_GEFS']['complete_native_cost_bytes'] is None
    assert value['CFS_prefix']['selected_native_bytes'] is None
    assert value['CFS_prefix']['daily_targets'] == 10130
    assert value['historical_source_response_cap_bytes'] is None
    assert value['aggregate_request_cap'] is None
    assert value['rolling_GEFS']['metadata_response_or_header_exposure_bytes'] is None
    assert value['rolling_GEFS']['counts_do_not_bound_metadata_HEAD_or_listing_requests']
    assert not value['aggregate_exact_cost_complete']
    assert not value['future_allowances_transferred']
    assert not value['old_31_member_extrapolation_used']


def test_known_ranges_and_retained_fields_are_accounted_once():
    cache = empty_cache(959)
    cache['totals'].update(selected_native_bytes_for_verified_indexes=200, verified_native_cache_bytes=70)
    value = packet.cost_scope(cache)['rolling_GEFS']
    assert value['exact_unretained_native_bytes_for_verified_indexes'] == 130
    assert value['two_attempt_exposure_for_known_missing_native_bytes'] == 260
    assert value['complete_missing_native_cost_bytes'] is None
    cache['totals']['verified_native_cache_bytes'] = 201
    with pytest.raises(ValueError, match='exceed'):
        packet.cost_scope(cache)


def test_candidate_register_never_promotes_documented_or_sampled_evidence():
    docs = {'source_status': {'component_matrix': []}}
    ref = dict(path='/retained/source_status.json', bytes=2, sha256='a'*64)
    register = packet.source_draft(docs, {'source_status': ref}, inherited_future=ref)
    assert register['kind'] == 'weather_source_origin_candidate_register'
    assert register['status'] == 'candidate'
    assert register['kind'] != 'weather_to_refit_source_origin_edition_register'
    assert len(register['records']) == len(register['required_source_origins']) == 9
    assert register['release_scope']['origins'] == ['2021-01-23']
    assert register['older_nldas_edition_policy'] == 'recovered_original_editions_only'
    assert all(row['status'] == 'held' and row['blockers'] for row in register['records'])
    assert all(row['publication_evidence'] == [] and not row['availability_by_cutoff_established']
        for row in register['records'])
    assert not register['source_adopted'] and not register['fitting_authorized']


def control_fixture(tmp_path, include_parent_size=True):
    runtime = tmp_path
    task = next(r for r in packet.rolling_tasks() if r['role'] == 'control')
    idx = ('1:0:d=2020092400:SOILW:0-0.1 m below ground:54 hour fcst:ENS=low-res ctl\n'
        '2:5:d=2020092400:APCP:surface:48-54 hour acc fcst:ENS=low-res ctl\n'
        '3:12:d=2020092400:TMP:surface:54 hour fcst:ENS=low-res ctl\n').encode()
    path = runtime/'native.idx'; path.write_bytes(idx)
    native = []
    for variable, start, end, payload in [('SOILW',0,4,b'12345'),('APCP',5,11,b'1234567')]:
        message = runtime/(variable+'.grib'); message.write_bytes(payload)
        native.append(dict(object_url=task['url'], member=0, short_name=variable,
            weather_issue_date='2020-09-24', lead_hours=54, retained_index_path=str(path),
            index_sha256=hashlib.sha256(idx).hexdigest(), object_size=20,
            byte_start=start, byte_end=end, index_line=idx.decode().splitlines()[0 if variable=='SOILW' else 1],
            retained_message_path=str(message), message_sha256=hashlib.sha256(payload).hexdigest(),
            message_bytes=len(payload)))
    if not include_parent_size:
        for row in native:
            del row['object_size']
    files = [('stage1_weather_qualification_20261207_r01/gefs_result.json', json.dumps(dict(native_rows=native)).encode()),
        ('gefs_daily_comparison_20261207_r01/native_points.csv', b'object_url\n'),
        ('gefs_prior_cycle_preparation_20261207_r01/pilot/native_points.csv', b'object_url\n')]
    refs = []
    for relative, raw in files:
        q = runtime/relative; q.parent.mkdir(parents=True, exist_ok=True); q.write_bytes(raw)
        refs.append(packet.bound_bytes(q)[1])
    q = runtime/'cfs_source_decision_20261208_r01/history_bridge_r03/qualification.json'
    q.parent.mkdir(parents=True)
    q.write_text(json.dumps(dict(kind='weather_history_bridge_offline_qualification',
        source_recipe_adopted=False, bound_inputs=refs)))
    cache = dict(tasks=[dict(source_key=task['source_key'], metadata_available=False,
        verified_index=None, verified_native_fields=[], errors=[])])
    return runtime, task, cache


def test_old_control_native_evidence_reused_without_provider_mean_or_requests(tmp_path):
    runtime, task, cache = control_fixture(tmp_path)
    refs = packet.retained_control_samples(runtime, [task], cache)
    assert refs
    assert cache['totals']['verified_index_tasks'] == 1
    assert cache['totals']['verified_native_cache_fields'] == 2
    assert cache['totals']['verified_native_cache_bytes'] == 12
    assert cache['tasks'][0]['verified_index']['parent_size_rechecked'] is True
    assert task['role'] == 'control'


def test_legacy_control_payload_corruption_is_refused(tmp_path):
    runtime, task, cache = control_fixture(tmp_path)
    (runtime/'APCP.grib').write_bytes(b'changed')
    with pytest.raises(ValueError, match='payload changed'):
        packet.retained_control_samples(runtime, [task], cache)


def test_old_exact_ranges_do_not_invent_missing_parent_metadata(tmp_path):
    runtime, task, cache = control_fixture(tmp_path, include_parent_size=False)
    packet.retained_control_samples(runtime, [task], cache)
    row = cache['tasks'][0]
    assert row['selected_native_bytes'] == 12
    assert not row['metadata_available']
    assert row['verified_index']['parent_bounds_inherited_from_bound_bridge']
    assert not row['verified_index']['parent_size_rechecked']
    assert cache['totals']['verified_index_tasks'] == 1
    assert cache['totals']['parent_and_index_metadata_unknown'] == 1


def minimal_result():
    return dict(packet={'kind': 'test_candidate_only'}, source_register_draft={},
        cache_inventory={}, cost_scope={}, rolling_dependencies=[])


def test_prepare_is_exclusive_and_confined_to_the_named_stage(tmp_path):
    output = tmp_path/packet.STAGE_NAME/'packet.r01'
    ref = packet.write_packet(minimal_result(), output, tmp_path)
    assert packet.checked(ref)
    assert len((output/'CFS_calendar_dependencies.csv').read_text().splitlines()) == 10131
    with pytest.raises(ValueError, match='already exists'):
        packet.write_packet(minimal_result(), output, tmp_path)
    with pytest.raises(ValueError, match='named common-input stage'):
        packet.write_packet(minimal_result(), tmp_path/'outside', tmp_path)


def test_prepare_refuses_a_symlinked_stage(tmp_path):
    outside = tmp_path/'outside'; outside.mkdir()
    (tmp_path/packet.STAGE_NAME).symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match='symlink'):
        packet.write_packet(minimal_result(), tmp_path/packet.STAGE_NAME/'packet.r01', tmp_path)


def test_default_action_is_read_only_plan(monkeypatch, capsys):
    result = minimal_result()
    result['packet']['status'] = 'HOLD'
    result['cache_inventory']['totals'] = {}
    monkeypatch.setattr(packet, 'build_packet', lambda *args, **kwargs: result)
    monkeypatch.setattr(packet, 'write_packet', lambda *args, **kwargs: pytest.fail('Default plan wrote output'))
    assert packet.main([]) == 0
    assert json.loads(capsys.readouterr().out)['output'] is None


def test_plan_cannot_smuggle_an_output_path(tmp_path):
    with pytest.raises(ValueError, match='Only explicit prepare'):
        packet.main(['plan', '--output-dir', str(tmp_path/'unrequested')])
