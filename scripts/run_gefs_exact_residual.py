#!/usr/bin/env python3
"""One finite cache-preserving completion of the reviewed r03 GEFS packet.

No old namespace is resumed. Cached fields are references, never fictional HTTP
requests. A separate actual offline qualification precedes the single-use claim.
Scientific adoption, article edits and model fits are outside this interface.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

import run_gefs_dual_site as common
engine = common.engine
decoder = engine.qualification
MIB=1024**2; GIB=1024**3
OLD=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_dual_site_native_20261213_r03')
OLD_AUTHORITY_SHA='b020bb0f2bc950a604ed69c8985c32f5e482d9407677dc4f3eaac046b1d8ebae'
OLD_FINAL_SHA='f0f06375a86eafd95a7deae31ce87c71b2e9b88ad488c747a20bf852b2e762af'
SPENT=OLD.parent/'gefs_exact_residual_20261213_r01'
SPENT_AUTHORITY_SHA='e3ec0dc15419aadb17b8d9be20fe1ac3650ce8fdbf12ec8608a726019d197a97'
SPENT_FINAL_SHA='faf1752733914ea2b823c15007ce1c2d95de7500b6452409dc30897fb7687f62'
CLAIM=OLD.parent/'gefs_exact_residual_faf175273391.claim.json'
REQUESTS=5
CACHED=171
BODY=462595
NAME='run_gefs_exact_residual.py'
SOURCES=common.SOURCES+(NAME,)
FLAGS=engine.FLAGS
STOP=False
need=common.need; identity=common.identity; checked=common.checked; read=common.read; new=common.new


def tree_seal(root):
    """Bounded metadata seal, supplemented by full native redecoding in qualification."""
    root=Path(root);need(root.resolve()==root and not root.is_symlink(),'UNSAFE_SEALED_ROOT')
    entries=[];pending=[root];logical=allocated=files=directories=0
    while pending:
        p=pending.pop();s=p.lstat()
        need(not stat.S_ISLNK(s.st_mode),'SEALED_SYMLINK_REFUSED')
        if stat.S_ISDIR(s.st_mode):
            directories+=1;need(directories<=512,'SEALED_DIRECTORY_BOUND')
            pending.extend(sorted(p.iterdir(),reverse=True))
        else:
            need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=32*MIB,'SEALED_FILE_INVALID')
            files+=1;logical+=s.st_size
            need(files<=40000 and logical<=4*GIB,'SEALED_FILE_OR_SIZE_BOUND')
        allocated+=s.st_blocks*512
        entries.append([str(p.relative_to(root)),s.st_dev,s.st_ino,s.st_mode,s.st_size,
                        s.st_mtime_ns,s.st_ctime_ns,s.st_blocks])
    return dict(root=str(root),entries_sha256=engine.digest(sorted(entries)),
                logical_bytes=logical,allocated_bytes=allocated,files=files,directories=directories)


def base_predecessor(replay=False):
    ar=identity(OLD/'campaign.authority.json');fr=identity(OLD/'campaign.final.json')
    need(ar['sha256']==OLD_AUTHORITY_SHA and fr['sha256']==OLD_FINAL_SHA,'REVIEWED_SPENT_PREDECESSOR_REQUIRED')
    a=read(checked(ar));f=read(checked(fr));wref=identity(OLD/'campaign.watch.final.json');w=read(wref['path'])
    need(f['status']==w['status']=='HOLD' and f['phase']=='PRODUCTION'
         and f['category']=='OWNED_CHILD_FAILED' and f['accepted_fields']==10240,
         'EXACT_PREDECESSOR_HOLD_REQUIRED')
    need(w['final']==fr and w['worker_physically_closed'] is True and not w['signals']
         and not w['remote_cleanup'] and all(x['closed'] and not x['signals'] for x in w['children']),
         'PREDECESSOR_PHYSICAL_CLOSURE_REQUIRED')
    for name,key in [('campaign.launch.json','worker'),('campaign.watch.launch.json','watcher')]:
        need(not common.alive(read(OLD/name)[key]),'PREDECESSOR_STILL_ALIVE')
    for ref in a['sources']:checked(ref)
    ancestor=common.predecessor_usage(a)
    mr=identity(OLD/'native.manifest.json');manifest=read(mr['path'])
    need(dict(bytes=mr['bytes'],sha256=mr['sha256'])==read(OLD/'campaign.preflight.json')['manifest'],
         'ORIGINAL_PREPARATION_MANIFEST_CHANGED')
    byid={x['field_id']:x for x in manifest['fields']};seen=set();costs=Counter();fixtures={};days=[]
    need(len(f['accepted'])==87,'EXACT_ACCEPTED_COMPONENT_DOMAIN_REQUIRED')
    for entry in f['accepted']:
        need(read(OLD/(entry['batch_id']+'.accepted.json'))==entry,'ACCEPTED_RECEIPT_CHANGED')
        batch=read(checked(entry['batch']));checked(entry['final'])
        engine.validate_batch(batch,check_deadline=False)
        need(all(x==byid[x['field_id']] for x in batch['fields']),'ACCEPTED_FIELD_SUBSTITUTED')
        keys={x['field_id'] for x in batch['fields']}
        need(not seen.intersection(keys),'DUPLICATE_ACCEPTED_FIELD');seen.update(keys)
        out=Path(entry['output']);journal=read_events(out/'requests.jsonl')
        outcomes={x['field_id']:x for x in journal if x['event']=='outcome'}
        for row in batch['fields']:
            key=row['field_id'];fixtures[key]=dict(row=row,native=identity(out/'native'/(key+'.grib2')),
                qualified=identity(out/'qualified'/(key+'.json')),response=outcomes[key]['response'],
                header_bytes=outcomes[key]['observed_header_bytes'])
        if replay:need(engine.audit_batch(batch,out)==entry['result'],'ACCEPTED_NATIVE_REPLAY_CHANGED')
        days.extend(read(out/'daily.json'))
        for k in ('requests','body_reserved_or_observed_bytes','header_reserved_or_observed_bytes',
                  'uncertain_body_bytes','uncertain_header_bytes'):costs[k]+=entry['result'][k]
    partial=Path(a['store'])/'P076-local';pr=identity(partial/'requests.jsonl')
    events=read_events(checked(pr));pb=read(OLD/'batches/P076-local.json')
    engine.validate_batch(pb,check_deadline=False)
    intents={x['field_id']:x for x in events if x['event']=='intent'}
    outcomes={x['field_id']:x for x in events if x['event']=='outcome'}
    published={x['field_id']:x for x in events if x['event']=='published'}
    need(len(intents)==len(outcomes)==120 and len(published)==119,'EXACT_PARTIAL_COUNTS_REQUIRED')
    failed=[k for k,v in outcomes.items() if not v['success']]
    need(len(failed)==1 and set(intents)-set(published)==set(failed),'EXACT_FAILED_ATTEMPT_REQUIRED')
    partial_result=read(partial/'batch.final.json')
    if replay:
        actual=engine.audit_batch(pb,partial)
        need(actual['status']=='HOLD' and actual['qualified_fields']==119,'PARTIAL_NATIVE_REPLAY_CHANGED')
    for k in costs:costs[k]+=partial_result[k]
    cache=[]
    for key in sorted(published):
        need(key not in seen and byid[key] in pb['fields'],'PARTIAL_FIELD_SUBSTITUTED')
        cache.append(dict(row=byid[key],native=identity(partial/'native'/(key+'.grib2')),
            qualified=identity(partial/'qualified'/(key+'.json')),response=outcomes[key]['response'],
            header_bytes=outcomes[key]['observed_header_bytes']))
    missing=set(byid)-seen-set(published)
    need(len(seen)==10240 and len(missing)==57 and len(missing-set(intents))==56,
         'EXACT_RESIDUAL_PARTITION_REQUIRED')
    order=failed+sorted(missing-set(failed))
    rows=[byid[k] for k in order]
    need(sum(length(x) for x in rows)==5254194 and costs['requests']==10360
         and costs['uncertain_body_bytes']==96132 and costs['uncertain_header_bytes']==266240,
         'SPENT_OR_RESIDUAL_COSTS_CHANGED')
    need(not (OLD/'batches/P077-local.json').exists(),'UNEXPECTED_SECOND_GRANT')
    plan=dict(kind='gefs_exact_residual_plan_v1',predecessor_authority=ar,predecessor_final=fr,
        predecessor_watch=wref,original_manifest=mr,partial_journal=pr,cache=cache,missing=rows,
        prior_attempts={k:int(k in intents) for k in order},prior_costs=dict(costs),ancestor_usage=ancestor,
        original_qualification=a['qualification'],metadata_resource_profile=manifest['closed_metadata_resource_profile'],
        old_control=tree_seal(OLD),old_store=tree_seal(Path(a['store'])),
        original_scope_plan=manifest['scope_plan'],**FLAGS)
    return plan,fixtures,days


def predecessor(replay=False):
    """Preserve the first spent continuation, including its successful retry."""
    plan,fixtures,days=base_predecessor(replay)
    ar=identity(SPENT/'residual.authority.json');fr=identity(SPENT/'final.json')
    need(ar['sha256']==SPENT_AUTHORITY_SHA and fr['sha256']==SPENT_FINAL_SHA,
         'REVIEWED_PARTIAL_CONTINUATION_REQUIRED')
    a=read(checked(ar));f=read(checked(fr));wr=identity(SPENT/'watch.final.json');w=read(wr['path'])
    need(f['status']==w['status']=='HOLD' and w['worker_physically_closed'] is True
         and not w['signals'] and w['final']==fr,'PARTIAL_CONTINUATION_CLOSURE_REQUIRED')
    for name,key in [('launch.json','worker'),('watch.launch.json','watcher')]:
        need(not common.alive(read(SPENT/name)[key]),'PARTIAL_CONTINUATION_STILL_ALIVE')
    for ref in a['sources']:checked(ref)
    need(read(checked(a['plan']))==plan and read(a['claim_path'])['authority']==ar,
         'PARTIAL_CONTINUATION_ANCESTRY_CHANGED')
    root=Path(a['store']);records,costs=audit_new(plan,root)
    need(len(records)==52 and costs['requests']==53 and costs['qualified_fields']==52
         and costs['body_reserved_or_observed_bytes']==4885710
         and costs['uncertain_body_bytes']==94111 and costs['uncertain_header_bytes']==266240
         and all(costs[k]==f['new_costs'][k] for k in f['new_costs']),
         'EXACT_PARTIAL_CONTINUATION_COUNTS_REQUIRED')
    events=read_events(root/'requests.jsonl')
    outcomes={x['field_id']:x for x in events if x['event']=='outcome'}
    published={x['field_id']:x for x in events if x['event']=='published'}
    byid={x['field_id']:x for x in plan['missing']}
    failed=[k for k,x in outcomes.items() if not x['success']]
    need(len(failed)==1 and plan['prior_attempts'][failed[0]]==0
         and plan['missing'][0]['field_id'] in published,'ONLY_ONCE_ATTEMPTED_FAILED_FIELD_REQUIRED')
    extra=[dict(row=byid[k],native=identity(root/'native'/(k+'.grib2')),
        qualified=identity(root/'qualified'/(k+'.json')),response=outcomes[k]['response'],
        header_bytes=outcomes[k]['observed_header_bytes']) for k in sorted(published)]
    remaining=failed+sorted(set(byid)-set(outcomes))
    plan['cache']+=extra;plan['missing']=[byid[k] for k in remaining]
    plan['prior_attempts']={k:int(k in outcomes) for k in remaining}
    for k in plan['prior_costs']:plan['prior_costs'][k]+=costs[k]
    plan['spent_continuation']=dict(authority=ar,final=fr,watch=wr,
        control=tree_seal(SPENT),store=tree_seal(root))
    need(plan['prior_costs']['requests']==10413 and sum(length(x) for x in plan['missing'])==BODY,
         'EXACT_SECOND_RESIDUAL_COST_REQUIRED')
    return plan,fixtures,days


def length(row):return row['range']['end']-row['range']['start']+1


def read_events(path):
    raw=engine.bound_bytes(path)
    need(not raw or raw.endswith(b'\n'),'TORN_RESIDUAL_JOURNAL')
    rows=[engine.parse_json(x) for x in raw.splitlines()]
    need(all(x['sequence']==i for i,x in enumerate(rows,1)),'RESIDUAL_SEQUENCE_CHANGED')
    return rows


def source_check(a, *, preparing=False):
    need(len(a['sources'])==len(SOURCES) and {Path(x['path']).name for x in a['sources']}==set(SOURCES),
         'EXACT_RESIDUAL_SOURCE_REGISTRY_REQUIRED')
    for ref in a['sources']:
        need(Path(ref['path'])==Path(a['root'])/'sources'/Path(ref['path']).name,'UNBOUND_RESIDUAL_SOURCE')
        checked(ref)
    actual=identity(Path(__file__).resolve())
    entry=next(x for x in a['sources'] if Path(x['path']).name==NAME)
    need(actual==entry or preparing and all(actual[k]==entry[k] for k in ('bytes','sha256')),
         'FROZEN_RESIDUAL_ENTRY_REQUIRED')


def validate_plan(plan):
    rows=plan['missing'];cache=plan['cache'];newids=[x['field_id'] for x in rows]
    oldids=[x['row']['field_id'] for x in cache]
    need(len(rows)==REQUESTS and len(cache)==CACHED and len(set(newids+oldids))==176,'RESIDUAL_CACHE_PARTITION_INVALID')
    need(set(plan['prior_attempts'])==set(newids) and list(plan['prior_attempts'].values()).count(1)==1
         and all(type(x) is int and x in (0,1) for x in plan['prior_attempts'].values())
         and plan['prior_attempts'][newids[0]]==1,'RETRY_FIRST_OR_ATTEMPT_LIMIT_INVALID')
    need(sum(length(x) for x in rows)==BODY,'RESIDUAL_BYTE_QUOTE_CHANGED')
    need(all(type(plan.get(k)) is type(v) and plan[k]==v for k,v in FLAGS.items()),
         'RESIDUAL_PLAN_PROMOTION_FORBIDDEN')
    # Validate complete-day context, not an artificial 176-request live grant.
    proposal=dict(kind='gefs_parallel_native_batch_v1',batch_id='offline-composite-context',site='local',
        fields=[x['row'] for x in cache]+rows,deadline_epoch=time.time()+1800,**FLAGS)
    proposal['caps']=dict(requests=176,body_bytes=sum(length(x) for x in proposal['fields']),
        header_bytes=176*engine.HEADER_RESERVE,maximum_workers=1,wall_seconds=1800,**engine.minimum_storage(proposal))
    engine.validate_batch(proposal,1)


def cached_records(cache):
    result=[]
    for item in cache:
        raw=engine.bound_bytes(checked(item['native']),decoder.MAX_MESSAGE_BYTES)
        record=decoder.qualify_field(raw,item['row'],response=item['response'])
        need(record==read(checked(item['qualified'])),'REUSED_NATIVE_RECORD_CHANGED')
        result.append(record)
    return result


def safe_error(error):
    original=error.__context__ if isinstance(error,engine.FetchFailure) and error.__context__ is not None else error
    name=type(original).__name__
    return name if re.fullmatch('[A-Za-z_][A-Za-z0-9_]{0,63}',name) else 'UNCLASSIFIED_FAILURE'


def safe_failure_reason(error):
    """Keep only enumerated transport reasons, never arbitrary exception text."""
    context=error.__context__ if isinstance(error,engine.FetchFailure) else error
    value=context.args[0] if context is not None and context.args else None
    allowed={'DUPLICATE_OR_MISSING_HEADER','RESPONSE_URL_CHANGED','HEADER_COUNT_OR_DUPLICATE_INVALID',
        'HEADER_RESERVATION_EXCEEDED','TRUNCATED_OR_OVERLONG_BODY','BATCH_EXPIRED',
        'BODY_LENGTH_INVALID','HEADER_CHARGE_INVALID'}
    return value if type(value) is str and value in allowed else 'UNCLASSIFIED_TRANSPORT_REASON'


def acquire(rows,prior,fetcher,journal,publish,guard,deadline):
    """Serial, one-attempt transport; cache reads never pass through this function."""
    need(len(rows)==len({x['field_id'] for x in rows})==len(prior)==REQUESTS
         and set(prior)=={x['field_id'] for x in rows}
         and all(type(v) is int and v in (0,1) for v in prior.values())
         and sum(prior.values())==1 and prior[rows[0]['field_id']]==1,
         'EXACT_SERIAL_ATTEMPT_DOMAIN_REQUIRED')
    records=[]
    for row in rows:
        need(time.time()<deadline,'RESIDUAL_ACQUISITION_DEADLINE')
        guard();key=row['field_id']
        journal.event(dict(event='intent',field_id=key,method='GET',url=row['url'],parent=row['parent'],
            range=row['range'],field_digest=engine.digest(row),reserved_body_bytes=length(row),
            reserved_header_bytes=engine.HEADER_RESERVE,previous_attempts=prior[key]))
        try:
            value=fetcher(row,deadline);out=engine._outcome(row,value)
        except BaseException as error:
            journal.event(dict(event='outcome',field_id=key,success=False,category='HTTP_OR_PAYLOAD_FAILURE',
                safe_error_type=safe_error(error),safe_failure_reason=safe_failure_reason(error),
                observed_body_bytes=max(0,min(length(row),getattr(error,'body_bytes',0))),
                observed_header_bytes=max(0,min(engine.HEADER_RESERVE,getattr(error,'header_bytes',0))),
                body_uncertain_bytes=length(row),header_uncertain_bytes=engine.HEADER_RESERVE))
            raise ValueError('EXACT_RESIDUAL_HTTP_FAILURE:'+safe_error(error)) from None
        journal.event(out)
        record=decoder.qualify_field(value['raw'],row,response=value['response'])
        publish(row,value['raw'],record)
        journal.event(dict(event='published',field_id=key,qualified_sha256=engine.digest(record)))
        records.append(record)
    return records


def admission(a,plan,*,preparing=False):
    root=Path(a['root']);store=Path(a['store']);source_check(a,preparing=preparing)
    need(root.stat().st_dev==a['data_device'] and store.stat().st_dev==a['home_device']
         and a['data_device']!=a['home_device'],'BOUND_RESIDUAL_FILESYSTEM_CHANGED')
    control=common.usage(root);native=common.usage(store)
    need(control['allocated_bytes']<=16*MIB and native['allocated_bytes']<=16*MIB,'RESIDUAL_STORAGE_CAP')
    df=shutil.disk_usage(root).free;hf=shutil.disk_usage(store).free
    dr=70*GIB+320*MIB+max(0,16*MIB-control['allocated_bytes'])+4096
    hr=30*GIB+320*MIB+max(0,16*MIB-native['allocated_bytes'])
    need(df>=dr and hf>=hr,'RESIDUAL_VOLUME_RESERVE_FAILED')
    # The closed candidate's measured scope is obtained by the actual guard at
    # qualification/worker entry; this field is bound in that qualification.
    closed_bytes=a['closed_metadata_logical_bytes']
    joint=closed_bytes+plan['ancestor_usage']['logical_bytes']+plan['old_control']['logical_bytes']\
        +plan['old_store']['logical_bytes']+32*MIB+8192\
        +sum(plan['spent_continuation'][k]['logical_bytes'] for k in ('control','store'))
    need(joint<=6*GIB,'RESIDUAL_JOINT_LOGICAL_CAP')
    return dict(data_free_bytes=df,data_required_bytes=dr,home_free_bytes=hf,home_required_bytes=hr,
        prospective_joint_logical_bytes=joint,joint_logical_cap_bytes=6*GIB,control=control,native=native)


def prepare(root,store):
    root=Path(root).absolute();store=Path(store).absolute()
    need(not CLAIM.exists(),'RESIDUAL_ALREADY_CLAIMED')
    need(not root.exists() and not store.exists() and root.parent.resolve()==root.parent
         and store.parent.resolve()==store.parent and root.parent.stat().st_dev!=store.parent.stat().st_dev,
         'NEW_TWO_VOLUME_RESIDUAL_NAMESPACES_REQUIRED')
    plan,_,_=predecessor();validate_plan(plan)
    manifest=read(plan['original_manifest']['path'])
    _,_,locks,closed=common.load_closed_resources(manifest)
    for handle in locks:handle.close()
    root.mkdir(mode=0o700);store.mkdir(mode=0o700);(root/'sources').mkdir(mode=0o700)
    for name in SOURCES:engine.write_new(root/'sources'/name,engine.bound_bytes(Path(__file__).resolve().parent/name,MIB))
    refs=[identity(root/'sources'/name) for name in SOURCES]
    olda=read(plan['predecessor_authority']['path'])
    table={Path(x['path']).name:x for x in olda['sources']}
    for x in refs:
        if Path(x['path']).name!=NAME:
            need(all(x[k]==table[Path(x['path']).name][k] for k in ('bytes','sha256')),'QUALIFIED_DEPENDENCY_CHANGED')
    pref=new(root/'residual.plan.json',plan)
    a=dict(kind='gefs_exact_residual_authority_v1',root=str(root),store=str(store),sources=refs,plan=pref,
        claim_path=str(CLAIM),maximum_requests=REQUESTS,maximum_body_bytes=BODY,
        maximum_header_bytes=REQUESTS*engine.HEADER_RESERVE,maximum_workers=1,
        expires_epoch=time.time()+3600,created_utc=common.now(),data_device=root.stat().st_dev,
        home_device=store.stat().st_dev,closed_metadata_logical_bytes=closed['candidate']['logical_bytes'],
        **FLAGS)
    new(root/'residual.authority.json',a)
    admission(a,plan,preparing=True)
    return identity(root/'residual.authority.json')


def authority(path):
    a=read(path);need(a['kind']=='gefs_exact_residual_authority_v1','RESIDUAL_AUTHORITY_KIND')
    root=Path(a['root']);store=Path(a['store'])
    need(Path(path)==root/'residual.authority.json' and root.resolve()==root and store.resolve()==store,
         'BOUND_RESIDUAL_NAMESPACES_REQUIRED')
    source_check(a);plan=read(checked(a['plan']));validate_plan(plan)
    need(a['maximum_requests']==REQUESTS and a['maximum_body_bytes']==BODY
         and a['maximum_header_bytes']==REQUESTS*engine.HEADER_RESERVE and a['maximum_workers']==1
         and a['claim_path']==str(CLAIM),'RESIDUAL_GRANT_CHANGED')
    need(all(type(a.get(k)) is type(v) and a[k]==v for k,v in FLAGS.items()),'RESIDUAL_PROMOTION_FORBIDDEN')
    return a,plan,root,store


def fixture_qualification(fixtures):
    byday=defaultdict(list)
    for item in fixtures.values():byday[item['row']['target_date']].append(item)
    chosen=[x for day in sorted(byday)[:11] for x in sorted(byday[day],key=lambda z:z['row']['field_id'])]
    need(len(chosen)==176,'ACTUAL_COMPLETE_FIXTURE_REQUIRED')
    baseline=cached_records(chosen);cached=baseline[:CACHED];items=chosen[CACHED:]
    outcomes=[];published=[]
    class MemoryJournal:
        def event(self,event):outcomes.append(event)
    table={x['row']['field_id']:x for x in items}
    def fetch(row,deadline):
        x=table[row['field_id']]
        return dict(raw=engine.bound_bytes(checked(x['native'])),response=x['response'],
                    observed_header_bytes=x['header_bytes'])
    def publish(row,raw,record):published.append(record)
    rows=[x['row'] for x in items];prior={x['field_id']:int(i==0) for i,x in enumerate(rows)}
    fresh=acquire(rows,prior,fetch,MemoryJournal(),publish,lambda:None,time.time()+300)
    need(decoder.aggregate_days(cached+fresh)==decoder.aggregate_days(baseline)
         and len(published)==REQUESTS and sum(x['event']=='intent' for x in outcomes)==REQUESTS,
         'ACTUAL_CACHED_NEW_COMPOSITION_FAILED')
    return dict(cached_fields=CACHED,simulated_acquisitions=REQUESTS,days=11,actual_HTTP_requests=0,
                complete_day_values_equal=True)


def qualify(path):
    a,plan,root,store=authority(path);need(not CLAIM.exists(),'RESIDUAL_ALREADY_CLAIMED')
    fresh,fixtures,_=predecessor(replay=True)
    need(fresh==plan,'PREDECESSOR_CHANGED_BEFORE_QUALIFICATION')
    fixture=fixture_qualification(fixtures);cached_records(plan['cache'])
    _,_,locks,closed=common.load_closed_resources(read(plan['original_manifest']['path']))
    for handle in locks:handle.close()
    need(closed['candidate']['logical_bytes']==a['closed_metadata_logical_bytes'],'CLOSED_CANDIDATE_CHANGED')
    proof=dict(status='PASS_ACTUAL_EXACT_RESIDUAL_QUALIFICATION',authority=identity(path),sources=a['sources'],
        plan=a['plan'],fixture=fixture,admission=admission(a,plan),actual_HTTP_requests=0,
        old_native_fields_redecoded=10411,network_and_child_audit_block=True,utc=common.now(),**FLAGS)
    new(root/'qualification.json',proof);return proof


def proof(a,root,path):
    value=read(root/'qualification.json')
    need(value['status']=='PASS_ACTUAL_EXACT_RESIDUAL_QUALIFICATION' and value['authority']==identity(path)
         and value['sources']==a['sources'] and value['plan']==a['plan'] and value['actual_HTTP_requests']==0
         and value['fixture']['complete_day_values_equal'] is True,'ACTUAL_RESIDUAL_QUALIFICATION_REQUIRED')
    return identity(root/'qualification.json')


def launch(path):
    a,plan,root,store=authority(path);q=proof(a,root,path)
    need(time.time()<a['expires_epoch']-300 and not (root/'launch.json').exists(),'SPENT_RESIDUAL_AUTHORITY')
    need(tree_seal(OLD)==plan['old_control'] and tree_seal(Path(read(plan['predecessor_authority']['path'])['store']))==plan['old_store'],
         'SEALED_PREDECESSOR_CHANGED')
    need(tree_seal(SPENT)==plan['spent_continuation']['control']
         and tree_seal(Path(read(plan['spent_continuation']['authority']['path'])['store']))==plan['spent_continuation']['store'],
         'SEALED_PARTIAL_CONTINUATION_CHANGED')
    admission(a,plan)
    new(CLAIM,dict(kind='gefs_exact_residual_single_use_claim_v1',authority=identity(path),plan=a['plan'],utc=common.now()))
    out=(root/'worker.stdout.log').open('xb');err=(root/'worker.stderr.log').open('xb')
    children=[]
    try:
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
        args=[sys.executable,'-B',str(root/'sources'/NAME),'--authority',str(path)]
        child=subprocess.Popen(args+['--worker'],stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                               start_new_session=True,env=env);children.append(child)
        new(root/'launch.json',dict(worker=common.process(child.pid),qualification=q,utc=common.now()))
        observer=subprocess.Popen(args+['--watch'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,start_new_session=True,env=env);children.append(observer)
        new(root/'watch.launch.json',dict(watcher=common.process(observer.pid),utc=common.now()))
        return dict(status='LAUNCHED_EXACT_RESIDUAL',worker=child.pid,watcher=observer.pid)
    except BaseException:
        for p in children:
            if p.poll() is None:
                os.killpg(p.pid,signal.SIGTERM)
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
        raise
    finally:out.close();err.close()


def audit_new(plan,store,require_complete=False):
    rows={x['field_id']:x for x in plan['missing']};events=read_events(store/'requests.jsonl')
    intents={};outcomes={};published={};records=[]
    for event in events:
        key=event['field_id'];need(key in rows,'UNASSIGNED_RESIDUAL_FIELD');row=rows[key]
        if event['event']=='intent':
            need(key not in intents and event['method']=='GET' and event['field_digest']==engine.digest(row)
                 and event['url']==row['url'] and event['parent']==row['parent'] and event['range']==row['range']
                 and event['reserved_body_bytes']==length(row) and event['reserved_header_bytes']==engine.HEADER_RESERVE
                 and event['previous_attempts']==plan['prior_attempts'][key],'RESIDUAL_INTENT_CHANGED')
            need(len(intents)<len(rows) and (bool(intents) or key==plan['missing'][0]['field_id']),'RETRY_FIRST_REQUIRED')
            if intents:need(len(outcomes)==len(published)==len(intents) and all(x['success'] for x in outcomes.values()),'SERIAL_RESIDUAL_ORDER_CHANGED')
            intents[key]=event
        elif event['event']=='outcome':
            need(key in intents and key not in outcomes,'RESIDUAL_OUTCOME_ORDER_CHANGED')
            need(type(event['success']) is bool,'RESIDUAL_OUTCOME_TYPE')
            if event['success']:
                raw=engine.bound_bytes(store/'native'/(key+'.grib2'),decoder.MAX_MESSAGE_BYTES)
                need(engine._outcome(row,dict(raw=raw,response=event['response'],
                    observed_header_bytes=event['observed_header_bytes']))=={k:v for k,v in event.items() if k not in ('utc','sequence')},
                    'RESIDUAL_HTTP_OR_BYTES_CHANGED')
            else:
                need(event['body_uncertain_bytes']==length(row) and event['header_uncertain_bytes']==engine.HEADER_RESERVE,
                     'RESIDUAL_EXPOSURE_CHANGED')
                need(all(type(event[k]) is int and 0<=event[k]<=cap for k,cap in (
                    ('observed_body_bytes',length(row)),('observed_header_bytes',engine.HEADER_RESERVE))),
                    'RESIDUAL_OBSERVED_COST_INVALID')
            outcomes[key]=event
        elif event['event']=='published':
            need(key in outcomes and outcomes[key]['success'] and key not in published,'RESIDUAL_PUBLICATION_ORDER_CHANGED')
            actual=decoder.qualify_field(engine.bound_bytes(store/'native'/(key+'.grib2')),row,response=outcomes[key]['response'])
            need(engine.digest(actual)==event['qualified_sha256'] and read(store/'qualified'/(key+'.json'))==actual,'RESIDUAL_NATIVE_REPLAY_FAILED')
            records.append(actual);published[key]=event
        else:need(False,'UNKNOWN_RESIDUAL_EVENT')
    complete=len(published)==len(rows)==len(intents)==len(outcomes) and all(x['success'] for x in outcomes.values())
    if require_complete:need(complete,'INCOMPLETE_EXACT_RESIDUAL')
    charged=sum(length(rows[k]) for k in intents)
    uncertain=sum(length(rows[k]) for k in intents if k not in outcomes or not outcomes[k]['success'])
    return records,dict(requests=len(intents),qualified_fields=len(published),body_reserved_or_observed_bytes=charged,
        header_reserved_or_observed_bytes=len(intents)*engine.HEADER_RESERVE,uncertain_body_bytes=uncertain,
        uncertain_header_bytes=sum(engine.HEADER_RESERVE for k in intents if k not in outcomes or not outcomes[k]['success']),complete=complete)


def partial_costs(plan,store):
    """Conservative receipt even if decoding or publication failed after transport."""
    events=read_events(store/'requests.jsonl')
    rows={x['field_id']:x for x in plan['missing']}
    intents=[x for x in events if x['event']=='intent']
    keys=[x['field_id'] for x in intents]
    need(len(keys)==len(set(keys))<=len(rows) and set(keys)<=set(rows),'PARTIAL_ACCOUNTING_DOMAIN')
    good={x['field_id'] for x in events if x['event']=='outcome' and x.get('success') is True}
    need(good<=set(keys),'PARTIAL_OUTCOME_DOMAIN')
    return dict(requests=len(keys),body_reserved_or_observed_bytes=sum(length(rows[k]) for k in keys),
        header_reserved_or_observed_bytes=len(keys)*engine.HEADER_RESERVE,
        uncertain_body_bytes=sum(length(rows[k]) for k in keys if k not in good),
        uncertain_header_bytes=sum(engine.HEADER_RESERVE for k in keys if k not in good))


def stopped(*_):
    global STOP
    STOP=True


def worker(path):
    signal.signal(signal.SIGTERM,stopped);signal.signal(signal.SIGINT,stopped)
    a,plan,root,store=authority(path);locks=[];fetcher=None;journal=None;result={};started=time.monotonic()
    try:
        need(read(CLAIM)['authority']==identity(path),'EXACT_SINGLE_USE_CLAIM_REQUIRED')
        q=proof(a,root,path);need(read(root/'launch.json')['qualification']==q,'LAUNCHED_QUALIFICATION_CHANGED')
        until=time.monotonic()+30
        while not (root/'watch.ready.json').exists():
            need(not STOP and time.monotonic()<until,'RESIDUAL_WATCHER_HANDSHAKE');time.sleep(.1)
        fresh,_,_=predecessor();need(fresh==plan,'PREDECESSOR_CHANGED_BEFORE_ACQUISITION')
        manifest=read(plan['original_manifest']['path'])
        module,profile,locks,closed=common.load_closed_resources(manifest)
        need(closed['candidate']['logical_bytes']==a['closed_metadata_logical_bytes'],'CLOSED_CANDIDATE_CHANGED')
        (store/'native').mkdir();(store/'qualified').mkdir()
        journal=engine.Journal(store/'requests.jsonl');fetcher=engine.HTTPFetcher()
        def guard():
            need(not STOP and time.time()<a['expires_epoch']-300,'RESIDUAL_DEADLINE_OR_STOP')
            need(common.alive(read(root/'watch.ready.json')['watcher']),'RESIDUAL_WATCHER_ABSENT')
            admission(a,plan)
        def publish(row,raw,record):
            engine.write_new(store/'native'/(row['field_id']+'.grib2'),raw)
            new(store/'qualified'/(row['field_id']+'.json'),record)
            common.state(root,dict(phase='EXACT_RESIDUAL_ACQUISITION',last_field=row['field_id']))
        acquire(plan['missing'],plan['prior_attempts'],fetcher,journal,publish,guard,a['expires_epoch']-300)
        journal.close();journal=None;fetcher.close();fetcher=None
        common.state(root,dict(phase='FINAL_INDEPENDENT_UNION_REPLAY',new_requests=REQUESTS))
        fresh,_,old_days=predecessor(replay=True);need(fresh==plan,'SEALED_PREDECESSOR_CHANGED')
        records,costs=audit_new(plan,store,True)
        extra=decoder.aggregate_days(cached_records(plan['cache'])+records)
        days=sorted(old_days+extra,key=lambda x:(x['target_date'],x['weather_issue_date']))
        need(len(extra)==11 and len(days)==len({d['target_date'] for d in days})==651,'COMPLETE_DAILY_UNION_FAILED')
        keys=[x['field_id'] for day in days for x in day['source_fields']]
        need(len(keys)==len(set(keys))==10416 and set(keys)=={x['field_id'] for x in manifest['fields']},'COMPLETE_NATIVE_UNION_FAILED')
        need(sum(x['bytes'] for day in days for x in day['source_fields'])==980171319,'UNIQUE_NATIVE_BODY_QUOTE_CHANGED')
        for day in days:
            need(math.isclose(math.log1p(day['ppt_mm']),day['log1p_ppt_mm'],rel_tol=0,abs_tol=1e-14)
                 and math.isclose(math.log1p(day['soil_m3_m3']),day['log1p_soil_m3_m3'],rel_tol=0,abs_tol=1e-14),'DAILY_LOG1P_CHANGED')
        module.guard(profile,full=True);guard()
        daily_ref=new(root/'historical.daily.json',days)
        output=io.StringIO();cols=['target_date','weather_issue_date','ppt_mm','soil_m3_m3','log1p_ppt_mm','log1p_soil_m3_m3']
        writer=csv.DictWriter(output,fieldnames=cols);writer.writeheader()
        for day in days:writer.writerow({k:day[k] for k in cols})
        engine.write_new(root/'historical.daily.csv',output.getvalue().encode())
        cumulative={k:plan['prior_costs'][k]+costs[k] for k in ('requests','body_reserved_or_observed_bytes',
            'header_reserved_or_observed_bytes','uncertain_body_bytes','uncertain_header_bytes')}
        need(cumulative['requests']==10418 and cumulative['body_reserved_or_observed_bytes']==980361562,'CUMULATIVE_RESIDUAL_COST_CHANGED')
        result=dict(status='PASS_TECHNICAL_EXACT_NATIVE_UNION',new_costs=costs,cumulative_native_chain_costs=cumulative,
            daily=daily_ref,days=651,new_packet_fields=10416,older_inherited_fields=24768,whole_required_fields=35184,
            original_manifest=plan['original_manifest'],original_scope_plan=plan['original_scope_plan'],
            cached_partial_fields=CACHED,final_admission=admission(a,plan),**FLAGS)
    except BaseException as error:
        result=dict(status='HOLD',category=common.error_category(error),safe_error_type=safe_error(error),**FLAGS)
    finally:
        if journal is not None:journal.close()
        if fetcher is not None:fetcher.close()
        for handle in locks:handle.close()
    if result['status']=='HOLD':
        if (store/'requests.jsonl').exists():
            try:
                result['new_costs']=partial_costs(plan,store)
                result['request_journal']=identity(store/'requests.jsonl')
            except BaseException:
                result['accounting_status']='UNRECONCILED_RETAIN_FULL_REQUEST_CAP_EXPOSURE'
        else:result['new_costs']=dict(requests=0,body_reserved_or_observed_bytes=0,
            header_reserved_or_observed_bytes=0,uncertain_body_bytes=0,uncertain_header_bytes=0)
    result.update(finished_utc=common.now(),elapsed_seconds=time.monotonic()-started)
    new(root/'final.json',result);return result


def watch(path):
    a,plan,root,store=authority(path);target=read(root/'launch.json')['worker'];signals=[]
    new(root/'watch.ready.json',dict(watcher=common.process(os.getpid()),utc=common.now()))
    while common.alive(target) and time.time()<a['expires_epoch']:
        time.sleep(2)
    if common.alive(target):
        os.killpg(target['pid'],signal.SIGTERM);signals.append('TERM');end=time.monotonic()+45
        while common.alive(target) and time.monotonic()<end:time.sleep(.2)
        if common.alive(target):os.killpg(target['pid'],signal.SIGKILL);signals.append('KILL')
        end=time.monotonic()+5
        while common.alive(target) and time.monotonic()<end:time.sleep(.1)
    closed=not common.alive(target);p=root/'final.json'
    status=read(p)['status'] if closed and p.exists() else 'HOLD'
    new(root/'watch.final.json',dict(status=status,worker_physically_closed=closed,signals=signals,
        final=identity(p) if p.exists() else None,finished_utc=common.now(),**FLAGS))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path);parser.add_argument('--store',type=Path)
    parser.add_argument('--authority',type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    for name in ('prepare','qualify','launch','worker','watch'):mode.add_argument('--'+name,action='store_true')
    args=parser.parse_args();sys.dont_write_bytecode=True
    resource.setrlimit(resource.RLIMIT_AS,((1 if args.watch else 2)*GIB,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,((120,150) if args.watch else (600,630)))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*MIB,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(128,)*2)
    if args.qualify:
        def offline(event,values):
            if event.startswith(('socket.','subprocess.','os.system','os.exec','os.posix_spawn')):
                raise RuntimeError('OFFLINE_EXACT_RESIDUAL_NETWORK_OR_CHILD_REFUSED')
        sys.addaudithook(offline)
    if args.prepare:value=prepare(args.root,args.store)
    elif args.qualify:value=qualify(args.authority)
    elif args.launch:value=launch(args.authority)
    elif args.worker:value=worker(args.authority)
    else:value=watch(args.authority)
    if value is not None:print(json.dumps({k:v for k,v in value.items() if k in ('status','worker','watcher','path','bytes','sha256')},sort_keys=True))


if __name__=='__main__':main()
