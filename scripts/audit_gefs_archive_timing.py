#!/usr/bin/env python3
"""Audit retained GEFS object dates; no network, native decoding or adoption."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import resource
import signal
import sys
import time

from shared_gefs_weather import Evidence, canonical, field_id, need

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CATALOG = dict(path=str(BASE/'shared_history_integration_20261213_r01/gefs.catalog.final.json'),
               bytes=12576309, sha256='4e9d2e33e27aa44545668775703604260db6e133fda50a05d128268f69469421')
MIB = 1024**2
FLAGS = dict(source_adopted=False, input_release_promoted=False,
             historical_publication_proven=False, fitting_authorized=False,
             model_fits_started=0, article_changed=False, network_requests=0,
             raw_native_fields_redecoded_here=0)
URL = re.compile(r'https://noaa-gefs-pds\.s3\.amazonaws\.com/'
                 r'gefs\.(\d{8})/00/atmos/pgrb2ap5/(geavg|gec00)\.t00z\.pgrb2a\.0p50\.f(\d{3})')


def utc(value):
    """Require explicit timezone; compare dates as instants, never strings."""
    need(type(value) is str, 'Missing timestamp')
    try:
        out = (datetime.fromisoformat(value.replace('Z', '+00:00'))
               if re.match(r'^\d{4}-', value) else parsedate_to_datetime(value))
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError('Invalid timestamp') from exc
    need(out.tzinfo is not None and out.utcoffset() is not None, 'Timezone required')
    return out.astimezone(timezone.utc)


def stamp(value):
    return utc(value).isoformat(timespec='seconds').replace('+00:00', 'Z')


def parent_metadata(value):
    need(type(value['size']) is int and value['size'] > 0, 'Invalid parent size')
    etag = value['etag']
    need(type(etag) is str and re.fullmatch(r'"[0-9a-fA-F]{32}(?:-[1-9][0-9]*)?"', etag),
         'Unexpected S3 ETag; no checksum inference allowed')
    return dict(etag=etag, size=value['size'], last_modified=stamp(value['last_modified']),
                multipart_etag=bool(re.search(r'-[1-9][0-9]*"$', etag)))


def headers(value):
    result = {}
    for k, v in value.items():
        key = k.lower().replace('_', '-')
        need(key not in result, 'Conflicting header aliases')
        result[key] = v
    return result


def check_headers(value, parent, start=None, end=None):
    h = headers(value)
    need(h.get('etag') == parent['etag'] and stamp(h.get('last-modified')) == parent['last_modified'],
         'HTTP parent identity differs')
    if start is None:
        need(int(h['content-length']) == parent['size'], 'HEAD parent size differs')
    else:
        need(h.get('content-range') == f"bytes {start}-{end}/{parent['size']}",
             'GET range/parent size differs')
        if h.get('content-length') is not None:
            need(int(h['content-length']) == end-start+1, 'GET body size differs')


def required_fields(catalog):
    records = catalog['records']; result = {}; consumers = {}
    need(catalog['origins'] == sorted(set(catalog['origins'])), 'Origin ordering differs')
    need(set(catalog['views']) == set(catalog['origins']), 'Missing origin views')
    for origin in catalog['origins']:
        view = catalog['views'][origin]
        for role in ('history', 'forecast'):
            indices = view[role+'_rows']
            need(len(indices) == len(set(indices)), 'Duplicate view row')
            for i in indices:
                need(type(i) is int and 0 <= i < len(records), 'Invalid view row')
                x = records[i]; key = (x['core']['weather_issue_date'], x['core']['target_date'])
                for ref in x['source_fields']:
                    fid = ref['field_id']
                    need(fid not in result or result[fid] == (ref, key), 'Catalog field conflict')
                    result[fid] = (ref, key)
                    consumers.setdefault(fid, set()).add((origin, role))
    return result, consumers


def field_record(url, rng, variable, issue, lead, role, expected, consumers):
    m = URL.fullmatch(url)
    need(m is not None and variable in ('APCP', 'SOILW'), 'Unrelated object/variable')
    need(datetime.strptime(m[1], '%Y%m%d').date().isoformat() == issue and int(m[3]) == lead,
         'Object issue or lead differs')
    need(role == {'geavg': 'provider_mean', 'gec00': 'control'}[m[2]], 'Object role differs')
    start, end = rng['start'], rng['end']
    need(type(start) is type(end) is int and 0 <= start <= end, 'Invalid range')
    fid = field_id(url, rng, variable)
    need(fid in expected, 'Unconsumed native field')
    ref, key = expected[fid]
    need(ref['bytes'] == end-start+1 and key[0] == issue, 'Native bytes or issue differs')
    use = sorted(consumers[fid]); first = min(x[0] for x in use)
    return dict(field_id=fid, native_sha256=ref['sha256'], native_bytes=ref['bytes'],
                url=url, start=start, end=end, variable=variable, issue=issue, lead=lead,
                ensemble_role=role, target_date=key[1], earliest_origin=first,
                deadline=first+'T23:59:00Z', consumers=[list(x) for x in use])


def timing(row, parent):
    need(row['end'] < parent['size'], 'Range exceeds parent object')
    issue = utc(row['issue']+'T00:00:00Z'); modified = utc(parent['last_modified'])
    deadline = utc(row['deadline'])
    return dict(modified_before_issue=modified < issue,
                modified_after_deadline=modified > deadline,
                timestamp_margin_seconds=int((deadline-modified).total_seconds()),
                issue_to_modified_seconds=int((modified-issue).total_seconds()))


def historical_basis(retrieval, parent):
    if type(retrieval) is dict:
        if retrieval.get('kind') == 'current_HEAD':
            check_headers(retrieval['response_headers'], parent)
            return 'retained_HEAD_headers_with_inherited_native_generation_verification'
        need(retrieval == dict(kind='retained_bound_parent_identity'), 'Unexpected parent retrieval')
        return 'retained_bound_parent_identity_with_inherited_native_generation_verification'
    need(retrieval == 'current_HEAD', 'Unexpected parent retrieval')
    return 'frozen_parent_record_with_inherited_native_generation_verification'


class Reader(Evidence):
    """Cache only small shared receipts; do not retain 170 MB of decoded JSON."""
    def __init__(self):
        super().__init__(); self.cache = {}

    def checked(self, ref):
        path = ref['path']
        if path in self.cache:
            need(self.refs[path] == ref, 'Conflicting cached identity')
            return self.cache[path]
        value, _ = self.document(path, ref)
        if ref['bytes'] < 65536:
            self.cache[path] = value
        return value


def gather():
    e = Reader(); catalog = e.checked(CATALOG)
    expected, consumers = required_fields(catalog)
    need(len(expected) == 35184 and len(catalog['origins']) == 51, 'Required scope differs')
    scope = e.checked(catalog['scope']); old = e.checked(scope['current_native_closeout'])
    final = e.checked(catalog['final'])
    need(old['status'] == 'PASS_COMPLETE_TECHNICAL_NATIVE_PACKET'
         and final['status'] == 'PASS_TECHNICAL_EXACT_NATIVE_UNION', 'Native acceptance missing')
    inherited = {}
    for ref, wrapped in [(r, True) for r in old['daily_products']]+[(final['daily'], False)]:
        doc = e.checked(ref)
        for daily in doc['days'] if wrapped else doc:
            for f in daily['source_fields']:
                need(f['field_id'] not in inherited, 'Duplicate inherited historical field')
                need(expected[f['field_id']][0] == f, 'Inherited native identity differs')
                inherited[f['field_id']] = f
    need(len(inherited) == 12336, 'Inherited historical domain differs')
    rows = {}; parents = {}

    def add(row, parent, evidence, source, locator, basis):
        fid = row['field_id']; need(fid not in rows, 'Duplicate source field')
        need(row['url'] not in parents or parents[row['url']] == parent, 'Parent metadata conflict')
        parents[row['url']] = parent
        row.update(parent=parent, timing=timing(row, parent), evidence=evidence,
                   source=source, locator=locator, timing_evidence_basis=basis)
        rows[fid] = row

    for manifest_ref in (old['manifest'], final['original_manifest']):
        manifest = e.checked(manifest_ref)
        for i, f in enumerate(manifest['fields']):
            t = f['task']; row = field_record(f['url'], f['range'], f['range']['short_name'],
                t['weather_issue_date'], t['lead_hours'], t['role'], expected, consumers)
            need(row['field_id'] == f['field_id'] and f['field_id'] in inherited,
                 'Manifest/native certificate field mismatch')
            parent = parent_metadata(f['parent']); doc = e.checked(f['parent_record'])
            need(doc['task'] == t and parent_metadata(doc['parent']) == parent,
                 'Retained parent/task mismatch')
            need(f['range'] in doc['ranges'], 'Range absent from parent record')
            if doc['parent_retrieval'] == 'inherited_closed_HEAD':
                head = doc['inherited_head']
                need(head['kind'] == 'QUALIFIED_VIRTUAL_DERIVATION_FROM_CLOSED_HEAD'
                     and head['request']['url'] == row['url']
                     and head['request']['method'] == 'HEAD'
                     and head['response']['status'] == 200
                     and parent_metadata(head['generation']) == parent,
                     'Inherited closed HEAD differs')
                check_headers(head['response']['headers'], parent)
                raw, _ = e.raw(head['ledger']['path'], head['ledger'])
                events = [json.loads(x) for x in raw.splitlines()]
                need(all(head[k] in events for k in ('request', 'response', 'settlement')),
                     'Inherited HEAD events absent from bound ledger')
                basis = 'retained_closed_HEAD_events_with_inherited_native_generation_verification'
            else:
                basis = historical_basis(doc['parent_retrieval'], parent)
            add(row, parent, f['parent_record'], manifest_ref, ['fields', i], basis)
        del manifest

    forecast_assets = {}
    for r in catalog['records']:
        for lin in r['lineage']:
            if lin['role'] == 'forecast':
                forecast_assets[lin['asset']['path']] = lin['asset']

    def forecast_parent(rec, source, locator):
        t = rec['task']
        for j, f in enumerate(rec['fields']):
            row = field_record(t['url'], f['range'], f['variable'], t['issue'],
                               t['lead'], t['role'], expected, consumers)
            d = f['decoded']; payload = f['evidence']['payload']
            need((d['message_sha256'], d['message_bytes']) ==
                 (row['native_sha256'], row['native_bytes']) ==
                 (payload['sha256'], payload['bytes']), 'Forecast native identity differs')
            need(d['issue_date'] == row['issue'] and d['lead_hours'] == row['lead']
                 and d['metadata']['productionStatusOfProcessedData'] == 0,
                 'Forecast native issue/production metadata differs')
            receipt_ref = f['evidence']['receipt']; receipt = e.checked(receipt_ref)
            need(receipt['payload'] == payload, 'Receipt native binding differs')
            request = receipt['request']
            need(request == dict(url=row['url'], byte_start=row['start'], byte_end=row['end']),
                 'Receipt request differs')
            parent = parent_metadata(receipt['archive_object'])
            check_headers(receipt['headers'], parent, row['start'], row['end'])
            add(row, parent, receipt_ref, source, locator+['fields', j],
                'retained_range_GET_headers_and_native_hash')

    for ref in sorted(forecast_assets.values(), key=lambda x: x['path']):
        doc = e.checked(ref)
        if 'records' in doc:
            for i, rec in enumerate(doc['records']):
                forecast_parent(rec, ref, ['records', i])
        else:
            need(doc['status'] == 'complete', 'Supplemental forecast acceptance missing')
            for ref2 in doc['parent_records']:
                forecast_parent(e.checked(ref2), ref2, [])
        del doc
    need(set(rows) == set(expected), 'Required field coverage is incomplete')
    need(len(parents)*2 == len(rows), 'Unexpected parent/variable relation')
    need(Counter(r['variable'] for r in rows.values()) == dict(APCP=17592, SOILW=17592),
         'Variable domain differs')
    # Rehash every consumed document after all joins; no raw native body is reread.
    for ref in list(e.refs.values()):
        e.raw(ref['path'], ref)
    return e, catalog, rows, parents


def csv_bytes(rows, fields):
    buffer = io.StringIO(newline=''); writer = csv.DictWriter(buffer, fieldnames=fields)
    writer.writeheader(); writer.writerows(rows)
    return buffer.getvalue().encode()


def artifacts(catalog, rows, parents):
    parent_rows = []
    grouped = {}
    for row in rows.values():
        grouped.setdefault(row['url'], []).append(row)
    for url in sorted(parents):
        p = parents[url]; rr = grouped[url]
        need({r['variable'] for r in rr} == {'APCP', 'SOILW'}, 'Parent lacks paired variables')
        parent_rows.append(dict(url=url, **p, issue=rr[0]['issue'], lead=rr[0]['lead'],
            ensemble_role=rr[0]['ensemble_role'], earliest_origin=min(r['earliest_origin'] for r in rr),
            modified_after_deadline=any(r['timing']['modified_after_deadline'] for r in rr),
            modified_before_issue=any(r['timing']['modified_before_issue'] for r in rr),
            timestamp_margin_seconds=min(r['timing']['timestamp_margin_seconds'] for r in rr)))
    origin_rows = []
    for origin in catalog['origins']:
        for role in ('history', 'forecast'):
            rr = [r for r in rows.values() if [origin, role] in r['consumers']]
            deadline = utc(origin+'T23:59:00Z')
            origin_rows.append(dict(origin=origin, role=role, native_fields=len(rr),
                parents=len({r['url'] for r in rr}),
                timestamps_after_deadline=sum(utc(r['parent']['last_modified']) > deadline for r in rr),
                minimum_timestamp_margin_seconds=min(int((deadline-utc(r['parent']['last_modified'])).total_seconds()) for r in rr)))
    return parent_rows, origin_rows


def allocated(root):
    return sum(p.lstat().st_blocks*512 for p in [root, *root.rglob('*')])


def compressed_lines(values):
    # The complete relation is large in memory because it retains every consumer.
    # Compress one row at a time within the same 768 MiB process limit.
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', filename='', mtime=0) as stream:
        for value in values:
            stream.write(canonical(value))
    return buffer.getvalue()


def write_output(out, e, catalog, rows, parents, started):
    need(not out.exists() and out.parent.is_dir() and out.parent.resolve() == out.parent,
         'Fresh canonical output directory required')
    pr, origins = artifacts(catalog, rows, parents)
    summary = dict(kind='gefs_archive_object_timing_audit_v1',
        status='PASS_COMPLETE_METADATA_RECONCILIATION', catalog=CATALOG,
        origins=len(catalog['origins']), fields=len(rows), parents=len(parents),
        field_counts_by_variable=dict(Counter(r['variable'] for r in rows.values())),
        fields_by_timing_evidence_basis=dict(Counter(r['timing_evidence_basis'] for r in rows.values())),
        parents_with_multipart_ETag=sum(p['multipart_etag'] for p in parents.values()),
        fields_modified_after_earliest_deadline=sum(r['timing']['modified_after_deadline'] for r in rows.values()),
        fields_modified_before_issue=sum(r['timing']['modified_before_issue'] for r in rows.values()),
        minimum_timestamp_margin_seconds=min(r['timing']['timestamp_margin_seconds'] for r in rows.values()),
        maximum_issue_to_modified_seconds=max(r['timing']['issue_to_modified_seconds'] for r in rows.values()),
        input_documents=len(e.refs), bytes_read=e.bytes,
        inherited_historical_native_fields=12336, forecast_native_hashes_matched=22848,
        distinct_historical_view_fields=13136, distinct_forecast_view_fields=22848,
        overlap_history_forecast_fields=800,
        object_timestamp_evidence_complete=True,
        historical_public_permissions_proven=False, first_publication_proven=False,
        exact_deployed_executable_proven=False,
        timestamp_interpretation='S3 creation/last-modification metadata; not first public availability. Multipart initiation exception retained.',
        producer_source=dict(path=str(Path(__file__).resolve()), bytes=Path(__file__).stat().st_size,
                             sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
        finished_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.monotonic()-started,
        **FLAGS)
    if summary['fields_modified_after_earliest_deadline'] or summary['fields_modified_before_issue']:
        summary['status'] = 'REVIEW_COMPLETE_METADATA_TIMING_ANOMALIES'
    data = {
        'fields.jsonl.gz': compressed_lines(rows[k] for k in sorted(rows)),
        'input_references.json.gz': gzip.compress(canonical(sorted(e.refs.values(), key=lambda x:x['path'])), mtime=0),
        'parents.csv.gz': gzip.compress(csv_bytes(pr, list(pr[0])), mtime=0),
        'origins.csv': csv_bytes(origins, list(origins[0])),
    }
    summary['artifacts'] = [dict(path=str(out/name), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
                            for name, raw in sorted(data.items())]
    data['summary.json'] = canonical(summary)
    need(sum(len(x) for x in data.values()) + allocated(out.parent) < 16*MIB,
         '16 MiB evidence subdirectory cap exceeded')
    out.mkdir(mode=0o700)
    for name, raw in data.items():
        p = out/name
        with p.open('xb') as f:
            f.write(raw)
        p.chmod(0o600)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-directory', type=Path, required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (768*MIB, 768*MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (180, 180))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16*MIB, 16*MIB))
    signal.alarm(300)
    def guard(event, arguments):
        need(not event.startswith(('socket.', 'subprocess.', 'os.exec', 'os.spawn')),
             'Audit cannot use network or child processes')
    sys.addaudithook(guard)
    started = time.monotonic(); e, catalog, rows, parents = gather()
    print(json.dumps(write_output(args.output_directory, e, catalog, rows, parents, started), sort_keys=True))


if __name__ == '__main__':
    main()
