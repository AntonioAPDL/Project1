#!/usr/bin/env python3
"""One-attempt HEAD/index-only GEFS pilot and finite monthly continuation.

No native download, source adoption, historical-publication inference or model
fitting. Every spent namespace is immutable evidence, never a retry queue.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time

from run_gefs_native_packet import canonical, identity, checked, read, write_new, replace_state, need, now

MIB = 1024**2
ROOT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_preparation_20261212_r01')
BODY_CAP = 64*MIB
HEADER_CAP = 16*MIB
INDEX_CAP = 128*1024
RESPONSE_HEADER_CAP = 16*1024
FLAGS = dict(source_adopted=False, input_release_promoted=False, fitting_authorized=False,
    model_fits_started=0, native_GRIB_GETs=0, native_acquisition_authorized=False,
    old_allowances_reset=False, article_changed=False, historical_publication_proven=False,
    source_editions_qualified=False)
HELPERS = ('run_gefs_native_packet.py', 'gefs_expanded_resources.py',
    'inventory_rolling_gefs_metadata.py', 'guard_gefs_existing_parent.py',
    'supervise_gefs_partial_batches.py')


def chunk_groups(plan, phase):
    need(phase in ('pilot', 'remaining'), 'Exact pilot or remaining phase required')
    if phase == 'pilot':
        groups = [dict(name='pilot', row_indices=plan['pilot_row_indices'])]
    else:
        groups = [dict(name=g['month'], row_indices=g['row_indices'])
                  for g in plan['continuation_month_groups']]
    indices = [i for group in groups for i in group['row_indices']]
    need(len(indices) == len(set(indices)) and all(type(i) is int and 0 <= i < len(plan['rows']) for i in indices),
         'Exact unique finite row domain required')
    return groups


def query_order(rows):
    result = []
    for row in rows:
        task = row['task']; issue = task['weather_issue_date']; lead = task['lead_hours']
        need(task['role'] in ('provider_mean', 'control') and type(lead) is int
             and lead in (54,60,66,72) and task['cycle_hour_utc'] == 0, 'Exact bridge task required')
        stem = 'geavg' if task['role'] == 'provider_mean' else 'gec00'
        key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
        need(task['source_key'] == row['parent_key'] == key
             and task['url'] == 'https://noaa-gefs-pds.s3.amazonaws.com/'+key,
             'Exact source key, URL, role, issue or lead differs')
        requests = row['needed_requests']
        expected = [('HEAD',task['url']),('GET',task['url']+'.idx')]
        need([(r['method'],r['url']) for r in requests] == expected
             and all(r['historical_count'] == 0 and r['request_is_first_attempt'] is True
                     and r['recovery_review_required'] is False for r in requests),
             'Only previously unspent exact metadata requests permitted')
        result.extend(expected)
    need(len(result) == len(set(result)), 'Repeated exact metadata query refused')
    return result


class Budget:
    """Own finite ledger; does not consult or reset old transport allowances."""
    def __init__(self, root, allowed_queries, guard, deadline, prior_costs=None):
        self.root=Path(root); self.ledger=self.root/'requests.jsonl'
        need(not self.ledger.exists(), 'Spent request namespace cannot resume')
        self.stream=self.ledger.open('xb'); self.allowed=list(allowed_queries)
        need(len(self.allowed)==len(set(self.allowed)), 'Duplicate prospective query')
        self.guard=guard; self.deadline=deadline; self.prior=dict(prior_costs or {})
        need(all(type(v) is int and v>=0 for v in self.prior.values())
             and self.prior.get('body_bytes',0)<=BODY_CAP and self.prior.get('header_bytes',0)<=HEADER_CAP,
             'Exact nonnegative prior costs within cumulative caps required')
        self.body=self.header=self.uncertain_body=self.uncertain_header=self.new=self.settled=0
        self.request_id=None; self.pending=False; self.body_current=self.header_current=0
    def event(self,event,**fields):
        if event=='metadata_settled':
            need(self.pending and fields['request_id']==self.request_id, 'Unbound settlement')
            self.pending=False; self.settled+=1
        raw=canonical(dict(at_utc=now(),event=event,**fields))
        need(self.stream.tell()+len(raw)<=4*MIB, 'Finite chunk ledger cap exceeded')
        self.stream.write(raw); self.stream.flush(); os.fsync(self.stream.fileno())
    def before(self,method,url):
        need(time.monotonic()<self.deadline and not self.pending, 'Finite deadline or pending request')
        need(self.new<len(self.allowed) and (method,url)==tuple(self.allowed[self.new]),
             'Unplanned, repeated or out-of-order exact query refused')
        allowance=INDEX_CAP if method=='GET' else 0
        need(self.prior.get('body_bytes',0)+self.body+allowance<=BODY_CAP
             and self.prior.get('header_bytes',0)+self.header+RESPONSE_HEADER_CAP<=HEADER_CAP,
             'Cumulative new metadata allowance exhausted')
        self.guard(incoming=allowance+512*1024)
        self.new+=1; self.request_id=str(self.new); self.pending=True
        self.body_current=self.header_current=0
        self.event('metadata_request',request_id=self.request_id,method=method,url=url,
            body_reservation=allowance,header_reservation=RESPONSE_HEADER_CAP)
    def headers(self,n):
        self._charge('header',n,0)
    def header_uncertain(self,n):
        self._charge('header',0,n)
    def body_charge(self,n,uncertain=0):
        self._charge('body',n,uncertain)
    def _charge(self,kind,n,uncertain):
        need(self.pending and type(n) is int and type(uncertain) is int and n>=0 and uncertain>=0,
             'Exact nonnegative pending charge required')
        if n+uncertain==0:return
        current=getattr(self,kind+'_current')+n+uncertain
        limit=RESPONSE_HEADER_CAP if kind=='header' else (INDEX_CAP if self.allowed[self.new-1][0]=='GET' else 0)
        need(current<=limit, 'Charge exceeds reserved response exposure')
        setattr(self,kind+'_current',current); setattr(self,kind,getattr(self,kind)+n+uncertain)
        setattr(self,'uncertain_'+kind,getattr(self,'uncertain_'+kind)+uncertain)
        self.event('metadata_'+kind+'_charge',request_id=self.request_id,observed_bytes=n,uncertain_bytes=uncertain)
    def summary(self):
        return dict(requests=self.new,settled=self.settled,body_bytes=self.body,header_bytes=self.header,
            uncertain_body_bytes=self.uncertain_body,uncertain_header_bytes=self.uncertain_header,
            unsettled_requests=self.new-self.settled)
    def close(self):self.stream.close()


def selected_ranges(task, raw_index, parent_size):
    """Independent literal index grammar, including the provider's mean marker."""
    need(type(parent_size) is int and parent_size>0 and len(raw_index)<=INDEX_CAP)
    text=raw_index.decode('ascii'); lines=text.splitlines(); need(lines and text.endswith('\n'))
    issue=task['weather_issue_date'].replace('-','')+'00'
    parsed=[]
    for ordinal,line in enumerate(lines,1):
        pieces=line.split(':'); need(len(pieces)>=7 and pieces[0]==str(ordinal)
            and pieces[2]=='d='+issue and re.fullmatch(r'\d+',pieces[1]), 'Malformed literal GRIB index')
        parsed.append((int(pieces[1]),pieces,line))
    offsets=[x[0] for x in parsed]
    need(offsets==sorted(set(offsets)) and offsets[0]==0 and offsets[-1]<parent_size,
         'Index offsets are not a complete ordered parent partition')
    lead=task['lead_hours']; result=[]
    roles={'provider_mean':{'ens mean','ENS=ens mean'},'control':{'ENS=low-res ctl'}}
    need(task['role'] in roles, 'Unrecognized ensemble role')
    for index,(offset,pieces,line) in enumerate(parsed):
        variable,level,description=pieces[3:6]
        if (variable,level) not in (('SOILW','0-0.1 m below ground'),('APCP','surface')):continue
        expected=f'{lead} hour fcst' if variable=='SOILW' else f'{lead-6}-{lead} hour acc fcst'
        need(pieces[2]=='d='+issue and description==expected and len(pieces)==7
             and pieces[6] in roles[task['role']], 'Selected field issue, interval or role differs')
        end=offsets[index+1]-1 if index+1<len(offsets) else parent_size-1
        need(20<=end-offset+1<=2*MIB, 'Selected field exceeds finite native-size quote bound')
        result.append(dict(start=offset,end=end,offset=offset,short_name=variable,level=level,
                           description=description,raw=line))
    need(len(result)==2 and {r['short_name'] for r in result}=={'SOILW','APCP'},
         'Exactly one surface precipitation and shallow-soil field required')
    return result


