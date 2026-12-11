#!/usr/bin/env python3
"""Finite NWM record attribution: restricted local selection, HEAD, native pairs.

Every network phase requires a separately reviewed, source-bound authority.
Native blocks are retained for a later offline reader; no result adopts a source.
"""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timedelta, timezone
from email.parser import BytesHeaderParser
import hashlib
import http.client
import importlib
import io
import json
import math
import os
from pathlib import Path
import re
import resource
import ssl
import sys
import time
from urllib.parse import urlparse

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE/'source_evidence_resolution_20261210_r01'
ARCHIVE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd/data/recovery_bootstrap/muscat_backup_20260406/results.pkl')
ARCHIVE_SHA = '34bf8c085190afcde6afd71a70f2644eb904f923a42d48f624cf86b94159b947'
ARCHIVE_BYTES = 166592726
ARCHIVE_PAIRS = 1832084
WIRE = BASE/'common_input_release_20261209_r01/source_correspondence_20261209_r01/gauge_sources.r01/expand_usgs_utc_coverage.py'
WIRE_SHA = '23bc31fc7b116392639e6f6b3d51f27c052f84998f6510d1d1b17320f10b1a39'
OLD_CONTROLS = BASE/'origin_input_bundles_20261206_r01/nwm_pilot/remote_scalar_controls.json'
OLD_CONTROL_SHA = '06df8c264aba9e2aec8c3f26750a590f0558fda5827f02573b68f2f73645ed24'
VIEW = BASE/'qualified_input_preparation_20261210_r01/release/source_evidence_view.r01.json'
VIEW_SHA = 'fd2ce24037bfc1e0be17f75bef725e653f9996dc99d4234daf02d9f305b67e53'
IDS = (17682474, 17684066)
HOST = 'storage.googleapis.com'
BLOCK = 65536
MIB = 1024**2
CLOSURE_BYTES = 256*1024
FLAGS = dict(source_adopted=False, accepted_for_model_inputs=False,
    whole_archive_attribution_certified=False, numerical_edition_qualified=False,
    historical_publication_certified=False, model_fits_started=0,
    fitting_authorized=False, article_changed=False, reference_results_modified=False)
METADATA_LIMITS = dict(attempts=2, body_bytes=32768, header_bytes=32768,
    response_header_bytes=16384, response_error_body_bytes=16384,
    retained_bytes=16*MIB, ram_bytes=512*MIB, seconds=600, workers=1)
NATIVE_LIMITS = dict(attempts=128, body_bytes=8*MIB, header_bytes=128*16384,
    response_header_bytes=16384, block_bytes=BLOCK, retained_bytes=16*MIB,
    ram_bytes=512*MIB, seconds=600, workers=1)
SELECTORS = (
    ('primary_v20', '2021-01-23', 12, 1, 12, 'calibration', 'primary_consumed'),
    ('primary_v21', '2022-12-25', 12, 1, 12, 'illustration', 'primary_consumed'),
    ('reserve_v20', '2021-04-08', 12, 7, 180, 'calibration', 'reserve_not_authorized'),
    ('reserve_v21', '2021-04-23', 12, 7, 180, 'calibration', 'reserve_not_authorized'),
    ('old_reference_v20', '2021-01-23', 12, 1, 3, 'calibration', 'reference_only'),
    ('old_reference_v21', '2022-12-25', 12, 1, 1, 'illustration', 'reference_only'))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc).isoformat()


def resources():
    return importlib.import_module('source_resolution_resources')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for raw in iter(lambda: f.read(MIB), b''):
            h.update(raw)
    return h.hexdigest()


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 2*MIB,
            'Small regular evidence/source required')
    return dict(path=str(p.resolve()), bytes=p.stat().st_size, sha256=sha(p))


def checked(ref):
    require(identity(ref['path']) == ref, 'Bound evidence or source changed')
    return Path(ref['path'])


def read(path):
    p = Path(path)
    identity(p)
    return json.loads(p.read_bytes())


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))+'\n').encode()


def check_rss():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    require(peak <= 512*MIB, 'NWM512MiB RSS ceiling exceeded: '+str(peak))


def environment():
    import h5py
    import numpy
    return dict(executable=str(Path(sys.executable).resolve()), python=sys.version,
                h5py=h5py.__version__, hdf5=h5py.version.hdf5_version,
                numpy=numpy.__version__)


def source_refs():
    import origin_bundle_nwm
    refs = [identity(__file__), identity(Path(__file__).with_name('replay_nwm_native_attribution.py')),
            identity(Path(origin_bundle_nwm.__file__)), identity(WIRE), identity(resources().__file__)]
    require(refs[3]['sha256'] == WIRE_SHA, 'Qualified wire source changed')
    return refs


def selection_profile():
    return dict(kind='bounded_nwm_raw_key_selection_profile_v1', sources=source_refs(),
        archive=dict(path=str(ARCHIVE), bytes=ARCHIVE_BYTES, sha256=ARCHIVE_SHA,
                     pairs=ARCHIVE_PAIRS), environment=environment(),
        selectors=[list(s) for s in SELECTORS], retained_selected_records=6,
        ram_bytes=512*MIB, seconds=180, network_requests=0,
        resource_authority=identity(ROOT/'resource.authorization.json'), **FLAGS)


