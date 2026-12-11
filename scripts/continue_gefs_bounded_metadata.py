#!/usr/bin/env python3
"""Finite two-step GEFS metadata continuation; historical requests stay charged.

Qualification cannot connect to any network. Production requires a separate
source-bound grant and audits its first mixed twelve parents before continuing.
"""
from __future__ import annotations
import argparse,base64,fcntl,gc,hashlib,importlib.util,json,math,os,re,resource,selectors,signal,subprocess,sys,tempfile,time
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime,timezone
from collections import Counter
BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'gefs_service_retry_20261211_r01'
CONTROL=ROOT/'monitor/bounded_metadata_r02'
PRECEDING_CONTROL=ROOT/'monitor/bounded_metadata_r01'
REMAINING_MANIFEST_SOURCE_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_continuation_20261211/scripts/prepare_gefs_remaining_manifest.py',bytes=22803,sha256='4fd4396928ff01a92f34b5cd37855ba077b88eb6bfe4789a8bad3470ce947e53')
RESOURCE_MANIFEST_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01/future_mean/manifest.json',bytes=3941765,sha256='b278dfffadf380a57ec3908c6f6084aa292caabe11066e3d43f58fe020d21580')
PRECEDING_SOURCE_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_continuation_20261211/scripts/continue_gefs_bounded_metadata.py',bytes=49375,sha256='1900719e2cb4ad59995c7598f355f1f188645114204c93101064e7c4d2050420')
_PRECEDING_CACHE=None
META=BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
OUTPUT=META/'run=bounded_continuation_r01'
REVIEW=datetime(2026,12,12,1,30,tzinfo=timezone.utc)
EXPIRY=datetime(2026,12,12,2,tzinfo=timezone.utc)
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

def _read_exact_bounded_json(ref,maximum):
    """Role-specific exact identity, bounded parse and unchanged duplicate rules."""
    need(type(ref.get('bytes')) is int and 0<ref['bytes']<=maximum,'Role-specific JSON evidence exceeds finite bound')
    path=checked(ref)
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'Duplicate JSON key');result[key]=value
        return result
    with path.open('rb') as stream:raw=stream.read(maximum+1)
    need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],
        'Exact bounded role-specific bytes changed before parse')
    value=json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda value:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
    need(path.stat().st_size==ref['bytes'] and identity(path)==ref,'Role-specific JSON evidence changed during read')
    return value


def read_resource_manifest(ref):
    """Only this historically bound3,941,765-byte manifest gets a4MiB reader."""
    need(ref==RESOURCE_MANIFEST_REF,'Exact historical resource manifest identity required')
    value=_read_exact_bounded_json(ref,4*MIB)
    need(value.get('kind')=='gefs_future_mean_continuation_campaign' and value.get('schema_version')==2
        and value.get('runtime')==str(BASE/'gefs_service_recovery_20261209_r01/future_mean'),
        'Exact historical resource manifest role required')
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

def resources(p):
    helper=load(p['sources']['resources'],'_bounded_metadata_original_resources')
    need(helper.ROOT==ROOT and helper.METADATA_EXECUTION_QUALIFIED is False
        and helper.EXPIRES==EXPIRY.isoformat(),'Original resource source/expiry required')
    return helper


def save(p,path,value,*,cleanup=False):
    need(Path(path).parent==CONTROL,'New compact controls confined to exact namespace')
    raw=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=128*1024,'Compact control exceeds128KiB')
    helper=resources(p)
    return helper.cleanup_save(path,value,packet='monitor') if cleanup else helper.save(path,value,packet='monitor')


def save_owned(p,path,value,session,authority_path,*,deadline=None):
    """Publish compact owned-phase control without a free-owner audit."""
    need(Path(path).parent==CONTROL and _OWNED_FAMILY is not None,'Exact owned compact control required')
    raw=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=128*1024,'Owned compact control exceeds128KiB')
    validate(authority_path);helper=resources(p)
    with helper.packet_lock():
        session.guard(incoming=len(raw),packet_incoming=len(raw))
        need(now()<REVIEW and now()<EXPIRY,'Owned publication reached review/expiry')
        if deadline is not None:need(time.monotonic()+30<deadline,'Owned publication reached acquisition deadline')
        with Path(path).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        return identity(path)


def typed_flags(value,flags=FLAGS):
    return all(type(value.get(key)) is type(expected) and value.get(key)==expected for key,expected in flags.items())


def manifest_module(p):return load(p['sources']['remaining_manifest'],'_bounded_remaining_manifest')
def role_module(p):return load(p['sources']['role_compatibility'],'_bounded_exact_role_adapter')
def old_role(p):return load(p['sources']['prior_role_controller'],'_bounded_frozen_role_controller')


def task_row(value):
    return value.get('row',value)


def query_domain(rows):
    result=set()
    for value in rows:
        row=task_row(value);item=row['task'];url=item['url']
        need(item['role'] in ('provider_mean','control') and url.startswith('https://noaa-gefs-pds.s3.amazonaws.com/')
            and '?' not in url and '#' not in url and not url.endswith('.idx'),'Exact mean/control task URL required')
        if row['parent'] is None:result.add(('HEAD',url))
        if row['index_payload'] is None:result.add(('GET',url+'.idx'))
    need(len(result)==sum((task_row(v)['parent'] is None)+(task_row(v)['index_payload'] is None) for v in rows),
        'Duplicate exact query or parent task')
    return frozenset(result)


def mode(row):
    row=task_row(row)
    return 'both_missing' if row['parent'] is None and row['index_payload'] is None else (
        'head_only' if row['parent'] is None and row['index_payload'] is not None else (
        'fully_cached' if row['parent'] is not None and row['index_payload'] is not None else 'index_only'))


