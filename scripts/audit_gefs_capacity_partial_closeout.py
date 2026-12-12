#!/usr/bin/env python3
"""Read-only, finite diagnosis of the closed fourth GEFS metadata batch.

Replays the named closed ledger and retained index texts, not native GRIBs or
the historical ancestry ledger. A successful diagnosis grants no acceptance,
retry, storage admission or acquisition authority. Old HOLDs stay unchanged.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import urlparse

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CONTROL = BASE / 'gefs_service_retry_20261211_r01/monitor/metadata_capacity_r01'
GUARD = BASE / 'gefs_supervision_continuity_20261211_r01'
OUTPUT = BASE / ('common_input_release_20261209_r01/qualification_implementation_r01/'
                 'rolling_gefs_metadata/run=metadata_capacity_r01_batch04')
REVIEW = datetime(2026, 12, 12, 20, tzinfo=timezone.utc)
FAILURE_SHA = '77f5edacb81a436840df51acf92a485750d93c68e9cad0644311603eda940d0e'
LEDGER_SHA = 'd7092f4bb4016493292aad2e15438ff33fe45b571c8b6dbc620ab0974039dc57'
PLAN_SHA = 'c4c4fee58d01a4dba9a103bb0ea16f6ee638bc44e16dc6780fa334090a244e19'
AUTHORITY_SHA = '558ed21022b1223eebe5cc0bb10ae0801edada0be10ad16ecb2d1222f83863c2'
GUARD_SOURCE_SHA = 'bf1e502ea8e00b80ed896647ad3aad83f175f5c862e2ff9dcff3139f1674a780'
HTTP_ROOT = 'https://noaa-gefs-pds.s3.amazonaws.com/'
FLAGS = dict(new_HTTP_requests=0, native_GRIB_GETs=0, model_fits_started=0,
             source_adopted=False, scientific_source_eligibility_adopted=False,
             acceptance_certificate_issued=False, acquisition_authorized=False,
             input_release_promoted=False, fitting_authorized=False,
             original_receipts_changed=False, original_ledger_changed=False,
             runtime_files_written=0, old_allowances_reset=False)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       allow_nan=False) + '\n').encode()


def strict_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'Nonfinite JSON value'))


class Reader:
    """Only explicit bounded regular files; no enumeration or cache discovery."""
    def __init__(self, total_cap=16 * 1024**2):
        self.total_cap = total_cap
        self.content_bytes = 0
        self.references = {}

    def read(self, path, cap=8 * 1024**2, reference=None):
        path = Path(path)
        need(path.is_absolute() and '..' not in path.parts and path.resolve() == path,
             'Canonical explicitly named path required')
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size <= cap <= 8 * 1024**2,
             'Bounded unaliased regular input required')
        need(self.content_bytes + before.st_size <= self.total_cap,
             'Total input-read ceiling exceeded')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        try:
            need(stamp(before) == stamp(os.fstat(fd)), 'Input replaced before read')
            raw = os.read(fd, cap + 1)
            need(len(raw) == before.st_size and stamp(before) == stamp(os.fstat(fd))
                 == stamp(path.lstat()), 'Input changed during bounded read')
        finally:
            os.close(fd)
        self.content_bytes += len(raw)
        actual = dict(path=str(path), bytes=len(raw), sha256=sha(raw))
        need(reference is None or actual == reference, 'Bound input identity differs')
        need(str(path) not in self.references or self.references[str(path)] == actual,
             'Input identity changed between reads')
        self.references[str(path)] = actual
        return raw, actual

    def bound_json(self, reference, cap=8 * 1024**2):
        return strict_json(self.read(reference['path'], cap, reference)[0])

    def json(self, path, cap=128 * 1024):
        raw, reference = self.read(path, cap)
        return strict_json(raw), reference

    def recheck_consumed(self):
        references = list(self.references.values())
        for reference in references:
            self.read(reference['path'], reference=reference)
        return len(references)


def query_domain(rows):
    result = []
    for row in rows:
        if row['parent'] is None:
            result.append(('HEAD', row['task']['url']))
        if row['index_payload'] is None:
            result.append(('GET', row['task']['url'] + '.idx'))
    return result


def replay_ledger(raw, expected, review=REVIEW):
    """All five event kinds are independently summed in their original order."""
    need(raw.endswith(b'\n'), 'Truncated metadata ledger')
    pending, requests, responses, order, settled = {}, {}, {}, [], set()
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    events = Counter()
    for line in raw.splitlines():
        need(0 < len(line) <= 256 * 1024, 'Oversized metadata event')
        event = strict_json(line)
        key, kind = event['request_id'], event['event']
        need(type(key) is str, 'String request ID required')
        events[kind] += 1
        if kind == 'metadata_request':
            need(key not in requests and key == str(len(requests) + 1),
                 'Repeated or nonsequential request ID')
            method, url = event['method'], event['url']
            parsed = urlparse(url)
            need(method in ('HEAD', 'GET') and parsed.scheme == 'https'
                 and parsed.netloc == 'noaa-gefs-pds.s3.amazonaws.com'
                 and not parsed.query and not parsed.fragment
                 and parsed.path.endswith('.idx') == (method == 'GET'),
                 'Only exact HEAD/index GET requests are permitted')
            need(type(event['body_reservation']) is int
                 and type(event['header_reservation']) is int
                 and event['body_reservation'] == (131072 if method == 'GET' else 0)
                 and event['header_reservation'] == 16384, 'Request ceiling changed')
            when = datetime.fromisoformat(event['at_utc'])
            need(when.utcoffset() is not None and when.utcoffset().total_seconds() == 0
                 and when < review, 'Request outside original information clock')
            requests[key] = event
            pending[key] = dict(body=0, header=0)
            order.append((method, url))
            costs['attempts'] += 1
        elif kind in ('metadata_header_charge', 'metadata_body_charge'):
            need(key in pending, 'Charge outside an open request')
            part = 'header' if kind == 'metadata_header_charge' else 'body'
            observed, uncertain = event['observed_bytes'], event['uncertain_bytes']
            need(type(observed) is int and type(uncertain) is int
                 and min(observed, uncertain) >= 0 and observed + uncertain > 0,
                 'Invalid metadata charge')
            pending[key][part] += observed + uncertain
            need(pending[key][part] <= (16384 if part == 'header'
                 else requests[key]['body_reservation']), 'Charge exceeds reserved exposure')
            costs[part] += observed + uncertain
            costs['uncertain_' + part] += uncertain
        elif kind == 'metadata_response':
            need(key in pending and key not in responses and type(event['status']) is int
                 and event['status'] == 200, 'Missing, repeated or unsuccessful response')
            responses[key] = event
        else:
            need(kind == 'metadata_settled' and key in pending and key in responses,
                 'Unknown or unbound settlement')
            pending.pop(key)
            settled.add(key)
    need(not pending and len(settled) == len(requests) == len(responses),
         'Closed ledger contains unsettled requests')
    need(order == expected[:len(order)] and len(set(order)) == len(order),
         'Requests repeat or differ from the registered first-pass prefix')
    return dict(costs=costs, events=dict(events), requests=requests,
                responses=responses, order=order)


def independent_ranges(task, raw, parent):
    """Read exact native index text without importing the producer/selector."""
    need(type(raw) is bytes and 0 < len(raw) <= 131072, 'Bounded index bytes required')
    issue, role, lead = task['weather_issue_date'], task['role'], task['lead_hours']
    need(date.fromisoformat(issue).isoformat() == issue and role in ('provider_mean', 'control')
         and type(lead) is int and lead in range(54, 721, 6)
         and type(task['cycle_hour_utc']) is int and task['cycle_hour_utc'] == 0
         and task['variables'] == ['SOILW', 'APCP'],
         'Exact issue, cycle, role, lead and variables required')
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = ('gefs.' + issue.replace('-', '') + '/00/atmos/pgrb2ap5/' + stem
           + '.t00z.pgrb2a.0p50.f' + str(lead).zfill(3))
    need(task['source_key'] == key and task['url'] == HTTP_ROOT + key,
         'Parent URL does not match the exact scientific task')
    allowed = {'ens mean', 'ENS=ens mean'} if role == 'provider_mean' else {'ENS=low-res ctl'}
    entries = []
    for line in raw.decode('utf8', errors='strict').splitlines():
        fields = line.split(':')
        need(len(fields) == 7 and fields[2] == 'd=' + issue.replace('-', '') + '00'
             and fields[-1] in allowed, 'Index initialization or ensemble role differs')
        entries.append((int(fields[0]), int(fields[1]), fields, line))
    need(entries and entries[0][1] == 0 and entries[-1][1] < parent['size']
         and all(entries[i][0] < entries[i + 1][0] and entries[i][1] < entries[i + 1][1]
                 for i in range(len(entries) - 1)), 'Index positions are ambiguous or out of bounds')
    selected = []
    for index, (_, offset, fields, line) in enumerate(entries):
        if (fields[3], fields[4]) not in (('SOILW', '0-0.1 m below ground'), ('APCP', 'surface')):
            continue
        description = (str(lead) + ' hour fcst' if fields[3] == 'SOILW'
                       else str(lead - 6) + '-' + str(lead) + ' hour acc fcst')
        if fields[5] != description:
            continue
        end = entries[index + 1][1] - 1 if index + 1 < len(entries) else parent['size'] - 1
        need(0 <= offset <= end < parent['size'] and end - offset + 1 <= 2 * 1024**2,
             'Selected field range exceeds finite parent/message bounds')
        selected.append(dict(description=fields[5], end=end, level=fields[4], offset=offset,
                             raw=line, short_name=fields[3], start=offset))
    need(len(selected) == 2 and {r['short_name'] for r in selected} == {'SOILW', 'APCP'},
         'Exactly one soil and one precipitation field required')
    return selected


def closed_process(pid, start_ticks):
    path = Path('/proc') / str(pid) / 'stat'
    if not path.exists():
        return dict(pid=pid, start_ticks=start_ticks, currently_present=False, same_identity_live=False)
    with path.open('rb') as stream:
        raw = stream.read(8193)
    need(len(raw) <= 8192, 'Oversized fixed process identity')
    fields = raw[raw.rfind(b')') + 2:].split()
    same = int(fields[19]) == start_ticks
    live = same and fields[0] not in (b'Z', b'X')
    need(not live, 'An exact producer/observer is still live')
    return dict(pid=pid, start_ticks=start_ticks, currently_present=True,
                same_identity_live=False, same_start_ticks=same, state=fields[0].decode())


def build():
    reader = Reader()
    plan, plan_ref = reader.json(CONTROL / 'plan.json')
    authority, authority_ref = reader.json(CONTROL / 'production.authority.json')
    need(plan_ref['sha256'] == PLAN_SHA and authority_ref['sha256'] == AUTHORITY_SHA
         and authority['plan'] == plan_ref and authority['source'] == plan['source']
         and authority['review_utc'] == REVIEW.isoformat()
         and authority['expires_utc'] == '2026-12-12T21:00:00+00:00',
         'Frozen original plan/authority differs')
    predicate_sources = [plan['sources']['resources'], plan['sources']['inventory']]
    for reference in predicate_sources:
        reader.read(reference['path'], 128 * 1024, reference)
    handoff = reader.bound_json(plan['handoff'])
    manifest = reader.bound_json(handoff['predecessor_manifest'])
    need(len(manifest['remaining_rows']) == 951, 'Original finite predecessor manifest differs')
    remaining = [manifest['remaining_rows'][i] for i in handoff['remaining']['remaining_row_indices']]
    need(len(remaining) == 823 and len({r['task']['source_key'] for r in remaining}) == 823,
         'Exact disjoint residual parent inventory required')
    batches = [[remaining[i] for i in indices] for indices in plan['batch_row_indices']]
    need([len(b) for b in batches] == [128] * 6 + [55]
         and [len(query_domain(b)) for b in batches] == [252] + [256] * 5 + [110],
         'Original seven batch/request scopes differ')
    all_queries = [q for batch in batches for q in query_domain(batch)]
    need(len(all_queries) == len(set(all_queries)) == 1642, 'Repeated planned first-pass query')
    batch = batches[3]
    expected = query_domain(batch)
    failure, failure_ref = reader.json(OUTPUT / 'receipt.json')
    need(failure_ref['bytes'] == 32201 and failure_ref['sha256'] == FAILURE_SHA
         and failure['status'] == 'HOLD' and failure['batch_number'] == 4
         and failure['error'] == dict(type='ValueError', message='Prospective metadata free-space reserve does not fit')
         and failure['authority'] == authority_ref and failure['candidate_plan'] == plan_ref,
         'Exact closed HOLD receipt required')
    ledger_raw, ledger_ref = reader.read(failure['ledger']['path'], 512 * 1024, failure['ledger'])
    need(ledger_ref['bytes'] == 325930 and ledger_ref['sha256'] == LEDGER_SHA,
         'Exact closed ledger identity required')
    replay = replay_ledger(ledger_raw, expected)
    costs = replay['costs']
    need(costs == dict(attempts=123, body=335753, header=49086, uncertain_body=0, uncertain_header=0)
         and failure['new_attempts'] == costs['attempts'] and failure['body_bytes'] == costs['body']
         and failure['header_bytes'] == costs['header'] and failure['uncertain_body_bytes']
         == failure['uncertain_header_bytes'] == 0, 'Actual recorded costs differ')
    prior_closures, processes = [], []
    previous = handoff['total_verified_parents']
    need(previous == plan['original_verified_parents'] == 137, 'Inherited accepted parent count differs')
    for number, cumulative in ((1, 506), (2, 762), (3, 1018)):
        closed, closed_ref = reader.json(CONTROL / ('batch%02d.closed.json' % number))
        value = reader.bound_json(closed['receipt'])
        need(closed['source'] == plan['source'] and closed['authority'] == authority_ref
             and closed['batch_number'] == number and closed['verified_parents'] == 128
             and closed['uncertainty_bytes'] == 0 and closed['cumulative_metadata_attempts'] == cumulative
             and value['status'] == 'phase_complete' and value['error'] is None
             and value['authority'] == authority_ref and value['producing_source'] == plan['source']
             and len(value['parent_results']) == 128 and value['new_attempts'] == closed['new_requests']
             and value['cumulative_metadata_attempts'] == cumulative,
             'Prior accepted count lacks bound successful closure evidence')
        previous += closed['verified_parents']
        prior_closures.append(dict(batch_number=number, closed=closed_ref, receipt=closed['receipt'],
                                   verified_parents=128, new_requests=closed['new_requests']))
        processes.append(closed_process(closed['launch']['pid'], closed['launch']['start_ticks']))
    need(previous == 521 and failure['previous_complete_parents'] == 521
         and failure['cumulative_metadata_attempts'] == 1141
         and failure['cumulative_metadata_body_bytes'] == 3115427
         and failure['cumulative_metadata_header_bytes'] == 455886,
         'Spent ancestry or prior accepted count changed')
    need(len(failure['parent_results']) == 61 and set(failure['parent_results'])
         == {row['task']['source_key'] for row in batch[:61]}, 'Completed parent prefix differs')
    index_bytes, record_bytes, selected_bytes = 0, 0, 0
    roles, completed = Counter(), []
    for index, row in enumerate(batch[:61]):
        task, key = row['task'], row['task']['source_key']
        reference = failure['parent_results'][key]
        value = reader.bound_json(reference, 16384)
        record_bytes += reference['bytes']
        need(value['source_key'] == key and value['task'] == task
             and value['request_ledger_path'] == str(OUTPUT / 'requests.jsonl')
             and type(value['native_cache_bytes']) is int and value['native_cache_bytes'] == 0,
             'Retained parent task/custody differs')
        for flag in ('source_adopted', 'input_release_promoted', 'fitting_authorized', 'controller_mutated',
                     'historical_publication_proven', 'source_editions_qualified', 'future_allowances_transferred'):
            need(value[flag] is False, 'Metadata record claims scientific promotion')
        need(type(value['native_GRIB_GETs']) is int and value['native_GRIB_GETs'] == 0
             and type(value['model_fits_started']) is int and value['model_fits_started'] == 0,
             'Metadata record claims native retrieval or fitting')
        head, get = str(index * 2 + 1), str(index * 2 + 2)
        for field, rid, method, url in [('parent_retrieval', head, 'HEAD', task['url']),
                                      ('index_retrieval', get, 'GET', task['url'] + '.idx')]:
            retrieval = value[field]
            need(retrieval['request_id'] == rid and retrieval['kind']
                 == ('current_HEAD' if method == 'HEAD' else 'current_index_GET')
                 and retrieval['response_headers'] == replay['responses'][rid]['headers']
                 and (replay['requests'][rid]['method'], replay['requests'][rid]['url']) == (method, url),
                 'Request-ID/method/URL/header provenance differs')
        head_headers, get_headers = replay['responses'][head]['headers'], replay['responses'][get]['headers']
        need(value['parent'] == dict(etag=head_headers['ETag'], last_modified=head_headers['Last-Modified'],
                                     size=int(head_headers['Content-Length'])), 'Parent edition metadata differs')
        raw, _ = reader.read(value['index_payload']['path'], 131072, value['index_payload'])
        index_bytes += len(raw)
        need(int(get_headers['Content-Length']) == len(raw)
             and get_headers['ETag'] == '"' + hashlib.md5(raw).hexdigest() + '"'
             and value['index_retrieval']['metadata'] == dict(etag=get_headers['ETag'],
                  last_modified=get_headers['Last-Modified'], size=len(raw)), 'Index content/edition differs')
        selected = independent_ranges(task, raw, value['parent'])
        selected_size = sum(r['end'] - r['start'] + 1 for r in selected)
        need(selected == value['ranges'] and type(value['selected_native_bytes']) is int
             and selected_size == value['selected_native_bytes'], 'Original scientific ranges differ')
        selected_bytes += selected_size
        roles[task['role']] += 1
        completed.append(dict(source_key=key, parent_record=reference, index_payload=value['index_payload'],
                              head_request_id=head, index_request_id=get, selected_native_bytes=selected_size))
    need(index_bytes == costs['body'], 'Retained index bytes do not explain all charged body bytes')
    last, last_response = replay['requests']['123'], replay['responses']['123']
    need(last['method'] == 'HEAD' and last['url'] == batch[61]['task']['url'],
         'Trailing settled request differs from the next parent HEAD')
    partial = dict(kind='VIRTUAL_DERIVATION_FROM_CLOSED_SETTLEMENT_ONLY',
                   source_key=batch[61]['task']['source_key'], request_id='123', method='HEAD',
                   url=last['url'], status=last_response['status'], response_headers=last_response['headers'],
                   original_ledger=ledger_ref, receipt_bound_parent_record_exists=False,
                   partial_HEAD_promoted_to_parent=False, missing_method='GET', missing_url=last['url'] + '.idx')
    residual = expected[123:] + [q for future in batches[4:] for q in query_domain(future)]
    need(len(expected[123:]) == 133 and len(residual) == len(set(residual)) == 755
         and not set(residual) & set(replay['order']), 'Residual domain repeats or omits spent queries')
    child_exit, exit_ref = reader.json(CONTROL / 'batch04.exit.json')
    diagnostic, diagnostic_ref = reader.json(CONTROL / 'batch04.diagnostic.json')
    parent, parent_ref = reader.json(CONTROL / 'production.parent.receipt.json')
    guard, guard_ref = reader.json(GUARD / 'final.json')
    guard_authority, guard_authority_ref = reader.json(GUARD / 'authority.json')
    guard_launch, guard_launch_ref = reader.json(GUARD / 'launch.json')
    need(child_exit['exit_code'] == 2 and child_exit['stop_reason'] is None
         and child_exit['source'] == plan['source'] and child_exit['authority'] == authority_ref
         and diagnostic['exit_code'] == 2 and diagnostic['stop_reason'] is None
         and diagnostic['stderr_observed_bytes'] == diagnostic['stderr_retained_bytes'] == 0,
         'Child closure does not match the recorded operational HOLD')
    need(parent['kind'] == 'gefs_preallocated_successor_cleanup_v1' and parent['status'] == 'HOLD'
         and parent['detail']['kind'] == 'gefs_successor_parent_receipt_v1'
         and parent['detail']['status'] == 'HOLD_INDEPENDENT_REVIEW'
         and parent['detail']['completed_batch_numbers'] == [1, 2, 3]
         and parent['detail']['child_failure_diagnostic']['diagnostic'] == diagnostic_ref,
         'Preallocated parent closure wrapper differs')
    need(guard['status'] == 'HOLD' and guard['reason'] == 'IDENTITY_SOURCE_OR_PUBLICATION_REFUSED'
         and guard['observations'] == 45 and guard['signal_events'] == []
         and guard['authority'] == guard_authority_ref, 'Guardian closure differs')
    for reference in [guard_authority['source'], guard_authority['parent']['source'],
                      guard_authority['old_outer']['source'], *guard_authority['bindings'],
                      guard_authority['original_authority'], guard_authority['original_outer_intent'],
                      guard_authority['original_parent_launch']]:
        reader.read(reference['path'], 128 * 1024, reference)
    need(guard_authority['source']['sha256'] == GUARD_SOURCE_SHA,
         'The documented frozen guardian parser differs')
    for record in (guard_authority['old_outer'], guard_authority['parent'],
                   child_exit['child'], guard_launch['process']):
        processes.append(closed_process(record['pid'], record['start_ticks']))
    for name in ('batch04.closed.json', 'batch05.intent.json', 'batch05.launch.json'):
        need(not (CONTROL / name).exists() and not (CONTROL / name).is_symlink(),
             'An accepted fourth batch or unreviewed fifth batch appeared')
    source_ref = reader.read(Path(__file__).resolve(), 128 * 1024)[1]
    rechecked = reader.recheck_consumed()
    report = dict(kind='gefs_capacity_partial_closed_prefix_diagnostic_v1',
        status='DIAGNOSTIC_PASS_ACCEPTANCE_AND_CONTINUATION_HELD',
        observed_utc=datetime.now(timezone.utc).isoformat(), source=source_ref,
        original_plan=plan_ref, original_authority=authority_ref, failed_receipt=failure_ref,
        closed_ledger=ledger_ref, ledger_events=sum(replay['events'].values()),
        ledger_event_counts=replay['events'], costs=costs,
        cumulative_metadata_costs=dict(attempts=1141, body=3115427, header=455886),
        prior_successful_batch_closures=prior_closures, prior_accepted_parents=521,
        prior_ledgers_replayed=False, historical_211k_ancestry_replayed=False,
        closed_parent_records_checked=61, closed_parent_record_bytes=record_bytes,
        index_payloads_checked=61, index_payload_bytes=index_bytes, role_counts=dict(roles),
        ranges_independently_checked=122, selected_native_bytes_priced_not_downloaded=selected_bytes,
        completed_parent_candidates=completed, trailing_HEAD=partial,
        conditional_total_after_separate_acceptance=582, conditional_remaining_parents=378,
        conditional_batch4_remaining_requests=133, conditional_all_remaining_requests=755,
        conditional_remaining_method_url_encoding='UTF8 canonical compact sorted-key JSON list plus newline',
        conditional_remaining_method_url_sha256=sha(canonical(residual)),
        missing_request_domain_materialized=False, residual_issuance_or_retry_authorized=False,
        producer_closure=dict(child_exit=exit_ref, diagnostic=diagnostic_ref,
                              parent_receipt=parent_ref, guardian_final=guard_ref,
                              guardian_launch=guard_launch_ref, process_witnesses=processes),
        physical_failure=dict(recorded_error=failure['error'], failure_time_free_bytes=None,
            failure_time_required_bytes=None, disk_full_proven=False,
            resource_predicate_sources=predicate_sources,
            explanation='Fresh free space failed the full unused-capacity reservation predicate; '
                        'this is not proof that the filesystem was full.'),
        guardian_observation_limit=dict(expected_parent_receipt_kind='gefs_successor_parent_receipt_v1',
            observed_parent_receipt_kind=parent['kind'],
            cleanup_wrapper_is_rejected_by_frozen_observer=True, original_exception_trace_retained=False,
            collector_signals_recorded=0),
        input_file_identities=list(reader.references.values()), input_content_bytes_read=reader.content_bytes,
        final_input_identities_rechecked=True, final_input_identity_recheck_count=rechecked,
        per_file_read_cap_bytes=8 * 1024**2, total_read_cap_bytes=reader.total_cap,
        no_directory_inventory_performed=True, **FLAGS)
    need(len(canonical(report)) <= 256 * 1024, 'Compact diagnostic exceeds output ceiling')
    return report


def deny_side_effects(event, args):
    if event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.exec',
        'os.remove', 'os.rename', 'os.mkdir', 'os.rmdir', 'os.link', 'os.symlink', 'fcntl.flock'):
        raise RuntimeError('READ_ONLY_CLOSED_DIAGNOSTIC')
    if event == 'open':
        path, mode, flags = args
        need(not (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)),
             'Diagnostic file mutation refused')
        if isinstance(path, (str, bytes)):
            text = os.fsdecode(path)
            need(Path(text).name != '.netrc' and not text.endswith(('.grib', '.grib2', '.nc')),
                 'Private or native scientific archive read refused')


if __name__ == '__main__':
    need(len(sys.argv) == 1, 'Closed diagnostic accepts no live options')
    sys.addaudithook(deny_side_effects)
    sys.stdout.write(canonical(build()).decode())
