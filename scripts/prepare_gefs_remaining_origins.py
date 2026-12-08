#!/usr/bin/env python3
"""Prepare the 50 remaining GEFS paths, with an independently bounded index phase.

No network occurs by default. Indices establish exact selected-field byte costs;
native extraction requires their complete immutable manifest. This produces
numerical candidates only, never adopted model inputs or publication evidence.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import prepare_gefs_prior_cycle_release as old
import prepare_gefs_pooled_transport as pooled

prior, legacy, daily, metadata = old.prior, old.legacy, old.daily, old.metadata
ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'config/gefs_remaining_origins_20261208.json'
LATE_INDEX = 'gefs.20210221/00/atmos/pgrb2ap5/gep24.t00z.pgrb2a.0p50.f114.idx'
CONTRACT = prior.CONTRACT


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def identity(path):
    return metadata.identity(Path(path))


def read(path):
    return old.read_json(path)


def checked(record):
    path = Path(record['path'])
    require(path.is_absolute() and not path.is_symlink() and path.is_file(), 'Invalid bound regular file')
    old.checked_identity(record)
    return path


def load_config(path):
    cfg = read(path)
    require(type(cfg.get('schema_version')) is int and cfg['schema_version'] == 1
            and cfg.get('kind') == 'gefs_remaining_origins_preparation',
            'Unexpected remaining-origins configuration')
    limits = cfg['resource_limits']
    caps = {'source_body_bytes': 40_000_000_000, 'index_body_bytes': 1_100_000_000,
            'retained_bytes': 40 * 1024**3, 'workers': 1,
            'maximum_attempts_per_request': 2, 'maximum_total_attempts': 1_041_600}
    for key, maximum in caps.items():
        require(type(limits[key]) is int and 0 < limits[key] <= maximum, 'Invalid bounded limit: '+key)
    require(type(limits['minimum_free_bytes']) is int and limits['minimum_free_bytes'] >= 30 * 1024**3,
            'At least 30 GiB free reserve is required')
    require(cfg['permissions'] == {'index_preparation': True,
        'native_preparation_only_after_frozen_index_manifest': True, 'source_adoption': False,
        'first_publication_assumption': False, 'model_fitting': False,
        'reference_replacement': False, 'article_changes': False}, 'Unexpected preparation permissions')
    canonical_cfg = read(checked(cfg['canonical_origins']))
    dates = [row['date'] for row in canonical_cfg['origins']]
    require(len(dates) == 51 and dates == sorted(set(dates)), 'Expected the registered 51-origin calendar')
    origins = [row['study_origin'] for row in cfg['origins']]
    require(origins == [day for day in dates if day != '2021-01-23'], 'Remaining calendar differs')
    parent = read(checked(cfg['prior_inventory_receipt']))
    require(parent['status'] == 'complete' and parent['completed_origins'] == 51, 'Incomplete parent inventory')
    bindings = {row['study_origin']: row['inventory'] for row in parent['origins']}
    pilot = read(checked(cfg['preserved_pilot']))
    require(pilot['study_origin'] == '2021-01-23' and pilot['status'] == 'complete'
            and pilot['complete_28_day_path'] is True and pilot['all31_means_qualified'] is True
            and pilot['source_recipe_adopted'] is False, 'The original pilot must remain complete and unchanged')
    for name in ('native_points', 'daily_members', 'daily_means'):
        checked(pilot[name])
    exception = cfg['auxiliary_index_reconstruction']
    require(exception.get('approved') is True and exception.get('key') == LATE_INDEX
            and exception.get('origin') == '2021-02-22'
            and exception.get('scope') == 'single_late_auxiliary_index_only'
            and exception.get('first_publication_proven') is False
            and exception.get('source_eligibility') == 'UNKNOWN', 'Unexpected auxiliary-index exception')
    for key in ('requires_unchanged_parent_inventory_identity', 'requires_parent_timestamp_before_cutoff',
                'requires_decoded_native_issue_member_lead_parameter'):
        require(exception.get(key) is True, 'Auxiliary-index safeguards cannot be removed')
    inventories = {}
    for row in cfg['origins']:
        origin = row['study_origin']
        require(row['inventory'] == bindings[origin], 'Inventory differs from immutable parent binding')
        inv = old.validate_inventory(read(checked(row['inventory'])), origin)
        require(inv['all_required_objects_present'], 'Missing inventoried object')
        late = inv['retained_timestamp_after_information_cutoff']
        require(not late or origin == '2021-02-22' and late == [LATE_INDEX], 'Unapproved late object/index')
        for key in late:
            parent_stamp = datetime.fromisoformat(inv['objects'][key[:-4]]['last_modified'].replace('Z', '+00:00'))
            require(parent_stamp <= prior.information_cutoff(origin), 'Late auxiliary parent is not cutoff-eligible')
        inventories[origin] = inv
    output = old.runtime_root(cfg['output_root'])
    require(output.name == 'gefs_remaining_origins_20261208_r01', 'Unexpected isolated campaign output')
    cfg['_identity'] = identity(path)
    cfg['_inventories'] = inventories
    return cfg


def plan(cfg):
    rows = []
    for item in cfg['origins']:
        inv = cfg['_inventories'][item['study_origin']]
        idx = [value['size'] for key, value in inv['objects'].items() if key.endswith('.idx')]
        rows.append({'study_origin': item['study_origin'], 'weather_issue_date': inv['weather_issue_date'],
            'inventory': item['inventory'], 'object_tasks': 3472, 'native_fields': 6944,
            'exact_index_bytes': sum(idx), 'late_auxiliary_index': bool(inv['retained_timestamp_after_information_cutoff'])})
    return {'schema_version': 1, 'kind': 'gefs_remaining_origins_index_first_plan',
        'configuration': {key: cfg['_identity'][key] for key in ('bytes', 'sha256')},
        'origins': rows, 'origin_count': 50, 'native_object_tasks': 173600,
        'native_field_count': 347200, 'one_pass_http_requests': 520800,
        'exact_index_bytes': sum(row['exact_index_bytes'] for row in rows),
        'selected_native_bytes': None, 'selected_native_bytes_status': 'UNKNOWN_until_all_indices_verified',
        'pilot_scaled_native_bytes_estimate': 32_189_969_150,
        'pilot_scaled_retained_bytes_estimate': 35_682_667_750,
        'resource_limits': cfg['resource_limits'], 'time_contract': CONTRACT,
        'automatic_retries': 0, 'retry_policy': 'one attempt per invocation; explicit resume; at most two per exact request',
        'auxiliary_index_reconstruction': cfg['auxiliary_index_reconstruction'],
        'source_eligibility': 'UNKNOWN', 'first_publication_proven': False,
        'source_recipe_adopted': False, 'model_fits_started': 0}


def verify_inputs(cfg):
    for key in ('canonical_origins', 'prior_inventory_receipt', 'preserved_pilot'):
        checked(cfg[key])
    pilot = read(cfg['preserved_pilot']['path'])
    for key in ('native_points', 'daily_members', 'daily_means'):
        checked(pilot[key])
    for row in cfg['origins']:
        checked(row['inventory'])


class Storage:
    """One-worker conservative accounting; no full-tree scan on every request."""
    def __init__(self, root, limits):
        self.root, self.limits = Path(root), limits
        self.bytes = sum(p.stat().st_size for p in self.root.rglob('*') if p.is_file())
        self.ledger_bytes = 0

    def guard(self, incoming=0):
        require(shutil.disk_usage(self.root).free >= self.limits['minimum_free_bytes'] + incoming + 1024**2,
                'Free-space reserve reached; campaign paused')
        require(self.bytes + incoming + 65536 <= self.limits['retained_bytes'],
                'Retained-byte cap reached; campaign paused')

    def ledger(self, path):
        size = path.stat().st_size if path.exists() else 0
        self.bytes += size - self.ledger_bytes
        self.ledger_bytes = size

    def added(self, amount):
        self.bytes += amount
        self.guard()

    def json(self, path, value, immutable=True):
        raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
        self.guard(len(raw))
        previous = path.stat().st_size if path.exists() else 0
        if immutable:
            old.immutable_json(path, value)
        else:
            legacy.atomic_json(path, value)
        self.bytes += path.stat().st_size - previous


class Budget(prior.AuditedBudget):
    """Streaming lifetime ledger replay; retain charges across phases and crashes."""
    def __init__(self, root, limits, storage, phase, maximum_new_requests=None, settle_abandoned=True):
        self.limits, self.storage, self.phase = limits, storage, phase
        self.attempts, self.pending = Counter(), {}
        self.request_attempts, self.new_requests = 0, 0
        self.maximum_new_requests = maximum_new_requests
        self.index_bytes = 0
        super().__init__(limits['source_body_bytes'], Path(root) / 'requests.jsonl')
        if not self.ledger.exists():
            started = any((Path(root) / name).exists() for name in
                ('progress.json', 'index_release.json', 'native_execution_manifest.json', 'numerical_release.json', 'service_stop.json'))
            started = started or next(Path(root).glob('origin=*/responses/*.json'), None) is not None
            require(not started, 'Started campaign has lost its lifetime ledger; refusing a fresh allowance')
        if self.ledger.exists():
            with self.ledger.open() as stream:
                for line in stream:
                    self._restore(json.loads(line))
        self.storage.ledger_bytes = self.ledger.stat().st_size if self.ledger.exists() else 0
        require(settle_abandoned or not self.pending, 'Offline replay refuses unfinished request accounting')
        for request_id, row in list(self.pending.items()):
            remaining = row['reserved'] - row['charged']
            if remaining:
                self.bytes += remaining; self.uncertain_bytes += remaining
                self.event({'event': 'interrupted_request_bound_charge', 'request_id': request_id,
                            'charged_bytes': remaining, 'cumulative_bytes': self.bytes})
            else:
                self.event({'event': 'interrupted_request_settled', 'request_id': request_id})
        require(self.bytes <= self.maximum and self.index_bytes <= limits['index_body_bytes'], 'Restored allowance exceeded')

    @staticmethod
    def key(url, start=None, end=None):
        return hashlib.sha256(canonical([url, start, end])).hexdigest()

    def _restore(self, record, live=False):
        event, request_id = record['event'], record.get('request_id')
        if event == 'request':
            require(request_id not in self.pending, 'Unsettled duplicate request in ledger')
            key = self.key(record['url'], record.get('byte_start'), record.get('byte_end'))
            self.attempts[key] += 1
            self.request_attempts += 1
            self.pending[request_id] = {'reserved': record['reserved_bytes'], 'charged': 0,
                                       'index': record['url'].endswith('.idx')}
        elif event in ('body_charge', 'uncertain_body_bound_charge', 'interrupted_request_bound_charge'):
            amount = record['read_bytes'] if event == 'body_charge' else record['charged_bytes']
            require(type(amount) is int and amount > 0 and request_id in self.pending, 'Unbound ledger charge')
            row = self.pending[request_id]; row['charged'] += amount
            require(row['charged'] <= row['reserved'], 'Ledger charge exceeds reservation')
            if not live:
                self.bytes += amount
                if event == 'body_charge': self.observed_bytes += amount
                else: self.uncertain_bytes += amount
            if row['index']: self.index_bytes += amount
            if event == 'interrupted_request_bound_charge': self.pending.pop(request_id)
        elif event in ('request_complete', 'request_error', 'response', 'interrupted_request_settled'):
            self.pending.pop(request_id, None)

    def event(self, record):
        # Record a reservation durably before opening HTTP; cancellation cannot
        # grant a fresh allowance by removing the last process's memory state.
        with self.lock, self.ledger.open('a') as stream:
            stream.write(json.dumps({'at_utc': metadata.now(), **record}, sort_keys=True) + '\n')
            stream.flush(); os.fsync(stream.fileno())
        self._restore(record, live=True)
        if record['event'] == 'request': self.new_requests += 1
        self.storage.ledger(self.ledger)
        if record['event'] == 'response_headers' and record.get('status') == 429:
            path = self.ledger.parent / 'service_stop.json'
            previous = path.stat().st_size if path.exists() else 0
            old.immutable_json(path,
                {'host': 'noaa-gefs-pds.s3.amazonaws.com', 'status': 429,
                 'reason': 'Explicit future recovery authorization required; no automatic retry',
                 'first_recorded_at_utc': metadata.now()})
            self.storage.bytes += path.stat().st_size - previous

    def before_request(self, url, start=None, end=None):
        require(not (self.ledger.parent / 'service_stop.json').exists(), 'HTTP429 service stop remains in force')
        self.storage.guard((end-start+1) if start is not None else daily.INDEX_LIMIT)
        require(self.attempts[self.key(url, start, end)] < self.limits['maximum_attempts_per_request'],
                'Exact-request lifetime attempt cap reached')
        require(self.request_attempts < self.limits['maximum_total_attempts'], 'Total request-attempt cap reached')
        require(self.maximum_new_requests is None or self.new_requests < self.maximum_new_requests,
                'Bounded diagnostic request limit reached; explicit resume required')
        self.local.next_is_index = url.endswith('.idx')
        require(self.phase != 'indices' or self.local.next_is_index, 'Index phase cannot request a native field')

    def reserve(self, amount):
        require(not self.reservations, 'Only one request worker is permitted')
        if getattr(self.local, 'next_is_index', False):
            require(self.index_bytes + amount <= self.limits['index_body_bytes'], 'Index body cap reached')
        super().reserve(amount)


def directories(root, origin):
    result = Path(root) / ('origin=' + origin)
    for name in ('indexes', 'native_messages', 'responses', 'tasks'):
        (result / name).mkdir(parents=True, exist_ok=True)
    return result


def payload(url, budget, directory, inventory, *, start=None, end=None):
    key = hashlib.sha256(json.dumps([url, start, end]).encode()).hexdigest()
    response = directory / 'responses' / (key + '.json')
    existed = response.exists()
    raw, headers = old.cached_response(url, budget, directory, inventory, start=start, end=end)
    if not existed:
        # Conservatively count even a duplicate content-addressed payload.
        budget.storage.added(len(raw) + response.stat().st_size)
    return raw, headers


def index_record(task, raw, inv):
    issue = task['weather_issue_date']
    entries = legacy.parse_idx(raw.decode('utf-8', errors='strict'))
    require(entries and all(':d=' + issue.replace('-', '') + '00:' in row['raw'] for row in entries),
            'Index contains another initialization')
    ranges = legacy.select_ranges(entries, task['lead_hours'])
    key = task['object_url'].removeprefix(legacy.HTTP_ROOT + '/')
    require(len(ranges) == 2 and {row['short_name'] for row in ranges} == {'SOILW', 'APCP'}, 'Wrong selected parameters')
    for selected in ranges:
        require(type(selected['start']) is int and type(selected['end']) is int
                and 0 <= selected['start'] <= selected['end'] < inv['objects'][key]['size']
                and selected['end'] - selected['start'] + 1 <= daily.MESSAGE_LIMIT, 'Native range outside parent/field cap')
    ordered = sorted(ranges, key=lambda row: row['start'])
    require(ordered[0]['end'] < ordered[1]['start'], 'Selected native fields overlap')
    return {'task': task, 'index_sha256': legacy.sha256_bytes(raw), 'index_bytes': len(raw),
            'ranges': ranges, 'selected_native_bytes': sum(row['end'] - row['start'] + 1 for row in ranges),
            'late_auxiliary_index': key + '.idx' == LATE_INDEX}


def validate_rows(rows, origin, complete=False):
    prior.validate_native(rows, origin, complete=complete)
    for row in rows:
        try:
            old.validate_source_rows([row], origin)
        except ValueError as error:
            if str(error) != 'Index modification time exceeds the study deadline':
                raise
            key = row['object_url'].removeprefix(legacy.HTTP_ROOT + '/') + '.idx'
            require(origin == '2021-02-22' and key == LATE_INDEX, 'Unapproved later auxiliary index')
            require(row.get('auxiliary_index_reconstruction_verified') is True,
                    'Late auxiliary index lacks verified native reconstruction')


def native_record(task, budget, directory, inv, frozen_index):
    url = task['object_url']; key = url.removeprefix(legacy.HTTP_ROOT + '/')
    raw_index, idx_headers = payload(url + '.idx', budget, directory, inv['objects'][key + '.idx'])
    require(index_record(task, raw_index, inv) == frozen_index, 'Frozen index/range plan differs from retained bytes')
    rows = []
    for selected in frozen_index['ranges']:
        raw, headers = payload(url, budget, directory, inv['objects'][key], start=selected['start'], end=selected['end'])
        variable, lead = selected['short_name'], task['lead_hours']
        rows.append({'study_origin': task['study_origin'], 'weather_issue_date': task['weather_issue_date'],
            'cycle_hour_utc': 0, 'member': task['member'], 'lead_hours': lead,
            **legacy.decode_message(raw, variable, lead), **prior.decode_surface_evidence(raw, variable),
            **daily.decode_source_evidence(raw, variable, task['weather_issue_date'], task['member'], lead),
            'object_url': url, 'byte_start': selected['start'], 'byte_end': selected['end'],
            'index_sha256': legacy.sha256_bytes(raw_index), 'index_line': selected['raw'],
            'retained_index_path': str((directory / 'indexes' / (legacy.sha256_bytes(raw_index)+'.idx')).resolve()),
            'retained_message_path': str((directory / 'native_messages' / (legacy.sha256_bytes(raw)+'.grib')).resolve()),
            'etag': headers['etag'], 'last_modified': headers['last_modified'],
            'index_etag': idx_headers['etag'], 'index_last_modified': idx_headers['last_modified'],
            'interval_evidence': 'decoded_grib_message', 'time_contract': CONTRACT,
            'auxiliary_index_reconstruction_verified': frozen_index['late_auxiliary_index']})
    validate_rows(rows, task['study_origin'])
    return rows


def cached_rows(task, record, inv, replay=False):
    try:
        # Resume must not trust edited numeric fields in an otherwise unchanged
        # task JSON. Reproduce its values and headers from the retained messages.
        rows = old.validate_cached_task(task, record, inv['objects'], redecode=True)
    except ValueError as error:
        if str(error) != 'Index modification time exceeds the study deadline':
            raise
        rows = record['rows']
    validate_rows(rows, task['study_origin'])
    return rows


def write_table(path, rows, storage, *, require_existing=False):
    """Measure the unchanged helper's exact CSV representation before writing."""
    require(rows and all(isinstance(row, dict) for row in rows), 'Nonempty table rows are required')
    columns = set(rows[0])
    require(columns and all(isinstance(name, str) for name in columns)
            and all(set(row) == columns for row in rows), 'Table schemas differ')
    buffer = old.io.StringIO(newline='')
    writer = old.csv.DictWriter(buffer, fieldnames=sorted(columns))
    writer.writeheader(); writer.writerows(rows)
    raw = buffer.getvalue().encode()
    if path.exists():
        require(path.read_bytes() == raw, 'Completed table bytes differ')
        return
    require(not require_existing, 'Offline replay requires the existing completed CSV; no file was created')
    storage.guard(len(raw))
    old.immutable_csv(path, rows)
    storage.added(path.stat().st_size)


