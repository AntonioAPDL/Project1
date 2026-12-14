#!/usr/bin/env python3
"""Finite paced gauge collection and offline union closeout; never fitting."""
from datetime import datetime, timezone
import argparse
import ast
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import time

import provisional_history_controller as old
import gauge_continuation_policy as policy
from monitor_provisional_history_r02 import read_stable

runtime, audit, exporter = old.runtime, old.independent, old.exporter
ROOT = Path('/home/jaguir26/project1_ucsc_phd_gauge_continuation_20261214_r01')
PREDECESSOR = old.ROOT
FINAL = old.CONTROL / 'provisional_history_20261214_r02/independent.final.json'
FLAGS = dict(**old.FLAGS, historical_availability_established=False)
REPO = Path(__file__).resolve().parents[1]
read, save, now = read_stable, old.save, old.now


def identity(path):
    return runtime.owned.identity(path, maximum=4 * runtime.MIB)


def source_closure():
    directory = Path(__file__).resolve().parent
    pending, found = [Path(__file__).resolve()], set()
    while pending:
        path = pending.pop()
        if path in found:
            continue
        found.add(path)
        for node in ast.walk(ast.parse(path.read_bytes())):
            names = ([x.name.split('.')[0] for x in node.names] if isinstance(node, ast.Import)
                     else [node.module.split('.')[0]] if isinstance(node, ast.ImportFrom) and node.module else [])
            for name in names:
                candidate = directory / (name + '.py')
                if candidate.is_file() and candidate not in found:
                    pending.append(candidate)
    return [identity(path) for path in sorted(found)]


def prepare():
    ROOT.mkdir(mode=0o700)
    predecessor = read(PREDECESSOR / 'permission.json')
    report = read(FINAL)
    schedule = read(PREDECESSOR / 'schedule.json')
    records = {x['id']: dict(status=x['candidate_status']) for x in report['batch_results']}
    selection = policy.residual(schedule, records)
    runtime.need(selection == list(range(167, 335)), 'Unexpected residual requires new review')
    p = dict(kind='gauge_history_continuation_permission_v1', created_utc=now(),
        expires_utc=predecessor['expires_utc'], predecessor_permission=identity(PREDECESSOR / 'permission.json'),
        predecessor_review=identity(FINAL), predecessor_schedule=identity(PREDECESSOR / 'schedule.json'),
        predecessor_catalog=identity(report['shared_catalogs'][0]['path']),
        preparation=predecessor['preparation'], source_view=predecessor['source_view'],
        analysis_context=identity(PREDECESSOR / 'gauge.context.json'),
        candidate_root=str(ROOT), selection=selection,
        maximum_new_attempts=len(selection), combined_attempt_ceiling=1329,
        combined_body_ceiling=predecessor['maximum_body_reservations'] + 4 * runtime.MIB,
        combined_header_ceiling=predecessor['maximum_header_reservations'] + 16384,
        minimum_request_interval_seconds=90, retained_envelope_bytes=2 * runtime.GIB,
        control_cap_bytes=32 * runtime.MIB, collection_only=True, automatic_retries=0,
        automatic_pagination=False, basis=identity(REPO / 'docs/model_audit/gauge_continuation_plan_20261214.md'),
        **FLAGS)
    save(ROOT / 'permission.json', p)
    sources = source_closure()
    save(ROOT / 'source.freeze.json', dict(sources=sources,
        old_closeouts=[identity(PREDECESSOR / (x['id'] + '.closeout.json')) for x in report['batch_results']],
        permission=identity(ROOT / 'permission.json'), **FLAGS))
    return state()