def mixed_order(rows):
    groups={name:[r for r in rows if mode(r)==name] for name in ('both_missing','head_only','fully_cached')}
    need({k:len(v) for k,v in groups.items()}=={'both_missing':939,'head_only':8,'fully_cached':4},
        'Exact remaining three-mode951-parent scope required')
    first=[r for name in groups for r in groups[name][:4]]
    chosen={task_row(r)['task']['source_key'] for r in first}
    result=first+[r for r in rows if task_row(r)['task']['source_key'] not in chosen]
    need(len(first)==12 and len(chosen)==12 and len(result)==951,'Mixed first12 must be unique')
    return result


def preceding_failure():
    """Bind the closed zero-HTTP qualification failure without changing its records."""
    global _PRECEDING_CACHE
    checked(PRECEDING_SOURCE_REF)
    files=sorted(path for path in PRECEDING_CONTROL.iterdir() if path.is_file())
    stamps=[]
    for path in files:
        need(path==path.resolve() and not path.is_symlink(),'Canonical closed preceding control required')
        st=path.stat();need(st.st_nlink==1,'Closed preceding control must not be hard-linked')
        stamps.append((str(path),st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode,st.st_nlink))
    if _PRECEDING_CACHE is None or _PRECEDING_CACHE[0]!=stamps:
        authority=read(PRECEDING_CONTROL/'qualification.authority.json')
        need(authority['source']==PRECEDING_SOURCE_REF,'Exact failed qualification source required')
        oldplan=read(checked(authority['plan']))
        need(oldplan['source']==PRECEDING_SOURCE_REF and oldplan['resource_manifest']==RESOURCE_MANIFEST_REF
            and oldplan['sources']['remaining_manifest']==REMAINING_MANIFEST_SOURCE_REF,
            'Preceding failed reader and original manifest lineage differ')
        terminal=read(PRECEDING_CONTROL/'qualification.parent.receipt.json');detail=terminal.get('detail',terminal)
        diagnostic=read(PRECEDING_CONTROL/'qualification.child.diagnostic.json')
        exit_record=read(PRECEDING_CONTROL/'qualification.parent.exit.json')
        need(detail['status']=='HOLD_INDEPENDENT_REVIEW' and detail['error_type']=='MetadataChildFailure'
            and diagnostic['exit_code']==1 and diagnostic['stop_reason'] is None
            and 'Bounded JSON evidence required' in diagnostic['stderr_excerpt']
            and exit_record['exit_code']==2 and exit_record['terminal_receipt']==identity(PRECEDING_CONTROL/'qualification.parent.receipt.json'),
            'Closed reader failure/HOLD/exit/diagnostic required')
        need(not(PRECEDING_CONTROL/'qualification.json').exists()
            and not(PRECEDING_CONTROL/'authority.json').exists()
            and not(PRECEDING_CONTROL/'inventory.intent.json').exists()
            and not(PRECEDING_CONTROL/'inventory.launch.json').exists(),
            'Failed packet cannot have qualified or started production')
        refs=[identity(path) for path in files]
        launches=[read(PRECEDING_CONTROL/name) for name in ('qualification.parent.launch.json','qualification.child.launch.json')]
        oldauth=identity(PRECEDING_CONTROL/'qualification.authority.json')
        command=[authority['python_executable'],'-B',PRECEDING_SOURCE_REF['path'],'--authority',oldauth['path']]
        parent_launch,child_launch=launches
        need(all(row['source']==PRECEDING_SOURCE_REF and row['authority']==oldauth for row in launches)
            and parent_launch['command']==command and parent_launch['mode']=='qualification'
            and child_launch['command']==command+['--qualify'] and child_launch['qualification_only'] is True
            and diagnostic['source']==PRECEDING_SOURCE_REF and diagnostic['authority']==oldauth
            and diagnostic['child']==child_launch and detail['source']==PRECEDING_SOURCE_REF
            and detail['authority']==oldauth and typed_flags(detail)
            and exit_record['source']==PRECEDING_SOURCE_REF and exit_record['authority']==oldauth
            and exit_record['launch']==identity(PRECEDING_CONTROL/'qualification.parent.launch.json')
            and exit_record['diagnostic']['child']==parent_launch and exit_record['acknowledged'] is True,
            'Exact preceding source/authority/command/diagnostic/exit lineage required')
        proof=dict(source=PRECEDING_SOURCE_REF,controls=refs,stopped_processes=[dict(pid=r['pid'],start_ticks=r['start_ticks']) for r in launches],
            status='HOLD_PRESERVED_READER_FAILURE_BEFORE_RESOURCE_ENGINE',new_HTTP_requests=0,new_metadata_ledger_created=False,
            exact_historical_manifest_reader_failure=True,old_allowances_reset=False)
        _PRECEDING_CACHE=(stamps,proof)
    proof=_PRECEDING_CACHE[1]
    for row in proof['stopped_processes']:
        actual=process_identity(row['pid'])
        need(not(actual.get('alive') and actual.get('start_ticks')==row['start_ticks']),
            'Preceding failed qualification owner remains active')
    return proof


