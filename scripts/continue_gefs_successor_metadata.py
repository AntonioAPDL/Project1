#!/usr/bin/env python3
"""Finite certificate-aware GEFS metadata acquisition, preserving all prior costs.

Preparing and qualifying grant no provider access. Production requires a separate
source-bound authority. Seven disjoint batches stop at the first failure; there
is no automatic restart, retry, native download, model fit or source adoption.
"""
from __future__ import annotations
import argparse,base64,fcntl,gc,hashlib,importlib.util,json,math,os,re,resource,selectors,signal,stat,subprocess,sys,tempfile,time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'gefs_service_retry_20261211_r01'
CONTROL=ROOT/'monitor/metadata_capacity_r01'
META=BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata'
HANDOFF=ROOT/'monitor/bounded_metadata_r02/closed_metadata_handoff.json'
ROOT_PLAN_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_20261211/docs/model_audit/gefs_metadata_capacity_plan_20261211.md',bytes=9701,sha256='fe9d473afebcbe7686c2d1aab1a005fd90477b0d673237713df95d2643dc7fbb')
RESOURCE_SOURCE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_resources_20261211/scripts/gefs_successor_resources.py')
INVENTORY_SOURCE=RESOURCE_SOURCE.with_name('gefs_successor_inventory.py')
HANDOFF_SOURCE=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_continuation_readiness_20261211/scripts/prepare_gefs_metadata_handoff.py',bytes=29743,sha256='4be428361f26e945cac18f5e4f1c65b556f52ac59e684a348f819f879a69d280')
CONTROLLER_LIBRARY=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211/scripts/continue_gefs_bounded_metadata.py',bytes=56130,sha256='ce683d4087e556e56e5ff19ce170a9abe975adeaf29559dc04449b030b583231')
REVIEW=datetime(2026,12,12,20,tzinfo=timezone.utc)
EXPIRY=datetime(2026,12,12,21,tzinfo=timezone.utc)
MIB=1024**2
RESERVE=32768
STDERR_RETAIN=32768
STDERR_READ_CAP=128*1024
_MODULES={}
_HELPERS={}
_BASELINE_CACHE=None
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
 with Path(path).open('rb') as stream:raw=stream.read(2*MIB+1)
 need(len(raw)==before['bytes'] and len(raw)<=2*MIB and hashlib.sha256(raw).hexdigest()==before['sha256'],'Bounded JSON bytes changed before parse')
 value=json.loads(raw,object_pairs_hook=pairs,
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
    path=Path(path)
    need(path.is_absolute() and path==path.resolve(), 'Canonical absolute evidence required')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'Unaliased regular evidence required')
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        need(_stat(os.fstat(stream.fileno()))==_stat(before),'Evidence changed before open')
        for raw in iter(lambda:stream.read(65536),b''):digest.update(raw)
        need(_stat(os.fstat(stream.fileno()))==_stat(before),'Evidence changed during hash')
    need(_stat(path.lstat())==_stat(before),'Evidence path changed during hash')
    return dict(path=str(path),bytes=before.st_size,sha256=digest.hexdigest())

def _stat(s):return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)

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

def typed_flags(value,flags=FLAGS):
    return all(type(value.get(key)) is type(expected) and value.get(key)==expected for key,expected in flags.items())



# Historical checks below reproduce frozen handoff.prepare; the sole scope
# extension is registry(), which permits only the seven named successor runs.
def _baseline_replay(ctx=None):
    ctx = ctx or handoff_module().context()
    a, c, p, manifest = ctx.a, ctx.c, ctx.producer, ctx.manifest
    need(a.closed_producers(ctx.plan)['all_closed'], 'Original producers are active; handoff is pending')
    need(a.CERTIFICATE.is_file(), 'Independent acceptance certificate is pending')
    certificate_ref = identity(a.CERTIFICATE)
    cert = parse(bound(certificate_ref))
    need(cert['kind'] == 'gefs_closed_metadata_clock_acceptance_certificate_v1'
         and cert['status'] == 'ACCEPTED_UNDER_ORIGINAL_PRODUCTION_GRANT'
         and cert['source'] == ACCEPTANCE and cert['acceptance_authority'] == AUTHORITY
         and cert['acceptance_plan'] == ctx.auth['plan']
         and cert['production_authority'] == ctx.plan['production_authority']
         and cert['production_plan'] == ctx.plan['production_plan']
         and c.typed_flags(cert, a.FLAGS), 'Source-bound acceptance certificate differs')
    need(certificate_writer_closed(ctx, cert), 'Acceptance writer is still closing')
    review = datetime.fromisoformat(ctx.grant['review_utc'])
    expiry = datetime.fromisoformat(ctx.grant['expires_utc'])
    finished = datetime.fromisoformat(cert['finished_utc'])
    need(finished.utcoffset() is not None and finished.utcoffset().total_seconds() == 0
         and finished < review and finished < expiry
         and cert['actual_review_utc'] == review.isoformat()
         and cert['original_resource_expiry_utc'] == expiry.isoformat(), 'Acceptance historical clock differs')
    receipt = parse(read_bytes(a.OUTPUT/'receipt.json', 2*MIB))
    original = a.closed_original_status(ctx.plan, receipt)
    need(original == cert['original_status'] and cert['original_HOLD_rewritten'] is False
         and cert['old_parser_or_controller_mutated'] is False, 'Original terminal evidence differs')
    refs = a.evidence_refs(original['phase_receipt'], original['parent_receipt'],
                           original['outer_exit'], cert['original_ledger'])
    need(a.evidence_digest(refs) == cert['evidence_closure'], 'Acceptance evidence closure differs')
    need(receipt['ledger'] == cert['original_ledger']
         and receipt['source'] == receipt['frozen_library_source'] == p['sources']['worker']
         and receipt['adapter_source'] == receipt['producing_source'] == a.CONTROLLER_REF
         and receipt['authority'] == ctx.plan['production_authority']
         and receipt['candidate_plan'] == ctx.plan['production_plan']
         and receipt['remaining_manifest'] == p['remaining_manifest']
         and receipt['plan'] == p['metadata_plan']
         and receipt['role_compatibility'] == p['sources']['role_compatibility']
         and receipt['native_download_authorized'] is False and c.typed_flags(receipt)
         and receipt['previous_complete_parents'] == 9 and type(receipt['previous_complete_parents']) is int
         and receipt['registered_parents'] == 960 and type(receipt['registered_parents']) is int
         and receipt['all_960_metadata_complete'] is False,
         'Original completed receipt lineage differs')
    selected = c.mixed_order(manifest['remaining_rows'])[:128]
    need(cert['original_ledger']['path'] == str(a.OUTPUT/'requests.jsonl'), 'Exact third ledger required')
    proof = a.audit_records(p, selected, receipt['parent_results'],
                            Path(cert['original_ledger']['path']), review, expiry)
    need(proof == cert['independent_audit'], 'Independent science/ledger replay differs from acceptance')
    old_parser = c.load(a.OLD_PARSER_REF, '_handoff_original_ledger_parser')
    need(old_parser.REVIEW == datetime(2026, 12, 12, 0, tzinfo=timezone.utc)
         and old_parser.EXPIRY == expiry, 'Exact frozen old parser clocks required')
    try:
        old_result = old_parser.audit_metadata_ledger(Path(cert['original_ledger']['path']))
        old_clock = dict(status='PASS', review_utc=old_parser.REVIEW.isoformat())
        need(original['phase_status'] == 'phase_complete' and old_result[0] == proof['totals'],
             'Original success must pass original clock parser')
    except ValueError as error:
        need(type(error) is ValueError and str(error) == 'Metadata request outside prospective UTC clock'
             and original['phase_status'] == 'HOLD', 'Unrelated old parser or original-status failure')
        old_clock = dict(status='REJECTED_ONLY_BY_LEGACY_REVIEW', error_type='ValueError',
                         error=str(error), review_utc=old_parser.REVIEW.isoformat())
    need(old_clock == cert['old_parser_diagnosis'], 'Original clock diagnosis changed')
    costs = proof['totals']
    for key, value in dict(new_attempts=244, body_bytes=costs['body'], header_bytes=costs['header'],
                           uncertain_body_bytes=0, uncertain_header_bytes=0,
                           cumulative_metadata_attempts=254,
                           cumulative_metadata_body_bytes=costs['body']+26033,
                           cumulative_metadata_header_bytes=costs['header']+3980).items():
        need(type(receipt.get(key)) is int and receipt[key] == value, 'Original receipt costs differ')
    for key, expected in dict(verified_new_parents=128, verified_new_queries=244,
                              cumulative_metadata_queries=254, total_verified_parents=137,
                              remaining_parents=823, remaining_missing_queries=1642).items():
        need(type(cert.get(key)) is int and cert[key] == expected, 'Acceptance counts differ')
    old_manifest = c.manifest_module(p)
    role = c.old_role(p)
    old_auth = parse(read_bytes(old_manifest.CONTROL/'authority.json', 2*MIB))
    old_plan = parse(bound(old_auth['plan']))
    worker = c.load(p['sources']['worker'], '_handoff_original_worker')
    need(c.typed_flags(receipt, worker.FLAGS), 'Original worker typed permissions differ')
    selector = c.load(p['sources']['selector'], '_handoff_original_selector')
    compatibility = c.role_module(p)
    prior_runs, completed, _ = old_manifest.closed_sample(role, old_plan, worker, selector, compatibility)
    need(prior_runs == manifest['prior_runs'] == p['prior_runs'], 'Exact first two closed runs required')
    totals = Counter(costs)
    spent, prior_spent = Counter(), Counter()
    all_queries = set()
    for run in prior_runs:
        ledger = Path(run['ledger']['path'])
        bound(run['ledger'], 64*MIB)
        prior_cost, queries, _ = a.audit_metadata_ledger(ledger, review, expiry)
        need(not all_queries.intersection(queries), 'Duplicate query across closed ledgers')
        all_queries.update(queries)
        totals.update(prior_cost)
        query_counts = worker.request_events(read_bytes(ledger, 64*MIB))
        need(query_counts == Counter({worker.exact(method, url): 1 for method, url in queries}),
             'Metadata ledger must contain exact unranged query identities')
        spent.update(query_counts)
        prior_spent.update(query_counts)
    third_queries = set(c.query_domain(selected))
    need(not all_queries.intersection(third_queries), 'Third ledger repeats a prior query')
    third_spent = worker.request_events(bound(cert['original_ledger'], 64*MIB))
    need(third_spent == Counter({worker.exact(method, url): 1 for method, url in third_queries}),
         'Third ledger has a ranged query alias')
    spent.update(third_spent)
    need(totals['attempts'] == len(spent) == 254 and totals['uncertain_body'] == totals['uncertain_header'] == 0
         and totals['body'] == costs['body']+26033 and totals['header'] == costs['header']+3980,
         'Three-ledger costs must be charged exactly once')
    selected_keys = set(receipt['parent_results'])
    need(not selected_keys.intersection(completed) and len(completed) == 9, 'Completed parent sets overlap')
    metadata_paths = {run['ledger']['path'] for run in prior_runs} | {cert['original_ledger']['path']}
    ancestry_paths = [row['identity']['path'] for row in manifest['ancestry']['ledger_refs']]
    need(len(metadata_paths) == 3 and len(ancestry_paths) == len(set(ancestry_paths))
         and not metadata_paths.intersection(ancestry_paths), 'Metadata/ancestry physical ledgers overlap')
    worker.validate_ancestry_refs(manifest['ancestry']['ledger_refs'])
    historical = worker.ancestry_counts(manifest['ancestry']['ledger_refs'])
    # The saved951 projection includes the first two metadata ledgers already.
    # The full numerical/native ancestry is replayed separately, then all three
    # metadata ledgers are added exactly once.
    historical.update(prior_spent)
    need(len(historical) == manifest['ancestry']['full_replayed_key_count']
         and sum(historical.values()) == manifest['ancestry']['full_replayed_attempts']
         and counts_digest(historical) == manifest['ancestry']['full_counts_sha256'],
         'Original full lifetime ancestry does not reproduce')
    historical.update(third_spent)
    result_scope = scope(manifest, selected_keys, worker, historical, set(spent))
    need(totals['attempts']+result_scope['remaining_queries'] == 1896
         and totals['body']+result_scope['additional_body_reservation_bytes'] <= 128*MIB
         and totals['header']+result_scope['additional_header_reservation_bytes'] <= 32*MIB,
         'Remaining first-pass reservations exceed original cumulative caps')
    registry(prior_runs, a.OUTPUT)
    # Recheck all immutable references after the more expensive ancestry replay.
    for ref in [certificate_ref, AUTHORITY, ACCEPTANCE, ctx.auth['plan'], ctx.plan['production_authority'],
                ctx.plan['production_plan'], p['remaining_manifest'], p['metadata_plan'], *refs,
                *p['sources'].values(), *[ref for run in prior_runs for ref in (run['receipt'], run['ledger'])]]:
        bound(ref, 64*MIB)
    # The original closure contains a182MB ledger; its unchanged streaming
    # checker avoids loading that evidence into the512MiB process at once.
    for ref in manifest['closed_evidence']:
        c.checked(ref)
    registry(prior_runs, a.OUTPUT)
    need(a.closed_producers(ctx.plan)['all_closed'], 'Closed producer identity became live again')
    need(certificate_writer_closed(ctx, cert), 'Acceptance writer became live again')
    return dict(kind='gefs_closed_metadata_handoff_v1', source=HANDOFF_SOURCE,
                status='PREPARED_NOT_AUTHORIZED', acceptance=certificate_ref,
                predecessor_manifest=p['remaining_manifest'], original_task_plan=p['metadata_plan'],
                prior_runs=[*prior_runs, dict(directory=str(a.OUTPUT), receipt=original['phase_receipt'],
                                             ledger=cert['original_ledger'], independent_acceptance=certificate_ref)],
                total_verified_parents=137, original_HOLD_preserved=True,
                worker_prior_ready=False, certificate_aware_successor_required=True,
                accepted_derivative_receipt_required=original['phase_status'] == 'HOLD',
                inherited_costs=dict(totals), completed_keys_sha256=digest(sorted(set(completed)|selected_keys)),
                full_ancestry=dict(ledger_refs=manifest['ancestry']['ledger_refs'],
                    distinct_keys=len(historical), attempts=sum(historical.values()),
                    counts_sha256=counts_digest(historical)),
                remaining=result_scope, attempts_after_all_first_pass_queries=1896,
                discretionary_retry_capacity=0, prospective_output=None,
                future_production_window=None, fresh_resource_qualification_required=True, **handoff_module().FLAGS)


