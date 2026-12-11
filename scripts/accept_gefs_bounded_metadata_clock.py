#!/usr/bin/env python3
"""Acceptance-only audit of a closed GEFS batch under its actual granted clock.

The original producer, ledger, counters and HOLD remain unchanged. This program
has no acquisition path and may publish one compact independently audited
certificate only after every bound producer and observer has stopped.
"""
from __future__ import annotations
import argparse,base64,hashlib,importlib.util,json,os,resource,socket,sys,time
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlparse

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT=BASE/'gefs_service_retry_20261211_r01'
CONTROL=ROOT/'monitor/bounded_metadata_r02'
PRODUCTION_AUTHORITY=CONTROL/'authority.json'
OUTPUT=BASE/'common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata/run=bounded_continuation_r01'
CONTROLLER_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211/scripts/continue_gefs_bounded_metadata.py',bytes=56130,sha256='ce683d4087e556e56e5ff19ce170a9abe975adeaf29559dc04449b030b583231')
OLD_PARSER_REF=dict(path='/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/required_weather_20261211/scripts/continue_required_gefs_metadata_recovery.py',bytes=59648,sha256='4c4d18b8029c21c82d4ce32b0e4c7e723e8c881f4b3971080652a454e06c8740')
REVIEW=datetime(2026,12,12,1,30,tzinfo=timezone.utc)
EXPIRY=datetime(2026,12,12,2,tzinfo=timezone.utc)
WAIT_UNTIL=datetime(2026,12,12,1,20,tzinfo=timezone.utc)
MIB=1024**2
CERTIFICATE=CONTROL/'bounded_metadata_clock.acceptance.json'
_CONTROLLER=None
FLAGS=dict(new_HTTP_requests=0,native_GRIB_GETs=0,model_fits_started=0,source_adopted=False,
    fitting_authorized=False,scientific_source_eligibility_adopted=False,native_download_authorized=False,
    input_release_promoted=False,article_changed=False,reference_fits_modified=False,
    original_receipt_changed=False,original_ledger_changed=False,old_allowances_reset=False)


def need(ok,message):
    if not ok:raise ValueError(message)


def controller():
    global _CONTROLLER
    path=Path(CONTROLLER_REF['path'])
    need(path.stat().st_size==CONTROLLER_REF['bytes'] and hashlib.sha256(path.read_bytes()).hexdigest()==CONTROLLER_REF['sha256'],
        'Exact frozen producer controller required')
    if _CONTROLLER is None:
        spec=importlib.util.spec_from_file_location('_acceptance_frozen_controller',path)
        module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module);_CONTROLLER=module
    return _CONTROLLER


def now():return datetime.now(timezone.utc)
def identity(path):return controller().identity(path)
def checked(ref):return controller().checked(ref)
def read(path):return controller().read(path)


def forbid_network():
    def audit(event,args):
        if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr'):
            raise RuntimeError('Acceptance-only verifier forbids network connection and DNS')
    sys.addaudithook(audit)


def observer_witness(observer,*,allow_closed=False):
    need(isinstance(observer,dict) and type(observer.get('pid')) is int and type(observer.get('start_ticks')) is int
        and isinstance(observer.get('argv'),list) and observer['argv'],'Exact observer process witness required')
    c=controller();launch=read(CONTROL/'production.parent.launch.json');parent=c.process_identity(launch['pid'])
    actual=c.process_identity(observer['pid'])
    parent_alive=parent.get('alive') and parent.get('start_ticks')==launch['start_ticks']
    observer_alive=actual.get('alive') and actual.get('start_ticks')==observer['start_ticks']
    if observer_alive:need(actual['argv']==observer['argv'],'Observer argv changed')
    if not allow_closed:
        need(parent_alive and observer_alive,'Observe the actual live parent/observer before admission')
    if parent_alive:
        need(parent['argv']==launch['command'],'Production parent argv changed')
        status=Path('/proc')/str(launch['pid'])/'status'
        ppid=int(next(line.split()[1] for line in status.read_text().splitlines() if line.startswith('PPid:')))
        need(ppid==observer['pid'] and observer_alive,'Actual parent PPid must identify bound live observer')
    if 'parent_pid' in observer:
        need(observer['parent_pid']==launch['pid'] and observer['parent_start_ticks']==launch['start_ticks']
            and observer['parent_ppid']==observer['pid'] and observer['parent_ppid_observed'] is True,
            'Historical observed parent/observer relationship changed')
        return observer
    need(not allow_closed,'A closed observer cannot create a new historical observation')
    return dict(observer,parent_pid=launch['pid'],parent_start_ticks=launch['start_ticks'],parent_ppid=observer['pid'],
        parent_ppid_observed=True,observed_utc=now().isoformat(),physical_observer_script_source=None,
        observer_source_basis='Kernel PID/start/argv and live production-parent PPid; stdin bootstrap has no script file')