def state():
    p = read(ROOT / 'permission.json')
    results = [read(path) for path in sorted(ROOT.glob('gauge.*.closeout.json'))]
    done = [r['selection'][0] for r in results if r['status'] == 'CANDIDATE_BATCH_REPLAYED']
    costs = {key: sum(r['costs'][key] for r in results) for key in audit.KEYS}
    prior = runtime.document(p['predecessor_review'])['costs']
    return dict(kind='paced_gauge_continuation_progress_v1', observed_utc=now(),
        completed_new_windows=len(done), completed_gauge_windows=167 + len(done),
        remaining_windows=len(p['selection']) - len(done), total_gauge_windows=335,
        new_costs=costs, cumulative_costs={k: prior[k] + costs[k] for k in audit.KEYS},
        held=[r['selection'][0] for r in results if r['status'] != 'CANDIDATE_BATCH_REPLAYED'],
        retained_allocated_bytes=old.tree_bytes(PREDECESSOR) + old.tree_bytes(ROOT),
        control_allocated_bytes=old.tree_bytes(old.CONTROL), **FLAGS)


def config(index):
    p = read(ROOT / 'permission.json')
    remaining = (datetime.fromisoformat(p['expires_utc']) - datetime.now(timezone.utc)).total_seconds()
    runtime.need(remaining > 210, 'Original campaign expiry too close')
    mono = time.monotonic()
    return dict(kind='finite_history_batch_runtime_v1', component='gauge', selection=[index],
        preparation=p['preparation'], source_view=p['source_view'], analysis_context=p['analysis_context'],
        credential_path=None, artifact_root=str(ROOT / ('gauge.%04d' % index)), mode='provider', tls_fixture=None,
        collection_policy=identity(ROOT / 'permission.json'), review_deadline=mono + 180,
        closeout_deadline=mono + 200, limits=dict(retained_bytes=16 * runtime.MIB,
            free_floor_bytes=30 * runtime.GIB, address_space_bytes=512 * runtime.MIB, cpu_seconds=120,
            file_size_bytes=5 * runtime.MIB, wall_seconds=175, term_seconds=1, kill_seconds=2))


def quota(ledger, minimum=90):
    """A successful response can only slow requests; failures are never retried."""
    headers = []
    for line in Path(ledger).read_text().splitlines():
        row = json.loads(line)
        if row['event'] == 'response_headers':
            headers.append(row)
    runtime.need(len(headers) == 1 and headers[0]['status'] == 200, 'Successful single response required')
    h = {k.lower(): v for k, v in headers[0]['headers'].items()}
    interval = minimum
    if h.get('x-ratelimit-limit', '').isdecimal():
        limit = int(h['x-ratelimit-limit'])
        runtime.need(limit > 0, 'Invalid quota')
        interval = max(interval, math.ceil(4500 / limit))
    if h.get('x-ratelimit-remaining') == '0':
        interval = max(interval, 3600)
    return dict(minimum_interval_seconds=interval, safe_response_headers=h)


def run_unit(index):
    p = read(ROOT / 'permission.json')
    for ref in read(ROOT / 'source.freeze.json')['sources']:
        runtime.need(identity(ref['path']) == ref, 'Pinned running source changed')
    s = state()
    runtime.need(not s['held'] and s['new_costs']['attempts'] + 1 <= p['maximum_new_attempts'] and
        s['cumulative_costs']['attempts'] + 1 <= p['combined_attempt_ceiling'] and
        s['cumulative_costs']['body'] + 4 * runtime.MIB <= p['combined_body_ceiling'] and
        s['cumulative_costs']['header'] + 16384 <= p['combined_header_ceiling'], 'Combined accounting refused')
    runtime.need(s['retained_allocated_bytes'] + 16 * runtime.MIB <= p['retained_envelope_bytes'] - p['control_cap_bytes'] and
        s['control_allocated_bytes'] <= p['control_cap_bytes'], 'Shared retained allowance refused')
    name = 'gauge.%04d' % index
    runtime.need(not (ROOT / (name + '.config.json')).exists() and not (ROOT / name).exists(), 'Claim cannot retry')
    c = config(index)
    save(ROOT / (name + '.config.json'), c)
    started = time.monotonic()
    supervisor = runtime.supervise(c)
    try:
        result = audit.verify(ROOT / name, 'gauge', [index], runtime.document(p['preparation']))
    except Exception as error:
        result = dict(status='HOLD', failure_type=type(error).__name__, costs=dict(attempts=1,
            body=4 * runtime.MIB, header=16384, uncertain_body=4 * runtime.MIB, uncertain_header=16384))
    if not supervisor['spawned']:
        result['costs'] = {key: 0 for key in audit.KEYS}
    result.update(selection=[index], component='gauge', item_id=name, closed_utc=now(),
        elapsed_seconds=round(time.monotonic() - started, 4), supervisor=supervisor, **FLAGS)
    if result['status'] == 'CANDIDATE_BATCH_REPLAYED':
        result['quota'] = quota(ROOT / name / 'batch' / ('window=%04d' % index) / 'requests.jsonl',
                                p['minimum_request_interval_seconds'])
    save(ROOT / (name + '.closeout.json'), result)
    return result


