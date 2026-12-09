#!/usr/bin/env python3
"""Two finite, body-free HEADs for the one retained GEFS index/parent mismatch.

This is a separate diagnostic, not an amendment of the stopped collector.
No model fitting, source adoption, automatic retry or collector resumption.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener
import xml.etree.ElementTree as ET

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
CAMPAIGN = BASE / 'gefs_remaining_origins_20261208_r01'
RECOVERY = BASE / 'gefs_recovery_20261208_r01'
RUNTIME = BASE / 'gefs_parent_recovery_20261209_r01'
KEY = 'gefs.20211004/00/atmos/pgrb2ap5/gep15.t00z.pgrb2a.0p50.f588'
PARENT = 'https://noaa-gefs-pds.s3.amazonaws.com/' + KEY
URLS = (PARENT, PARENT + '.idx')
RESERVE = 30 * 1024**3
TIMEOUT = 30
MAX_PARENT = 16 * 1024**2


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def identity(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink(), 'Bound regular file required')
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    return json.loads(Path(path).read_bytes())


def immutable(path, value):
    raw = canonical(value)
    if path.exists():
        require(path.read_bytes() == raw, 'Existing immutable diagnostic differs')
        return
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def checked(record):
    require(identity(record['path']) == record, 'Bound evidence changed: ' + record['path'])
    return Path(record['path'])


def alive(pid):
    if type(pid) is not int or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = Path('/proc') / str(pid) / 'stat'
    return not (stat.exists() and stat.read_text().split(') ', 1)[1].startswith('Z '))


def free_guard(root):
    require(shutil.disk_usage(root).free >= RESERVE, '30 GiB free-space reserve required')


def evidence():
    cfg = read(CAMPAIGN / 'sources/gefs_remaining_origins_20261208.json')
    origin = next(r for r in cfg['origins'] if r['study_origin'] == '2021-10-05')
    invpath = checked(origin['inventory']); inv = read(invpath)
    freeze = read(CAMPAIGN / 'source_freeze.json')
    for row in freeze['sources']:
        checked(row['original']); checked(row['frozen'])
    controller = read(RECOVERY / 'controller_final_receipt.json')
    require(controller['status'] == 'failed' and controller['collector_progress']['error'] ==
            'Native range outside parent/field cap', 'Expected retained structural stop')
    for name in ('controller_pid', 'child_pid'):
        require(not alive(controller[name]), 'Original controller or child remains active')
    phase = read(RECOVERY / 'controller_indices.receipt.json')
    require(phase['pending_requests'] == 0 and phase['lifetime_counters_after']['uncertain_bytes'] == 0,
            'Original request accounting must be settled')
    ledger = identity(CAMPAIGN / 'requests.jsonl')
    require(ledger == phase['ledger_after'], 'Original ledger no longer matches failed phase receipt')
    cachekey = hashlib.sha256(json.dumps([PARENT + '.idx', None, None]).encode()).hexdigest()
    cachepath = CAMPAIGN / 'origin=2021-10-05/responses' / (cachekey + '.json')
    cache = read(cachepath)
    require(cache['request'] == {'url': PARENT+'.idx', 'byte_start': None, 'byte_end': None},
            'Unexpected retained index request')
    idxpath = checked(cache['payload'])
    require(cache['archive_object'] == inv['objects'][KEY+'.idx'], 'Cached index/inventory differ')
    pages = []
    for page in inv['pages']:
        p = checked(page['identity'])
        tree = ET.fromstring(p.read_bytes())
        found = {c.findtext('{*}Key'): c for c in tree.findall('{*}Contents')}
        if KEY in found:
            for key in (KEY, KEY+'.idx'):
                cell = found[key]
                observed = {'size': int(cell.findtext('{*}Size')), 'etag': cell.findtext('{*}ETag'),
                            'last_modified': cell.findtext('{*}LastModified')}
                require(observed == inv['objects'][key], 'Raw XML and extracted inventory differ')
            pages.append(page['identity'])
    require(len(pages) == 1, 'Exact XML parent/index pair required')
    protected = [identity(invpath), identity(cachepath), identity(idxpath), ledger,
                 identity(CAMPAIGN/'source_freeze.json'), identity(RECOVERY/'source_binding.json'),
                 identity(RECOVERY/'controller_final_receipt.json'), identity(RECOVERY/'controller_indices.receipt.json'),
                 *pages]
    return {'protected': protected, 'archive_objects': {k: inv['objects'][k] for k in (KEY, KEY+'.idx')},
            'inherited_counters': phase['lifetime_counters_after'],
            'original_limits': cfg['resource_limits'], 'source_eligibility': 'UNKNOWN'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def public_opener():
    # No environment proxies, cookies, password manager, netrc or retry adapter.
    return build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context()), NoRedirect())


def append(ledger, value):
    with ledger.open('ab') as stream:
        stream.write(json.dumps({'at_utc': now(), **value}, sort_keys=True).encode() + b'\n')
        stream.flush(); os.fsync(stream.fileno())


def head_once(url, opener, ledger):
    require(url in URLS, 'Only the exact registered parent/index HEADs are permitted')
    append(ledger, {'event': 'request_started', 'method': 'HEAD', 'url': url, 'body_allowance': 0,
                    'timeout_seconds': TIMEOUT, 'retry': False})
    response = None
    try:
        request = Request(url, method='HEAD', headers={'Accept-Encoding': 'identity',
            'User-Agent': 'Project1-exact-object-HEAD-diagnostic/1.0'})
        response = opener.open(request, timeout=TIMEOUT)
        status = response.status
        headers = {k: response.headers.get(k) for k in
                   ('Content-Length', 'ETag', 'Last-Modified', 'Content-Encoding', 'Date')}
        append(ledger, {'event': 'response_headers', 'url': url, 'status': status, 'headers': headers})
        require(status == 200, 'Exact HEAD must return HTTP200 without redirects')
        require(response.geturl() == url, 'HEAD response URL changed')
        require(headers['Content-Encoding'] in (None, 'identity'), 'Unexpected HEAD content encoding')
        size = int(headers['Content-Length'])
        require(size > 0 and bool(headers['ETag']), 'HEAD requires positive size and ETag')
        stamp = parsedate_to_datetime(headers['Last-Modified'])
        require(stamp.tzinfo is not None, 'HEAD requires dated Last-Modified')
        return {'url': url, 'method': 'HEAD', 'status': status, 'headers': headers,
                'size': size, 'body_bytes_read': 0,
                'last_modified_utc': stamp.astimezone(timezone.utc).isoformat()}
    except BaseException as error:
        if isinstance(error, HTTPError):
            response = error
        append(ledger, {'event': 'request_error', 'url': url, 'error_type': type(error).__name__})
        raise
    finally:
        if response is not None:
            response.close()
        append(ledger, {'event': 'request_settled', 'method': 'HEAD', 'url': url,
                        'body_bytes_observed': 0, 'body_bytes_charged': 0, 'uncertain_body_bytes': 0})


def compare_pair(manifest, results):
    require([r['url'] for r in results] == list(URLS), 'Both ordered HEAD results required')
    compared = []
    for result, key in zip(results, (KEY, KEY+'.idx')):
        old = manifest['archive_objects'][key]
        current = {'size': result['size'], 'etag': result['headers']['ETag'],
                   'last_modified_utc': result['last_modified_utc']}
        old_stamp = datetime.fromisoformat(old['last_modified'].replace('Z', '+00:00')).isoformat()
        same = current == {'size': old['size'], 'etag': old['etag'], 'last_modified_utc': old_stamp}
        compared.append({'key': key, 'matches_frozen_inventory': same, 'frozen': old, 'current_head': current})
    rawpath = next(Path(r['path']) for r in manifest['protected'] if r['path'].endswith('.idx'))
    entries = [line.split(':') for line in rawpath.read_text().splitlines()]
    ranges = []
    for variable, level in (('SOILW', '0-0.1 m below ground'), ('APCP', 'surface')):
        selected = [i for i, row in enumerate(entries) if (row[3], row[4]) == (variable, level)]
        require(len(selected) == 1 and selected[0]+1 < len(entries), 'Unique retained target index required')
        i = selected[0]; start, end = int(entries[i][1]), int(entries[i+1][1])-1
        ranges.append({'short_name': variable, 'start': start, 'end': end, 'bytes': end-start+1,
            'within_original_two_mib_field_cap': 0 < end-start+1 <= 2*1024**2,
            'within_current_head_parent_size': 0 <= start <= end < results[0]['size']})
    return {'objects': compared, 'retained_index_ranges': ranges,
            'retained_index_range_parent_mismatch': any(not r['within_current_head_parent_size'] for r in ranges),
            'parent_contents_examined': False, 'actual_truncation_proven': False}


def prepare(root):
    root.mkdir(parents=True, exist_ok=True); free_guard(root)
    source = root/'sources'; source.mkdir(exist_ok=True)
    entry = source/Path(__file__).name
    raw = Path(__file__).read_bytes()
    if entry.exists():
        require(entry.read_bytes() == raw, 'Diagnostic source already frozen differently')
    else:
        with entry.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    manifest = {'kind': 'gefs_exact_parent_head_authorization', 'schema_version': 1,
        'decision': 'Owner delegated bounded preparation decisions; root assigned this exact diagnostic',
        'requests': [{'url': u, 'method': 'HEAD'} for u in URLS],
        'maximum_wire_attempts': 2, 'response_body_allowance': 0,
        'timeout_seconds_per_request': TIMEOUT, 'automatic_retries': 0, 'redirects': False,
        'minimum_free_bytes': RESERVE, 'maximum_retained_diagnostic_bytes': 2*1024**2,
        'collector_resumption': False, 'source_adoption': False, 'model_fitting': False,
        'source': identity(entry), **evidence()}
    immutable(root/'authorization.json', manifest)
    return manifest


def execute(root, opener=None):
    manifest = read(root/'authorization.json')
    require(Path(__file__).resolve() == checked(manifest['source']).resolve(), 'Run the frozen diagnostic source')
    require(manifest['requests'] == [{'url': u, 'method': 'HEAD'} for u in URLS]
            and manifest['maximum_wire_attempts'] == 2 and manifest['response_body_allowance'] == 0,
            'Diagnostic authorization differs')
    for record in manifest['protected']:
        checked(record)
    current = evidence()
    require(current == {k: manifest[k] for k in current}, 'Original evidence or counters changed')
    free_guard(root)
    ledger = root/'requests.jsonl'
    # Crash/relaunch cannot grant two fresh attempts.
    with ledger.open('xb') as stream:
        stream.flush(); os.fsync(stream.fileno())
    results, failure = [], None
    try:
        for url in URLS:
            free_guard(root)
            results.append(head_once(url, public_opener() if opener is None else opener, ledger))
    except Exception as error:
        failure = {'error_type': type(error).__name__, 'message': str(error)}
    events = [json.loads(line) for line in ledger.read_text().splitlines()]
    starts = [r for r in events if r['event'] == 'request_started']
    protected_unchanged = all(identity(r['path']) == r for r in manifest['protected'])
    receipt = {'kind': 'gefs_exact_parent_head_diagnostic', 'finished_utc': now(),
        'status': 'complete' if failure is None else 'failed', 'error': failure,
        'authorization': identity(root/'authorization.json'), 'source': manifest['source'],
        'ledger': identity(ledger), 'responses': results, 'wire_attempts': len(starts),
        'body_bytes_observed': 0, 'body_bytes_charged': 0, 'uncertain_body_bytes': 0,
        'protected_unchanged': protected_unchanged, 'inherited_counters': manifest['inherited_counters'],
        'combined_request_attempts': manifest['inherited_counters']['request_attempts'] + len(starts),
        'combined_source_body_bytes': manifest['inherited_counters']['bytes'],
        'future_resumption_must_inherit_diagnostic_counters': True,
        'source_adoption': False, 'collector_resumption': False, 'model_fits_started': 0}
    if len(results) == 2 and 'archive_objects' in manifest and manifest['archive_objects']:
        receipt['pair_comparison'] = compare_pair(manifest, results)
    require(protected_unchanged, 'Original protected evidence changed during diagnostic')
    require(sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) <= 2*1024**2,
            'Diagnostic retained allowance exceeded')
    immutable(root/'head_receipt.json', receipt)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('plan', 'prepare', 'head'), nargs='?', default='plan')
    parser.add_argument('--runtime', type=Path, default=RUNTIME)
    args = parser.parse_args(argv)
    require(args.runtime.resolve() == RUNTIME, 'Only the isolated registered runtime is permitted')
    if args.phase == 'plan':
        value = {'requests': [{'url': u, 'method': 'HEAD'} for u in URLS],
                 'maximum_wire_attempts': 2, 'body_allowance': 0, 'model_fits_started': 0}
    elif args.phase == 'prepare':
        value = prepare(args.runtime)
    else:
        value = execute(args.runtime)
    print(json.dumps(value, indent=2, sort_keys=True))
    return 0 if value.get('status') != 'failed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