def replay_ledger(path, allowed):
    pending={}; responses={}; order=[]; totals=dict(requests=0,settled=0,body_bytes=0,header_bytes=0,
        uncertain_body_bytes=0,uncertain_header_bytes=0,unsettled_requests=0)
    with Path(path).open('rb') as stream:
        for line in stream:
            need(len(line)<=65536 and line.endswith(b'\n'), 'Truncated or oversized metadata ledger row')
            row=json.loads(line); event=row['event']; rid=row['request_id']
            if event=='metadata_request':
                need(rid==str(len(order)+1) and rid not in pending and len(order)<len(allowed)
                     and (row['method'],row['url'])==tuple(allowed[len(order)]), 'Ledger query domain or order differs')
                need(row['body_reservation']==(INDEX_CAP if row['method']=='GET' else 0)
                     and row['header_reservation']==RESPONSE_HEADER_CAP, 'Ledger exposure reservation differs')
                pending[rid]=dict(body=0,header=0,body_cap=row['body_reservation']); order.append((row['method'],row['url']))
                totals['requests']+=1
            elif event in ('metadata_body_charge','metadata_header_charge'):
                need(rid in pending, 'Unbound metadata charge'); part='body' if event=='metadata_body_charge' else 'header'
                seen,unknown=row['observed_bytes'],row['uncertain_bytes']
                need(type(seen) is int and type(unknown) is int and seen>=0 and unknown>=0 and seen+unknown>0)
                pending[rid][part]+=seen+unknown
                need(pending[rid][part]<=(RESPONSE_HEADER_CAP if part=='header' else pending[rid]['body_cap']))
                totals[part+'_bytes']+=seen+unknown; totals['uncertain_'+part+'_bytes']+=unknown
            elif event=='metadata_response':
                need(rid in pending and rid not in responses); responses[rid]=row
            elif event=='metadata_settled':
                need(rid in pending, 'Unbound metadata settlement'); pending.pop(rid); totals['settled']+=1
            else:need(False, 'Unknown metadata ledger event')
    totals['unsettled_requests']=len(pending)
    return dict(costs=totals,order=order,responses=responses)