def select_records(archive=ARCHIVE, *, expected_sha=ARCHIVE_SHA,
                   expected_bytes=ARCHIVE_BYTES, expected_pairs=ARCHIVE_PAIRS):
    """One exhausted nonexecuting pass; keep only six predetermined key tuples."""
    import origin_bundle_nwm as restricted
    archive = Path(archive)
    require(archive.is_file() and not archive.is_symlink() and archive.stat().st_size == expected_bytes,
            'Pinned scalar archive size differs')
    deadline = time.monotonic()+180
    before = sha(archive)
    require(before == expected_sha, 'Pinned scalar archive hash differs')
    require(identity(VIEW)['sha256'] == VIEW_SHA and identity(OLD_CONTROLS)['sha256'] == OLD_CONTROL_SHA,
            'Pinned scientific evidence differs')
    view, old = read(VIEW), read(OLD_CONTROLS)
    wanted = {(day, cycle, member, lead): (name, role, scope)
              for name, day, cycle, member, lead, role, scope in SELECTORS}
    rows, count = {}, 0
    for key, value in restricted.iter_scalar_dictionary(archive):
        count += 1
        if count % 10000 == 0:
            check_rss()
            require(time.monotonic() < deadline, 'Finite180s offline selection deadline reached')
        require(count <= expected_pairs, 'Scalar archive pair ceiling exceeded')
        parsed = restricted.parse_key(key)
        if parsed is None:
            continue
        issue, cycle, member, lead = parsed
        selector = (issue.isoformat(), cycle, member, lead)
        if selector not in wanted:
            continue
        name, role, scope = wanted[selector]
        require(name not in rows, 'Duplicate logical selected native key')
        require(math.isfinite(value) and value >= 0, 'Invalid selected archived scalar')
        require(view['origin_roles'].get(issue.isoformat()) == role, 'Registered origin role changed')
        valid = datetime.combine(issue, datetime.min.time(), tzinfo=timezone.utc)+timedelta(hours=cycle+lead)
        consumed = 1 <= (valid.date()-issue).days <= 8
        require(scope == 'reference_only' or consumed, 'Selected key outside consumed forecast days')
        require(re.fullmatch(r'nwm\.\d{8}/medium_range_mem[1-7]/nwm\.t\d{2}z\.medium_range\.channel_rt_[1-7]\.f\d{3}\.conus\.nc', key),
                'Selected key is not an exact public native object key')
        rows[name] = dict(name=name, key=key, url='https://'+HOST+'/national-water-model/'+key,
            issue=issue.isoformat(), cycle_utc=cycle, member=member, lead_hours=lead,
            valid_utc=valid.isoformat(), origin_role=role, purpose=scope,
            consumed_forecast_support=consumed, archived_raw_cms=float(value))
    require(count == expected_pairs and sha(archive) == before and archive.stat().st_size == expected_bytes,
            'Archive changed or terminal pair count differs')
    require(time.monotonic() < deadline, 'Selection exceeded finite180s after final hash')
    required = {s[0] for s in SELECTORS if s[6] != 'reserve_not_authorized'}
    require(required <= set(rows), 'A required predeclared key is absent')
    missing_reserves = [s[0] for s in SELECTORS if s[6] == 'reserve_not_authorized' and s[0] not in rows]
    for control in old['controls']:
        matching = [r for r in rows.values() if r['key'] == control['key']]
        require(len(matching) == 1 and matching[0]['archived_raw_cms'] == control['expected_local_archive_value_cms'],
                'Old reference scalar differs from pinned archive')
    return dict(kind='nwm_consumed_raw_key_selection_v1', created_utc=now(),
        archive=dict(path=str(archive.resolve()), bytes=expected_bytes, sha256=before,
                     pairs_scanned=count, after_sha256=before),
        parser=identity(restricted.__file__), source=identity(__file__), environment=environment(),
        view=identity(VIEW), old_controls=identity(OLD_CONTROLS),
        selection_method='One exhausted restricted native-dictionary opcode pass; no pickle execution',
        records=[rows[s[0]] for s in SELECTORS if s[0] in rows], missing_optional_reserves=missing_reserves,
        archive_loaded_as_object=False,
        elapsed_seconds=180-(deadline-time.monotonic()),
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        new_network_requests=0, **FLAGS)


def validate_selection(selection):
    require(selection['kind'] == 'nwm_consumed_raw_key_selection_v1' and
            selection['archive']['sha256'] == ARCHIVE_SHA and
            selection['archive']['after_sha256'] == ARCHIVE_SHA and
            selection['archive']['bytes'] == ARCHIVE_BYTES and
            selection['archive']['pairs_scanned'] == ARCHIVE_PAIRS and
            selection['archive_loaded_as_object'] is False, 'Pinned exhausted selection required')
    require(selection['source'] == identity(__file__), 'Selection source changed')
    for key, value in FLAGS.items():
        require(selection.get(key) == value, 'Selection cannot adopt a source')
    rows = selection['records']
    missing = selection['missing_optional_reserves']
    require(isinstance(missing,list) and len(missing)==len(set(missing)) and
            set(missing) <= {'reserve_v20','reserve_v21'}, 'Only optional reserves may be absent')
    present_selectors = [s for s in SELECTORS if s[0] not in missing]
    require(len(rows) == len(present_selectors) and [r['name'] for r in rows] == [s[0] for s in present_selectors], 'Exact selected roles required')
    for row, (name, day, cycle, member, lead, role, purpose) in zip(rows, present_selectors):
        key = (f'nwm.{day.replace("-", "")}/medium_range_mem{member}/'
               f'nwm.t{cycle:02d}z.medium_range.channel_rt_{member}.f{lead:03d}.conus.nc')
        issue=datetime.fromisoformat(day).replace(hour=cycle,tzinfo=timezone.utc)
        valid=issue+timedelta(hours=lead)
        consumed=1<=(valid.date()-issue.date()).days<=8
        require(row['key'] == key and row['url'] == 'https://'+HOST+'/national-water-model/'+key and
                (row['name'],row['issue'],row['cycle_utc'],row['member'],row['lead_hours']) ==
                (name,day,cycle,member,lead) and row['valid_utc']==valid.isoformat() and
                row['consumed_forecast_support'] is consumed and
                row['origin_role'] == role and row['purpose'] == purpose and
                math.isfinite(row['archived_raw_cms']) and row['archived_raw_cms'] >= 0,
                'Selected native key or role changed')
    checked(selection['parser']); checked(selection['view']); checked(selection['old_controls'])
    return rows[:2]