def checkpoint(root, phase, completed_origins, completed_tasks, budget, started, current=None, error=None, status=None):
    elapsed = (datetime.now(timezone.utc) - started).total_seconds()
    total = 173600
    result = {'kind': 'gefs_remaining_origins_progress', 'phase': phase,
        'status': status or ('incomplete' if error else 'running'), 'completed_origins': completed_origins,
        'completed_tasks': completed_tasks, 'total_tasks': total, 'current_origin': current,
        'elapsed_seconds': elapsed, 'estimated_seconds_remaining':
            elapsed * (total-completed_tasks) * (2 if phase == 'native' else 1) / budget.new_requests
            if budget.new_requests >= 20 else None,
        'eta_basis': 'at least 20 fresh HTTP requests; invocation throughput includes cache replay and excludes prior interruptions',
        'source_body_bytes_charged': budget.bytes, 'observed_bytes': budget.observed_bytes,
        'uncertain_bytes': budget.uncertain_bytes, 'index_bytes_charged': budget.index_bytes,
        'attempts': budget.request_attempts, 'retained_bytes_conservative_upper': budget.storage.bytes,
        'updated_at_utc': metadata.now(), 'source_eligibility': 'UNKNOWN',
        'source_recipe_adopted': False, 'model_fits_started': 0}
    if error:
        result['error_type'], result['error'] = type(error).__name__, str(error)
    budget.storage.json(root / 'progress.json', result, immutable=False)
    print(json.dumps(result), flush=True)