def prepare(root_plan,remaining_manifest,*,allow_own_output=False):
    """Pure candidate admission; never creates a ledger, lock or authority."""
    manifest_source=REMAINING_MANIFEST_SOURCE_REF;checked(manifest_source)
    mm=load(manifest_source,'_bounded_manifest_admission')
    ref=remaining_manifest if isinstance(remaining_manifest,dict) else identity(Path(remaining_manifest).resolve())
    m=mm.validate_manifest(ref,allow_prospective_output=allow_own_output)
    previous=read(checked(m['sample']['plan']))
    sources={name:previous['sources'][name] for name in ('worker','selector','legacy_adapter','resources')}
    sources.update(remaining_manifest=manifest_source,
        role_compatibility=previous['sources']['role_compatibility'],
        prior_role_controller=previous['source'],
        bounded_resources=identity(Path(__file__).with_name('gefs_bounded_resources.py').resolve()))
    rows=m['remaining_rows'];mixed_order(rows)
    need(len(query_domain(rows))==1886 and Path(m['output_root'])==OUTPUT,
        'Exact951 parents/1886missing queries and new output required')
    need(not OUTPUT.exists() or allow_own_output,'New bounded output must be absent at admission')
    return dict(kind='gefs_bounded_metadata_candidate_plan_v1',source=identity(Path(__file__).resolve()),
        sources=sources,root_plan=identity(Path(root_plan).resolve()),remaining_manifest=ref,
        resource_manifest=previous['resource_manifest'],consumer_authorization=previous['consumer_authorization'],
        old_authority=previous['old_authority'],metadata_plan=previous['metadata_plan'],
        runtime=str(CONTROL),output_root=str(OUTPUT),prior_runs=m['prior_runs'],
        inherited_costs=dict(attempts=10,body_bytes=26033,header_bytes=3980),
        preceding_failed_qualification=preceding_failure(),preceding_failed_qualification_children=1,
        cumulative_bounded_child_ceiling=3,
        maximum_registered_parents=951,maximum_new_attempts=1886,maximum_cumulative_attempts=1896,
        cumulative_body_limit_bytes=128*MIB,cumulative_header_limit_bytes=32*MIB,retained_metadata_limit_bytes=24*MIB,
        qualification_parents=12,qualification_seconds=1800,qualification_outer_seconds=2100,
        production_seconds=7200,production_outer_seconds=7500,wave_size=64,maximum_waves=15,
        maximum_new_owned_children=2,child_address_space_bytes=512*MIB,parent_address_space_bytes=2048*MIB,
        output_file_limit_bytes=64*MIB,review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),
        original_legacy_partial_inventory_complete=False,source_publication_eligibility_adopted=False,**FLAGS)


def make_authority(plan_path,*,mode='qualification',qualification=None,maximum_parents=951):
    need(mode in ('qualification','production'),'Named prospective authority mode required')
    p=read(checked(identity(Path(plan_path).resolve())))
    need(p['source']==identity(Path(__file__).resolve()),'Current source-bound candidate required')
    need(type(maximum_parents) is int and 12<=maximum_parents<=951,'Explicit12..951 production parents required')
    need((mode=='qualification' and qualification is None) or (mode=='production' and qualification is not None),
        'Production must explicitly bind completed qualification')
    return dict(kind='gefs_bounded_metadata_authority_v1',root_review_approved=True,mode=mode,
        source=p['source'],plan=identity(Path(plan_path).resolve()),runtime=str(CONTROL),python_executable=sys.executable,
        qualification=qualification,maximum_parents=maximum_parents,maximum_waves=math.ceil(maximum_parents/64),
        maximum_new_owned_children=2,review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),**FLAGS)


def validate(authority_path,*,cleanup=False):
    a=read(authority_path);which=a.get('mode');expected_path=CONTROL/('qualification.authority.json' if which=='qualification' else 'authority.json')
    need(Path(authority_path)==expected_path and which in ('qualification','production')
        and a.get('kind')=='gefs_bounded_metadata_authority_v1' and a.get('root_review_approved') is True
        and a.get('source')==identity(Path(__file__).resolve()) and a.get('runtime')==str(CONTROL)
        and a.get('python_executable')==sys.executable and typed_flags(a)
        and a.get('review_utc')==REVIEW.isoformat() and a.get('expires_utc')==EXPIRY.isoformat(),
        'Exact mode/source/clock/current authority required')
    p=read(checked(a['plan']))
    need(p['kind']=='gefs_bounded_metadata_candidate_plan_v1' and p['source']==a['source']
        and p['runtime']==str(CONTROL) and p['output_root']==str(OUTPUT) and typed_flags(p),
        'Exact current candidate plan required')
    checked(p['root_plan'])
    need(json.dumps(prepare(checked(p['root_plan']),p['remaining_manifest'],allow_own_output=True),sort_keys=True,allow_nan=False)
        ==json.dumps(p,sort_keys=True,allow_nan=False),
        'Exact immutable candidate scope/limits changed')
    for ref in p['sources'].values():checked(ref)
    m=manifest_module(p).validate_manifest(p['remaining_manifest'],allow_prospective_output=True)
    need(m['prior_runs']==p['prior_runs'] and m['output_root']==str(OUTPUT),'Immutable prior run/accounting bridge changed')
    need(type(a['maximum_parents']) is int and 12<=a['maximum_parents']<=951
        and a['maximum_waves']==math.ceil(a['maximum_parents']/64)<=15 and a['maximum_new_owned_children']==2,
        'Finite prospective parent/wave/child grant changed')
    need(json.dumps(make_authority(checked(a['plan']),mode=which,qualification=a['qualification'],
        maximum_parents=a['maximum_parents']),sort_keys=True,allow_nan=False)==json.dumps(a,sort_keys=True,allow_nan=False),
        'Exact authority fields/types and finite values required')
    if OUTPUT.exists():
        need(which=='production','Qualification cannot run after actual production begins')
        launch=read(CONTROL/'inventory.launch.json')
        need(launch['source']==a['source'] and launch['authority']==identity(authority_path)
            and launch['qualification_only'] is False,'New ledger can only belong to exact production launch')
    if which=='production':
        q=qualification_proof(p,a['qualification'])
        parent=read(CONTROL/'qualification.parent.receipt.json')
        need(parent['status']=='OFFLINE_QUALIFIED_AWAITING_EXPLICIT_PRODUCTION_GRANT'
            and parent['qualification']==a['qualification'] and parent['source']==p['source'],
            'Qualification parent must be closed before separate production admission')
        actual=process_identity(q['process']['pid'])
        need(not(actual.get('alive') and actual.get('start_ticks')==q['process']['start_ticks']),
            'Qualified child must be stopped before production')
        qp=read(CONTROL/'qualification.parent.started.json')['process'];live=process_identity(qp['pid'])
        need(not(live.get('alive') and live.get('start_ticks')==qp['start_ticks']),
            'Qualification supervisor must be stopped before production')
    else:need(a['qualification'] is None,'Qualification authority cannot inherit invented success')
    if not cleanup:need(now()<REVIEW and now()<EXPIRY,'Finite prospective review or original expiry reached')
    return a,p


