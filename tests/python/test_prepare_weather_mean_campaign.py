"""Offline calendar, inherited-ledger, cache-evidence and resource boundaries."""
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_weather_mean_campaign as m


INDEX = (b'1:0:d=2021012200:SOILW:0-0.1 m below ground:54 hour fcst:ENS=mean\n'
         b'2:10:d=2021012200:APCP:surface:48-54 hour acc fcst:ENS=mean\n'
         b'3:20:d=2021012200:TMP:2 m above ground:54 hour fcst:ENS=mean\n')
STAMP = 'Fri, 22 Jan 2021 04:00:00 GMT'


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value)+'\n')
    return m.identity(path)


def events(key, amount=7):
    return [dict(event='request', request_id=key, reserved_bytes=20),
        dict(event='body_charge', request_id=key, read_bytes=amount),
        dict(event='request_complete', request_id=key)]


def stream(rows):
    return b''.join((json.dumps(row)+'\n').encode() for row in rows)


def closed(tmp_path, name, raw):
    ledger = tmp_path/(name+'.jsonl'); ledger.write_bytes(raw)
    receipt = tmp_path/(name+'.json')
    write_json(receipt, {'status': 'complete', 'ledger': m.identity(ledger)})
    return receipt


def fixture(tmp_path):
    task = m.source_task('2021-01-22', 'provider_mean', 54)
    parent = {'size': 30, 'etag': '"parent"', 'last_modified': '2021-01-22T04:00:00Z'}
    index = {'size': len(INDEX), 'etag': '"index"', 'last_modified': '2021-01-22T04:00:00Z'}
    metadata = {task['source_key']: parent, task['source_key']+'.idx': index}
    root = {'name': 'fixture', 'layout': 'flat', 'root': str(tmp_path)}
    return task, parent, index, metadata, root


def cache(root, url, expected, raw, start=None, end=None):
    payload = Path(root)/'payloads'/hashlib.sha256(raw).hexdigest()
    payload.parent.mkdir(parents=True, exist_ok=True); payload.write_bytes(raw)
    headers = {'etag': expected['etag'], 'last_modified': STAMP}
    if start is not None:
        headers['content_range'] = f'bytes {start}-{end}/{expected["size"]}'
    receipt = m.recovery.response_receipt(root, url, start, end)
    write_json(receipt, {'request': {'url': url, 'byte_start': start, 'byte_end': end},
        'archive_object': expected, 'headers': headers, 'payload': m.identity(payload)})
    return receipt, payload


def test_exact_calendar_union_roles_and_historical_timing():
    value = m.tasks_and_waves(); counts = value['counts']
    assert counts == dict(future_origins=51, historical_days=821, future_parent_index_tasks=11424,
        historical_parent_index_tasks=6568, overlapping_parent_index_tasks=400,
        unique_parent_index_tasks=17592, unique_native_fields=35184,
        one_pass_index_and_native_GETs_before_cache=52776,
        two_attempt_index_and_native_ceiling_before_cache=105552)
    tasks = value['tasks']; assert len({x['url'] for x in tasks}) == len(tasks)
    first = [x for x in tasks if '2020-09-26' in x['historical_targets']]
    assert len(first) == 8
    assert {x['weather_issue_date'] for x in first} == {'2020-09-24'}
    assert {x['lead_hours'] for x in first} == {54, 60, 66, 72}
    assert {x['role'] for x in first} == {'provider_mean', 'control'}
    assert all(x['variables'] == ['SOILW', 'APCP'] for x in tasks)
    assert sum(bool(x['future_origins']) and bool(x['historical_targets']) for x in tasks) == 400
    assert all(not x['historical_targets'] for x in tasks if x['weather_issue_date'] == '2022-12-24')