def handoff_module():return load(HANDOFF_SOURCE,'_successor_historical_handoff')
def library():return load(CONTROLLER_LIBRARY,'_successor_frozen_controller')
def bound(ref,maximum=4*MIB):return handoff_module().bound(ref,maximum)
def parse(raw):return handoff_module().parse(raw)
def read_bytes(path,maximum):return handoff_module().read_bytes(path,maximum)
def certificate_writer_closed(ctx,cert):return handoff_module().certificate_writer_closed(ctx,cert)
def counts_digest(value):return handoff_module().counts_digest(value)
def digest(value):return handoff_module().digest(value)
def scope(*args):return handoff_module().scope(*args)
ACCEPTANCE=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211/scripts/accept_gefs_bounded_metadata_clock.py',bytes=28762,sha256='e82e411fdf95a16b634696cd9c6cf150889e242633ab7a0c58cfc647dd65f417')
AUTHORITY=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211/docs/model_audit/gefs_metadata_clock_acceptance_authority_20261211.json',bytes=1650,sha256='68151787fe9d1b199774d6befc26a714747ddb6d6cffb16fd5129c27153d8e02')

def output_path(number):
    need(type(number) is int and 1<=number<=7,'Exact finite successor batch ordinal required')
    return META/('run=metadata_capacity_r01_batch%02d'%number)

def registry(prior_runs,output):
    """Three frozen physical runs plus a contiguous prefix of seven exact runs."""
    original={str(Path(r['directory'])) for r in prior_runs}|{str(output)}
    observed={str(p) for p in META.glob('run=*')}
    successors={str(output_path(i)) for i in range(1,8)}
    need(original<=observed and observed<=original|successors,'Unknown or missing metadata run')
    indices=[i for i in range(1,8) if str(output_path(i)) in observed]
    need(indices==list(range(1,len(indices)+1)),'Successor physical registry has a gap')
    for text in observed:
        p=Path(text);s=p.lstat()
        need(p==p.resolve() and stat.S_ISDIR(s.st_mode),'Aliased metadata directory')
    expected={str(Path(p)/'requests.jsonl') for p in observed}
    actual={str(p) for p in META.rglob('requests.jsonl')}
    need(actual==expected,'Unknown, nested or missing metadata ledger')
    for text in actual:
        p=Path(text);s=p.lstat()
        need(p==p.resolve() and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'Aliased metadata ledger')
    return len(indices)

def evidence_refs(value):
    if isinstance(value,dict):
        if set(value)=={'path','bytes','sha256'}:yield value
        else:
            for child in value.values():yield from evidence_refs(child)
    elif isinstance(value,list):
        for child in value:yield from evidence_refs(child)

def stamps(refs):
    result={}
    for ref in refs:
        p=Path(ref['path']);s=p.lstat()
        need(p==p.resolve() and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'Immutable evidence aliased')
        result[str(p)]=_stat(s)
    return result

def baseline():
    """Cold full historical replay; hot immutable witnesses plus live closure."""
    global _BASELINE_CACHE
    ctx=handoff_module().context()
    saved=read(HANDOFF);ref=identity(HANDOFF)
    if _BASELINE_CACHE is None:
        actual=_baseline_replay(ctx)
        need(actual==saved,'Counted closed handoff does not reproduce historical evidence')
        refs=list(evidence_refs(saved))+list(evidence_refs(ctx.producer))+list(evidence_refs(ctx.plan))
        refs+=ctx.manifest['closed_evidence']+[HANDOFF_SOURCE,CONTROLLER_LIBRARY,ACCEPTANCE,AUTHORITY,ref]
        for run in saved['prior_runs']:
            receipt=parse(bound(run['receipt']))
            refs.extend(evidence_refs(receipt))
            for parent in receipt.get('parent_results',{}).values():refs.extend(evidence_refs(parse(bound(parent))))
        # References have already passed the frozen full replay. The retained
        # ctime/inode witnesses invalidate on any immutable later rewrite.
        _BASELINE_CACHE=(saved,ref,stamps(refs))
    value,original,witnesses=_BASELINE_CACHE
    need(value==saved and original==ref,'Closed handoff identity changed')
    for text,expected in witnesses.items():
        p=Path(text);need(p==p.resolve() and _stat(p.lstat())==expected,'Historical immutable evidence changed')
    need(ctx.a.closed_producers(ctx.plan)['all_closed'],'Historical producer is active')
    need(certificate_writer_closed(ctx,parse(bound(saved['acceptance']))),'Historical acceptance writer active')
    registry(saved['prior_runs'][:2],ctx.a.OUTPUT)
    return ctx,value

