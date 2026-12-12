#!/usr/bin/env python3
"""Offline, literal native-cache qualification for the expanded GEFS calendar.

The old 50-origin HOLD is preserved. Its accepted fields and the separately
closed 72-field supplement are combined only for numerical/cache coverage.
Every retained native message is rehashed and decoded one at a time. No HTTP,
model fit, source adoption, old-file mutation or new acquisition is available.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import socket
import sys
import time

import qualify_gefs_native_daily as daily
import prepare_weather_mean_campaign as calendar

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
OUTPUT = BASE/'gefs_expanded_preparation_20261212_r01/reuse'
PROOF = BASE/'physical_input_readiness_20261210_r01/control/gefs_forecast51.verification.json'
PROOF_SHA = '96635ad570a5a1bd8f6ed4a67f417a6fd7758df7c65ca339022fae57f1274a77'
HISTORY = BASE/'gefs_native_qualification_20261212_r01'
HISTORY_MANIFEST_SHA = '6cd060852592e6ec117c2b3fcf8ac4a3dfeff7975c968b69ffde82e32672d7a3'
FLAGS = dict(network_requests=0, model_fits_started=0, source_adopted=False,
    source_editions_qualified=False, historical_publication_proven=False,
    fitting_authorized=False, input_release_promoted=False, article_changed=False,
    old_HOLD_changed=False, old_allowances_reset=False)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def parse(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            require(key not in out, 'Duplicate metadata key')
            out[key] = value
        return out
    return json.loads(raw.rstrip(b'\0'), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite metadata')))


class Evidence:
    """Finite streaming identity checks, with stat-bound deduplication."""
    def __init__(self):
        self.refs, self.stats = {}, {}
        self.bytes_read = 0

    def bind(self, source, expected=None, maximum=64*1024**2):
        if isinstance(source, dict):
            require(expected is None, 'Ambiguous retained reference')
            expected, source = source, source['path']
        path = Path(source).absolute()
        require(path.is_file() and not path.is_symlink(), 'Regular retained file required')
        st = path.stat()
        signature = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
        require(0 <= st.st_size <= maximum, 'Retained input exceeds finite size bound')
        key = str(path)
        if key in self.refs:
            require(self.stats[key] == signature, 'Retained file changed after qualification')
            ref = self.refs[key]
        else:
            h = hashlib.sha256()
            with path.open('rb') as stream:
                for raw in iter(lambda: stream.read(1024**2), b''):
                    h.update(raw); self.bytes_read += len(raw)
            after = path.stat()
            require(signature == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
                    'Retained file changed during identity check')
            ref = dict(path=str(path), bytes=st.st_size, sha256=h.hexdigest())
            self.refs[key], self.stats[key] = ref, signature
        require(expected is None or all(ref[k] == expected[k] for k in ('path', 'bytes', 'sha256')
                                       if k in expected), 'Retained identity differs')
        return ref

    def document(self, source):
        ref = self.bind(source)
        raw = Path(ref['path']).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == ref['sha256'], 'Metadata changed after identity check')
        return parse(raw)

    def payload(self, source):
        ref = self.bind(source, maximum=daily.MAX_MESSAGE_BYTES)
        raw = Path(ref['path']).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == ref['sha256'], 'Native body changed after identity check')
        return raw


def normalize_task(task):
    """Explicitly translate the old future schema; never assign a false origin."""
    if 'weather_issue_date' in task:
        return {k: task[k] for k in ('weather_issue_date', 'cycle_hour_utc', 'role',
            'lead_hours', 'source_key', 'url', 'variables')}
    require(set(task) == {'issue', 'lead', 'origin', 'role', 'target_day', 'url', 'key'},
            'Unsupported older future task schema')
    normalized = calendar.source_task(task['issue'], task['role'], task['lead'])
    require(normalized['url'] == task['url'] and normalized['source_key'] == task['key'],
            'Older task source identity differs')
    from datetime import date, timedelta
    issue = date.fromisoformat(task['issue'])
    require(task['origin'] == (issue+timedelta(days=1)).isoformat() and
            task['target_day'] == (issue+timedelta(hours=task['lead']-1)).isoformat(),
            'Older future origin or target date differs')
    return {k: normalized[k] for k in ('weather_issue_date', 'cycle_hour_utc', 'role',
        'lead_hours', 'source_key', 'url', 'variables')}


def selected_ranges(raw, task, parent):
    """Independent literal index reconstruction, including next-message ends."""
    entries = []
    for line in raw.decode('utf-8', errors='strict').splitlines():
        parts = line.split(':')
        require(len(parts) >= 7 and parts[0].isdigit() and parts[1].isdigit() and
                parts[2] == 'd='+task['weather_issue_date'].replace('-', '')+'00',
                'Index is malformed or belongs to another issue')
        entries.append((int(parts[1]), parts, line))
    require(entries and [x[0] for x in entries] == sorted({x[0] for x in entries}),
            'Index offsets must be strictly increasing')
    result = []
    for i, (offset, parts, line) in enumerate(entries):
        variable, level, description = parts[3:6]
        if (variable, level) not in (('SOILW', '0-0.1 m below ground'), ('APCP', 'surface')):
            continue
        expected = (str(task['lead_hours'])+' hour fcst' if variable == 'SOILW' else
                    f'{task["lead_hours"]-6}-{task["lead_hours"]} hour acc fcst')
        if description != expected:
            continue
        end = entries[i+1][0]-1 if i+1 < len(entries) else parent['size']-1
        result.append(dict(offset=offset, start=offset, end=end, short_name=variable,
            level=level, description=description, raw=line))
    require(len(result) == 2 and {x['short_name'] for x in result} == {'SOILW', 'APCP'},
            'Exact supported two-field index selection required')
    return result


def legacy_sidecar(evidence, ref, url, parent, payload, start=None, end=None):
    receipt = evidence.document(ref)
    require(receipt['request'] == dict(url=url, byte_start=start, byte_end=end) and
            receipt['archive_object'] == parent and receipt['payload'] == payload,
            'Retained request, parent generation or body binding differs')
    header = receipt['headers']
    require(header['etag'] == parent['etag'] and
            daily.generation_time(header['last_modified']) == daily.generation_time(parent['last_modified']),
            'Native response generation differs from retained catalogue')
    require(header['content_range'] == (None if start is None else f'bytes {start}-{end}/{parent["size"]}'),
            'Retained response range differs')
    return receipt


def qualify_raw(raw, row, retained, response=None):
    actual = daily.qualify_field(raw, row, response=response)
    # Older records additionally contain the historical surface-helper result;
    # current decoding independently checks its native fixed-surface codes.
    for key, value in actual.items():
        if key in ('metadata_plan_binding', 'field_id', 'target_date', 'day_start_lead',
                   'matching_http_generation_checked', 'historical_publication_proven',
                   'source_edition_qualified', 'source_adopted', 'model_fits_started'):
            continue
        require(retained.get(key) == value, 'Retained native decoding differs: '+key)
    return actual


def field_summary(row, payload, decoded, transport_refs):
    return dict(variable=row['range']['short_name'], range=row['range'], payload=payload,
        transport=transport_refs, value=decoded['value'],
        decoded_sha256=digest({k: decoded[k] for k in ('metadata', 'grid_identity',
            'grid_section_md5', 'surface', 'physical_units', 'role', 'value', 'message_sha256')}),
        literal_native_rehashed=True, native_redecoded=True,
        parent_generation_and_range_rechecked=True)


def iter_parent_rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        for line in stream:
            require(line.endswith('\n'), 'Truncated compact parent manifest')
            yield json.loads(line)


def save_new(path, value):
    with Path(path).open('xb') as stream:
        stream.write(canonical(value)+b'\n'); stream.flush(); os.fsync(stream.fileno())


def limits():
    for code, value in ((resource.RLIMIT_AS, 2*1024**3), (resource.RLIMIT_CPU, 1800),
                        (resource.RLIMIT_FSIZE, 32*1024**2), (resource.RLIMIT_NOFILE, 128)):
        soft, hard = resource.getrlimit(code)
        require(hard == resource.RLIM_INFINITY or hard >= value, 'Inherited hard resource limit is insufficient')
        resource.setrlimit(code, (value, hard))
    return {name: list(resource.getrlimit(getattr(resource, name))) for name in
            ('RLIMIT_AS', 'RLIMIT_CPU', 'RLIMIT_FSIZE', 'RLIMIT_NOFILE')}


def execute(output=OUTPUT):
    output = Path(output)
    require(not output.exists(), 'Never overwrite or restart an earlier reuse qualification')
    output.mkdir(parents=True)
    start, wall = now(), time.monotonic()
    # ecCodes imports NumPy lazily. Its default BLAS pool can request 64 thread
    # stacks before the first point decode and exhaust a finite address space.
    # Native decoding is scalar and does not need a BLAS worker pool.
    thread_names = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                    'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
    for name in thread_names:
        os.environ[name] = '1'
    actual_limits = limits()
    def refused(*args, **kwargs):
        raise RuntimeError('Offline retained-cache qualification forbids network access')
    socket.create_connection = refused
    socket.socket.connect = refused
    e = Evidence()
    proof = e.document(dict(path=str(PROOF), sha256=PROOF_SHA))
    require(proof['status'] == 'PASS' and proof['origin_count'] == 51 and
            proof['scope']['union_fields'] == 22848 and proof['scope']['additional_fields'] == 72 and
            proof['source_adopted'] is False and proof['model_fits_started'] == 0,
            'Closed numerical composition proof required')
    terminal = e.document(proof['original_terminal_assessment'])
    receipt_path = BASE/'gefs_service_recovery_20261209_r01/future_mean/campaign_receipt.json'
    receipt_refs = [r for r in terminal['terminal_receipts'].values()
                    if isinstance(r, dict) and r.get('path') and Path(r['path']) == receipt_path]
    require(len(receipt_refs) == 1, 'Terminal proof must bind exactly one original receipt')
    receipt = e.document(receipt_refs[0])
    require(receipt['status'] == 'finished_with_holds' and receipt['closed'] is True and
            receipt['ledger'] == proof['old_ledger'] and len(receipt['parent_records']) == 11388,
            'Preserve the closed original HOLD and its accepted records')
    e.bind(proof['old_ledger']); e.bind(proof['supplemental_ledger'])
    manifest = e.document(receipt['manifest'])
    catalogue = e.document(manifest['catalogue'])
    metadata = {}
    for origin in catalogue['catalogue']:
        for key, value in origin['objects'].items():
            require(key not in metadata or metadata[key] == value, 'Conflicting catalogue generations')
            metadata[key] = value
    supplement = e.document(proof['supplemental_completion'])
    require(supplement['status'] == 'complete' and supplement['native_fields'] == 448 and
            supplement['supplemental_ledger'] == proof['supplemental_ledger'],
            'Separately closed supplemental completion required')
    current = e.document(HISTORY/'packet.closed.json')
    history = e.document(dict(path=str(HISTORY/'native_manifest.json'), sha256=HISTORY_MANIFEST_SHA))
    require(current['status'] == 'PASS_COMPLETE_TECHNICAL_NATIVE_PACKET' and
            current['fields'] == 1920 and current['days'] == 120 and current['manifest']['sha256'] == HISTORY_MANIFEST_SHA,
            'Current historical packet must be independently closed')
    future_tasks = {x['url']: x for x in manifest['tasks']}
    all_scope = calendar.tasks_and_waves()['tasks']
    scope_by_url = {x['url']: x for x in all_scope}
    parents, duplicate = {}, 0
    parent_refs = []
    for origin_kind, refs in (('future_original', receipt['parent_records']),
                              ('future_supplement', supplement['parent_records'])):
        for ref in refs:
            record = e.document(ref); task = record['task']; url = task['url']
            require(task == future_tasks.get(url), 'Retained future parent is outside frozen calendar')
            signature = digest(dict(task=task, index=record['index'], fields=[
                dict(variable=f['variable'], range=f['range'], decoded=f['decoded'], payload=f['evidence']['payload'])
                for f in record['fields']]))
            if url in parents:
                require(parents[url][3] == signature, 'Conflicting native evidence in original/supplement overlap')
                duplicate += 1
            else:
                parents[url] = (ref, record, origin_kind, signature)
                parent_refs.append(ref)
    require(len(parents) == 11424 and duplicate == 188, 'Exact old/supplement parent union differs')
    history_records = {}
    for acceptance_ref in current['stage_acceptances']:
        acceptance = e.document(acceptance_ref); final = e.document(acceptance['final'])
        for ref in final['qualified_fields']:
            record = e.document(ref)
            require(record['field_id'] not in history_records, 'Duplicate current-packet field')
            history_records[record['field_id']] = (ref, record)
    require(len(history_records) == 1920, 'Closed current packet literal scalar records incomplete')
    provenance = dict(kind='gefs_expanded_reuse_sources_v1', source=e.bind(__file__),
        composition_proof=e.bind(PROOF), terminal_assessment=proof['original_terminal_assessment'],
        original_receipt=receipt_refs[0], original_manifest=receipt['manifest'], catalogue=manifest['catalogue'],
        old_ledger=proof['old_ledger'], supplemental_ledger=proof['supplemental_ledger'],
        supplemental_completion=proof['supplemental_completion'],
        historical_packet=e.bind(HISTORY/'packet.closed.json'), historical_manifest=e.bind(HISTORY/'native_manifest.json'),
        historical_acceptances=current['stage_acceptances'],
        native_decoder=e.bind(daily.native.__file__), field_qualifier=e.bind(daily.__file__),
        calendar_source=e.bind(calendar.__file__), **FLAGS)
    save_new(output/'sources.json', provenance)
    destination = output/'parents.jsonl.gz'
    total_native = total_fields = 0
    generations = Counter(); variable_counts = Counter()
    def append(stream, normalized, parent, index, parent_ref, fields, kind):
        nonlocal total_native, total_fields
        url = normalized['url']
        require(url in scope_by_url and all(normalized[k] == scope_by_url[url][k] for k in normalized),
                'Qualified retained parent is outside exact common source-key union')
        row = dict(task=normalized, parent=parent, index_payload=index, parent_record=parent_ref,
            origin_kind=kind, future_origins=scope_by_url[url]['future_origins'],
            historical_targets=scope_by_url[url]['historical_targets'], fields=fields)
        stream.write(canonical(row)+b'\n')
        total_native += sum(f['payload']['bytes'] for f in fields); total_fields += len(fields)
        for field in fields:
            variable_counts[field['variable']] += 1
        generations[kind] += 1
    with destination.open('xb') as raw_output:
        with gzip.GzipFile(fileobj=raw_output, mode='wb', mtime=0) as stream:
            for number, url in enumerate(sorted(parents), 1):
                ref, record, kind, _ = parents[url]
                normalized = normalize_task(record['task']); parent = metadata[normalized['source_key']]
                index = record['index']; index_evidence = index['evidence']
                index_raw = Path(e.bind(index_evidence['payload'])['path']).read_bytes()
                require(hashlib.sha256(index_raw).hexdigest() == index['index_sha256'], 'Index identity differs')
                legacy_sidecar(e, index_evidence['receipt'], url+'.idx', metadata[normalized['source_key']+'.idx'],
                               index_evidence['payload'])
                if 'linked_receipt' in index_evidence:
                    require(e.document(index_evidence['linked_receipt']) == e.document(index_evidence['receipt']),
                            'Linked index response differs')
                ranges = selected_ranges(index_raw, normalized, parent)
                require(ranges == index['ranges'] == [f['range'] for f in record['fields']],
                        'Retained field ranges differ from independently reconstructed index')
                summaries = []
                for f in record['fields']:
                    refs, selected = f['evidence'], f['range']
                    legacy_sidecar(e, refs['receipt'], url, parent, refs['payload'], selected['start'], selected['end'])
                    if 'linked_receipt' in refs:
                        require(e.document(refs['linked_receipt']) == e.document(refs['receipt']),
                                'Linked native response differs')
                    row = dict(task=normalized, url=url, parent=parent, range=selected,
                        field_id=digest([url, selected['short_name'], selected['start'], selected['end']]))
                    decoded = qualify_raw(e.payload(refs['payload']), row, f['decoded'])
                    summaries.append(field_summary(row, refs['payload'], decoded,
                        [refs['receipt']]+([refs['linked_receipt']] if 'linked_receipt' in refs else [])))
                append(stream, normalized, parent, index_evidence['payload'], ref, summaries, kind)
                if number % 256 == 0:
                    (output/'progress.json').write_bytes(canonical(dict(parents=number, fields=total_fields,
                        elapsed_seconds=time.monotonic()-wall, updated_utc=now(), **FLAGS))+b'\n')
            historical_parents = {}
            for row in history['fields']:
                historical_parents.setdefault(row['url'], []).append(row)
            require(len(historical_parents) == 960 and not set(historical_parents) & set(parents),
                    'Historical and future packet domains must be disjoint')
            for url, rows in sorted(historical_parents.items()):
                normalized = normalize_task(rows[0]['task']); parent = rows[0]['parent']
                parent_record = e.document(rows[0]['parent_record'])
                require(parent_record['parent'] == parent, 'Closed metadata parent generation differs')
                index_ref = e.bind(rows[0]['index_payload'])
                index_raw = Path(index_ref['path']).read_bytes()
                ranges = selected_ranges(index_raw, normalized, parent)
                require(sorted((r['range'] for r in rows), key=lambda x:x['start']) == sorted(ranges, key=lambda x:x['start']),
                    'Historical selected ranges differ from literal index')
                summaries = []
                for row in rows:
                    scalar_ref, record = history_records[row['field_id']]
                    require(record['metadata_plan_binding'] == {k: row[k] for k in
                        ('field_id', 'url', 'parent', 'range', 'task', 'parent_record', 'index_payload')},
                        'Historical scalar refers to another metadata plan')
                    decoded = qualify_raw(e.payload(record['native_payload']), row, record)
                    summaries.append(field_summary(row, record['native_payload'], decoded, [scalar_ref]))
                append(stream, normalized, parent, index_ref, rows[0]['parent_record'], summaries, 'historical_closed_packet')
        raw_output.flush(); os.fsync(raw_output.fileno())
    require(total_fields == 24768 and sum(generations.values()) == 12384,
            'Exact physically retained union differs')
    # Replay the compact manifest independently of the write loop's counters.
    replay = list(iter_parent_rows(destination))
    urls = [r['task']['url'] for r in replay]
    require(len(urls) == len(set(urls)) == 12384 and sum(len(r['fields']) for r in replay) == 24768,
            'Compact manifest replay failed exact native coverage')
    result = dict(kind='gefs_expanded_literal_reuse_inventory_v1', status='PASS',
        started_utc=start, finished_utc=now(), elapsed_seconds=time.monotonic()-wall,
        cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
        maximum_resident_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        actual_limits=actual_limits, parents=12384, fields=24768, future_parents=11424,
        thread_environment={name:os.environ[name] for name in thread_names},
        future_fields=22848, current_historical_parents=960, current_historical_fields=1920,
        overlapping_original_supplement_parents=188, variable_fields=dict(variable_counts),
        provenance_groups=dict(generations), raw_native_bytes_physically_verified=total_native,
        newly_downloaded_bytes=0, newly_copied_native_bytes=0,
        source_files_rehashed=len(e.refs), unique_source_bytes_rehashed=e.bytes_read,
        manifest=e.bind(destination), provenance=e.bind(output/'sources.json'),
        exact_native_source_keys_sha256=digest(sorted(urls)),
        complete_source_key_union_parents=17592, historical_uncovered_packet_parents=5208,
        historical_uncovered_packet_fields=10416, historical_uncovered_packet_dates=651,
        unknown_requests_not_assumed_missing=True, compact_manifest_independently_replayed=True,
        decoder_environment=dict(executable=sys.executable, python=sys.version), **FLAGS)
    save_new(output/'completion.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    if not args.run:
        print(json.dumps(dict(kind='gefs_expanded_reuse_offline_plan_v1', parents=12384,
            fields=24768, output=str(args.output), **FLAGS), sort_keys=True)); return
    print(json.dumps(execute(args.output), sort_keys=True))


if __name__ == '__main__':
    main()