def prepare(root_plan,observer=None,*,allow_closed_observer=False):
    """Pure prospective input; closed outputs are deliberately not invented."""
    c=controller();a,p=c.validate(PRODUCTION_AUTHORITY,cleanup=True)
    need(a['mode']=='production' and a['maximum_parents']==128 and a['review_utc']==REVIEW.isoformat()
        and a['expires_utc']==EXPIRY.isoformat(),'Exact actual128-parent grant and prospective clock required')
    observer=observer_witness(observer,allow_closed=allow_closed_observer)
    return dict(kind='gefs_closed_metadata_clock_acceptance_plan_v1',source=identity(Path(__file__).resolve()),
        root_plan=identity(Path(root_plan).resolve()),producer=CONTROLLER_REF,old_parser=OLD_PARSER_REF,
        production_authority=identity(PRODUCTION_AUTHORITY),production_plan=a['plan'],qualification=a['qualification'],
        remaining_manifest=p['remaining_manifest'],root_parent_launch=identity(CONTROL/'production.parent.launch.json'),
        child_launch=identity(CONTROL/'inventory.launch.json'),observer=observer,runtime=str(CONTROL),
        output_root=str(OUTPUT),certificate_path=str(CERTIFICATE),expected_parents=128,expected_new_requests=244,
        expected_cumulative_requests=254,expected_total_verified_parents=137,
        remaining_unprepared_parents=823,remaining_missing_queries=1642,review_utc=REVIEW.isoformat(),
        expires_utc=EXPIRY.isoformat(),wait_until_utc=WAIT_UNTIL.isoformat(),maximum_wait_seconds=10800,
        only_permitted_HOLD_error=dict(type='ValueError',message='Metadata request outside prospective UTC clock'),**FLAGS)


def make_authority(plan_path):
    p=read(checked(identity(Path(plan_path).resolve())))
    return dict(kind='gefs_closed_metadata_clock_acceptance_authority_v1',root_review_approved=True,
        source=identity(Path(__file__).resolve()),plan=identity(Path(plan_path).resolve()),
        production_authority=p['production_authority'],runtime=str(CONTROL),purpose='acceptance_only_no_requests_or_mutation',
        review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),**FLAGS)


def validate(authority_path):
    a=read(authority_path);p=read(checked(a['plan']))
    need(json.dumps(a,sort_keys=True)==json.dumps(make_authority(checked(a['plan'])),sort_keys=True),
        'Exact source-bound acceptance authority required')
    need(json.dumps(p,sort_keys=True)==json.dumps(prepare(checked(p['root_plan']),p['observer'],allow_closed_observer=True),sort_keys=True),
        'Actual production grant, source, clocks or acceptance-only plan changed')
    need(Path(authority_path).is_absolute() and Path(authority_path)!=ROOT and ROOT not in Path(authority_path).parents,
        'Acceptance authority is an external immutable input, not a live runtime write')
    need(now()<REVIEW and now()<EXPIRY,'Acceptance authority reached its finite clock')
    return a,p


