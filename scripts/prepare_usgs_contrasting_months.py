#!/usr/bin/env python3
"""Two fixed diagnostic UTC months, with preserved native evidence and no retries.

This packet extends the cadence and cost evidence; it neither adopts a gauge
quality policy nor reconstructs historical publication vintages. Existing
captures and their exhausted request allowances remain immutable.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import http.client
import importlib.util
import io
import json
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlencode, urlparse

import prepare_usgs_utc_history_pilot as prior

modern = prior.modern
ROOT = prior.BASE/'physical_input_readiness_20261210_r01'
STAGE = ROOT/'gauge'
KIND = 'usgs_contrasting_utc_months_v1'
AUTH_KIND = 'usgs_contrasting_utc_months_authorization_v1'
MONTHS = (('201001', '2010-01-01', '2010-02-01'),
          ('202212', '2022-12-01', '2023-01-01'))
LIMITS = dict(attempts=2, body_wire_bytes=16*1024**2, header_bytes=32*1024,
              response_body_wire_bytes=8*1024**2, response_header_bytes=16*1024,
              retained_bytes=4*1024**2, maximum_features_per_page=10000,
              workers=1, execution_seconds=240, timeout_seconds=30)
FLAGS = dict(prior.FLAGS, historical_source_release=False,
             historical_publication_status='UNKNOWN', all_history_months_qualified=False)
require, identity, checked, read, save, now = (
    prior.require, prior.identity, prior.checked, prior.read, prior.save, prior.now)


def sources():
    paths = [Path(__file__), *[Path(ref['path']) for ref in prior.sources()]]
    return [identity(path) for path in dict.fromkeys(paths)]


def request_tasks():
    return [dict(name=name, method='GET', start_day=start, end_exclusive=end,
                 max_body_bytes=LIMITS['response_body_wire_bytes'],
                 url=modern.ROOT+'continuous/items?'+urlencode(dict(
                     f='json', time_series_id='81fdf73e98614040959b5c3b2dcc7423',
                     datetime=start+'T00:00:00Z/'+end+'T00:00:00Z', limit=10000)))
            for name, start, end in MONTHS]


def make_plan():
    parent = prior.parent()
    january_path = prior.STAGE/'receipt.json'
    january = read(january_path)
    require(january['status'] == 'DIAGNOSTIC_MONTH_CAPTURED' and
            january['summary']['numerically_complete_days'] == 31 and
            january['request_attempts'] == 1 and
            january['response_body_wire_bytes'] == 1473416 and
            january['response_header_bytes'] == 1085,
            'Reviewed January1993 diagnostic baseline required')
    checked(january['accounting']['ledger']); checked(january['native_archive']['gzip'])
    return dict(kind=KIND, created_utc=now(), source_bindings=sources(), limits=LIMITS,
                tasks=request_tasks(), parent=parent, january1993_receipt=identity(january_path),
                earlier_scopes=[dict(scope='modern_overlap', receipt=parent['receipt'],
                                     costs=parent['prior_scope_costs']),
                                dict(scope='january1993', receipt=identity(january_path),
                                     costs=dict(attempts=1, body_wire_bytes=1473416,
                                                header_bytes=1085))],
                native_retention='gzip9 mtime0; lossless full body before JSON interpretation',
                quality_candidate='Approved and no other qualifier; diagnostic and unadopted',
                pagination='One page per month; next link or incomplete match stops interpretation; never followed',
                maximum_full_history_gets=0, shared_archive_start='1993-01-01',
                publication_warning='Current API editions do not establish values published at the historical cutoff',
                **FLAGS)


def retained():
    paths = list(STAGE.rglob('*'))
    require(not any(path.is_symlink() for path in paths), 'No symlinked packet retention')
    return sum(path.stat().st_size for path in paths if path.is_file())


def request_once(task, budget, connection_factory=None):
    """Same qualified wire reader, with this packet's independent finite caps."""
    require(task in request_tasks() and task == budget['task'], 'Exact fixed diagnostic month required')
    require(budget['attempts'] == 0 and time.monotonic() < budget['deadline'], 'No retry or expired packet')
    parsed = urlparse(task['url'])
    require(parsed.scheme == 'https' and parsed.netloc == 'api.waterdata.usgs.gov' and
            parsed.path == '/ogcapi/v1/collections/continuous/items' and not parsed.fragment,
            'Qualified modern USGS observation source required')
    cap = task['max_body_bytes']; budget['attempts'] = 1
    budget['event']('request', method='GET', url=task['url'], body_reservation=cap,
                    header_reservation=LIMITS['response_header_bytes'])
    clean = headers_complete = False
    response = connection = None
    try:
        def response_class(sock, **kwargs):
            class Unbuffered:
                def makefile(self, mode): return sock.makefile(mode, buffering=0)
            obj = http.client.HTTPResponse(Unbuffered(), **kwargs); original = obj.begin
            def begin():
                nonlocal headers_complete
                reader = modern.WireReader(obj.fp, budget, cap, sock); obj.fp = reader
                try:
                    result = original(); headers_complete = True; return result
                finally: reader.header = False
            obj.begin = begin; return obj
        connection = (connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(LIMITS['timeout_seconds'], max(.001, budget['deadline']-time.monotonic())),
            context=ssl.create_default_context())
        connection.response_class = response_class
        if hasattr(connection, 'connect'): connection.connect()
        require(time.monotonic() < budget['deadline'], 'Deadline before HTTP send')
        connection.request('GET', parsed.path+'?'+parsed.query, headers={
            'Accept-Encoding': 'identity', 'Accept': 'application/geo+json, application/json',
            'Connection': 'close', 'User-Agent': 'Project1-USGS-contrasting-UTC-months/1.0'})
        response = connection.getresponse(); headers = dict(response.headers)
        selected = {key: headers[key] for key in headers if key.lower() in {
            'content-type','content-length','transfer-encoding','content-encoding','date',
            'last-modified','etag','retry-after','location','api-version'}}
        budget['event']('response_headers', url=task['url'], status=response.status, headers=selected)
        require(response.status == 200 and not response.headers.get('Location') and
                not response.headers.get('Retry-After'), 'HTTP failure, redirect or rate limit; no retry')
        require(response.headers.get('Content-Encoding') in (None, '', 'identity'), 'Server compression refused')
        require(all(len(response.headers.get_all(k, [])) <= 1 for k in
                    ('Content-Length','Transfer-Encoding','Content-Encoding','Location','Retry-After')),
                'Ambiguous response framing')
        transfer, declared = response.headers.get('Transfer-Encoding'), response.headers.get('Content-Length')
        require(transfer in (None, 'chunked') and not (transfer and declared), 'Unsupported transfer framing')
        require(declared is None or declared.isdecimal() and 0 < int(declared) <= cap,
                'Declared response exceeds allowance')
        body = bytearray()
        while True:
            require(time.monotonic() < budget['deadline'], 'Finite packet deadline')
            block = response.read(16384)
            if not block: break
            body.extend(block)
        require(body and (declared is None or len(body) == int(declared)), 'Empty or truncated native response')
        clean = True
        return bytes(body), headers
    finally:
        try:
            if not clean:
                missing = max(0, cap-budget['body'])
                budget['body'] += missing; budget['uncertain_body'] += missing
            if not headers_complete:
                missing = max(0, LIMITS['response_header_bytes']-budget['header'])
                budget['header'] += missing; budget['uncertain_header'] += missing
            budget['event']('request_settled', url=task['url'], attempts=budget['attempts'], clean=clean,
                cumulative_body_wire_bytes=budget['body'], cumulative_header_bytes=budget['header'],
                uncertain_body_bytes=budget['uncertain_body'], uncertain_header_bytes=budget['uncertain_header'])
        finally:
            try:
                if response: response.close()
            finally:
                if connection: connection.close()


