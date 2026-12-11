#!/usr/bin/env python3
"""Strict cached GEFS pilot requalification and bounded remaining metadata.

Old failed records remain immutable. Cached pilot headers and index are
independently reconstructed without requests. Only the remaining eight parents
may perform metadata requests after a source-bound 512 MiB offline qualification.
"""
from __future__ import annotations
import argparse,base64,fcntl,gc,hashlib,importlib.util,json,os,re,resource,selectors,signal,subprocess,sys,tempfile,time
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime,timezone
from collections import Counter
from urllib.parse import urlparse

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'gefs_service_retry_20261211_r01'
CONTROL=ROOT/'monitor/required_metadata_role_r01'
PRIOR_CONTROL=ROOT/'monitor/required_metadata_r03'
OLD_CONTROL=BASE/'gefs_503_index_recovery_20261210_r01'
OLD_ROOT=OLD_CONTROL
META=BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
OLD_RECOVERY_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/required_weather_20261211/scripts/continue_required_gefs_metadata_recovery.py',bytes=59648,sha256='4c4d18b8029c21c82d4ce32b0e4c7e723e8c881f4b3971080652a454e06c8740')
REVIEW=datetime(2026,12,12,0,tzinfo=timezone.utc)
EXPIRY=datetime(2026,12,12,2,tzinfo=timezone.utc)
PHASES={'inventory':dict(parents=8,attempts=8,seconds=1800,outer_seconds=2100)}
MIB=1024**2
RESERVE=32768
STDERR_RETAIN=32768
STDERR_READ_CAP=128*1024
_MODULES={}
_OWNED_FAMILY=None
_TERMINATING=False
_OFFLINE_NETWORK_FORBIDDEN=False
FLAGS=dict(native_GRIB_GETs=0,source_adopted=False,input_release_promoted=False,fitting_authorized=False,model_fits_started=0,article_changed=False,reference_fits_modified=False,old_authorities_changed=False,old_allowances_reset=False,automatic_restarts=0)

def need(ok,message):
 if not ok:raise ValueError(message)

def read(path):
 before=identity(path);need(before['bytes']<=2*MIB,'Bounded JSON evidence required')
 def pairs(items):
  result={}
  for key,value in items:
   need(key not in result,'Duplicate JSON key');result[key]=value
  return result
 value=json.loads(Path(path).read_bytes(),object_pairs_hook=pairs,
  parse_constant=lambda value:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
 need(identity(path)==before,'JSON evidence changed during read')
 return value

def now():return datetime.now(timezone.utc)

class MetadataOuterBoundary(RuntimeError):pass
class MetadataChildFailure(ValueError):
 def __init__(self,message,detail):
  super().__init__(message);self.child_failure_diagnostic=detail

def terminate_owned_child(signum,frame):
 global _TERMINATING
 _TERMINATING=True
 raise MetadataOuterBoundary('Owned role-recovery child reached outer termination boundary')


def forbid_qualification_network():
 global _OFFLINE_NETWORK_FORBIDDEN
 def audit(event,args):
  if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr'):
   raise RuntimeError('Offline role qualification forbids network connection and DNS')
 sys.addaudithook(audit)
 _OFFLINE_NETWORK_FORBIDDEN=True

def identity(path):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve() and path.is_file() and not path.is_symlink(),
        'Canonical regular evidence required')
    before = path.stat(); digest = hashlib.sha256()
    with path.open('rb') as stream:
        for raw in iter(lambda: stream.read(65536), b''): digest.update(raw)
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed during hash')
    return dict(path=str(path), bytes=before.st_size, sha256=digest.hexdigest())

def checked(ref):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}
        and identity(ref['path']) == ref, 'Exact evidence binding changed')
    return Path(ref['path'])

def load(ref, name):
    checked(ref); key = (ref['path'], ref['sha256'])
    if key not in _MODULES:
        sys.path.insert(0, str(Path(ref['path']).parent))
        spec = importlib.util.spec_from_file_location(name, ref['path'])
        module = importlib.util.module_from_spec(spec); sys.modules[name] = module
        spec.loader.exec_module(module); _MODULES[key] = module
    return _MODULES[key]

def resources(p):
    helper = load(p['sources']['resources'], '_metadata_service_new_resources')
    need(helper.ROOT == ROOT and helper.METADATA_EXECUTION_QUALIFIED is False
        and helper.EXPIRES == EXPIRY.isoformat(), 'Exact index-only service resource helper required')
    return helper

def save(p, path, value, *, cleanup=False):
    need(Path(path).parent == CONTROL, 'Compact metadata controls confined to their new namespace')
    helper = resources(p)
    raw = (json.dumps(value, sort_keys=True, allow_nan=False)+'\n').encode()
    need(len(raw) <= 128*1024, 'Compact metadata control exceeded128KiB')
    if cleanup:
        return helper.cleanup_save(path, value, packet='monitor')
    return helper.save(path, value, packet='monitor')