def audit_chunk(authority, name, rows, receipt):
    output=Path(authority['root'])/'metadata'/('chunk='+name); allowed=query_order(rows)
    need(receipt['kind']=='gefs_expanded_metadata_chunk_receipt_v1' and receipt['status']=='PASS'
         and receipt['chunk']==name and receipt['plan']==authority['plan']
         and receipt['source']==authority['source']
         and receipt['ledger']['path']==str(output/'requests.jsonl')
         and all(type(receipt.get(k)) is type(v) and receipt.get(k)==v for k,v in FLAGS.items()),
         'Metadata receipt scope, source or flags changed')
    ledger=replay_ledger(checked(receipt['ledger']),allowed)
    need(ledger['order']==allowed and ledger['costs']==receipt['costs']
         and ledger['costs']['unsettled_requests']==0
         and ledger['costs']['uncertain_body_bytes']==ledger['costs']['uncertain_header_bytes']==0,
         'Independent metadata ledger closeout failed')
    need(len(receipt['parent_results'])==len(rows), 'Incomplete parent records')
    native=0
    for i,(row,reference) in enumerate(zip(rows,receipt['parent_results'])):
        value=read(checked(reference)); head=ledger['responses'][str(2*i+1)]; index=ledger['responses'][str(2*i+2)]
        key=hashlib.sha256(row['parent_key'].encode()).hexdigest()
        need(reference['path']==str(output/'parents'/(key+'.json'))
             and value['kind']=='rolling_gefs_parent_metadata_inventory'
             and value['source']==authority['source'] and value['plan']==authority['plan']
             and value['request_ledger_path']==str(output/'requests.jsonl')
             and value['parent_retrieval']=='current_HEAD' and value['index_retrieval']=='current_index_GET'
             and type(value['native_cache_bytes']) is int and value['native_cache_bytes']==0,
             'Parent reference, lineage, namespace or cache credit differs')
        need(all(type(value.get(k)) is type(v) and value.get(k)==v for k,v in FLAGS.items()),
             'Parent metadata flags changed')
        need(head['status']==index['status']==200 and value['task']==row['task'])
        parent=value['parent']; headers=head['headers']
        need(parent==dict(size=int(headers['Content-Length']),etag=headers['ETag'],last_modified=headers['Last-Modified']))
        raw=checked(value['index_payload']).read_bytes()
        need(len(raw)==int(index['headers']['Content-Length']) and value['index_payload']['path']==str(output/'indexes'/(hashlib.sha256(row['parent_key'].encode()).hexdigest()+'.idx')))
        ranges=selected_ranges(row['task'],raw,parent['size'])
        need(ranges==value['ranges'] and value['selected_native_bytes']==sum(r['end']-r['start']+1 for r in ranges))
        native+=value['selected_native_bytes']
    return dict(kind='gefs_expanded_metadata_chunk_acceptance_v1',status='PASS',chunk=name,parents=len(rows),
        fields=2*len(rows),selected_native_bytes=native,receipt=identity(output/'receipt.json'),
        source=authority['source'],plan=authority['plan'],ledger=receipt['ledger'],costs=ledger['costs'],
        independent_literal_range_replay=True,independent_ledger_replay=True,**FLAGS)