def make_plan(phase, selection_path, metadata_path=None):
    selection = read(selection_path)
    parents = validate_selection(selection)
    p = dict(kind='nwm_native_attribution_plan_v1', phase=phase, selection=identity(selection_path),
        sources=source_refs(), environment=environment(), candidate_feature_ids=list(IDS),
        output=str(ROOT/'nwm'/('metadata_r01' if phase == 'metadata' else 'native_r01')),
        no_retry=True, no_automatic_redirect=True, no_whole_file_fallback=True, **FLAGS)
    require(phase in ('metadata', 'native'), 'Known finite phase required')
    if phase == 'metadata':
        p.update(limits=METADATA_LIMITS, parents=parents,
                 tasks=[dict(name=r['name'], method='HEAD', url=r['url']) for r in parents])
    else:
        m = read(metadata_path)
        require(m['kind'] == 'nwm_native_metadata_receipt_v1' and m['status'] == 'METADATA_CAPTURED_SOURCE_HELD' and
                m['selection'] == p['selection'] and len(m['parents']) == 2 and
                m['sources'] == p['sources'], 'Two source-bound metadata parents required')
        replay_accounting(m)
        for row, selected in zip(m['parents'], parents):
            require(row['selected'] == selected and row['status'] == 'CURRENT_GENERATION_CAPTURED',
                    'Metadata parents differ from exact consumed selection')
            checked(row['header']); validate_metadata_headers(read_native_headers(checked(row['header']).read_bytes())[1])
        p.update(limits=NATIVE_LIMITS, metadata=identity(metadata_path), parents=m['parents'])
    return p


def make_authority(plan_path, expires_utc):
    p = read(plan_path)
    expiry=datetime.fromisoformat(expires_utc)
    resource_expiry=datetime.fromisoformat(resources().EXPIRES)
    require(expiry.tzinfo is not None and expiry <= resource_expiry and
            expiry > datetime.now(timezone.utc)+timedelta(seconds=20),
            'Aware authority expiry must preserve20s cleanup and inherited resource expiry')
    return dict(kind='nwm_native_attribution_authorization_v1', root_review_approved=True,
        plan=identity(plan_path), sources=source_refs(), limits=p['limits'], phase=p['phase'],
        output=p['output'], environment=environment(), expires_utc=expires_utc,
        resource_authority=identity(ROOT/'resource.authorization.json'),
        resource_source=identity(resources().__file__), external_timeout_seconds=600,
        external_cleanup_seconds=20, **FLAGS)


def read_native_headers(raw):
    require(0 < len(raw) <= 16384 and raw.endswith(b'\r\n\r\n'), 'Complete bounded native headers required')
    blocks = raw[:-4].split(b'\r\n\r\n')
    require(len(blocks) <= 2, 'At most one interim response allowed')
    for index, block in enumerate(blocks):
        first, rest = block.split(b'\r\n', 1)
        match = re.fullmatch(rb'HTTP/1\.[01] ([1-5][0-9]{2})(?: [^\r\n]*)?', first)
        require(match is not None and b'\x00' not in rest, 'Native status/header malformed')
        status = int(match.group(1))
        require((index == len(blocks)-1 and status >= 200) or (index == 0 and status == 100), 'Unsupported interim response')
        msg = BytesHeaderParser().parsebytes(rest+b'\r\n\r\n')
        require(not msg.defects, 'Malformed native header fields')
        headers = {}
        for key in ('Content-Length', 'Content-Range', 'Content-Encoding', 'Transfer-Encoding',
                    'Location', 'Retry-After', 'ETag', 'Last-Modified', 'x-goog-generation',
                    'x-goog-metageneration', 'x-goog-stored-content-length', 'Accept-Ranges', 'Date'):
            vals = msg.get_all(key, [])
            require(len(vals) <= 1 and all(len(v) <= 1024 for v in vals), 'Duplicate or excessive selected header')
            headers[key] = vals[0] if vals else None
    return status, headers


def validate_metadata_headers(h):
    require(not h['Location'] and not h['Retry-After'] and h['Content-Encoding'] in (None, '', 'identity') and
            h['Transfer-Encoding'] is None and h['Accept-Ranges'] == 'bytes', 'HEAD identity/range support held')
    require(h['Content-Length'] is not None and h['Content-Length'].isdecimal() and
            0 < int(h['Content-Length']) <= 64*MIB, 'Finite parent length required')
    require(h['x-goog-generation'] is not None and h['x-goog-generation'].isdecimal() and
            h['ETag'] is not None and re.fullmatch(r'"[0-9a-fA-F]{32}"', h['ETag']) is not None and
            h['Last-Modified'] is not None, 'Generation, ETag and modification metadata required')
    return dict(generation=h['x-goog-generation'], etag=h['ETag'], object_bytes=int(h['Content-Length']),
                last_modified=h['Last-Modified'])


def wire_class(body_limit):
    require(identity(WIRE)['sha256'] == WIRE_SHA, 'Qualified unbuffered wire source changed')
    tree = ast.parse(WIRE.read_bytes(), filename=str(WIRE))
    nodes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'WireReader']
    require(len(nodes) == 1, 'One qualified WireReader required')
    tree.body = nodes
    scope = dict(time=time, require=require,
                 LIMITS=dict(response_header_bytes=16384, response_body_wire_bytes=body_limit, timeout_seconds=30))
    exec(compile(tree, str(WIRE), 'exec'), scope)
    return scope['WireReader']