def indices(cfg, root, budget):
    completed, total_tasks = [], 0
    started = datetime.now(timezone.utc)
    for item in cfg['origins']:
        origin = item['study_origin']; inv = cfg['_inventories'][origin]
        directory = directories(root, origin); result_path = directory / 'index_plan.json'
        rows = []
        try:
            for task in old.pilot_tasks(origin):
                key = task['object_url'].removeprefix(legacy.HTTP_ROOT + '/')
                raw, _ = payload(task['object_url'] + '.idx', budget, directory, inv['objects'][key + '.idx'])
                rows.append(index_record(task, raw, inv)); total_tasks += 1
                if total_tasks % 128 == 0:
                    checkpoint(root, 'indices', len(completed), total_tasks, budget, started, origin)
            result = {'kind': 'gefs_origin_frozen_index_plan', 'study_origin': origin, 'inventory': item['inventory'],
                'tasks': rows, 'selected_native_bytes': sum(row['selected_native_bytes'] for row in rows)}
            budget.storage.json(result_path, result)
            completed.append({'study_origin': origin, 'index_plan': identity(result_path),
                              'selected_native_bytes': result['selected_native_bytes']})
        except BaseException as error:
            checkpoint(root, 'indices', len(completed), total_tasks, budget, started, origin, error)
            raise
    require(total_tasks == 173600 and len(completed) == 50, 'Incomplete index calendar cannot be released')
    result = {'schema_version': 1, 'kind': 'gefs_remaining_origins_frozen_index_release',
        'status': 'complete', 'origins': completed, 'origin_count': 50, 'native_object_tasks': total_tasks,
        'selected_native_bytes': sum(row['selected_native_bytes'] for row in completed),
        'index_bytes_charged': budget.index_bytes, 'source_body_bytes_charged': budget.bytes,
        'total_native_plus_charged_bytes': budget.bytes + sum(row['selected_native_bytes'] for row in completed),
        'configuration': {key: cfg['_identity'][key] for key in ('bytes', 'sha256')},
        'source_eligibility': 'UNKNOWN', 'first_publication_proven': False,
        'source_recipe_adopted': False, 'model_fits_started': 0}
    verify_inputs(cfg)
    budget.storage.json(root / 'index_release.json', result)
    checkpoint(root, 'indices', len(completed), total_tasks, budget, started, status='complete')
    return result