def _module(path, name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module


def authority(path, *, check_clock=True):
    a=read(path); need(a['kind']=='gefs_expanded_metadata_authority_v1' and a['root_review_approved'] is True
        and a['root']==str(ROOT) and Path(a['source']['path'])==Path(__file__).resolve(), 'Exact frozen metadata authority required')
    need(all(type(a.get(k)) is type(v) and a.get(k)==v for k,v in FLAGS.items()))
    need(a['phase'] in ('pilot','remaining') and a['wall_seconds']==(1800 if a['phase']=='pilot' else 43200))
    need(a['caps']==dict(body_bytes=BODY_CAP,header_bytes=HEADER_CAP,index_bytes=INDEX_CAP,
        response_header_bytes=RESPONSE_HEADER_CAP,chunk_seconds=3600,exact_attempts=1))
    if check_clock:need(datetime.now(timezone.utc)<datetime.fromisoformat(a['expires_utc']), 'Finite phase authority expired')
    for ref in a['sources']:checked(ref)
    checked(a['source']); plan=read(checked(a['plan'])); profile=read(checked(a['resource_profile']))
    need(plan['kind']=='gefs_expanded_metadata_plan_v1' and plan['counts']['parents']==5208
         and plan['counts']['requests']==10416 and plan['counts']['requests_with_prior_attempts']==0)
    need(a['groups']==chunk_groups(plan,a['phase']) and profile['scope_plan']==a['plan'])
    checked(a['reuse']); reuse=read(a['reuse']['path'])
    need(reuse['status']=='PASS' and reuse['compact_manifest_independently_replayed'] is True
         and reuse['network_requests']==0 and reuse['source_adopted'] is False
         and reuse['historical_uncovered_packet_parents']==5208, 'Qualified complete reuse audit required')
    need(a['inherited_attempts']==216932 and a['maximum_requests']==(64 if a['phase']=='pilot' else 10352))
    if a['phase']=='remaining':
        prior=read(checked(a['pilot_acceptance'])); need(prior['status']=='PASS' and prior['plan']==a['plan']
            and prior['parents']==32 and prior['source']==a['source']
            and prior['worker_physically_closed'] is True
            and all(type(prior.get(k)) is type(v) and prior.get(k)==v for k,v in FLAGS.items()),
            'Closed independent pilot required')
        need(a['prior_costs']==prior['costs'], 'Pilot spend cannot be reset')
    return a,plan,profile


def prepare(root, plan_path, phase):
    import gefs_expanded_resources as resources
    root=Path(root); need(root==ROOT and phase in ('pilot','remaining'))
    plan_ref=identity(Path(plan_path).resolve()); plan=read(checked(plan_ref)); groups=chunk_groups(plan,phase)
    query_order(plan['rows'])
    need(len(set(plan['pilot_row_indices']) | {i for g in chunk_groups(plan,'remaining') for i in g['row_indices']})==5208,
         'Pilot and continuation must cover the complete parent domain')
    reuse=identity(root/'reuse_r02/completion.json'); reuse_value=read(reuse['path'])
    need(reuse_value['status']=='PASS' and reuse_value['compact_manifest_independently_replayed'] is True)
    checked(reuse_value['manifest']); checked(reuse_value['provenance'])
    target=root/(phase+'.authority.json'); need(not target.exists(), 'Spent phase authority cannot be recreated')
    source_dir=root/'sources'
    if phase=='pilot':
        preliminary=resources.prepare_profile(root,plan_ref)
        resources.guard(preliminary,incoming=256*1024,full=True)
        source_dir.mkdir(exist_ok=False)
        for name in (*HELPERS,'audit_gefs_expanded_phase.py',Path(__file__).name):
            source=Path(__file__).resolve().parent/name; raw=checked(identity(source)).read_bytes()
            with (source_dir/name).open('xb') as stream:stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        frozen=_module(source_dir/'gefs_expanded_resources.py','_expanded_frozen_prepare_resource')
        profile=frozen.prepare_profile(root,plan_ref); prior={}; pilot=None
    else:
        pilot=identity(root/'pilot.accepted.json'); accepted=read(checked(pilot))
        need(accepted['status']=='PASS' and accepted['plan']==plan_ref and accepted['worker_physically_closed'] is True)
        observed=read(root/'pilot.watch.final.json'); watch=read(root/'pilot.watch.launch.json')['watcher']
        actual=process(watch['pid'])
        need(observed['status']=='PASS' and observed['process_closed'] is True and observed['signals']==[]
             and (not actual.get('alive') or actual['start_ticks']!=watch['start_ticks']),
             'Pilot independent watcher must also physically close before continuation')
        final=read(checked(accepted['final'])); profile=read(checked(final['profile'])); prior=accepted['costs']
        frozen=_module(source_dir/'gefs_expanded_resources.py','_expanded_frozen_prepare_resource')
        frozen.guard(profile,full=True)
    profile_ref=write_new(root/(phase+'.resource_profile.json'),profile)
    sources=[identity(path) for path in sorted(source_dir.iterdir())]
    source=next(ref for ref in sources if Path(ref['path']).name==Path(__file__).name)
    wall=1800 if phase=='pilot' else 43200
    value=dict(kind='gefs_expanded_metadata_authority_v1',root_review_approved=True,root=str(root),phase=phase,
        source=source,sources=sources,plan=plan_ref,resource_profile=profile_ref,reuse=reuse,groups=groups,
        pilot_acceptance=pilot,prior_costs=prior,maximum_requests=sum(2*len(g['row_indices']) for g in groups),
        inherited_attempts=216932,inherited_scope=plan['scope'],wall_seconds=wall,
        expires_utc=(datetime.now(timezone.utc)+timedelta(seconds=wall+600)).isoformat(),
        caps=dict(body_bytes=BODY_CAP,header_bytes=HEADER_CAP,index_bytes=INDEX_CAP,
                  response_header_bytes=RESPONSE_HEADER_CAP,chunk_seconds=3600,exact_attempts=1),**FLAGS)
    frozen.guard(profile,incoming=len(canonical(value)),full=True)
    ref=write_new(target,value)
    return dict(authority=ref,frozen_source=source,phase=phase,requests=value['maximum_requests'],**FLAGS)


def process(pid):
    import guard_gefs_existing_parent as pinned
    return pinned.process_identity(pid)


def _lock(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW); stream=os.fdopen(fd,'rb')
    try:
        row=os.fstat(fd); need(row.st_nlink==1 and row.st_ino==Path(path).lstat().st_ino)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB); return stream
    except BaseException:stream.close(); raise


