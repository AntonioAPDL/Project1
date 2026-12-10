#!/usr/bin/env python3
"""Two separately authorized NOAA HEAD requests; never retrieve an archive body.

The earlier four-GET discovery remains immutable ancestry. This packet only
costs the two advertised objects. Production editions, RouteLink contents and
historical publication remain unknown regardless of the returned headers.
"""
from __future__ import annotations
import argparse
import ast
from datetime import datetime, timezone
from email.parser import BytesHeaderParser
import fcntl
import hashlib
from html.parser import HTMLParser
import http.client
import io
import json
import os
from pathlib import Path
import re
import ssl
import time
from urllib.parse import urljoin, urlparse

RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE = RUNTIME/'overnight_input_preparation_20261210_r01'
OUTPUT = STAGE/'nwm_headers_r01'
PARENT = RUNTIME/'common_input_release_20261209_r01/source_qualification_20261210_r01/nwm_r01'
PARENT_SHA = '8f21e6931d095531f4276018c69370c8821019ad073bd1cb0c95b559819a397b'
WIRE = RUNTIME/'common_input_release_20261209_r01/source_correspondence_20261209_r01/gauge_sources.r01/expand_usgs_utc_coverage.py'
WIRE_SHA = '23bc31fc7b116392639e6f6b3d51f27c052f84998f6510d1d1b17320f10b1a39'
HOST = 'www.nohrsc.noaa.gov'
PREFIX = '/pub/staff/keicher/NWM_live/NWM_parameters/'
LIMITS = dict(attempts=2, body_wire_bytes=0, header_bytes=32768,
    response_header_bytes=16384, retained_bytes=131072, workers=1,
    seconds=120, timeout_seconds=30, closure_bytes=16384, ledger_bytes=8192)
FLAGS = dict(source_adopted=False, source_eligible=False, model_fits_started=0,
    fitting_authorized=False, article_changed=False, reference_results_modified=False,
    archive_downloaded=False, native_arrays_retrieved=False,
    source_edition_qualified=False, historical_publication_certified=False)
SELECTED = ('Content-Length','Content-Type','Content-Encoding','Transfer-Encoding',
    'Accept-Ranges','ETag','Last-Modified','Date','Location','Retry-After')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def aware(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(result.tzinfo is not None, 'Aware deadline required')
    return result.astimezone(timezone.utc)


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 1024**2,
            'Bound small regular source/evidence file required')
    raw = p.read_bytes()
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    require(identity(ref['path']) == ref, 'Bound source/evidence changed')
    return Path(ref['path'])


def read(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 1024**2,
            'Bound small JSON source/evidence file required')
    with p.open('rb') as stream:
        raw = stream.read(1024**2+1)
    require(len(raw) <= 1024**2, 'JSON source/evidence grew past finite limit')
    return json.loads(raw)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def retained(root):
    paths = list(Path(root).rglob('*'))
    require(not any(p.is_symlink() for p in paths), 'Packet symlink is not measured retention')
    return sum(p.stat().st_size for p in paths if p.is_file())


def write(root, name, raw, *, reserve=LIMITS['closure_bytes']):
    p = Path(root)/name
    require(p.parent == Path(root) and not p.exists(), 'Exclusive direct packet output required')
    require(retained(root)+len(raw)+reserve <= LIMITS['retained_bytes'], 'Own128KiB retention exceeded')
    with p.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(p)


def tasks():
    return [dict(name=name, method='HEAD', url='https://'+HOST+PREFIX+filename,
                 body_reservation=0, header_reservation=16384)
        for name, filename in [('unsuffixed','NWM_parameter_files.tar.gz'),
                               ('v21_labelled','NWM_parameter_files_v2.1.tar.gz')]]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            for key, value in attrs:
                if key == 'href' and isinstance(value, str):
                    require(len(value) <= 512 and len(self.links) < 128, 'Bounded catalogue links required')
                    self.links.append(value)