def preflight_native(cfg, root):
    """Recompute finite field costs from every bound plan before any native GET."""
    release = read(root / 'index_release.json')
    release_identity = identity(root / 'index_release.json')
    require(release['kind'] == 'gefs_remaining_origins_frozen_index_release'
            and release['status'] == 'complete' and release['origin_count'] == 50
            and len(release['origins']) == 50
            and [r['study_origin'] for r in release['origins']] == [r['study_origin'] for r in cfg['origins']]
            and release['native_object_tasks'] == 173600
            and release['configuration'] == {key: cfg['_identity'][key] for key in ('bytes', 'sha256')},
            'A complete matching frozen index phase is required')
    measured = 0
    for item, summary in zip(cfg['origins'], release['origins']):
        origin = item['study_origin']; inv = cfg['_inventories'][origin]
        index_plan = read(checked(summary['index_plan']))
        require(index_plan['kind'] == 'gefs_origin_frozen_index_plan' and index_plan['study_origin'] == origin
                and index_plan['inventory'] == item['inventory']
                and [row['task'] for row in index_plan['tasks']] == old.pilot_tasks(origin),
                'Frozen origin tasks/parent differ from the finite calendar')
        subtotal = 0
        for row in index_plan['tasks']:
            ranges = sorted(row['ranges'], key=lambda r: r['start'])
            key = row['task']['object_url'].removeprefix(legacy.HTTP_ROOT + '/')
            require(len(ranges) == 2 and {r['short_name'] for r in ranges} == {'SOILW', 'APCP'},
                    'Frozen plan requires its two exact native parameters')
            for r in ranges:
                require(type(r['start']) is int and type(r['end']) is int
                        and 0 <= r['start'] <= r['end'] < inv['objects'][key]['size']
                        and r['end']-r['start']+1 <= daily.MESSAGE_LIMIT, 'Invalid frozen native range')
            require(ranges[0]['end'] < ranges[1]['start'], 'Frozen native ranges overlap')
            amount = sum(r['end']-r['start']+1 for r in ranges)
            require(type(row['selected_native_bytes']) is int and row['selected_native_bytes'] == amount,
                    'Frozen per-object native cost differs')
            subtotal += amount
        require(index_plan['selected_native_bytes'] == summary['selected_native_bytes'] == subtotal,
                'Frozen per-origin native cost differs')
        measured += subtotal
    require(type(release['selected_native_bytes']) is int and measured == release['selected_native_bytes'] > 0,
            'Frozen index cost/counts are inconsistent')
    require(type(release['source_body_bytes_charged']) is int and release['source_body_bytes_charged'] >= 0
            and release['source_body_bytes_charged'] + measured <= cfg['resource_limits']['source_body_bytes'],
            'Measured native cost does not fit the cumulative campaign allowance')
    require(identity(root / 'index_release.json') == release_identity, 'Index release changed during preflight')
    return release, measured, release_identity


