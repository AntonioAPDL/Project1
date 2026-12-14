#!/usr/bin/env python3
"""Independent retained-metadata replay. Imports no audit producer or model code."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time

MIB = 1024**2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('summary', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (768*MIB, 768*MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (180, 180)); signal.alarm(300)
    def guard(event, arguments):
        assert not event.startswith(('socket.', 'subprocess.', 'os.exec', 'os.spawn'))
        if event == 'open':
            mode, flags = arguments[1:3]
            assert mode is None or not any(c in mode for c in 'wax+')
            assert not flags & (1 | 2 | 64 | 512 | 1024)
    sys.addaudithook(guard)
    start = time.monotonic(); count = 0; total = 0; small = {}

    def raw(path, ref=None):
        nonlocal count, total
        p = Path(path); s = p.lstat()
        assert p.is_absolute() and p.resolve() == p and stat.S_ISREG(s.st_mode)
        assert s.st_nlink == 1 and s.st_size <= 32*MIB
        data = p.read_bytes(); z = p.stat()
        assert (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) == (
            z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns)
        identity = dict(path=str(p), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        assert ref is None or identity == ref
        total += len(data); count += 1; assert total <= 512*MIB
        return data, identity

    summary_raw, summary_ref = raw(args.summary)
    s = json.loads(summary_raw)
    for k in ('source_adopted', 'input_release_promoted', 'historical_publication_proven',
              'fitting_authorized', 'article_changed', 'historical_public_permissions_proven',
              'first_publication_proven', 'exact_deployed_executable_proven'):
        assert s[k] is False
    assert s['model_fits_started'] == s['network_requests'] == s['raw_native_fields_redecoded_here'] == 0
    artifacts = {}
    for ref in s['artifacts']:
        assert Path(ref['path']).parent == args.summary.parent
        data, _ = raw(ref['path'], ref); artifacts[Path(ref['path']).name] = data
    refs = json.loads(gzip.decompress(artifacts['input_references.json.gz']))
    references = {r['path']: r for r in refs}; assert len(refs) == len(references) == s['input_documents']
    for ref in refs:
        data, _ = raw(ref['path'], ref)
        if len(data) < 65536: small[ref['path']] = data
    raw(s['producer_source']['path'], s['producer_source'])

    def document(ref):
        assert references[ref['path']] == ref
        if ref['path'] in small: return json.loads(small[ref['path']])
        return json.loads(raw(ref['path'], ref)[0])

    def utc(value):
        d = datetime.fromisoformat(value.replace('Z', '+00:00')) if re.match(r'^\d{4}-', value) else parsedate_to_datetime(value)
        assert d.tzinfo is not None and d.utcoffset() is not None
        return d.astimezone(timezone.utc)

    def normalized(parent):
        return dict(etag=parent['etag'], size=parent['size'],
                    last_modified=utc(parent['last_modified']).isoformat(timespec='seconds').replace('+00:00', 'Z'),
                    multipart_etag=bool(re.search(r'-[1-9][0-9]*"$', parent['etag'])))

    c = document(s['catalog']); expected = {}; uses = defaultdict(set)
    for origin in c['origins']:
        for role in ('history', 'forecast'):
            for i in c['views'][origin][role+'_rows']:
                rec = c['records'][i]
                for ref in rec['source_fields']:
                    fid = ref['field_id']; entry = (ref, rec['core']['weather_issue_date'], rec['core']['target_date'])
                    assert fid not in expected or expected[fid] == entry
                    expected[fid] = entry; uses[fid].add((origin, role))
    relation = {}; origin_totals = {}; groups = defaultdict(list)
    with gzip.GzipFile(fileobj=io.BytesIO(artifacts['fields.jsonl.gz'])) as stream:
        n = 0
        for line in stream:
            n += len(line); assert n <= 192*MIB
            row = json.loads(line); fid = row['field_id']; assert fid not in relation
            # Validate the long consumer list immediately, then discard it.
            # Share reference objects rather than retaining 35,184 path copies.
            field_uses = uses.pop(fid)
            assert row['consumers'] == [list(x) for x in sorted(field_uses)]
            first = min(x[0] for x in field_uses)
            assert row['earliest_origin'] == first and row['deadline'] == first+'T23:59:00Z'
            row['url'] = sys.intern(row['url'])
            for origin, role in field_uses:
                acc = origin_totals.setdefault((origin, role), dict(count=0, parents=set(), late=0, margin=None))
                margin = int((utc(origin+'T23:59:00Z')-utc(row['parent']['last_modified'])).total_seconds())
                acc['count'] += 1; acc['parents'].add(row['url']); acc['late'] += margin < 0
                acc['margin'] = margin if acc['margin'] is None else min(acc['margin'], margin)
            del row['consumers']
            for key in ('source', 'evidence'):
                assert row[key] == references[row[key]['path']]
                row[key] = references[row[key]['path']]
            groups[row['source']['path']].append(fid)
            # Keep compact row bytes until their source document is checked.
            # Source manifests and all expanded JSON rows must not coexist.
            relation[fid] = gzip.compress(json.dumps(row,separators=(',',':')).encode(),mtime=0)
    assert not uses
    assert len(expected) == len(relation) == s['fields'] == 35184 and set(expected) == set(relation)
    source_classes = Counter(); parent_rows = {}; parent_details = {}; timing_margin = []; delay = []
    late = early = 0
    for path, rows in groups.items():
        source = document(references[path])
        for key in rows:
            row = json.loads(gzip.decompress(relation.pop(key)))
            fid = row['field_id']; ref, issue, target = expected[fid]
            assert row['source'] == references[path]
            item = source
            for key in row['locator']: item = item[key]
            rng = item['range']
            url = row['url']
            assert hashlib.sha256(json.dumps([url, rng['start'], rng['end'], row['variable']],
                separators=(',', ':')).encode()).hexdigest() == fid
            assert row['start'] == rng['start'] and row['end'] == rng['end']
            assert row['native_bytes'] == ref['bytes'] == row['end']-row['start']+1
            assert row['native_sha256'] == ref['sha256']
            assert row['issue'] == issue and row['target_date'] == target
            evidence = document(row['evidence']); p = row['parent']
            if 'decoded' in item:
                decoded = item['decoded']; payload = item['evidence']['payload']
                parent_record = source
                for key2 in row['locator'][:-2]: parent_record = parent_record[key2]
                t = parent_record['task']
                assert (row['issue'], row['lead'], row['ensemble_role'], url) == (t['issue'], t['lead'], t['role'], t['url'])
                assert row['variable'] == item['variable'] == decoded['variable']
                assert decoded['issue_date'] == issue and decoded['lead_hours'] == row['lead']
                assert decoded['metadata']['productionStatusOfProcessedData'] == 0
                assert row['evidence'] == item['evidence']['receipt']
                assert payload == evidence['payload']
                assert decoded['message_sha256'] == payload['sha256'] == ref['sha256']
                assert decoded['message_bytes'] == payload['bytes'] == ref['bytes']
                assert p == normalized(evidence['archive_object'])
                req = evidence['request']; assert req == dict(url=url, byte_start=row['start'], byte_end=row['end'])
                h = {k.lower().replace('_', '-'):v for k,v in evidence['headers'].items()}
                assert h['etag'] == p['etag'] and utc(h['last-modified']) == utc(p['last_modified'])
                assert h['content-range'] == f"bytes {row['start']}-{row['end']}/{p['size']}"
                basis = 'retained_range_GET_headers_and_native_hash'
            else:
                assert item['field_id'] == fid and item['url'] == url
                t = item['task']
                assert (row['issue'], row['lead'], row['ensemble_role'], url) == (t['weather_issue_date'], t['lead_hours'], t['role'], t['url'])
                assert row['variable'] == rng['short_name']
                assert row['evidence'] == item['parent_record']
                assert evidence['task'] == item['task']
                assert rng in evidence['ranges'] and p == normalized(item['parent']) == normalized(evidence['parent'])
                retrieval = evidence['parent_retrieval']
                if isinstance(retrieval, dict) and retrieval['kind'] == 'current_HEAD':
                    h = {k.lower():v for k,v in retrieval['response_headers'].items()}
                    assert h['etag'] == p['etag'] and int(h['content-length']) == p['size']
                    assert utc(h['last-modified']) == utc(p['last_modified'])
                    basis = 'retained_HEAD_headers_with_inherited_native_generation_verification'
                elif retrieval == {'kind':'retained_bound_parent_identity'}:
                    basis = 'retained_bound_parent_identity_with_inherited_native_generation_verification'
                elif retrieval == 'inherited_closed_HEAD':
                    head = evidence['inherited_head']; assert p == normalized(head['generation'])
                    events = [json.loads(x) for x in raw(head['ledger']['path'], head['ledger'])[0].splitlines()]
                    assert all(head[k] in events for k in ('request', 'response', 'settlement'))
                    assert head['request']['url'] == url and head['response']['status'] == 200
                    h = {k.lower():v for k,v in head['response']['headers'].items()}
                    assert h['etag'] == p['etag'] and int(h['content-length']) == p['size']
                    assert utc(h['last-modified']) == utc(p['last_modified'])
                    basis = 'retained_closed_HEAD_events_with_inherited_native_generation_verification'
                else:
                    assert retrieval == 'current_HEAD'
                    basis = 'frozen_parent_record_with_inherited_native_generation_verification'
            assert row['timing_evidence_basis'] == basis; source_classes[basis] += 1
            assert url not in parent_rows or parent_rows[url] == p
            parent_rows[url] = p
            assert row['end'] < p['size']
            margin = int((utc(row['deadline'])-utc(p['last_modified'])).total_seconds())
            lag = int((utc(p['last_modified'])-utc(issue+'T00:00:00Z')).total_seconds())
            assert row['timing'] == dict(modified_before_issue=lag<0, modified_after_deadline=margin<0,
                timestamp_margin_seconds=margin, issue_to_modified_seconds=lag)
            late += margin<0; early += lag<0; timing_margin.append(margin); delay.append(lag)
            detail = parent_details.setdefault(url, dict(**p, issue=issue, lead=row['lead'],
                ensemble_role=row['ensemble_role'], earliest_origin=row['earliest_origin'],
                modified_after_deadline=False, modified_before_issue=False, timestamp_margin_seconds=margin))
            detail['earliest_origin'] = min(detail['earliest_origin'],row['earliest_origin'])
            detail['modified_after_deadline'] |= margin<0; detail['modified_before_issue'] |= lag<0
            detail['timestamp_margin_seconds'] = min(detail['timestamp_margin_seconds'],margin)
    assert not relation and len(parent_rows) == s['parents'] == 17592
    assert dict(source_classes) == s['fields_by_timing_evidence_basis']
    assert late == s['fields_modified_after_earliest_deadline']
    assert early == s['fields_modified_before_issue']
    assert min(timing_margin) == s['minimum_timestamp_margin_seconds']
    assert max(delay) == s['maximum_issue_to_modified_seconds']
    assert sum(p['multipart_etag'] for p in parent_rows.values()) == s['parents_with_multipart_ETag']
    parents = list(csv.DictReader(io.StringIO(gzip.decompress(artifacts['parents.csv.gz']).decode())))
    assert len(parents) == len({x['url'] for x in parents}) == len(parent_rows)
    for row in parents:
        assert row == dict(url=row['url'], **{k:str(v) for k,v in parent_details[row['url']].items()})
    origins = list(csv.DictReader(io.StringIO(artifacts['origins.csv'].decode())))
    assert len(origins) == len({(x['origin'],x['role']) for x in origins}) == 102
    for row in origins:
        origin, role = row['origin'], row['role']
        acc = origin_totals[(origin, role)]
        assert int(row['native_fields']) == acc['count']
        assert int(row['parents']) == len(acc['parents'])
        assert int(row['timestamps_after_deadline']) == acc['late']
        assert int(row['minimum_timestamp_margin_seconds']) == acc['margin']
    print(json.dumps(dict(status='PASS_INDEPENDENT_METADATA_TIMING_REPLAY', summary=summary_ref,
        input_documents_hashed=len(refs), fields=len(expected), parents=len(parent_rows),
        origin_role_rows=len(origins), fields_after_deadline=late, fields_before_issue=early,
        actual_file_reads=count, bytes_read=total, elapsed_seconds=time.monotonic()-start,
        source_adopted=False, input_release_promoted=False, model_fits_started=0,
        network_requests=0, article_changed=False), sort_keys=True))


if __name__ == '__main__': main()