def audit_metadata_ledger(path,review,expiry):
    """Frozen parser semantics with explicit clocks from the actual production grant."""
    pending, seen, responses = {}, [], {}
    totals = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    with Path(path).open('rb') as stream:
        for line in stream:
            need(line.endswith(b'\n') and len(line) <= 256*1024, 'Truncated metadata ledger')
            e = json.loads(line); kind, key = e['event'], e['request_id']
            need(isinstance(key, str), 'String request identity required')
            if kind == 'metadata_request':
                stamp = datetime.fromisoformat(e['at_utc'])
                need(stamp.utcoffset() is not None and stamp.utcoffset().total_seconds() == 0
                    and stamp < review and stamp < expiry, 'Metadata request outside prospective UTC clock')
                parsed = urlparse(e['url']); method = e['method']
                need(key not in pending and method in ('HEAD','GET') and parsed.scheme == 'https'
                    and parsed.netloc == 'noaa-gefs-pds.s3.amazonaws.com' and not parsed.query
                    and not parsed.fragment and parsed.path.endswith('.idx') == (method == 'GET'),
                    'Unqualified or duplicate metadata request')
                need(e['body_reservation'] == (128*1024 if method == 'GET' else 0)
                    and e['header_reservation'] == 16384, 'Metadata reservation widened')
                exact = (method, e['url']); need(exact not in seen, 'Repeated exact metadata request in sample')
                seen.append(exact); pending[key] = dict(body=0, header=0, body_cap=e['body_reservation'])
                totals['attempts'] += 1
            elif kind in ('metadata_header_charge','metadata_body_charge'):
                observed, uncertain = e['observed_bytes'], e['uncertain_bytes']
                need(key in pending and type(observed) is int and type(uncertain) is int
                    and min(observed, uncertain) >= 0 and observed+uncertain > 0, 'Unbound metadata charge')
                part = 'header' if kind == 'metadata_header_charge' else 'body'
                pending[key][part] += observed+uncertain
                need(pending[key][part] <= (16384 if part == 'header' else pending[key]['body_cap']),
                    'Metadata charge exceeds reservation')
                totals[part] += observed+uncertain; totals['uncertain_'+part] += uncertain
            elif kind == 'metadata_response':
                need(key in pending and key not in responses, 'Unbound metadata response')
                responses[key] = dict(status=e['status'], headers=e['headers'])
            else:
                need(kind == 'metadata_settled' and key in pending, 'Unknown/unbound metadata settlement')
                pending.pop(key)
    need(not pending, 'Metadata ledger has unsettled requests')
    return totals, seen, responses


def audit_records(p,rows,refs,ledger,review,expiry):
    """Independent settled ledger + original scientific ranges and per-ID evidence."""
    c=controller();worker=c.load(p['sources']['worker'],'_acceptance_original_worker')
    totals,queries,responses=audit_metadata_ledger(Path(ledger),review,expiry);requests=c.request_identities(ledger)
    expected=c.query_domain(rows);registered={c.task_row(r)['task']['source_key']:c.task_row(r) for r in rows}
    need(set(refs)==set(registered) and len(refs)==len(rows),'Exact registered completed parent set required')
    need(set(queries)==set(expected) and len(queries)==len(expected)==len(responses)==totals['attempts']
        and totals['uncertain_body']==totals['uncertain_header']==0
        and all(v['status']==200 for v in responses.values()),'Settled requests differ from exact registered missing queries')
    selector=c.load(p['sources']['selector'],'_acceptance_original_selector');compatibility=c.role_module(p)
    for key,ref in refs.items():
        value=read(checked(ref));row=registered[key];raw=checked(value['index_payload']).read_bytes()
        need(value['source_key']==key and value['task']==row['task'] and value['request_ledger_path']==str(ledger)
            and c.typed_flags(value,worker.FLAGS),'Parent task/ledger/typed flags differ')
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


def closed_producers(p):
    """Observe only the exact historical identities; never signal a process."""
    c=controller();rows=[]
    for label,ref in [('parent',p['root_parent_launch']),('child',p['child_launch'])]:
        launch=read(checked(ref));actual=c.process_identity(launch['pid'])
        need(launch['source']==CONTROLLER_REF and launch['authority']==p['production_authority'],
            'Original producer launch lineage differs')
        active=actual.get('alive') and actual.get('start_ticks')==launch['start_ticks']
        if active:need(actual['argv']==launch['command'],'Live original producer argv differs')
        rows.append(dict(label=label,pid=launch['pid'],start_ticks=launch['start_ticks'],closed=not active))
    observer=p['observer'];actual=c.process_identity(observer['pid'])
    active=actual.get('alive') and actual.get('start_ticks')==observer['start_ticks']
    if active:need(actual['argv']==observer['argv'],'Live bound observer argv differs')
    rows.append(dict(label='observer',pid=observer['pid'],start_ticks=observer['start_ticks'],closed=not active))
    return dict(all_closed=all(row['closed'] for row in rows) and (CONTROL/'production.parent.exit.json').is_file(),
        processes=rows,outer_exit_marker_present=(CONTROL/'production.parent.exit.json').is_file())