def native(cfg, root, budget, replay=False):
    release, measured, release_identity = preflight_native(cfg, root)
    declaration = {'kind': 'gefs_remaining_origins_native_execution_manifest', 'index_release': release_identity,
        'exact_selected_native_bytes': measured,
        'source_freeze': identity(root / 'source_freeze.json'), 'source_eligibility': 'UNKNOWN',
        'resource_limits': cfg['resource_limits'], 'source_recipe_adopted': False, 'model_fits_started': 0}
    if not replay:
        budget.storage.json(root / 'native_execution_manifest.json', declaration)
    else:
        require(read(root / 'native_execution_manifest.json') == declaration, 'Native manifest changed')
    completed, tasks_done = [], 0
    started = datetime.now(timezone.utc)
    for item, summary in zip(cfg['origins'], release['origins']):
        origin = item['study_origin']; require(summary['study_origin'] == origin, 'Index origin ordering changed')
        index_plan = read(checked(summary['index_plan'])); inv = cfg['_inventories'][origin]
        expected = old.pilot_tasks(origin)
        require([row['task'] for row in index_plan['tasks']] == expected and index_plan['inventory'] == item['inventory'],
                'Index tasks/parent differ from the frozen finite recipe')
        directory = Path(root) / ('origin=' + origin) if replay else directories(root, origin)
        require(directory.is_dir(), 'Offline replay origin directory is missing')
        rows = []
        try:
            for task, planned in zip(expected, index_plan['tasks']):
                path = directory / 'tasks' / (old.task_key(task) + '.json')
                if path.exists():
                    selected = cached_rows(task, read(path), inv, replay)
                else:
                    require(not replay, 'Offline replay requires every retained native task')
                    selected = native_record(task, budget, directory, inv, planned)
                    budget.storage.json(path, {'task': task, 'time_contract': CONTRACT, 'rows': selected})
                rows.extend(selected); tasks_done += 1
                if not replay and tasks_done % 128 == 0:
                    checkpoint(root, 'native', len(completed), tasks_done, budget, started, origin)
            validate_rows(rows, origin, complete=True)
            members = prior.aggregate_daily(rows, origin); means = prior.member_means(members, origin)
            for name, values in (('native_points.csv', rows), ('daily_members.csv', members), ('daily_means.csv', means)):
                write_table(directory / name, values, budget.storage, require_existing=replay)
            completed.append({'study_origin': origin, 'native_points': identity(directory / 'native_points.csv'),
                'daily_members': identity(directory / 'daily_members.csv'), 'daily_means': identity(directory / 'daily_means.csv')})
        except BaseException as error:
            if not replay: checkpoint(root, 'native', len(completed), tasks_done, budget, started, origin, error)
            raise
    require(tasks_done == 173600 and len(completed) == 50, 'Incomplete native calendar cannot be released')
    result = {'schema_version': 1, 'kind': 'gefs_remaining_origins_numerical_candidates',
        'status': 'complete', 'origin_count': len(completed), 'origins': completed,
        'native_rows': tasks_done * 2, 'daily_member_rows': len(completed) * 868,
        'daily_mean_rows': len(completed) * 28, 'offline_replay': replay,
        'network_requests_in_replay': 0 if replay else None, 'source_eligibility': 'UNKNOWN',
        'first_publication_proven': False, 'source_recipe_adopted': False, 'model_fits_started': 0}
    if not replay:
        verify_inputs(cfg)
        budget.storage.json(root / 'numerical_release.json', result)
        checkpoint(root, 'native', len(completed), tasks_done, budget, started, status='complete')
    else:
        expected = read(root / 'numerical_release.json')
        require({k: v for k, v in result.items() if k not in ('offline_replay', 'network_requests_in_replay')} ==
                {k: v for k, v in expected.items() if k not in ('offline_replay', 'network_requests_in_replay')},
                'Numerical replay differs from completed release')
    return result