def resource_guard(p, profile, manifest, consumer, incoming=0):
    """Fresh old non-free constraints plus new prospective service admission."""
    need(type(incoming) is int and incoming >= 0 and now() < REVIEW and now() < EXPIRY,
        'Nonnegative exposure and live metadata clock required')
    helper = resources(p)
    need(helper._TRANSACTION is not None, 'Owned brief packet transaction required')
    if _OWNED_FAMILY is None:
        report = helper.guard(0, packet='monitor')
    else:
        bridge = load(p['sources']['bridge'], '_required_metadata_owned_resources')
        report = bridge.guard_owned(helper, manifest, _OWNED_FAMILY, incoming=0, packet='monitor')
    base = read(checked(p['old_authority']))
    expected = sorted(set(base['additional_preparation_roots'] +
        [str(ROOT), str(OLD_ROOT), str(BASE/'terminal_reconciliation_20261210_r01')]))
    need(profile['additional_retention_roots'] == profile['additional_ancillary_roots'] == expected
        and profile['additional_summary_roots'] == [] and profile['runtime'] == manifest['runtime']
        and profile['output_root'] in p['output_roots'].values()
        and profile['maximum_output_bytes'] == 24*MIB, 'Exact metadata roots and cap required')
    candidate_paths = [*manifest['retention_roots'], *expected]
    ancillary_paths = [*consumer['ancillary_roots'], *[r for r in expected if r not in (str(ROOT), str(OLD_ROOT))]]
    for row in consumer.get('ancillary_stages', []):
        path = Path(row['path'])
        if path.exists(): ancillary_paths.extend(str(x) for x in path.iterdir() if x.name not in row['excluded_children'])
    for root in consumer.get('converter_log_runtimes', []):
        ancillary_paths.extend(str(x) for x in Path(root).glob('origin=*/converter.log'))
    summary_paths = [*consumer['summary_roots']]
    need(all(not (Path(r) == excluded or excluded in Path(r).parents or Path(r) in excluded.parents)
        for r in ancillary_paths for excluded in (ROOT, OLD_ROOT)), 'Separately capped recovery hidden in legacy ancillary root')
    device = Path(profile['runtime']).stat().st_dev
    for root in [*helper.dedup_roots(candidate_paths), *helper.dedup_roots(ancillary_paths),
            *helper.dedup_roots(summary_paths), Path(profile['output_root'])]:
        while not root.exists(): root = root.parent
        need(root.stat().st_dev == device, 'Metadata allocation crosses device')
    candidate = helper.combined_usage(candidate_paths); ancillary = helper.combined_usage(ancillary_paths)
    summaries = helper.combined_usage(summary_paths)
    need(candidate['logical_bytes'] + incoming <= helper.CANDIDATE_LIMIT, 'Candidate4GiB cap exceeded')
    need(ancillary['logical_bytes'] + incoming <= 64*MIB, 'Legacy ancillary64MiB cap exceeded')
    need(summaries['logical_bytes'] <= 16*MIB, 'Compact summary16MiB cap exceeded')
    need(helper.measure(profile['output_root'])['logical_bytes'] + incoming <= 24*MIB,
        'Metadata output24MiB cap exceeded')
    need(helper.measure(META)['logical_bytes'] + incoming <= 24*MIB, 'Cumulative metadata24MiB cap exceeded')
    logs = [(x, MIB) for x in Path(profile['runtime']).glob('windows/*/monitor/worker.log')]
    logs += [(x, 65536) for x in Path(profile['runtime']).glob('origin=*/converter.log')]
    logs += [(x, MIB) for x in Path(profile['output_root']).glob('*.log')]
    need(all(x.stat().st_size <= maximum for x, maximum in logs), 'Metadata bounded log exceeded')
    exposure = 0 if incoming == 0 else ((incoming+4095)//4096)*4096 + helper.DIRECTORY_ALLOWANCE
    free = helper.shutil.disk_usage(BASE).free
    need(free >= report['free_required'] + exposure, 'Prospective metadata free-space reserve does not fit')
    need(now() < REVIEW and now() < EXPIRY, 'Metadata clock reached during resource scan')
    return dict(status='ALLOW', candidate=candidate, ancillary=ancillary, summaries=summaries,
        free_bytes=free, free_required=report['free_required']+exposure,
        source_bound_metadata_permission='New metadata authority only; index resource helper remains HOLD')

@contextmanager
def owned_family(worker, manifest):
    """Retain the same original locks and expose exact open-file witnesses."""
    global _OWNED_FAMILY
    need(_OWNED_FAMILY is None, 'Metadata family ownership cannot nest or be replaced')
    family = Path(manifest['family_claim']['path']).parent.parent
    paths = (family/'.owner.lock',Path(manifest['runtime'])/'.worker.lock',worker.OLD_CAMPAIGN/'.campaign.lock')
    streams = []
    try:
        for path in paths:
            need(path.is_absolute() and path == path.resolve() and path.is_file() and not path.is_symlink(),
                'Exact existing canonical family lock required')
            fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            stream = os.fdopen(fd,'rb'); streams.append(stream)
            fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            old = os.fstat(fd); current = path.stat()
            need(old.st_nlink == 1 and (old.st_dev,old.st_ino) == (current.st_dev,current.st_ino),
                'Retained family lock inode changed')
        actual = process_identity(os.getpid())
        need(actual['exists'] and actual['alive'], 'Current metadata owner identity unavailable')
        _OWNED_FAMILY = dict(pid=os.getpid(),start_ticks=actual['start_ticks'],
            source=identity(Path(__file__).resolve()),fds={str(path):stream.fileno() for path,stream in zip(paths,streams)})
        yield _OWNED_FAMILY
    finally:
        _OWNED_FAMILY = None
        for stream in reversed(streams): stream.close()

@contextmanager
def ownership(worker, manifest, guard):
    path = META/'.owner.lock'
    need(path == path.resolve() and not path.is_symlink(), 'Canonical metadata lock required')
    if not path.exists(): guard(4096)
    fd = os.open(path, os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+b') as owner:
        st = os.fstat(owner.fileno()); current = path.stat()
        need((st.st_dev, st.st_ino) == (current.st_dev, current.st_ino) and st.st_nlink == 1,
            'Metadata owner lock changed or aliased')
        fcntl.flock(owner, fcntl.LOCK_EX|fcntl.LOCK_NB)
        with owned_family(worker, manifest): yield

def process_identity(pid):
    root = Path('/proc')/str(pid)
    try:
        row = (root/'stat').read_text().rsplit(')',1)[1].split()
        argv = [part.decode() for part in (root/'cmdline').read_bytes().rstrip(b'\0').split(b'\0') if part]
    except FileNotFoundError:
        return dict(pid=pid, exists=False, alive=False)
    return dict(pid=pid, exists=True, alive=row[0] not in ('Z','X'), start_ticks=int(row[19]), argv=argv)

def stop_owned(proc, record):
    """Only the exact new Popen child may receive TERM/KILL; old jobs are untouched."""
    if proc.poll() is not None: return
    need(record is not None, 'New child identity unavailable; independent review required')
    for sig, wait in ((signal.SIGTERM,30),(signal.SIGKILL,10)):
        if proc.poll() is not None: return
        actual = process_identity(proc.pid)
        need(actual['exists'] and actual['start_ticks'] == record['start_ticks']
            and actual['argv'] == record['command'] and str(Path(__file__).resolve()) in actual['argv']
            and record['source'] == identity(Path(__file__).resolve()),
            'New child PID/start/argv/source identity changed; no signal permitted')
        if not actual['alive']:
            proc.wait(timeout=1); return
        proc.send_signal(sig)
        try:
            proc.wait(timeout=wait); return
        except subprocess.TimeoutExpired:
            continue
    raise ValueError('Owned metadata child did not settle after bounded termination')

def drain_child(proc, record, deadline):
    """Bound stderr independently of both the child's output and its wall clock."""
    need(proc.stderr is not None, 'Bounded child stderr pipe required')
    fd = proc.stderr.fileno(); os.set_blocking(fd, False)
    retained = bytearray(); total = 0; stop_reason = None; eof = False
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(fd, selectors.EVENT_READ)
            while True:
                if time.monotonic() >= deadline:
                    stop_reason = 'outer_deadline'; stop_owned(proc, record)
                if stop_reason is not None: break
                exited = proc.poll() is not None
                events = selector.select(0 if exited else min(.25, max(0,deadline-time.monotonic())))
                if events:
                    try: raw = os.read(fd, min(16384, STDERR_READ_CAP-total))
                    except BlockingIOError: raw = None
                    if raw == b'':
                        eof = True; selector.unregister(fd)
                    elif raw is not None:
                        total += len(raw)
                        retained.extend(raw[:max(0,STDERR_RETAIN-len(retained))])
                        if total == STDERR_READ_CAP:
                            stop_reason = 'stderr_read_ceiling'; stop_owned(proc, record); break
                if exited and (eof or not events): break
        code = proc.wait(timeout=1)
    except BaseException:
        stop_owned(proc, record)
        if getattr(proc, 'stderr', None) is not None: proc.stderr.close()
        raise
    finally:
        proc.stderr.close()
    return code, dict(kind='gefs_required_metadata_bounded_child_diagnostic_v1',
        source=record['source'], authority=record['authority'], child=record,
        finished_utc=now().isoformat(), exit_code=code, stop_reason=stop_reason,
        stderr_retained_limit_bytes=STDERR_RETAIN, stderr_total_read_cap_bytes=STDERR_READ_CAP,
        stderr_observed_bytes=total, stderr_retained_bytes=len(retained),
        stderr_truncated=total>len(retained), stderr_base64=base64.b64encode(retained).decode('ascii'),
        stderr_retained_sha256=hashlib.sha256(retained).hexdigest(),
        stderr_excerpt=bytes(retained).decode('utf-8','replace')[:4096],
        no_diagnostic_HTTP_requests=True)

def invoke(authority_path, name, p, *, qualification_only=False):
    need(now().timestamp()+PHASES[name]['outer_seconds']+30 < REVIEW.timestamp(), 'Child cannot fit before review')
    flag = '--qualification-phase' if qualification_only else '--phase'
    slot = ('qualification.' if qualification_only else '')+name
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--authority', str(authority_path), flag, name]
    save(p, CONTROL/(slot+'.intent.json'), dict(kind='gefs_required_metadata_child_intent_v1',
        phase=name, qualification_only=qualification_only, source=p['source'], command=command, authority=identity(authority_path),
        created_utc=now().isoformat()))
    need(now().timestamp()+PHASES[name]['outer_seconds']+30 < REVIEW.timestamp(),
        'Child review runway elapsed during intent admission; no child launched')
    child_deadline = time.monotonic()+PHASES[name]['outer_seconds']
    proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, start_new_session=True)
    record = None
    try:
        actual = process_identity(proc.pid)
        need(actual['exists'] and actual['alive'] and actual['argv'] == command,
            'New child identity unavailable after spawn; independent review required')
        record = dict(kind='gefs_required_metadata_child_launch_v1', phase=name, pid=proc.pid,
            start_ticks=actual['start_ticks'], qualification_only=qualification_only, source=p['source'], command=command,
            authority=identity(authority_path), started_utc=now().isoformat())
        save(p, CONTROL/(slot+'.launch.json'), record)
    except BaseException:
        stop_owned(proc, record)
        if getattr(proc, 'stderr', None) is not None: proc.stderr.close()
        raise
    try:
        code, diagnostic = drain_child(proc, record, child_deadline)
    except subprocess.TimeoutExpired:
        stop_owned(proc, record)
        raise ValueError('Owned new metadata child exceeded finite outer window; no restart')
    failed = code != 0 or diagnostic['stop_reason'] is not None
    detail = dict(exit_code=code, stop_reason=diagnostic['stop_reason'],
        stderr_observed_bytes=diagnostic['stderr_observed_bytes'],
        stderr_retained_bytes=diagnostic['stderr_retained_bytes'],
        stderr_retained_sha256=diagnostic['stderr_retained_sha256'],
        stderr_prefix_base64=diagnostic['stderr_base64'][:4096],
        stderr_excerpt=diagnostic['stderr_excerpt'][:2048],
        launch=identity(CONTROL/(slot+'.launch.json')), diagnostic=None)
    if failed or diagnostic['stderr_observed_bytes']:
        try:
            target = CONTROL/(slot+'.diagnostic.json')
            save(p, target, diagnostic); detail['diagnostic'] = identity(target)
        except Exception as caught:
            detail['diagnostic_publication_error'] = dict(type=type(caught).__name__,message=str(caught)[:512])
            raise MetadataChildFailure('Metadata child diagnostic publication failed; original exit and stderr retained for reserved HOLD',detail) from caught
    if failed:
        raise MetadataChildFailure('Metadata child failed; preserve its immutable ledger, receipt and bounded stderr diagnostic',detail)
    return record


def legacy():
    return load(OLD_RECOVERY_REF,'_gefs_role_frozen_recovery')


def prior_plan():
    prior=legacy();a=read(PRIOR_CONTROL/'authority.json');p=read(checked(a['plan']))
    for ref in prior.collect_refs(p):checked(ref)
    need(a['source']==p['source']==OLD_RECOVERY_REF and a['runtime']==p['runtime']==str(PRIOR_CONTROL),
        'Exact frozen preceding source and authority required')
    prior.qualification(p,PRIOR_CONTROL/'authority.json')
    terminal=read(PRIOR_CONTROL/'receipt.json');detail=terminal.get('detail',terminal)
    need(detail['status']=='HOLD_INDEPENDENT_REVIEW' and detail['error_type']=='MetadataChildFailure',
        'Preceding failed pipeline must remain closed HOLD')
    need(not (PRIOR_CONTROL/'inventory.intent.json').exists() and not (PRIOR_CONTROL/'inventory.launch.json').exists(),
        'Preceding inventory must remain unlaunched')
    stopped=[]
    for name in ('coordinator.launch.json','qualification.pilot.launch.json','qualification.inventory.launch.json','pilot.launch.json'):
        row=read(PRIOR_CONTROL/name);actual=process_identity(row['pid'])
        need(row['source']==OLD_RECOVERY_REF and row['authority']==identity(PRIOR_CONTROL/'authority.json')
            and not(actual.get('alive') and actual.get('start_ticks')==row['start_ticks']),
            'Preceding source/PID/start/authority closure changed')
        stopped.append(dict(pid=row['pid'],start_ticks=row['start_ticks'],stopped=True))
    certificate=read(checked(p['closed_partial_certificate']))
    retire=load(certificate['retirement_source'],'_role_prior_retirement')
    need(not retire.process_matches(Path(OLD_RECOVERY_REF['path']),PRIOR_CONTROL/'authority.json'),
        'An original preceding source/authority process remains active')
    for row in p['predecessor']['stopped_processes']:
        actual=process_identity(row['pid'])
        need(not(actual.get('alive') and actual.get('start_ticks')==row['start_ticks']),
            'An earlier failed qualification owner reappeared')
    older_authority=next(ref for ref in p['predecessor']['controls'] if Path(ref['path']).name=='authority.json')
    need(not retire.process_matches(Path(p['predecessor']['source']['path']),Path(older_authority['path'])),
        'Earlier source/authority must remain stopped')
    return a,p,stopped


def role_module(p):return load(p['sources']['role_compatibility'],'_role_exact_index_compatibility')


def request_identities(path):
    result={}
    with Path(path).open('rb') as stream:
        for raw in stream:
            event=json.loads(raw)
            if event['event']!='metadata_request':continue
            need(event['request_id'] not in result,'Duplicate request identity')
            result[event['request_id']]=(event['method'],event['url'])
    return result


class CompatibleWorker:
    def __init__(self,worker,compatibility):self.worker,self.compatibility=worker,compatibility
    def __getattr__(self,name):return getattr(self.worker,name)
    def validate_ranges(self,selector,task,raw,parent):
        return self.compatibility.validate_ranges(self.worker,selector,task,raw,parent)


def cached_evidence(oldp,role_source):
    old=legacy();worker=load(oldp['sources']['worker'],'_role_frozen_worker')
    selector=load(oldp['sources']['selector'],'_role_frozen_selector')
    compatibility=load(identity(role_source),'_role_exact_index_compatibility')
    output=Path(oldp['output_roots']['pilot']);receipt_ref=identity(output/'receipt.json');r=read(checked(receipt_ref))
    need(r['source']==oldp['sources']['worker'] and r['adapter_source']==OLD_RECOVERY_REF
        and r['authority']==identity(PRIOR_CONTROL/'authority.json') and r['plan']==oldp['metadata_plan']
        and r['status']=='HOLD' and r['error']==dict(type='Hold',message='Index ensemble role differs from exact parent')
        and r['parent_results']=={} and r['native_download_authorized'] is False
        and all(type(r.get(k)) is type(v) and r.get(k)==v for k,v in worker.FLAGS.items()),
        'Exact prior role-format failure required')
    totals,queries,responses=old.audit_metadata_ledger(checked(r['ledger']))
    need(totals==dict(attempts=2,body=5209,header=796,uncertain_body=0,uncertain_header=0)
        and totals==dict(attempts=r['new_attempts'],body=r['body_bytes'],header=r['header_bytes'],
            uncertain_body=r['uncertain_body_bytes'],uncertain_header=r['uncertain_header_bytes'])
        and r['cumulative_metadata_attempts']==2 and r['cumulative_metadata_body_bytes']==5209
        and r['cumulative_metadata_header_bytes']==796,'Original closed pilot accounting differs')
    base=read(checked(oldp['old_authority']));tasks=read(checked(oldp['metadata_plan']))
    wanted=base['pilot_task_keys'];rows=[row for row in tasks['tasks'] if row['task']['source_key'] in wanted]
    need(len(rows)==len(wanted)==1 and rows[0]['parent'] is rows[0]['index_payload'] is None,
        'Exact uncached original pilot task required')
    row=rows[0];item=row['task'];url=item['url']
    need(queries==[('HEAD',url),('GET',url+'.idx')] and set(responses)=={'1','2'},
        'Only original exact HEAD and index GET may be reused')
    need(request_identities(checked(r['ledger']))=={'1':('HEAD',url),'2':('GET',url+'.idx')},
        'Original response identities must match their exact request methods and URLs')
    metadata=[]
    for request_id in ('1','2'):
        response=responses[request_id];headers=response['headers']
        need(response['status']==200 and headers['Location'] is None and headers['Retry-After'] is None
            and headers['Transfer-Encoding'] is None and headers['Content-Encoding'] in(None,'','identity')
            and isinstance(headers['Content-Length'],str) and re.fullmatch(r'[0-9]+',headers['Content-Length']),
            'Original successful unencoded object headers required')
        metadata.append(worker.archive_metadata(dict(object_size=int(headers['Content-Length']),
            etag=headers['ETag'],last_modified=headers['Last-Modified'])))
    parent,index_metadata=metadata
    index_path=output/'indexes'/(hashlib.sha256(url.encode()).hexdigest()+'.idx')
    need(list((output/'indexes').iterdir())==[index_path], 'Exact single retained pilot index required')
    index=identity(index_path);raw=checked(index).read_bytes()
    need(len(raw)==index_metadata['size']==totals['body']==5209,'Retained index and actual charged GET length differ')
    etag=responses['2']['headers']['ETag']
    need(re.fullmatch(r'"[0-9a-f]{32}"',etag) is not None
        and hashlib.md5(raw).hexdigest()==etag.strip('"'),
        'Observed original pilot object digest differs from retained index')
    ranges=compatibility.validate_ranges(worker,selector,item,raw,parent)
    selected=sum(part['end']-part['start']+1 for part in ranges)
    need(len(ranges)==2 and row['native_cache_bytes']<=selected,'Original scientific range selection incomplete')
    return dict(original_receipt=receipt_ref,original_ledger=r['ledger'],original_status='HOLD',
        parent=parent,index_payload=index,index_metadata=index_metadata,
        actual_responses=responses,actual_queries=[dict(method=method,url=value) for method,value in queries],
        totals=totals,task=item,ranges=ranges,native_cache_bytes=row['native_cache_bytes'],selected_native_bytes=selected,
        role_signature=compatibility.role_signature(item,raw),observed_index_etag_matches_md5=True,
        old_failure_unchanged=True,new_recovery_network_attempts=0)


def prepare(root_plan,role_source=None,*,allow_own_output=False):
    old=legacy();a,oldp,stopped=prior_plan()
    role_source=Path(__file__).with_name('gefs_index_role_compatibility.py') if role_source is None else Path(role_source)
    evidence=cached_evidence(oldp,role_source)
    old.terminal(oldp)  # Source/publication limitations and actual51 proof remain distinct.
    output=Path(oldp['output_roots']['inventory'])
    need(output==META/'run=required_weather_inventory_r02' and not output.is_symlink(),
        'Exact still-unspent shared inventory output required')
    if output.exists():
        need(allow_own_output and output.is_dir(),'Remaining inventory already exists before admission')
        launched=read(CONTROL/'inventory.launch.json')
        need(launched['source']==identity(Path(__file__).resolve())
            and launched['authority']==identity(CONTROL/'authority.json')
            and launched['qualification_only'] is False and launched['command'][-2:]==['--phase','inventory'],
            'Only the new exact remaining-inventory launch may create this shared output')
    previous=[identity(path) for path in sorted(PRIOR_CONTROL.iterdir())]
    previous.extend(identity(path) for path in sorted(Path(oldp['output_roots']['pilot']).rglob('*')) if path.is_file())
    sources=dict(oldp['sources'],previous_recovery=OLD_RECOVERY_REF,
        role_compatibility=identity(role_source),bridge=identity(Path(__file__).with_name('gefs_role_owned_resources.py').resolve()))
    return dict(oldp,kind='gefs_role_compatibility_recovery_plan_v1',source=identity(Path(__file__).resolve()),
        root_plan=identity(Path(root_plan).resolve()),runtime=str(CONTROL),sources=sources,
        preceding_plan=a['plan'],preceding_authority=identity(PRIOR_CONTROL/'authority.json'),
        preceding_closed_evidence=previous,preceding_stopped_processes=stopped,
        inherited_pilot=evidence,output_roots={'inventory':str(output)},phases=PHASES,
        maximum_new_owned_children=2,qualification_children=1,maximum_new_attempts=8,
        unchanged_original_residual_attempt_ceiling=16,planned_missing_queries=8,
        maximum_cumulative_metadata_attempts=18,inherited_metadata_attempts=2,
        cumulative_owned_children_ceiling=6,new_cached_pilot_network_attempts=0,
        child_address_space_bytes=512*MIB,parent_address_space_bytes=2*1024*MIB,
        minimum_review_runway_seconds=4320,all_old_sources_and_receipts_preserved=True,
        role_extension='Only exact audited ensemble-role text; original scientific ranges/raw bytes preserved',**FLAGS)


def make_authority(plan_path):
    return dict(kind='gefs_role_compatibility_recovery_authority_v1',root_review_approved=True,
        source=identity(Path(__file__).resolve()),plan=identity(plan_path),runtime=str(CONTROL),
        purpose='offline_cached_pilot_derivation_then_qualified_remaining_eight',python_executable=sys.executable,
        review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),**FLAGS)