def worker(path):
    import gefs_expanded_resources as resources
    import inventory_rolling_gefs_metadata as transport
    a,plan,profile=authority(path); root=Path(a['root']); phase=a['phase']; started=time.monotonic()
    while not (root/(phase+'.launch.json')).exists():
        need(time.monotonic()-started<20,'Launch handshake timeout'); time.sleep(.05)
    launch_value=read(root/(phase+'.launch.json'))
    need(process(os.getpid())['start_ticks']==launch_value['worker']['start_ticks'])
    deadline=min(launch_value['deadline_epoch'],datetime.fromisoformat(a['expires_utc']).timestamp())
    locks=[]; chunks=[]; reports=[]; budget=None; current=None; error=None
    def timeout(*_):raise TimeoutError('Finite metadata chunk or phase deadline')
    signal.signal(signal.SIGALRM,timeout); signal.signal(signal.SIGTERM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.01,deadline-time.time()))
    def guard(*,incoming=0,full=False):
        need(time.time()<deadline,'Finite overall metadata deadline')
        watcher=read(root/(phase+'.watch.ready.json'))['watcher']; actual=process(watcher['pid'])
        need(actual.get('alive') and actual['start_ticks']==watcher['start_ticks']
             and actual['argv']==watcher['argv'],'Independent metadata watcher absent')
        for ref in a['sources']:checked(ref)
        return resources.guard(profile,incoming=incoming,full=full,current_chunk=current)
    try:
        locks=[_lock(p) for p in resources.lock_paths(profile)]
        while not (root/(phase+'.watch.ready.json')).exists():
            need(time.monotonic()-started<30,'Watcher handshake timeout'); time.sleep(.1)
        guard(full=True); (root/'metadata').mkdir(exist_ok=True)
        for group in a['groups']:
            current=group['name']; rows=[plan['rows'][i] for i in group['row_indices']]
            chunk_deadline=min(deadline,time.time()+3600)
            signal.setitimer(signal.ITIMER_REAL,max(.01,chunk_deadline-time.time()))
            guard(full=True); output=root/'metadata'/('chunk='+current); output.mkdir(exist_ok=False)
            (output/'parents').mkdir(); (output/'indexes').mkdir()
            prior=dict(a['prior_costs'])
            for report in reports:
                for key,value in report.items():prior[key]=prior.get(key,0)+value
            budget=Budget(output,query_order(rows),guard,time.monotonic()+chunk_deadline-time.time(),prior)
            replace_state(root/(phase+'.heartbeat.json'),dict(phase=phase,chunk=current,
                chunk_deadline_epoch=chunk_deadline,authority=identity(path),utc=now(),**FLAGS))
            refs=[]
            for row in rows:
                head=transport.request_once('HEAD',row['task']['url'],budget)
                index=transport.request_once('GET',row['task']['url']+'.idx',budget)
                raw=index['body']; ranges=selected_ranges(row['task'],raw,head['metadata']['size'])
                key=hashlib.sha256(row['parent_key'].encode()).hexdigest()
                guard(incoming=len(raw)); destination=output/'indexes'/(key+'.idx')
                with destination.open('xb') as stream:stream.write(raw); stream.flush(); os.fsync(stream.fileno())
                record=dict(kind='rolling_gefs_parent_metadata_inventory',task=row['task'],parent=head['metadata'],
                    index_payload=identity(destination),ranges=ranges,selected_native_bytes=sum(r['end']-r['start']+1 for r in ranges),
                    native_cache_bytes=0,parent_retrieval='current_HEAD',index_retrieval='current_index_GET',
                    request_ledger_path=str(budget.ledger),source=a['source'],plan=a['plan'],**FLAGS)
                guard(incoming=len(canonical(record))); refs.append(write_new(output/'parents'/(key+'.json'),record))
            costs=budget.summary(); budget.close(); budget=None
            receipt=dict(kind='gefs_expanded_metadata_chunk_receipt_v1',status='PASS',chunk=current,
                source=a['source'],plan=a['plan'],parent_results=refs,ledger=identity(output/'requests.jsonl'),costs=costs,**FLAGS)
            guard(incoming=len(canonical(receipt)),full=True); receipt_ref=write_new(output/'receipt.json',receipt)
            accepted=audit_chunk(a,current,rows,receipt)
            guard(incoming=len(canonical(accepted))); accepted_ref=write_new(output/'accepted.json',accepted)
            profile=resources.close_chunk(profile,current,accepted_ref,len(rows)); current=None
            guard(incoming=len(canonical(profile)),full=True)
            profile_ref=write_new(root/(phase+'.profile.%02d.json'%(len(chunks)+1)),profile)
            chunks.append(dict(name=group['name'],receipt=receipt_ref,acceptance=accepted_ref)); reports.append(costs)
            replace_state(root/(phase+'.heartbeat.json'),dict(phase=phase,completed_chunks=len(chunks),
                chunk_deadline_epoch=deadline,authority=identity(path),utc=now(),**FLAGS))
        costs={key:sum(report[key] for report in reports) for key in reports[0]}
        need(costs['requests']==a['maximum_requests'] and costs['unsettled_requests']==0)
        result=dict(status='PASS',kind='gefs_expanded_metadata_phase_receipt_v1',phase=phase,
            authority=identity(path),profile=profile_ref,chunks=chunks,costs=costs,
            wall_seconds=time.monotonic()-started,finished_utc=now(),
            actual_rlimits={k:list(resource.getrlimit(getattr(resource,k))) for k in
                ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')},**FLAGS)
    except BaseException as exc:
        error=exc; result=dict(status='HOLD',phase=phase,error_type=type(exc).__name__,reason=str(exc),
            chunks=chunks,partial_costs=None if budget is None else budget.summary(),finished_utc=now(),**FLAGS)
    finally:
        if budget is not None:budget.close()
        signal.setitimer(signal.ITIMER_REAL,0)
        write_new(root/(phase+'.final.json'),result)
        for stream in locks:stream.close()
    if error is not None:raise error
    return result


def limits(worker_process):
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(14400,14520) if worker_process else (600,660))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*MIB,32*MIB) if worker_process else (4*MIB,4*MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))