def reconcile(path, task, request_started):
    """Read durable accounting independently; ambiguity consumes full reservation."""
    path = Path(path); raw = path.read_bytes() if path.exists() and path.stat().st_size <= 65536 else b''
    error = None; settlement = None; requests = 0; seen = opened = False; status = None
    try:
        require(not path.exists() or path.stat().st_size <= 65536, 'Ledger over64KiB')
        require(not raw or raw.endswith(b'\n'), 'Torn ledger tail')
        for line in raw.splitlines():
            row = json.loads(line); event = row['event']
            require(row['url'] == task['url'], 'Ledger URL differs')
            if event == 'request':
                requests += 1
                require(not seen and row['method'] == 'GET' and row['body_reservation'] == task['max_body_bytes']
                        and row['header_reservation'] == LIMITS['response_header_bytes'], 'Repeated or changed reservation')
                seen = opened = True
            elif event == 'response_headers':
                require(opened and status is None and type(row['status']) is int and
                        100 <= row['status'] <= 599, 'Unowned HTTP status')
                status = row['status']
            elif event == 'request_settled':
                require(opened and row['attempts'] == 1 and type(row['clean']) is bool and
                        (not row['clean'] or status == 200), 'Unowned settlement')
                values = [row[key] for key in ('cumulative_body_wire_bytes','cumulative_header_bytes',
                                              'uncertain_body_bytes','uncertain_header_bytes')]
                body, header, ub, uh = values
                require(all(type(n) is int for n in values) and
                        0 <= ub <= body <= task['max_body_bytes'] and
                        0 <= uh <= header <= LIMITS['response_header_bytes'] and
                        (row['clean'] or body == task['max_body_bytes']), 'Invalid settlement charge')
                settlement = dict(attempts=1, body=body, header=header, uncertain_body=ub, uncertain_header=uh)
                opened = False
            else: raise ValueError('Unknown ledger event')
    except (ValueError, TypeError, KeyError) as exc:
        error = str(exc)[:200]
    ambiguous = bool(error or opened or request_started and settlement is None)
    if ambiguous:
        n = max(1, requests)
        costs = dict(attempts=n, body=n*task['max_body_bytes'], header=n*LIMITS['response_header_bytes'],
                     uncertain_body=n*task['max_body_bytes'], uncertain_header=n*LIMITS['response_header_bytes'])
    else:
        costs = settlement or dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    return dict(costs=costs, ledger=identity(path) if path.exists() else None,
                unsettled_or_ambiguous=ambiguous, error=error,
                within_limits=not ambiguous and costs['attempts'] <= 1)