def validate(authority_path,*,cleanup=False):
    a=read(authority_path)
    expected=dict(kind='gefs_role_compatibility_recovery_authority_v1',root_review_approved=True,
        source=identity(Path(__file__).resolve()),runtime=str(CONTROL),
        purpose='offline_cached_pilot_derivation_then_qualified_remaining_eight',python_executable=sys.executable,
        review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),**FLAGS)
    need(Path(authority_path)==CONTROL/'authority.json'
        and all(type(a.get(k)) is type(value) and a.get(k)==value for k,value in expected.items()),
        'Exact new role authority source, clock and scope required')
    p=read(checked(a['plan']))
    actual=prepare(checked(p['root_plan']),checked(p['sources']['role_compatibility']),allow_own_output=True)
    need(json.dumps(actual,sort_keys=True,allow_nan=False)==json.dumps(p,sort_keys=True,allow_nan=False),
        'New role plan or closed original evidence changed')
    for ref in p['sources'].values():checked(ref)
    if not cleanup:need(now()<REVIEW and now()<EXPIRY,'Finite role review or expiry reached')
    return a,p


def guard_factory(authority_path,p,profile,manifest,consumer,*,deadline=None):
    helper=resources(p)
    def guard(incoming=0):
        validate(authority_path)
        with helper.packet_lock():result=resource_guard(p,profile,manifest,consumer,incoming)
        if deadline is not None:need(time.monotonic()+30<deadline,'Role phase deadline reached during guard')
        return result
    return guard