class Budget:
    def __init__(self, root, phase, deadline, guard, persist_guard=None):
        self.root, self.phase, self.deadline, self.guard = Path(root), phase, deadline, guard
        self.persist_guard=guard if persist_guard is None else persist_guard
        self.limits = METADATA_LIMITS if phase == 'metadata' else NATIVE_LIMITS
        self.costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
        self.used = set()

    def event(self, kind, **fields):
        raw = encoded(dict(event=kind, **fields))
        path = self.root/'requests.jsonl'
        require(len(raw) <= 4096 and (path.stat().st_size if path.exists() else 0)+len(raw) <= 512*1024,
                'Finite NWM ledger exceeded')
        (self.guard if kind=='request' else self.persist_guard)(len(raw))
        with path.open('ab') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())

    def reserve(self, task, body_limit):
        token = (task['method'], task['url'], task.get('range'))
        require(token not in self.used and self.costs['attempts'] < self.limits['attempts'], 'Exact request used or attempt ceiling')
        require(self.costs['body']+body_limit <= self.limits['body_bytes'] and
                self.costs['header']+16384 <= self.limits['header_bytes'], 'Cumulative wire budget exhausted')
        self.guard(body_limit+16384+2048)
        require(time.monotonic() < self.deadline, 'Finite NWM deadline reached after admission')
        check_rss()
        number = self.costs['attempts']+1
        self.event('request', request_id=number, method=task['method'], url=task['url'],
                   range=task.get('range'), body_reservation=body_limit, header_reservation=16384)
        self.used.add(token); self.costs['attempts'] = number
        return number


def put_raw(root, name, data, guard):
    path = Path(root)/name
    require(path.parent == Path(root) and not path.exists(), 'Exclusive direct native output required')
    guard(len(data))
    with path.open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    return identity(path)


def fetch(task, budget, connection_factory=None):
    """One exact request; no retries, redirects, prefetch or unretained success."""
    p = urlparse(task['url'])
    require(p.scheme == 'https' and p.netloc == HOST and not p.fragment and
            p.path.startswith('/national-water-model/nwm.') and '..' not in p.path and '%' not in p.path,
            'Exact canonical public NWM object required')
    method = task['method']
    require((budget.phase == 'metadata' and method == 'HEAD' and not p.query) or
            (budget.phase == 'native' and method == 'GET' and p.query == 'generation='+task['generation']),
            'Method/generation outside finite phase')
    body_limit = 0 if method == 'HEAD' else task['end']-task['start']+1
    require(method == 'HEAD' or 0 < body_limit <= BLOCK, 'One finite block required')
    number = budget.reserve(task, body_limit)
    b = dict(deadline=budget.deadline, header=0, body=0, uncertain_header=0, uncertain_body=0)
    connection = response = capture = None
    header_complete = clean = False
    raw = bytearray(); status = None; h = None; failure = None
    Reader = wire_class(body_limit)
    try:
        class Capture:
            def __init__(self, stream):
                self.stream, self.raw, self.body, self.active = stream, bytearray(), bytearray(), True
            def call(self, name, n):
                data = getattr(self.stream, name)(n)
                if self.active:
                    require(len(self.raw)+len(data) <= 16384, 'Native header capture overflow')
                    self.raw.extend(data)
                else:
                    require(len(self.body)+len(data)<=body_limit,'Native body fragment capture overflow')
                    self.body.extend(data)
                return data
            def read(self, n=-1): return self.call('read', n)
            def readline(self, n=-1): return self.call('readline', n)
            def __getattr__(self, key): return getattr(self.stream, key)
        def response_class(sock, **kwargs):
            class Raw:
                def makefile(self, mode): return sock.makefile(mode, buffering=0)
            obj = http.client.HTTPResponse(Raw(), **kwargs); original = obj.begin
            def begin():
                nonlocal capture, header_complete
                capture = Capture(obj.fp); obj.fp = Reader(capture, b, sock)
                try:
                    value = original(); header_complete = True; return value
                finally:
                    obj.fp.header = False; capture.active = False
            obj.begin = begin
            return obj
        connection = (connection_factory or http.client.HTTPSConnection)(HOST, timeout=30,
                                                                         context=ssl.create_default_context())
        connection.response_class = response_class
        if callable(getattr(connection, 'connect', None)): connection.connect()
        require(time.monotonic() < budget.deadline, 'Deadline after connection; no request sent')
        request_headers = {'Accept-Encoding':'identity', 'Connection':'close',
                           'User-Agent':'Project1-finite-NWM-attribution/1.0'}
        if method == 'GET':
            request_headers.update(Range=task['range'], **{'If-Match':task['etag']})
        connection.request(method, p.path+('?' + p.query if p.query else ''), headers=request_headers)
        response = connection.getresponse()
        status, h = read_native_headers(bytes(capture.raw))
        require(status == response.status, 'Independent native HTTP status differs')
        require(not h['Location'] and not h['Retry-After'] and h['Content-Encoding'] in (None, '', 'identity') and
                h['Transfer-Encoding'] is None, 'Redirect/service/encoded/mixed framing held')
        if method == 'HEAD':
            require(status == 200, 'Metadata endpoint did not return HTTP200')
            validate_metadata_headers(h)
            # HEAD never reads an entity, even on errors; no buffered prefetch.
        else:
            require(status == 206 and h['Content-Length'] == str(body_limit) and
                    h['Content-Range'] == f"bytes {task['start']}-{task['end']}/{task['object_bytes']}" and
                    h['x-goog-generation'] == task['generation'] and h['ETag'] == task['etag'],
                    'Native range/generation identity differs')
            while len(raw) < body_limit:
                block = response.read(min(16384, body_limit-len(raw)))
                require(bool(block), 'Truncated native range')
                raw.extend(block)
            require(len(raw) == body_limit, 'Native block length differs')
        clean = True
    except Exception as error:
        if isinstance(error, http.client.IncompleteRead) and error.partial:
            require(len(raw)+len(error.partial) <= body_limit, 'Partial native range exceeds reservation')
            raw.extend(error.partial)
        failure = type(error).__name__+': '+str(error)[:300]
    finally:
        # WireReader.read() can accumulate fragments and then raise. Its caller
        # never receives that partial value, but these exact observed fragments
        # remain native evidence and must not disappear from charged accounting.
        if capture is not None and method=='GET': raw=bytearray(capture.body)
        if not clean:
            u = max(0, body_limit-b['body']); b['body'] += u; b['uncertain_body'] += u
        if not header_complete:
            u = max(0, 16384-b['header']); b['header'] += u; b['uncertain_header'] += u
        for key in ('body', 'header', 'uncertain_body', 'uncertain_header'):
            budget.costs[key] += b[key]
        header_ref = put_raw(budget.root, f'{number:03d}.headers.bin', bytes(capture.raw) if capture else b'', budget.persist_guard)
        body_ref = put_raw(budget.root, f'{number:03d}.body.bin', bytes(raw), budget.persist_guard) if method == 'GET' else None
        budget.event('settled', request_id=number, body=b['body'], header=b['header'],
            uncertain_body=b['uncertain_body'], uncertain_header=b['uncertain_header'],
            headers_complete=header_complete, complete=clean, header_ref=header_ref, body_ref=body_ref,
            failure=failure)
        if response: response.close()
        if connection: connection.close()
    return dict(request_id=number, task=task, status=status, headers=h, header=header_ref,
                body=body_ref, complete=clean, error=failure)