def setup(p):
    m=manifest_module(p).validate_manifest(p['remaining_manifest'],allow_prospective_output=True)
    worker=load(p['sources']['worker'],'_bounded_original_worker');manifest=read_resource_manifest(p['resource_manifest'])
    consumer=read(checked(p['consumer_authorization']));base=read(checked(p['old_authority']))
    additions=sorted(set(base['additional_preparation_roots']+[str(ROOT),str(BASE/'gefs_503_index_recovery_20261210_r01'),
        str(BASE/'terminal_reconciliation_20261210_r01')]))
    profile=dict(runtime=manifest['runtime'],output_root=str(OUTPUT),additional_retention_roots=additions,
        additional_ancillary_roots=additions,additional_summary_roots=[],maximum_output_bytes=24*MIB)
    child=dict(plan=p['metadata_plan'],source=p['sources']['worker'],limits=worker.LIMITS,
        inventory_root=str(META),output_root=str(OUTPUT),prior_runs=p['prior_runs'],**worker.FLAGS)
    return worker,m,manifest,consumer,profile,child


def ancestry(p,worker,m,child,rows):
    """Original full hash/replay and prior merge precede any narrowing."""
    refs=m['ancestry']['ledger_refs'];historical=worker.ancestry_counts(refs)
    counts,spend,previous=worker.load_prior(META,child);historical.update(counts)
    need({k:spend[k] for k in ('attempts','body_bytes','header_bytes')}==p['inherited_costs']
        and len(previous)==9 and len(spend['attempt_keys'])==10,'Original ten requests/nine parents must remain charged once')
    old=old_role(p).legacy();domain=query_domain(rows)
    historical,projection=old.project_ancestry(worker,historical,domain);del counts;gc.collect()
    need(all(historical[worker.exact(method,url)]<2 and worker.exact(method,url) not in spend['attempt_keys']
        for method,url in domain),'Prior exact requests cannot be retried or relabelled')
    return historical,spend,previous,domain,projection


@contextmanager
def guarded_session(authority_path,p,worker,manifest,consumer,profile):
    helper=resources(p);bounded=load(p['sources']['bounded_resources'],'_bounded_live_resource_checks')
    # Existing metadata lock is retained; no unlocking around guard or requests.
    with ownership(worker,manifest,lambda incoming=0:(_ for _ in ()).throw(ValueError('Existing owner lock required'))):
        with helper.packet_lock():
            session=bounded.Resources(helper,manifest,consumer,profile,_OWNED_FAMILY,
                dynamic_roots=[CONTROL,OUTPUT],review_utc=REVIEW)
        yield session


def guard_factory(authority_path,p,session,*,deadline=None):
    helper=resources(p)
    if not hasattr(session,'complete_guard_seconds'):session.complete_guard_seconds=[]
    def guard(incoming=0):
        started=time.monotonic()
        try:
            validate(authority_path)
            with helper.packet_lock():result=session.guard(incoming)
            need(now()<REVIEW and now()<EXPIRY,'Review/expiry reached during fresh resource check')
            if deadline is not None:need(time.monotonic()+30<deadline,'Acquisition deadline reached during fresh guard')
            return result
        finally:session.complete_guard_seconds.append(time.monotonic()-started)
    return guard


def qualification_proof(p,ref):
    q=read(checked(ref))
    need(ref['path']==str(CONTROL/'qualification.json') and q['kind']=='gefs_bounded_metadata_offline_qualification_v1'
        and q['status']=='PASS_REAL_GUARDS_ALL_THREE_MODES' and q['source']==p['source']
        and q['plan']==identity(CONTROL/'plan.json') and q['authority']==identity(CONTROL/'qualification.authority.json')
        and q['remaining_manifest']==p['remaining_manifest']
        and type(q['network_requests']) is int and q['network_requests']==0
        and q['network_connect_audit_forbidden'] is True and q['address_space_limit_bytes']==512*MIB
        and q['production_guard_executed'] is True and q['real_resource_guard_callback_executed'] is True
        and q['fixture']['parents']==12 and q['fixture']['modes']=={'both_missing':4,'head_only':4,'fully_cached':4}
        and typed_flags(q),'Actual source-bound512MiB offline three-mode qualification required')
    return q

def one_pass_budget(worker,domain,output,historical,spend,guard,maximum,deadline):
    """Tighten the frozen lifetime cap to one prospective query, without retries."""
    class RegisteredSinglePass(worker.Budget):
        def __init__(self,*args):
            super().__init__(*args);self.issued_this_run=set()
        def before(self,method,url):
            need((method,url) in domain,'Unregistered exact metadata query refused before guard or request')
            key=worker.exact(method,url)
            need(key not in self.issued_this_run,'Prospective metadata retry refused before guard or request')
            result=super().before(method,url)
            self.issued_this_run.add(key)
            return result
    return RegisteredSinglePass(output,historical,spend,guard,maximum,deadline)


