#!/usr/bin/env python3
"""One diagnostic UTC month and a deterministic, unlaunched history manifest.

Native JSON is retained losslessly as gzip with both content identities. No
current-data capture establishes historical availability or adopts a quality
policy. The qualified daily quadrature is unchanged.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import fcntl
import gzip
import hashlib
import http.client
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlencode, urlparse

import qualify_usgs_modern_overlap as modern

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE = BASE/'overnight_input_preparation_20261210_r01/usgs_month_r01'
CONTRACT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd/config/weather_to_refit_mean_control_contract_20261209.json')
PREVIOUS = BASE/'common_input_release_20261209_r01/source_qualification_20261210_r01/usgs_r01'
OLD_COVERAGE = BASE/'common_input_release_20261209_r01/source_correspondence_20261209_r01/gauge_coverage.r01/audit.json'
KIND = 'usgs_utc_history_diagnostic_month_pilot_v1'
AUTH_KIND = 'usgs_utc_history_diagnostic_month_authorization_v1'
LIMITS = dict(attempts=1, body_wire_bytes=2*1024**2, header_bytes=16*1024,
              retained_bytes=3*1024**2, workers=1, execution_seconds=180,
              timeout_seconds=30, maximum_features=10000)
FLAGS = dict(source_adopted=False, quality_policy_adopted=False, source_policy_adopted=False,
    historical_source_release=False, historical_publication_status='UNKNOWN',
    full_history_acquisition_authorized=False, full_history_requests_started=0,
    full_1993_history_qualified=False, original_publication_vintage_reconstructed=False,
    existing_gauge_inputs_modified=False, reference_results_modified=False,
    article_modified=False, model_fits_started=0, fitting_authorized=False,
    legacy_91_meaning_resolved=False)


def require(ok, reason):
    if not ok: raise ValueError(reason)


def identity(path):
    return modern.identity(path)


def checked(ref):
    return modern.previous.checked(ref)


def read(path):
    return json.loads(Path(path).read_bytes())


def now():
    return datetime.now(timezone.utc).isoformat()


def sources():
    return [identity(__file__), *modern.sources()]


def save(path, value):
    return modern.save(path, value)


def raw_sha(raw):
    return hashlib.sha256(raw).hexdigest()


def request_task(start='1993-01-01', end='1993-02-01'):
    require(modern.gauge.midnight(end) > modern.gauge.midnight(start), 'Positive UTC window required')
    return dict(name='199301_utc_month', method='GET', start_day=start, end_exclusive=end,
        max_body_bytes=LIMITS['body_wire_bytes'], url=modern.ROOT+'continuous/items?'+urlencode(dict(
            f='json', time_series_id='81fdf73e98614040959b5c3b2dcc7423',
            datetime=start+'T00:00:00Z/'+end+'T00:00:00Z', limit=10000)))


def parent():
    receipt_path = PREVIOUS/'capture.r02/receipt.json'
    require(identity(receipt_path)['sha256'] == '02c4197fdc14dee37fd9ba5c9dab18ddfba484b75057e4cc0f04692890f899bd',
            'Exact reviewed two-day modern overlap required')
    receipt = read(receipt_path)
    require(receipt['status'] == 'passed_interface_overlap_qualification' and receipt['request_attempts'] == 3
            and receipt['response_body_wire_bytes'] == 102975 and receipt['response_header_bytes'] == 3210,
            'Reviewed parent scope or cumulative costs differ')
    metadata = read(checked(receipt['metadata_response']))
    selected = modern.select_series(metadata)
    require(selected['time_series_id'] == '81fdf73e98614040959b5c3b2dcc7423' and
            selected['metadata']['statistic_id'] == '00011', 'Qualified instantaneous series differs')
    prior_plan = read(checked(receipt['plan']))
    old = read(OLD_COVERAGE); calendar = checked(old['calendar'])
    require(old['counts'] == dict(approved_only_candidate_complete=37, baseline_complete=40,
            calendar_days=10979, retained_native_window=43), 'Retained diagnostic coverage baseline changed')
    return dict(receipt=identity(receipt_path), metadata=receipt['metadata_response'], selected_series=selected,
        ledgers=[receipt['parent_ledger'], identity(PREVIOUS/'capture.r02/requests.jsonl')],
        prior_scope_costs=dict(attempts=3, body_wire_bytes=102975, header_bytes=3210),
        overlap_modern=receipt['observations'][0]['response'],
        overlap_legacy=prior_plan['overlaps'][0]['legacy'],
        coverage_audit=identity(OLD_COVERAGE), coverage_calendar=identity(calendar),
        existing_diagnostic_counts=old['counts'], old_scope_not_extended=True)


def make_manifest(contract=CONTRACT):
    """The complete acquisition proposal is deterministic and never executed."""
    ref = identity(contract); settings = read(contract)['settled_invariants']
    origins = settings['registered_input_origins']
    require(len(origins) == 51 and origins == sorted(set(origins)) and
            settings['historical_calendar_start'] == '1993-01-01' and
            settings['forecast_target_day_offsets'] == list(range(1, 29)), 'Fixed study calendar required')
    start = date(1993, 1, 1)
    end = date.fromisoformat(origins[-1])+timedelta(days=29)
    require(end == date(2023, 1, 23), 'Registered calendar endpoint differs')
    chunks, point = [], start
    while point < end:
        following = date(point.year+1, 1, 1) if point.month == 12 else date(point.year, point.month+1, 1)
        following = min(following, end)
        n = (following-point).days
        chunks.append(dict(chunk=point.strftime('%Y%m'), start_day=point.isoformat(),
                           end_exclusive=following.isoformat(), days=n))
        point = following
    require(len(chunks) == 361 and sum(row['days'] for row in chunks) == 10979, 'Calendar partition differs')
    prior = parent(); receipt = read(prior['receipt']['path'])
    measurements = []
    for row in receipt['observations']:
        raw = checked(row['response']).read_bytes(); payload = json.loads(raw)
        packed = gzip.compress(raw, compresslevel=9, mtime=0)
        require(gzip.decompress(packed) == raw, 'Lossless planning compression failed')
        measurements.append(dict(day=row['day'], native=row['response'],
            points=len(payload['features']), native_bytes=len(raw), local_gzip9_bytes=len(packed)))
    total_points = sum(row['points'] for row in measurements)
    per_native = sum(row['native_bytes'] for row in measurements)/total_points
    per_gzip = sum(row['local_gzip9_bytes'] for row in measurements)/total_points
    scenarios = []
    for minutes in (15, 5, 1):
        points = 10979*1440//minutes+1
        scenarios.append(dict(cadence_minutes=minutes, unique_points_if_dense=points,
            extrapolated_native_bytes=round(points*per_native),
            extrapolated_gzip_bytes=round(points*per_gzip),
            maximum_31_day_points=31*1440//minutes+1))
    return dict(kind='usgs_utc_history_361_chunk_proposal_v1', contract=ref,
        source_bindings=sources(), information_deadline='T23:59:00Z', origins=origins,
        history_start=start.isoformat(), calendar_end_exclusive=end.isoformat(), calendar_days=10979,
        completed_history_latest_at_max_origin='2022-12-24', chunks=chunks,
        shared_chunk_boundary_timestamps=360, series_id=prior['selected_series']['time_series_id'],
        parameter_code='00060', statistic_id='00011', units='ft^3/s',
        operator=modern.gauge.CONTRACT, maximum_native_gap_seconds=3600,
        source_payload_measurements=measurements, dense_scenarios=scenarios,
        extrapolation_warning='Two-day payload-based planning only; cadence, compression, pagination and throughput are unproven for other dates.',
        completion_eta=None, aggregate_allocation_selected=False, automatically_execute_chunks=False,
        future_requirements=['source-bound finite aggregate body/header/attempt limits',
            'registered shared retention allocation including compressed native evidence and all logs',
            'qualified pagination/cadence and boundary-conflict handling',
            'appropriate private USGS API access for sustained retrieval',
            'separate quality, numerical-edition and publication eligibility decisions'], **FLAGS)


def make_plan(manifest_path=None):
    manifest_path = STAGE.parent/'usgs.manifest.json' if manifest_path is None else Path(manifest_path)
    manifest_ref = identity(manifest_path); manifest = read(manifest_path)
    require(manifest == make_manifest(manifest['contract']['path']), 'Exact deterministic proposal manifest required')
    p = parent()
    for ref in p['ledgers']: checked(ref)
    checked(p['overlap_modern']); checked(p['overlap_legacy']['response'])
    return dict(kind=KIND, created_utc=now(), source_bindings=sources(), limits=LIMITS,
        manifest=manifest_ref, parent=p, task=request_task(),
        capture_scope='OnlyJanuary1993UTCmonth; proposal manifest is not executable authority',
        quality_candidate='Approved and no other qualifier; diagnostic and unadopted',
        native_retention='gzip9 mtime0 lossless raw JSON; retain compressed and uncompressed SHA256',
        no_plaintext_native_disk_copy=True, maximum_full_history_gets=0, **FLAGS)


def compare_overlaps(payload, p):
    current = {modern.gauge.utc_stamp(f['properties']['time']): f['properties'] for f in payload['features']}
    reports = []
    for kind in ('modern', 'legacy'):
        if kind == 'modern':
            raw = read(checked(p['overlap_modern']))
            old = {modern.gauge.utc_stamp(f['properties']['time']): dict(
                value=f['properties']['value'], qualifier=f['properties']['qualifier'],
                approval=f['properties']['approval_status']) for f in raw['features']}
        else:
            old_ref = p['overlap_legacy']; raw = read(checked(old_ref['response']))
            rows, _ = modern.gauge.parse_samples(raw, old_ref['start_day'], old_ref['end_exclusive'])
            old = {modern.gauge.utc_stamp(r['timestamp_utc']): dict(value=r['native_value_text'],
                qualifier=r['qualifiers'], approval=None) for r in rows}
        common = sorted(old.keys() & current.keys())
        differences, flags = [], 0
        for stamp in common:
            before, after = old[stamp], current[stamp]
            try:
                equal = modern.Decimal(before['value']) == modern.Decimal(after['value'])
            except Exception:
                equal = before['value'] == after['value']
            if not equal:
                differences.append(dict(timestamp_utc=stamp.isoformat(), old=before['value'], current=after['value']))
            flags += before['qualifier'] != after['qualifier'] or before['approval'] != after['approval_status']
        reports.append(dict(edition=kind, common_timestamps=len(common), earlier_only_timestamps=len(old.keys()-current.keys()),
            changed_values=len(differences), examples=differences[:5], quality_encoding_differences=flags,
            numeric_revision_policy='Retain both captures; no automatic overwrite or reconciliation',
            omitted_modern_flag_does_not_decode_legacy_91=True))
    return reports


def analyze(payload, p):
    features = modern.collection(payload)
    require(0 < len(features) <= LIMITS['maximum_features'], 'Empty or oversized feature page')
    start, end = [modern.gauge.midnight(p['task'][key]) for key in ('start_day', 'end_exclusive')]
    stamps = [modern.gauge.utc_stamp(f['properties'].get('time')) for f in features]
    ids = [f.get('id') for f in features if f.get('id') is not None]
    require(all(start <= stamp <= end for stamp in stamps), 'Monthly response outside exact UTC window')
    require(len(set(stamps)) == len(stamps) and len(set(ids)) == len(ids), 'Duplicate month timestamps or feature IDs')
    previous_days = set()
    with checked(p['parent']['coverage_calendar']).open(newline='') as handle:
        for row in csv.DictReader(handle):
            if row['retained_native_window'] == 'True': previous_days.add(row['date'])
    days, day = [], start
    while day < end:
        following = day+timedelta(days=1); key = day.date().isoformat()
        selected = [f for f, stamp in zip(features, stamps) if day <= stamp <= following]
        if selected:
            samples, _ = modern.parse_observations(dict(type='FeatureCollection', features=selected, links=[]),
                key, p['parent']['selected_series'])
        else:
            samples = []
        baseline = modern.gauge.daily_means(samples, key, following.date().isoformat(), maximum_gap_seconds=3600)[0]
        masked = [dict(row, sample_valid=row['sample_valid'] and row['modern_approval_status'] == 'Approved'
                       and not row['modern_qualifier']) for row in samples]
        candidate = modern.gauge.daily_means(masked, key, following.date().isoformat(), maximum_gap_seconds=3600)[0]
        independent = modern.independent_mean(samples, key)
        require((independent is None) == (baseline['mean_discharge_cms'] is None), 'Independent integration eligibility differs')
        if independent is not None:
            require(math.isclose(float(independent), baseline['mean_discharge_cms'], rel_tol=5e-14, abs_tol=1e-12),
                    'Independent Decimal integration differs')
        days.append(dict(date=key, mean_discharge_cms=baseline['mean_discharge_cms'],
            numerically_complete=baseline['qualification_complete'], approved_no_other_flag_candidate_complete=candidate['qualification_complete'],
            actual_start_boundary=not ('missing_actual_start_boundary' in baseline['unqualified_reasons']),
            actual_end_boundary=not ('missing_actual_end_boundary' in baseline['unqualified_reasons']),
            native_samples_including_boundaries=len(samples),
            samples_invalid=sum(not row['sample_valid'] for row in samples),
            samples_not_approved=sum(row['modern_approval_status'] != 'Approved' for row in samples),
            samples_with_other_qualifier=sum(bool(row['modern_qualifier']) for row in samples),
            maximum_gap_seconds=baseline['maximum_observed_gap_seconds'], reason=baseline['unqualified_reasons'],
            previously_in_diagnostic_calendar=key in previous_days,
            native_samples_before_following_midnight=sum(modern.gauge.utc_stamp(row['timestamp_utc']) < following for row in samples),
            historical_publication_status='UNKNOWN', quality_policy_adopted=False, eligible_for_asof_release=False))
        day = following
    counts = Counter(str(f['properties'].get('qualifier')) for f in features)
    approvals = Counter(str(f['properties'].get('approval_status')) for f in features)
    return days, dict(requested_days=len(days), native_points=len(features),
        original_order_was_monotone=stamps == sorted(stamps),
        numerically_complete_days=sum(r['numerically_complete'] for r in days),
        approved_no_other_flag_candidate_days=sum(r['approved_no_other_flag_candidate_complete'] for r in days),
        newly_requested_days=sum(not r['previously_in_diagnostic_calendar'] for r in days),
        newly_observed_diagnostic_days=sum(not r['previously_in_diagnostic_calendar'] and
            r['native_samples_before_following_midnight'] > 0 for r in days),
        qualifier_counts=dict(counts), approval_counts=dict(approvals),
        method_category_counts=dict(Counter(str(f['properties'].get('method_category')) for f in features)),
        missing_or_incomplete_days=[r['date'] for r in days if not r['numerically_complete']],
        previous_diagnostic_counts=p['parent']['existing_diagnostic_counts'],
        previous_calendar_modified=False, overlaps=compare_overlaps(payload, p['parent']), **FLAGS)


def request_once(task, budget, connection_factory=None):
    require(task == budget['task'] and task == request_task(), 'Only the exact January1993 canonical task is authorized')
    require(budget['attempts'] == 0 and time.monotonic() < budget['deadline'], 'No retry or expired packet')
    parsed = urlparse(task['url'])
    require(parsed.scheme == 'https' and parsed.netloc == 'api.waterdata.usgs.gov' and
            parsed.path == '/ogcapi/v1/collections/continuous/items', 'Qualified source path required')
    budget['attempts'] = 1; cap = LIMITS['body_wire_bytes']; clean = headers_complete = False
    budget['event']('request', method='GET', url=task['url'], body_reservation=cap,
                    header_reservation=LIMITS['header_bytes'])
    reader = response = connection = None
    try:
        require(time.monotonic() < budget['deadline'], 'Deadline crossed during request reservation')
        def response_class(sock, **kwargs):
            class Unbuffered:
                def makefile(self, mode): return sock.makefile(mode, buffering=0)
            obj = http.client.HTTPResponse(Unbuffered(), **kwargs); original = obj.begin
            def begin():
                nonlocal reader, headers_complete
                reader = modern.WireReader(obj.fp, budget, cap, sock); obj.fp = reader
                try:
                    result = original(); headers_complete = True; return result
                finally: reader.header = False
            obj.begin = begin; return obj
        connection = (connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(30, max(.001, budget['deadline']-time.monotonic())), context=ssl.create_default_context())
        connection.response_class = response_class
        require(time.monotonic() < budget['deadline'], 'Deadline crossed during SSL setup')
        if hasattr(connection, 'connect'): connection.connect()
        require(time.monotonic() < budget['deadline'], 'Deadline crossed before HTTP send')
        connection.request('GET', parsed.path+'?'+parsed.query, headers={
            'Accept-Encoding': 'identity', 'Accept': 'application/geo+json, application/json',
            'Connection': 'close', 'User-Agent': 'Project1-USGS-single-UTC-month/1.0'})
        response = connection.getresponse(); headers = dict(response.headers)
        selected_headers = {key: headers[key] for key in headers if key.lower() in
            {'content-type','content-length','transfer-encoding','content-encoding','content-range',
             'date','last-modified','etag','retry-after','location','api-version'}}
        budget['event']('response_headers', url=task['url'], status=response.status, headers=selected_headers)
        require(response.status == 200 and not response.headers.get('Location') and
                not response.headers.get('Retry-After'), 'HTTP failure, redirect or rate limit; no retry')
        require(response.headers.get('Content-Encoding') in (None, '', 'identity'), 'Source compression refused; local gzip only')
        require(all(len(response.headers.get_all(k, [])) <= 1 for k in
            ('Content-Length', 'Transfer-Encoding', 'Content-Encoding', 'Location', 'Retry-After')), 'Ambiguous framing')
        transfer, declared = response.headers.get('Transfer-Encoding'), response.headers.get('Content-Length')
        require(transfer in (None, 'chunked') and not (transfer and declared), 'Ambiguous or unsupported transfer framing')
        require(declared is None or declared.isdecimal() and 0 < int(declared) <= cap, 'Declared response exceeds allowance')
        body = bytearray()
        while True:
            require(time.monotonic() < budget['deadline'], 'Finite packet deadline')
            block = response.read(16384)
            if not block: break
            body.extend(block)
        require(bool(body) and (declared is None or len(body) == int(declared)), 'Empty or truncated native response')
        clean = True; return bytes(body), headers
    finally:
        try:
            if not clean:
                remainder = max(0, cap-budget['body'])
                budget['body'] += remainder; budget['uncertain_body'] += remainder
            if not headers_complete:
                remainder = max(0, LIMITS['header_bytes']-budget['header'])
                budget['header'] += remainder; budget['uncertain_header'] += remainder
            budget['event']('request_settled', url=task['url'], attempts=budget['attempts'], clean=clean,
                cumulative_body_wire_bytes=budget['body'], cumulative_header_bytes=budget['header'],
                uncertain_body_bytes=budget['uncertain_body'], uncertain_header_bytes=budget['uncertain_header'])
        finally:
            try:
                if response: response.close()
            finally:
                if connection: connection.close()


def append_event(path, event, fields, retain_limit):
    """One durable reservation/headers/settlement; fragmentation adds no rows."""
    if event == 'wire_charge': return
    require(event in ('request', 'response_headers', 'request_settled'), 'Unknown transport event')
    raw = (json.dumps(dict(at_utc=now(), event=event, **fields), sort_keys=True)+'\n').encode()
    require(len(raw) <= 32768 and retained()+len(raw)+65536 <= retain_limit,
            'Durable ledger/report retention reserve reached')
    path = Path(path)
    if path.exists() and path.stat().st_size:
        with path.open('rb') as handle:
            handle.seek(-1, 2)
            require(handle.read(1) == b'\n', 'Torn durable ledger cannot be appended')
    require((path.stat().st_size if path.exists() else 0)+len(raw) <= 65536, 'Compact ledger64KiB ceiling reached')
    with path.open('ab') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


def reconcile_ledger(path, *, request_started):
    """Independent durable closure; any ambiguous sole request gets full caps."""
    path = Path(path)
    oversized = path.exists() and path.stat().st_size > 65536
    raw = path.read_bytes() if path.exists() and not oversized else b''
    rows, issue = [], 'ledger_exceeds64KiB_ceiling' if oversized else None
    if raw and not raw.endswith(b'\n'): issue = 'truncated_ledger_tail'
    for line in raw.splitlines():
        try: rows.append(json.loads(line))
        except (ValueError, TypeError): issue = 'malformed_ledger_record'; break
    requests = sum(row.get('event') == 'request' for row in rows if isinstance(row, dict))
    seen, opened, settlement, header_status = False, False, None, None
    try:
        for row in rows:
            event = row['event']
            if event == 'request':
                require(not seen and row['method'] == 'GET' and row['url'] == request_task()['url'] and
                    row['body_reservation'] == LIMITS['body_wire_bytes'] and
                    row['header_reservation'] == LIMITS['header_bytes'], 'Invalid or repeated durable reservation')
                seen = opened = True
            elif event == 'response_headers':
                require(opened and header_status is None and row['url'] == request_task()['url'] and
                    type(row['status']) is int and 100 <= row['status'] <= 599,
                    'Missing, duplicate or unowned durable HTTP status')
                header_status = row['status']
            elif event == 'request_settled':
                require(opened and row['url'] == request_task()['url'] and type(row['attempts']) is int and
                    row['attempts'] == 1 and type(row['clean']) is bool and
                    (not row['clean'] or header_status == 200), 'Invalid durable settlement or unproven clean HTTP200')
                body, header, ub, uh = [row[k] for k in ('cumulative_body_wire_bytes',
                    'cumulative_header_bytes','uncertain_body_bytes','uncertain_header_bytes')]
                require(all(type(n) is int for n in (body,header,ub,uh)) and
                    0 <= ub <= body <= LIMITS['body_wire_bytes'] and 0 <= uh <= header <= LIMITS['header_bytes'] and
                    (row['clean'] or body == LIMITS['body_wire_bytes']), 'Settlement differs from finite reservation')
                settlement = dict(attempts=1, body=body, header=header, uncertain_body=ub, uncertain_header=uh)
                opened = False
            else: raise ValueError('Unknown durable event')
    except (KeyError, TypeError, ValueError) as error:
        issue = 'unqualified_ledger: '+str(error)[:200]
    ambiguous = bool(issue or opened or request_started and not settlement)
    if ambiguous:
        n = max(1, requests)
        costs = dict(attempts=n, body=n*LIMITS['body_wire_bytes'], header=n*LIMITS['header_bytes'],
            uncertain_body=n*LIMITS['body_wire_bytes'], uncertain_header=n*LIMITS['header_bytes'])
    else:
        costs = settlement or dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    ledger = (dict(path=str(path.resolve()), bytes=len(raw), sha256=raw_sha(raw)) if path.exists() and not oversized
        else dict(path=str(path.resolve()), bytes=path.stat().st_size, sha256=None, reason='Oversized ledger not read')
        if oversized else None)
    return dict(costs=costs, ledger=ledger, unsettled_or_ambiguous=ambiguous, error=issue,
        conservative_full_reservation_charged=ambiguous,
        within_limits=not oversized and costs['attempts'] <= 1 and costs['body'] <= LIMITS['body_wire_bytes']
            and costs['header'] <= LIMITS['header_bytes'])


def retained():
    paths = list(STAGE.rglob('*'))
    require(not any(p.is_symlink() for p in paths), 'Retained package cannot hide symlinked outputs')
    return sum(p.stat().st_size for p in paths if p.is_file())


def execute(plan_path, authorization_path, guard, transport=request_once):
    auth_path = Path(authorization_path)
    p, a = read(plan_path), read(auth_path)
    output = Path(a.get('output', ''))
    require(a.get('kind') == AUTH_KIND and a.get('root_review_approved') is True and
        a.get('network_token') == 'root_serial_usgs_utc_month_r01' and a.get('plan') == identity(plan_path) and
        a.get('source_bindings') == sources() and a.get('limits') == LIMITS and
        a.get('maximum_full_history_gets') == 0 and a.get('output') == str(output.resolve()),
        'Exact finite source-bound first-month authority required')
    require(output.resolve() == output == STAGE and not output.exists(), 'Fresh exact pilot output required')
    retain_limit = a.get('maximum_retained_bytes', LIMITS['retained_bytes'])
    require(type(retain_limit) is int and 65536 <= retain_limit <= LIMITS['retained_bytes'],
            'Retained allowance can only narrow the3MiB ceiling')
    expires = modern.gauge.utc_stamp(a['expires_utc'])
    require(datetime.now(timezone.utc) < expires, 'Pilot authority expired')
    fresh = make_plan(checked(p['manifest']))
    require({k: v for k, v in p.items() if k != 'created_utc'} ==
            {k: v for k, v in fresh.items() if k != 'created_utc'}, 'Pilot evidence or source changed')
    lock = (STAGE.parent/'packet.lock').open('a+b'); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        require(retained() < retain_limit, 'Pilot own retention exhausted')
        guard(incoming=retain_limit-retained())
        save(STAGE.parent/'usgs_month.used.json', dict(plan=identity(plan_path), authorization=identity(auth_path),
            limits=LIMITS, retained_limit=retain_limit, maximum_full_history_gets=0, started_utc=now()))
        output.mkdir()
        def event(event, **fields):
            if event == 'wire_charge': return
            append_event(output/'requests.jsonl', event, fields, retain_limit)
        shared_guard = guard
        def own_guard(incoming):
            require(retained()+incoming <= retain_limit, 'Pilot own retention ceiling reached')
            shared_guard(incoming=incoming)
        budget = dict(task=p['task'], attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0,
            deadline=time.monotonic()+min(180, max(0, (expires-datetime.now(timezone.utc)).total_seconds())), event=event)
        report = dict(kind=KIND, plan=identity(plan_path), authorization=identity(auth_path),
            source_bindings=sources(), limits=LIMITS, retained_limit=retain_limit,
            parent=p['parent'], status='HOLD', **FLAGS)
        try:
            raw, headers = transport(p['task'], budget)
            packed = gzip.compress(raw, compresslevel=9, mtime=0)
            require(gzip.decompress(packed) == raw, 'Lossless native archive roundtrip failed')
            report['native_content_seen'] = dict(uncompressed_bytes=len(raw), uncompressed_sha256=raw_sha(raw),
                                                 gzip_bytes=len(packed), full_archive_retained=False)
            own_guard(len(packed)+65536)
            native = modern.save_raw(output/'native.response.json.gz', packed)
            report['native_archive'] = dict(gzip=native, uncompressed_bytes=len(raw), uncompressed_sha256=raw_sha(raw),
                local_compression='gzip9 mtime0; server requested identity; full native wire bytes remain charged')
            report['native_content_seen']['full_archive_retained'] = True
            days, summary = analyze(json.loads(raw), p)
            buffer = io.StringIO(newline=''); writer = csv.DictWriter(buffer, fieldnames=list(days[0]))
            writer.writeheader(); writer.writerows(days); table = buffer.getvalue().encode()
            own_guard(len(table)+65536)
            report.update(status='DIAGNOSTIC_MONTH_CAPTURED', summary=summary,
                daily_table=modern.save_raw(output/'utc_days.csv', table),
                full_month_numerically_complete=all(r['numerically_complete'] for r in days))
        except Exception as error:
            report.update(status='HOLD', error_type=type(error).__name__, error=str(error)[:512])
        accounting = reconcile_ledger(output/'requests.jsonl', request_started=budget['attempts'] > 0)
        costs = accounting['costs']
        if accounting['unsettled_or_ambiguous'] or not accounting['within_limits']:
            report.update(status='HOLD_ACCOUNTING', accounting_reason='Durable exposure requires full conservative charge')
        report.update(finished_utc=now(), accounting=accounting, request_attempts=costs['attempts'],
            response_body_wire_bytes=costs['body'], response_header_bytes=costs['header'],
            uncertain_body_bytes=costs['uncertain_body'], uncertain_header_bytes=costs['uncertain_header'])
        report['combined_diagnostic_costs'] = dict(
            attempts=p['parent']['prior_scope_costs']['attempts']+costs['attempts'],
            body_wire_bytes=p['parent']['prior_scope_costs']['body_wire_bytes']+costs['body'],
            header_bytes=p['parent']['prior_scope_costs']['header_bytes']+costs['header'],
            included_scopes=['modern_two_day_overlap', 'this_month_pilot'],
            earlier_legacy_campaigns='Preserved separately under their unchanged original receipts; not included in this subtotal',
            scopes_remain_separately_authorized=True)
        try: own_guard(65536)
        except Exception as error: report.update(status='HOLD', resource_error=str(error)[:300])
        save(output/'receipt.json', report)
        return report
    finally:
        lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization', type=Path, required=True)
    args = parser.parse_args(); a = read(args.authorization)
    helper = checked(a['guard_helper'])
    spec = importlib.util.spec_from_file_location('_bound_overnight_usgs_guard', helper)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    result = execute(checked(a['plan']), args.authorization, guard=module.resource_guard)
    print(json.dumps(dict(status=result['status'], request_attempts=result['request_attempts'],
        response_body_wire_bytes=result['response_body_wire_bytes'], source_adopted=False, model_fits_started=0)))


if __name__ == '__main__':
    main()