def derive_cached_pilot(authority_path):
    a,p=validate(authority_path)
    need(not(CONTROL/'cached_pilot.receipt.json').exists(),'Cached pilot derivation is single-use')
    e=p['inherited_pilot'];worker=load(p['sources']['worker'],'_role_frozen_worker')
    value=dict(kind='rolling_gefs_parent_metadata_inventory',source_key=e['task']['source_key'],task=e['task'],
        parent=e['parent'],index_payload=e['index_payload'],ranges=e['ranges'],selected_native_bytes=e['selected_native_bytes'],
        native_cache_bytes=e['native_cache_bytes'],request_ledger_path=e['original_ledger']['path'],
        parent_retrieval=dict(kind='current_HEAD',request_id='1',response_headers=e['actual_responses']['1']['headers']),
        index_retrieval=dict(kind='current_index_GET',request_id='2',metadata=e['index_metadata'],response_headers=e['actual_responses']['2']['headers']),
        source_edition_basis='Current-or-retained-object-identity;historical-edition-eligibility-unqualified',
        producing_source=a['source'],role_compatibility=p['sources']['role_compatibility'],original_failed_receipt=e['original_receipt'],
        cache_derivation_new_http_attempts=0,**worker.FLAGS)
    save(p,CONTROL/'cached_pilot.parent.json',value);parent_ref=identity(CONTROL/'cached_pilot.parent.json')
    receipt=dict(kind='gefs_cached_pilot_requalification_receipt_v1',schema_version=1,status='phase_complete',error=None,
        producing_source=a['source'],role_compatibility=p['sources']['role_compatibility'],
        source=p['sources']['worker'],frozen_library_source=p['sources']['worker'],adapter_source=a['source'],
        source_role='Frozen library interface; the actual producer is producing_source',
        plan=p['metadata_plan'],authority=identity(authority_path),ledger=e['original_ledger'],
        new_attempts=2,original_ledger_attempts=2,reused_prior_attempts=2,new_recovery_network_attempts=0,
        new_attempts_meaning='Attempts in the unchanged original ledger; no new request was issued by this derivation',
        body_bytes=5209,header_bytes=796,uncertain_body_bytes=0,uncertain_header_bytes=0,
        cumulative_metadata_attempts=2,cumulative_metadata_body_bytes=5209,cumulative_metadata_header_bytes=796,
        parent_results={e['task']['source_key']:parent_ref},previous_complete_parents=0,registered_parents=960,
        original_status='HOLD',original_failed_receipt=e['original_receipt'],original_failed_adapter=OLD_RECOVERY_REF,
        finished_utc=now().isoformat(),native_download_authorized=False,**worker.FLAGS)
    save(p,CONTROL/'cached_pilot.receipt.json',receipt);ref=identity(CONTROL/'cached_pilot.receipt.json')
    assessment=worker.assess_pilot(ref,dict(source=p['sources']['worker'],plan=p['metadata_plan']))
    save(p,CONTROL/'cached_pilot.assessment.json',assessment)
    audit_cached_pilot(p,authority_path)
    return ref