def publish(path, value):
    temporary = Path(str(path) + '.pending')
    raw = runtime.canonical(value)
    runtime.need(len(raw) <= 4 * runtime.MIB, 'Status exceeded bound')
    with temporary.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(temporary, path)


def union_replay():
    """Read every original and successor native capture; never contact a source."""
    p = read(ROOT / 'permission.json')
    prep = runtime.document(p['preparation'])
    frozen = read(ROOT / 'source.freeze.json')
    rows, costs = [], {key: 0 for key in audit.KEYS}
    additional = []
    old_selection = set()
    for ref in frozen['old_closeouts'] + [identity(path) for path in sorted(ROOT.glob('gauge.*.closeout.json'))]:
        expected = runtime.document(ref)
        directory = Path(ref['path']).parent / expected['item_id']
        actual = audit.verify(directory, expected['component'], expected['selection'], prep)
        runtime.need(all(actual[key] == expected[key] for key in ('status', 'costs')), 'Replay differs')
        if actual['status'] == 'CANDIDATE_BATCH_REPLAYED':
            runtime.need(all(actual[k] == expected[k] for k in ('daily', 'native_references', 'boundaries', 'issues')),
                         'Native/derived replay differs')
            if expected['component'] == 'gauge':
                runtime.need(not old_selection.intersection(expected['selection']), 'Duplicate captured gauge window')
                old_selection.update(expected['selection'])
        for key in costs:
            costs[key] += actual['costs'][key]
        rows.append(dict(id=expected['item_id'], root=str(directory.parent), status=actual['status']))
        if Path(ref['path']).parent == ROOT:
            additional.append(ref)
    runtime.need(old_selection == set(range(335)), 'Gauge union is incomplete')
    runtime.need(costs == state()['cumulative_costs'], 'Union accounting differs')
    return dict(status='PASS', gauge_windows=335, replayed_batches=len(rows), results=rows,
                costs=costs, additional_closeouts=additional, **FLAGS)


def finalize():
    replay = union_replay()
    p = read(ROOT / 'permission.json')
    catalog = exporter.export(PREDECESSOR, runtime.document(p['preparation']),
        additional_closeouts=replay['additional_closeouts'], output_root=ROOT)
    runtime.need(not catalog['adjacent_captured_gauge_boundary_conflicts'] and
                 all(v['gauge_missing_query_days'] == 0 and v['weather_missing_days'] == 0
                     for v in catalog['origin_views'].values()), 'Union calendar/boundary check refused')
    catalog_ref = save(ROOT / 'candidate.catalog.json', catalog)
    import gauge_boundary_candidate as boundary
    candidate = boundary.build(catalog, runtime.document(p['preparation']), ROOT)
    result = dict(status='PASS_CANDIDATE_COLLECTION_COMPLETE', completed_utc=now(),
                  catalog=catalog_ref, boundary_candidate=candidate, union_replay=replay, **FLAGS)
    save(ROOT / 'completion.json', result)
    return result