def parent():
    p = PARENT/'receipt.r01.json'
    require(identity(p)['sha256'] == PARENT_SHA, 'Exact closed four-request parent required')
    receipt = read(p)
    expected = dict(attempts=4, body=68190, header=1316,
        request_urls=[row['url'] for row in receipt['requests']],
        unsettled_request_conservatively_charged=False)
    require(receipt['costs'] == expected and len(receipt['requests']) == 4 and
        receipt['uncertain_body_bytes'] == 65536 and receipt['uncertain_header_bytes'] == 0,
        'Parent accounting differs')
    require(all(receipt.get(k) == v for k, v in FLAGS.items() if k in receipt), 'Parent preparation scope changed')
    checked(receipt['ledger'])
    for ref in receipt['sources']:
        checked(ref)
    catalogue = next(row for row in receipt['requests'] if row['name'] == 'catalogue')
    require(catalogue['method'] == 'GET' and catalogue['status'] == 200 and
            catalogue['native_response_complete'] is True, 'Closed native catalogue required')
    raw = checked(catalogue['body_evidence']).read_bytes()
    parser = Links()
    parser.feed(raw.decode('utf-8'))
    links = {urljoin(catalogue['url'], value) for value in parser.links}
    require({t['url'] for t in tasks()} <= links, 'HEAD selectors must be advertised by retained catalogue')
    return dict(receipt=identity(p), ledger=receipt['ledger'], catalogue=catalogue['body_evidence'],
        costs=expected, uncertain_body=65536, uncertain_header=0,
        scope='Closed discovery ancestry; a new two-HEAD allowance does not reset prior requests')


def sources():
    require(identity(WIRE)['sha256'] == WIRE_SHA, 'Qualified unbuffered wire source changed')
    return [identity(__file__), identity(WIRE)]


def plan(output_root=None):
    output = Path(OUTPUT if output_root is None else output_root)
    require(output.resolve() == OUTPUT.resolve(), 'Exact declared NWM header output required')
    return dict(kind='nwm_parameter_archive_headers_plan_v1', sources=sources(),
        parent=parent(), limits=LIMITS, tasks=tasks(), output=str(output.resolve()),
        shared_lock=str(STAGE/'packet.lock'), no_retry=True, no_redirect=True,
        no_GET_or_body_read=True, archive_layout='UNKNOWN_NOT_INSPECTED',
        applicability_pilots=[dict(version=v, origin=o, production_applicability='UNKNOWN')
            for v, o in [('2.0','2021-01-23'),('2.0','2021-04-08'),
                         ('2.1','2021-04-23'),('2.1','2022-12-25')]], **FLAGS)


def wire_reader():
    """Execute only the unchanged qualified class, in a private bounded namespace."""
    checked(sources()[1])
    tree = ast.parse(WIRE.read_bytes(), filename=str(WIRE))
    nodes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'WireReader']
    require(len(nodes) == 1, 'Unique qualified WireReader required')
    tree.body = nodes
    scope = dict(time=time, require=require, LIMITS=dict(response_header_bytes=16384,
        response_body_wire_bytes=0, timeout_seconds=30))
    exec(compile(tree, str(WIRE), 'exec'), scope)
    return scope['WireReader']


def parse_native_headers(raw):
    """Independently interpret only complete retained native HEAD headers."""
    require(0 < len(raw) <= 16384, 'Finite nonempty raw HEAD headers required')
    offset = 0
    while True:
        end = raw.find(b'\r\n\r\n', offset)
        require(end >= 0, 'Incomplete/unsupported native header delimiters')
        block = raw[offset:end+4]
        first, rest = block.split(b'\r\n', 1)
        match = re.fullmatch(rb'HTTP/1\.[01] ([1-5][0-9]{2})(?: [^\r\n]*)?', first)
        require(match is not None and b'\x00' not in rest, 'Invalid native status/header')
        status = int(match.group(1))
        message = BytesHeaderParser().parsebytes(rest)
        require(not message.defects, 'Malformed native header fields')
        headers = {}
        for key in SELECTED:
            values = message.get_all(key, [])
            require(len(values) <= 1 and all(len(v) <= 1024 for v in values), 'Duplicate/oversized selected header')
            headers[key] = values[0] if values else None
        offset = end+4
        if status == 100:
            require(offset < len(raw), 'Interim response lacks final headers')
            continue
        require(offset == len(raw) and status >= 200, 'Unexpected trailing/interim header bytes')
        return status, headers


def interpret(status, headers):
    length = headers['Content-Length']
    if length is not None:
        require(re.fullmatch(r'[0-9]+', length) is not None and int(length) <= 2**63-1,
                'Invalid object Content-Length metadata')
    available = status == 200 and not headers['Location'] and not headers['Retry-After']
    return dict(status='CURRENT_OBJECT_HEADERS_CAPTURED' if available else 'HOLD_ENDPOINT_OR_SERVICE',
        object_bytes_if_advertised=int(length) if length is not None else None,
        advertised_byte_ranges=(headers['Accept-Ranges'] or '').strip().lower() == 'bytes',
        byte_range_behavior_tested=False, archive_format='TAR_GZIP_FILENAME_ONLY',
        gzip_random_access_or_member_subset='NOT_ESTABLISHED', native_layout='UNKNOWN_NOT_INSPECTED',
        exact_numerical_edition='UNKNOWN', production_applicability='UNKNOWN',
        original_publication_by_study_cutoff='UNKNOWN',
        Last_Modified_is_current_object_metadata_not_original_publication=True,
        no_archive_body_read=True)