def launch(path):
    import supervise_gefs_partial_batches as supervision
    a,_,_=authority(path); root=Path(a['root']); phase=a['phase']
    need(not (root/(phase+'.launch.json')).exists() and not (root/(phase+'.final.json')).exists(),
         'Spent phase cannot be relaunched')
    environment=dict(os.environ)
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        environment[key]='1'
    environment['PYTHONDONTWRITEBYTECODE']='1'
    source=identity(Path(__file__).resolve()); argv=[sys.executable,'-B',source['path'],'--authority',str(path),'--worker']
    stdout=(root/(phase+'.stdout.log')).open('xb'); stderr=(root/(phase+'.stderr.log')).open('xb')
    child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True,
        preexec_fn=lambda:limits(True),env=environment); witness=None; observer=None; observed=None
    try:
        witness=supervision.record(child,argv,source)
        write_new(root/(phase+'.launch.json'),dict(authority=identity(path),worker=witness,
            launched_utc=now(),deadline_epoch=time.time()+a['wall_seconds']))
        args=[sys.executable,'-B',source['path'],'--authority',str(path),'--watch']
        observer=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            start_new_session=True,preexec_fn=lambda:limits(False),env=environment)
        observed=supervision.record(observer,args,source)
        write_new(root/(phase+'.watch.launch.json'),dict(watcher=observed,utc=now()))
    except BaseException:
        if observer is not None:supervision.stop_child(observer,observed)
        supervision.stop_child(child,witness); raise
    finally:stdout.close(); stderr.close()
    return dict(status='LAUNCHED',phase=phase,worker=witness,watcher=observed,**FLAGS)


