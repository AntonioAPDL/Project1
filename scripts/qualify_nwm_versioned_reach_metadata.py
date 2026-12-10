#!/usr/bin/env python3
"""Four bounded NOAA metadata requests; no arrays, archives or source adoption.

Reuse the qualified unbuffered WireReader in a private module with smaller
per-request limits. A durable full reservation precedes each request; an
unsettled request remains charged at that reservation and cannot be restarted.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
from html.parser import HTMLParser
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import ssl
import sys
import time
from urllib.parse import urljoin, urlparse

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
COMMON = BASE/'common_input_release_20261209_r01'
STAGE = COMMON/'source_qualification_20261210_r01'
OUTPUT = STAGE/'nwm_r01'
WIRE = COMMON/'source_correspondence_20261209_r01/gauge_sources.r01/expand_usgs_utc_coverage.py'
WIRE_SHA = '23bc31fc7b116392639e6f6b3d51f27c052f84998f6510d1d1b17320f10b1a39'
AUDITOR = COMMON/'terminal_audit_source_r01.py'
AUDITOR_SHA = 'f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815'
HOST = 'www.nohrsc.noaa.gov'
PREFIX = '/pub/staff/keicher/NWM_live/NWM_parameters/'
LIMITS = dict(requests=4, body_bytes=256*1024, header_bytes=64*1024,
              retained_bytes=384*1024, workers=1, seconds=180, timeout_seconds=30)
TERMINAL_RESERVATION = 16*1024**2
FLAGS = dict(source_adopted=False, model_fits_started=0, fitting_authorized=False,
             article_changed=False, reference_results_modified=False,
             native_arrays_retrieved=False, archive_downloaded=False,
             historical_publication_certified=False, source_edition_qualified=False)


def require(ok, message):
    if not ok: raise ValueError(message)


def now(): return datetime.now(timezone.utc).isoformat()


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1024**2,
            'Only a small bound regular source/metadata file is permitted')
    raw = path.read_bytes()
    return dict(path=str(path.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    require(identity(ref['path']) == ref, 'Bound evidence/source changed')
    return Path(ref['path'])


def read(path): return json.loads(Path(path).read_bytes())


def encoded(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def retained(root): return sum(p.stat().st_size for p in Path(root).rglob('*') if p.is_file()) if Path(root).exists() else 0


def save(path, value):
    raw = encoded(value)
    require(len(raw) <= 48*1024, 'Finite metadata JSON limit exceeded')
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(path)


def tasks():
    # Narrower per-object caps leave room for qualified source/test snapshots.
    return [dict(name=name, method='GET', url='https://'+HOST+PREFIX+suffix,
                 body_cap=cap, header_cap=16384, expected_format=fmt)
            for name, suffix, cap, fmt in (
                ('catalogue', '', 65536, 'html'),
                ('readme', 'README.txt', 16384, 'text'),
                ('update', 'nwm_parameter_update.json', 16384, 'json'),
                ('older_catalogue', 'old/', 65536, 'html'))]


def sources():
    require(identity(WIRE)['sha256'] == WIRE_SHA, 'Qualified wire helper changed')
    return [identity(__file__), identity(WIRE)]


def load(path, name):
    path = Path(path)
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module; spec.loader.exec_module(module)
    return module


def make_plan():
    scope = identity(STAGE/'scope.r01.json')
    obj = read(scope['path'])
    require(obj['initial_packet_retention_bytes']['nwm'] == LIMITS['retained_bytes'] and
            obj['terminal_reservation_bytes'] == TERMINAL_RESERVATION and
            not obj['full_data_fitting_authorized'], 'Parent preparation scope changed')
    return dict(kind='nwm_versioned_metadata_discovery_plan_v1', schema_version=1,
        producer=identity(__file__), sources=sources(), parent_scope=scope,
        tasks=tasks(), limits=LIMITS, intended_output=str(OUTPUT),
        applicability_pilots=[dict(version=v, origin=o, production_applicability='UNKNOWN')
            for v,o in [('2.0','2021-01-23'),('2.0','2021-04-08'),
                        ('2.1','2021-04-23'),('2.1','2022-12-25')]],
        terminal_reservation_bytes=TERMINAL_RESERVATION,
        exact_requests_only=True, retries=0, automatic_link_following=False,
        dimension_layout_and_feature_ID_arrays='NOT_AUTHORIZED_IN_THIS_PACKET', **FLAGS)


def resource_guard(auth, incoming=0):
    """Actual frozen shared resource check, including the terminal allowance."""
    refs = auth['resources']
    require(refs['auditor'] == identity(AUDITOR) and refs['auditor']['sha256'] == AUDITOR_SHA,
            'Qualified shared resource auditor differs')
    original = read(checked(refs['terminal_authorization']))
    require(refs['terminal_authorization']['path'] == str(COMMON/'terminal_audit_authorization.r01.json'),
            'Exact existing terminal authority required')
    module = load(checked(refs['auditor']), '_nwm_frozen_resource_guard')
    # The exact inherited manifest is ~3.9 MB. Its established auditor owns
    # that source closure; the new 1 MB metadata-reader cap does not apply.
    manifest = module.read(module.checked(original['manifest']))
    consumer = module.read(module.checked(original['consumer_authorization']))
    profile = dict(original, output_root=str(OUTPUT), maximum_output_bytes=LIMITS['retained_bytes'],
        additional_retention_roots=[str(COMMON), str(BASE/'common_input_qualification_20261209_r01')],
        additional_ancillary_roots=[str(COMMON), str(BASE/'common_input_qualification_20261209_r01')],
        additional_summary_roots=[])
    return module.resource_report(profile, manifest, consumer,
                                  incoming=TERMINAL_RESERVATION+incoming)


def private_wire(task):
    # A separate namespace prevents changes to another collector's global limits.
    module = load(checked(sources()[1]), '_nwm_private_qualified_wire')
    module.LIMITS = dict(module.LIMITS, response_body_wire_bytes=task['body_cap'],
                         response_header_bytes=task['header_cap'], timeout_seconds=30)
    return module.WireReader


class HeaderCapture:
    def __init__(self, stream, cap):
        self.stream, self.cap, self.active, self.raw = stream, cap, True, bytearray()
    def _call(self, method, n):
        raw = getattr(self.stream, method)(n)
        if self.active:
            require(len(self.raw)+len(raw) <= self.cap, 'Native header capture exceeds cap')
            self.raw.extend(raw)
        return raw
    def read(self, n=-1): return self._call('read', n)
    def readline(self, n=-1): return self._call('readline', n)
    def __getattr__(self, key): return getattr(self.stream, key)


def validate_task(task, budget):
    require(task in budget['tasks'] and task in tasks(), 'Request outside exact fixed metadata plan')
    parsed = urlparse(task['url'])
    require(parsed.scheme == 'https' and parsed.netloc == HOST and
            parsed.path in {PREFIX, PREFIX+'README.txt', PREFIX+'nwm_parameter_update.json', PREFIX+'old/'} and
            not parsed.query and not parsed.fragment, 'Canonical metadata URL required')
    require(task['url'] not in budget['urls'], 'Exact metadata request cannot be retried')
    require(time.monotonic() < budget['deadline'] and budget['attempts'] < LIMITS['requests'] and
            budget['body']+task['body_cap'] <= LIMITS['body_bytes'] and
            budget['header']+task['header_cap'] <= LIMITS['header_bytes'], 'Finite metadata allowance exhausted')
    return parsed


def request_once(task, budget, connection_factory=None):
    parsed = validate_task(task, budget)
    budget['attempts'] += 1; budget['urls'].add(task['url'])
    budget['event']('request', request_id=budget['attempts'], method='GET', url=task['url'],
                    body_reservation=task['body_cap'], header_reservation=task['header_cap'])
    started_body, started_header = budget['body'], budget['header']
    response = connection = reader = capture = None
    clean = header_complete = False
    result = dict(url=task['url'], request_id=budget['attempts'])
    body = bytearray()
    try:
        WireReader = private_wire(task)
        def response_class(sock, **kwargs):
            class UnbufferedSocket:
                def makefile(self, mode): return sock.makefile(mode, buffering=0)
            obj = http.client.HTTPResponse(UnbufferedSocket(), **kwargs)
            original = obj.begin
            def begin():
                nonlocal reader, capture, header_complete
                capture = HeaderCapture(obj.fp, task['header_cap'])
                reader = WireReader(capture, budget, sock); obj.fp = reader
                try:
                    value = original(); header_complete = True; return value
                finally:
                    reader.header = False; capture.active = False
            obj.begin = begin
            return obj
        timeout = min(30, max(.001, budget['deadline']-time.monotonic()))
        connection = (connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=timeout, context=ssl.create_default_context())
        connection.response_class = response_class
        require(time.monotonic() < budget['deadline'], 'Finite metadata request wall-time reached')
        connection.request('GET', parsed.path, headers={'Accept-Encoding':'identity',
            'Accept':'text/html,text/plain,application/json', 'Connection':'close',
            'User-Agent':'Project1-finite-NWM-metadata/1.0'})
        response = connection.getresponse()
        result.update(status=response.status, response_header_summary={key:response.headers.get(key)[:512]
            for key in ('Content-Type','Content-Length','ETag','Last-Modified','Location','Retry-After')
            if response.headers.get(key) is not None})
        # Normal service responses are recorded and held; other fixed independent
        # requests may proceed. Never follow or retry the location.
        if response.status != 200 or response.headers.get('Location') or response.headers.get('Retry-After'):
            result.update(capture_status='HOLD_HTTP_STATUS_OR_SERVICE_HEADER')
            return result
        for key in ('Content-Length','Transfer-Encoding','Content-Encoding','Content-Type','Location','Retry-After'):
            require(len(response.headers.get_all(key, [])) <= 1, 'Ambiguous response framing/header')
        require(response.headers.get('Content-Encoding') in (None,'','identity'), 'Compressed metadata body refused')
        transfer, length = response.headers.get('Transfer-Encoding'), response.headers.get('Content-Length')
        require(transfer in (None,'chunked') and not (transfer and length), 'Ambiguous/unsupported response framing')
        if length is not None:
            require(re.fullmatch(r'[0-9]+', length) and int(length) <= task['body_cap'], 'Metadata Content-Length exceeds bound or is invalid')
        media = (response.headers.get('Content-Type') or '').split(';')[0].lower().strip()
        allowed = {'html': {'text/html','text/plain'}, 'text': {'text/plain'},
                   'json': {'application/json','text/plain'}}[task['expected_format']]
        require(media in allowed, 'Unexpected metadata content type; native/container fallback forbidden')
        while True:
            require(time.monotonic() < budget['deadline'], 'Finite metadata body wall-time reached')
            chunk = response.read(8192)
            if not chunk: break
            body.extend(chunk)
        require(length is None or len(body) == int(length), 'Truncated metadata response')
        clean = True
        result.update(capture_status='METADATA_BODY_CAPTURED', media_type=media)
        return result
    finally:
        if not clean:
            delta = max(0, task['body_cap']-(budget['body']-started_body))
            budget['body'] += delta; budget['uncertain_body'] += delta
        if not header_complete:
            delta = max(0, task['header_cap']-(budget['header']-started_header))
            budget['header'] += delta; budget['uncertain_header'] += delta
        budget['last_capture'] = dict(header=bytes(capture.raw) if capture else b'', body=bytes(body),
                                      result=dict(result), complete=clean)
        budget['event']('request_settled', request_id=budget['attempts'], url=task['url'],
            body_charged=budget['body']-started_body, header_charged=budget['header']-started_header,
            cumulative_body=budget['body'], cumulative_header=budget['header'],
            uncertain_body=budget['uncertain_body'], uncertain_header=budget['uncertain_header'],
            complete=clean, status=result.get('status'))
        if response: response.close()
        if connection: connection.close()


class Links(HTMLParser):
    def __init__(self): super().__init__(); self.links=[]
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            for key, value in attrs:
                if key == 'href' and isinstance(value,str) and len(value) <= 512:
                    self.links.append(value)
                    require(len(self.links) <= 128, 'Catalogue link count exceeds metadata scope')


def analyze(task, body):
    require(len(body) <= task['body_cap'], 'Retained metadata exceeds bound')
    require(not body.startswith((b'\x1f\x8b', b'CDF', b'\x89HDF', b'PK\x03\x04')), 'Native/archive container is not metadata')
    text = body.decode('utf-8')
    result = dict(expected_format=task['expected_format'], production_applicability='UNKNOWN',
        exact_numerical_edition='UNKNOWN', original_publication_by_study_cutoff='UNKNOWN',
        native_dimensions_or_chunk_layout='NOT_INSPECTED', arrays_retrieved=False)
    result['version_mentions'] = sorted(set(re.findall(r'\bv?(?:1\.2|2\.0|2\.1(?:\.[0-9]+)?|3\.0)\b', text, re.I)))[:16]
    result['development_marker_present'] = bool(re.search(r'\b(alpha|beta|development|test)\b', text, re.I))
    if task['expected_format'] == 'html':
        require(bool(re.search(r'<(?:html|a|!doctype)\b', text, re.I)), 'Expected HTML catalogue structure absent')
        parser = Links(); parser.feed(text)
        candidates=[]
        for href in parser.links:
            url = urljoin(task['url'], href); parsed=urlparse(url)
            if parsed.scheme == 'https' and parsed.netloc == HOST and parsed.path.startswith(PREFIX) and not parsed.query and not parsed.fragment:
                if any(parsed.path.lower().endswith(x) for x in ('.tar.gz','.nc','.nc.gz','.zip')) or parsed.path.endswith('/old/'):
                    require(len(url) <= 256, 'Candidate URL exceeds compact evidence limit')
                    candidates.append(dict(url=url, format_advertised=('tar_gzip' if url.endswith('.tar.gz') else
                        'netcdf_gzip' if url.endswith('.nc.gz') else 'netcdf' if url.endswith('.nc') else
                        'zip' if url.endswith('.zip') else 'catalogue'), production_applicability='UNKNOWN', requested=False))
        unique = {row['url']:row for row in candidates}
        require(len(unique) <= 24, 'Too many candidate objects; bounded follow-up needed')
        result['candidate_locations'] = [unique[k] for k in sorted(unique)]
    elif task['expected_format'] == 'json':
        data = json.loads(text); require(isinstance(data,dict), 'Update metadata must be a JSON object')
        require(len(data) <= 32, 'Update object exceeds finite metadata scope')
        result['top_level_keys'] = sorted(data)
        # Body is retained verbatim; do not infer deployment from a current update.
        result['update_metadata_is_current_not_historical_release_evidence'] = True
    else:
        require('\x00' not in text and bool(text.strip()), 'Expected nonempty text metadata')
        result['readme_mentions_v20_start_20190619'] = bool(re.search(r'Applies to NWM v2\.0, starting 2019-06-19', text))
        result['readme_warns_version_contents_differ'] = 'file contents may differ between versions' in text
        result['RouteLink_gauge_mapping_advertised'] = 'RouteLink_NHDPLUS.nc.gz' in text and 'USGS' in text
        result['readme_does_not_bind_current_archive_numerical_edition'] = True
    return result


def reconcile_ledger(path):
    """Charge an interrupted open request at its full durable reservation."""
    raw = Path(path).read_bytes()
    require(not raw or raw.endswith(b'\n'), 'Incomplete durable ledger; manual review required')
    active=None; costs=dict(attempts=0,body=0,header=0); urls=[]
    for line in raw.splitlines():
        row=json.loads(line)
        if row['event']=='request':
            require(active is None and row['url'] not in urls, 'Repeated/unsettled request in ledger')
            require(row['method']=='GET' and row['url'] in {t['url'] for t in tasks()}, 'Unexpected metadata request')
            task=next(t for t in tasks()if t['url']==row['url'])
            require((row['body_reservation'],row['header_reservation'])==(task['body_cap'],task['header_cap']), 'Reservation differs')
            active=row;urls.append(row['url']);costs['attempts']+=1
        elif row['event']=='request_settled':
            require(active is not None and row['url']==active['url'] and row['request_id']==active['request_id'], 'Unbound settlement')
            for part in ('body','header'):
                value=row[part+'_charged'];require(type(value)is int and 0<=value<=active[part+'_reservation'], 'Invalid settled exposure')
                costs[part]+=value
                require(costs[part]==row['cumulative_'+part], 'Cumulative exposure differs')
            active=None
        else: raise ValueError('Unknown metadata ledger event')
    if active:
        costs['body']+=active['body_reservation'];costs['header']+=active['header_reservation']
    return dict(**costs, unsettled_request_conservatively_charged=active is not None, request_urls=urls)


def execute(plan_path, authorization_path, guard=None, transport=request_once):
    plan, auth = read(plan_path), read(authorization_path)
    require(plan == make_plan(), 'Exact current fixed-source plan required')
    require(auth.get('kind') == 'nwm_versioned_metadata_discovery_authorization_v1' and
        auth.get('root_review_approved') is True and auth.get('network_token') and
        auth.get('plan') == identity(plan_path) and auth.get('sources') == sources() and
        auth.get('limits') == LIMITS and auth.get('output') == str(OUTPUT), 'Exact root network authorization required')
    require(auth.get('external_timeout_seconds')==180 and auth.get('external_cleanup_seconds')==15,
            'External hard deadline and cleanup supervision required')
    expires=datetime.fromisoformat(auth['expires_utc'].replace('Z','+00:00'))
    require(expires.tzinfo is not None and datetime.now(timezone.utc)<expires, 'Authorization expired')
    require(STAGE.resolve()==STAGE and OUTPUT.resolve()==OUTPUT, 'No runtime aliases permitted')
    OUTPUT.mkdir(exist_ok=True)
    lock=(STAGE/'packet.lock').open('a+b')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    guard = guard or (lambda incoming=0: resource_guard(auth,incoming))
    def checkpoint():
        used=retained(OUTPUT);require(used<=LIMITS['retained_bytes'], 'Own retained384KiB exceeded')
        return guard(incoming=LIMITS['retained_bytes']-used)
    try:
        require(not(OUTPUT/'network.used.json').exists() and not(OUTPUT/'capture').exists(), 'No automatic packet restart or alias')
        checkpoint()
        save(OUTPUT/'network.used.json',dict(plan=identity(plan_path),authorization=identity(authorization_path),started_utc=now()))
        capture=OUTPUT/'capture';capture.mkdir()
        ledger=capture/'requests.jsonl';ledger.touch(exist_ok=False)
        def event(kind,**fields):
            # Per-read accounting stays in memory. Start reservations are durable
            # and conservatively settle any process killed before finalization.
            if kind=='wire_charge': return
            raw=(json.dumps(dict(event=kind,at_utc=now(),**fields),sort_keys=True)+'\n').encode()
            require(len(raw)<=2048 and retained(OUTPUT)+len(raw)<=LIMITS['retained_bytes'], 'Finite durable ledger bound exceeded')
            with ledger.open('ab')as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        budget=dict(tasks=plan['tasks'],urls=set(),attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0,event=event,
            deadline=time.monotonic()+min(180,(expires-datetime.now(timezone.utc)).total_seconds()))
        rows=[];fatal=None
        for task in plan['tasks']:
            row=dict(task)
            try:
                checkpoint();result=transport(task,budget);row.update(result)
            except Exception as error:
                fatal=dict(type=type(error).__name__,message=str(error)[:256])
                row.update(capture_status='HOLD_FATAL_BOUNDARY',error=fatal)
            captured=budget.get('last_capture')
            if captured and captured['result'].get('url')==task['url']:
                try:
                    for part in ('header','body'):
                        p=capture/(task['name']+'.'+part+'.bin')
                        require(retained(OUTPUT)+len(captured[part])+16384<=LIMITS['retained_bytes'], 'Captured response leaves no final receipt reserve')
                        with p.open('xb')as stream:stream.write(captured[part]);stream.flush();os.fsync(stream.fileno())
                        row[part+'_evidence']=identity(p)
                    row['native_response_complete']=captured['complete']
                    if row.get('capture_status')=='METADATA_BODY_CAPTURED':
                        try:row['analysis']=analyze(task,captured['body'])
                        except (ValueError,UnicodeError)as error:row.update(analysis_status='HOLD_METADATA_INTERPRETATION',analysis_error=str(error)[:256])
                except Exception as error:
                    fatal=dict(type=type(error).__name__,message=str(error)[:256])
                    row.update(capture_status='HOLD_FATAL_BOUNDARY',error=fatal)
            rows.append(row)
            if fatal is not None:break
        costs=reconcile_ledger(ledger)
        require(costs['attempts']==budget['attempts'] and costs['body']==budget['body'] and costs['header']==budget['header'], 'Durable costs differ from transport')
        result=dict(kind='nwm_versioned_metadata_discovery_receipt_v1',plan=identity(plan_path),authorization=identity(authorization_path),
            sources=sources(),limits=LIMITS,finished_utc=now(),status='METADATA_DISCOVERY_COMPLETE_SOURCE_ELIGIBILITY_HELD' if fatal is None else 'HOLD_FATAL_BOUNDARY',
            requests=rows,costs=costs,uncertain_body_bytes=budget['uncertain_body'],uncertain_header_bytes=budget['uncertain_header'],
            ledger=identity(ledger),fatal=fatal,applicability_pilots=plan['applicability_pilots'],
            native_container_dimensions_indices_chunks='UNKNOWN_NOT_RETRIEVED',
            next_decision='Qualify exact production edition and a separate finite standalone RouteLink/subset packet; no linked object is authorized here.',**FLAGS)
        try:checkpoint()
        except Exception as error:result.update(status='HOLD_RESOURCE_BOUNDARY',resource_error=str(error)[:256])
        save(OUTPUT/'receipt.r01.json',result)
        return result
    finally:
        fcntl.flock(lock,fcntl.LOCK_UN);lock.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-plan',type=Path,required=True)
    args=parser.parse_args();save(args.write_plan,make_plan());print(json.dumps(identity(args.write_plan),sort_keys=True))


if __name__=='__main__': main()