def replay_accounting(receipt):
    rows = [json.loads(line) for line in checked(receipt['ledger']).read_bytes().splitlines()]
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    pending = None; used = set()
    for row in rows:
        if row['event'] == 'request':
            require(pending is None and row['request_id'] == costs['attempts']+1, 'Unsettled/misordered reservation')
            token = (row['method'], row['url'], row['range'])
            require(token not in used, 'Repeated native request')
            used.add(token); pending = row; costs['attempts'] += 1
        elif row['event'] == 'settled':
            require(pending is not None and row['request_id'] == pending['request_id'], 'Unbound settlement')
            require(0 <= row['uncertain_body'] <= row['body'] <= pending['body_reservation'] and
                    0 <= row['uncertain_header'] <= row['header'] <= 16384, 'Invalid conservative exposure')
            require(row['complete'] or row['body'] == pending['body_reservation'], 'Unclean body lost reservation')
            require(row['headers_complete'] or row['header'] == 16384, 'Unclean header lost reservation')
            checked(row['header_ref'])
            if row['body_ref']: checked(row['body_ref'])
            for key in ('body', 'header', 'uncertain_body', 'uncertain_header'): costs[key] += row[key]
            pending = None
        else: raise ValueError('Unknown durable event')
    require(pending is None and costs == receipt['costs'], 'Unsettled or different durable costs')
    limits = receipt['limits']
    require(costs['attempts'] <= limits['attempts'] and costs['body'] <= limits['body_bytes'] and
            costs['header'] <= limits['header_bytes'], 'Durable finite ceiling exceeded')
    return costs


def inspect_interrupted_ledger(path, phase):
    """Read-only conservative closeout; never resume or rewrite a spent packet."""
    require(phase in ('metadata','native'), 'Known interrupted phase required')
    raw=Path(path).read_bytes()
    require(len(raw)<=512*1024,'Finite interrupted ledger required')
    incomplete_tail=bool(raw and not raw.endswith(b'\n'))
    lines=raw.splitlines()
    if incomplete_tail: lines=lines[:-1]
    pending=None; costs=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
    for line in lines:
        row=json.loads(line)
        if row['event']=='request':
            require(pending is None and row['request_id']==costs['attempts']+1,'Malformed interrupted reservation sequence')
            pending=row;costs['attempts']+=1
        elif row['event']=='settled':
            require(pending is not None and row['request_id']==pending['request_id'],'Orphan interrupted settlement')
            require(0<=row['uncertain_body']<=row['body']<=pending['body_reservation'] and
                    0<=row['uncertain_header']<=row['header']<=16384,'Invalid interrupted charges')
            for key in ('body','header','uncertain_body','uncertain_header'):costs[key]+=row[key]
            pending=None
        else:raise ValueError('Unexpected interrupted event')
    if pending is not None:
        costs['body']+=pending['body_reservation'];costs['uncertain_body']+=pending['body_reservation']
        costs['header']+=16384;costs['uncertain_header']+=16384
    lim=METADATA_LIMITS if phase=='metadata' else NATIVE_LIMITS
    require(costs['attempts']<=lim['attempts'] and costs['body']<=lim['body_bytes'] and
            costs['header']<=lim['header_bytes'],'Interrupted costs exceed phase authority')
    return dict(kind='nwm_interrupted_ledger_inspection_v1',ledger=identity(path),phase=phase,
        status='HOLD_UNSETTLED_RESERVATION_FULLY_CHARGED' if pending is not None else 'CLOSED_LEDGER_INSPECTED',
        costs=costs,incomplete_tail=incomplete_tail,pending_request=pending,
        requests_started_here=0,automatic_resume_allowed=False,**FLAGS)