def freeze(root, config_path, resume, argv):
    root.mkdir(parents=True, exist_ok=True)
    target = root / 'sources'; target.mkdir(exist_ok=True)
    manifest = root / 'source_freeze.json'
    sources = {Path(__file__).resolve(), Path(config_path).resolve()}
    local = Path(__file__).resolve().parent
    for module in list(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path and Path(path).suffix == '.py' and Path(path).resolve().parent == local:
            sources.add(Path(path).resolve())
    if not manifest.exists():
        require(not resume, 'Resume requires an existing source freeze')
        records = []
        for source in sorted(sources):
            destination = target / source.name
            raw = source.read_bytes()
            if destination.exists():
                require(destination.read_bytes() == raw, 'Incomplete frozen source differs; refusing replacement')
            else:
                destination.write_bytes(raw)
            records.append({'original': identity(source), 'frozen': identity(destination)})
        old.immutable_json(manifest, {'kind': 'gefs_remaining_origins_source_freeze', 'sources': records,
            'environment': daily.environment_evidence(), 'created_at_utc': metadata.now()})
    saved = read(manifest)
    for item in saved['sources']:
        checked(item['original']); checked(item['frozen'])
    command = [sys.executable, '-B', str(target / Path(__file__).name), *argv,
               '--configuration', str(target / Path(config_path).name), '--frozen']
    return subprocess.run(command, check=False).returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', nargs='?', choices=('plan', 'indices', 'native', 'replay', 'status'), default='plan')
    parser.add_argument('--configuration', type=Path, default=DEFAULT)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--maximum-new-requests', type=int,
                        help='Optional smaller diagnostic stop; never expands the frozen campaign')
    parser.add_argument('--frozen', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    require(args.maximum_new_requests is None or 0 < args.maximum_new_requests <= 520800,
            'Invalid finite diagnostic request limit')
    if args.phase == 'status':
        cfg = read(args.configuration); root = old.runtime_root(cfg['output_root'])
        require(root.name == 'gefs_remaining_origins_20261208_r01', 'Unexpected status directory')
        result = {'kind': 'gefs_remaining_origins_status', 'network_requests': 0,
                  'verification_scope': 'small progress receipts only; use plan for bound input verification'}
        for name in ('progress', 'index_release', 'native_execution_manifest', 'numerical_release', 'service_stop'):
            path = root / (name + '.json')
            if path.exists(): result[name] = read(path)
        print(json.dumps(result, indent=2)); return 0
    cfg = load_config(args.configuration); root = Path(cfg['output_root'])
    if args.phase == 'plan' or args.phase in ('indices', 'native') and not args.execute:
        print(json.dumps(plan(cfg), indent=2)); return 0
    if not args.frozen:
        require(args.execute or args.phase == 'replay', 'Execution requires an explicit flag')
        forwarded = [args.phase] + (['--execute'] if args.execute else []) + (['--resume'] if args.resume else [])
        if args.maximum_new_requests is not None:
            forwarded += ['--maximum-new-requests', str(args.maximum_new_requests)]
        return freeze(root, args.configuration, args.resume or args.phase == 'replay', forwarded)
    frozen = read(root / 'source_freeze.json')
    for record in frozen['sources']:
        checked(record['original']); checked(record['frozen'])
    require(Path(__file__).resolve() == root / 'sources' / Path(__file__).name
            and args.configuration.resolve() == root / 'sources' / args.configuration.name,
            'Execution must use the frozen source and configuration')
    for module in (old, pooled, daily, prior, legacy, metadata):
        require(Path(module.__file__).resolve() == root / 'sources' / Path(module.__file__).name,
                'Execution imported a foreign transport or decoder dependency')
    require(daily.environment_evidence() == frozen['environment'], 'Native decoder environment changed')
    with (root / '.campaign.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        storage = Storage(root, cfg['resource_limits']); storage.guard()
        budget = Budget(root, cfg['resource_limits'], storage, args.phase, args.maximum_new_requests,
                        settle_abandoned=args.phase != 'replay')
        if args.phase == 'replay':
            result = native(cfg, root, budget, replay=True)
        else:
            opener = pooled.PooledOpener(); previous = metadata.open_metadata
            try:
                metadata.open_metadata = opener
                result = indices(cfg, root, budget) if args.phase == 'indices' else native(cfg, root, budget)
            finally:
                metadata.open_metadata = previous; opener.close()
        for record in frozen['sources']:
            checked(record['original']); checked(record['frozen'])
        print(json.dumps(result, indent=2)); return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, RuntimeError) as error:
        print(json.dumps({'status': 'paused', 'error_type': type(error).__name__, 'error': str(error),
                          'source_recipe_adopted': False, 'model_fits_started': 0}), file=sys.stderr)
        raise SystemExit(2)