def cost_proposal(months):
    """Bound future planning by observed point density, not two-day compression."""
    measured = [month for month in months if month.get('summary') and month.get('native_archive')]
    scenarios = []
    if measured:
        per_point_raw = max(m['native_archive']['uncompressed_bytes']/m['summary']['native_points'] for m in measured)
        per_point_gzip = max(m['native_archive']['gzip']['bytes']/m['summary']['native_points'] for m in measured)
        for cadence in (15, 5, 1):
            points = 10979*1440//cadence+1
            max_month_points = 31*1440//cadence+1
            scenarios.append(dict(cadence_minutes=cadence, unique_points_if_dense=points,
                extrapolated_native_bytes=round(points*per_point_raw),
                extrapolated_gzip_bytes=round(points*per_point_gzip),
                maximum_31_day_points=max_month_points,
                one_page_10000_limit_sufficient=max_month_points <= 10000))
    return dict(calendar_days=10979, monthly_chunks=361, scenarios=scenarios,
        basis='Maximum observed bytes per point across these contrasting native captures',
        warning='Scenario extrapolations; retained native samples, cadence, pagination and throughput may change',
        storage_design=['Store each immutable compressed native month once with raw and compressed SHA256',
                        'Store compact UTC daily values, completeness and quality masks once',
                        'Origin views reference shared chunks and preserve cutoff-specific eligibility',
                        'Compare duplicate shared-midnight native values and metadata; hold conflicts',
                        'Do not interpolate missing endpoints or silently reconcile numerical editions'],
        full_history_requests_started=0, aggregate_allocation_selected=False,
        historical_publication_status='UNKNOWN', source_adopted=False)