def offline_fixture(p,worker,rows,output,historical,spend,domain,guard,deadline):
    """Exercise real parsers/accounting on local byte streams, retaining real modes."""
    fixture_started=time.monotonic();old=old_role(p).legacy();diagnosis=old.diagnosis
    selector=load(p['sources']['selector'],'_bounded_original_selector')
    adapter=load(p['sources']['legacy_adapter'],'_bounded_original_capture')
    compatibility=role_module(p);proxy=CompatibleWorker(worker,compatibility)
    guard(512*1024);output.mkdir();(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch()
    requests={};regressions=[]
    for value in rows:
        row=task_row(value);item=row['task'];payload=row['index_payload']
        raw=checked(payload).read_bytes() if payload is not None else diagnosis.fixture_index(item)
        if payload is not None:
            regressions.append(dict(source_key=item['source_key'],index=payload,
                signature=compatibility.role_signature(item,raw),original_bytes_unchanged=True))
        if row['parent'] is None:
            # Cached head-only indexes use actual record offsets; a synthetic
            # parent must cover them. This is parser/control evidence only.
            offsets=[int(line.split(b':',2)[1]) for line in raw.splitlines()]
            size=max(offsets)+1024*1024 if payload is not None else 150
            requests['HEAD',item['url']]=diagnosis.http_fixture(b'',size)
        if payload is None:
            requests['GET',item['url']+'.idx']=diagnosis.http_fixture(raw,len(raw)).replace(
                b'\"offline-fixture\"',('\"'+hashlib.md5(raw).hexdigest()+'\"').encode())
    need(set(requests)==set(domain),'Fixture requests must equal exact missing mode queries')
    budget=one_pass_budget(worker,domain,output,historical,spend,guard,len(domain),deadline)
    transport=diagnosis.fixture_transport(worker,requests);refs={}
    for value in rows:
        row=task_row(value);key=row['task']['source_key']
        refs[key]=adapter.capture_parent(proxy,selector,row,output,budget,transport,guard)
    guard(512*1024);guard(65536)
    proof=audit_records(p,rows,refs,budget.ledger)
    need(budget.new==len(domain) and budget.uncertain_body==budget.uncertain_header==0,
        'All fixture requests must settle without uncertain charges')
    return dict(parents=len(rows),modes=dict(Counter(mode(r) for r in rows)),simulated_wire_attempts=budget.new,
        simulated_body_bytes=budget.body,simulated_header_bytes=budget.header,scientific_evidence=False,
        original_cached_index_regressions=regressions,independent_audit=proof,
        wall_seconds=time.monotonic()-fixture_started)


def qualify_phase(authority_path):
    need(_OFFLINE_NETWORK_FORBIDDEN is True,'DNS/socket audit prohibition required before qualification')
    a,p=validate(authority_path)
    need(a['mode']=='qualification' and not(CONTROL/'qualification.json').exists() and not OUTPUT.exists(),
        'Single-use offline qualification must precede all actual continuation requests')
    child_admission(authority_path,p,qualification_only=True)
    started=time.monotonic();worker,m,manifest,consumer,profile,child=setup(p)
    rows=mixed_order(m['remaining_rows'])[:12]
    historical,spend,previous,domain,projection=ancestry(p,worker,m,child,rows)
    setup_seconds=time.monotonic()-started
    with guarded_session(authority_path,p,worker,manifest,consumer,profile) as session:
        deadline=time.monotonic()+1800;guard=guard_factory(authority_path,p,session,deadline=deadline)
        with tempfile.TemporaryDirectory(prefix='gefs-bounded-offline-',dir='/tmp') as tmp:
            fixture=offline_fixture(p,worker,rows,Path(tmp)/'fixture',historical,spend,domain,guard,deadline)
        summary=session.qualification_summary()
    elapsed=time.monotonic()-started
    need(elapsed+30<2100 and resource.getrlimit(resource.RLIMIT_AS)==(512*MIB,512*MIB),
        'Same512MiB qualification must fit finite outer deadline')
    report=dict(kind='gefs_bounded_metadata_offline_qualification_v1',status='PASS_REAL_GUARDS_ALL_THREE_MODES',
        source=a['source'],authority=identity(authority_path),plan=a['plan'],remaining_manifest=p['remaining_manifest'],
        fixture=fixture,projection=projection,inherited_metadata_costs=p['inherited_costs'],resource_checks=summary,
        total_seconds=elapsed,setup_and_ancestry_seconds=setup_seconds,complete_guard_seconds=session.complete_guard_seconds,
        complete_guard_calls=len(session.complete_guard_seconds),report_publication_not_in_elapsed=True,network_requests=0,network_connect_audit_forbidden=True,
        address_space_limit_bytes=512*MIB,production_guard_executed=True,real_resource_guard_callback_executed=True,
        process=process_identity(os.getpid()),real_network_latency_measured=False,
        timing_basis='Actual source/FD/resource guards and frozen accounting; local HTTP byte streams',
        private_fixture_artifacts_removed=True,**FLAGS)
    save(p,CONTROL/'qualification.json',report);return report


def audit_records(p,rows,refs,ledger):
    """Independent settled ledger + original scientific ranges and per-ID evidence."""
    worker=load(p['sources']['worker'],'_bounded_original_worker');old=old_role(p).legacy()
    totals,queries,responses=old.audit_metadata_ledger(Path(ledger));requests=request_identities(ledger)
    expected=query_domain(rows);registered={task_row(r)['task']['source_key']:task_row(r) for r in rows}
    need(set(refs)==set(registered) and len(refs)==len(rows),'Exact registered completed parent set required')
    need(set(queries)==set(expected) and len(queries)==len(expected)==len(responses)==totals['attempts']
        and totals['uncertain_body']==totals['uncertain_header']==0
        and all(v['status']==200 for v in responses.values()),'Settled requests differ from exact registered missing queries')
    selector=load(p['sources']['selector'],'_bounded_original_selector');compatibility=role_module(p)
    for key,ref in refs.items():
        value=read(checked(ref));row=registered[key];raw=checked(value['index_payload']).read_bytes()
        need(value['source_key']==key and value['task']==row['task'] and value['request_ledger_path']==str(ledger)
            and typed_flags(value,worker.FLAGS),'Parent task/ledger/typed flags differ')
        selected=compatibility.validate_ranges(worker,selector,row['task'],raw,value['parent'])
        need(value['ranges']==selected and type(value['selected_native_bytes']) is int
            and value['selected_native_bytes']==sum(part['end']-part['start']+1 for part in selected)
            and type(value['native_cache_bytes']) is int and value['native_cache_bytes']==row['native_cache_bytes']
            and value['native_cache_bytes']<=value['selected_native_bytes'],'Original scientific ranges/native byte totals differ')
        for field,original,method,retained,current in [
            ('parent_retrieval',row['parent'],'HEAD','retained_bound_parent_identity','current_HEAD'),
            ('index_retrieval',row['index_payload'],'GET','retained_bound_index_payload','current_index_GET')]:
            retrieval=value[field]
            if original is not None:
                need(retrieval=={'kind':retained} and (value['parent'] if method=='HEAD' else value['index_payload'])==original,
                    'Retained provenance changed or triggered an additional query')
            else:
                rid=retrieval['request_id'];headers=responses[rid]['headers']
                need(retrieval['kind']==current and requests[rid]==(method,row['task']['url']+('.idx' if method=='GET' else ''))
                    and retrieval['response_headers']==headers
                    and int(headers['Content-Length'])==(value['parent']['size'] if method=='HEAD' else len(raw)),
                    'Actual request-ID/method/URL/header lineage differs')
                if method=='HEAD':need(headers['ETag']==value['parent']['etag'] and headers['Last-Modified']==value['parent']['last_modified'],
                    'Actual parent edition metadata differs')
                else:
                    need(headers['ETag']=='\"'+hashlib.md5(raw).hexdigest()+'\"'
                        and retrieval['metadata']==dict(size=len(raw),etag=headers['ETag'],last_modified=headers['Last-Modified']),
                        'Actual GET object digest/metadata differs from retained index bytes')
    return dict(status='PASS',parents=len(refs),requests=len(expected),totals=totals,ledger_prefix=dict(path=str(ledger),prefix_bytes=Path(ledger).stat().st_size,sha256=identity(ledger)['sha256']),
        strict_role_and_original_ranges_checked=True,typed_permission_flags_checked=True)


def receipt_value(p,a,authority_path,budget,spend,complete,status,error,projection):
    return dict(kind='rolling_gefs_metadata_inventory_receipt',schema_version=1,status=status,error=error,
        source=p['sources']['worker'],frozen_library_source=p['sources']['worker'],producing_source=a['source'],
        source_role='Frozen transport/accounting library; actual producer is producing_source',adapter_source=a['source'],
        role_compatibility=p['sources']['role_compatibility'],plan=p['metadata_plan'],candidate_plan=a['plan'],
        remaining_manifest=p['remaining_manifest'],authority=identity(authority_path),ledger=identity(budget.ledger),
        new_attempts=budget.new,body_bytes=budget.body,header_bytes=budget.header,
        uncertain_body_bytes=budget.uncertain_body,uncertain_header_bytes=budget.uncertain_header,
        cumulative_metadata_attempts=spend['attempts']+budget.new,
        cumulative_metadata_body_bytes=spend['body_bytes']+budget.body,
        cumulative_metadata_header_bytes=spend['header_bytes']+budget.header,
        inherited_metadata_costs=p['inherited_costs'],historical_ancestry_projection=projection,parent_results=complete,
        previous_complete_parents=9,registered_parents=960,native_download_authorized=False,
        all_960_metadata_complete=len(complete)==951,finished_utc=now().isoformat(),
        **{**FLAGS,**load(p['sources']['worker'],'_bounded_original_worker').FLAGS})


def phase(authority_path):
    a,p=validate(authority_path);need(a['mode']=='production','Separate explicit production grant required')
    child_admission(authority_path,p,qualification_only=False)
    need(now().timestamp()+7530<REVIEW.timestamp(),'7200-second acquisition plus outer closeout must fit review')
    worker,m,manifest,consumer,profile,child=setup(p)
    rows=mixed_order(m['remaining_rows'])[:a['maximum_parents']]
    historical,spend,previous,domain,projection=ancestry(p,worker,m,child,rows)
    with guarded_session(authority_path,p,worker,manifest,consumer,profile) as session:
        guard=guard_factory(authority_path,p,session);need(not OUTPUT.exists(),'Third run is single-use; no restart or alias')
        guard(512*1024);OUTPUT.mkdir();(OUTPUT/'parents').mkdir();(OUTPUT/'indexes').mkdir();(OUTPUT/'requests.jsonl').touch(exist_ok=False)
        reserve=OUTPUT/'cleanup.reserve'
        with reserve.open('xb') as stream:stream.write(bytes(RESERVE));stream.flush();os.fsync(stream.fileno())
        deadline=time.monotonic()+7200;guard=guard_factory(authority_path,p,session,deadline=deadline)
        budget=one_pass_budget(worker,domain,OUTPUT,historical,spend,guard,len(domain),deadline)
        proxy=CompatibleWorker(worker,role_module(p));selector=load(p['sources']['selector'],'_bounded_original_selector')
        adapter=load(p['sources']['legacy_adapter'],'_bounded_original_capture');complete={};status='phase_complete';error=None
        try:
            for index,value in enumerate(rows,1):
                row=task_row(value);key=row['task']['source_key'];need(key not in previous,'Previously completed sample cannot be recaptured')
                complete[key]=adapter.capture_parent(proxy,selector,row,OUTPUT,budget,worker.request_once,guard)
                worker.progress(OUTPUT,budget,status='running',completed_this_wave=index,source_key=key)
                if index==12:
                    audit=audit_records(p,rows[:12],complete,budget.ledger)
                    save_owned(p,CONTROL/'first_mixed12.audit.json',dict(audit,source=a['source'],authority=identity(authority_path)),session,authority_path,deadline=deadline)
                if index%64==0 or index==len(rows):
                    guard(65536);worker.save(OUTPUT/('checkpoint.%04d.json'%index),dict(
                        kind='gefs_bounded_metadata_checkpoint_v1',source=a['source'],authority=identity(authority_path),
                        completed_parents=index,planned_parents=len(rows),wave_number=math.ceil(index/64),
                        new_attempts=budget.new,body_bytes=budget.body,header_bytes=budget.header,**FLAGS))
            audit_records(p,rows,complete,budget.ledger)
        except Exception as caught:status,error='HOLD',dict(type=type(caught).__name__,message=str(caught)[:1024])
        receipt=receipt_value(p,a,authority_path,budget,spend,complete,status,error,projection)
        try:
            if _TERMINATING:raise MetadataOuterBoundary('Reserved cleanup after outer termination')
            guard(512*1024);pending=OUTPUT/'receipt.pending.json';worker.save(pending,receipt)
            guard(65536);pending.rename(OUTPUT/'receipt.json')
        except Exception as caught:
            # The small fallback preserves ledger/counters and completed-parent
            # references by manifest; large scientific receipts cannot use reserve.
            fallback=dict(receipt,status='HOLD_CLEANUP_RESOURCE',cleanup_error=str(caught)[:512],
                parent_results={},completed_parent_count=len(complete),historical_ancestry_projection=None)
            raw=(json.dumps(fallback,sort_keys=True)+'\n').encode()
            need(len(raw)<=RESERVE and reserve.is_file(),'Preallocated cleanup unavailable')
            with reserve.open('wb') as stream:stream.truncate(0)
            with (OUTPUT/'receipt.json').open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            raise
    return receipt

def audit_inventory(p,authority_path):
    a,_=validate(authority_path);r=read(OUTPUT/'receipt.json');worker,m,_,_,_,_=setup(p)
    need(r['source']==r['frozen_library_source']==p['sources']['worker'] and r['adapter_source']==r['producing_source']==p['source']
        and r['authority']==identity(authority_path) and r['candidate_plan']==a['plan']
        and r['remaining_manifest']==p['remaining_manifest'] and r['plan']==p['metadata_plan']
        and r['role_compatibility']==p['sources']['role_compatibility'] and r['native_download_authorized'] is False
        and typed_flags(r,worker.FLAGS) and r['status']=='phase_complete' and r['error'] is None,
        'Complete receipt exact source/authority/typed flags required')
    need(r['ledger']==identity(OUTPUT/'requests.jsonl'),'Exact third-run ledger required')
    rows=mixed_order(m['remaining_rows'])[:a['maximum_parents']]
    proof=audit_records(p,rows,r['parent_results'],checked(r['ledger']));totals=proof['totals']
    for field,value in [('new_attempts',totals['attempts']),('body_bytes',totals['body']),('header_bytes',totals['header']),
        ('uncertain_body_bytes',0),('uncertain_header_bytes',0),('cumulative_metadata_attempts',totals['attempts']+10),
        ('cumulative_metadata_body_bytes',totals['body']+26033),('cumulative_metadata_header_bytes',totals['header']+3980)]:
        need(type(r[field]) is int and r[field]==value,'Typed receipt counters differ from actual ledger')
    need(totals['attempts']+10<=1896 and totals['body']+26033<=128*MIB and totals['header']+3980<=32*MIB,
        'Original shared metadata ceilings exceeded')
    return dict(proof,receipt=identity(OUTPUT/'receipt.json'),planned_parents=len(rows),inherited_attempts=10,
        cumulative_attempts=10+totals['attempts'],remaining_unprocessed_parents=951-len(rows))


def child_admission(authority_path,p,*,qualification_only):
    """A child waits for its exact supervisor launch binding before any work."""
    slot='qualification.child' if qualification_only else 'inventory'
    path=CONTROL/(slot+'.launch.json');deadline=time.monotonic()+120
    while not path.exists():
        need(time.monotonic()<deadline and now()<REVIEW,'Bounded child launch acknowledgement unavailable')
        time.sleep(.05)
    r=read(path);actual=process_identity(os.getpid())
    need(r['source']==p['source'] and r['authority']==identity(authority_path)
        and r['qualification_only'] is qualification_only and r['pid']==os.getpid()
        and r['start_ticks']==actual['start_ticks'] and r['command']==actual['argv'],
        'Exact current supervisor PID/start/argv/source launch binding required')
    return r


def invoke(authority_path,p,*,qualification_only=False):
    seconds=2100 if qualification_only else 7500;slot='qualification.child' if qualification_only else 'inventory'
    need(now().timestamp()+seconds+30<REVIEW.timestamp(),'Child and finite closeout must fit prospective review')
    mode=['--qualify'] if qualification_only else ['--phase','inventory']
    command=[sys.executable,'-B',str(Path(__file__).resolve()),'--authority',str(authority_path),*mode]
    save(p,CONTROL/(slot+'.intent.json'),dict(kind='gefs_bounded_metadata_child_intent_v1',source=p['source'],
        authority=identity(authority_path),qualification_only=qualification_only,command=command,created_utc=now().isoformat()))
    need(now().timestamp()+seconds+30<REVIEW.timestamp(),'Review runway elapsed during intent publication')
    deadline=time.monotonic()+seconds
    proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,start_new_session=True)
    record=None
    try:
        actual=process_identity(proc.pid);need(actual['exists'] and actual['alive'] and actual['argv']==command,'Exact spawned child unavailable')
        record=dict(kind='gefs_bounded_metadata_child_launch_v1',pid=proc.pid,start_ticks=actual['start_ticks'],
            qualification_only=qualification_only,source=p['source'],command=command,authority=identity(authority_path),started_utc=now().isoformat())
        save(p,CONTROL/(slot+'.launch.json'),record)
    except BaseException:
        stop_owned(proc,record)
        if proc.stderr is not None:proc.stderr.close()
        raise
    code,diagnostic=drain_child(proc,record,deadline)
    failed=code!=0 or diagnostic['stop_reason'] is not None
    detail=dict(exit_code=code,stop_reason=diagnostic['stop_reason'],stderr_observed_bytes=diagnostic['stderr_observed_bytes'],
        stderr_retained_bytes=diagnostic['stderr_retained_bytes'],stderr_retained_sha256=diagnostic['stderr_retained_sha256'],
        stderr_prefix_base64=diagnostic['stderr_base64'][:4096],stderr_excerpt=diagnostic['stderr_excerpt'][:2048],diagnostic=None)
    if failed or diagnostic['stderr_observed_bytes']:
        try:detail['diagnostic']=save(p,CONTROL/(slot+'.diagnostic.json'),diagnostic)
        except Exception as caught:
            detail['diagnostic_publication_error']=dict(type=type(caught).__name__,message=str(caught)[:512])
            raise MetadataChildFailure('Bounded diagnostic publication failed; original child error retained',detail) from caught
    if failed:raise MetadataChildFailure('Finite new child failed; preserve ledger and await independent review',detail)
    return record