def diagnostic_binding(value,child,authority,exit_code):
    need(value['source']==CONTROLLER_REF and value['authority']==authority and value['child']==child
        and type(value['exit_code']) is int and value['exit_code']==exit_code and value['stop_reason'] is None
        and value['no_diagnostic_HTTP_requests'] is True,'Exact closed diagnostic source/authority/process/exit required')
    raw=base64.b64decode(value['stderr_base64'],validate=True)
    need(value['stderr_retained_limit_bytes']==32768 and value['stderr_total_read_cap_bytes']==128*1024
        and type(value['stderr_observed_bytes']) is int and type(value['stderr_retained_bytes']) is int
        and 0<=value['stderr_retained_bytes']==len(raw)<=32768
        and len(raw)<=value['stderr_observed_bytes']<=128*1024
        and value['stderr_retained_sha256']==hashlib.sha256(raw).hexdigest()
        and value['stderr_truncated'] is (value['stderr_observed_bytes']>len(raw)),
        'Bounded diagnostic bytes/counters/hash differ')
    return value


def closed_original_status(plan,receipt):
    """Only normal success or the exact diagnosed stale-clock HOLD is eligible."""
    c=controller();status=receipt['status'];error=receipt['error']
    if status=='phase_complete':need(error is None,'Normal phase cannot carry another error')
    else:need(status=='HOLD' and error==plan['only_permitted_HOLD_error'],'Only the exact original clock-only HOLD is eligible')
    parent_path=CONTROL/'production.parent.receipt.json';parent=read(parent_path);detail=parent.get('detail',parent)
    exit_path=CONTROL/'production.parent.exit.json';exit_record=read(exit_path)
    launch=read(checked(plan['root_parent_launch']));child=read(checked(plan['child_launch']))
    need(detail['source']==CONTROLLER_REF and detail['authority']==plan['production_authority']
        and c.typed_flags(detail) and exit_record['source']==CONTROLLER_REF
        and exit_record['authority']==plan['production_authority'] and exit_record['launch']==plan['root_parent_launch']
        and exit_record['terminal_receipt']==identity(parent_path) and exit_record['acknowledged'] is True
        and type(exit_record['exit_code']) is int
        and exit_record['diagnostic']['child']==launch,'Exact closed parent/observer receipt lineage required')
    diagnostic_binding(exit_record['diagnostic'],launch,plan['production_authority'],0 if status=='phase_complete' else 2)
    if status=='phase_complete':
        need(detail['status']=='BOUNDED_METADATA_COMPLETE' and exit_record['exit_code']==0,
            'Normal original phase requires normally closed parent and observer')
    else:
        need(detail['status']=='HOLD_INDEPENDENT_REVIEW' and detail['error_type']=='MetadataChildFailure'
            and detail['child_failure_diagnostic']['exit_code']==2 and exit_record['exit_code']==2,
            'Clock-only original phase must retain its original failed parent/observer records')
        df=detail['child_failure_diagnostic'];path=CONTROL/'inventory.diagnostic.json'
        need(df['diagnostic']==identity(path),'Original child diagnostic must remain present and bound')
        diagnostic=diagnostic_binding(read(path),child,plan['production_authority'],2)
        need(all(type(df[key]) is int for key in ('exit_code','stderr_observed_bytes','stderr_retained_bytes'))
            and all(df[key]==diagnostic[key] for key in ('exit_code','stop_reason','stderr_observed_bytes','stderr_retained_bytes','stderr_retained_sha256'))
            and df['stderr_prefix_base64']==diagnostic['stderr_base64'][:4096]
            and df['stderr_excerpt']==diagnostic['stderr_excerpt'][:2048],
            'Parent failure summary differs from complete bounded child diagnostic')
    return dict(phase_status=status,phase_error=error,parent_status=detail['status'],outer_exit_code=exit_record['exit_code'],
        phase_receipt=identity(OUTPUT/'receipt.json'),parent_receipt=identity(parent_path),outer_exit=identity(exit_path),
        all_original_receipts_preserved=True)