def task_row(value):return value.get('row',value)
def query_domain(rows):return library().query_domain(rows)
def mode(row):return library().mode(row)

def partition(rows):
    need(len(rows)==823 and Counter(mode(r) for r in rows)=={'both_missing':819,'head_only':4},
        'Exact823-parent two-mode residual scope required')
    first=[r for name in ('both_missing','head_only') for r in [x for x in rows if mode(x)==name][:4]]
    keys=[task_row(r)['task']['source_key'] for r in rows]
    chosen={task_row(r)['task']['source_key'] for r in first}
    need(len(set(keys))==823 and len(chosen)==8,'Unique first-eight available-mode sample required')
    ordered=first+[r for r in rows if task_row(r)['task']['source_key'] not in chosen]
    batches=[ordered[i:i+128] for i in range(0,len(ordered),128)]
    need([len(b) for b in batches]==[128]*6+[55]
        and [len(query_domain(b)) for b in batches]==[252,256,256,256,256,256,110],
        'Seven disjoint finite batch/query counts differ')
    need(len(set.union(*(set(query_domain(b)) for b in batches)))==1642,'Overlapping successor query domain')
    return batches

def rows_for(ctx,handoff):
    remaining=handoff['remaining'];indices=remaining['remaining_row_indices']
    need(remaining['row_index_basis']=='predecessor_manifest.remaining_rows_zero_based'
        and all(type(i) is int and 0<=i<951 for i in indices) and len(set(indices))==823,'Invalid handoff row indices')
    rows=[ctx.manifest['remaining_rows'][i] for i in indices]
    need(digest([r['task']['source_key'] for r in rows])==remaining['remaining_keys_sha256'],'Residual parent digest differs')
    return rows

R02_CONTROL=ROOT/'monitor/metadata_successor_r02'
R02_SOURCE=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_successor_r02_controller_20261211/scripts/continue_gefs_successor_metadata.py',bytes=77328,sha256='e4261721716ddaadbe384bd3bc1673969c928bebee5ca734c24092750b97b2a2')
R02_WRAPPER=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_successor_repair_20261211/scripts/supervise_gefs_successor_parent.py',bytes=10179,sha256='01c65d049dac3ccd257a610d372330ea1f96c25a6f67d0ebe14175356b1c21f7')
R02_CONTROLS={
'plan.json':(21927,'368a50f7c63ddd9fecd188c2596ebb6f342bf9595246f52477a8335bd06db8f2'),
'qualification.authority.json':(7748,'bb4a76f1447ed040c2b336d835074450e691760ee40a1ad865db04cac298caca'),
'qualification.child.intent.json':(1183,'170bd77490a5f4a216a5e33423f976613257eeecb618de3efdfb91a7a762a65b'),
'qualification.child.launch.json':(1230,'554cd64c2150ea0531ebf4d26b955276d882395de84551b755ccce4b22516056'),
'qualification.outer.cleanup.json':(3836,'17aa3c31bb9d62f76fca9b8e876ce50c5b0ac6c4671bf22a67f6e37487d179c5'),
'qualification.outer.intent.json':(1925,'472bb5df33953d636a1914b2c204d78550f1628748375f5cb0bcc97d2caeb9b7'),
'qualification.outer.launch.json':(1662,'ccb93af9b0d791e48ec5f0b23936253fcdcda015e66b584b66c5a4ee726bfc41'),
'qualification.outer.stderr.bin':(0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
'qualification.parent.receipt.json':(9356,'aede189c6bb10aff8acae417de482f77d143459203cc2e483e42a940fcf6b05e'),
'qualification.parent.started.json':(1575,'ca88b5644364b0c79a34f54fc784ad54c3b5dc48aa602a584af6c74dc691c956'),
'resource.authorization.json':(11037,'d0c0862ab41bc5f59041c81131d58b7b3bcca6298b4d920949e4f410aa2deda9')}


def closed_r02_qualification():
    """Preserve the second failed offline child; it supplies no qualification."""
    need({p.name for p in R02_CONTROL.iterdir()}==set(R02_CONTROLS),
        'Prior r02 controls changed or an unregistered retry appeared')
    refs={name:dict(path=str(R02_CONTROL/name),bytes=size,sha256=sha)
        for name,(size,sha) in R02_CONTROLS.items()}
    for ref in refs.values():checked(ref)
    checked(R02_SOURCE);checked(R02_WRAPPER)
    p=read(refs['plan.json']['path']);a=read(refs['qualification.authority.json']['path'])
    sources=[R02_SOURCE,R02_WRAPPER,p['sources']['resources'],p['sources']['inventory']]
    for ref in sources:checked(ref)
    need(p['source']==p['sources']['controller']==R02_SOURCE and p['runtime']==str(R02_CONTROL)
        and a['source']==R02_SOURCE and a['mode']=='qualification' and a['plan']==refs['plan.json']
        and a['qualification'] is None and a['timing_assessment'] is None
        and a['resource_authority']==refs['resource.authorization.json'] and typed_flags(p) and typed_flags(a),
        'Prior r02 source/qualification authority lineage changed')
    launch=read(refs['qualification.child.launch.json']['path'])
    outer=read(refs['qualification.outer.launch.json']['path'])
    intent=read(refs['qualification.outer.intent.json']['path'])
    parent=read(refs['qualification.parent.receipt.json']['path'])
    cleanup=read(refs['qualification.outer.cleanup.json']['path'])
    need(parent['kind']==cleanup['kind']=='gefs_preallocated_successor_cleanup_v1'
        and parent['status']==cleanup['status']=='HOLD' and parent['new_work_authorized'] is False
        and cleanup['new_work_authorized'] is False and type(parent['scientific_HTTP_requests']) is int
        and parent['scientific_HTTP_requests']==0 and type(cleanup['scientific_HTTP_requests']) is int
        and cleanup['scientific_HTTP_requests']==0,'Prior r02 cleanup must retain zero-HTTP HOLD')
    detail=parent['detail'];exit_value=detail['child_failure_diagnostic']['exit'];failure=detail['child_failure_diagnostic']
    need(detail['source']==R02_SOURCE and detail['authority']==refs['qualification.authority.json']
        and detail['status']=='HOLD_INDEPENDENT_REVIEW' and detail['completed_batch_numbers']==[] and typed_flags(detail)
        and failure['diagnostic'] is None and failure['publication_error']==dict(type='ValueError',
            message='Dynamic unused-capacity free-space reserve does not fit')
        and exit_value['child']==launch and type(exit_value['exit_code']) is int and exit_value['exit_code']==1
        and exit_value['stop_reason'] is None,'Prior r02 child failure/cleanup lineage changed')
    raw=base64.b64decode(failure['stderr_prefix_base64'],validate=True)
    need(type(failure['stderr_observed_bytes']) is int and failure['stderr_observed_bytes']==2130
        and type(failure['stderr_retained_bytes']) is int and failure['stderr_retained_bytes']==len(raw)==2130
        and hashlib.sha256(raw).hexdigest()==failure['stderr_retained_sha256']=='30717e4cf802e6339280b4cd2b34c61cc7f9460d0c1ae26441254da342ce335b'
        and b"ValueError: Dynamic unused-capacity free-space reserve does not fit\n"==raw.splitlines(keepends=True)[-1]
        and b'guard(512*1024);output.mkdir()' in raw,'Complete prior r02 pre-fixture stderr changed')
    terminal=cleanup['detail']
    need(terminal['source']==R02_SOURCE and terminal['supervisor_source']==R02_WRAPPER
        and terminal['parent']==outer and terminal['mode']=='qualification' and terminal['status']=='HOLD_EXIT_PUBLICATION'
        and type(terminal['exit_code']) is int and terminal['exit_code']==2
        and terminal['publication_error']=='Dynamic unused-capacity free-space reserve does not fit'
        and terminal['retained_stderr']==refs['qualification.outer.stderr.bin'],
        'Prior r02 outer failure/zero-stderr lineage changed')
    interpreter=a['python_executable'];authority=refs['qualification.authority.json']
    expected=[('child',launch['pid'],launch['start_ticks'],[interpreter,'-B',R02_SOURCE['path'],'--authority',authority['path'],'--qualify-child']),
        ('parent',outer['pid'],outer['start_ticks'],[interpreter,'-B',R02_SOURCE['path'],'--run','--authority',authority['path']]),
        ('outer',intent['process']['pid'],intent['process']['start_ticks'],[interpreter,'-B',R02_WRAPPER['path'],'--authority',authority['path']])]
    need(launch['source']==outer['source']==R02_SOURCE and launch['authority']==outer['authority']==authority
        and launch['qualification_only'] is True and launch['batch_number'] is None
        and outer['supervisor_source']==intent['supervisor_source']==R02_WRAPPER
        and launch['command']==expected[0][3] and outer['command']==expected[1][3]
        and intent['process']['argv']==expected[2][3],'Prior r02 process commands changed')
    closed=[]
    for label,pid,ticks,command in expected:
        need(type(pid) is int and type(ticks) is int,'Integer historical owner witness required')
        actual=process_identity(pid);alive=actual.get('alive') and actual.get('start_ticks')==ticks
        if alive:need(actual['argv']==command,'Prior r02 live owner command changed')
        need(not alive,'Prior r02 producer is still active')
        closed.append(dict(label=label,pid=pid,start_ticks=ticks,closed=True))
    need(not any((META/('run=successor_metadata_r02_batch%02d'%i)).exists() for i in range(1,8)),
        'Prior r02 real output appeared; zero-HTTP history invalid')
    for ref in [*refs.values(),*sources]:checked(ref)
    return dict(kind='gefs_preserved_r02_pre_fixture_resource_failure_v1',status='HOLD_PRESERVED_NOT_QUALIFIED',
        controls=refs,sources=sources,closed_processes=closed,failed_qualification_children=1,
        qualification_PASS=False,HTTP_requests=0,default_resource_constructor_completed=True,
        fixture_function_entered=True,fixture_directory_created=False,local_transport_started=False,
        fixture_HTTP_requests=0,production_started=False,
        original_stderr_complete=True,old_allowances_reset=False,
        error='Dynamic unused-capacity free-space reserve does not fit')


def _plan_value(root_plan,resources_source,inventory_source):
    need(identity(Path(root_plan).resolve())==ROOT_PLAN_REF,'Exact authorized prospective root plan required')
    need(Path(resources_source)==RESOURCE_SOURCE and Path(inventory_source)==INVENTORY_SOURCE,'Exact new helper/inventory sources required')
    ctx,handoff=baseline();rows=rows_for(ctx,handoff);batches=partition(rows)
    source=identity(Path(__file__).resolve());p=ctx.producer
    sources=dict(p['sources'],controller=source,resources=identity(Path(resources_source).resolve()),
        inventory=identity(Path(inventory_source).resolve()),historical_handoff=HANDOFF_SOURCE,
        controller_library=CONTROLLER_LIBRARY,acceptance=ACCEPTANCE)
    sources.pop('bounded_resources',None)
    resource_module=load(sources['resources'],'_successor_resources')
    prior_failed=resource_module.failed_r01_qualification()
    prior_closed_r02=closed_r02_qualification()
    index={r['task']['source_key']:i for i,r in enumerate(rows)}
    return dict(prior_failed_qualification=prior_failed,prior_closed_r02_qualification=prior_closed_r02,
        prior_failed_successor_children=2,
        total_successor_lineage_ceiling=10,original_bounded_children=3,total_lineage_ceiling=13,kind='gefs_certificate_aware_successor_plan_v1',source=source,
        root_plan=identity(Path(root_plan).resolve()),sources=sources,handoff=identity(HANDOFF),
        metadata_plan=p['metadata_plan'],resource_manifest=p['resource_manifest'],
        consumer_authorization=p['consumer_authorization'],old_authority=p['old_authority'],
        runtime=str(CONTROL),review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),
        batch_row_indices=[[index[r['task']['source_key']] for r in b] for b in batches],
        batch_parent_counts=[len(b) for b in batches],batch_query_counts=[len(query_domain(b)) for b in batches],
        inherited_costs={k:handoff['inherited_costs'][k] for k in ('attempts','body','header')},
        original_verified_parents=137,remaining_parents=823,remaining_queries=1642,
        maximum_production_children=7,maximum_qualification_children=1,maximum_total_children=8,
        per_child_acquisition_seconds=7200,per_child_outer_seconds=7500,launch_runway_seconds=7530,
        caps=dict(attempts=1896,body=128*MIB,header=32*MIB,retained=24*MIB,monitor=4*MIB,
            ancillary=88*MIB,aggregate_ancillary=256*MIB,supplement=24*MIB),
        retries_authorized=False,qualification_grants_production=False,**FLAGS)

