#!/usr/bin/env python3
"""Offline GEFS metadata control trace and read-only ancestry-scan diagnosis.

No HTTP, resource admission, owner lock, runtime write or acquisition authority
is available. Frozen transport/accounting and range selection run against local
HTTPResponse fixtures. Their fast time is never treated as real guard timing.
The optional real measurement calls inherited_evidence(), not guard().
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import http.client
import importlib.util
import io
import json
import math
from pathlib import Path
import statistics
import sys
import tempfile
import time

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
AUTH = BASE / 'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata/deferred_authorization.r03.json'
MONITOR = Path(__file__).with_name('monitor_gefs_503_continuation.py')
MAX_JSON = 8 * 1024**2
FLAGS = dict(network_requests=0, owner_locks_acquired=0, resource_guards_called=0,
    runtime_writes=0, metadata_execution_qualified=False, source_adopted=False,
    full_history_acquisition_authorized=False, fitting_authorized=False, model_fits_started=0)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve() and path.is_file()
        and not path.is_symlink(), 'Canonical regular evidence required')
    before = path.stat()
    need(before.st_size <= MAX_JSON, 'Bounded source/JSON required')
    raw = path.read_bytes()
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed during read')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
        and identity(ref['path']) == ref, 'Exact source/evidence binding changed')
    return Path(ref['path'])


def read(path):
    identity(path)
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(Path(path).read_bytes(), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def module(ref, name):
    path = checked(ref)
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    need(identity(path) == ref, 'Source changed during import')
    return result


def phase_guards(source):
    """Check the modeled phase calls against the actual adapter's AST."""
    tree = ast.parse(checked(source).read_bytes())
    node = next((n for n in tree.body if isinstance(n, ast.FunctionDef)
        and n.name == 'metadata_child'), None)
    need(node is not None, 'Actual metadata_child required')
    calls = sorted((n.lineno, n) for n in ast.walk(node)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'guard')
    values = []
    for _, call in calls:
        need(len(call.args) == 1 and not call.keywords, 'Phase guard signature changed')
        value = ast.literal_eval(call.args[0]) if isinstance(call.args[0], ast.Constant) else None
        if isinstance(call.args[0], ast.BinOp) and isinstance(call.args[0].op, ast.Mult):
            left, right = call.args[0].left, call.args[0].right
            need(isinstance(left, ast.Constant) and isinstance(right, ast.Constant), 'Phase guard expression changed')
            value = left.value * right.value
        values.append(value)
    need(values == [512*1024, 512*1024, 65536], 'Modeled phase guards differ from actual adapter')
    return values


def fixture_index(item):
    """Three clearly synthetic records exercise the real selector's intervals."""
    stamp = item['weather_issue_date'].replace('-', '') + '00'
    lead = item['lead_hours']
    marker = 'ens mean' if item['role'] == 'provider_mean' else 'low-res ctl'
    return (f'1:0:d={stamp}:SOILW:0-0.1 m below ground:{lead} hour fcst:ENS={marker}\n'
        f'2:50:d={stamp}:APCP:surface:{lead-6}-{lead} hour acc fcst:ENS={marker}\n'
        f'3:100:d={stamp}:TMP:surface:{lead} hour fcst:ENS={marker}\n').encode()


class FixtureSocket:
    def __init__(self, raw):
        self.raw = raw
    def makefile(self, *args, **kwargs):
        return io.BytesIO(self.raw)


class FixtureConnection:
    """No network socket exists; HTTPResponse parses a local byte stream."""
    response_class = http.client.HTTPResponse
    def __init__(self, raw):
        self.raw = raw
    def request(self, method, path, headers):
        need(method in ('HEAD', 'GET'), 'Fixture permits HEAD/index GET only')
        need((method == 'GET') == path.endswith('.idx'), 'Fixture URL/method mismatch')
    def getresponse(self):
        response = self.response_class(FixtureSocket(self.raw))
        response.begin()
        return response
    def close(self):
        pass


def fixture_transport(worker, requests):
    def transport(method, url, budget):
        need((method, url) in requests, 'Unregistered offline fixture request')
        raw = requests[method, url]
        return worker.request_once(method, url, budget,
            connection_factory=lambda *args, **kwargs: FixtureConnection(raw))
    return transport


def http_fixture(body, size):
    return (f'HTTP/1.1 200 OK\r\nContent-Length: {size}\r\nETag: "offline-fixture"\r\n'
        'Last-Modified: Thu, 24 Sep 2020 04:00:00 GMT\r\nConnection: close\r\n\r\n').encode() + body