class Budget:
    def __init__(self, root, guard, deadline):
        self.root, self.guard, self.deadline = Path(root), guard, deadline
        self.costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
        self.urls = set()
        self.capture = None

    def event(self, event, **fields):
        raw = encoded(dict(event=event, **fields))
        p = self.root/'requests.jsonl'
        require(len(raw) <= 4096 and (p.stat().st_size if p.exists() else 0)+len(raw) <= 8192,
                'Finite durable HEAD ledger exceeded')
        require(retained(self.root)+len(raw)+LIMITS['closure_bytes'] <= LIMITS['retained_bytes'],
                'Retained ledger must preserve closing receipt')
        with p.open('ab') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())

    def before(self, task):
        require(task in tasks() and task['method'] == 'HEAD', 'Only two exact advertised HEAD selectors allowed')
        parts = urlparse(task['url'])
        require(parts.scheme == 'https' and parts.netloc == HOST and not parts.query and not parts.fragment,
                'Canonical NOAA HEAD URL required')
        require(task['url'] not in self.urls, 'Exact HEAD cannot be repeated')
        require(time.monotonic() < self.deadline and self.costs['attempts'] < 2 and
                self.costs['header']+16384 <= 32768, 'Finite HEAD allowance exhausted')
        self.guard(incoming=max(0, LIMITS['retained_bytes']-retained(self.root)))
        number = self.costs['attempts']+1
        self.event('request', request_id=number, **task)
        self.costs['attempts'] = number
        self.urls.add(task['url'])
        self.capture = None
        return parts, number


def request_once(task, budget, connection_factory=None):
    budget.capture = None
    parts, number = budget.before(task)
    charges = dict(deadline=budget.deadline, header=0, body=0, uncertain_header=0, uncertain_body=0)
    Reader = wire_reader()
    connection = response = capture = None
    header_complete = False
    result = dict(name=task['name'], method='HEAD', url=task['url'], request_id=number)
    try:
        class Capture:
            def __init__(self, stream):
                self.stream, self.raw = stream, bytearray()

            def _call(self, method, n):
                data = getattr(self.stream, method)(n)
                require(len(self.raw)+len(data) <= 16384, 'Native HEAD header capture overflow')
                self.raw.extend(data)
                return data

            def read(self, n=-1):
                return self._call('read', n)

            def readline(self, n=-1):
                return self._call('readline', n)

            def __getattr__(self, key):
                return getattr(self.stream, key)

        def response_class(sock, **kwargs):
            class RawSocket:
                def makefile(self, mode):
                    return sock.makefile(mode, buffering=0)
            obj = http.client.HTTPResponse(RawSocket(), **kwargs)
            original = obj.begin

            def begin():
                nonlocal capture
                capture = Capture(obj.fp)
                obj.fp = Reader(capture, charges, sock)
                return original()
            obj.begin = begin
            return obj

        connection = (connection_factory or http.client.HTTPSConnection)(HOST,
            timeout=min(30, max(.001, budget.deadline-time.monotonic())), context=ssl.create_default_context())
        connection.response_class = response_class
        require(time.monotonic() < budget.deadline, 'Deadline before HEAD TLS connection')
        if hasattr(connection, 'connect'):
            connection.connect()
        require(time.monotonic() < budget.deadline, 'Deadline immediately before HEAD send')
        connection.request('HEAD', parts.path, headers={'Accept-Encoding':'identity', 'Connection':'close',
            'User-Agent':'Project1-bounded-NWM-archive-HEAD/1.0'})
        response = connection.getresponse()
        status, headers = parse_native_headers(bytes(capture.raw))
        require(status == response.status, 'Independent native HEAD status differs')
        header_complete = True
        result.update(status=status, headers=headers, analysis=interpret(status, headers))
        # HEAD Content-Length describes a possible GET entity, never a permitted
        # body read. Do not call response.read(), even for errors or redirects.
        return result
    finally:
        try:
            if not header_complete:
                missing = max(0, 16384-charges['header'])
                charges['header'] += missing
                charges['uncertain_header'] += missing
            require(charges['body'] == charges['uncertain_body'] == 0, 'HEAD body was unexpectedly read')
            budget.costs['header'] += charges['header']
            budget.costs['uncertain_header'] += charges['uncertain_header']
            budget.capture = dict(header=bytes(capture.raw) if capture else b'',
                result=result, native_headers_complete=header_complete)
            budget.event('request_settled', request_id=number, url=task['url'],
                header_charged=charges['header'], uncertain_header=charges['uncertain_header'],
                cumulative_header=budget.costs['header'], body_charged=0,
                native_headers_complete=header_complete)
        finally:
            if response:
                response.close()
            if connection:
                connection.close()