def prepare(root_plan,resources_source=RESOURCE_SOURCE,inventory_source=INVENTORY_SOURCE):
    need(not any(output_path(i).exists() for i in range(1,8)),'Prospective plan must precede successor outputs')
    return _plan_value(root_plan,resources_source,inventory_source)

def same(left,right):
    return json.dumps(left,sort_keys=True,separators=(',',':'),allow_nan=False)==json.dumps(right,sort_keys=True,separators=(',',':'),allow_nan=False)

def resources(p):
    module=load(p['sources']['resources'],'_successor_resources')
    key=(p['sources']['resources']['path'],p['sources']['resources']['sha256'])
    if key not in _HELPERS:_HELPERS[key]=module.make_helper()
    helper=_HELPERS[key]
    need(helper.ROOT==ROOT and helper.AUTHORITY.parent==CONTROL and helper.EXPIRES==EXPIRY.isoformat(),
        'Prospective exact resource namespace/expiry differs')
    return helper

def save(p,path,value,*,cleanup=False):
    need(Path(path).parent==CONTROL,'Compact successor controls confined to exact namespace')
    raw=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=128*1024,'Successor compact control exceeds128KiB')
    helper=resources(p)
    return helper.cleanup_save(path,value,packet='monitor') if cleanup else helper.save(path,value,packet='monitor')

def make_authority(plan_path,*,mode='qualification',qualification=None,timing=None,storage=None):
    p=read(plan_path);need(mode in ('qualification','production'),'Explicit authority mode required')
    if mode=='production':
        qualification_proof(p,qualification,require_parent_closed=True);validate_timing(p,timing);validate_storage(p,storage,qualification)
    else:need(qualification is None and timing is None and storage is None,'Qualification authority has no production permission')
    return dict(kind='gefs_successor_execution_authority_v1',source=identity(Path(__file__).resolve()),
        plan=identity(plan_path),mode=mode,qualification=qualification,timing_assessment=timing,storage_assessment=storage,resource_authority=identity(resources(p).AUTHORITY),
        python_executable=sys.executable,review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),
        maximum_total_children=8,maximum_production_children=7,maximum_qualification_children=1,
        prior_failed_qualification=p['prior_failed_qualification'],prior_closed_r02_qualification=p['prior_closed_r02_qualification'],
        prior_failed_successor_children=2,
        total_successor_lineage_ceiling=10,original_bounded_children=3,total_lineage_ceiling=13,
        runtime=str(CONTROL),**FLAGS)

def validate(authority_path,*,cleanup=False):
    a=read(authority_path);p=read(checked(a['plan']))
    need(Path(authority_path)==CONTROL/('qualification.authority.json' if a['mode']=='qualification' else 'production.authority.json'),
        'Exact explicit successor authority path required')
    need(same(a,make_authority(Path(a['plan']['path']),mode=a['mode'],qualification=a['qualification'],timing=a['timing_assessment'],storage=a['storage_assessment'])),
        'Exact semantic successor authority required')
    need(same(p,_plan_value(Path(p['root_plan']['path']),RESOURCE_SOURCE,INVENTORY_SOURCE)),
        'Successor plan differs from exact source-bound prospective specification')
    if not cleanup:need(now()<REVIEW and now()<EXPIRY,'Prospective review/expiry reached')
    helper=resources(p)
    if not cleanup:helper.validate_authority(read(helper.AUTHORITY),now())
    return a,p


def batch_rows(ctx,h,p,number):
    rows=rows_for(ctx,h)
    return [rows[i] for i in p['batch_row_indices'][number-1]]


def audit_records(p,rows,refs,ledger):
    return handoff_module().acceptor().audit_records(p,rows,refs,Path(ledger),REVIEW,EXPIRY)


def check_receipt(p,a,authority_path,number,spend):
    output=output_path(number);r=read(output/'receipt.json')
    ctx,h=baseline();worker=load(p['sources']['worker'],'_successor_worker')
    need(r['kind']=='rolling_gefs_metadata_inventory_receipt' and r['status']=='phase_complete' and r['error'] is None
        and r['source']==r['frozen_library_source']==p['sources']['worker']
        and r['producing_source']==r['adapter_source']==p['source'] and r['authority']==identity(authority_path)
        and r['candidate_plan']==a['plan'] and r['plan']==p['metadata_plan']
        and r['handoff']==p['handoff'] and r['batch_number']==number and type(r['batch_number']) is int
        and type(r['cpu_limit_seconds']) is int and r['cpu_limit_seconds']==7200
        and r['native_download_authorized'] is False and typed_flags(r) and typed_flags(r,worker.FLAGS),
        'Successor receipt lineage/status/typed permissions differ')
    need(r['ledger']==identity(output/'requests.jsonl'),'Exact successor closed ledger differs')
    launch=read(CONTROL/('batch%02d.launch.json'%number));exit_value=read(CONTROL/('batch%02d.exit.json'%number))
    command=[sys.executable,'-B',str(Path(__file__).resolve()),'--authority',str(authority_path),'--batch-child',str(number)]
    need(launch['source']==p['source'] and launch['authority']==identity(authority_path)
        and launch['qualification_only'] is False and type(launch['batch_number']) is int and launch['batch_number']==number
        and launch['command']==command and type(launch['pid']) is int and type(launch['start_ticks']) is int,
        'Closed batch launch lineage differs')
    need(exit_value['source']==p['source'] and exit_value['authority']==identity(authority_path)
        and exit_value['child']==launch and exit_value['qualification_only'] is False
        and type(exit_value['batch_number']) is int and exit_value['batch_number']==number
        and type(exit_value['exit_code']) is int and exit_value['exit_code']==0 and exit_value['stop_reason'] is None,
        'Closed batch requires successful exact supervised exit')
    actual=process_identity(launch['pid'])
    need(not(actual.get('alive') and actual.get('start_ticks')==launch['start_ticks']),'Prior batch producer is still active')

    proof=audit_records(p,batch_rows(ctx,h,p,number),r['parent_results'],output/'requests.jsonl');t=proof['totals']
    for k,v in dict(new_attempts=t['attempts'],body_bytes=t['body'],header_bytes=t['header'],
        uncertain_body_bytes=0,uncertain_header_bytes=0,cumulative_metadata_attempts=spend['attempts']+t['attempts'],
        cumulative_metadata_body_bytes=spend['body_bytes']+t['body'],
        cumulative_metadata_header_bytes=spend['header_bytes']+t['header']).items():
        need(type(r.get(k)) is int and r[k]==v,'Successor typed costs differ from settled ledger')
    need(t['attempts']==p['batch_query_counts'][number-1] and t['uncertain_body']==t['uncertain_header']==0,
        'Successor query count/settlement differs')
    return r,proof