def audit_cached_pilot(p,authority_path):
    e=p['inherited_pilot'];r=read(CONTROL/'cached_pilot.receipt.json');worker=load(p['sources']['worker'],'_role_frozen_worker')
    need(r['kind']=='gefs_cached_pilot_requalification_receipt_v1' and r['status']=='phase_complete'
        and r['original_status']=='HOLD' and r['original_failed_receipt']==e['original_receipt']
        and r['producing_source']==r['adapter_source']==p['source'] and r['frozen_library_source']==r['source']==p['sources']['worker']
        and r['authority']==identity(authority_path) and r['plan']==p['metadata_plan'] and r['ledger']==e['original_ledger']
        and r['new_attempts']==r['original_ledger_attempts']==r['reused_prior_attempts']==2
        and r['new_recovery_network_attempts']==0 and r['body_bytes']==5209 and r['header_bytes']==796
        and r['cumulative_metadata_attempts']==2 and r['cumulative_metadata_body_bytes']==5209
        and r['cumulative_metadata_header_bytes']==796
        and r['uncertain_body_bytes']==r['uncertain_header_bytes']==0
        and r['native_download_authorized'] is False
        and all(type(r.get(k)) is type(v) and r.get(k)==v for k,v in worker.FLAGS.items()),
        'Cached pilot derivative lineage or accounting changed')
    need(all(type(r[field]) is int for field in ('new_attempts','original_ledger_attempts','reused_prior_attempts',
        'new_recovery_network_attempts','body_bytes','header_bytes','uncertain_body_bytes','uncertain_header_bytes',
        'cumulative_metadata_attempts','cumulative_metadata_body_bytes','cumulative_metadata_header_bytes')),
        'Integer cached pilot ledger counters required')
    need(set(r['parent_results'])=={e['task']['source_key']},'Cached pilot exact parent changed')
    parent=read(checked(r['parent_results'][e['task']['source_key']]))
    need(parent['task']==e['task'] and parent['parent']==e['parent'] and parent['index_payload']==e['index_payload']
        and parent['ranges']==e['ranges'] and parent['selected_native_bytes']==e['selected_native_bytes']
        and parent['parent_retrieval']['response_headers']==e['actual_responses']['1']['headers']
        and parent['index_retrieval']['response_headers']==e['actual_responses']['2']['headers']
        and parent['parent_retrieval']['kind']=='current_HEAD' and parent['parent_retrieval']['request_id']=='1'
        and parent['index_retrieval']['kind']=='current_index_GET' and parent['index_retrieval']['request_id']=='2'
        and parent['request_ledger_path']==e['original_ledger']['path'] and parent['cache_derivation_new_http_attempts']==0,
        'Cached pilot reconstructed metadata/scientific evidence changed')
    need(parent['producing_source']==p['source'] and parent['role_compatibility']==p['sources']['role_compatibility']
        and parent['native_cache_bytes']==e['native_cache_bytes']<=parent['selected_native_bytes']
        and parent['selected_native_bytes']==sum(part['end']-part['start']+1 for part in parent['ranges'])
        and all(type(parent.get(k)) is type(v) and parent.get(k)==v for k,v in worker.FLAGS.items()),
        'Cached pilot parent flags, producer or native-size evidence changed')
    need(type(parent['cache_derivation_new_http_attempts']) is int,'Integer cache-derivation request count required')
    ref=identity(CONTROL/'cached_pilot.receipt.json');assessment=identity(CONTROL/'cached_pilot.assessment.json')
    need(read(checked(assessment))==worker.assess_pilot(ref,dict(source=p['sources']['worker'],plan=p['metadata_plan'])),
        'Cached pilot independent frozen assessment differs')
    return ref,assessment


