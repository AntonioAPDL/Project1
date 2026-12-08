#!/usr/bin/env python3
"""Prepare previous-day GEFS inventories and one complete 28-day forecast path.

The default command is an offline plan. ``inventory --execute`` checks the
51 registered issues; ``pilot --execute`` extracts only the declared January
2021 issue after that inventory. Neither command changes model inputs or fits
models. Interrupted work resumes only with the same frozen specification and
cumulative response-body allowance. Successful exact-range responses are cached
and checked against the immutable object inventory before reuse.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import csv
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
import io
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, urlencode, urlparse

import qualify_gefs_daily_comparison as daily

prior, legacy, metadata = daily.prior, daily.legacy, daily.metadata
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / 'config/gefs_prior_cycle_preparation_20261207.json'
LISTING_LIMIT = 2 * 1024**2
SCHEMA_VERSION = 1


def read_json(path):
    return json.loads(Path(path).read_text())


def checked_identity(expected):
    observed = metadata.identity(expected['path'])
    if any(observed[key] != expected[key] for key in ('bytes', 'sha256')):
        raise ValueError('Frozen file identity changed: ' + str(expected['path']))
    return observed


def positive_int(value, name):
    if type(value) is not int or value <= 0:
        raise ValueError(name + ' must be a positive integer')
    return value


def load_configuration(path=DEFAULT_CONFIG):
    path = Path(path).resolve()
    config = read_json(path)
    if config.get('schema_version') != 1 or config.get('kind') != 'gefs_prior_cycle_preparation_configuration':
        raise ValueError('Unexpected GEFS preparation configuration')
    canonical = dict(config['canonical_origins'])
    canonical['path'] = str((ROOT / canonical['path']).resolve())
    checked_identity(canonical)
    origin_config = read_json(canonical['path'])
    origins = origin_config['origins']
    dates = [row['date'] for row in origins]
    if (len(dates) != config['expected_origin_count'] or dates != sorted(set(dates))
            or Counter(row['role'] for row in origins) != config['expected_role_counts']):
        raise ValueError('Canonical cutoff calendar or roles differ from the frozen study')
    for value in dates:
        prior.iso_day(value)
    if (config['time_contract'] != prior.CONTRACT or config['pilot_origin'] != '2021-01-23'
            or config['pilot_origin'] not in dates
            or config['pilot_weather_issue_date'] != prior.weather_issue(config['pilot_origin'])):
        raise ValueError('Only the fixed previous-day January 23 pilot is permitted')
    limits = config['resource_limits']
    for key in ('inventory_response_body_bytes', 'pilot_response_body_bytes', 'retained_bytes',
                'minimum_free_bytes', 'workers', 'maximum_attempts_per_request', 'inventory_pages_per_origin'):
        positive_int(limits[key], key)
    if (limits['inventory_response_body_bytes'] > 200_000_000
            or limits['pilot_response_body_bytes'] > 1_000_000_000
            or limits['retained_bytes'] > 2 * 1024**3
            or limits['minimum_free_bytes'] < 20 * 1024**3
            or limits['workers'] != 1 or limits['maximum_attempts_per_request'] > 2
            or limits['inventory_pages_per_origin'] > 20):
        raise ValueError('Resource settings exceed the bounded preparation protocol')
    expected_permissions = {'forecast_preparation_only': True, 'historical_weather_adoption': False,
                            'model_fitting': False, 'reference_replacement': False,
                            'article_changes': False, 'remaining_50_full_paths': False}
    if config['permissions'] != expected_permissions:
        raise ValueError('This wrapper cannot adopt inputs, fit models, or expand full-path retrieval')
    config['_identity'] = metadata.identity(path)
    config['_canonical_identity'] = canonical
    config['_origins'] = origins
    return config


def make_plan(config):
    dates = [row['date'] for row in config['_origins']]
    base = prior.plan(dates)
    roles = {row['date']: row['role'] for row in config['_origins']}
    for row in base['origins']:
        row['role'] = roles[row['study_origin']]
    return {**base, 'kind': 'gefs_prior_cycle_forecast_preparation_plan',
            'configuration': config['_identity'], 'canonical_origins': config['_canonical_identity'],
            'origin_count': len(dates), 'role_counts': dict(Counter(roles.values())),
            'pilot_origin': config['pilot_origin'], 'pilot_native_tasks': 3472,
            'pilot_native_fields': 6944, 'pilot_daily_member_rows': 868,
            'pilot_daily_mean_rows': 28, 'full_paths_to_extract': 1,
            'remaining_full_paths_to_extract': 50, 'all_origin_native_tasks': 177072,
            'all_origin_native_fields': 354144, 'resource_limits': config['resource_limits'],
            'automatic_retries': 0,
            'retry_policy': 'at most two attempts per exact request across explicit resumes',
            'permissions': config['permissions'], 'source_recipe_adopted': False,
            'first_publication_proven': False, 'complete_model_input_release': False,
            'network_requested': False}


def immutable_json(path, value):
    """Do not silently replace completed evidence, even with equivalent JSON."""
    path = Path(path)
    if path.exists():
        if read_json(path) != value:
            raise ValueError('Refusing to overwrite different immutable evidence: ' + str(path))
        return
    legacy.atomic_json(path, value)


def runtime_root(path):
    path = Path(path).resolve()
    if not any(part.endswith('_runtime') for part in path.parts[:-1]):
        raise ValueError('Preparation output must be outside the repository in a runtime area')
    return path


def check_resources(output, limits):
    if shutil.disk_usage(output).free < limits['minimum_free_bytes']:
        raise RuntimeError('Insufficient free disk space for the 20 GiB reserve')
    retained = sum(path.stat().st_size for path in output.rglob('*') if path.is_file())
    if retained > limits['retained_bytes']:
        raise RuntimeError('Retained evidence exceeds the declared disk allowance')
    return retained


@contextmanager
def locked_output(path, config, resume):
    output = runtime_root(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    existed = output.exists()
    if existed and not resume:
        raise ValueError('Existing output requires explicit --resume; nothing was overwritten')
    if not existed and resume:
        raise ValueError('--resume requires an existing preparation directory')
    output.mkdir(exist_ok=True)
    with (output / '.preparation.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another preparation stage is using this output directory') from None
        try:
            specification = make_plan(config)
            immutable_json(output / 'specification.json', specification)
            freeze_path = output / 'source_freeze.json'
            if not freeze_path.exists():
                frozen = []
                (output / 'sources').mkdir(exist_ok=True)
                for source in (__file__, prior.__file__, legacy.__file__, daily.__file__, metadata.__file__,
                               config['_identity']['path'], config['_canonical_identity']['path']):
                    source = Path(source).resolve()
                    target = output / 'sources' / source.name
                    raw = source.read_bytes()
                    if target.exists() and target.read_bytes() != raw:
                        raise ValueError('Conflicting retained preparation source')
                    if not target.exists():
                        with target.open('xb') as handle:
                            handle.write(raw)
                    frozen.append({'executed_source': metadata.identity(source),
                                   'retained_source': metadata.identity(target)})
                immutable_json(freeze_path, {'frozen_at_utc': metadata.now(),
                                            'timing': 'before_first_preparation_network_request',
                                            'sources': frozen})
            daily.verify_source_freeze(output)
            check_resources(output, config['resource_limits'])
            yield output
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


class PersistentBudget(prior.AuditedBudget):
    """Restore all previous charges; conservatively settle interrupted requests.

    The existing helpers log reservations, observed reads, uncertain reads and
    terminal events. An interrupted request without a terminal event consumes
    its remaining reservation on restart, even when no read reached the caller.
    This prevents a fresh allowance being obtained by repeatedly restarting.
    """
    def __init__(self, maximum, ledger, maximum_attempts=2):
        super().__init__(maximum, ledger)
        self.maximum_attempts = maximum_attempts
        self.attempts = Counter()
        pending = {}
        if self.ledger.exists():
            for line in self.ledger.read_text().splitlines():
                record = json.loads(line)
                event, request_id = record['event'], record.get('request_id')
                if event == 'request':
                    if request_id in pending:
                        raise ValueError('Unsettled duplicate request identity in the ledger')
                    self.attempts[self.request_key(record['url'], record.get('byte_start'), record.get('byte_end'))] += 1
                    reserved = record.get('reserved_bytes', LISTING_LIMIT)
                    positive_int(reserved, 'recorded reservation')
                    pending[request_id] = {'reserved': reserved, 'charged': 0}
                elif event in ('body_charge', 'uncertain_body_bound_charge', 'interrupted_request_bound_charge'):
                    amount = record['read_bytes'] if event == 'body_charge' else record['charged_bytes']
                    positive_int(amount, 'recorded response charge')
                    if request_id not in pending:
                        raise ValueError('Body charge without an active recorded request')
                    pending[request_id]['charged'] += amount
                    if pending[request_id]['charged'] > pending[request_id]['reserved']:
                        raise ValueError('Recorded charge exceeds its request reservation')
                    self.bytes += amount
                    if event == 'body_charge':
                        self.observed_bytes += amount
                    else:
                        self.uncertain_bytes += amount
                    if event == 'interrupted_request_bound_charge':
                        pending.pop(request_id)
                elif event in ('request_complete', 'request_error', 'response'):
                    pending.pop(request_id, None)
                elif event == 'interrupted_request_settled':
                    pending.pop(request_id, None)
        for request_id, state in pending.items():
            remaining = state['reserved'] - state['charged']
            if remaining:
                self.bytes += remaining
                self.uncertain_bytes += remaining
                super().event({'event': 'interrupted_request_bound_charge', 'request_id': request_id,
                               'charged_bytes': remaining, 'cumulative_bytes': self.bytes})
            else:
                super().event({'event': 'interrupted_request_settled', 'request_id': request_id})
        if self.bytes > maximum:
            raise RuntimeError('Restored cumulative response charge exceeds this stage allowance')

    @staticmethod
    def request_key(url, start=None, end=None):
        return (url, start, end)

    def before_request(self, url, start=None, end=None):
        if self.attempts[self.request_key(url, start, end)] >= self.maximum_attempts:
            raise RuntimeError('Maximum cumulative attempts reached for this exact source request')

    def event(self, record):
        super().event(record)
        if record.get('event') == 'request':
            self.attempts[self.request_key(record['url'], record.get('byte_start'), record.get('byte_end'))] += 1


def stage_budget(output, config, stage, requested):
    maximum = config['resource_limits'][stage + '_response_body_bytes']
    if requested is None:
        requested = maximum
    positive_int(requested, 'response body allowance')
    if requested > maximum:
        raise ValueError('Requested response allowance exceeds the configured stage cap')
    directory = output / stage
    directory.mkdir(exist_ok=True)
    immutable_json(directory / 'allowance.json', {'response_body_cap_bytes': requested,
                                                  'maximum_attempts_per_request': config['resource_limits']['maximum_attempts_per_request']})
    return directory, PersistentBudget(requested, directory / 'requests.jsonl',
                                       config['resource_limits']['maximum_attempts_per_request'])


def ledger_summary(budget):
    return {'response_bytes_read': budget.observed_bytes,
            'response_body_bytes_charged': budget.bytes,
            'uncertain_response_body_allowance_bytes': budget.uncertain_bytes,
            'body_cap_bytes': budget.maximum}


def parse_inventory_pages(pages, origin):
    issue = prior.weather_issue(origin)
    prefix = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/'
    objects, token = {}, None
    if not pages or len(pages) > 20:
        raise ValueError('Incomplete or excessive inventory page sequence')
    for number, page in enumerate(pages):
        checked_identity(page['identity'])
        query = parse_qs(urlparse(page['url']).query)
        if (page.get('status') != 200 or urlparse(page['url']).scheme != 'https'
                or urlparse(page['url']).netloc != 'noaa-gefs-pds.s3.amazonaws.com'
                or query.get('prefix') != [prefix] or query.get('list-type') != ['2']
                or query.get('max-keys') != ['1000']
                or query.get('continuation-token') != ([token] if token else None)):
            raise ValueError('Inventory response source or pagination mismatch')
        tree = ET.fromstring(Path(page['identity']['path']).read_bytes())
        if tree.findtext('s:Prefix', namespaces=prior.NS) != prefix:
            raise ValueError('Inventory XML contains a different initialization cycle')
        for item in tree.findall('s:Contents', prior.NS):
            key = item.findtext('s:Key', namespaces=prior.NS)
            if not key.startswith(prefix) or key in objects:
                raise ValueError('Unexpected or duplicate archive key across inventory pages')
            objects[key] = {'size': int(item.findtext('s:Size', namespaces=prior.NS)),
                            'etag': item.findtext('s:ETag', namespaces=prior.NS),
                            'last_modified': item.findtext('s:LastModified', namespaces=prior.NS)}
        truncated = tree.findtext('s:IsTruncated', namespaces=prior.NS)
        if truncated not in ('true', 'false') or (number < len(pages) - 1 and truncated != 'true'):
            raise ValueError('Invalid inventory page termination')
        token = tree.findtext('s:NextContinuationToken', namespaces=prior.NS)
        if truncated == 'true' and not token:
            raise ValueError('Truncated archive listing has no continuation token')
    if truncated != 'false':
        raise ValueError('Inventory page sequence has not reached its end')
    return objects


def inventory_record(origin, pages):
    objects = parse_inventory_pages(pages, origin)
    required = prior.required_objects(origin)
    selected = {key: objects[key] for key in sorted(required & objects.keys())}
    missing, late = sorted(required - objects.keys()), []
    for key, value in selected.items():
        positive_int(value['size'], 'native archive object size')
        if not value['etag']:
            raise ValueError('Archive object ETag is missing')
        stamp = datetime.fromisoformat(value['last_modified'].replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            raise ValueError('Archive modification timestamp lacks a timezone')
        if stamp > prior.information_cutoff(origin):
            late.append(key)
    return {'study_origin': origin, 'weather_issue_date': prior.weather_issue(origin),
            'required_objects_and_indexes': len(required), 'present': len(selected),
            'missing': missing, 'retained_timestamp_after_information_cutoff': late,
            'all_required_objects_present': not missing,
            'all_retained_timestamps_eligible': not missing and not late,
            'first_publication_proven': False, 'objects': selected, 'pages': pages}


def validate_inventory(record, origin):
    rebuilt = inventory_record(origin, record['pages'])
    if rebuilt != record:
        raise ValueError('Inventory table does not reproduce the retained native listings')
    return record


def known_inventory(config, origin):
    candidates = [row for row in config['existing_origin_inventories'] if row['study_origin'] == origin]
    if not candidates:
        return None
    checked_identity(config['existing_inventory_receipt'])
    candidate = candidates[0]
    checked_identity(candidate['identity'])
    old_receipt = read_json(config['existing_inventory_receipt']['path'])
    if (old_receipt.get('kind') != 'gefs_prior_cycle_full_object_inventory'
            or origin not in {row['study_origin'] for row in old_receipt['origins']}):
        raise ValueError('Frozen earlier inventory receipt does not include this study origin')
    return validate_inventory(read_json(candidate['identity']['path']), origin)


def capture_origin_inventory(origin, directory, budget, maximum_pages):
    page_root = directory / 'pages' / origin
    page_root.mkdir(parents=True, exist_ok=True)
    prefix = f'gefs.{prior.weather_issue(origin).replace("-", "")}/00/atmos/pgrb2ap5/'
    pages, token = [], None
    for number in range(1, maximum_pages + 1):
        params = {'list-type': '2', 'prefix': prefix, 'max-keys': '1000'}
        if token:
            params['continuation-token'] = token
        url = legacy.HTTP_ROOT + '/?' + urlencode(params)
        receipt_path = page_root / f'page{number:02d}.json'
        if receipt_path.exists():
            page = read_json(receipt_path)
            if page['url'] != url:
                raise ValueError('Cached inventory page has a different continuation token')
            checked_identity(page['identity'])
            tree = ET.fromstring(Path(page['identity']['path']).read_bytes())
        else:
            budget.before_request(url)
            # Preserve any interrupted raw response instead of replacing it.
            attempt = len(list(page_root.glob(f'page{number:02d}_attempt*.xml'))) + 1
            path = page_root / f'page{number:02d}_attempt{attempt}.xml'
            tree, page = prior.capture_listing(url, budget, path)
            immutable_json(receipt_path, page)
        pages.append(page)
        if tree.findtext('s:IsTruncated', namespaces=prior.NS) == 'false':
            return inventory_record(origin, pages)
        token = tree.findtext('s:NextContinuationToken', namespaces=prior.NS)
        if not token:
            raise ValueError('Truncated listing has no continuation token')
    raise ValueError('Inventory exceeded its bounded page count')


def inventory(config, output_root, *, resume=False, maximum_bytes=None):
    with locked_output(output_root, config, resume) as output:
        directory, budget = stage_budget(output, config, 'inventory', maximum_bytes)
        receipt = {'schema_version': SCHEMA_VERSION, 'kind': 'gefs_prior_cycle_registered_inventory',
                   'started_at_utc': metadata.now(), 'status': 'running', 'completed_origins': 0,
                   'total_origins': len(config['_origins']), 'origins': [],
                   'model_fits_started': 0, 'source_recipe_adopted': False,
                   'first_publication_proven': False, 'native_grid_bodies_downloaded': False}
        failure = None
        try:
            for registered in config['_origins']:
                origin = registered['date']
                receipt['current_origin'] = origin
                path = directory / f'origin={origin}.json'
                if path.exists():
                    record = validate_inventory(read_json(path), origin)
                    source = 'resumed_retained_inventory'
                else:
                    record = known_inventory(config, origin)
                    source = 'hash_verified_existing_inventory' if record else 'new_public_listing'
                    if record is None:
                        record = capture_origin_inventory(origin, directory, budget,
                                                           config['resource_limits']['inventory_pages_per_origin'])
                    immutable_json(path, record)
                receipt['origins'].append({'study_origin': origin, 'role': registered['role'],
                                          'inventory': metadata.identity(path), 'inventory_source': source,
                                          'present': record['present'], 'missing_count': len(record['missing']),
                                          'late_count': len(record['retained_timestamp_after_information_cutoff']),
                                          'retained_timestamp_eligible': record['all_retained_timestamps_eligible']})
                receipt['completed_origins'] += 1
                receipt.update(ledger_summary(budget))
                legacy.atomic_json(directory / 'receipt.json', receipt)
                print(json.dumps({'stage': 'inventory', 'completed_origins': receipt['completed_origins'],
                                  'total_origins': receipt['total_origins'], **ledger_summary(budget)}), flush=True)
                check_resources(output, config['resource_limits'])
            receipt.update(status='complete', all_origins_present_and_retained_timestamp_eligible=
                           all(row['retained_timestamp_eligible'] for row in receipt['origins']))
            receipt.pop('current_origin', None)
            daily.verify_source_freeze(output)
        except BaseException as error:
            failure = error
            receipt.update(status='incomplete', error_type=type(error).__name__, error=str(error))
        finally:
            receipt.update(finished_at_utc=metadata.now(), **ledger_summary(budget))
            legacy.atomic_json(directory / 'receipt.json', receipt)
        if isinstance(failure, (KeyboardInterrupt, SystemExit)):
            raise failure
        return receipt


def pilot_tasks(origin):
    return [{'study_origin': origin, 'weather_issue_date': prior.weather_issue(origin),
             'member': member, 'lead_hours': lead,
             'object_url': legacy.object_url(prior.weather_issue(origin), member, lead)}
            for member in prior.MEMBERS for lead in prior.LEADS]


def task_key(task):
    return hashlib.sha256(task['object_url'].encode()).hexdigest()


def compare_archive_headers(headers, expected, *, start=None, end=None):
    if not headers.get('etag') or headers['etag'] != expected['etag']:
        raise ValueError('Native response ETag differs from the retained object inventory')
    stamp = parsedate_to_datetime(headers.get('last_modified') or '')
    listed = datetime.fromisoformat(expected['last_modified'].replace('Z', '+00:00'))
    if stamp.tzinfo is None or stamp != listed:
        raise ValueError('Native response modification time differs from its inventory')
    if start is not None and headers.get('content_range') != f'bytes {start}-{end}/{expected["size"]}':
        raise ValueError('Native response object size or exact range differs from its inventory')


def cached_response(url, budget, directory, expected, *, start=None, end=None):
    key = hashlib.sha256(json.dumps([url, start, end]).encode()).hexdigest()
    path = directory / 'responses' / (key + '.json')
    request = {'url': url, 'byte_start': start, 'byte_end': end}
    if path.exists():
        entry = read_json(path)
        if entry['request'] != request or entry['archive_object'] != expected:
            raise ValueError('Cached response belongs to a different request or archive object')
        checked_identity(entry['payload'])
        raw, headers = Path(entry['payload']['path']).read_bytes(), entry['headers']
    else:
        budget.before_request(url, start, end)
        raw, headers = daily.fetch_exact(url, budget, start=start, end=end)
        compare_archive_headers(headers, expected, start=start, end=end)
        if start is None and len(raw) != expected['size']:
            raise ValueError('Native index byte count differs from its retained object inventory')
        retained = daily.retain(raw, directory / ('indexes' if start is None else 'native_messages'),
                                '.idx' if start is None else '.grib')
        immutable_json(path, {'request': request, 'archive_object': expected,
                              'payload': metadata.identity(retained), 'headers': headers})
    compare_archive_headers(headers, expected, start=start, end=end)
    if len(raw) != (expected['size'] if start is None else end - start + 1):
        raise ValueError('Cached payload byte count differs from its exact declared source range')
    return raw, headers


def validate_source_rows(rows, origin, *, complete=False):
    check = prior.validate_native(rows, origin, complete=complete)
    for row in rows:
        member, lead = prior.integer(row['member'], 'member'), prior.integer(row['lead_hours'], 'lead')
        valid = datetime.fromisoformat(prior.weather_issue(origin)) + timedelta(hours=lead)
        expected = {'native_provider_code': 'kwbc', 'native_subcentre': 2,
                    'native_process_identifier': 107, 'native_ensemble_perturbations': 30,
                    'native_grid_points': 259920, 'native_grid_type': 'regular_ll',
                    'native_product_template': 11 if row['short_name'] == 'APCP' else 1,
                    'native_valid_date': int(valid.strftime('%Y%m%d')),
                    'native_valid_time': int(valid.strftime('%H%M'))}
        if (row.get('native_source_evidence') != 'decoded_provider_ensemble_grid_validity_bitmap'
                or row.get('native_point_mask_valid') not in (True, 'True')):
            raise ValueError('Missing independent native provider/grid/bitmap evidence')
        for key, value in expected.items():
            observed = row.get(key)
            if type(value) is int:
                observed = prior.integer(observed, key)
            if observed != value:
                raise ValueError('Native source evidence mismatch: ' + key)
        if (prior.integer(row.get('native_ensemble_type'), 'ensemble type') not in ({1} if member == 0 else {2, 3})
                or prior.integer(row.get('native_bitmap_present'), 'bitmap presence') not in (0, 1)):
            raise ValueError('Native ensemble or bitmap evidence mismatch')
        stamp = parsedate_to_datetime(row.get('index_last_modified') or '')
        if stamp.tzinfo is None or stamp > prior.information_cutoff(origin):
            raise ValueError('Index modification time exceeds the study deadline')
    return check


def extract_task(task, budget, directory, object_inventory):
    origin, member, lead = task['study_origin'], task['member'], task['lead_hours']
    issue, url = prior.weather_issue(origin), task['object_url']
    if task != {'study_origin': origin, 'weather_issue_date': issue, 'member': member,
                'lead_hours': lead, 'object_url': legacy.object_url(issue, member, lead)}:
        raise ValueError('Native task does not match its registered initialization')
    key = url.removeprefix(legacy.HTTP_ROOT + '/')
    index, index_headers = cached_response(url + '.idx', budget, directory, object_inventory[key + '.idx'])
    entries = legacy.parse_idx(index.decode('utf-8', errors='strict'))
    if any(':d=' + issue.replace('-', '') + '00:' not in row['raw'] for row in entries):
        raise ValueError('Native index contains another source initialization')
    rows = []
    for entry in legacy.select_ranges(entries, lead):
        raw, headers = cached_response(url, budget, directory, object_inventory[key],
                                       start=entry['start'], end=entry['end'])
        point = legacy.decode_message(raw, entry['short_name'], lead)
        surfaces = prior.decode_surface_evidence(raw, entry['short_name'])
        source = daily.decode_source_evidence(raw, entry['short_name'], issue, member, lead)
        index_path = directory / 'indexes' / (legacy.sha256_bytes(index) + '.idx')
        message_path = directory / 'native_messages' / (legacy.sha256_bytes(raw) + '.grib')
        rows.append({'study_origin': origin, 'weather_issue_date': issue, 'cycle_hour_utc': 0,
                     'member': member, 'lead_hours': lead, **point, **surfaces, **source,
                     'object_url': url, 'byte_start': entry['start'], 'byte_end': entry['end'],
                     'index_sha256': legacy.sha256_bytes(index), 'index_line': entry['raw'],
                     'retained_index_path': str(index_path.resolve()),
                     'retained_message_path': str(message_path.resolve()),
                     'etag': headers['etag'], 'last_modified': headers['last_modified'],
                     'index_etag': index_headers['etag'], 'index_last_modified': index_headers['last_modified'],
                     'interval_evidence': 'decoded_grib_message', 'time_contract': prior.CONTRACT})
    validate_source_rows(rows, origin)
    return rows


def validate_cached_task(task, record, object_inventory, *, redecode=False):
    if record.get('task') != task or record.get('time_contract') != prior.CONTRACT:
        raise ValueError('Cached native task identity or contract differs')
    rows = record['rows']
    expected = {(task['member'], variable, task['lead_hours']) for variable in ('APCP', 'SOILW')}
    if len(rows) != 2 or {(row['member'], row['short_name'], row['lead_hours']) for row in rows} != expected:
        raise ValueError('Cached task does not contain exactly its two native fields')
    for row in rows:
        raw = Path(row['retained_message_path']).read_bytes()
        index = Path(row['retained_index_path']).read_bytes()
        if (legacy.sha256_bytes(raw) != row['message_sha256'] or len(raw) != row['message_bytes']
                or legacy.sha256_bytes(index) != row['index_sha256']):
            raise ValueError('Retained cached native evidence checksum mismatch')
        key = task['object_url'].removeprefix(legacy.HTTP_ROOT + '/')
        if len(index) != object_inventory[key + '.idx']['size']:
            raise ValueError('Cached index byte count differs from its retained object inventory')
        compare_archive_headers({'etag': row['etag'], 'last_modified': row['last_modified'],
                                 'content_range': f'bytes {row["byte_start"]}-{row["byte_end"]}/{object_inventory[key]["size"]}'},
                                object_inventory[key], start=row['byte_start'], end=row['byte_end'])
        compare_archive_headers({'etag': row['index_etag'], 'last_modified': row['index_last_modified']},
                                object_inventory[key + '.idx'])
        selected = legacy.select_ranges(legacy.parse_idx(index.decode('utf-8')), task['lead_hours'])
        match = [entry for entry in selected if entry['short_name'] == row['short_name']]
        if (len(match) != 1 or match[0]['start'] != row['byte_start'] or match[0]['end'] != row['byte_end']
                or match[0]['raw'] != row['index_line']):
            raise ValueError('Cached range differs from its retained index')
        if redecode:
            decoded = {**legacy.decode_message(raw, row['short_name'], task['lead_hours']),
                       **prior.decode_surface_evidence(raw, row['short_name']),
                       **daily.decode_source_evidence(raw, row['short_name'], task['weather_issue_date'],
                                                     task['member'], task['lead_hours'])}
            if any(row.get(name) != value for name, value in decoded.items()):
                raise ValueError('Cached point does not reproduce its retained native message')
    validate_source_rows(rows, task['study_origin'])
    return rows


def immutable_csv(path, rows):
    if not rows or any(not isinstance(row, dict) for row in rows):
        raise ValueError('Forecast tables require nonempty dictionary rows')
    columns = set(rows[0])
    if not columns or any(not isinstance(name, str) for name in columns):
        raise ValueError('Forecast tables require named columns')
    if any(set(row) != columns for row in rows):
        raise ValueError('Forecast table rows have inconsistent schemas')
    buffer = io.StringIO(newline='')
    # JSON caches sort dictionary keys. Use the same column order for freshly
    # decoded rows and cached rows, without changing row order or values.
    writer = csv.DictWriter(buffer, fieldnames=sorted(columns))
    writer.writeheader()
    writer.writerows(rows)
    raw = buffer.getvalue().encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('Refusing to overwrite a different completed forecast table')
    else:
        with path.open('xb') as handle:
            handle.write(raw)


def pilot(config, output_root, *, resume=False, maximum_bytes=None):
    with locked_output(output_root, config, resume) as output:
        inventory_receipt = read_json(output / 'inventory/receipt.json')
        if (inventory_receipt.get('status') != 'complete'
                or inventory_receipt.get('completed_origins') != config['expected_origin_count']):
            raise ValueError('Complete the registered 51-origin inventory before the pilot')
        for item in inventory_receipt['origins']:
            checked_identity(item['inventory'])
        origin = config['pilot_origin']
        inventory_path = output / 'inventory' / f'origin={origin}.json'
        inventory_data = validate_inventory(read_json(inventory_path), origin)
        if not inventory_data['all_retained_timestamps_eligible']:
            raise ValueError('The pilot inventory has missing or deadline-ineligible native objects')
        directory, budget = stage_budget(output, config, 'pilot', maximum_bytes)
        for name in ('indexes', 'native_messages', 'responses', 'tasks'):
            (directory / name).mkdir(exist_ok=True)
        tasks = pilot_tasks(origin)
        immutable_json(directory / 'tasks.json', tasks)
        immutable_json(directory / 'inventory_binding.json', metadata.identity(inventory_path))
        receipt = {'schema_version': SCHEMA_VERSION, 'kind': 'gefs_prior_cycle_complete_path_pilot',
                   'study_origin': origin, 'weather_issue_date': prior.weather_issue(origin),
                   'time_contract': prior.CONTRACT, 'status': 'running', 'started_at_utc': metadata.now(),
                   'total_tasks': len(tasks), 'completed_tasks': 0, 'native_rows': 0,
                   'complete_28_day_path': False, 'all31_means_qualified': False,
                   'model_fits_started': 0, 'source_recipe_adopted': False,
                   'first_publication_proven': False, 'remaining_50_full_paths_started': False,
                   'inventory': metadata.identity(inventory_path), 'environment': daily.environment_evidence()}
        rows, failure = [], None
        try:
            for task in tasks:
                receipt['current_task'] = task
                path = directory / 'tasks' / (task_key(task) + '.json')
                if path.exists():
                    task_rows = validate_cached_task(task, read_json(path), inventory_data['objects'])
                else:
                    task_rows = extract_task(task, budget, directory, inventory_data['objects'])
                    immutable_json(path, {'task': task, 'time_contract': prior.CONTRACT, 'rows': task_rows})
                rows.extend(task_rows)
                receipt.update(completed_tasks=receipt['completed_tasks'] + 1, native_rows=len(rows),
                               **ledger_summary(budget))
                legacy.atomic_json(directory / 'receipt.json', receipt)
                if receipt['completed_tasks'] % 8 == 0:
                    print(json.dumps({'stage': 'pilot', 'completed_tasks': receipt['completed_tasks'],
                                      'total_tasks': len(tasks), **ledger_summary(budget)}), flush=True)
                if receipt['completed_tasks'] % 32 == 0:
                    check_resources(output, config['resource_limits'])
            checks = validate_source_rows(rows, origin, complete=True)
            member_rows = prior.aggregate_daily(rows, origin)
            means = prior.member_means(member_rows, origin)
            for name, values in (('native_points.csv', rows), ('daily_members.csv', member_rows), ('daily_means.csv', means)):
                immutable_csv(directory / name, values)
            receipt.update(status='complete', complete_28_day_path=True, all31_means_qualified=True,
                           checks=checks, native_points=metadata.identity(directory / 'native_points.csv'),
                           daily_members=metadata.identity(directory / 'daily_members.csv'),
                           daily_means=metadata.identity(directory / 'daily_means.csv'),
                           retained_bytes=check_resources(output, config['resource_limits']))
            receipt.pop('current_task', None)
            daily.verify_source_freeze(output)
        except BaseException as error:
            failure = error
            receipt.update(status='incomplete', error_type=type(error).__name__, error=str(error))
        finally:
            receipt.update(finished_at_utc=metadata.now(), **ledger_summary(budget))
            legacy.atomic_json(directory / 'receipt.json', receipt)
        if isinstance(failure, (KeyboardInterrupt, SystemExit)):
            raise failure
        return receipt


def verify_pilot(config, output_root):
    """Offline replay checks native messages and all three derived tables."""
    output = runtime_root(output_root)
    if read_json(output / 'specification.json') != make_plan(config):
        raise ValueError('Preparation specification differs from the declared configuration')
    daily.verify_source_freeze(output)
    directory, origin = output / 'pilot', config['pilot_origin']
    receipt = read_json(directory / 'receipt.json')
    if receipt.get('status') != 'complete':
        raise ValueError('An incomplete pilot cannot be verified as a complete path')
    inventory_data = validate_inventory(read_json(output / 'inventory' / f'origin={origin}.json'), origin)
    checked_identity(read_json(directory / 'inventory_binding.json'))
    for name in ('native_points', 'daily_members', 'daily_means'):
        checked_identity(receipt[name])
    rows = []
    for task in pilot_tasks(origin):
        rows.extend(validate_cached_task(task, read_json(directory / 'tasks' / (task_key(task) + '.json')),
                                         inventory_data['objects'], redecode=True))
    validate_source_rows(rows, origin, complete=True)
    for name, values in (('native_points.csv', rows), ('daily_members.csv', prior.aggregate_daily(rows, origin)),
                         ('daily_means.csv', prior.member_means(prior.aggregate_daily(rows, origin), origin))):
        immutable_csv(directory / name, values)
    return {'status': 'verified', 'kind': 'gefs_prior_cycle_offline_native_replay', 'study_origin': origin,
            'native_rows_redecoded': len(rows), 'daily_members_reproduced': 868,
            'daily_means_reproduced': 28, 'network_requests': 0, 'model_fits_started': 0,
            'first_publication_proven': False, 'source_recipe_adopted': False}


def status(output_root):
    output = runtime_root(output_root)
    result = {'kind': 'gefs_prior_cycle_preparation_status', 'output_root': str(output)}
    for name in ('inventory', 'pilot'):
        path = output / name / 'receipt.json'
        if path.exists():
            record = read_json(path)
            result[name] = {key: record[key] for key in ('status', 'completed_origins', 'total_origins',
                            'completed_tasks', 'total_tasks', 'native_rows', 'complete_28_day_path',
                            'response_body_bytes_charged', 'body_cap_bytes', 'error') if key in record}
        else:
            result[name] = {'status': 'not_started'}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('plan', 'inventory', 'pilot', 'verify', 'status'), nargs='?', default='plan')
    parser.add_argument('--configuration', type=Path, default=DEFAULT_CONFIG)
    parser.add_argument('--output-root', type=Path)
    parser.add_argument('--execute', action='store_true', help='Explicitly permit the selected bounded network stage')
    parser.add_argument('--resume', action='store_true', help='Resume the same immutable specification and cumulative allowance')
    parser.add_argument('--maximum-payload-bytes', type=int)
    args = parser.parse_args(argv)
    config = load_configuration(args.configuration)
    output = args.output_root or Path(config['output_root'])
    if args.stage in ('inventory', 'pilot'):
        if not args.execute:
            parser.error('Network stages require explicit --execute; the default plan uses no network')
        result = (inventory if args.stage == 'inventory' else pilot)(config, output, resume=args.resume,
                                                                    maximum_bytes=args.maximum_payload_bytes)
    else:
        if args.execute or args.resume or args.maximum_payload_bytes is not None:
            parser.error('--execute, --resume and payload allowances apply only to network stages')
        if args.stage == 'plan':
            result = make_plan(config)
        elif args.stage == 'verify':
            result = verify_pilot(config, output)
        else:
            result = status(output)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if result.get('status') == 'incomplete' else 0


if __name__ == '__main__':
    raise SystemExit(main())