class RangeFile(io.RawIOBase):
    def __init__(self, parent, budget, transport=fetch):
        self.parent, self.budget, self.transport = parent, budget, transport
        self.position, self.cache, self.records = 0, {}, []
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.position
    def seek(self, offset, whence=0):
        pos = offset if whence == 0 else self.position+offset if whence == 1 else self.parent['object_bytes']+offset
        require(whence in (0, 1, 2) and 0 <= pos <= self.parent['object_bytes'], 'Invalid native seek')
        self.position = pos; return pos
    def block(self, start):
        if start not in self.cache:
            end = min(start+BLOCK, self.parent['object_bytes'])-1
            task = dict(method='GET', url=self.parent['selected']['url']+'?generation='+self.parent['generation'],
                start=start, end=end, range=f'bytes={start}-{end}', generation=self.parent['generation'],
                etag=self.parent['etag'], object_bytes=self.parent['object_bytes'])
            result = self.transport(task, self.budget)
            self.records.append(result)
            require(result['complete'], 'Native request held: '+str(result['error']))
            self.cache[start] = checked(result['body']).read_bytes()
        return self.cache[start]
    def read(self, size=-1):
        length = self.parent['object_bytes']
        if size is None or size < 0: size = length-self.position
        size = min(size, length-self.position); data = bytearray()
        require(0 <= size <= 64*MIB, 'Bounded HDF5 read required')
        while len(data) < size:
            check_rss(); start = self.position//BLOCK*BLOCK; raw = self.block(start)
            part = raw[self.position-start:self.position-start+size-len(data)]
            require(bool(part), 'Native unfilled range cannot be zero-filled')
            data.extend(part); self.position += len(part)
        return bytes(data)
    def readinto(self, target):
        raw = self.read(len(target)); target[:len(raw)] = raw; return len(raw)


def text_attr(value):
    import numpy as np
    a = np.asarray(value)
    require(a.size == 1, 'Scalar native attribute required')
    value = a.item()
    return value.decode('utf-8') if isinstance(value, bytes) else str(value)


def native_time(handle, name, global_name):
    import numpy as np
    times = []
    if global_name in handle.attrs:
        stamp = text_attr(handle.attrs[global_name]).replace('_', 'T').replace(' UTC', '+00:00').replace('Z', '+00:00')
        value = datetime.fromisoformat(stamp)
        times.append(value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc))
    if name in handle:
        ds = handle[name]
        require(ds.size == 1 and ds.dtype.kind in 'ifu', 'One finite native time required')
        unit = text_attr(ds.attrs['units'])
        match = re.fullmatch(r'(seconds|minutes|hours) since (\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?: ?(?:UTC|\+00:00))?', unit)
        require(match is not None, 'Native UTC time units unsupported')
        require('calendar' not in ds.attrs or text_attr(ds.attrs['calendar']) in ('standard', 'gregorian', 'proleptic_gregorian'),
                'Non-Gregorian native calendar held')
        scalar = float(np.asarray(ds[()]).item()); require(math.isfinite(scalar), 'Invalid native time')
        times.append(datetime.fromisoformat(match[2]).replace(tzinfo=timezone.utc)+
                     timedelta(seconds=scalar*{'seconds':1, 'minutes':60, 'hours':3600}[match[1]]))
    require(times and all(t == times[0] for t in times), 'Missing/inconsistent native time evidence')
    return times[0].isoformat()