def setup(p,authority_path):
    old=legacy();op=read(checked(p['preceding_plan']));ready=old.terminal(op)
    receipt,assessment=audit_cached_pilot(p,authority_path)
    prior=[dict(receipt=receipt,ledger=p['inherited_pilot']['original_ledger'])]
    worker,tasks,manifest,consumer,profile,child=old.setup(op,ready,'inventory',prior,assessment)
    return worker,tasks,manifest,consumer,profile,dict(child,maximum_new_attempts=8)


def remaining_domain(tasks,child):
    rows=[row for row in tasks['tasks'] if row['task']['source_key'] in child['task_keys']]
    need(len(rows)==len(set(child['task_keys']))==8,'Exact eight registered remaining parents required')
    domain=set()
    for row in rows:
        url=row['task']['url']
        if row['parent'] is None:domain.add(('HEAD',url))
        if row['index_payload'] is None:domain.add(('GET',url+'.idx'))
    need(len(domain)==8,'Exact eight missing parent/index queries required')
    return frozenset(domain)


def qualification(p,authority_path):
    ref=identity(CONTROL/'qualification.inventory.json');q=read(checked(ref))
    need(q['kind']=='gefs_role_recovery_offline_qualification_v1' and q['status']=='PASS_REAL_GUARDS_AND_ROLE_COMPATIBILITY'
        and q['source']==p['source'] and q['authority']==identity(authority_path)
        and q['plan']==identity(CONTROL/'plan.json') and q['role_compatibility']==p['sources']['role_compatibility']
        and q['network_requests']==0 and q['address_space_limit_bytes']==512*MIB
        and q['production_guard_executed'] is True and q['network_connect_audit_forbidden'] is True,
        'Exact new role/resource qualification required')
    need(type(q['network_requests']) is int and q['real_resource_guard_callback_executed'] is True
        and all(type(q.get(k)) is type(v) and q.get(k)==v for k,v in FLAGS.items()),
        'Typed qualification flags and actual resource callback required')
    return ref


def retained_regression(p,tasks,worker,selector):
    compatibility=role_module(p);results=[]
    for row in tasks['tasks']:
        if row['index_payload'] is None:continue
        raw=checked(row['index_payload']).read_bytes();signature=compatibility.role_signature(row['task'],raw)
        if row['parent'] is not None:
            ranges=compatibility.validate_ranges(worker,selector,row['task'],raw,row['parent'])
            need(ranges==selector.selected_ranges(row['task'],raw,row['parent']),
                'Role compatibility cannot change original scientific selection')
        results.append(dict(source_key=row['task']['source_key'],index=row['index_payload'],signature=signature,
            complete_ranges_checked=row['parent'] is not None))
    results.append(dict(source_key=p['inherited_pilot']['task']['source_key'],
        index=p['inherited_pilot']['index_payload'],signature=p['inherited_pilot']['role_signature'],
        complete_ranges_checked=True))
    return results


def qualify_phase(authority_path,name='inventory'):
    need(_OFFLINE_NETWORK_FORBIDDEN is True,'Offline qualification connection audit must be installed')
    a,p=validate(authority_path)
    need(name=='inventory' and not(CONTROL/'qualification.inventory.json').exists(),'Single-use inventory qualification required')
    started=time.monotonic();worker,tasks,manifest,consumer,profile,child=setup(p,authority_path)
    need(not Path(profile['output_root']).exists(),'Actual remaining inventory already spent')
    with ownership(worker,manifest,guard_factory(authority_path,p,profile,manifest,consumer)):
        old=legacy();historical=worker.ancestry_counts(child['historical_ledger_ancestry'])
        counts,spend,previous=worker.load_prior(META,child);historical.update(counts)
        need(spend['attempts']==2 and spend['body_bytes']==5209 and spend['header_bytes']==796
            and len(previous)==1,'Cached pilot spending must remain exactly inherited')
        domain=remaining_domain(tasks,child)
        historical,projection=old.project_ancestry(worker,historical,domain);del counts;gc.collect()
        need(all(historical[worker.exact(method,url)]<2 and worker.exact(method,url) not in spend['attempt_keys']
            for method,url in domain),'Remaining exact request exhausted or previously spent')
        compatibility=role_module(p);selector=load(p['sources']['selector'],'_role_frozen_selector')
        regressions=retained_regression(p,tasks,worker,selector)
        rows=[row for row in tasks['tasks'] if row['task']['source_key'] in child['task_keys']]
        deadline=time.monotonic()+1800;guard=guard_factory(authority_path,p,profile,manifest,consumer,deadline=deadline)
        class FixtureWorker(CompatibleWorker):
            def Budget(self,output,fixture_counts,fixture_spend,guard,maximum,end):
                return old.registered_budget(worker,domain,output,historical,spend,guard,8,end)
        adapter=load(p['sources']['legacy_adapter'],'_role_frozen_capture_adapter')
        with tempfile.TemporaryDirectory(prefix='gefs-role-realguard-fixture-',dir='/tmp') as tmp:
            trace=old.diagnosis.trace_phase(FixtureWorker(worker,compatibility),adapter,selector,rows,
                Path(tmp)/'inventory',old.diagnosis.phase_guards(p['sources']['legacy_adapter']),
                guard_callback=guard,maximum_seconds=1800)
        elapsed=time.monotonic()-started
        need(elapsed+30<2100,'Role qualification cannot fit its outer cleanup window')
    need(resource.getrlimit(resource.RLIMIT_AS)==(512*MIB,512*MIB),'Same512MiB qualification/production cap required')
    report=dict(kind='gefs_role_recovery_offline_qualification_v1',status='PASS_REAL_GUARDS_AND_ROLE_COMPATIBILITY',
        source=a['source'],authority=identity(authority_path),plan=a['plan'],role_compatibility=p['sources']['role_compatibility'],
        inherited_qualification=identity(PRIOR_CONTROL/'qualification.json'),
        inherited_actual_spend=dict(attempts=spend['attempts'],body_bytes=spend['body_bytes'],header_bytes=spend['header_bytes'],
            attempt_key_count=len(spend['attempt_keys'])),projection=projection,retained_real_data_regressions=regressions,
        trace=trace,total_seconds=elapsed,network_requests=0,address_space_limit_bytes=512*MIB,
        production_guard_executed=True,real_resource_guard_callback_executed=True,
        network_connect_audit_forbidden=True,
        timing_basis='Actual resource/FD guards and setup; local transport; network latency unmeasured',
        real_network_latency_measured=False,synthetic_values_are_scientific_evidence=False,
        private_fixture_artifacts_removed=True,process=process_identity(os.getpid()),**FLAGS)
    save(p,CONTROL/'qualification.inventory.json',report)
    return report