def analyze_month(payload, plan, task):
    """Preserve the qualified operator and report observed, rather than assumed, cadence."""
    days, summary = prior.analyze(payload, dict(task=task, parent=plan['parent']))
    stamps = sorted(modern.gauge.utc_stamp(row['properties']['time'])
                    for row in payload['features'])
    gaps = [(right-left).total_seconds() for left, right in zip(stamps, stamps[1:])]
    summary['observed_spacing_seconds_counts'] = {
        str(gap): count for gap, count in sorted(Counter(gaps).items())}
    summary['first_native_timestamp_utc'] = stamps[0].isoformat()
    summary['last_native_timestamp_utc'] = stamps[-1].isoformat()
    summary['largest_observed_spacing_seconds'] = max(gaps) if gaps else None
    summary['observed_cadence_is_not_uninterrupted_history_proof'] = True
    return days, summary


def execute(plan_path, authorization_path, guard, transport=request_once):
    p, a = read(plan_path), read(authorization_path)
    require(a.get('kind') == AUTH_KIND and a.get('root_review_approved') is True and
            a.get('network_token') == 'root_serial_usgs_contrasting_months_r01' and
            a.get('plan') == identity(plan_path) and a.get('source_bindings') == sources() and
            a.get('limits') == LIMITS and a.get('maximum_full_history_gets') == 0 and
            a.get('output') == str(STAGE.resolve()), 'Exact bounded contrasting-month authority required')
    fresh = make_plan()
    require({k:v for k,v in fresh.items() if k != 'created_utc'} ==
            {k:v for k,v in p.items() if k != 'created_utc'}, 'Source or parent evidence changed')
    expires = modern.gauge.utc_stamp(a['expires_utc'])
    require(datetime.now(timezone.utc) < expires, 'Expired packet authority')
    retain_limit = a.get('maximum_retained_bytes')
    require(type(retain_limit) is int and 256*1024 <= retain_limit <= LIMITS['retained_bytes'],
            'Valid narrowed retention ceiling required')
    require(not STAGE.exists(), 'Fresh diagnostic packet required; no retry or resume')
    lock = (STAGE.parent/'usgs_contrasting.lock').open('a+b'); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        guard(incoming=retain_limit)
        save(STAGE.parent/'usgs_contrasting.used.json', dict(plan=identity(plan_path),
             authorization=identity(authorization_path), started_utc=now(), limits=LIMITS,
             prior_allowances_not_reset=True, maximum_full_history_gets=0))
        STAGE.mkdir()
        def own_guard(incoming):
            require(retained()+incoming <= retain_limit, 'Gauge diagnostic retention ceiling reached')
            guard(incoming=incoming)
        deadline = time.monotonic()+min(LIMITS['execution_seconds'],
            max(0, (expires-datetime.now(timezone.utc)).total_seconds()))
        months = []
        for task in p['tasks']:
            require(time.monotonic() < deadline, 'Finite two-month packet deadline')
            output = STAGE/task['name']; output.mkdir()
            def event(event_name, **fields):
                if event_name == 'wire_charge': return
                raw = (json.dumps(dict(at_utc=now(), event=event_name, **fields), sort_keys=True)+'\n').encode()
                require(event_name in ('request','response_headers','request_settled') and len(raw) <= 32768,
                        'Finite known durable event required')
                ledger = output/'requests.jsonl'
                require((ledger.stat().st_size if ledger.exists() else 0)+len(raw) <= 65536, 'Ledger ceiling reached')
                own_guard(len(raw)+131072)
                if ledger.exists() and ledger.stat().st_size:
                    with ledger.open('rb') as handle:
                        handle.seek(-1, 2); require(handle.read(1) == b'\n', 'Torn ledger tail')
                with ledger.open('ab') as handle:
                    handle.write(raw); handle.flush(); os.fsync(handle.fileno())
            budget = dict(task=task, attempts=0, body=0, header=0, uncertain_body=0,
                          uncertain_header=0, deadline=deadline, event=event)
            row = dict(month=task['name'], task=task, status='HOLD', **FLAGS)
            clean_http = False
            try:
                raw, headers = transport(task, budget); clean_http = True
                packed = gzip.compress(raw, compresslevel=9, mtime=0)
                require(gzip.decompress(packed) == raw, 'Lossless native gzip roundtrip differs')
                row['native_content_seen'] = dict(uncompressed_bytes=len(raw),
                    uncompressed_sha256=hashlib.sha256(raw).hexdigest(), full_archive_retained=False)
                own_guard(len(packed)+131072)
                archive = modern.save_raw(output/'native.response.json.gz', packed)
                row['native_archive'] = dict(gzip=archive, uncompressed_bytes=len(raw),
                    uncompressed_sha256=hashlib.sha256(raw).hexdigest(),
                    local_compression='gzip9 mtime0; full native wire bytes charged')
                row['native_content_seen']['full_archive_retained'] = True
                days, summary = analyze_month(json.loads(raw), p, task)
                buffer = io.StringIO(newline=''); writer = csv.DictWriter(buffer, fieldnames=list(days[0]))
                writer.writeheader(); writer.writerows(days); table = buffer.getvalue().encode()
                own_guard(len(table)+131072)
                row.update(status='DIAGNOSTIC_MONTH_CAPTURED', summary=summary,
                    daily_table=modern.save_raw(output/'utc_days.csv', table),
                    full_month_numerically_complete=all(day['numerically_complete'] for day in days))
            except Exception as exc:
                row.update(status='HOLD', error_type=type(exc).__name__, error=str(exc)[:512])
            row['accounting'] = reconcile(output/'requests.jsonl', task, budget['attempts'] > 0)
            if not row['accounting']['within_limits']: row['status'] = 'HOLD_ACCOUNTING'
            own_guard(65536); save(output/'receipt.json', row); months.append(row)
            if not clean_http or row['status'] == 'HOLD_ACCOUNTING': break
        total = {key:sum(row['accounting']['costs'][key] for row in months)
                 for key in ('attempts','body','header','uncertain_body','uncertain_header')}
        require(total['attempts'] <= LIMITS['attempts'] and total['body'] <= LIMITS['body_wire_bytes'] and
                total['header'] <= LIMITS['header_bytes'], 'Two-month aggregate allowance exceeded')
        report = dict(kind=KIND, plan=identity(plan_path), authorization=identity(authorization_path),
            source_bindings=sources(), finished_utc=now(), limits=LIMITS, retained_limit=retain_limit,
            status='DIAGNOSTIC_MONTHS_CAPTURED' if len(months) == 2 and
                   all(row['status'] == 'DIAGNOSTIC_MONTH_CAPTURED' for row in months) else 'HOLD',
            months=[dict(month=row['month'], receipt=identity(STAGE/row['month']/'receipt.json'),
                         status=row['status']) for row in months], costs=total,
            earlier_scopes=p['earlier_scopes'], prior_allowances_not_reset=True,
            diagnostic_summary=dict(months_requested=len(p['tasks']), months_attempted=len(months),
                months_captured=sum(row['status'] == 'DIAGNOSTIC_MONTH_CAPTURED' for row in months),
                days_requested=62,
                days_numerically_complete=sum(row.get('summary',{}).get('numerically_complete_days',0) for row in months),
                days_approved_no_other_flag_candidate=sum(row.get('summary',{}).get('approved_no_other_flag_candidate_days',0) for row in months),
                native_points=sum(row.get('summary',{}).get('native_points',0) for row in months)),
            cost_proposal=cost_proposal(months), **FLAGS)
        own_guard(65536); save(STAGE/'receipt.json', report)
        return report
    finally:
        lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-plan', type=Path)
    parser.add_argument('--authorization', type=Path)
    args = parser.parse_args()
    require(bool(args.write_plan) != bool(args.authorization), 'Choose plan or exact authorized execution')
    if args.write_plan:
        save(args.write_plan, make_plan()); print(str(args.write_plan)); return
    authority = read(args.authorization); helper = checked(authority['guard_helper'])
    spec = importlib.util.spec_from_file_location('_bound_physical_input_guard', helper)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    with module.packet_lock():
        result = execute(checked(authority['plan']), args.authorization,
                         guard=lambda incoming: module.guard(incoming=incoming, packet='gauge'))
    print(json.dumps(dict(status=result['status'], costs=result['costs'], source_adopted=False,
                          model_fits_started=0)))


if __name__ == '__main__':
    main()