def trace_phase(worker, adapter, selector, rows, output, phase_values, *, guard_callback=None, maximum_seconds=30):
    need(0 < len(rows) <= 8, 'Offline phase limited to eight parents')
    output.mkdir()
    guards = []
    def guard(incoming=0):
        need(type(incoming) is int and incoming >= 0, 'Nonnegative fixture exposure required')
        guards.append(incoming)
        if guard_callback is not None:
            guard_callback(incoming)
    guard(phase_values[0])
    (output/'parents').mkdir(); (output/'indexes').mkdir()
    (output/'requests.jsonl').touch(exist_ok=False)
    budget = worker.Budget(output, Counter(), dict(attempts=0, body_bytes=0,
        header_bytes=0, attempt_keys=set()), guard, 2*len(rows), time.monotonic()+maximum_seconds)
    requests, modes = {}, []
    for row in rows:
        item = row['task']
        raw = fixture_index(item)
        modes.append(dict(source_key=item['source_key'], retained_parent=row['parent'] is not None,
            retained_index=row['index_payload'] is not None))
        if row['parent'] is None:
            requests['HEAD', item['url']] = http_fixture(b'', 150)
        if row['index_payload'] is None:
            requests['GET', item['url']+'.idx'] = http_fixture(raw, len(raw))
    transport = fixture_transport(worker, requests)
    before = time.monotonic()
    refs = [adapter.capture_parent(worker, selector, row, output, budget, transport, guard)
        for row in rows]
    guard(phase_values[1]); guard(phase_values[2])
    elapsed = time.monotonic()-before
    ledger = [json.loads(line) for line in budget.ledger.read_bytes().splitlines()]
    starts = [row for row in ledger if row['event'] == 'metadata_request']
    settled = [row for row in ledger if row['event'] == 'metadata_settled']
    need(len(starts) == len(settled) == budget.new == len(requests), 'Offline accounting did not settle')
    need(budget.uncertain_body == budget.uncertain_header == 0, 'Fixture charge uncertainty')
    need(len(guards) == 3 + sum(1 + (row['parent'] is None) + 2*(row['index_payload'] is None) for row in rows),
        'Actual parent trace differs from modeled guard frequency')
    need(all(worker.read(worker.checked(ref))['native_GRIB_GETs'] == 0 for ref in refs), 'Native acquisition flag changed')
    return dict(parents=len(rows), simulated_wire_attempts=budget.new,
        methods=dict(Counter(row['method'] for row in starts)), guard_calls=len(guards),
        guard_exposure_bytes=guards, simulated_body_bytes=budget.body,
        simulated_header_bytes=budget.header, unsettled_requests=0, retained_modes=modes,
        fixture_wall_seconds=elapsed, fixture_timing_is_real_guard_timing=False,
        synthetic_response_values_are_scientific_evidence=False)



def measure_metadata_scans(helper, authority):
    """Time only the existing metadata guard's writable-root scans, read-only.

    This is not metadata_guard(): no admission, lock, changed qualification flag
    or authority mutation occurs. The profile mirrors its exact prospective roots.
    Device checks, source validation, guard(), statvfs and log checks are excluded.
    """
    auth = read(authority)
    need(Path(authority).resolve() == helper.META_AUTH, 'Exact inherited metadata authority required')
    manifest = read(checked(auth['resource_manifest']))
    consumer = read(checked(auth['consumer_authorization']))
    additions = sorted(set(auth['additional_preparation_roots'] +
        [str(helper.ROOT), str(helper.RECONCILIATION)]))
    candidate_paths = [*manifest['retention_roots'], *additions]
    ancillary_paths = [*consumer['ancillary_roots'],
        *[p for p in additions if p != str(helper.ROOT)]]
    for row in consumer.get('ancillary_stages', []):
        path = Path(row['path'])
        if path.exists():
            ancillary_paths.extend(str(p) for p in path.iterdir() if p.name not in row['excluded_children'])
    for root in consumer.get('converter_log_runtimes', []):
        ancillary_paths.extend(str(p) for p in Path(root).glob('origin=*/converter.log'))
    groups = dict(candidate=candidate_paths, ancillary=ancillary_paths,
        summaries=consumer['summary_roots'])
    measurements = {}
    for name, paths in groups.items():
        started = time.monotonic()
        usage = helper.combined_usage(paths)
        measurements[name] = dict(seconds=time.monotonic()-started, usage=usage,
            roots=[str(p) for p in helper.dedup_roots(paths)])
    output = helper.OLD_META/'run=503_recovery_pilot_r01'
    started = time.monotonic()
    usage = helper.measure(output)
    measurements['pilot_output'] = dict(seconds=time.monotonic()-started,
        usage=usage, roots=[str(output)])
    return dict(seconds=sum(v['seconds'] for v in measurements.values()),
        groups=measurements, actual_guard_called=False, admission_authorized=False)


