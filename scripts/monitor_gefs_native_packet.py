#!/usr/bin/env python3
"""Finite offline closeout observer for the existing two-stage GEFS packet.

Wait for the exact worker and watcher to close physically, then lock the three
existing weather owners and replay retained GRIB, scalar and daily evidence.
No HTTP, signals to other processes, retries, fitting or release is implemented.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import fcntl
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

MIB = 1024**2
MAX_WALL_SECONDS = 8100
FLAGS = dict(source_adopted=False, input_release_promoted=False, fitting_authorized=False,
             model_fits_started=0, old_allowances_reset=False, article_changed=False,
             new_HTTP_requests=0, signals_sent=0, automatic_restarts=0)
CSV_COLUMNS = ('target_date', 'weather_issue_date', 'interval_start_utc', 'interval_end_utc',
    'ppt_mm', 'soil_m3_m3', 'log1p_ppt_mm', 'log1p_soil_m3_m3',
    'control_ppt_mm', 'provider_perturbed_mean_ppt_mm', 'control_soil_m3_m3',
    'provider_perturbed_mean_soil_m3_m3', 'ppt_encoding_bound_mm', 'soil_encoding_bound_m3_m3',
    'cell_lat', 'cell_lon_0_360', 'grid_section_md5', 'native_field_count', 'source_field_ids_sha256')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def identity(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and path.is_file()
         and not path.is_symlink() and path.stat().st_nlink == 1 and path.stat().st_size <= 32*MIB,
         'Unaliased finite file required')
    before = path.stat()
    raw = path.read_bytes()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(path.stat()) == stamp(before) and len(raw) == before.st_size, 'File changed during read')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    need(identity(ref['path']) == ref, 'Bound monitor evidence changed')
    return Path(ref['path'])


def read(path):
    ref = identity(path)
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    value = json.loads(Path(path).read_bytes(), object_pairs_hook=pairs,
                       parse_constant=lambda _: need(False, 'Nonfinite JSON'))
    need(identity(path) == ref, 'Bound monitor JSON changed')
    return value


def write_new(path, value):
    raw = canonical(value)
    need(len(raw) <= 8*MIB, 'Finite monitor receipt required')
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(path)


def flags(value, *, daily=False):
    keys = ('source_adopted', 'input_release_promoted') if daily else (
        'source_adopted', 'input_release_promoted', 'fitting_authorized', 'old_allowances_reset', 'article_changed')
    need(all(value.get(key) is False for key in keys)
         and type(value.get('model_fits_started')) is int and value['model_fits_started'] == 0,
         'Technical evidence cannot authorize adoption or fitting')
    if daily:
        need(value.get('historical_publication_proven') is False
             and value.get('source_edition_qualified') is False,
             'Daily technical evidence cannot assert source publication/edition')


def _integer(value):
    need(type(value) is int and value >= 0, 'Exact nonnegative count required')
    return value


def offline_audit(event, args):
    need(event not in {'socket.connect', 'socket.getaddrinfo', 'socket.gethostbyname',
        'socket.gethostbyaddr', 'socket.sendto', 'http.client.connect', 'subprocess.Popen',
        'os.system', 'os.posix_spawn', 'os.fork', 'os.exec', 'os.kill', 'os.killpg',
        'signal.pidfd_send_signal'}, 'Closeout observer cannot contact sources, spawn processes or send signals')


def reconcile(manifest, pilot, remaining, pilot_days, remaining_days):
    """Pure complete-domain, cost and physical/log-scale reconciliation."""
    fields = manifest['fields']
    need(len(fields) == 1920 and len({x['field_id'] for x in fields}) == 1920,
         'Exactly 1920 unique manifest fields required')
    byid = {x['field_id']: x for x in fields}
    stages = ((pilot, pilot_days, 'pilot', 'PASS_TECHNICAL_NATIVE_PILOT', 64, 4),
              (remaining, remaining_days, 'remaining', 'PASS_TECHNICAL_NATIVE_PACKET', 1856, 116))
    domains = []
    requests = body = headers = 0
    daily_domain = {}
    for accepted, days, stage, status, field_count, day_count in stages:
        flags(accepted)
        need(accepted['status'] == status and accepted['stage'] == stage
             and accepted['independent_raw_replay'] is True
             and accepted['independent_daily_replay']['status'] == 'PASS', 'Fresh independent native acceptance required')
        need(pilot['manifest'] == remaining['manifest'], 'Stage acceptance manifests differ')
        ids = accepted['field_ids']
        need(len(ids) == len(set(ids)) == field_count and set(ids) <= set(byid)
             and type(accepted['fields']) is int and accepted['fields'] == field_count
             and type(accepted['days']) is int and accepted['days'] == len(days) == day_count,
             'Stage field/day domain or counts differ')
        domains.append(set(ids))
        expected_missing = [byid[key] for key in ids if byid[key]['cache'] is None]
        expected_body = sum(x['range']['end']-x['range']['start']+1 for x in expected_missing)
        costs = accepted['costs']
        need(_integer(costs['requests']) == _integer(costs['completed']) == len(expected_missing)
             and _integer(costs['unsettled_requests']) == 0
             and _integer(costs['body_reserved_or_consumed_bytes']) == expected_body,
             'Native exact request/body settlement differs')
        requests += costs['requests']; body += expected_body
        headers += _integer(costs['conservative_header_bytes'])
        consumed = set()
        for day in days:
            flags(day, daily=True)
            target = day['target_date']
            need(target not in daily_domain, 'Overlapping or duplicate daily domain')
            target_day = date.fromisoformat(target)
            need(day['weather_issue_date'] == (target_day-timedelta(days=2)).isoformat()
                 and day['interval_start_utc'] == target+'T00:00:00Z'
                 and day['interval_end_utc'] == (target_day+timedelta(days=1)).isoformat()+'T00:00:00Z'
                 and day['native_endpoints_hours'] == [54, 60, 66, 72]
                 and day['cell'] == manifest['fixed_spatial_operator'], 'Daily time/spatial operator changed')
            sources = day['source_fields']; source_ids = [x['field_id'] for x in sources]
            need(type(day['native_field_count']) is int and day['native_field_count'] == 16
                 and len(sources) == len(set(source_ids)) == 16 and set(source_ids) <= set(ids)
                 and not consumed.intersection(source_ids), 'Daily field membership differs')
            for ref in sources:
                field = byid[ref['field_id']]
                need(field['target_date'] == target and ref['bytes'] == field['range']['end']-field['range']['start']+1,
                     'Daily field date or bytes changed')
                if field['cache'] is not None:
                    need(ref['sha256'] == field['cache']['payload']['sha256'], 'Cached daily source hash changed')
            consumed.update(source_ids)
            for variable, column in (('APCP', 'ppt_mm'), ('SOILW', 'soil_m3_m3')):
                value = day[column]
                need(type(value) in (int, float) and math.isfinite(value) and value >= 0
                     and (variable != 'SOILW' or value <= 1), 'Invalid daily physical value')
                need(type(day['log1p_'+column]) in (int, float)
                     and day['log1p_'+column] == math.log1p(value)
                     and float(Fraction(day['physical_values_exact'][variable])) == value,
                     'Physical/log1p or exact daily values differ')
            daily_domain[target] = day
        need(consumed == set(ids), 'Daily products do not cover exact stage field domain')
    need(not domains[0].intersection(domains[1]) and domains[0] | domains[1] == set(byid),
         'Pilot and remaining field domains overlap or omit fields')
    expected_dates = [(date(2020, 9, 26)+timedelta(days=i)).isoformat() for i in range(120)]
    need(sorted(daily_domain) == expected_dates, 'Exactly 120 consecutive daily targets required')
    cached = [x for x in fields if x['cache'] is not None]
    cached_bytes = sum(x['range']['end']-x['range']['start']+1 for x in cached)
    need((requests, body, len(cached), cached_bytes) == (1888, 176323460, 32, 3080842)
         and body+cached_bytes == 179404302 and headers <= 16*MIB, 'Whole-packet field costs differ')
    need(manifest['costs']['exact_missing_GETs'] == requests
         and manifest['costs']['exact_missing_body_bytes'] == body
         and manifest['costs']['verified_cache_body_bytes'] == cached_bytes,
         'Whole-packet costs differ from offline manifest')
    ordered = [daily_domain[x] for x in expected_dates]
    summaries = {}
    for column in ('ppt_mm', 'soil_m3_m3', 'log1p_ppt_mm', 'log1p_soil_m3_m3'):
        values = [x[column] for x in ordered]
        summaries[column] = dict(minimum=min(values), maximum=max(values), mean=math.fsum(values)/len(values),
                                 zero_days=sum(value == 0 for value in values))
    return dict(status='PASS_COMPLETE_TECHNICAL_NATIVE_PACKET', fields=1920, days=120,
                first_target=expected_dates[0], last_target=expected_dates[-1],
                native_requests=requests, source_body_bytes=body, conservative_header_bytes=headers,
                reused_fields=32, reused_bytes=cached_bytes,
                source_field_domain_sha256=hashlib.sha256(canonical(sorted(byid))).hexdigest(),
                descriptive_statistics=summaries, **FLAGS), ordered


def daily_csv(days):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS, lineterminator='\n')
    writer.writeheader()
    for day in days:
        row = {key: day[key] for key in CSV_COLUMNS[:8]}
        row.update(control_ppt_mm=day['role_daily_values']['APCP']['control'],
            provider_perturbed_mean_ppt_mm=day['role_daily_values']['APCP']['provider_perturbed_mean'],
            control_soil_m3_m3=day['role_daily_values']['SOILW']['control'],
            provider_perturbed_mean_soil_m3_m3=day['role_daily_values']['SOILW']['provider_perturbed_mean'],
            ppt_encoding_bound_mm=day['encoding_absolute_bounds']['APCP'],
            soil_encoding_bound_m3_m3=day['encoding_absolute_bounds']['SOILW'],
            cell_lat=day['cell']['lat'], cell_lon_0_360=day['cell']['lon'],
            grid_section_md5=day['grid_section_md5'], native_field_count=16,
            source_field_ids_sha256=hashlib.sha256(canonical(sorted(x['field_id'] for x in day['source_fields']))).hexdigest())
        writer.writerow(row)
    raw = stream.getvalue().encode()
    need(len(raw) <= 128*1024, 'Compact daily CSV exceeded128KiB')
    return raw


def load_module(path, name):
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def validate_authority(path):
    a = read(path)
    root = Path(a['root'])
    need(a['kind'] == 'gefs_native_closeout_monitor_authority_v1' and a['root_review_approved'] is True
         and Path(path) == root/'packet.monitor.authority.json'
         and type(a['wall_seconds']) is int and 1 <= a['wall_seconds'] <= MAX_WALL_SECONDS
         and a['source'] == identity(__file__), 'Exact finite frozen monitor authority required')
    for key in ('entry', 'manifest', 'pilot_authority', 'remaining_authority'):
        checked(a[key])
    need(all(a.get(key) is value if type(value) is bool else type(a.get(key)) is int and a[key] == value
             for key, value in FLAGS.items()), 'Monitor cannot authorize requests, signals or fits')
    return a


def prepare(root):
    root = Path(root).resolve()
    source = Path(__file__).resolve()
    frozen = root/'sources'/source.name
    need(root.is_dir() and not frozen.exists(), 'Fresh monitor source namespace required')
    with frozen.open('xb') as stream:
        stream.write(source.read_bytes()); stream.flush(); os.fsync(stream.fileno())
    entry = root/'sources/run_gefs_native_packet.py'
    need(entry.is_file(), 'Frozen packet entry required')
    value = dict(kind='gefs_native_closeout_monitor_authority_v1', root_review_approved=True,
        root=str(root), source=identity(frozen), entry=identity(entry),
        manifest=identity(root/'native_manifest.json'), pilot_authority=identity(root/'pilot.authority.json'),
        remaining_authority=identity(root/'remaining.authority.json'), wall_seconds=MAX_WALL_SECONDS,
        created_utc=datetime.now(timezone.utc).isoformat(), **FLAGS)
    return write_new(root/'packet.monitor.authority.json', value)


def launch(path):
    a = validate_authority(path); root = Path(a['root'])
    need(not (root/'packet.monitor.launch.json').exists() and not (root/'packet.monitor.final.json').exists(),
         'Monitor namespace already spent')
    environment = dict(os.environ)
    for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        environment[key] = '1'
    args = [sys.executable, '-B', a['source']['path'], '--authority', str(path), '--run']
    out = (root/'packet.monitor.stdout.log').open('xb')
    err = (root/'packet.monitor.stderr.log').open('xb')
    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
        resource.setrlimit(resource.RLIMIT_CPU, (300, 360))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8*MIB, 8*MIB))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                             start_new_session=True, env=environment, preexec_fn=limits)
    try:
        pinned = load_module(root/'sources/guard_gefs_existing_parent.py', '_packet_monitor_launch_pinned')
        until = time.monotonic()+5
        while True:
            record = pinned.process_identity(child.pid)
            if record.get('alive') and record.get('argv') == args:
                break
            need(child.poll() is None and time.monotonic() < until, 'Monitor process exec handshake timed out')
            time.sleep(.02)
        need(record.get('alive') and record.get('argv') == args, 'Monitor process launch identity differs')
        worker = dict(pid=child.pid, start_ticks=record['start_ticks'], argv=args, source=a['source'])
        result = dict(kind='gefs_native_closeout_monitor_launch_v1', observer=worker,
            authority=identity(path), launched_utc=datetime.now(timezone.utc).isoformat(),
            deadline_epoch=time.time()+a['wall_seconds'], **FLAGS)
        write_new(root/'packet.monitor.launch.json', result)
        return result
    finally:
        out.close(); err.close()


def closed_processes(root, entry, pinned):
    records = []
    for stage in ('pilot', 'remaining'):
        authority_ref = identity(root/(stage+'.authority.json'))
        for filename, key in ((stage+'.launch.json', 'worker'), (stage+'.watch.launch.json', 'watcher')):
            path = root/filename
            if not path.exists():
                return None
            launch_value = entry.read(path)
            record = launch_value[key]
            if key == 'worker':
                need(launch_value['authority'] == authority_ref, 'Producer launch authority differs')
            else:
                ready_path = root/(stage+'.watch.ready.json')
                if not ready_path.exists():
                    return None
                need(entry.read(ready_path)['watcher'] == record, 'Watcher launch and readiness identities differ')
            need(record['source'] == identity(root/'sources/run_gefs_native_packet.py'), 'Frozen source process differs')
            need(record['argv'] == [record['argv'][0], '-B', record['source']['path'], '--authority',
                 authority_ref['path'], '--worker' if key == 'worker' else '--watch'],
                 'Exact producer/watcher command required')
            checked(record['source'])
            if pinned._live(record, pinned.process_identity):
                return None
            records.append(record)
    return records


def existing_acceptance(path, value, entry):
    if path.exists():
        old = entry.read(path)
        strip_time = lambda x: {key: item for key, item in x.items() if key != 'observed_utc'}
        need(strip_time(old) == strip_time(value), 'Existing independent acceptance changed')
        return identity(path)
    return entry.write_new(path, value)


def run(path):
    a = validate_authority(path); root = Path(a['root'])
    sys.addaudithook(offline_audit)
    expected_sources = {'run_gefs_native_packet.py', 'qualify_gefs_native_daily.py', 'gefs_native_resources.py',
                        'gefs_mean_control_math.py', 'guard_gefs_existing_parent.py', 'supervise_gefs_partial_batches.py'}
    for stage in ('pilot', 'remaining'):
        stage_authority = read(checked(a[stage+'_authority']))
        need(stage_authority['root'] == str(root) and stage_authority['stage'] == stage
             and stage_authority['manifest'] == a['manifest']
             and len(stage_authority['sources']) == len(expected_sources)
             and {Path(ref['path']).name for ref in stage_authority['sources']} == expected_sources,
             'Monitor and stage authority source/manifest domains differ')
        for ref in stage_authority['sources']:
            need(Path(ref['path']).parent == root/'sources', 'Frozen stage source location differs')
            checked(ref)
    entry = load_module(checked(a['entry']), '_packet_frozen_native_entry')
    for stage in ('pilot', 'remaining'):
        entry.authority(checked(a[stage+'_authority']), check_clock=False)
    pinned = load_module(root/'sources/guard_gefs_existing_parent.py', '_packet_monitor_pinned')
    resources = load_module(root/'sources/gefs_native_resources.py', '_packet_monitor_resources')
    started = time.monotonic(); deadline = started+a['wall_seconds']
    while not (root/'packet.monitor.launch.json').exists():
        need(time.monotonic()-started < 15, 'Monitor launch handshake timed out')
        time.sleep(.05)
    launch_value = read(root/'packet.monitor.launch.json')
    own = launch_value['observer']
    need(launch_value['authority'] == identity(path) and pinned._live(own, pinned.process_identity)
         and own['pid'] == os.getpid(), 'Exact observer process required')
    deadline = min(deadline, started+max(0, launch_value['deadline_epoch']-time.time()))
    def alarm(signum, frame):
        raise TimeoutError('Finite monitor wall deadline reached')
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.01, deadline-time.monotonic()))
    locks = []
    result = None
    try:
        while True:
            need(time.monotonic() < deadline, 'Finite monitor observation deadline reached')
            records = closed_processes(root, entry, pinned)
            if records is not None:
                break
            time.sleep(min(15, max(.01, deadline-time.monotonic())))
        for stage in ('pilot', 'remaining'):
            watch = entry.read(root/(stage+'.watch.final.json'))
            need(watch['status'] == 'CLOSED' and watch['process_closed'] is True and watch['signals'] == [],
                 'Successful stage requires watcher closure without signals')
        profile = entry.read(entry.checked(entry.read(checked(a['remaining_authority']))['resource_profile']))
        for lock_path in profile['lock_paths']:
            handle = open(lock_path, 'a+b')
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            locks.append(handle)
        before_guard = resources.guard(profile, full=True)
        pilot = entry.audit(checked(a['pilot_authority']))
        need(time.monotonic() < deadline, 'Finite monitor replay deadline reached')
        remaining = entry.audit(checked(a['remaining_authority']))
        need(time.monotonic() < deadline, 'Finite monitor replay deadline reached')
        need(pilot['manifest'] == remaining['manifest'] == a['manifest'], 'Fresh accepted manifest differs')
        manifest = entry.read(checked(a['manifest']))
        finals = [entry.read(root/(stage+'.final.json')) for stage in ('pilot', 'remaining')]
        expected_limits = dict(RLIMIT_AS=[2*1024**3, 2*1024**3], RLIMIT_CPU=[1800, 1860],
                               RLIMIT_FSIZE=[32*MIB, 32*MIB], RLIMIT_NOFILE=[128, 128])
        for final, acceptance in zip(finals, (pilot, remaining)):
            need(final['authority'] == acceptance['authority']
                 and final['actual_rlimits'] == expected_limits,
                 'Native final acceptance authority or actual worker limits differ')
        daily_refs = [x['daily'] for x in finals]
        daily = [entry.read(entry.checked(ref))['days'] for ref in daily_refs]
        summary, days = reconcile(manifest, pilot, remaining, daily[0], daily[1])
        acceptance_refs = []
        for stage, value in (('pilot', pilot), ('remaining', remaining)):
            resources.guard(profile, incoming=len(canonical(value)), full=False)
            acceptance_refs.append(existing_acceptance(root/(stage+'.accepted.json'), value, entry))
        csv_path = root/'packet.daily.csv'; raw_csv = daily_csv(days)
        resources.guard(profile, incoming=len(raw_csv), full=False)
        with csv_path.open('xb') as stream:
            stream.write(raw_csv); stream.flush(); os.fsync(stream.fileno())
        after_guard = resources.guard(profile, full=True)
        need(closed_processes(root, entry, pinned) == records, 'Closed producer identity changed during replay')
        packet = dict(kind='gefs_complete_native_packet_closeout_v1',
            source=a['source'], authority=identity(path), observer=own,
            manifest=a['manifest'], stage_acceptances=acceptance_refs, daily_products=daily_refs,
            combined_daily_csv=identity(csv_path), closed_processes=records,
            resource_before=before_guard, resource_after=after_guard,
            cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
            maximum_resident_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            observer_actual_rlimits={key:list(resource.getrlimit(getattr(resource,key)))
                for key in ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')},
            finished_utc=datetime.now(timezone.utc).isoformat(), **summary)
        resources.guard(profile, incoming=len(canonical(packet)), full=False)
        packet_ref = write_new(root/'packet.closed.json', packet)
        result = dict(status='PASS_COMPLETE_TECHNICAL_NATIVE_PACKET', packet=packet_ref,
                      finished_utc=datetime.now(timezone.utc).isoformat(), **FLAGS)
    except BaseException as error:
        result = dict(status='HOLD', error_type=type(error).__name__, reason=str(error),
                      finished_utc=datetime.now(timezone.utc).isoformat(), **FLAGS)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for handle in locks:
            handle.close()
        write_new(root/'packet.monitor.final.json', dict(observer=own,
            wall_seconds=time.monotonic()-started, **result))
    need(result['status'] == 'PASS_COMPLETE_TECHNICAL_NATIVE_PACKET', 'Monitor closed with HOLD')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path)
    parser.add_argument('--authority', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare', action='store_true')
    mode.add_argument('--launch', action='store_true')
    mode.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        need(args.root is not None, 'Monitor preparation root required')
        result = prepare(args.root)
    else:
        need(args.authority is not None, 'Frozen monitor authority required')
        result = launch(args.authority) if args.launch else run(args.authority)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