def test_finite_waves_preserve_every_consumer_once():
    value = m.tasks_and_waves(); waves = value['waves']
    future = [origin for wave in waves if wave['consumer'] == 'future' for origin in wave['origins']]
    history = [target for wave in waves if wave['consumer'] == 'rolling_history' for target in wave['targets']]
    assert sorted(future) == list(m.storage.handoff.gate.ORIGINS)
    assert len(history) == len(set(history)) == 821
    assert len([x for x in waves if x['consumer'] == 'rolling_history']) == 28
    assert all(x['index_only_before_native_cost_gate'] for x in waves)


def test_copied_ledger_prefix_counted_once_across_paths_and_closed_descendants(tmp_path):
    base = stream(events('ancestor', 7)); left = base+stream(events('left', 11))
    right = base+stream(events('right', 13))
    refs = [closed(tmp_path, 'base', base), closed(tmp_path, 'left', left), closed(tmp_path, 'right', right)]
    value = m.closed_spending(refs)
    assert value['unique_spend'] == dict(attempts=3, observed_bytes=31, uncertain_bytes=0, charged_bytes=31)
    assert sum(x['exact_closed_prefix_bytes_already_counted'] for x in value['ledger_ancestry']) == 2*len(base)


def test_receipt_binds_closed_prefix_while_same_ledger_later_appends(tmp_path):
    ref = closed(tmp_path, 'base', stream(events('a', 7)))
    with (tmp_path/'base.jsonl').open('ab') as out:
        out.write(stream(events('b', 9)))
    assert m.closed_spending([ref])['unique_spend']['charged_bytes'] == 7
    raw = (tmp_path/'base.jsonl').read_bytes()
    (tmp_path/'base.jsonl').write_bytes(b'X'+raw[1:])
    with pytest.raises(ValueError, match='identity_changed'):
        m.closed_spending([ref])


def test_pending_or_excess_charge_cannot_be_a_closed_ancestor(tmp_path):
    pending = stream(events('a')[:1])
    with pytest.raises(ValueError, match='pending_requests'):
        m.closed_spending([closed(tmp_path, 'pending', pending)])
    with pytest.raises(ValueError, match='unbound_ledger_charge'):
        m.ledger_counts(stream([dict(event='body_charge', request_id='bad', read_bytes=3)]))


def test_uncertain_attempt_charges_are_retained(tmp_path):
    raw = stream([dict(event='request', request_id='interrupted', reserved_bytes=131072),
        dict(event='body_charge', request_id='interrupted', read_bytes=72),
        dict(event='interrupted_request_bound_charge', request_id='interrupted', charged_bytes=131000)])
    assert m.closed_spending([closed(tmp_path, 'failed', raw)])['unique_spend'] == dict(
        attempts=1, observed_bytes=72, uncertain_bytes=131000, charged_bytes=131072)


def test_cache_location_does_not_assign_historical_study_origin(tmp_path):
    task = m.source_task('2020-09-24', 'control', 54)
    assert m.cache_directory(dict(root=str(tmp_path), layout='origin_directories'), task) == tmp_path/'origin=2020-09-25'
    assert task['future_origins'] == [] and task['historical_targets'] == []
    assert m.cache_directory(dict(root=str(tmp_path), layout='url_sha256'), task).name == hashlib.sha256(task['url'].encode()).hexdigest()


def test_verified_index_and_native_cache_are_reused_without_socket(tmp_path, monkeypatch):
    def refused(*args, **kwargs): raise AssertionError('No network permitted')
    monkeypatch.setattr(socket, 'create_connection', refused)
    task, parent, index, metadata, root = fixture(tmp_path)
    cache(tmp_path, task['url']+'.idx', index, INDEX)
    cache(tmp_path, task['url'], parent, b'A'*10, 0, 9)
    cache(tmp_path, task['url'], parent, b'B'*10, 10, 19)
    value = m.cache_coverage([task], metadata, [root])
    assert value['totals']['verified_index_tasks'] == 1
    assert value['totals']['selected_native_bytes_for_verified_indexes'] == 20
    assert value['totals']['verified_native_cache_fields'] == 2
    assert value['totals']['verified_native_cache_bytes'] == 20
    assert value['all_native_costs_known'] is True
    assert value['tasks'][0]['native_scientific_qualification_claimed'] is False


