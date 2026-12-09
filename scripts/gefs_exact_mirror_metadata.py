#!/usr/bin/env python3
"""Two body-free HEADs for one exact GEFS object at NOAA's advertised mirror.

This separately named diagnostic cannot fetch native data or resume a collector.
The default is offline. Failed or interrupted execution consumes this one-time
opportunity; the exclusive ledger cannot be reset by executing the command again.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import gefs_exact_parent_diagnostic as h

ROOT = h.RUNTIME / 'mirror_metadata'
BASE = 'https://storage.googleapis.com/gfs-ensemble-forecast-system/'
URLS = (BASE+h.KEY, BASE+h.KEY+'.idx')
PROVIDER_DOCUMENT = 'https://www.noaa.gov/sites/default/files/2023-08/NWS_NODD_Google_GEFS_OfficeHours_Notes.pdf'
LIMIT = 2*1024**2


def plan():
    return {'kind': 'gefs_exact_google_mirror_metadata_plan', 'urls': list(URLS),
            'provider_document': PROVIDER_DOCUMENT,
            'method': 'HEAD', 'maximum_wire_attempts': 2, 'body_allowance_bytes': 0,
            'maximum_retained_bytes': LIMIT, 'minimum_free_bytes': h.RESERVE,
            'timeout_seconds': 30, 'redirects': False, 'retries': False,
            'native_download': False, 'collector_resumption': False,
            'source_adoption': False, 'model_fitting': False}


def execute(root=ROOT, opener=None):
    root = Path(root)
    auth = h.read(root/'authorization.json')
    h.require(auth['plan'] == plan() and auth['source'] == h.identity(Path(__file__))
              and auth['helper'] == h.identity(Path(h.__file__))
              and auth['root_review_approved'] is True, 'Frozen reviewed mirror metadata authorization required')
    native = h.read(h.checked(auth['native_acquisition']))
    audit = h.read(h.checked(auth['native_audit']))
    h.require(native['status'] == 'complete' and native['transport_clean'] is True
              and native['combined_request_attempts'] == 57328
              and native['combined_source_body_bytes'] == 309549904
              and audit['status'] == 'quarantined' and audit['derived_ranges'] == [],
              'Expected settled original diagnostic with no recovered fields')
    for row in auth['protected']:
        h.checked(row)
    limits = h.read(h.CAMPAIGN/'sources/gefs_remaining_origins_20261208.json')['resource_limits']
    h.require(native['combined_request_attempts']+2 <= limits['maximum_total_attempts']
              and native['combined_source_body_bytes'] <= limits['source_body_bytes'],
              'Original combined lifetime bounds exceeded')
    h.free_guard(root)
    h.require(sum(p.stat().st_size for p in root.rglob('*') if p.is_file())+65536 <= LIMIT,
              'Mirror metadata retention allowance insufficient')
    ledger = root/'requests.jsonl'
    with ledger.open('xb') as stream:
        stream.flush(); os.fsync(stream.fileno())
    h.append(ledger, {'event': 'execution_reserved', 'maximum_attempts': 2, 'body_allowance_bytes': 0})
    rows, error = [], None
    old_urls = h.URLS
    try:
        # Reuse the qualified no-body/no-redirect HEAD routine with this exact
        # immutable pair. The process-local allowlist is restored on every exit.
        h.URLS = URLS
        client = h.public_opener() if opener is None else opener
        for url in URLS:
            rows.append(h.head_once(url, client, ledger))
    except BaseException as caught:
        error = {'error_type': type(caught).__name__, 'message': str(caught)}
    finally:
        h.URLS = old_urls
    unchanged = all(h.identity(row['path']) == row for row in auth['protected'])
    events = [json.loads(line) for line in ledger.read_text().splitlines()]
    attempts = sum(row['event'] == 'request_started' for row in events)
    value = {'kind': 'gefs_exact_google_mirror_metadata_receipt',
             'status': 'complete' if error is None else 'failed', 'finished_utc': h.now(),
             'source': h.identity(Path(__file__)), 'authorization': h.identity(root/'authorization.json'),
             'ledger': h.identity(ledger), 'objects': rows, 'error': error,
             'wire_attempts': attempts, 'lifetime_reserved_attempts': 2,
             'body_bytes_observed': 0, 'body_bytes_charged': 0,
             'combined_request_attempts': native['combined_request_attempts']+attempts,
             'combined_attempts_conservative_bound': native['combined_request_attempts']+2,
             'combined_source_body_bytes': native['combined_source_body_bytes'],
             'protected_unchanged': unchanged, 'native_fields_qualified': False,
             'collector_resumption': False, 'source_adoption': False, 'model_fits_started': 0}
    h.immutable(root/'receipt.json', value)
    h.require(unchanged, 'Original evidence changed during mirror diagnostic')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    result = execute() if args.execute else plan()
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if result.get('status') == 'failed' else 0


if __name__ == '__main__':
    raise SystemExit(main())