def prior_state(p,a,authority_path,*,current=None,replay=True):
    """Full older proof plus every physical metadata ledger exactly once."""
    ctx,h=baseline();worker=load(p['sources']['worker'],'_successor_worker')
    registry(h['prior_runs'][:2],ctx.a.OUTPUT)
    historical=worker.ancestry_counts(h['full_ancestry']['ledger_refs']) if replay else Counter()
    spent=set();spend=dict(attempts=0,body_bytes=0,header_bytes=0,attempt_keys=spent);previous={}
    for run in h['prior_runs']:
        ledger=checked(run['ledger']);t,queries,_=ctx.a.audit_metadata_ledger(ledger,
            datetime.fromisoformat(ctx.grant['review_utc']),datetime.fromisoformat(ctx.grant['expires_utc']))
        counts=worker.request_events(ledger.read_bytes());expected=Counter({worker.exact(*q):1 for q in queries})
        need(counts==expected and not spent.intersection(counts),'Prior metadata query alias/duplicate')
        historical.update(counts);spent.update(counts)
        spend['attempts']+=t['attempts'];spend['body_bytes']+=t['body'];spend['header_bytes']+=t['header']
        receipt=read(checked(run['receipt']))
        for key,ref in receipt['parent_results'].items():
            need(key not in previous,'Duplicate historical completed parent');previous[key]=ref
    need({k:spend[k] for k in ('attempts','body_bytes','header_bytes')}==dict(attempts=254,body_bytes=h['inherited_costs']['body'],header_bytes=h['inherited_costs']['header'])
        and len(spent)==254 and len(previous)==137,'All three prior runs must be inherited once')
    if replay:need(len(historical)==h['full_ancestry']['distinct_keys'] and sum(historical.values())==h['full_ancestry']['attempts']
        and counts_digest(historical)==h['full_ancestry']['counts_sha256'],'Full lifetime ancestry differs from closed handoff')
    closed=[]
    for number in range(1,8):
        output=output_path(number)
        if not output.exists():
            need(current is None or number==current,'Missing earlier successor batch')
            break
        if number==current:
            need(not(output/'receipt.json').exists(),'Current batch is single-use, never resumed')
            break
        r,proof=check_receipt(p,a,authority_path,number,spend)
        counts=worker.request_events((output/'requests.jsonl').read_bytes())
        expected=Counter({worker.exact(*q):1 for q in query_domain(batch_rows(ctx,h,p,number))})
        need(counts==expected and not spent.intersection(counts),'Closed successor aliases/repeats a prior query')
        historical.update(counts);spent.update(counts)
        t=proof['totals'];spend['attempts']+=t['attempts'];spend['body_bytes']+=t['body'];spend['header_bytes']+=t['header']
        for key,ref in r['parent_results'].items():need(key not in previous,'Duplicate completed successor parent');previous[key]=ref
        closed.append(number)
    need(spend['attempts']<=1896 and spend['body_bytes']<=128*MIB and spend['header_bytes']<=32*MIB,
        'Inherited metadata cumulative ceilings exceeded')
    return worker,historical,spend,previous,closed


def setup(p,number):
    ctx,h=baseline();worker=load(p['sources']['worker'],'_successor_worker')
    manifest=library().read_resource_manifest(p['resource_manifest'])
    consumer=read(checked(p['consumer_authorization']));base=read(checked(p['old_authority']))
    additions=sorted(set(base['additional_preparation_roots']+[str(ROOT),str(BASE/'gefs_503_index_recovery_20261210_r01'),
        str(BASE/'terminal_reconciliation_20261210_r01')]))
    profile=dict(runtime=manifest['runtime'],output_root=str(output_path(number)),additional_retention_roots=additions,
        additional_ancillary_roots=additions,additional_summary_roots=[],maximum_output_bytes=24*MIB)
    return worker,manifest,consumer,profile

@contextmanager
def guarded_session(authority_path,p,worker,manifest,consumer,profile):
    helper=resources(p);engine=load(p['sources']['inventory'],'_successor_default_inventory')
    with ownership(worker,manifest,lambda incoming=0:need(False,'Existing original owner lock required')):
        with helper.packet_lock():
            session=engine.Resources(helper,manifest,consumer,profile,_OWNED_FAMILY,
                dynamic_roots=[CONTROL,Path(profile['output_root'])],review_utc=REVIEW)
        yield session


def guard_factory(authority_path,p,session,*,deadline=None):
    if not hasattr(session,'complete_guard_seconds'):session.complete_guard_seconds=[]
    def guard(incoming=0):
        started=time.monotonic()
        try:
            validate(authority_path)
            with resources(p).packet_lock():result=session.guard(incoming)
            need(now()<REVIEW and now()<EXPIRY,'Prospective review/expiry reached during resource check')
            if deadline is not None:need(time.monotonic()+30<deadline,'Acquisition deadline reached during resource check')
            return result
        finally:session.complete_guard_seconds.append(time.monotonic()-started)
    return guard


def save_owned(p,path,value,session,authority_path,*,deadline=None):
    need(Path(path).parent==CONTROL and _OWNED_FAMILY is not None,'Owned exact compact publication required')
    raw=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode();need(len(raw)<=128*1024,'Compact control exceeds128KiB')
    validate(authority_path);helper=resources(p)
    with helper.packet_lock():
        session.guard(incoming=len(raw),packet_incoming=len(raw))
        need(now()<REVIEW and now()<EXPIRY,'Owned publication reached review/expiry')
        if deadline is not None:need(time.monotonic()+30<deadline,'Owned publication reached acquisition deadline')
        with Path(path).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return identity(path)

def one_pass_budget(worker,domain,output,historical,spend,guard,maximum,deadline):
    return library().one_pass_budget(worker,domain,output,historical,spend,guard,maximum,deadline)


def project(worker,historical,spend,rows):
    domain=query_domain(rows)
    for method,url in domain:
        key=worker.exact(method,url)
        need(type(historical[key]) is int and 0<=historical[key]<2 and key not in spend['attempt_keys'],
            'Previously spent or exhausted successor query cannot be retried')
    projection=Counter({worker.exact(method,url):historical[worker.exact(method,url)] for method,url in domain})
    proof=dict(full_key_count=len(historical),full_attempts=sum(historical.values()),
        full_counts_sha256=counts_digest(historical),projected_key_count=len(projection),
        projected_counts_sha256=counts_digest(projection),exact_registered_queries_only=True,
        full_ancestry_replayed_before_projection=True)
    historical.clear();gc.collect()
    return projection,domain,proof