def test_corrupt_native_cache_does_not_double_count_valid_index(tmp_path):
    task, parent, index, metadata, root = fixture(tmp_path/'bad')
    cache(Path(root['root']), task['url']+'.idx', index, INDEX)
    _, payload = cache(Path(root['root']), task['url'], parent, b'A'*10, 0, 9)
    payload.write_bytes(b'changed')
    other = {**root, 'name': 'good', 'root': str(tmp_path/'good')}
    cache(Path(other['root']), task['url']+'.idx', index, INDEX)
    cache(Path(other['root']), task['url'], parent, b'B'*10, 0, 9)
    value = m.cache_coverage([task], metadata, [root, other])
    assert value['totals']['verified_index_tasks'] == 1
    assert value['totals']['selected_native_bytes_for_verified_indexes'] == 20
    assert value['totals']['verified_native_cache_fields'] == 1
    assert value['tasks'][0]['errors'][0]['cache'] == 'fixture'


@pytest.mark.parametrize('damage', ['wrong_request', 'wrong_object', 'wrong_headers', 'wrong_issue', 'oversized_parent'])
def test_changed_evidence_is_never_verified(tmp_path, damage):
    task, parent, index, metadata, root = fixture(tmp_path)
    raw = INDEX.replace(b'2021012200', b'2021012300') if damage == 'wrong_issue' else INDEX
    index = {**index, 'size': len(raw)}; metadata[task['source_key']+'.idx'] = index
    ref, _ = cache(tmp_path, task['url']+'.idx', index, raw)
    record = json.loads(ref.read_text())
    if damage == 'wrong_request': record['request']['url'] += 'other'
    elif damage == 'wrong_object': record['archive_object']['etag'] = '"changed"'
    elif damage == 'wrong_headers': record['headers']['etag'] = '"changed"'
    elif damage == 'oversized_parent': metadata[task['source_key']] = {**parent, 'size': 15}
    write_json(ref, record)
    value = m.cache_coverage([task], metadata, [root])
    assert value['totals'].get('verified_index_tasks', 0) == 0
    assert value['all_native_costs_known'] is False
    assert value['tasks'][0]['errors']


def test_uninventoried_history_costs_remain_unknown(tmp_path):
    task, _, _, metadata, root = fixture(tmp_path)
    del metadata[task['source_key']+'.idx']
    value = m.cache_coverage([task], metadata, [root])
    assert value['totals']['parent_and_index_metadata_unknown'] == 1
    assert value['tasks'][0]['metadata_available'] is False
    assert value['native_cost_for_unverified_indexes'] is None
    assert value['all_native_costs_known'] is False


def test_conservative_storage_cap_boundary_is_not_cost_or_authorization():
    cfg = {'resource_limits': {'retained_bytes': 40*m.GIB, 'minimum_free_bytes': 30*m.GIB,
        'source_body_bytes': 40_000_000_000}}
    cost = dict(remaining_body_bytes_low=18_900_000_000, remaining_body_bytes_high=27_530_000_000,
        remaining_body_bytes_median=23_000_000_000, not_an_authorized_acquisition_budget=True)
    target = 70*m.GIB+4*m.GIB+256*1024**2+64*1024**2
    value = m.resource_proposal(cfg, cost, target, 13_330_662)
    assert value['fits_at_dated_snapshot'] is True
    assert value['remaining_after_proposed_conservative_allocation_bytes'] == 0
    assert m.resource_proposal(cfg, cost, target-1, 13_330_662)['fits_at_dated_snapshot'] is False
    assert value['ready_to_launch'] is False and value['proposal_is_not_a_cost_estimate_or_authorization']
    assert value['index_failed_read_bound_bytes_per_attempt'] == 131072
    assert value['proposal']['cumulative_candidate_body_bytes'] == 8*m.GIB