def run(authority_path):
    a,p=validate(authority_path);qual=a['mode']=='qualification';prefix='qualification.parent' if qual else 'production.parent'
    need(not(CONTROL/(prefix+'.started.json')).exists() and not(CONTROL/(prefix+'.receipt.json')).exists(),
        'Each mode has exactly one finite parent and child; no automatic restart')
    need(now().timestamp()+(2130 if qual else 7530)<REVIEW.timestamp(),'Finite mode must fit prospective review')
    save(p,CONTROL/(prefix+'.started.json'),dict(kind='gefs_bounded_metadata_parent_started_v1',mode=a['mode'],
        source=a['source'],authority=identity(authority_path),process=process_identity(os.getpid()),started_utc=now().isoformat(),**FLAGS))
    try:
        launch=invoke(authority_path,p,qualification_only=qual)
        if qual:
            qref=identity(CONTROL/'qualification.json');q=qualification_proof(p,qref)
            need(q['process']['pid']==launch['pid'] and q['process']['start_ticks']==launch['start_ticks']
                and q['process']['argv']==launch['command'],'Exact qualified child process identity differs')
            result=dict(kind='gefs_bounded_metadata_parent_receipt_v1',status='OFFLINE_QUALIFIED_AWAITING_EXPLICIT_PRODUCTION_GRANT',
                source=a['source'],authority=identity(authority_path),qualification=qref,launch=launch,new_HTTP_requests=0,**FLAGS)
        else:
            audit=audit_inventory(p,authority_path)
            result=dict(kind='gefs_bounded_metadata_parent_receipt_v1',status='BOUNDED_METADATA_COMPLETE',source=a['source'],
                authority=identity(authority_path),launch=launch,audit=audit,metadata_parents_complete=9+audit['parents'],
                full_960_metadata_complete=audit['parents']==951,scientific_source_eligibility_adopted=False,**FLAGS)
        save(p,CONTROL/(prefix+'.receipt.json'),result);return result
    except Exception as caught:
        result=dict(kind='gefs_bounded_metadata_parent_receipt_v1',status='HOLD_INDEPENDENT_REVIEW',source=a['source'],
            authority=identity(authority_path),error_type=type(caught).__name__,error=str(caught)[:1500],
            child_failure_diagnostic=getattr(caught,'child_failure_diagnostic',None),finished_utc=now().isoformat(),**FLAGS)
        save(p,CONTROL/(prefix+'.receipt.json'),result,cleanup=True);return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--authority',type=Path,required=True)
    modes=parser.add_mutually_exclusive_group();modes.add_argument('--qualify',action='store_true');modes.add_argument('--phase',choices=['inventory'])
    args=parser.parse_args(argv)
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*MIB,64*MIB))
    if args.qualify or args.phase:
        signal.signal(signal.SIGTERM,terminate_owned_child);resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
        if args.qualify:forbid_qualification_network()
        value=qualify_phase(args.authority) if args.qualify else phase(args.authority)
    else:
        need(resource.getrlimit(resource.RLIMIT_AS)==(2048*MIB,2048*MIB),'Exact2GiB supervised parent required')
        value=run(args.authority)
    print(json.dumps({'status':value['status']},sort_keys=True))
    return 0 if value['status'] in ('PASS_REAL_GUARDS_ALL_THREE_MODES','phase_complete',
        'OFFLINE_QUALIFIED_AWAITING_EXPLICIT_PRODUCTION_GRANT','BOUNDED_METADATA_COMPLETE') else 2


if __name__=='__main__':raise SystemExit(main())