def phase(authority_path,name='inventory'):
    a,p=validate(authority_path);qualification(p,authority_path)
    need(name=='inventory' and now().timestamp()+2130<REVIEW.timestamp(),'Exact remaining phase must fit review')
    worker,tasks,manifest,consumer,profile,child=setup(p,authority_path);output=Path(child['output_root'])
    with ownership(worker,manifest,guard_factory(authority_path,p,profile,manifest,consumer)):
        need(not output.exists(),'Remaining inventory is single-use; no alias or request reset')
        old=legacy();historical=worker.ancestry_counts(child['historical_ledger_ancestry'])
        counts,spend,previous=worker.load_prior(META,child);historical.update(counts)
        need(spend['attempts']==2 and spend['body_bytes']==5209 and spend['header_bytes']==796
            and len(previous)==1,'Original cached pilot must remain charged exactly once')
        domain=remaining_domain(tasks,child)
        historical,projection=old.project_ancestry(worker,historical,domain);del counts;gc.collect()
        guard=guard_factory(authority_path,p,profile,manifest,consumer)
        guard(512*1024);output.mkdir();(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch(exist_ok=False)
        reserve=output/'cleanup.reserve'
        with reserve.open('xb') as stream:stream.write(bytes(RESERVE));stream.flush();os.fsync(stream.fileno())
        deadline=time.monotonic()+1800;guard=guard_factory(authority_path,p,profile,manifest,consumer,deadline=deadline)
        budget=old.registered_budget(worker,domain,output,historical,spend,guard,8,deadline)
        proxy=CompatibleWorker(worker,role_module(p));selector=load(p['sources']['selector'],'_role_frozen_selector')
        adapter=load(p['sources']['legacy_adapter'],'_role_frozen_capture_adapter')
        complete,status,error={},'phase_complete',None
        try:
            for row in tasks['tasks']:
                key=row['task']['source_key']
                if key not in child['task_keys']:continue
                need(key not in previous,'Previously spent pilot cannot be captured again')
                complete[key]=adapter.capture_parent(proxy,selector,row,output,budget,worker.request_once,guard)
                worker.progress(output,budget,status='running',completed_this_wave=len(complete),source_key=key)
        except Exception as caught:status,error='HOLD',dict(type=type(caught).__name__,message=str(caught)[:1024])
        receipt=dict(kind='rolling_gefs_metadata_inventory_receipt',schema_version=1,status=status,error=error,
            source=p['sources']['worker'],frozen_library_source=p['sources']['worker'],producing_source=a['source'],
            source_role='Frozen transport/accounting library; the actual producer is producing_source',
            adapter_source=a['source'],role_compatibility=p['sources']['role_compatibility'],plan=p['metadata_plan'],authority=identity(authority_path),
            ledger=worker.identity(budget.ledger),new_attempts=budget.new,body_bytes=budget.body,header_bytes=budget.header,
            uncertain_body_bytes=budget.uncertain_body,uncertain_header_bytes=budget.uncertain_header,
            cumulative_metadata_attempts=spend['attempts']+budget.new,cumulative_metadata_body_bytes=spend['body_bytes']+budget.body,
            cumulative_metadata_header_bytes=spend['header_bytes']+budget.header,inherited_pilot_attempts=2,
            historical_ancestry_projection=projection,parent_results=complete,previous_complete_parents=len(previous),registered_parents=960,
            native_download_authorized=False,finished_utc=now().isoformat(),**worker.FLAGS)
        try:
            if _TERMINATING:raise MetadataOuterBoundary('Publish reserved cleanup without slow guards')
            guard(512*1024);pending=output/'receipt.pending.json';worker.save(pending,receipt)
            guard(65536);pending.rename(output/'receipt.json')
        except Exception as caught:
            raw=(json.dumps(dict(receipt,status='HOLD_CLEANUP_RESOURCE',cleanup_error=str(caught)[:512]),sort_keys=True)+'\n').encode()
            need(len(raw)<=RESERVE and reserve.is_file(),'Preallocated remaining-phase cleanup unavailable')
            with reserve.open('wb') as stream:stream.truncate(0)
            with (output/'receipt.json').open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            raise
    return receipt


def audit_inventory(p,authority_path):
    old=legacy();path=Path(p['output_roots']['inventory'])/'receipt.json';ref=identity(path);r=read(checked(ref))
    worker=load(p['sources']['worker'],'_role_frozen_worker')
    need(r['source']==r['frozen_library_source']==p['sources']['worker'] and r['producing_source']==r['adapter_source']==p['source']
        and r['authority']==identity(authority_path) and r['role_compatibility']==p['sources']['role_compatibility']
        and r['plan']==p['metadata_plan'] and r['ledger']['path']==str(path.parent/'requests.jsonl')
        and r['native_download_authorized'] is False
        and all(type(r.get(k)) is type(v) and r.get(k)==v for k,v in worker.FLAGS.items()),
        'New remaining-inventory receipt lineage differs')
    totals,queries,responses=old.audit_metadata_ledger(checked(r['ledger']))
    requests=request_identities(checked(r['ledger']))
    need(all(type(r[field]) is int for field in ('new_attempts','body_bytes','header_bytes','uncertain_body_bytes',
        'uncertain_header_bytes','cumulative_metadata_attempts','cumulative_metadata_body_bytes','cumulative_metadata_header_bytes')),
        'Integer remaining-inventory ledger counters required')
    need(totals==dict(attempts=r['new_attempts'],body=r['body_bytes'],header=r['header_bytes'],
        uncertain_body=r['uncertain_body_bytes'],uncertain_header=r['uncertain_header_bytes'])
        and totals['uncertain_body']==totals['uncertain_header']==0 and totals['attempts']<=8
        and r['cumulative_metadata_attempts']==totals['attempts']+2<=18
        and r['cumulative_metadata_body_bytes']==totals['body']+5209
        and r['cumulative_metadata_header_bytes']==totals['header']+796
        and r['status']=='phase_complete' and r['error'] is None,'Remaining ledger accounting or phase status differs')
    worker,tasks,_,_,_,child=setup(p,authority_path)
    registered={row['task']['source_key']:row for row in tasks['tasks']}
    need(set(r['parent_results'])==set(child['task_keys']) and len(r['parent_results'])==8,'Exact eight remaining parents required')
    expected=set()
    for key in child['task_keys']:
        row=registered[key]
        if row['parent'] is None:expected.add(('HEAD',row['task']['url']))
        if row['index_payload'] is None:expected.add(('GET',row['task']['url']+'.idx'))
    need(set(queries)==expected and len(queries)==len(expected) and len(responses)==len(queries)
        and all(v['status']==200 for v in responses.values()),'Actual remaining requests differ from registered scope')
    selector=load(p['sources']['selector'],'_role_frozen_selector');compatibility=role_module(p)
    for key,parent_ref in r['parent_results'].items():
        value=read(checked(parent_ref));row=registered[key];raw=checked(value['index_payload']).read_bytes()
        need(value['source_key']==key and value['task']==row['task'] and value['request_ledger_path']==r['ledger']['path']
            and compatibility.validate_ranges(worker,selector,value['task'],raw,value['parent'])==value['ranges']
            and value['selected_native_bytes']==sum(part['end']-part['start']+1 for part in value['ranges'])
            and value['native_cache_bytes']==row['native_cache_bytes']<=value['selected_native_bytes']
            and all(type(value.get(k)) is type(v) and value.get(k)==v for k,v in worker.FLAGS.items()),
            'Independent original scientific range/role evidence differs')
        for field,original,method in [('parent_retrieval',row['parent'],'HEAD'),('index_retrieval',row['index_payload'],'GET')]:
            retrieval=value[field]
            if retrieval['kind'].startswith('retained_bound_'):
                need(original is not None and (value['parent'] if method=='HEAD' else value['index_payload'])==original,
                    'Retained parent/index provenance differs')
            else:
                headers=responses[retrieval['request_id']]['headers']
                need(requests[retrieval['request_id']]==(method,value['task']['url']+('.idx' if method=='GET' else ''))
                    and headers==retrieval['response_headers'] and int(headers['Content-Length'])==(value['parent']['size'] if method=='HEAD' else len(raw)),
                    'Actual response/header evidence differs')
                if method=='HEAD':need(headers['ETag']==value['parent']['etag'] and headers['Last-Modified']==value['parent']['last_modified'],
                    'Actual parent edition header differs')
    return dict(status='PASS',receipt=ref,ledger=r['ledger'],parents=8,new_attempts=totals['attempts'],totals=totals,
        inherited_attempts=2,cumulative_attempts=totals['attempts']+2)


def run(authority_path):
    a,p=validate(authority_path)
    need(not(CONTROL/'started.json').exists() and not(CONTROL/'receipt.json').exists(),'Role recovery is single-use')
    need(now().timestamp()+4320<REVIEW.timestamp(),'Both finite children and closeout need sufficient review runway')
    save(p,CONTROL/'started.json',dict(kind='gefs_role_recovery_started_v1',source=a['source'],authority=identity(authority_path),
        process=process_identity(os.getpid()),started_utc=now().isoformat(),**FLAGS))
    try:
        derived=derive_cached_pilot(authority_path)
        qlaunch=invoke(authority_path,'inventory',p,qualification_only=True)
        qref=qualification(p,authority_path);q=read(checked(qref))
        need(q['process']['pid']==qlaunch['pid'] and q['process']['start_ticks']==qlaunch['start_ticks']
            and q['process']['argv']==qlaunch['command'],'Exact qualified child process identity required')
        launch=invoke(authority_path,'inventory',p)
        audit=audit_inventory(p,authority_path)
        result=dict(kind='gefs_role_recovery_pipeline_receipt_v1',status='CACHED_PILOT_AND_REMAINING_SAMPLE_FINISHED',
            source=a['source'],authority=identity(authority_path),cached_pilot=derived,qualification=qref,
            qualification_launch=qlaunch,inventory_launch=launch,inventory_audit=audit,
            inherited_pilot_attempts=2,new_network_attempts=audit['new_attempts'],cumulative_metadata_attempts=audit['cumulative_attempts'],
            cached_pilot_new_network_attempts=0,total_verified_parents=9,registered_parents=960,
            full_historical_metadata_complete=False,global_individual_member_inventory_complete=False,finished_utc=now().isoformat(),**FLAGS)
        save(p,CONTROL/'receipt.json',result);return result
    except Exception as caught:
        result=dict(kind='gefs_role_recovery_pipeline_receipt_v1',status='HOLD_INDEPENDENT_REVIEW',source=a['source'],
            error_type=type(caught).__name__,error=str(caught)[:1500],child_failure_diagnostic=getattr(caught,'child_failure_diagnostic',None),
            child_diagnostics=[identity(path) for path in sorted(CONTROL.glob('*.diagnostic.json'))],finished_utc=now().isoformat(),**FLAGS)
        save(p,CONTROL/'receipt.json',result,cleanup=True);return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--authority',type=Path,required=True)
    modes=parser.add_mutually_exclusive_group();modes.add_argument('--phase',choices=PHASES)
    modes.add_argument('--qualification-phase',choices=PHASES)
    args=parser.parse_args(argv)
    if args.phase or args.qualification_phase:
        signal.signal(signal.SIGTERM,terminate_owned_child);resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
        if args.qualification_phase:forbid_qualification_network()
        value=qualify_phase(args.authority,args.qualification_phase) if args.qualification_phase else phase(args.authority,args.phase)
    else:
        need(resource.getrlimit(resource.RLIMIT_AS)==(2*1024*MIB,2*1024*MIB),'Exact2GiB role parent cap required')
        value=run(args.authority)
    print(json.dumps({'status':value['status']},sort_keys=True))
    return 0 if value['status'] in('PASS_REAL_GUARDS_AND_ROLE_COMPATIBILITY','phase_complete','CACHED_PILOT_AND_REMAINING_SAMPLE_FINISHED') else 2


if __name__=='__main__':raise SystemExit(main())
