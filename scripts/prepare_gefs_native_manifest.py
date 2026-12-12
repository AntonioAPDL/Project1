#!/usr/bin/env python3
"""Offline, immutable exact-range manifest for the completed GEFS metadata packet.

Recheck metadata/index identities, all 32 declared retained GRIB fields and their
generation/range/native provenance. No HTTP or process dispatch is available.
Technical cache qualification does not establish historical publication or
scientific source eligibility.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys

DEFAULT_HEALTH = Path(__file__).resolve().parents[1]/'docs/model_audit/gefs_metadata_closeout_health_20261212.json'
DEFAULT_OUTPUT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_native_qualification_20261212_r01/native_manifest.json')
MAX_JSON = 16*1024**2
MAX_FIELD = 2*1024**2
BASE_URL = 'https://noaa-gefs-pds.s3.amazonaws.com/'
FLAGS = dict(source_adopted=False, input_release_promoted=False,
             historical_publication_proven=False, source_editions_qualified=False,
             fitting_authorized=False, model_fits_started=0, native_GRIB_GETs=0,
             new_HTTP_requests=0, old_allowances_reset=False, article_changed=False)


class Hold(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Hold(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Bound regular nonsymlink file required')
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        while True:
            block = stream.read(65536)
            if not block:
                break
            digest.update(block)
            count += len(block)
    return dict(path=str(path.resolve()), bytes=count, sha256=digest.hexdigest())


def checked(reference):
    require(set(reference) == {'path', 'bytes', 'sha256'}, 'Exact file-identity schema required')
    require(identity(reference['path']) == reference, 'Bound evidence changed: '+reference['path'])
    return Path(reference['path'])


def read(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_JSON,
            'Bound regular finite JSON required')
    raw = path.read_bytes()
    return json.loads(raw.rstrip(b'\0'))


def write_immutable(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    require(len(raw) <= MAX_JSON, 'Finite manifest JSON exceeded')
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(path)


def field_id(url, selected_range):
    # Object generation is intentionally represented separately: this is the
    # stable exact-request key, so a changed generation cannot grant a new alias.
    raw = json.dumps([url, selected_range['start'], selected_range['end'],
                      selected_range['short_name']], separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def validate_task(task, target_date):
    require(task['role'] in ('control', 'provider_mean') and task['cycle_hour_utc'] == 0,
            'Explicit mean/control 00 UTC role required')
    require(type(task['lead_hours']) is int and task['lead_hours'] in (54, 60, 66, 72),
            'Fixed rolling four-endpoint lead required')
    target = date.fromisoformat(target_date)
    require(date(2020, 9, 26) <= target <= date(2021, 1, 23), 'Fixed rolling target calendar required')
    issue = (target-timedelta(days=2)).isoformat()
    stem = 'gec00' if task['role'] == 'control' else 'geavg'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{task["lead_hours"]:03d}'
    require(task['weather_issue_date'] == issue and task['source_key'] == key
            and task['url'] == BASE_URL+key and task['variables'] == ['SOILW', 'APCP'],
            'Task source identity/calendar changed')


def reconstruct_ranges(raw, task, parent):
    """Independent literal inventory parser; use the next message boundary."""
    require(isinstance(raw, bytes) and 0 < len(raw) <= 128*1024, 'Finite nonempty index required')
    rows = []
    for line in raw.decode('utf-8', errors='strict').splitlines():
        parts = line.split(':')
        require(len(parts) >= 7 and parts[0].isdigit() and parts[1].isdigit(), 'Malformed literal index line')
        require(parts[2] == 'd='+task['weather_issue_date'].replace('-', '')+'00', 'Index issue differs')
        rows.append((int(parts[0]), int(parts[1]), parts, line))
    require(rows and all(r[0] == i+1 for i, r in enumerate(rows)), 'Consecutive index ordinals required')
    require(rows[0][1] == 0 and all(a[1] < b[1] for a, b in zip(rows, rows[1:])),
            'Strict complete index offset ordering required')
    require(type(parent['size']) is int and 0 < rows[-1][1] < parent['size'], 'Invalid parent-size bounds')
    selected = []
    marker = 'ENS=low-res ctl' if task['role'] == 'control' else 'ens mean'
    lead = task['lead_hours']
    for i, (_, start, parts, line) in enumerate(rows):
        variable, level, description = parts[3:6]
        if (variable, level) not in (('SOILW', '0-0.1 m below ground'), ('APCP', 'surface')):
            continue
        require(marker in parts[6:], 'Selected native role marker differs')
        expected = f'{lead} hour fcst' if variable == 'SOILW' else f'{lead-6}-{lead} hour acc fcst'
        require(description == expected, 'Selected native interval differs')
        end = rows[i+1][1]-1 if i+1 < len(rows) else parent['size']-1
        require(0 <= start <= end < parent['size'] and end-start+1 <= MAX_FIELD, 'Selected field bounds differ')
        selected.append(dict(description=description, end=end, level=level, offset=start,
                             raw=line, short_name=variable, start=start))
    require(len(selected) == 2 and {r['short_name'] for r in selected} == {'SOILW', 'APCP'},
            'Exactly one requested field per variable required')
    return selected


def collect_parent_records(health, handoff):
    references = {}
    for table in (handoff['previously_accepted_parent_records'], handoff['newly_qualified_parent_records']):
        for key, ref in table.items():
            require(key not in references, 'Duplicate accepted parent key')
            references[key] = ref
    batch_refs = []
    for batch in health['batches']:
        accepted = read(checked(batch['acceptance']))
        require(accepted['status'] == 'PASS' and accepted['model_fits_started'] == 0,
                'Closed accepted metadata batch required')
        receipt = read(checked(accepted['receipt']))
        require(receipt['status'] == 'PHASE_COMPLETE' and receipt['model_fits_started'] == 0,
                'Complete finite metadata receipt required')
        batch_refs.append(accepted['receipt'])
        for key, ref in receipt['parent_results'].items():
            require(key not in references, 'Duplicate parent across accepted batches')
            references[key] = ref
    require(len(references) == 960, 'Exactly 960 completed parent records required')
    return references, batch_refs


def load_native_provenance(metadata, wanted):
    result = {}
    bindings = []
    for ref in metadata['cache_bindings'][2:]:
        path = checked(ref)
        require(path.name in ('native_points.csv', 'gefs_result.json'), 'Unknown original native-provenance source')
        bindings.append(ref)
        with path.open() as stream:
            rows = read(path)['native_rows'] if path.suffix == '.json' else csv.DictReader(stream)
            for row in rows:
                url = row.get('object_url')
                if url not in wanted:
                    continue
                key = (url, row['short_name'])
                if key in result:
                    require(result[key][0] == row, 'Conflicting original native provenance')
                else:
                    result[key] = (row, ref)
    return result, bindings


def cached_transport_proofs(raw, wanted):
    """Recover exact legacy HTTP206 generation and settled bytes, offline."""
    requests, headers, completed = {}, {}, {}
    require(not raw or raw.endswith(b'\n'), 'Truncated cached transport ledger')
    for line in raw.splitlines():
        event = json.loads(line)
        rid = event.get('request_id')
        kind = event['event']
        if kind == 'request':
            item = event.get('task', event)
            key = (item.get('url'), item.get('byte_start'), item.get('byte_end'))
            if key in wanted:
                require(rid not in requests, 'Duplicate cached native request identifier')
                requests[rid] = key
        elif rid in requests and kind in ('headers', 'response_headers'):
            require(rid not in headers and event['status'] == 206, 'Exact single HTTP206 cached response required')
            headers[rid] = event['headers']
        elif rid in requests and kind in ('complete', 'request_complete'):
            require(rid not in completed and event.get('error') is None, 'Successful single cached transport settlement required')
            completed[rid] = event
    result = {}
    for rid, key in requests.items():
        require(rid in headers and rid in completed, 'Cached native transport is not completely settled')
        head, done = headers[rid], completed[rid]
        length = key[2]-key[1]+1
        match = re.fullmatch(r'bytes ([0-9]+)-([0-9]+)/([0-9]+)', head.get('Content-Range', ''))
        require(match is not None and tuple(map(int, match.groups()[:2])) == key[1:]
                and int(match[3]) > key[2], 'Cached HTTP Content-Range differs')
        require(head.get('Content-Encoding') in (None, '', 'identity')
                and int(head['Content-Length']) == length
                and done.get('response_body_bytes', done.get('bytes')) == length,
                'Cached transport body length/encoding differs')
        require(key not in result, 'Multiple cached exact native acquisitions require review')
        result[key] = dict(request_id=rid, parent=dict(size=int(match[3]), etag=head['ETag'],
                             last_modified=head['Last-Modified']), response_status=206,
                           settled_body_bytes=length, completion_sha256=done.get('sha256'))
    return result


def bind_cached_transport(provenance, ledger_refs):
    ledger_map = {row['identity']['path']: row['identity'] for row in ledger_refs}
    grouped = {}
    for (url, variable), (row, source) in provenance.items():
        root = Path(source['path']).parent
        ledger = root/'capture/ledger.jsonl' if source['path'].endswith('gefs_result.json') else root/'requests.jsonl'
        require(str(ledger) in ledger_map, 'Cached transport ledger absent from bound native ancestry')
        key = (url, int(row['byte_start']), int(row['byte_end']))
        grouped.setdefault(str(ledger), {})[key] = row
    for path, wanted in grouped.items():
        ref = ledger_map[path]
        proofs = cached_transport_proofs(checked(ref).read_bytes(), wanted)
        require(set(proofs) == set(wanted), 'Every retained native field requires exact transport evidence')
        for key, row in wanted.items():
            row['_retained_transport_proof'] = dict(ledger=ref, **proofs[key])


def qualify_cache(cache, task, selected, parent, index_ref, provenance, decoder):
    """Verify physical identity, exact source generation and fresh native values."""
    ref = cache['payload']
    raw = checked(ref).read_bytes()
    require(cache['bytes'] == ref['bytes'] == selected['end']-selected['start']+1,
            'Cached field literal/range byte length differs')
    require(cache['variable'] == selected['short_name'] and task['role'] == 'control',
            'Retained cache variable/role differs')
    checked(cache['bridge_assessment'])
    require((task['url'], selected['short_name']) in provenance, 'Original native provenance missing')
    row, source = provenance[(task['url'], selected['short_name'])]
    require(row['retained_message_path'] == ref['path'] and row['message_sha256'] == ref['sha256']
            and int(row['message_bytes']) == len(raw), 'Native table payload identity differs')
    require((int(row['byte_start']), int(row['byte_end'])) == (selected['start'], selected['end'])
            and row['index_line'] == selected['raw'] and row['index_sha256'] == index_ref['sha256'],
            'Retained native range/index identity differs')
    transport = row['_retained_transport_proof']
    require(transport['parent'] == parent and row['etag'] == parent['etag']
            and row['last_modified'] == parent['last_modified']
            and (not row.get('object_size') or int(row['object_size']) == parent['size'])
            and transport['completion_sha256'] in (None, ref['sha256']),
            'Retained native parent generation differs')
    require(row['weather_issue_date'] == task['weather_issue_date'] and int(row['lead_hours']) == task['lead_hours']
            and int(row['cycle_hour_utc']) == 0 and int(row['member']) == 0,
            'Retained native task identity differs')
    decoded = decoder(raw, role='control', variable=selected['short_name'],
                      issue_date=task['weather_issue_date'], lead_hours=task['lead_hours'])
    require(decoded['message_sha256'] == ref['sha256'] and decoded['message_bytes'] == len(raw),
            'Fresh decoder physical identity differs')
    require(decoded['value'] == float(row['value']) and math.isfinite(decoded['value']),
            'Fresh decoded value differs from original native table')
    require(decoded['cell']['lat'] == float(row['selected_cell_lat'])
            and decoded['cell']['lon'] == float(row['selected_cell_lon_0_360']),
            'Fresh fixed spatial operator differs')
    for key, value in (('start_step_hours', decoded['start_step_hours']),
                       ('end_step_hours', decoded['end_step_hours'])):
        require(int(row[key]) == value, 'Fresh decoded interval differs from native table')
    return dict(payload=ref, original_native_table=source, original_cache_kind=cache['cache'],
                original_bridge_assessment=cache['bridge_assessment'],
                original_transport=transport,
                physical_hash_verified=True, parent_generation_verified=True,
                exact_range_verified=True, native_metadata_qualified=True,
                fixed_spatial_operator_verified=True, decoded=decoded)


def build_fields(tasks, parent_refs, cache_table, provenance, decoder):
    fields = []
    for planned in tasks:
        task = planned['task']
        validate_task(task, planned['target_date'])
        ref = parent_refs[task['source_key']]
        record = read(checked(ref))
        require(record['task'] == task and record['source_key'] == task['source_key']
                and record['source_adopted'] is False and record['fitting_authorized'] is False
                and record['model_fits_started'] == 0, 'Parent task/permission identity differs')
        parent = record['parent']
        require(isinstance(parent['etag'], str) and bool(parent['etag']) and bool(parent['last_modified']),
                'Parent generation identity required')
        if planned['parent'] is not None:
            require(parent == planned['parent'], 'Retained parent generation differs from completed metadata')
        raw_index = checked(record['index_payload']).read_bytes()
        ranges = reconstruct_ranges(raw_index, task, parent)
        require(ranges == record['ranges'] and record['selected_native_bytes'] == sum(
            x['end']-x['start']+1 for x in ranges), 'Independent literal index ranges differ')
        cache_row = cache_table[task['source_key']]
        cached = {x['variable']: x for x in cache_row['verified_native_fields']}
        require(len(cached) == len(cache_row['verified_native_fields']), 'Duplicate declared cache variable')
        require(sum(x['bytes'] for x in cached.values()) == planned['native_cache_bytes'] == record['native_cache_bytes'],
                'Declared cache credit differs across frozen evidence')
        for selected in ranges:
            cache = cached.get(selected['short_name'])
            qualified = qualify_cache(cache, task, selected, parent, record['index_payload'], provenance, decoder) if cache else None
            fields.append(dict(field_id=field_id(task['url'], selected), url=task['url'],
                               parent=parent, task=task, range=selected, cache=qualified,
                               target_date=planned['target_date'], parent_record=ref,
                               index_payload=record['index_payload']))
    require(len({f['field_id'] for f in fields}) == len(fields), 'Duplicate exact field identity')
    return fields


def annotate_lifetime_attempts(fields, counts):
    """No missing exact native tuple may silently become a retry under a new run."""
    for field in fields:
        key = json.dumps(['GET', field['url'], field['range']['start'], field['range']['end']],
                         separators=(',', ':'))
        attempts = counts[key]
        require(type(attempts) is int and attempts >= 0, 'Invalid ancestral exact-request count')
        require(field['cache'] is not None or attempts == 0,
                'A missing native field was already attempted; explicit retry/settlement review required')
        field['ancestral_exact_GET_attempts'] = attempts
    return dict(exact_native_attempts=sum(f['ancestral_exact_GET_attempts'] for f in fields),
                missing_fields_with_ancestral_attempts=sum(f['ancestral_exact_GET_attempts'] > 0
                    for f in fields if f['cache'] is None),
                cached_fields_with_ancestral_attempts=sum(f['ancestral_exact_GET_attempts'] > 0
                    for f in fields if f['cache'] is not None))


def prepare(health_path=DEFAULT_HEALTH, output=DEFAULT_OUTPUT):
    health = read(health_path)
    require(health['kind'] == 'gefs_complete_metadata_health_review_v1'
            and health['status'] == 'PASS_COMPLETE_METADATA_STAGE' and health['all_producers_closed'] is True
            and health['remaining_metadata_requests'] == 0 and health['summary']['parents'] == 960,
            'Complete closed metadata-stage health review required')
    handoff = read(checked(health['handoff']))
    metadata = read(checked(health['metadata_plan']))
    require(metadata['kind'] == 'rolling_gefs_metadata_inventory_plan' and len(metadata['tasks']) == 960,
            'Frozen fixed metadata plan required')
    references, receipt_refs = collect_parent_records(health, handoff)
    cache = read(checked(metadata['cache_bindings'][0]))
    cache_table = {x['source_key']: x for x in cache['tasks']}
    require(len(cache_table) == 960 and cache['legacy_control_fields_verified'] == 32,
            'Original exact cache inventory required')
    wanted = {x['task']['url'] for x in metadata['tasks'] if x['native_cache_bytes']}
    provenance, native_bindings = load_native_provenance(metadata, wanted)
    require(len(wanted) == 16 and len(provenance) == 32, 'Exact 16-parent/32-field original cache provenance required')
    projection_ref = identity(Path(health['handoff']['path']).parent/'projection.json')
    projection = read(checked(projection_ref))
    checked(projection['handoff'])
    require(projection['full_ancestry_replayed'] is True
            and projection['absent_keys_evaluated_after_complete_replay'] is True
            and all(projection['handoff'][key] == health['handoff'][key] for key in ('bytes', 'sha256')),
            'Bound complete ancestry projection required')
    bind_cached_transport(provenance, projection['full_native_ledger_refs'])
    decoder_path = Path(__file__).parent/'gefs_mean_control_math.py'
    spec = importlib.util.spec_from_file_location('_native_manifest_decoder', decoder_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    import eccodes
    fields = build_fields(metadata['tasks'], references, cache_table, provenance, module.decode_grib_field)
    producer_path = checked(metadata['producer'])
    spec = importlib.util.spec_from_file_location('_native_manifest_ancestry', producer_path)
    ancestor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ancestor)
    # This is a read-only replay of immutable closed ledgers, not grant renewal.
    # The original parser handles copied prefixes while retaining independent
    # repeated attempts; it checks every complete ledger identity before replay.
    require(all(row['prefix'] is False for row in projection['full_native_ledger_refs']),
            'Native ancestry must be physically closed, not an appendable prefix')
    counts = ancestor.ancestry_counts(projection['full_native_ledger_refs'])
    ancestry = annotate_lifetime_attempts(fields, counts)
    cached = [f for f in fields if f['cache'] is not None]
    missing = [f for f in fields if f['cache'] is None]
    all_bytes = sum(f['range']['end']-f['range']['start']+1 for f in fields)
    cached_bytes = sum(f['range']['end']-f['range']['start']+1 for f in cached)
    require((len(fields), len(cached), len(missing), all_bytes, cached_bytes) ==
            (1920, 32, 1888, 179404302, 3080842), 'Closed packet exact native partition differs')
    result = dict(kind='gefs_complete_metadata_native_manifest_v1', status='PASS_OFFLINE_NATIVE_PARTITION',
        created_utc=datetime.now(timezone.utc).isoformat(), source=identity(__file__),
        health=identity(health_path), handoff=health['handoff'], metadata_plan=health['metadata_plan'],
        completed_metadata_receipts=receipt_refs, original_cache_inventory=metadata['cache_bindings'][0],
        original_native_bindings=native_bindings, decoder_source=identity(decoder_path),
        native_ancestry_projection=projection_ref,
        native_ancestry_replay_source=metadata['producer'],
        native_ancestry_ledger_refs=projection['full_native_ledger_refs'],
        native_ancestry_exact_scope=ancestry,
        decoder_environment=dict(python=sys.version, executable=sys.executable,
                                 eccodes_python=eccodes.__version__, eccodes_api=eccodes.codes_get_api_version()),
        fields=fields, counts=dict(parents=960, fields=1920, verified_cache_fields=32,
                                  verified_cache_parents=16, missing_fields=1888,
                                  role_fields=dict(Counter(f['task']['role'] for f in fields)),
                                  variable_fields=dict(Counter(f['range']['short_name'] for f in fields))),
        costs=dict(conservative_selected_body_bytes=all_bytes, verified_cache_body_bytes=cached_bytes,
                   exact_missing_body_bytes=all_bytes-cached_bytes, exact_missing_GETs=len(missing),
                   new_source_requests=0, metadata_body_bytes_already_spent=health['global_costs']['body'],
                   metadata_header_bytes_already_spent=health['global_costs']['header']),
        cache_reuse_qualified=True, native_acquisition_authorized=False,
        fixed_spatial_operator=module.CELL,
        technical_qualification_is_not_historical_publication_or_scientific_adoption=True, **FLAGS)
    write_immutable(output, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--health', type=Path, default=DEFAULT_HEALTH)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = prepare(args.health, args.output)
    print(json.dumps(dict(status=result['status'], counts=result['counts'], costs=result['costs'],
                          output=identity(args.output)), sort_keys=True))


if __name__ == '__main__':
    main()