def reconcile(path):
    p = Path(path)
    require(not p.exists() or (p.is_file() and not p.is_symlink() and p.stat().st_size <= 8192),
            'Durable HEAD ledger exceeds cap or is not a regular file')
    raw = p.read_bytes() if p.exists() else b''
    require(len(raw) <= 8192, 'Durable HEAD ledger exceeds cap')
    tail = bool(raw and not raw.endswith(b'\n'))
    lines = raw.splitlines()
    if tail:
        lines = lines[:-1]
    active = None
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    urls = []
    for line in lines:
        row = json.loads(line)
        if row['event'] == 'request':
            task = {key:row[key] for key in ('name','method','url','body_reservation','header_reservation')}
            require(active is None and task in tasks() and row['url'] not in urls and
                    row['request_id'] == costs['attempts']+1, 'Invalid/repeated HEAD reservation')
            active = row
            urls.append(row['url'])
            costs['attempts'] += 1
        elif row['event'] == 'request_settled':
            require(active is not None and row['request_id'] == active['request_id'] and
                    row['url'] == active['url'], 'Unbound HEAD settlement')
            h, u = row['header_charged'], row['uncertain_header']
            require(type(h) is int and type(u) is int and 0 <= u <= h <= 16384 and
                    row['body_charged'] == 0 and type(row['native_headers_complete']) is bool,
                    'Invalid HEAD exposure')
            require(row['native_headers_complete'] or h == 16384, 'Incomplete HEAD must retain full reservation')
            costs['header'] += h
            costs['uncertain_header'] += u
            require(costs['header'] == row['cumulative_header'], 'HEAD cumulative charge differs')
            active = None
        else:
            raise ValueError('Unexpected HEAD ledger event')
    if active:
        costs['header'] += 16384
        costs['uncertain_header'] += 16384
    require(costs['attempts'] <= 2 and costs['header'] <= 32768, 'HEAD cumulative allowance exceeded')
    return dict(costs=costs, request_urls=urls, unsettled=active is not None, incomplete_tail=tail)


def cumulative_costs(new, previous):
    return dict(attempts=previous['costs']['attempts']+new['attempts'],
        body=previous['costs']['body']+new['body'], header=previous['costs']['header']+new['header'],
        uncertain_body=previous['uncertain_body']+new['uncertain_body'],
        uncertain_header=previous['uncertain_header']+new['uncertain_header'])


def validate_authorization(a, plan_path):
    require(a.get('kind') == 'nwm_parameter_archive_headers_authorization_v1' and
        a.get('root_review_approved') is True and a.get('network_token') == 'root_serial_nwm_headers_r01' and
        a.get('plan') == identity(plan_path) and a.get('sources') == sources() and
        a.get('limits') == LIMITS and a.get('output') == str(OUTPUT) and
        a.get('external_timeout_seconds') == 120 and a.get('external_cleanup_seconds') == 15,
        'Explicit source-bound HEAD authority required')
    checked(a['resource_guard'])
    return aware(a['expires_utc'])