def watch(path):
    import guard_gefs_existing_parent as pinned
    a,_,_=authority(path,check_clock=False); root=Path(a['root']); phase=a['phase']
    launch_value=read(root/(phase+'.launch.json')); target=launch_value['worker']
    own=process(os.getpid()); own.pop('exists',None); own.pop('alive',None); own.pop('ppid',None)
    own['source']=identity(Path(__file__).resolve())
    write_new(root/(phase+'.watch.ready.json'),dict(watcher=own,utc=now()))
    signals=[]; audit=None; failure=None; overall=launch_value['deadline_epoch']
    def expired(*_):raise TimeoutError('Finite metadata watcher lifetime')
    signal.signal(signal.SIGALRM,expired); signal.setitimer(signal.ITIMER_REAL,max(.01,overall-time.time()+600))
    try:
        while pinned._live(target,pinned.process_identity):
            deadline=overall; heartbeat=root/(phase+'.heartbeat.json')
            if heartbeat.exists():
                state=read(heartbeat); need(state['authority']==identity(path) and state['phase']==phase)
                deadline=min(deadline,state['chunk_deadline_epoch'])
            if time.time()>=deadline:
                for number,pause in ((signal.SIGTERM,15),(signal.SIGKILL,5)):
                    if not pinned._live(target,pinned.process_identity):break
                    def permitted():checked(target['source']); need(time.time()>=deadline)
                    replace_state(root/(phase+'.watch.signal.json'),dict(pid=target['pid'],signal=number,utc=now()))
                    pinned._send_pinned(target,number,permitted); signals.append(number)
                    until=time.monotonic()+pause
                    while time.monotonic()<until and pinned._live(target,pinned.process_identity):time.sleep(.2)
                break
            time.sleep(5)
        need(not pinned._live(target,pinned.process_identity),'Worker remains alive after finite deadline')
        need(not signals,'Signalled phases require manual review')
        for ref in a['sources']:checked(ref)
        def offline(event,args):
            if event in ('socket.connect','socket.getaddrinfo','subprocess.Popen'):raise RuntimeError('Offline closeout prohibits network/process launch')
        sys.addaudithook(offline)
        import audit_gefs_expanded_phase
        audit=audit_gefs_expanded_phase.audit_phase(path)
    except BaseException as exc:failure=dict(error_type=type(exc).__name__,reason=str(exc))
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        result=dict(status='PASS' if audit is not None and failure is None else 'HOLD',phase=phase,
            process_closed=not pinned._live(target,pinned.process_identity),signals=signals,audit=audit,
            failure=failure,finished_utc=now(),actual_rlimits={k:list(resource.getrlimit(getattr(resource,k)))
                for k in ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')},**FLAGS)
        write_new(root/(phase+'.watch.final.json'),result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root'); parser.add_argument('--plan'); parser.add_argument('--phase',choices=('pilot','remaining'))
    parser.add_argument('--authority'); mode=parser.add_mutually_exclusive_group(required=True)
    for name in ('prepare','launch','worker','watch','audit'):mode.add_argument('--'+name,action='store_true')
    args=parser.parse_args()
    if args.prepare:
        need(args.root and args.plan and args.phase); result=prepare(args.root,args.plan,args.phase)
    else:
        need(args.authority)
        if args.audit:
            from audit_gefs_expanded_phase import audit_phase
            result=audit_phase(args.authority)
        else:result=launch(args.authority) if args.launch else worker(args.authority) if args.worker else watch(args.authority)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
