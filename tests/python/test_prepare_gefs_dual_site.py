"""Offline expanded-domain, ancestry, complete-day partition and storage checks."""
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location('dual_site_preparation_tests', SCRIPTS/'prepare_gefs_dual_site.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)
import run_gefs_expanded_metadata as literal
import prepare_gefs_native_manifest as first_packet
import prepare_gefs_expanded_scope as scope_parser


def task(day, role, lead):
    issue = (date.fromisoformat(day)-timedelta(days=2)).isoformat()
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    return dict(source_key=key, url=m.BASE_URL+key, role=role, cycle_hour_utc=0,
                weather_issue_date=issue, lead_hours=lead, variables=['SOILW', 'APCP'],
                historical_targets=[day], future_origins=[])


def fields_for_days(n=651):
    fields = []
    for i in range(n):
        day = (date(2021, 1, 25)+timedelta(days=i)).isoformat()
        for role in ('control', 'provider_mean'):
            for lead in (54, 60, 66, 72):
                item = task(day, role, lead)
                for variable, start in [('SOILW', 20), ('APCP', 40)]:
                    selected = dict(start=start, end=start+19, short_name=variable)
                    fields.append(dict(field_id=m.field_id(item['url'], selected), url=item['url'],
                        task=item, target_date=day, range=selected,
                        parent=dict(size=100, etag='"g"', last_modified='Thu, 10 Feb 2022 04:10:35 GMT'),
                        ancestral_exact_GET_attempts=0))
    return fields


def manifest(n=651):
    fields = fields_for_days(n)
    return dict(kind='gefs_dual_site_manifest_v1', fields=fields, summary=m.validate_fields(fields))


def write(path, value):
    path.write_bytes(m.canonical(value))
    return m.identity(path)


def bound_parent_fixture(tmp_path):
    day = '2022-12-25'
    rows = []
    references = {}
    for role in ('control', 'provider_mean'):
        for lead in (54, 60, 66, 72):
            item = task(day, role, lead)
            marker = 'ENS=low-res ctl' if role == 'control' else 'ens mean'
            issue = item['weather_issue_date'].replace('-', '')+'00'
            raw = (f'1:0:d={issue}:HGT:surface:{lead} hour fcst:{marker}\n'
                   f'2:20:d={issue}:SOILW:0-0.1 m below ground:{lead} hour fcst:{marker}\n'
                   f'3:40:d={issue}:APCP:surface:{lead-6}-{lead} hour acc fcst:{marker}\n'
                   f'4:60:d={issue}:TMP:surface:{lead} hour fcst:{marker}\n').encode()
            stem = f'{role}_{lead}'
            index = tmp_path/(stem+'.idx')
            index.write_bytes(raw)
            parent = dict(size=80, etag='"generation"', last_modified='Thu, 10 Feb 2022 04:10:35 GMT')
            selected = literal.selected_ranges(item, raw, parent['size'])
            record = dict(kind='rolling_gefs_parent_metadata_inventory', task=item, native_cache_bytes=0,
                parent=parent, index_payload=m.identity(index), ranges=selected,
                selected_native_bytes=40, **m.FLAGS)
            references[item['source_key']] = write(tmp_path/(stem+'.json'), record)
            rows.append(dict(parent_key=item['source_key'], task=item,
                             native_exact_attempts=[], native_cache_candidate_refs=[]))
    return rows, references, [day]


def test_stable_identity_exactly_matches_existing_first_packet():
    for field in fields_for_days(1):
        assert m.field_id(field['url'], field['range']) == first_packet.field_id(field['url'], field['range'])


def test_expanded_late_calendar_not_first_packet_hardcoded(tmp_path):
    rows, references, days = bound_parent_fixture(tmp_path)
    fields = m.build_fields(rows, references, literal, Counter(), expected_days=days)
    assert len(fields) == 16
    assert {f['target_date'] for f in fields} == {'2022-12-25'}
    assert sum(f['range']['end']-f['range']['start']+1 for f in fields) == 320
    assert all(f['ancestral_exact_GET_attempts'] == 0 for f in fields)


def test_actual_producer_contract_has_no_top_level_key(tmp_path):
    rows, references, days = bound_parent_fixture(tmp_path)
    for ref in references.values():
        record = m.read(ref['path'])
        assert 'source_key' not in record
        assert m.parent_source_key(record) == record['task']['source_key']
    assert len(m.build_fields(rows, references, literal, Counter(), expected_days=days)) == 16


@pytest.mark.parametrize('change,category', [
    (lambda r:r.pop('task'), 'PARENT_TASK_SCHEMA'),
    (lambda r:r.update(task=[]), 'PARENT_TASK_SCHEMA'),
    (lambda r:r['task'].pop('source_key'), 'PARENT_SOURCE_KEY_REQUIRED'),
    (lambda r:r['task'].update(source_key=1), 'PARENT_SOURCE_KEY_REQUIRED'),
    (lambda r:r['task'].update(url='https://different.invalid/'), 'PARENT_SOURCE_URL_KEY'),
    (lambda r:r.update(source_key='different'), 'PARENT_SOURCE_KEY_ALIAS'),
])
def test_invalid_actual_parent_contract_refused(change, category):
    record = dict(task=task('2022-12-25', 'control', 54))
    change(record)
    with pytest.raises(m.Hold, match=category):
        m.parent_source_key(record)


def test_missing_field_is_not_whole_day():
    with pytest.raises(m.Hold, match='Incomplete daily'):
        m.validate_fields(fields_for_days(1)[:-1])


@pytest.mark.parametrize('alter', [
    lambda x:x.update(field_id='0'*64),
    lambda x:x.update(url=x['url'].replace('https:', 'http:')),
    lambda x:x['task'].update(cycle_hour_utc=False),
    lambda x:x['task'].update(lead_hours=55),
    lambda x:x['task'].update(weather_issue_date='2021-01-22'),
    lambda x:x['task'].update(source_key='different'),
    lambda x:x['task'].update(variables=['APCP']),
    lambda x:x['task'].update(future_origins=['2021-01-23']),
    lambda x:x.update(ancestral_exact_GET_attempts=1),
    lambda x:x.update(ancestral_exact_GET_attempts=False),
    lambda x:x['range'].update(start=True),
    lambda x:x['range'].update(short_name='TMP'),
])
def test_source_selector_or_spending_change_refused(alter):
    fields = deepcopy(fields_for_days(1))
    alter(fields[0])
    with pytest.raises((m.Hold, ValueError)):
        m.validate_fields(fields)


def test_duplicate_field_cannot_substitute_missing_selector():
    fields = fields_for_days(1)
    fields[-1] = deepcopy(fields[0])
    with pytest.raises(m.Hold, match='identity/domain'):
        m.validate_fields(fields)


def test_bound_parent_index_mutation_refused(tmp_path):
    rows, references, days = bound_parent_fixture(tmp_path)
    record = m.read(next(iter(references.values()))['path'])
    Path(record['index_payload']['path']).write_bytes(b'changed')
    with pytest.raises(m.Hold, match='identity changed'):
        m.build_fields(rows, references, literal, Counter(), expected_days=days)


def test_exact_native_ancestry_prevents_new_first_attempt(tmp_path):
    rows, references, days = bound_parent_fixture(tmp_path)
    record = m.read(next(iter(references.values()))['path'])
    selected = record['ranges'][0]
    counts = Counter({m.exact('GET', record['task']['url'], selected['start'], selected['end']):1})
    with pytest.raises(m.Hold, match='previously attempted'):
        m.build_fields(rows, references, literal, counts, expected_days=days)


def test_raw_quote_change_not_saved_range_accepted(tmp_path):
    rows, references, days = bound_parent_fixture(tmp_path)
    key = next(iter(references))
    value = m.read(references[key]['path'])
    value['selected_native_bytes'] += 1
    references[key] = write(Path(references[key]['path']), value)
    with pytest.raises(m.Hold, match='byte quote'):
        m.build_fields(rows, references, literal, Counter(), expected_days=days)


def test_full_partition_is_exact_complete_day_union():
    plan = m.partition_manifest(manifest(), remote_available=True)
    assert [p['name'] for p in plan['pilots']] == ['L1', 'H1', 'L2', 'H2', 'L4', 'H4', 'L8', 'H8', 'M4', 'M8']
    assert len(plan['pilots']) == 10 and sum(p['fields'] for p in plan['pilots']) == 640
    assert len({d for p in plan['pilots'] for d in p['days']}) == 40
    assert sum(p['fields'] for p in plan['production']) == 9776
    assert len(plan['production']) == 77
    assert plan['production'][-1]['fields'] == 48
    ids = [f for p in plan['pilots']+plan['production'] for f in p['field_ids']]
    assert len(ids) == len(set(ids)) == 10416
    assert plan['unassigned_field_ids'] == []
    assert m.partition_manifest(manifest(), remote_available=True) == plan


def test_mixed_packets_assign_whole_days_to_exactly_one_site():
    plan = m.partition_manifest(manifest(), remote_available=True)
    fields = {f['field_id']:f for f in manifest()['fields']}
    for packet in plan['pilots'][-2:]:
        assert len(packet['sites']['local']) == len(packet['sites']['hummingbird']) == 32
        local_days = {fields[fid]['target_date'] for fid in packet['sites']['local']}
        remote_days = {fields[fid]['target_date'] for fid in packet['sites']['hummingbird']}
        assert len(local_days) == len(remote_days) == 2
        assert not local_days & remote_days
        assert packet['combined_workers'] in (4, 8)


def test_remote_unavailable_packets_unassigned_without_silent_reallocation():
    plan = m.partition_manifest(manifest(), remote_available=False)
    disabled = [p for p in plan['pilots'] if not p['enabled']]
    assert [p['name'] for p in disabled] == ['H1', 'H2', 'H4', 'H8', 'M4', 'M8']
    assert len(plan['unassigned_field_ids']) == 384
    assert all(p['sites'] == dict(local=[], hummingbird=[]) for p in disabled)
    assert not set(plan['unassigned_field_ids']) & {f for p in plan['production'] for f in p['field_ids']}
    assert all(p['site'] == 'unassigned' for p in plan['production'])


@pytest.mark.parametrize('available', [1, None, 'yes'])
def test_remote_availability_is_typed(available):
    with pytest.raises(m.Hold):
        m.partition_manifest(manifest(40), remote_available=available)


def test_less_than_40_complete_days_cannot_claim_pilot_plan():
    with pytest.raises(m.Hold, match='pilot domain'):
        m.partition_manifest(manifest(39), remote_available=True)


def test_prospective_resource_exact_boundary_counts_incoming_and_fixed_reservations():
    required = 70*m.GIB+320*m.MIB+150*m.MIB+80*m.MIB
    old = dict(logical_bytes=3*m.GIB, allocated_bytes=4*m.GIB)
    result = m.prospective_resources(old, 100*m.MIB, 150*m.MIB, required,
        remote_incoming_logical=50*m.MIB, remote_incoming_allocated=80*m.MIB)
    assert result['headroom_bytes'] == 0
    assert result['free_required'] == required
    assert result['prospective_candidate_logical_bytes'] == 3*m.GIB+150*m.MIB
    assert result['campaign_credit_bytes'] == result['actual_old_bytes_removed'] == 0
    assert result['native_acquisition_authorized'] is False
    with pytest.raises(m.Hold, match='free-space'):
        m.prospective_resources(old, 100*m.MIB, 150*m.MIB, required-1,
            remote_incoming_logical=50*m.MIB, remote_incoming_allocated=80*m.MIB)


def test_duplicate_incoming_and_final_retention_can_exceed_joint_logical_cap():
    with pytest.raises(m.Hold, match='logical ceiling'):
        m.prospective_resources(dict(logical_bytes=3*m.GIB, allocated_bytes=3*m.GIB),
            600*m.MIB, 650*m.MIB, 100*m.GIB, remote_incoming_logical=600*m.MIB,
            remote_incoming_allocated=650*m.MIB)


@pytest.mark.parametrize('kwargs', [dict(floor=29*m.GIB), dict(campaign=39*m.GIB),
    dict(scratch=319*m.MIB), dict(logical_cap=5*m.GIB), dict(logical_cap=3*m.GIB),
    dict(remote_incoming_logical=True), dict(remote_incoming_allocated=-1)])
def test_no_silent_cap_reset_or_negative_credit(kwargs):
    with pytest.raises(m.Hold):
        m.prospective_resources(dict(logical_bytes=0, allocated_bytes=0), 0, 0, 100*m.GIB, **kwargs)


def test_explicit_future_joint_ceiling_keeps_old_closed_cap():
    reason = 'New disjoint local native and incoming storage admitted prospectively.'
    result = m.prospective_resources(dict(logical_bytes=3*m.GIB, allocated_bytes=3*m.GIB),
        1500*m.MIB, 1600*m.MIB, 100*m.GIB, logical_cap=5*m.GIB,
        prospective_joint_cap_reason=reason)
    assert result['candidate_logical_cap_bytes'] == 5*m.GIB
    assert result['preserved_closed_old_logical_cap_bytes'] == 4*m.GIB
    assert result['old_allowances_reset'] is False
    assert result['prospective_joint_cap_reason'] == reason


@pytest.mark.parametrize('raw', [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":-Infinity}',
    b'{"a":1e309}', b'{"a":[-1e999]}'])
def test_strict_json_refuses_ambiguous_or_nonfinite_evidence(raw):
    with pytest.raises(m.Hold):
        m.strict(raw)


def test_bounded_regular_nonsymlink_and_hardlink_evidence(tmp_path):
    path = tmp_path/'one.json'
    path.write_text('{}')
    link = tmp_path/'link.json'
    link.symlink_to(path)
    with pytest.raises(m.Hold):
        m.identity(link)
    with pytest.raises(m.Hold):
        m.identity(path, maximum=1)
    hard = tmp_path/'hard.json'
    os.link(path, hard)
    with pytest.raises(m.Hold):
        m.identity(path)


def test_bound_reference_changed_and_boolean_size_refused(tmp_path):
    path = tmp_path/'record'
    path.write_bytes(b'{}')
    reference = m.identity(path)
    path.write_bytes(b'{ }')
    with pytest.raises(m.Hold, match='identity changed'):
        m.checked(reference)
    reference['bytes'] = True
    with pytest.raises(m.Hold, match='typed evidence'):
        m.checked(reference)


def test_missing_closed_acceptance_cannot_start_manifest(tmp_path):
    with pytest.raises(FileNotFoundError):
        m.build_manifest(tmp_path)


def test_live_owned_process_cannot_be_relabelled_closed():
    values = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    with pytest.raises(m.Hold, match='remains alive'):
        m.closed_process(dict(pid=os.getpid(), start_ticks=int(values[19])))


def test_prior_pid_reuse_does_not_target_current_process():
    values = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    assert m.closed_process(dict(pid=os.getpid(), start_ticks=int(values[19])-1)) is True


def test_ledger_even_ignored_events_must_be_strict_and_complete(tmp_path):
    path = tmp_path/'requests.jsonl'
    path.write_bytes(b'{"event":"ignored","x":1,"x":2}\n')
    with pytest.raises(m.Hold, match='Duplicate'):
        m._ledger(m.identity(path), {})
    path.write_bytes(b'{"event":"ignored"}')
    with pytest.raises(m.Hold, match='Truncated'):
        m._ledger(m.identity(path), {})


def test_partition_summary_cannot_be_substituted():
    value = manifest(40)
    value['summary']['selected_native_body_bytes'] += 1
    with pytest.raises(m.Hold, match='pilot domain'):
        m.partition_manifest(value, remote_available=True)


def ancestry_fixture(tmp_path, monkeypatch, *, replacement=None):
    """Keep a large independent lifetime prefix while replaying new ledgers."""
    old = Counter({m.exact('HEAD', f'https://archive.invalid/old/{i}'):1 for i in range(214829)})
    old[next(iter(old))] += 2103
    initial = dict(attempts=216932, distinct_keys=214829, counts_sha256=m.counts_digest(old))
    source = tmp_path/'ancestor.py'
    source.write_text('# Bound parser fixture; no network or imported code.\n')
    source_ref = m.identity(source)
    native_ref = write(tmp_path/'native.json', dict(native_ancestry_replay_source=source_ref))
    scope = dict(current_native_manifest=native_ref, source=source_ref,
        original_ancestry_ledgers=[], metadata_ledger_refs=[], current_native_ledgers=[],
        full_replayed_ancestry=initial)
    empty = tmp_path/'supplement.jsonl'
    empty.write_bytes(b'')
    scope['supplemental_future_ledger'] = m.identity(empty)

    def ledger(path, offset, n):
        events = []
        for i in range(n):
            url = f'https://archive.invalid/new/{offset+i}.idx'
            if replacement is not None and offset == 5727 and i == 0:
                url = replacement
            events.extend([
                dict(event='metadata_request', request_id=str(i+1), method='GET', url=url),
                dict(event='metadata_response', request_id=str(i+1), status=200),
                dict(event='metadata_settled', request_id=str(i+1)),
            ])
        path.write_bytes(b''.join(m.canonical(event) for event in events))
        return m.identity(path)

    previous = ledger(tmp_path/'previous.jsonl', 0, 5727)
    successor = ledger(tmp_path/'successor.jsonl', 5727, 4689)
    partial = tmp_path/'partial.jsonl'
    partial.write_bytes(b'')
    handoff = dict(predecessor_ancestry_reproduced=initial,
        accepted_chunk_evidence=[dict(ledger=previous)], partial_ledger=m.identity(partial))
    ancestor = SimpleNamespace(ancestry_counts=lambda _:old.copy(), request_events=lambda _:Counter())
    monkeypatch.setattr(m, 'module', lambda _ref, name:ancestor if name.endswith('ancestry') else scope_parser)
    return scope, handoff, [dict(ledger=successor)], old


def test_lifetime_ancestry_is_extended_not_replaced_by_closed_metadata(tmp_path, monkeypatch):
    scope, handoff, receipts, old = ancestry_fixture(tmp_path, monkeypatch)
    evidence = {}
    counts, report = m.replay_ancestry(scope, handoff, receipts, evidence)
    assert report['attempts'] == 227348 and report['distinct_keys'] == 225245
    assert all(counts[key] == value for key, value in old.items())
    assert counts[m.exact('GET', 'https://archive.invalid/new/5727.idx')] == 1
    assert receipts[0]['ledger']['path'] in evidence


@pytest.mark.parametrize('replacement', [
    'https://archive.invalid/new/0.idx',  # Already acquired in the old metadata prefix.
    'https://archive.invalid/parent.grib2',  # A native GET cannot masquerade as metadata.
])
def test_later_metadata_cannot_duplicate_or_hide_native_request(tmp_path, monkeypatch, replacement):
    scope, handoff, receipts, _ = ancestry_fixture(tmp_path, monkeypatch, replacement=replacement)
    with pytest.raises(m.Hold, match='duplicated ancestry or contains native'):
        m.replay_ancestry(scope, handoff, receipts, {})