def run(pilot=False):
    lock = (ROOT / 'controller.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    stopping = [False]
    previous = signal.signal(signal.SIGTERM, lambda *args: stopping.__setitem__(0, True))
    save(ROOT / ('launch.%d.json' % os.getpid()), dict(started_utc=now(), pilot=pilot,
         process=runtime.owned._proc(os.getpid()), **FLAGS))
    try:
        p = read(ROOT / 'permission.json')
        last_start, interval = 0, p['minimum_request_interval_seconds']
        existing = sorted(ROOT.glob('gauge.*.closeout.json'))
        if existing:
            # A new invocation inherits the prior cooldown; it never retries a claimed item.
            latest = max((read(path) for path in existing), key=lambda x:x['closed_utc'])
            interval = max(interval, latest.get('quota', {}).get('minimum_interval_seconds', interval))
            seconds = max(0, (datetime.now(timezone.utc) - datetime.fromisoformat(latest['closed_utc'])).total_seconds())
            last_start = time.monotonic() - seconds
        for index in p['selection']:
            if stopping[0] or state()['held']:
                break
            name = 'gauge.%04d' % index
            if (ROOT / (name + '.closeout.json')).exists():
                continue
            runtime.need(not (ROOT / (name + '.config.json')).exists(), 'Unclosed claim needs explicit reconciliation')
            while time.monotonic() < last_start + interval:
                runtime.need(datetime.now(timezone.utc) < datetime.fromisoformat(p['expires_utc']), 'Original expiry reached')
                publish(ROOT / 'health.latest.json', dict(state(), phase='WAITING_PROVIDER_INTERVAL', next_index=index))
                if stopping[0]:
                    break
                time.sleep(min(20, max(0, last_start + interval - time.monotonic())))
            if stopping[0]:
                break
            last_start = time.monotonic()
            result = run_unit(index)
            publish(ROOT / 'health.latest.json', dict(state(), phase='COLLECTING'))
            print(json.dumps(dict(index=index, status=result['status'], costs=result['costs'],
                  elapsed_seconds=result['elapsed_seconds'], quota=result.get('quota'))), flush=True)
            if result['status'] != 'CANDIDATE_BATCH_REPLAYED' or pilot or result['supervisor'].get('termination_signal_observed'):
                break
            interval = max(interval, result['quota']['minimum_interval_seconds'])
        if not pilot and state()['remaining_windows'] == 0:
            publish(ROOT / 'health.latest.json', dict(state(), phase='FINAL_NATIVE_REPLAY'))
            finalize()
        save(ROOT / ('closure.%d.json' % os.getpid()), state())
        return state()
    finally:
        signal.signal(signal.SIGTERM, previous)
        fcntl.flock(lock, fcntl.LOCK_UN); lock.close()


def alive(witness):
    proc = runtime.owned._proc(witness['pid'])
    return bool(proc and proc['state'] not in ('Z', 'X') and
                all(proc[k] == witness[k] for k in ('pid', 'start_ticks', 'pgid')))


def monitor():
    witness = read(ROOT / 'background.launch.json')['wrapper']
    p = read(ROOT / 'permission.json')
    while alive(witness) and datetime.now(timezone.utc) < datetime.fromisoformat(p['expires_utc']):
        publish(ROOT / 'monitor.latest.json', dict(state(), controller_running=True))
        time.sleep(30)
    result = dict(status='HOLD_COLLECTION_INCOMPLETE', progress=state(), **FLAGS)
    if (ROOT / 'completion.json').exists():
        complete = read(ROOT / 'completion.json')
        for ref in runtime.document(complete['catalog'])['outputs'].values():
            runtime.need(identity(ref['path']) == ref, 'Shared table changed')
        boundary = complete['boundary_candidate']
        runtime.need(identity(boundary['output']['path']) == boundary['output'] and
                     boundary['independent_clipped_segment_reference'] == 'PASS', 'Boundary candidate changed')
        result = dict(status='PASS', progress=state(), union_replay=union_replay(),
                      completion=identity(ROOT / 'completion.json'), **FLAGS)
    save(ROOT / 'independent.final.json', result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'pilot', 'run', 'status', 'monitor'])
    action = parser.parse_args().action
    try:
        value = prepare() if action == 'prepare' else state() if action == 'status' else monitor() if action == 'monitor' else run(action == 'pilot')
        print(json.dumps(value, sort_keys=True), flush=True)
    except BaseException as error:
        print(json.dumps(dict(status='HOLD', failure_type=type(error).__name__, observed_utc=now(), **FLAGS)), flush=True)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