def decode_pair(reader, selected):
    import h5py
    import numpy as np
    with h5py.File(reader, 'r', rdcc_nbytes=2*MIB) as handle:
        feature, flow = handle['feature_id'], handle['streamflow']
        require(feature.ndim == flow.ndim == 1 and feature.shape == flow.shape and
                0 < feature.size <= 4000000 and feature.dtype.kind in 'iu' and
                flow.dtype.kind in 'ifu' and feature.dtype.itemsize <= 8 and flow.dtype.itemsize <= 8,
                'One native feature dimension and bounded raw type required')
        dimension_scales = [scale.name for scale in flow.dims[0].values()]
        require(dimension_scales == [feature.name], 'Native streamflow dimension is not feature_id')
        for ds in (feature, flow):
            require(ds.chunks is None or math.prod(ds.chunks)*ds.dtype.itemsize <= 64*MIB,
                    'Native decompression chunk exceeds bound')
            require(len(ds.attrs) <= 64, 'Native attributes exceed bound')
        issue = datetime.fromisoformat(selected['issue']).replace(hour=selected['cycle_utc'], tzinfo=timezone.utc)
        valid = issue+timedelta(hours=selected['lead_hours'])
        require(native_time(handle, 'reference_time', 'model_initialization_time') == issue.isoformat() and
                native_time(handle, 'time', 'model_output_valid_time') == valid.isoformat(), 'Native issue/lead/valid time differs')
        found = {key:[] for key in IDS}
        for start in range(0, feature.size, 65536):
            check_rss(); raw = feature[start:min(start+65536, feature.size)]
            for key in IDS:
                found[key].extend(int(x)+start for x in np.flatnonzero(raw == key))
                require(len(found[key])<=1,'Candidate native ID occurs more than once')
        require(all(len(v) == 1 for v in found.values()), 'Both candidate IDs must be uniquely present')
        units = text_attr(flow.attrs.get('units', ''))
        require(units in ('m3 s-1', 'm3/s', 'm^3 s^-1'), 'Native discharge units differ')
        scale = float(np.asarray(flow.attrs.get('scale_factor', 1)).item())
        offset = float(np.asarray(flow.attrs.get('add_offset', 0)).item())
        require(math.isfinite(scale) and scale > 0 and math.isfinite(offset), 'Finite native packing required')
        require('_Unsigned' not in flow.attrs or text_attr(flow.attrs['_Unsigned']).lower() == 'false',
                'Unsigned reinterpretation not implemented; held')
        values = []
        for key in IDS:
            index = found[key][0]; native = np.asarray(flow[index]).item()
            for missing in ('_FillValue', 'missing_value'):
                if missing in flow.attrs:
                    require(np.asarray(flow.attrs[missing]).size <= 8 and
                            not np.any(np.asarray(flow.attrs[missing]) == native), 'Selected native discharge is missing')
            if 'valid_min' in flow.attrs: require(native >= np.asarray(flow.attrs['valid_min']).item(), 'Native packed value below valid_min')
            if 'valid_max' in flow.attrs: require(native <= np.asarray(flow.attrs['valid_max']).item(), 'Native packed value above valid_max')
            if 'valid_range' in flow.attrs:
                bounds=np.asarray(flow.attrs['valid_range'])
                require(bounds.size==2 and all(math.isfinite(float(x)) for x in bounds.flat) and
                        bounds.flat[0]<=bounds.flat[1], 'Native packed valid_range malformed')
                require(bounds.flat[0]<=native<=bounds.flat[1], 'Native packed value outside valid_range')
            value = float(native)*scale+offset
            require(math.isfinite(value) and value >= 0, 'Invalid physical native discharge')
            difference = abs(value-selected['archived_raw_cms'])
            values.append(dict(feature_id=key, feature_index=index, packed_value=native,
                discharge_cms=value, exact_archive_match=value == selected['archived_raw_cms'],
                absolute_difference_cms=difference))
        matches = [v['feature_id'] for v in values if v['exact_archive_match']]
        outcome = 'UNIQUE_EXACT_MATCH' if len(matches) == 1 else 'INCONCLUSIVE_TIE' if len(matches) == 2 else 'NEITHER_EXACT_MATCH'
        return dict(selected=selected, feature_shape=list(feature.shape), feature_dtype=str(feature.dtype),
            streamflow_dimension_scales=dimension_scales,
            streamflow_dtype=str(flow.dtype), feature_chunks=list(feature.chunks) if feature.chunks else None,
            streamflow_chunks=list(flow.chunks) if flow.chunks else None,
            units=units, scale_factor=scale, add_offset=offset, reference_utc=issue.isoformat(), valid_utc=valid.isoformat(),
            candidates=values, exact_match_feature_ids=matches, outcome=outcome,
            comparison_rule='Exact binary64 reconstruction using stored native scale/offset; no tuned tolerance',
            conclusion_scope='Exact sampled object generation and archived scalar only', **FLAGS)


