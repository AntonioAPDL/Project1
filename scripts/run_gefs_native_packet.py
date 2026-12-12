#!/usr/bin/env python3
"""Finite, one-attempt native GEFS extraction from qualified retained metadata.

No discovery, HEAD, index retrieval, model fitting or scientific source adoption.
An explicit new authority, offline cache partition and independent daily replay
precede each stage. Failed namespaces are evidence, never resumable queues.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

MIB = 1024**2
HEADER_UNKNOWN = 65*4096
FLAGS = dict(source_adopted=False, input_release_promoted=False,
             fitting_authorized=False, model_fits_started=0,
             old_allowances_reset=False, article_changed=False)


def need(ok, reason='NATIVE_PACKET_REFUSED'):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def now():
    return datetime.now(timezone.utc).isoformat()


def identity(path, cap=32*MIB):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and before.st_size <= cap, 'Unaliased bounded file required')
    with path.open('rb') as stream:
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(len(raw) == before.st_size and stamp(before) == stamp(after) == stamp(path.lstat()),
         'Bound file changed')
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    need(identity(ref['path']) == ref, 'Bound source or evidence changed')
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
    need(identity(path) == ref)
    return value


def write_new(path, value):
    raw = canonical(value)
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(path)


def replace_state(path, value):
    # Only this finite stage's mutable heartbeat; immutable receipts use xb.
    raw = canonical(value); need(len(raw) <= 64*1024)
    temporary = Path(str(path)+'.tmp')
    with temporary.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    temporary.replace(path)


def validate_field(row):
    from datetime import timedelta
    need(type(row) is dict and type(row['field_id']) is str
         and len(row['field_id']) == 64, 'Exact field identity required')
    task, parent, selected = row['task'], row['parent'], row['range']
    role = task['role']; lead = task['lead_hours']
    need(role in ('control', 'provider_mean') and type(lead) is int
         and 0 < lead <= 720 and lead % 6 == 0)
    issue = task['weather_issue_date']
    need(len(issue) == 10 and type(task['cycle_hour_utc']) is int and task['cycle_hour_utc'] == 0)
    datetime.fromisoformat(issue)
    stem = 'gec00' if role == 'control' else 'geavg'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    need(task['source_key'] == key and row['url'] == task['url']
         == 'https://noaa-gefs-pds.s3.amazonaws.com/'+key, 'Manifest URL/role/issue/lead differs')
    start, end = selected['start'], selected['end']
    need(type(start) is int and type(end) is int and type(parent['size']) is int
         and 0 <= start <= end < parent['size'] and end-start+1 <= 2*MIB
         and selected['short_name'] in ('SOILW', 'APCP') and parent['etag']
         and parent['last_modified'], 'Invalid generation or selected range')
    return end-start+1


def validate_response(row, status, headers):
    from email.utils import parsedate_to_datetime
    length = validate_field(row)
    normalized = {str(k).lower(): v for k, v in headers.items()}
    need(status == 206, 'Native GET must return206')
    need(normalized.get('content-encoding', '') in ('', 'identity'), 'Encoded native response refused')
    need(not normalized.get('transfer-encoding'), 'Transfer-encoded native response refused')
    need(normalized.get('content-length') == str(length), 'Exact native Content-Length required')
    selected = row['range']; parent = row['parent']
    need(normalized.get('content-range') == f'bytes {selected["start"]}-{selected["end"]}/{parent["size"]}',
         'Exact native Content-Range required')
    need(normalized.get('etag') == parent['etag'], 'Native ETag generation changed')
    actual = parsedate_to_datetime(normalized['last-modified'])
    stamp = parent['last_modified']
    expected = (parsedate_to_datetime(stamp) if ',' in stamp else
                datetime.fromisoformat(stamp.replace('Z', '+00:00')))
    need(actual.tzinfo is not None and actual == expected, 'Native modification time changed')
    return length


class Ledger:
    def __init__(self, path, caps, allowed):
        self.path = Path(path); need(not self.path.exists(), 'A spent namespace cannot be resumed')
        self.stream = self.path.open('xb'); self.caps = caps; self.allowed = set(allowed)
        self.seen = set(); self.body = self.header = 0; self.completed = 0

    def event(self, value):
        raw = canonical(dict(utc=now(), **value))
        need(self.stream.tell()+len(raw) <= 8*MIB, 'Finite ledger limit exceeded')
        self.stream.write(raw); self.stream.flush(); os.fsync(self.stream.fileno())

    def begin(self, row):
        key = row['field_id']; length = validate_field(row)
        need(key in self.allowed and key not in self.seen, 'Unlisted or repeated field request')
        need(len(self.seen)+1 <= self.caps['requests']
             and self.body+length <= self.caps['body_bytes']
             and self.header+HEADER_UNKNOWN <= self.caps['header_bytes'], 'Source budget exhausted')
        self.event(dict(event='request', field_id=key, method='GET', url=row['url'],
                        start=row['range']['start'], end=row['range']['end'],
                        reserved_body_bytes=length, reserved_header_bytes=HEADER_UNKNOWN))
        self.seen.add(key); self.body += length; self.header += HEADER_UNKNOWN
        return length

    def headers(self, row, status, headers):
        # Parsed HTTP values plus a full4KiB status/framing allowance; this is
        # a conservative response-header charge, not a TLS wire-byte claim.
        size = sum(len(str(k).encode('latin1'))+len(str(v).encode('latin1'))+4
                   for k, v in headers.items())+4096
        need(size <= HEADER_UNKNOWN, 'Header reservation exceeded')
        self.event(dict(event='headers', field_id=row['field_id'], status=status,
                        headers=dict(headers), conservative_header_bytes=size))
        self.header -= HEADER_UNKNOWN-size

    def complete(self, row, raw):
        self.event(dict(event='complete', field_id=row['field_id'], body_bytes=len(raw),
                        sha256=hashlib.sha256(raw).hexdigest()))
        self.completed += 1

    def summary(self):
        return dict(requests=len(self.seen), completed=self.completed,
                    body_reserved_or_consumed_bytes=self.body, conservative_header_bytes=self.header,
                    unsettled_requests=len(self.seen)-self.completed)

    def close(self):
        self.stream.close()


def fetch(row, ledger, session, guard, deadline):
    length = ledger.begin(row); selected = row['range']; response = None
    try:
        guard(incoming=length, full=False)
        need(time.monotonic() < deadline, 'Native stage deadline reached')
        response = session.get(row['url'], headers={
            'User-Agent': 'Project1-finite-native-GEFS/1.0', 'Accept-Encoding': 'identity',
            'Range': f'bytes={selected["start"]}-{selected["end"]}', 'If-Match': row['parent']['etag']},
            stream=True, allow_redirects=False, timeout=(30, 30))
        need(response.url == row['url'], 'Redirected or changed response URL')
        raw_headers = response.raw.headers
        for name in ('Content-Length', 'Content-Range', 'ETag', 'Last-Modified'):
            need(len(raw_headers.getlist(name)) == 1, 'Duplicate or missing native identity/framing header')
        headers = dict(response.headers)
        ledger.headers(row, response.status_code, headers)
        validate_response(row, response.status_code, headers)
        chunks = []; count = 0
        while count < length:
            need(time.monotonic() < deadline, 'Native read deadline reached')
            block = response.raw.read(min(65536, length-count), decode_content=False)
            need(block and len(block) <= length-count, 'Truncated or overlong native payload')
            chunks.append(block); count += len(block)
        raw = b''.join(chunks)
        need(len(raw) == length)
        ledger.complete(row, raw)
        return raw, dict(status=206, headers=headers)
    except BaseException as error:
        ledger.event(dict(event='error', field_id=row['field_id'], error_type=type(error).__name__,
                          reason=str(error), remaining_body_conservatively_charged=True))
        raise
    finally:
        if response is not None:
            response.close()
        session.cookies.clear()


def authority(path, *, check_clock=True):
    a = read(path); root = Path(a['root'])
    need(a['kind'] == 'gefs_finite_native_authority_v1' and a['root_review_approved'] is True
         and Path(path) == root/(a['stage']+'.authority.json')
         and a['stage'] in ('pilot', 'remaining') and root.resolve() == root)
    need(all(a.get(k) is v if isinstance(v, bool) else a.get(k) == v for k, v in FLAGS.items()))
    for ref in a['sources']:
        checked(ref)
    need(identity(__file__) in a['sources'], 'Only the frozen native entry can execute')
    manifest = read(checked(a['manifest'])); profile = read(checked(a['resource_profile']))
    need(manifest['status'] == 'PASS_OFFLINE_NATIVE_PARTITION'
         and manifest['cache_reuse_qualified'] is True
         and manifest['native_ancestry_exact_scope']['missing_fields_with_ancestral_attempts'] == 0)
    fields = manifest['fields']; need(len(fields) == 1920 and len({x['field_id'] for x in fields}) == 1920)
    byid = {x['field_id']: x for x in fields}
    need(type(a['field_ids']) is list and len(a['field_ids']) == len(set(a['field_ids']))
         and set(a['field_ids']) <= set(byid))
    rows = [byid[x] for x in a['field_ids']]
    for row in rows:
        validate_field(row)
    if check_clock:
        need(datetime.now(timezone.utc) < datetime.fromisoformat(a['expires_utc']), 'New native authority expired')
    if a['stage'] == 'remaining':
        prior = read(checked(a['pilot_acceptance']))
        need(prior['status'] == 'PASS_TECHNICAL_NATIVE_PILOT' and prior['manifest'] == a['manifest'])
        need(not set(a['field_ids']).intersection(prior['field_ids']), 'Pilot fields cannot be queried twice')
        need(set(a['field_ids']) == set(byid)-set(prior['field_ids']), 'The remaining packet must be complete')
    else:
        import qualify_gefs_native_daily as decoder
        need(a['field_ids'] == decoder.select_pilot(fields), 'The exact fixed calendar pilot is required')
    return a, rows, profile


def prepare(root, manifest_path, stage):
    """Freeze exact source copies and prospective finite authority; no network."""
    import importlib
    import qualify_gefs_native_daily as decoder
    root = Path(root).resolve(); manifest_path = Path(manifest_path).resolve()
    need(stage in ('pilot', 'remaining') and manifest_path.parent == root)
    need(root.is_dir() and not root.is_symlink() and not (root/(stage+'.authority.json')).exists())
    names = ('run_gefs_native_packet.py', 'qualify_gefs_native_daily.py', 'gefs_native_resources.py',
             'gefs_mean_control_math.py', 'guard_gefs_existing_parent.py', 'supervise_gefs_partial_batches.py')
    source_root = root/'sources'; source_root.mkdir(exist_ok=True)
    copies = []
    for name in names:
        original = Path(__file__).resolve().parent/name; target = source_root/name
        if original != target:
            if target.exists():
                need(target.read_bytes() == original.read_bytes(), 'Frozen source differs; new namespace required')
            else:
                with target.open('xb') as stream:
                    stream.write(original.read_bytes()); stream.flush(); os.fsync(stream.fileno())
        copies.append(identity(target))
    resource_source = next(x for x in copies if Path(x['path']).name == 'gefs_native_resources.py')
    spec = importlib.util.spec_from_file_location('_native_frozen_resources_prepare', resource_source['path'])
    resources = importlib.util.module_from_spec(spec); spec.loader.exec_module(resources)
    old = resources.OLD_AUTHORITY
    profile = resources.prepare_profile(old, root)
    profile_ref = write_new(root/(stage+'.resource_profile.json'), profile)
    manifest = read(manifest_path); fields = manifest['fields']; pilot_ids = decoder.select_pilot(fields)
    extra = {}
    previous_header = previous_body = 0
    if stage == 'pilot':
        ids = pilot_ids; wall_seconds = 1800
    else:
        previous_ref = identity(root/'pilot.accepted.json'); previous = read(previous_ref['path'])
        need(previous['status'] == 'PASS_TECHNICAL_NATIVE_PILOT'
             and previous['manifest'] == identity(manifest_path)
             and previous['field_ids'] == pilot_ids, 'Closed accepted pilot is required')
        need(read(root/'pilot.watch.final.json')['process_closed'] is True)
        ids = [x['field_id'] for x in fields if x['field_id'] not in set(pilot_ids)]
        previous_header = previous['costs']['conservative_header_bytes']
        previous_body = previous['costs']['body_reserved_or_consumed_bytes']
        wall_seconds = 7200
        extra['pilot_acceptance'] = previous_ref
    byid = {x['field_id']: x for x in fields}
    missing = [byid[x] for x in ids if byid[x]['cache'] is None]
    selected_body = sum(validate_field(x) for x in missing)
    need(previous_body+selected_body <= 256*MIB and previous_header < 16*MIB)
    import eccodes
    import requests
    value = dict(kind='gefs_finite_native_authority_v1', root_review_approved=True, created_utc=now(),
        expires_utc=datetime.fromtimestamp(time.time()+wall_seconds+600, timezone.utc).isoformat(),
        root=str(root), stage=stage, field_ids=ids, sources=copies, manifest=identity(manifest_path),
        resource_profile=profile_ref, wall_seconds=wall_seconds,
        caps=dict(requests=len(missing), body_bytes=selected_body, header_bytes=16*MIB-previous_header),
        inherited_native_stage_costs=dict(body=previous_body, header=previous_header),
        inherited_metadata_costs=dict(body=manifest['costs']['metadata_body_bytes_already_spent'],
            header=manifest['costs']['metadata_header_bytes_already_spent']),
        environment=dict(python=sys.version, executable=sys.executable,
            eccodes_python=eccodes.__version__, eccodes_api=eccodes.codes_get_api_version(),
            requests=requests.__version__), one_attempt_per_missing_field=True,
        maximum_source_body_bytes_whole_packet=256*MIB,
        maximum_source_header_bytes_whole_packet=16*MIB, **extra, **FLAGS)
    return write_new(root/(stage+'.authority.json'), value)


def audit(path):
    """Closed raw-to-scalar-to-daily replay, valid after live authority expiry."""
    import qualify_gefs_native_daily as decoder
    a, rows, _ = authority(path, check_clock=False)
    root = Path(a['root']); stage = a['stage']; final_ref = identity(root/(stage+'.final.json'))
    receipt = read(final_ref['path'])
    need(receipt['status'] == ('PASS_TECHNICAL_NATIVE_PILOT' if stage == 'pilot' else 'PASS_TECHNICAL_NATIVE_PACKET')
         and receipt['manifest'] == a['manifest'] and receipt['authority'] == identity(path)
         and receipt['field_ids'] == a['field_ids'])
    ledger_path = checked(receipt['ledger']); events = [json.loads(x) for x in ledger_path.read_text().splitlines()]
    requests = {}; responses = {}; complete = {}; body = header = 0
    expected = {x['field_id']: x for x in rows if x['cache'] is None}
    for event in events:
        field_id = event['field_id']; need(field_id in expected)
        if event['event'] == 'request':
            need(field_id not in requests)
            row = expected[field_id]
            need(event['method'] == 'GET' and event['url'] == row['url']
                 and event['start'] == row['range']['start'] and event['end'] == row['range']['end']
                 and event['reserved_body_bytes'] == validate_field(row)
                 and event['reserved_header_bytes'] == HEADER_UNKNOWN)
            requests[field_id] = event
        elif event['event'] == 'headers':
            need(field_id in requests and field_id not in responses)
            validate_response(expected[field_id], event['status'], event['headers'])
            measured = sum(len(str(k).encode('latin1'))+len(str(v).encode('latin1'))+4
                           for k,v in event['headers'].items())+4096
            need(event['conservative_header_bytes'] == measured and measured <= HEADER_UNKNOWN)
            responses[field_id] = dict(status=event['status'], headers=event['headers']); header += measured
        elif event['event'] == 'complete':
            need(field_id in responses and field_id not in complete)
            need(event['body_bytes'] == validate_field(expected[field_id]))
            complete[field_id] = event; body += event['body_bytes']
        else:
            need(False, 'Error or unknown event cannot close a successful native stage')
    need(set(requests) == set(responses) == set(complete) == set(expected))
    need(receipt['costs'] == dict(requests=len(expected), completed=len(expected),
         body_reserved_or_consumed_bytes=body, conservative_header_bytes=header, unsettled_requests=0))
    need(len(receipt['qualified_fields']) == len(rows))
    records = []
    for row, ref in zip(rows, receipt['qualified_fields']):
        record = read(checked(ref)); raw_ref = record['native_payload']; raw = checked(raw_ref).read_bytes()
        if row['cache'] is not None:
            need(raw_ref == row['cache']['payload']); response = None
        else:
            need(raw_ref['path'] == str(root/stage/'native'/(row['field_id']+'.grib2'))
                 and raw_ref['sha256'] == complete[row['field_id']]['sha256'])
            response = responses[row['field_id']]
        decoded = decoder.qualify_field(raw, row, response=response); decoded['native_payload'] = raw_ref
        need(record == decoded, 'Raw native replay differs from saved scalar')
        records.append(record)
    days = decoder.aggregate_days(records); daily = read(checked(receipt['daily']))
    replay = independent_daily(records, days)
    need(daily == dict(days=days, independent_replay=replay, **FLAGS))
    return dict(kind='gefs_native_independent_stage_acceptance_v1', status=receipt['status'],
        stage=stage, manifest=a['manifest'], authority=identity(path), final=final_ref,
        field_ids=a['field_ids'], fields=len(records), days=len(days), costs=receipt['costs'],
        independent_raw_replay=True, independent_daily_replay=replay, observed_utc=now(), **FLAGS)


def process(pid):
    import guard_gefs_existing_parent as pinned
    return pinned.process_identity(pid)


def stage_worker(path):
    import requests
    import gefs_native_resources as resources
    import qualify_gefs_native_daily as decoder
    import eccodes
    a, rows, profile = authority(path); root = Path(a['root']); stage = a['stage']
    need(a['environment']['python'] == sys.version
         and a['environment']['eccodes_python'] == eccodes.__version__
         and a['environment']['eccodes_api'] == eccodes.codes_get_api_version()
         and a['environment']['requests'] == requests.__version__, 'Frozen decoder environment changed')
    started = time.monotonic()
    while not (root/(stage+'.launch.json')).exists():
        need(time.monotonic()-started < 10, 'Native launch handshake timeout'); time.sleep(.05)
    launch = read(root/(stage+'.launch.json'))
    need(process(os.getpid())['start_ticks'] == launch['worker']['start_ticks'])
    duration = min(a['wall_seconds'], datetime.fromisoformat(a['expires_utc']).timestamp()-time.time())
    deadline = started+duration
    def timed_out(signum, frame):
        raise TimeoutError('Finite native stage deadline')
    signal.signal(signal.SIGALRM, timed_out); signal.signal(signal.SIGTERM, timed_out)
    signal.setitimer(signal.ITIMER_REAL, duration)
    # Bound each HTTP status/header line before requests/urllib3 invokes httplib.
    http.client._MAXLINE = 4096; http.client._MAXHEADERS = 64
    lock_streams = []
    ledger = None; records = []; saved = []; failure = None
    session = requests.Session(); session.trust_env = False
    session.mount('https://', requests.adapters.HTTPAdapter(max_retries=0, pool_connections=1, pool_maxsize=1))
    def guard(*, incoming=0, full=False):
        need(time.monotonic() < deadline, 'Finite native stage deadline')
        watcher_path = root/(stage+'.watch.ready.json')
        if watcher_path.exists():
            watcher = read(watcher_path)['watcher']; actual = process(watcher['pid'])
            need(actual.get('alive') and actual['start_ticks'] == watcher['start_ticks']
                 and actual['argv'] == watcher['argv'], 'Independent native watcher is absent')
        else:
            need(False, 'Independent native watcher is not ready')
        for ref in a['sources']:
            checked(ref)
        return resources.guard(profile, incoming=incoming, full=full)
    try:
        for lock_path in profile['lock_paths']:
            handle = open(lock_path, 'a+b')
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB); lock_streams.append(handle)
        while not (root/(stage+'.watch.ready.json')).exists():
            need(time.monotonic()-started < 30, 'Native watcher handshake timeout'); time.sleep(.1)
        guard(full=True)
        output = root/stage; output.mkdir(exist_ok=False)
        (output/'native').mkdir(); (output/'qualified').mkdir()
        allowed = [x['field_id'] for x in rows if x['cache'] is None]
        need(len(allowed) == a['caps']['requests'], 'Exact prospective request cap differs')
        ledger = Ledger(output/'requests.jsonl', a['caps'], allowed)
        for index, row in enumerate(rows):
            guard(full=index > 0 and index % 16 == 0)
            if row['cache'] is not None:
                # Manifest producer binds the original payload; no duplicate raw copy.
                raw_ref = row['cache']['payload']; raw = checked(raw_ref).read_bytes(); response = None
            else:
                raw, response = fetch(row, ledger, session, guard, deadline)
                guard(incoming=len(raw), full=False)
                raw_path = output/'native'/(row['field_id']+'.grib2')
                with raw_path.open('xb') as stream:
                    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
                raw_ref = identity(raw_path)
            numeric = decoder.qualify_field(raw, row, response=response)
            numeric['native_payload'] = raw_ref
            guard(incoming=len(canonical(numeric)), full=False)
            numeric_ref = write_new(output/'qualified'/(row['field_id']+'.json'), numeric)
            records.append(numeric); saved.append(numeric_ref)
            replace_state(root/(stage+'.heartbeat.json'), dict(utc=now(), complete=len(records),
                total=len(rows), wall_seconds=time.monotonic()-started, costs=ledger.summary(), **FLAGS))
        days = decoder.aggregate_days(records)
        need(ledger.completed == a['caps']['requests'] and ledger.summary()['unsettled_requests'] == 0,
             'Native request settlement is incomplete')
        # A separate scalar arithmetic replay detects implementation/normalization
        # mistakes without fitting anything or retaining decoded grids.
        replay = independent_daily(records, days)
        guard(full=True)
        daily_ref = write_new(output/'daily.json', dict(days=days, independent_replay=replay, **FLAGS))
        result = dict(kind='gefs_finite_native_stage_receipt_v1', status='PASS_TECHNICAL_NATIVE_PILOT'
            if stage == 'pilot' else 'PASS_TECHNICAL_NATIVE_PACKET', stage=stage,
            manifest=a['manifest'], authority=identity(path), resource_profile=a['resource_profile'],
            field_ids=a['field_ids'], qualified_fields=saved, daily=daily_ref,
            ledger=identity(ledger.path), costs=ledger.summary(), days=len(days), fields=len(records),
            wall_seconds=time.monotonic()-started, finished_utc=now(),
            cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
            maximum_resident_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            actual_rlimits={name:list(resource.getrlimit(getattr(resource,name)))
                for name in ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')}, **FLAGS)
    except BaseException as error:
        failure = error
        result = dict(kind='gefs_finite_native_stage_receipt_v1', status='HOLD', stage=stage,
                      error_type=type(error).__name__, reason=str(error), fields=len(records),
                      costs=None if ledger is None else ledger.summary(), finished_utc=now(), **FLAGS)
    finally:
        if ledger is not None:
            ledger.close()
        session.close()
        signal.setitimer(signal.ITIMER_REAL, 0)
        write_new(root/(stage+'.final.json'), result)
        for handle in lock_streams:
            handle.close()
    if failure is not None:
        raise failure
    return result


def independent_daily(records, days):
    """Independent equal-weight arithmetic on exported native physical scalars."""
    from fractions import Fraction
    byday = {}
    for row in records:
        target = row['target_date']; byday.setdefault(target, []).append(row)
    need(len(days) == len(byday), 'Independent daily domain differs')
    # Decoder exposes compact per-variable all31 daily results. Validate using
    # another aggregation, with rational arithmetic and an explicit role map.
    for day in days:
        target = day['target_date']; fields = byday[target]
        for variable, column in (('APCP', 'ppt_mm'), ('SOILW', 'soil_m3_m3')):
            selected = [r for r in fields if r['variable'] == variable]
            control = [r for r in selected if r['role'] == 'control']
            mean = [r for r in selected if r['role'] == 'provider_perturbed_mean']
            need(len(control) == len(mean) == 4)
            expected = (30*sum((Fraction(r['value']) for r in mean), Fraction())
                        +sum((Fraction(r['value']) for r in control), Fraction()))/31
            if variable == 'SOILW':
                expected /= 4
            need(float(expected) == day[column], 'Independent UTC daily arithmetic differs')
    return dict(status='PASS', days=len(days), native_fields=len(records),
                method='independent_rational_direct_role_weighted_sum', **FLAGS)


def limits(worker):
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3) if worker else (512*MIB, 512*MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (1800, 1860) if worker else (120, 150))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*MIB, 32*MIB) if worker else (MIB, MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))


def launch(path):
    import supervise_gefs_partial_batches as supervision
    a, rows, profile = authority(path); root = Path(a['root']); stage = a['stage']
    need(not (root/(stage+'.launch.json')).exists() and not (root/stage).exists(),
         'Stage already spent or launched')
    source = identity(__file__)
    environment = dict(os.environ)
    for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        environment[name] = '1'
    argv = [sys.executable, '-B', str(Path(__file__).resolve()), '--authority', str(path), '--worker']
    stdout = (root/(stage+'.stdout.log')).open('xb'); stderr = (root/(stage+'.stderr.log')).open('xb')
    worker = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                              start_new_session=True, preexec_fn=lambda: limits(True), env=environment)
    witness = None
    try:
        witness = supervision.record(worker, argv, source)
        value = dict(kind='gefs_native_launch_v1', authority=identity(path), worker=witness,
                     launched_utc=now(), deadline_epoch=time.time()+a['wall_seconds'])
        write_new(root/(stage+'.launch.json'), value)
        args = [sys.executable, '-B', str(Path(__file__).resolve()), '--authority', str(path), '--watch']
        watch = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True,
                                 preexec_fn=lambda: limits(False), env=environment)
        watch_record = supervision.record(watch, args, source)
        write_new(root/(stage+'.watch.launch.json'), dict(watcher=watch_record, utc=now()))
    except BaseException:
        supervision.stop_child(worker, witness); raise
    finally:
        stdout.close(); stderr.close()
    return dict(worker=witness, watcher=watch_record, root=str(root), stage=stage)


def watch(path):
    import guard_gefs_existing_parent as pinned
    a, _, _ = authority(path); root = Path(a['root']); stage = a['stage']
    launch_value = read(root/(stage+'.launch.json')); worker = launch_value['worker']
    own = process(os.getpid()); own.pop('exists', None); own.pop('alive', None); own.pop('ppid', None)
    own['source'] = identity(__file__)
    write_new(root/(stage+'.watch.ready.json'), dict(watcher=own, utc=now()))
    deadline = min(launch_value['deadline_epoch'], datetime.fromisoformat(a['expires_utc']).timestamp())
    signals = []
    while pinned._live(worker, pinned.process_identity):
        if time.time() >= deadline:
            for number, pause in ((signal.SIGTERM, 15), (signal.SIGKILL, 5)):
                if not pinned._live(worker, pinned.process_identity):
                    break
                def check():
                    checked(worker['source']); need(time.time() >= deadline)
                replace_state(root/(stage+'.watch.signal.json'), dict(pid=worker['pid'], signal=number, utc=now()))
                pinned._send_pinned(worker, number, check); signals.append(number)
                until = time.monotonic()+pause
                while time.monotonic() < until and pinned._live(worker, pinned.process_identity):
                    time.sleep(.2)
            break
        time.sleep(5)
    closed = not pinned._live(worker, pinned.process_identity)
    write_new(root/(stage+'.watch.final.json'), dict(status='CLOSED' if closed else 'HOLD_PROCESS_ALIVE',
              process_closed=closed, signals=signals, utc=now(), **FLAGS))


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--authority')
    parser.add_argument('--root'); parser.add_argument('--manifest'); parser.add_argument('--stage', choices=('pilot','remaining'))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--launch', action='store_true'); mode.add_argument('--worker', action='store_true')
    mode.add_argument('--watch', action='store_true')
    mode.add_argument('--prepare', action='store_true'); mode.add_argument('--audit', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        need(args.root and args.manifest and args.stage)
        result = prepare(args.root, args.manifest, args.stage)
    else:
        need(args.authority is not None)
        result = (launch(args.authority) if args.launch else stage_worker(args.authority) if args.worker
                  else audit(args.authority) if args.audit else watch(args.authority))
    if result is not None:
        print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