def measure_ancestry(source, samples=1, metadata_authority=None):
    need(type(samples) is int and 1 <= samples <= 3, 'At most three read-only scan samples')
    ref = identity(Path(source).resolve())
    helper = module(ref, '_metadata_timing_readonly_resource')
    need(helper._TRANSACTION is None, 'Read-only timing must not enter an owned transaction')
    timings, reports, metadata_scans = [], [], []
    for _ in range(samples):
        started = time.monotonic()
        report = helper.inherited_evidence()
        timings.append(time.monotonic()-started)
        need(helper._TRANSACTION is None, 'Read-only measurement acquired a transaction')
        need(report['status'] == 'NON_FREE_CONDITIONS_VERIFIED', 'Ancestral conditions failed')
        reports.append(dict(candidate=report['candidate'], free_bytes=report['free_bytes'],
            full_campaign_reservation_preserved=report['full_campaign_reservation_preserved']))
        if metadata_authority is not None:
            metadata_scans.append(measure_metadata_scans(helper, metadata_authority))
    need(identity(Path(source).resolve()) == ref, 'Resource source changed during measurement')
    return dict(source=ref, component='inherited_evidence_only', samples_seconds=timings,
        minimum_seconds=min(timings), median_seconds=statistics.median(timings), maximum_seconds=max(timings),
        includes_metadata_allocation_scans=bool(metadata_scans), includes_guard_or_lock=False,
        metadata_allocation_scans=metadata_scans,
        guard_components_minimum_seconds=min(timings) + (min(r['seconds'] for r in metadata_scans) if metadata_scans else 0),
        admission_or_deadline_authorization=False, observations=reports)


def assess(traces, measurement=None):
    phases = dict(pilot=dict(acquisition_seconds=120, outer_seconds=145),
        inventory=dict(acquisition_seconds=600, outer_seconds=625))
    for key, trace in traces.items():
        value = phases[key]
        value.update(guard_calls=trace['guard_calls'], parents=trace['parents'])
        if measurement is not None:
            minimum = measurement.get('guard_components_minimum_seconds', measurement['minimum_seconds'])
            need(isinstance(minimum, (int, float)) and not isinstance(minimum, bool)
                and math.isfinite(minimum) and minimum >= 0, 'Finite measured seconds required')
            estimate = minimum * trace['guard_calls']
            value.update(measured_component_projection_seconds=estimate,
                component_projection_exceeds_outer=estimate > value['outer_seconds'],
                projection_is_not_guaranteed_wall_time=True)
    return dict(status='HOLD_METADATA_TIMING_QUALIFICATION', phases=phases,
        reason='Local transport replay validates control/accounting shape; real metadata guard and child timing remain unqualified',
        real_network_latency_measured=False, real_guard_latency_measured=False,
        automatic_metadata_release_permitted=False, **FLAGS)


def run(authority=AUTH, monitor_source=MONITOR, resource_source=None, samples=1):
    authref = identity(Path(authority).resolve()); auth = read(checked(authref))
    workerref = auth['controller']; selectorref = auth['selector_source']
    planref = auth['plan']; plan = read(checked(planref))
    need(plan['kind'] == 'rolling_gefs_metadata_inventory_plan' and len(plan['tasks']) == 960,
        'Actual registered 960-parent metadata plan required')
    adapterref = identity(Path(monitor_source).resolve())
    phase_values = phase_guards(adapterref)
    worker = module(workerref, '_metadata_timing_frozen_worker')
    adapter = module(adapterref, '_metadata_timing_frozen_adapter')
    selector = module(selectorref, '_metadata_timing_frozen_selector')
    keys = auth['pilot_task_keys']
    need(len(keys) == 1, 'Existing one-parent pilot required')
    pilot = [r for r in plan['tasks'] if r['task']['source_key'] in keys]
    inventory = [r for r in plan['tasks'] if r['task']['source_key'] not in keys][:8]
    with tempfile.TemporaryDirectory(prefix='gefs-metadata-offline-', dir='/tmp') as directory:
        root = Path(directory)
        traces = dict(pilot=trace_phase(worker, adapter, selector, pilot, root/'pilot', phase_values),
            inventory=trace_phase(worker, adapter, selector, inventory, root/'inventory', phase_values))
        retained = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        need(retained <= 1024**2, 'Offline fixture retention exceeded1MiB')
    measurement = measure_ancestry(resource_source, samples, checked(authref)) if resource_source else None
    for ref in (authref, workerref, selectorref, planref, adapterref): checked(ref)
    return dict(kind='gefs_metadata_offline_timing_diagnosis_v1',
        observed_utc=datetime.now(timezone.utc).isoformat(),
        sources=dict(authority=authref, worker=workerref, selector=selectorref, plan=planref,
            adapter=adapterref, diagnosis=identity(Path(__file__).resolve())),
        traces=traces, resource_component_measurement=measurement,
        assessment=assess(traces, measurement), temporary_fixture_bytes=retained,
        temporary_fixtures_removed=True, **FLAGS)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata-authority', type=Path, default=AUTH)
    parser.add_argument('--monitor-source', type=Path, default=MONITOR)
    parser.add_argument('--measure-resource-source', type=Path)
    parser.add_argument('--scan-samples', type=int, default=1)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.metadata_authority, args.monitor_source,
        args.measure_resource_source, args.scan_samples), indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