def offline_fixture(p,worker,rows,output,historical,spend,domain,guard,deadline):
    started=time.monotonic();ctx,_=baseline();diagnosis=ctx.c.old_role(ctx.producer).legacy().diagnosis
    selector=load(p['sources']['selector'],'_successor_selector')
    adapter=load(p['sources']['legacy_adapter'],'_successor_capture')
    compatibility=load(p['sources']['role_compatibility'],'_successor_role')
    proxy=CompatibleWorker(worker,compatibility)
    guard(512*1024);output.mkdir();(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch()
    requests={}
    for row in rows:
        item=row['task'];payload=row['index_payload']
        raw=checked(payload).read_bytes() if payload is not None else diagnosis.fixture_index(item)
        if row['parent'] is None:
            offsets=[int(line.split(b':',2)[1]) for line in raw.splitlines()]
            size=max(offsets)+1024*1024 if payload is not None else 150
            requests['HEAD',item['url']]=diagnosis.http_fixture(b'',size)
        if payload is None:
            requests['GET',item['url']+'.idx']=diagnosis.http_fixture(raw,len(raw)).replace(
                b'"offline-fixture"',('"'+hashlib.md5(raw).hexdigest()+'"').encode())
    need(set(requests)==set(domain),'Offline transport differs from exact registered request domain')
    budget=one_pass_budget(worker,domain,output,historical,spend,guard,len(domain),deadline)
    transport=diagnosis.fixture_transport(worker,requests);refs={}
    for row in rows:
        refs[row['task']['source_key']]=adapter.capture_parent(proxy,selector,row,output,budget,transport,guard)
    guard(512*1024);guard(65536)
    proof=audit_records(p,rows,refs,budget.ledger)
    need(budget.new==len(domain) and budget.uncertain_body==budget.uncertain_header==0,'Fixture must settle every exact query')
    return dict(parents=len(rows),modes=dict(Counter(mode(r) for r in rows)),
        simulated_wire_attempts=budget.new,simulated_body_bytes=budget.body,simulated_header_bytes=budget.header,
        scientific_evidence=False,independent_audit=proof,wall_seconds=time.monotonic()-started)


def failure_fixture(p,worker,row,root,spend,guard,deadline):
    """Local503 settlement must stop without a retry or a later batch."""
    ctx,_=baseline();diagnosis=ctx.c.old_role(ctx.producer).legacy().diagnosis
    root.mkdir();(root/'requests.jsonl').touch()
    query=('GET',row['task']['url']+'.idx');domain=frozenset([query])
    b=one_pass_budget(worker,domain,root,Counter(),spend,guard,1,deadline)
    response=b'HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'
    transport=diagnosis.fixture_transport(worker,{query:response})
    caught=None
    try:transport(*query,b)
    except Exception as e:caught=dict(type=type(e).__name__,message=str(e))
    need(caught is not None and b.new==1,'Failed offline query must stop after one attempt')
    before=identity(b.ledger)
    try:transport(*query,b)
    except ValueError:pass
    else:need(False,'A failed exact query must not be retried')
    need(identity(b.ledger)==before,'Retry refusal must precede ledger/wire/guard')
    t,queries,responses=ctx.a.audit_metadata_ledger(b.ledger,REVIEW,EXPIRY)
    need(t['attempts']==1 and t['uncertain_body']==128*1024 and t['uncertain_header']==0 and len(responses)==1
        and next(iter(responses.values()))['status']==503,'Failed503 ledger must be settled and independently auditable')
    return dict(status='PASS_STOP_WITHOUT_RETRY_OR_NEXT_BATCH',simulated_attempts=1,
        exact_refusal_before_second_query=True,settled_503=True,conservative_uncertain_body_bytes=t['uncertain_body'],
        uncertain_result_never_accepted=True,error=caught,scientific_evidence=False)


def qualification_proof(p,ref,*,require_parent_closed=False):
    need(ref is not None and ref['path']==str(CONTROL/'qualification.json'),'Exact offline qualification report required')
    q=read(checked(ref))
    need(q['kind']=='gefs_successor_offline_qualification_v1' and q['status']=='PASS_REAL_GUARDS_AVAILABLE_MODES_AND_FAILURE'
        and q['source']==p['source'] and q['plan']==identity(CONTROL/'plan.json')
        and q['authority']==identity(CONTROL/'qualification.authority.json') and q['handoff']==p['handoff']
        and q['cpu_limit_seconds']==1800 and type(q['cpu_limit_seconds']) is int
        and q['address_space_limit_bytes']==512*MIB and type(q['address_space_limit_bytes']) is int
        and q['network_requests']==0 and type(q['network_requests']) is int
        and q['network_connect_audit_forbidden'] is True and q['real_resource_guard_callback_executed'] is True
        and q['fixture']['parents']==8 and type(q['fixture']['parents']) is int
        and same(q['fixture']['modes'],dict(both_missing=4,head_only=4))
        and q['fixture']['simulated_wire_attempts']==12 and type(q['fixture']['simulated_wire_attempts']) is int
        and q['failure_fixture']['status']=='PASS_STOP_WITHOUT_RETRY_OR_NEXT_BATCH'
        and q['failure_fixture']['simulated_attempts']==1 and type(q['failure_fixture']['simulated_attempts']) is int
        and type(q['failure_fixture']['conservative_uncertain_body_bytes']) is int
        and q['failure_fixture']['conservative_uncertain_body_bytes']==128*1024
        and q['failure_fixture']['uncertain_result_never_accepted'] is True
        and typed_flags(q),'Source-bound512MiB real-guard qualification with strict offline proof required')
    launch=read(CONTROL/'qualification.child.launch.json');exit_value=read(CONTROL/'qualification.child.exit.json')
    expected_command=[sys.executable,'-B',str(Path(__file__).resolve()),'--authority',str(CONTROL/'qualification.authority.json'),'--qualify-child']
    need(launch['source']==p['source'] and launch['authority']==q['authority'] and launch['command']==expected_command
        and launch['qualification_only'] is True and launch['batch_number'] is None
        and q['process']['pid']==launch['pid'] and q['process']['start_ticks']==launch['start_ticks']
        and q['process']['argv']==expected_command,'Qualification actual child launch differs')
    need(exit_value['source']==p['source'] and exit_value['authority']==q['authority'] and exit_value['child']==launch
        and type(exit_value['exit_code']) is int and exit_value['exit_code']==0 and exit_value['stop_reason'] is None
        and exit_value['qualification_only'] is True and exit_value['batch_number'] is None,'Qualification child did not close successfully')
    actual=process_identity(launch['pid'])
    need(not(actual.get('alive') and actual.get('start_ticks')==launch['start_ticks']),'Qualified child is still live')
    if require_parent_closed:
        parent=read(CONTROL/'qualification.parent.started.json');terminal=read(CONTROL/'qualification.parent.receipt.json')
        need(parent['source']==terminal['source']==p['source'] and parent['authority']==terminal['authority']==q['authority']
            and terminal['status']=='QUALIFIED_AWAITING_SEPARATE_PRODUCTION_GRANT'
            and terminal['qualification']==ref and terminal['launch']==launch and typed_flags(terminal),
            'Successful qualification supervisor closure required before production grant')
        actual=process_identity(parent['process']['pid'])
        need(not(actual.get('alive') and actual.get('start_ticks')==parent['process']['start_ticks']),
            'Qualification supervisor is still live')
    return q


def child_admission(authority_path,p,*,qualification_only,number=None):
    slot='qualification.child' if qualification_only else 'batch%02d'%number
    path=CONTROL/(slot+'.launch.json');deadline=time.monotonic()+120
    while not path.exists():
        need(time.monotonic()<deadline and now()<REVIEW,'Finite child launch acknowledgement unavailable')
        time.sleep(.05)
    record=read(path);actual=process_identity(os.getpid())
    need(record['source']==p['source'] and record['authority']==identity(authority_path)
        and record['qualification_only'] is qualification_only and record['batch_number']==number
        and record['pid']==os.getpid() and type(record['pid']) is int
        and record['start_ticks']==actual['start_ticks'] and type(record['start_ticks']) is int
        and record['command']==actual['argv'],'Exact supervisor/current-child PID/start/argv/source required')
    return record


def qualify_phase(authority_path):
    cold_started=time.monotonic()
    need(_OFFLINE_NETWORK_FORBIDDEN is True,'Offline socket/DNS prohibition required')
    a,p=validate(authority_path);need(a['mode']=='qualification','Qualification authority required')
    need(not(CONTROL/'qualification.json').exists() and not any(output_path(i).exists() for i in range(1,8)),
        'Single-use qualification must precede successor acquisition')
    child_admission(authority_path,p,qualification_only=True)
    started=time.monotonic();ctx,h=baseline();rows=batch_rows(ctx,h,p,1)[:8]
    worker,historical,spend,previous,closed=prior_state(p,a,authority_path)
    need(not closed and len(previous)==137,'Qualification inherits exactly137 closed parents')
    projected,domain,projection=project(worker,historical,spend,rows);del historical;gc.collect()
    worker,manifest,consumer,profile=setup(p,1);setup_seconds=time.monotonic()-started
    with guarded_session(authority_path,p,worker,manifest,consumer,profile) as session:
        cold_setup_seconds=time.monotonic()-cold_started
        deadline=time.monotonic()+1800;guard=guard_factory(authority_path,p,session,deadline=deadline)
        with tempfile.TemporaryDirectory(prefix='gefs-successor-offline-',dir='/tmp') as tmp:
            fixture=offline_fixture(p,worker,rows,Path(tmp)/'normal',projected,spend,domain,guard,deadline)
            failure=failure_fixture(p,worker,rows[0],Path(tmp)/'failure',spend,guard,deadline)
        summary=session.qualification_summary();guard_seconds=list(session.complete_guard_seconds)
    elapsed=time.monotonic()-started
    need(time.monotonic()-cold_started+30<2100 and resource.getrlimit(resource.RLIMIT_AS)==(512*MIB,512*MIB)
        and resource.getrlimit(resource.RLIMIT_CPU)==(1800,1800),
        'Qualification must fit same512MiB and2100-second outer bound')
    report=dict(kind='gefs_successor_offline_qualification_v1',status='PASS_REAL_GUARDS_AVAILABLE_MODES_AND_FAILURE',
        source=p['source'],authority=identity(authority_path),plan=a['plan'],handoff=p['handoff'],fixture=fixture,
        failure_fixture=failure,projection=projection,inherited_costs=p['inherited_costs'],resource_checks=summary,
        total_seconds=time.monotonic()-cold_started,setup_and_ancestry_seconds=setup_seconds,cold_setup_seconds=cold_setup_seconds,complete_guard_seconds=guard_seconds,
        complete_guard_calls=len(guard_seconds),publication_not_in_elapsed=True,network_requests=0,
        network_connect_audit_forbidden=True,real_resource_guard_callback_executed=True,
        address_space_limit_bytes=512*MIB,cpu_limit_seconds=1800,process=process_identity(os.getpid()),
        private_fixture_artifacts_removed=True,real_network_latency_measured=False,**FLAGS)
    save(p,CONTROL/'qualification.json',report);return report


def receipt_value(p,a,authority_path,number,budget,spend,complete,status,error,projection):
    worker=load(p['sources']['worker'],'_successor_worker')
    return dict(kind='rolling_gefs_metadata_inventory_receipt',schema_version=1,status=status,error=error,
        source=p['sources']['worker'],frozen_library_source=p['sources']['worker'],producing_source=p['source'],
        adapter_source=p['source'],role_compatibility=p['sources']['role_compatibility'],plan=p['metadata_plan'],
        candidate_plan=a['plan'],authority=identity(authority_path),handoff=p['handoff'],batch_number=number,
        ledger=identity(budget.ledger),new_attempts=budget.new,body_bytes=budget.body,header_bytes=budget.header,
        uncertain_body_bytes=budget.uncertain_body,uncertain_header_bytes=budget.uncertain_header,
        cumulative_metadata_attempts=spend['attempts']+budget.new,
        cumulative_metadata_body_bytes=spend['body_bytes']+budget.body,
        cumulative_metadata_header_bytes=spend['header_bytes']+budget.header,
        inherited_metadata_costs={k:spend[k] for k in ('attempts','body_bytes','header_bytes')},
        historical_ancestry_projection=projection,parent_results=complete,
        previous_complete_parents=137+sum(p['batch_parent_counts'][:number-1]),registered_parents=960,
        native_download_authorized=False,all_960_metadata_complete=number==7 and status=='phase_complete',
        cpu_limit_seconds=7200,finished_utc=now().isoformat(),**{**FLAGS,**worker.FLAGS})


def phase(authority_path,number):
    a,p=validate(authority_path);need(a['mode']=='production','Separate explicit production grant required')
    child_admission(authority_path,p,qualification_only=False,number=number)
    need(now().timestamp()+7530<REVIEW.timestamp(),'Full acquisition and closeout must fit prospective review')
    ctx,h=baseline();rows=batch_rows(ctx,h,p,number)
    worker,historical,spend,previous,closed=prior_state(p,a,authority_path,current=number)
    need(closed==list(range(1,number)),'Every earlier batch must be independently complete before transition')
    projected,domain,projection=project(worker,historical,spend,rows);del historical;gc.collect()
    worker,manifest,consumer,profile=setup(p,number);output=output_path(number)
    with guarded_session(authority_path,p,worker,manifest,consumer,profile) as session:
        guard=guard_factory(authority_path,p,session);need(not output.exists(),'Each successor run is single-use; no restart')
        guard(512*1024);output.mkdir();(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch()
        reserve=output/'cleanup.reserve'
        with reserve.open('xb') as stream:stream.write(bytes(RESERVE));stream.flush();os.fsync(stream.fileno())
        deadline=time.monotonic()+7200;guard=guard_factory(authority_path,p,session,deadline=deadline)
        budget=one_pass_budget(worker,domain,output,projected,spend,guard,len(domain),deadline)
        proxy=CompatibleWorker(worker,load(p['sources']['role_compatibility'],'_successor_role'))
        selector=load(p['sources']['selector'],'_successor_selector');adapter=load(p['sources']['legacy_adapter'],'_successor_capture')
        complete={};status='phase_complete';error=None;sample=8 if number==1 else 4
        try:
            for index,row in enumerate(rows,1):
                key=row['task']['source_key'];need(key not in previous,'Completed parent cannot be recaptured')
                complete[key]=adapter.capture_parent(proxy,selector,row,output,budget,worker.request_once,guard)
                worker.progress(output,budget,status='running',completed_this_wave=index,source_key=key)
                if index==sample:
                    audit=audit_records(p,rows[:sample],complete,budget.ledger)
                    save_owned(p,CONTROL/('batch%02d.sample.audit.json'%number),dict(audit,source=p['source'],
                        authority=identity(authority_path),batch_number=number),session,authority_path,deadline=deadline)
                if index%64==0 or index==len(rows):
                    guard(65536);worker.save(output/('checkpoint.%04d.json'%index),dict(
                        kind='gefs_successor_metadata_checkpoint_v1',source=p['source'],authority=identity(authority_path),
                        batch_number=number,completed_parents=index,planned_parents=len(rows),
                        new_attempts=budget.new,body_bytes=budget.body,header_bytes=budget.header,**FLAGS))
            audit_records(p,rows,complete,budget.ledger)
        except Exception as caught:status,error='HOLD',dict(type=type(caught).__name__,message=str(caught)[:1024])
        receipt=receipt_value(p,a,authority_path,number,budget,spend,complete,status,error,projection)
        try:
            if _TERMINATING:raise MetadataOuterBoundary('Reserved cleanup after outer termination')
            guard(512*1024);pending=output/'receipt.pending.json';worker.save(pending,receipt)
            guard(65536);pending.rename(output/'receipt.json')
        except BaseException as caught:
            fallback=dict(receipt,status='HOLD_CLEANUP_RESOURCE',cleanup_error=str(caught)[:512],
                parent_results={},completed_parent_count=len(complete),historical_ancestry_projection=None)
            raw=(json.dumps(fallback,sort_keys=True)+'\n').encode();need(len(raw)<=RESERVE and reserve.is_file(),'Reserved cleanup required')
            with reserve.open('wb') as stream:stream.truncate(0)
            with (output/'receipt.json').open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            raise
    return receipt


def invoke(authority_path,p,*,qualification_only=False,number=None):
    seconds=2100 if qualification_only else 7500;slot='qualification.child' if qualification_only else 'batch%02d'%number
    need(now().timestamp()+seconds+30<REVIEW.timestamp(),'Finite child and closeout must fit review')
    modeargs=['--qualify-child'] if qualification_only else ['--batch-child',str(number)]
    command=[sys.executable,'-B',str(Path(__file__).resolve()),'--authority',str(authority_path),*modeargs]
    need(not(CONTROL/(slot+'.intent.json')).exists() and not(CONTROL/(slot+'.launch.json')).exists(),
        'Finite child ordinal already used; no automatic restart')
    save(p,CONTROL/(slot+'.intent.json'),dict(kind='gefs_successor_child_intent_v1',source=p['source'],
        authority=identity(authority_path),qualification_only=qualification_only,batch_number=number,
        command=command,created_utc=now().isoformat()))
    need(now().timestamp()+seconds+30<REVIEW.timestamp(),'Runway elapsed during intent publication')
    deadline=time.monotonic()+seconds
    proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,start_new_session=True)
    record=None
    try:
        actual=process_identity(proc.pid);need(actual['exists'] and actual['alive'] and actual['argv']==command,'Exact spawned successor child unavailable')
        record=dict(kind='gefs_successor_child_launch_v1',pid=proc.pid,start_ticks=actual['start_ticks'],
            qualification_only=qualification_only,batch_number=number,source=p['source'],command=command,
            authority=identity(authority_path),started_utc=now().isoformat())
        save(p,CONTROL/(slot+'.launch.json'),record)
    except BaseException:
        stop_owned(proc,record)
        if proc.stderr is not None:proc.stderr.close()
        raise
    code,diagnostic=drain_child(proc,record,deadline)
    exitvalue=dict(kind='gefs_successor_child_exit_v1',source=p['source'],authority=identity(authority_path),
        batch_number=number,qualification_only=qualification_only,exit_code=code,
        stop_reason=diagnostic['stop_reason'],child=record,finished_utc=now().isoformat())
    detail=dict(exit=exitvalue,diagnostic=None,stderr_observed_bytes=diagnostic['stderr_observed_bytes'],
        stderr_retained_bytes=diagnostic['stderr_retained_bytes'],stderr_retained_sha256=diagnostic['stderr_retained_sha256'],
        stderr_prefix_base64=diagnostic['stderr_base64'][:4096],stderr_excerpt=diagnostic['stderr_excerpt'][:2048])
    failed=code!=0 or diagnostic['stop_reason'] is not None
    try:
        save(p,CONTROL/(slot+'.exit.json'),exitvalue)
        if failed:detail['diagnostic']=save(p,CONTROL/(slot+'.diagnostic.json'),diagnostic)
    except Exception as caught:
        detail['publication_error']=dict(type=type(caught).__name__,message=str(caught)[:512])
        raise MetadataChildFailure('Successor child closed; bounded exit/diagnostic publication failed',detail) from caught
    if failed:raise MetadataChildFailure('Finite successor child failed; later batches forbidden',detail)
    return record


def run(authority_path):
    a,p=validate(authority_path);qual=a['mode']=='qualification';prefix='qualification.parent' if qual else 'production.parent'
    need(not(CONTROL/(prefix+'.started.json')).exists() and not(CONTROL/(prefix+'.receipt.json')).exists(),
        'Each finite successor parent has one launch; no automatic restart')
    need(now().timestamp()+(2130 if qual else 7530)<REVIEW.timestamp(),'Finite parent runway unavailable')
    save(p,CONTROL/(prefix+'.started.json'),dict(kind='gefs_successor_parent_started_v1',mode=a['mode'],source=p['source'],
        authority=identity(authority_path),process=process_identity(os.getpid()),started_utc=now().isoformat(),**FLAGS))
    completed=[]
    try:
        if qual:
            launch=invoke(authority_path,p,qualification_only=True)
            qref=identity(CONTROL/'qualification.json');q=qualification_proof(p,qref)
            need(q['process']['pid']==launch['pid'] and q['process']['start_ticks']==launch['start_ticks']
                and q['process']['argv']==launch['command'],'Qualification report actual-child binding differs')
            result=dict(kind='gefs_successor_parent_receipt_v1',status='QUALIFIED_AWAITING_SEPARATE_PRODUCTION_GRANT',
                source=p['source'],authority=identity(authority_path),qualification=qref,launch=launch,new_HTTP_requests=0,**FLAGS)
        else:
            timing=validate_timing(p,a['timing_assessment'])
            need(now().timestamp()+timing['projected_total_seconds']+30<REVIEW.timestamp(),
                'Conservative full campaign projection no longer fits review')
            for number in range(1,8):
                # A closed failure is never a successful normal transition.
                _,_,spend,previous,closed=prior_state(p,a,authority_path)
                need(closed==list(range(1,number)),'Unexpected closed successor sequence; refuse restart/skip')
                launch=invoke(authority_path,p,number=number)
                r,proof=check_receipt(p,a,authority_path,number,spend)
                summary=dict(kind='gefs_successor_batch_closed_v1',source=p['source'],authority=identity(authority_path),
                    batch_number=number,launch=launch,receipt=identity(output_path(number)/'receipt.json'),
                    verified_parents=proof['parents'],new_requests=proof['requests'],
                    cumulative_metadata_attempts=r['cumulative_metadata_attempts'],
                    cumulative_body_bytes=r['cumulative_metadata_body_bytes'],cumulative_header_bytes=r['cumulative_metadata_header_bytes'],
                    uncertainty_bytes=0,finished_utc=now().isoformat(),**FLAGS)
                save(p,CONTROL/('batch%02d.closed.json'%number),summary);completed.append(summary)
            _,_,spend,previous,closed=prior_state(p,a,authority_path)
            need(closed==list(range(1,8)) and len(previous)==960 and spend['attempts']==1896,
                'Full960-parent closeout and1896 charged queries required')
            result=dict(kind='gefs_successor_parent_receipt_v1',status='ALL_960_METADATA_COMPLETE_NOT_SOURCE_ADOPTION',
                source=p['source'],authority=identity(authority_path),completed_batches=completed,
                verified_parents=960,new_queries=1642,cumulative_queries=1896,
                cumulative_body_bytes=spend['body_bytes'],cumulative_header_bytes=spend['header_bytes'],**FLAGS)
        save(p,CONTROL/(prefix+'.receipt.json'),result);return result
    except Exception as caught:
        result=dict(kind='gefs_successor_parent_receipt_v1',status='HOLD_INDEPENDENT_REVIEW',source=p['source'],
            authority=identity(authority_path),completed_batch_numbers=[r['batch_number'] for r in completed],
            error_type=type(caught).__name__,error=str(caught)[:1500],
            child_failure_diagnostic=getattr(caught,'child_failure_diagnostic',None),finished_utc=now().isoformat(),**FLAGS)
        save(p,CONTROL/(prefix+'.receipt.json'),result,cleanup=True);return result


def nearest_rank(values,probability):
    need(values and 0<probability<=1 and all(type(v) in (int,float) and not isinstance(v,bool)
        and math.isfinite(v) and v>=0 for v in values),'Finite nonnegative timing observations required')
    return sorted(values)[math.ceil(probability*len(values))-1]


def request_durations(ledger):
    pending={};values={'HEAD':[],'GET':[]}
    with Path(ledger).open('rb') as stream:
        for raw in stream:
            e=parse(raw);rid=e['request_id']
            if e['event']=='metadata_request':
                need(rid not in pending and e['method'] in values,'Invalid timed request identity')
                pending[rid]=(e['method'],datetime.fromisoformat(e['at_utc']))
            elif e['event']=='metadata_settled':
                need(rid in pending,'Unbound timed settlement');method,started=pending.pop(rid)
                elapsed=(datetime.fromisoformat(e['at_utc'])-started).total_seconds()
                need(math.isfinite(elapsed) and elapsed>=0,'Invalid request-to-settlement duration')
                values[method].append(elapsed)
    need(not pending and len(values['HEAD'])==124 and len(values['GET'])==120,
        'Exact accepted244-request timing basis required')
    return values


def timing_value(p,qref,assessed):
    q=qualification_proof(p,qref,require_parent_closed=True);ctx,h=baseline()
    need(assessed.tzinfo is not None and assessed.utcoffset().total_seconds()==0 and assessed<=now(),
        'Actual aware UTC assessment clock required')
    guards=q['complete_guard_seconds']
    need(type(q['complete_guard_calls']) is int and q['complete_guard_calls']==len(guards) and len(guards)>=28,
        'Complete actual callback timings required')
    p90=nearest_rank(guards,.9);mean=sum(guards)/len(guards);guard_cost=max(1.10*mean,p90)
    cold=q['cold_setup_seconds']
    need(type(cold) in (int,float) and not isinstance(cold,bool) and math.isfinite(cold) and cold>0
        and q['total_seconds']>=cold,'Full cold validation/ancestry/resource setup timing required')
    ledger=h['prior_runs'][2]['ledger'];checked(ledger);durations=request_durations(Path(ledger['path']))
    request_costs={method:nearest_rank(v,.95) for method,v in durations.items()}
    rows=rows_for(ctx,h);batches=partition(rows);estimates=[]
    for number,batch in enumerate(batches,1):
        modes=Counter(mode(r) for r in batch);domain=query_domain(batch);queries=Counter(method for method,url in domain)
        callbacks=4*modes['both_missing']+2*modes['head_only']+3+math.ceil(len(batch)/64)+1
        seconds=callbacks*guard_cost+sum(queries[k]*request_costs[k] for k in queries)+1.25*cold+180
        estimates.append(dict(batch_number=number,parents=len(batch),HEADs=queries['HEAD'],index_GETs=queries['GET'],
            complete_resource_callbacks=callbacks,projected_seconds=seconds,fits7200=seconds<=7200))
    total=sum(v['projected_seconds'] for v in estimates)
    fits=all(v['fits7200'] for v in estimates) and assessed.timestamp()+total+30<REVIEW.timestamp()        and assessed.timestamp()+7530<REVIEW.timestamp()
    return dict(kind='gefs_successor_timing_assessment_v1',source=p['source'],plan=identity(CONTROL/'plan.json'),
        qualification=qref,handoff=p['handoff'],accepted_timing_ledger=ledger,assessed_utc=assessed.isoformat(),
        status='PASS_PRESPECIFIED_DESCRIPTIVE_BOUNDS' if fits else 'REFUSED_PRESPECIFIED_BOUNDS',
        policy=dict(guard='max(1.10*complete_callback_mean,nearest_rank90)',request='method-specificnearest_rank95request_to_settled',
            setup_multiplier=1.25,closeout_seconds=120,contingency_seconds=60,per_child_seconds=7200,
            outer_seconds=7500,launch_runway_seconds=7530,formal_probability_guarantee=False),
        complete_guard_seconds=guards,complete_guard_mean=mean,complete_guard_p90=p90,
        complete_guard_cost=guard_cost,cold_setup_seconds=cold,cold_setup_bound_seconds=1.25*cold,
        observed_request_seconds=durations,request_p95_seconds=request_costs,batches=estimates,
        projected_total_seconds=total,review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),
        no_allowance_increase=True,**FLAGS)