def evidence_refs(phase_ref,parent_ref,outer_ref,ledger_ref):
    """Exact third-run science and terminal evidence; no mutable directory stamp."""
    receipt=read(checked(phase_ref));refs=[phase_ref,parent_ref,outer_ref,ledger_ref]
    for ref in receipt['parent_results'].values():
        value=read(checked(ref));refs.extend([ref,value['index_payload']])
    parent=read(checked(parent_ref));detail=parent.get('detail',parent)
    if receipt['status']=='HOLD':refs.append(detail['child_failure_diagnostic']['diagnostic'])
    unique={}
    for ref in refs:
        old=unique.setdefault(ref['path'],ref);need(old==ref,'Conflicting acceptance evidence path')
    ordered=sorted(unique.values(),key=lambda ref:ref['path'])
    for ref in ordered:checked(ref)
    return ordered


def evidence_digest(refs):
    return dict(files=len(refs),canonical_refs_sha256=hashlib.sha256(
        json.dumps(refs,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest(),
        all_parent_and_index_payloads_bound=True,ledger_and_original_terminal_receipts_bound=True)


def verify(authority_path):
    a,plan=validate(authority_path)
    need(now().timestamp()+300<REVIEW.timestamp(),'Closed acceptance needs300seconds of review runway')
    closed=closed_producers(plan);need(closed['all_closed'],'All original producers and outer observer must be closed')
    c=controller();grant,p=c.validate(PRODUCTION_AUTHORITY,cleanup=True)
    worker,m,_,_,_,_=c.setup(p);rows=c.mixed_order(m['remaining_rows'])[:grant['maximum_parents']]
    need(len(rows)==128 and len(c.query_domain(rows))==244,'Exact actual128-parent/244-query grant required')
    receipt=read(OUTPUT/'receipt.json');original=closed_original_status(plan,receipt)
    need(receipt['source']==receipt['frozen_library_source']==p['sources']['worker']
        and receipt['adapter_source']==receipt['producing_source']==CONTROLLER_REF
        and receipt['authority']==plan['production_authority'] and receipt['candidate_plan']==plan['production_plan']
        and receipt['remaining_manifest']==plan['remaining_manifest'] and receipt['plan']==p['metadata_plan']
        and receipt['role_compatibility']==p['sources']['role_compatibility']
        and receipt['native_download_authorized'] is False and c.typed_flags(receipt,worker.FLAGS) and c.typed_flags(receipt),
        'Exact original receipt scope, producer and typed permissions required')
    ledger=checked(receipt['ledger']);need(ledger==OUTPUT/'requests.jsonl' and 0<receipt['ledger']['bytes']<=64*MIB,
        'Exact unchanged bounded third-run ledger required')
    review=datetime.fromisoformat(grant['review_utc']);expiry=datetime.fromisoformat(grant['expires_utc'])
    proof=audit_records(p,rows,receipt['parent_results'],ledger,review,expiry);totals=proof['totals']
    need(totals['attempts']==244 and receipt['previous_complete_parents']==9 and receipt['registered_parents']==960
        and receipt['all_960_metadata_complete'] is False,'Exact128 completed parents and inherited9 required')
    for field,value in [('new_attempts',244),('body_bytes',totals['body']),('header_bytes',totals['header']),
        ('uncertain_body_bytes',0),('uncertain_header_bytes',0),('cumulative_metadata_attempts',254),
        ('cumulative_metadata_body_bytes',totals['body']+26033),('cumulative_metadata_header_bytes',totals['header']+3980)]:
        need(type(receipt[field]) is int and receipt[field]==value,'Original receipt counters differ from exact settled ledger')
    need(totals['body']+26033<=128*MIB and totals['header']+3980<=32*MIB and 254<=1896,
        'Original cumulative metadata allowances exceeded')
    old=c.load(OLD_PARSER_REF,'_acceptance_frozen_old_clock_parser')
    need(old.REVIEW==datetime(2026,12,12,0,tzinfo=timezone.utc) and old.EXPIRY==EXPIRY,
        'Exact frozen legacy review diagnosis required')
    try:
        old_result=old.audit_metadata_ledger(ledger);old_clock=dict(status='PASS',review_utc=old.REVIEW.isoformat())
    except ValueError as caught:
        need(type(caught) is ValueError and str(caught)=='Metadata request outside prospective UTC clock',
            'Original parser failed for a cause other than its diagnosed clock')
        old_clock=dict(status='REJECTED_ONLY_BY_LEGACY_REVIEW',error_type='ValueError',error=str(caught),review_utc=old.REVIEW.isoformat())
    if original['phase_status']=='HOLD':need(old_clock['status']=='REJECTED_ONLY_BY_LEGACY_REVIEW','Original HOLD must reproduce exact legacy clock rejection')
    else:need(old_clock['status']=='PASS' and old_result[0]==totals,'Normal phase must pass both original and granted clock parsers')
    refs=evidence_refs(original['phase_receipt'],original['parent_receipt'],original['outer_exit'],receipt['ledger'])
    need(now()<REVIEW and now()<EXPIRY,'Acceptance audit reached finite review or expiry')
    return dict(kind='gefs_closed_metadata_clock_acceptance_certificate_v1',status='ACCEPTED_UNDER_ORIGINAL_PRODUCTION_GRANT',
        source=a['source'],acceptance_authority=identity(authority_path),acceptance_plan=a['plan'],
        production_authority=plan['production_authority'],production_plan=plan['production_plan'],
        original_status=original,original_ledger=receipt['ledger'],evidence_closure=evidence_digest(refs),independent_audit=proof,old_parser_diagnosis=old_clock,
        actual_review_utc=review.isoformat(),original_resource_expiry_utc=expiry.isoformat(),
        verified_new_parents=128,verified_new_queries=244,cumulative_metadata_queries=254,total_verified_parents=137,
        remaining_parents=823,remaining_missing_queries=1642,closed_producers=closed,
        original_HOLD_rewritten=False,old_parser_or_controller_mutated=False,
        verifier_process=c.process_identity(os.getpid()),finished_utc=now().isoformat(),**FLAGS)


def run(authority_path,*,wait=False):
    started=time.monotonic();a,p=validate(authority_path)
    while True:
        if wait:
            need(time.monotonic()-started<p['maximum_wait_seconds'] and now()<WAIT_UNTIL,
                'Bounded acceptance wait ended; preserve original state without runtime writes')
        state=closed_producers(p)
        if state['all_closed']:break
        need(wait,'Original producer/outer observer is still running; no acceptance or runtime write')
        need(time.monotonic()-started<p['maximum_wait_seconds'] and now()<WAIT_UNTIL,
            'Bounded acceptance wait ended; preserve original state without runtime writes')
        time.sleep(10)
    need(not CERTIFICATE.exists(),'Acceptance certificate is single-use')
    certificate=verify(authority_path)
    # Only after every actual owner/observer is closed may the original resource
    # helper require free family ownership and admit counted bookkeeping.
    publish(authority_path,certificate)
    return certificate


def publish(authority_path,certificate):
    """Counted original admission and final clock gate share its packet lock."""
    c=controller();_,producer_plan=c.validate(PRODUCTION_AUTHORITY,cleanup=True);helper=c.resources(producer_plan)
    original=certificate['original_status']
    refs=evidence_refs(original['phase_receipt'],original['parent_receipt'],original['outer_exit'],certificate['original_ledger'])
    need(evidence_digest(refs)==certificate['evidence_closure'],'Verified acceptance evidence changed before admission')
    raw=(json.dumps(certificate,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=128*1024,'Compact acceptance certificate exceeds128KiB')
    with helper.packet_lock():
        path=helper.target(CERTIFICATE,'monitor');helper.guard(len(raw),packet='monitor')
        for ref in refs:checked(ref)
        a,p=validate(authority_path)
        need(certificate['source']==a['source'] and certificate['acceptance_authority']==identity(authority_path)
            and certificate['acceptance_plan']==a['plan'] and closed_producers(p)['all_closed'],
            'Acceptance source/authority or closed owners changed during resource admission')
        need(now()<REVIEW and now()<EXPIRY,'Acceptance publication reached finite clock after resource guard')
        with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        return identity(path)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--authority',type=Path,required=True)
    parser.add_argument('--wait',action='store_true');args=parser.parse_args(argv)
    forbid_network();resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB));resource.setrlimit(resource.RLIMIT_FSIZE,(64*MIB,64*MIB))
    result=run(args.authority,wait=args.wait);print(json.dumps({'status':result['status']},sort_keys=True));return 0


if __name__=='__main__':raise SystemExit(main())