def execute(plan_path, authorization_path, guard, transport=request_once):
    """Root calls this only after admission; the guard owns shared obligations."""
    p, a = read(plan_path), read(authorization_path)
    require(p == plan(), 'Exact frozen two-HEAD plan required')
    expiry = validate_authorization(a, plan_path)
    require(datetime.now(timezone.utc) < expiry, 'HEAD authority expired')
    require(OUTPUT.is_dir() and OUTPUT.resolve() == OUTPUT, 'Exact prepared HEAD output root required')
    lock = (STAGE/'packet.lock').open('a+b')
    fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        require(not (OUTPUT/'network.used.json').exists() and not (OUTPUT/'requests.jsonl').exists(),
                'No HEAD packet restart or reuse')
        guard(incoming=max(0, LIMITS['retained_bytes']-retained(OUTPUT)))
        write(OUTPUT, 'network.used.json', encoded(dict(plan=identity(plan_path),
            authorization=identity(authorization_path), started_utc=now())))
        budget = Budget(OUTPUT, guard, time.monotonic()+min(120, (expiry-datetime.now(timezone.utc)).total_seconds()))
        rows, fatal = [], None
        for task in tasks():
            try:
                result = transport(task, budget)
            except Exception as error:
                fatal = dict(type=type(error).__name__, message=str(error)[:300])
                result = dict(budget.capture['result']) if budget.capture else dict(task, request_not_sent=True)
            capture = budget.capture
            if capture is not None:
                ref = write(OUTPUT, task['name']+'.headers.bin', capture['header'])
                result.update(native_header=ref, native_headers_complete=capture['native_headers_complete'])
            rows.append(result)
            if fatal:
                break
        accounting = reconcile(OUTPUT/'requests.jsonl')
        uncertain = accounting['unsettled'] or accounting['incomplete_tail']
        if not uncertain:
            require(accounting['costs'] == budget.costs, 'Durable and in-memory HEAD charges differ')
        status = ('HOLD' if fatal or uncertain else 'HEAD_PACKET_COMPLETE_SOURCE_QUALIFICATION_HELD')
        result = dict(kind='nwm_parameter_archive_headers_receipt_v1', status=status, error=fatal,
            plan=identity(plan_path), authorization=identity(authorization_path), sources=sources(),
            parent=p['parent'], limits=LIMITS, responses=rows,
            ledger=identity(OUTPUT/'requests.jsonl') if (OUTPUT/'requests.jsonl').exists() else None,
            accounting=accounting, new_phase_costs=accounting['costs'],
            cumulative_costs=cumulative_costs(accounting['costs'], p['parent']),
            applicability_pilots=p['applicability_pilots'], finished_utc=now(), **FLAGS)
        try:
            guard(incoming=LIMITS['closure_bytes'])
        except Exception as error:
            result.update(status='HOLD_RESOURCE_BOUNDARY', resource_error=str(error)[:200])
        raw = encoded(result)
        require(len(raw) <= LIMITS['closure_bytes'], 'HEAD receipt exceeds reserved closure')
        pending = write(OUTPUT, 'receipt.pending.json', raw, reserve=0)
        Path(pending['path']).rename(OUTPUT/'receipt.json')
        return result
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def replay(receipt_path):
    receipt = read(receipt_path)
    require(receipt['kind'] == 'nwm_parameter_archive_headers_receipt_v1', 'Wrong HEAD receipt')
    for key, value in FLAGS.items():
        require(receipt.get(key) == value, 'Unsupported acceptance or preparation scope')
    p = read(checked(receipt['plan']))
    require(p == plan() and receipt['parent'] == parent() and receipt['limits'] == LIMITS,
            'HEAD replay plan/parent changed')
    validate_authorization(read(checked(receipt['authorization'])), receipt['plan']['path'])
    require(receipt['sources'] == sources(), 'HEAD receipt sources differ')
    for ref in receipt['sources']:
        checked(ref)
    ledger = checked(receipt['ledger']) if receipt['ledger'] else Path(receipt_path).with_name('requests.jsonl')
    accounting = reconcile(ledger)
    require(accounting == receipt['accounting'] and accounting['costs'] == receipt['new_phase_costs'] and
        cumulative_costs(accounting['costs'], p['parent']) == receipt['cumulative_costs'], 'HEAD replay accounting differs')
    require(receipt['applicability_pilots'] == p['applicability_pilots'], 'Production applicability changed')
    for row in receipt['responses']:
        if 'native_header' not in row:
            continue
        raw = checked(row['native_header']).read_bytes()
        if 'analysis' in row:
            status, headers = parse_native_headers(raw)
            require(row['status'] == status and row['headers'] == headers and row['analysis'] == interpret(status, headers),
                    'HEAD interpretation differs from native headers')
    return dict(status='HEAD_EVIDENCE_REPLAY_PASS_SOURCE_QUALIFICATION_HELD', receipt=identity(receipt_path),
        new_phase_costs=accounting['costs'], cumulative_costs=receipt['cumulative_costs'],
        network_requests=0, production_applicability='UNKNOWN', **FLAGS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('plan')
    replay_parser = sub.add_parser('replay')
    replay_parser.add_argument('receipt', type=Path)
    args = parser.parse_args()
    print(json.dumps(plan() if args.command == 'plan' else replay(args.receipt), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