def prepare_timing(plan_path,qref):
    p=read(plan_path);need(identity(plan_path)==identity(CONTROL/'plan.json'),'Counted exact candidate plan required')
    return timing_value(p,qref,now())


def validate_timing(p,ref):
    need(ref is not None and ref['path']==str(CONTROL/'timing.assessment.json'),'Explicit counted quantitative timing decision required')
    value=read(checked(ref));expected=timing_value(p,value['qualification'],datetime.fromisoformat(value['assessed_utc']))
    need(same(value,expected) and value['status']=='PASS_PRESPECIFIED_DESCRIPTIVE_BOUNDS',
        'Real qualified callback/setup/request projection must fit unchanged finite bounds')
    return value


def prepare_storage(plan_path,qualification_ref):
    p=read(plan_path);qualification_proof(p,qualification_ref,require_parent_closed=True)
    need(identity(plan_path)==identity(CONTROL/'plan.json'),'Exact counted storage candidate plan required')
    module=load(p['sources']['resources'],'_successor_resources')
    return module.prepare_storage_assessment(identity(plan_path),qualification_ref)


def validate_storage(p,ref,qualification_ref):
    need(ref is not None and ref['path']==str(CONTROL/'storage.assessment.json'),
        'Separate counted total storage projection required before production')
    checked(ref);module=load(p['sources']['resources'],'_successor_resources')
    value=module.validate_storage_assessment(ref,identity(CONTROL/'plan.json'),qualification_ref)
    need(isinstance(value,dict) and value.get('status')=='PASS_TOTAL_REMAINING_STORAGE_RESERVED',
        'Independent whole-scope storage projection did not pass')
    return value


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    modearg=parser.add_mutually_exclusive_group(required=True)
    modearg.add_argument('--prepare-storage',action='store_true');modearg.add_argument('--prepare-timing',action='store_true');modearg.add_argument('--prepare',action='store_true');modearg.add_argument('--make-authority',choices=['qualification','production'])
    modearg.add_argument('--run',action='store_true');modearg.add_argument('--qualify-child',action='store_true')
    modearg.add_argument('--batch-child',type=int,choices=range(1,8))
    parser.add_argument('--root-plan',type=Path);parser.add_argument('--plan',type=Path)
    parser.add_argument('--qualification',type=Path);parser.add_argument('--timing',type=Path);parser.add_argument('--storage',type=Path);parser.add_argument('--authority',type=Path)
    args=parser.parse_args(argv);resource.setrlimit(resource.RLIMIT_FSIZE,(64*MIB,64*MIB))
    if args.prepare:
        need(args.root_plan is not None,'Explicit frozen root plan path required')
        value=prepare(args.root_plan)
    elif args.prepare_storage:
        need(args.plan is not None and args.qualification is not None,'Counted plan and qualification required')
        value=prepare_storage(args.plan,identity(args.qualification))
    elif args.prepare_timing:
        need(args.plan is not None and args.qualification is not None,'Counted plan and qualification required')
        value=prepare_timing(args.plan,identity(args.qualification))
    elif args.make_authority:
        need(args.plan is not None,'Exact counted plan path required')
        ref=identity(args.qualification) if args.qualification else None
        value=make_authority(args.plan,mode=args.make_authority,qualification=ref,timing=identity(args.timing) if args.timing else None,storage=identity(args.storage) if args.storage else None)
    else:
        need(args.authority is not None,'Separate explicit mode authority path required')
        if args.qualify_child or args.batch_child:
            signal.signal(signal.SIGTERM,terminate_owned_child);resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
            cpu=1800 if args.qualify_child else 7200;resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu))
            if args.qualify_child:forbid_qualification_network()
            value=qualify_phase(args.authority) if args.qualify_child else phase(args.authority,args.batch_child)
        else:
            need(resource.getrlimit(resource.RLIMIT_AS)==(2048*MIB,2048*MIB),'Exact2GiB supervised parent required')
            signal.signal(signal.SIGTERM,terminate_owned_child)
            value=run(args.authority)
    print(json.dumps(value if args.prepare or args.prepare_timing or args.prepare_storage or args.make_authority else {'status':value['status']},sort_keys=True,allow_nan=False))
    return 2 if value.get('status','').startswith('HOLD') else 0

if __name__=='__main__':raise SystemExit(main())