def execute(plan_path, authority_path, transport=fetch):
    started = time.monotonic()
    p, a = read(plan_path), read(authority_path)
    expected = make_plan(p['phase'], p['selection']['path'], p.get('metadata', {}).get('path'))
    require(p == expected and a == make_authority(plan_path, a['expires_utc']), 'Exact reviewed source-bound authority required')
    expiry = datetime.fromisoformat(a['expires_utc']); require(expiry.tzinfo is not None, 'Aware expiry required')
    require(datetime.now(timezone.utc) < expiry, 'Network authority expired')
    root = Path(p['output']); require(not root.exists(), 'Exclusive packet already used; no automatic restart')
    r = resources()
    with r.packet_lock():
        prior_nwm = r.measure(ROOT/'nwm')['logical_bytes']
        admission = r.guard(16*MIB-prior_nwm, packet='nwm')
        admitted_usage = r.measure(ROOT)['logical_bytes']
        require(datetime.now(timezone.utc) < expiry and time.monotonic() < started+600,
                'Deadline crossed during full inherited admission')
        root.mkdir(parents=True)
        resource_expiry=datetime.fromisoformat(r.EXPIRES)
        final_expiry=min(expiry,resource_expiry)
        hard_deadline=time.monotonic()+(final_expiry-datetime.now(timezone.utc)).total_seconds()
        request_deadline=min(started+600,hard_deadline-20)
        cleanup_deadline=min(started+620,hard_deadline)
        cleanup_errors=[]
        def guard(incoming=0):
            # The full16MiB packet is already reserved under the shared lock.
            # Only the new allocation is measured per write; inherited national
            # inventory scans occur at admission/closeout, not128 times.
            require(not cleanup_errors and type(incoming) is int and incoming >= 0 and
                    datetime.now(timezone.utc) < final_expiry-timedelta(seconds=20) and
                    time.monotonic() < request_deadline, 'Finite packet request clock/expiry reached')
            used = r.measure(ROOT/'nwm')['logical_bytes']
            require(used+incoming+CLOSURE_BYTES <= 16*MIB, 'Reserved whole NWM retention/closure ceiling exceeded')
            added = max(0, r.measure(ROOT)['logical_bytes']-admitted_usage)
            stat = os.statvfs(ROOT)
            require(stat.f_bavail*stat.f_frsize >= max(0,admission['free_required']-added),
                    'Reserved inherited free-space obligation violated')
        def persist_guard(incoming=0):
            try:
                guard(incoming)
                return
            except Exception as persistence_error:
                if not cleanup_errors:cleanup_errors.append(type(persistence_error).__name__+': '+str(persistence_error)[:300])
            # Persistence only: all bytes belong to an existing durable request
            # reservation. No caller can admit another scientific request here.
            require(time.monotonic()<cleanup_deadline and datetime.now(timezone.utc)<final_expiry,
                    'Pre-reserved persistence cleanup allowance expired')
            require(r.measure(ROOT/'nwm')['logical_bytes']+incoming+CLOSURE_BYTES<=16*MIB,
                    'Pre-reserved persistence would consume receipt allowance')
        budget = Budget(root, p['phase'], request_deadline, guard,persist_guard)
        put_raw(root, 'network.used.json', encoded(dict(plan=identity(plan_path), authority=identity(authority_path), started_utc=now())), guard)
        parents, records, error = [], [], None
        try:
            if p['phase'] == 'metadata':
                for task, selected in zip(p['tasks'], p['parents']):
                    row = transport(task, budget)
                    require(row['complete'], 'Metadata request held: '+str(row['error']))
                    meta = validate_metadata_headers(row['headers'])
                    parents.append(dict(selected=selected, status='CURRENT_GENERATION_CAPTURED',
                        header=row['header'], **meta))
            else:
                for parent in p['parents']:
                    reader = RangeFile(parent, budget, transport)
                    result = decode_pair(reader, parent['selected'])
                    result.update(generation=parent['generation'], etag=parent['etag'], object_bytes=parent['object_bytes'],
                                  native_ranges=reader.records)
                    records.append(result)
                    require(time.monotonic() < budget.deadline, 'Deadline reached during native decode')
        except Exception as exc:
            error = dict(type=type(exc).__name__, message=str(exc)[:400])
        finally:
            try:
                check_rss()
            except Exception as rss_error:
                if error is None:error=dict(type=type(rss_error).__name__,message=str(rss_error)[:400])
            receipt = dict(kind='nwm_native_metadata_receipt_v1' if p['phase']=='metadata' else 'nwm_native_pair_receipt_v1',
                status='HOLD' if error or cleanup_errors else 'METADATA_CAPTURED_SOURCE_HELD' if p['phase']=='metadata' else 'NATIVE_PAIRS_CAPTURED_SOURCE_HELD',
                plan=identity(plan_path), authority=identity(authority_path), selection=p['selection'],
                sources=p['sources'], environment=environment(), limits=p['limits'], costs=budget.costs,
                ledger=identity(root/'requests.jsonl') if (root/'requests.jsonl').exists() else None,
                parents=parents, records=records, error=error, finished_utc=now(),
                persistence_guard_errors=cleanup_errors,
                peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, **FLAGS)
            if receipt['ledger']:
                try:
                    replay_accounting(receipt)
                    receipt['accounting_status']='SETTLED_DURABLE_LEDGER_REPLAYED'
                except Exception as accounting_error:
                    interrupted=inspect_interrupted_ledger(root/'requests.jsonl',p['phase'])
                    receipt.update(status='HOLD',costs=interrupted['costs'],
                        accounting_status=interrupted['status'],
                        accounting_error=str(accounting_error)[:300])
            retained_before_close=r.measure(ROOT/'nwm')['logical_bytes']
            try:
                r.guard(65536,packet='nwm')
            except Exception as error_guard:
                receipt.update(status='HOLD',closeout_resource_error=str(error_guard)[:300])
            receipt.update(finished_utc=now(),
                cleanup_overrun_seconds=max(0,time.monotonic()-cleanup_deadline),
                finished_after_authority_expiry=datetime.now(timezone.utc)>=final_expiry,
                final_receipt_preservation_only=True)
            raw_receipt=encoded(receipt)
            require(len(raw_receipt)<=CLOSURE_BYTES,'Compact final NWM receipt exceeded')
            # A failed inherited closeout guard must not be called again by
            # save(). The already admitted local writer preserves a bounded
            # HOLD and its ledger, with no scientific request or new authority.
            def closure_guard(incoming=0):
                # Reserved diagnostic preservation is the sole operation allowed
                # after a slow full closeout crosses expiry. No source reads,
                # repeated resource guards, new requests or renewed clock.
                require(0<=incoming<=CLOSURE_BYTES and retained_before_close+incoming<=16*MIB,
                        'Pre-reserved bounded receipt cleanup allowance exceeded')
            put_raw(root,'receipt.json',raw_receipt,closure_guard)
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sp = sub.add_parser('selection-plan'); sp.add_argument('--output',type=Path,required=True)
    s = sub.add_parser('select'); s.add_argument('--output', type=Path, required=True)
    s.add_argument('--profile',type=Path,required=True)
    p = sub.add_parser('plan'); p.add_argument('--phase', choices=('metadata','native'), required=True)
    p.add_argument('--selection', type=Path, required=True); p.add_argument('--metadata', type=Path)
    p.add_argument('--output', type=Path, required=True)
    e = sub.add_parser('execute'); e.add_argument('--plan', type=Path, required=True); e.add_argument('--authority', type=Path, required=True)
    c = sub.add_parser('inspect-interrupted');c.add_argument('--ledger',type=Path,required=True)
    c.add_argument('--phase',choices=('metadata','native'),required=True)
    args = parser.parse_args()
    if args.command == 'selection-plan':
        result=selection_profile(); resources().save(args.output,result,packet='nwm')
    elif args.command == 'select':
        require(read(args.profile)==selection_profile(),'Exact source-bound offline selection profile required')
        with resources().packet_lock():
            resources().guard(256*1024,packet='nwm')
            result = select_records(); result['profile']=identity(args.profile)
            resources().save(args.output, result, packet='nwm')
    elif args.command == 'plan':
        result = make_plan(args.phase, args.selection, args.metadata); resources().save(args.output, result, packet='nwm')
    elif args.command=='execute':
        result = execute(args.plan, args.authority)
    else:
        result=inspect_interrupted_ledger(args.ledger,args.phase)
    print(json.dumps(dict(kind=result['kind'], status=result.get('status','PREPARED'),
                         counts=result.get('costs'), model_fits_started=0), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
