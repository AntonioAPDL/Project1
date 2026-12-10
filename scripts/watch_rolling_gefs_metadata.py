#!/usr/bin/env python3
"""Root-authorized wait -> tiny metadata pilot -> remaining finite inventory.

No HTTP is performed here. Children are launched once after the unchanged
parent campaign's offline numerical acceptance. Any HOLD/failure stops.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def require(ok,message):
    if not ok:raise ValueError(message)
def read(path):return json.loads(Path(path).read_bytes())
def identity(path):
    path=Path(path);require(path.is_file() and not path.is_symlink(),'Bound regular source required')
    raw=path.read_bytes();return dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def load(path):
    spec=importlib.util.spec_from_file_location('_rolling_deferred_controller',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def validate_supersession(a,m,inventory):
    """A root-reviewed code correction may replace a waiter that made no HTTP.

    A launched/failed acquisition is never restarted through this mechanism.
    Existing ledgers, source scope, limits and deadlines remain unchanged.
    """
    root=Path(a['watch_root'])
    if root==inventory/'watch_r01':
        require('deferred_supersession' not in a,'Initial watcher cannot claim a supersession')
        return
    require(root==inventory/'watch_r02','Exact isolated watcher output required')
    proof=read(m.checked(a['deferred_supersession']))
    require(proof['kind']=='rolling_gefs_metadata_zero_request_supersession_v1' and proof['schema_version']==1
        and proof['root_review_approved'] is True and proof['metadata_HTTP_attempts']==0
        and proof['automatic_restart'] is False,'Only a reviewed zero-request waiter can be superseded')
    launch=read(m.checked(proof['previous_launch']));old=read(m.checked(proof['previous_authorization']))
    state=read(m.checked(proof['previous_status_snapshot']))
    require(launch['authorization']==proof['previous_authorization'] and launch['watcher']==old['watcher']
        and launch['pid']==proof['stopped_pid'] and old['watch_root']==str(inventory/'watch_r01')
        and old['inventory_root']==a['inventory_root'] and state['phase']=='waiting_for_existing_downloads_and_terminal_audit',
        'Prior waiter identity or zero-request waiting state differs')
    m.checked(old['watcher']);m.checked(old['controller'])
    require(old['limits']==a['limits'] and old['wait_until_utc']==a['wait_until_utc']
        and old['maximum_pipeline_seconds']==a['maximum_pipeline_seconds']
        and old['pilot_task_keys']==a['pilot_task_keys'] and read(m.checked(old['plan']))['tasks']==read(m.checked(a['plan']))['tasks'],
        'Supersession cannot reset the task scope, allowance or deadline')
    fixed=('python_executable','selector_source','resource_auditor','resource_manifest','consumer_authorization',
        'parent_terminal_authorization','partial_index_support','terminal_completion_path',
        'pilot_maximum_seconds','pilot_maximum_attempts','additional_preparation_roots')
    require(all(old[key]==a[key] for key in fixed) and all(old[key]==a[key] for key in m.FLAGS),
        'Supersession cannot change parent authority, scientific flags or pilot controls')
    before={row['identity']['path']:row for row in old['historical_ledger_ancestry']}
    after={row['identity']['path']:row for row in a['historical_ledger_ancestry']}
    require(len(before)==len(old['historical_ledger_ancestry']) and len(after)==len(a['historical_ledger_ancestry'])
        and set(before)==set(after),'Supersession must retain every historical ledger')
    for path,row in before.items():
        m.checked(row['identity'],prefix=row['prefix'])
        require(after[path]['prefix']==row['prefix'] and
            (after[path]['identity']['bytes']>=row['identity']['bytes'] if row['prefix'] else after[path]==row),
            'Supersession may advance live prefixes but cannot rewrite closed ancestry')
    require(not list(inventory.glob('run=*')) and not (inventory/'watch_r01/pilot_authorization.json').exists(),
        'Any earlier acquisition prevents zero-request supersession')
    resource=m.module(a['resource_auditor']['path'],'_metadata_supersession_process_check')
    require(not resource.process_record(proof['stopped_pid'],old['watcher']['path'])['alive'],
        'Previous metadata waiter must be stopped before replacement')

def validate(path):
    a=read(path)
    require(a['kind']=='rolling_gefs_metadata_deferred_authorization' and a['schema_version']==1 and a['root_review_approved'] is True,
        'Exact deferred root authorization required')
    require(identity(a['controller']['path'])==a['controller'] and identity(__file__)==a['watcher'],'Frozen code must be checked before importing it')
    m=load(a['controller']['path'])
    m.checked(a['watcher']);require(a['watcher']==m.identity(__file__) and a['python_executable']==sys.executable,'Actual frozen watcher/interpreter changed')
    for key in ('controller','plan','selector_source','resource_auditor','resource_manifest','consumer_authorization','parent_terminal_authorization'):m.checked(a[key])
    m.validate_partial_support(a['partial_index_support'])
    require(a['resource_auditor']['sha256']=='f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815',
        'Qualified shared resource guard required')
    require(a['limits']==m.LIMITS and all(a[k]==v for k,v in m.FLAGS.items()),'Metadata-only finite scope changed')
    p=read(a['plan']['path']);require(p['producer']==a['source_binding']['original'] and a['source_binding']['frozen']==a['controller'],
        'Actual plan-to-frozen controller binding changed')
    require(p['selector_source']==a['selector_source'],'Exact existing selector changed')
    m.checked(a['source_binding']['original']);require(a['controller']['sha256']==p['producer']['sha256'] and a['controller']['bytes']==p['producer']['bytes'],'Frozen controller differs')
    require(0<a['maximum_pipeline_seconds']<=7200 and 0<a['pilot_maximum_seconds']<=120 and 0<a['pilot_maximum_attempts']<=4
        and 0<len(a['pilot_task_keys'])<=2,'Finite tiny pilot and total execution bounds required')
    tasks={t['task']['source_key']:t for t in p['tasks']}
    require(set(a['pilot_task_keys'])<=set(tasks) and all(tasks[k]['parent'] is None and tasks[k]['index_payload'] is None for k in a['pilot_task_keys']),
        'Pilot must exercise new HEAD and index GET')
    inventory=Path(a['inventory_root']);require(inventory==m.STAGE/'qualification_implementation_r01/rolling_gefs_metadata',
        'Exact isolated inventory output required')
    validate_supersession(a,m,inventory)
    require({str(m.STAGE),str(m.IMPLEMENTATION_STAGE)}<=set(a['additional_preparation_roots']),
        'Both preparation stages must count while waiting')
    old=read(a['parent_terminal_authorization']['path'])
    require(a['terminal_completion_path']==str(Path(old['output_root'])/'completion.json')
        and datetime.fromisoformat(a['wait_until_utc'])<=datetime.fromisoformat(old['audit_until_utc']),
        'Original terminal-audit waiting deadline cannot be extended')
    m.validate_ancestry_refs(a['historical_ledger_ancestry']);m.ancestry_counts(a['historical_ledger_ancestry'])
    return a,p,m

def status(root,m,**value):
    raw=(json.dumps(dict(updated_utc=m.now(),automatic_restarts=0,**value),sort_keys=True)+'\n').encode()
    require(len(raw)<=16384,'Bounded watcher heartbeat exceeded')
    p=root/'status.tmp';p.write_bytes(raw);p.replace(root/'status.json')

def guard(a,m,*,incoming=0):
    helper=m.module(a['resource_auditor']['path'],'_deferred_metadata_resource_guard')
    manifest=read(a['resource_manifest']['path']);consumer=read(a['consumer_authorization']['path'])
    helper.resource_report(dict(runtime=manifest['runtime'],output_root=a['watch_root'],additional_retention_roots=a['additional_preparation_roots'],
        additional_ancillary_roots=a['additional_preparation_roots'],additional_summary_roots=[],maximum_output_bytes=m.LIMITS['retained_bytes']),
        manifest,consumer,incoming=incoming)
    inventory=Path(a['inventory_root']);used=sum(p.stat().st_size for p in inventory.rglob('*') if p.is_file()) if inventory.exists() else 0
    require(used+incoming<=m.LIMITS['retained_bytes'],'Cumulative metadata retention bound reached')

def invoke(a,m,auth_path,root,phase,deadline):
    log=root/(phase+'.log');command=[sys.executable,'-B',a['controller']['path'],'--execute','--authorization',str(auth_path)]
    with log.open('xb') as out:
        child=subprocess.Popen(command,stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while child.poll() is None:
                require(time.monotonic()<deadline,'Finite metadata pipeline deadline reached')
                guard(a,m,incoming=65536);status(root,m,phase=phase,child_pid=child.pid)
                require(log.stat().st_size<=256*1024,'Bounded child log exceeded')
                require(time.monotonic()<deadline,'Finite metadata pipeline deadline reached')
                time.sleep(min(15,max(0,deadline-time.monotonic())))
            require(child.returncode==0,'Metadata child refused/failed; no retry or next phase')
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=15)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=10)

def child_auth(a,m,phase,terminal,settled,prior,task_keys,seconds,attempts,pilot=None):
    result={k:a[k] for k in ('plan','source_binding','python_executable','selector_source','resource_auditor','resource_manifest',
        'consumer_authorization','inventory_root','historical_ledger_ancestry','additional_preparation_roots','limits','partial_index_support')}
    result.update(kind='rolling_gefs_metadata_authorization',schema_version=1,root_review_approved=True,source=a['controller'],
        terminal_audit_completion=terminal,settled_parent_ledger=settled,phase=phase,prior_runs=prior,task_keys=task_keys,
        maximum_new_attempts=attempts,maximum_seconds=seconds,output_root=str(Path(a['inventory_root'])/('run='+phase+'_r01')),**m.FLAGS)
    if pilot:result['pilot_assessment']=pilot
    # Only the running original collector's already-bound prefix may become a
    # whole closed ledger, after the actual terminal audit proves its identity.
    result['historical_ledger_ancestry']=[dict(identity=settled,prefix=False) if r['identity']['path']==settled['path'] else r
        for r in a['historical_ledger_ancestry']]
    return result

def run(a,p,m):
    root=Path(a['watch_root']);require(not root.exists(),'Use the new explicit deferred watcher; no restart')
    guard(a,m,incoming=65536);root.mkdir(parents=True,exist_ok=False)
    result=dict(kind='rolling_gefs_metadata_deferred_receipt',status='HOLD',automatic_restarts=0,**m.FLAGS)
    try:
        while True:
            guard(a,m,incoming=65536);status(root,m,phase='waiting_for_existing_downloads_and_terminal_audit')
            require(datetime.now(timezone.utc)<=datetime.fromisoformat(a['wait_until_utc']),'Bounded terminal wait ended; no metadata launch')
            target=Path(a['terminal_completion_path'])
            if target.exists():
                terminal=read(target);require(terminal['status']=='PASS' and terminal['numerical_terminal_accepted'] is True,'Parent terminal audit did not pass')
                terminal_ref=m.identity(target);assessment=read(m.checked(terminal['assessment']));settled=assessment['ledger_after'];m.checked(settled)
                resource=m.module(a['resource_auditor']['path'],'_deferred_partial_settlement')
                older=m.partial_settlement(a['partial_index_support'],resource)
                if older is not None:break
            time.sleep(15)
        m.ancestry_counts(a['historical_ledger_ancestry'])
        deadline=time.monotonic()+a['maximum_pipeline_seconds']
        pilot=child_auth(a,m,'pilot',terminal_ref,settled,[],a['pilot_task_keys'],a['pilot_maximum_seconds'],a['pilot_maximum_attempts'])
        pilot['settled_partial_index']=older
        pilot['historical_ledger_ancestry']=[dict(identity=older['ledger'],prefix=False) if r['identity']['path']==older['ledger']['path'] else r
            for r in pilot['historical_ledger_ancestry']]
        pilot_path=root/'pilot_authorization.json';m.save(pilot_path,pilot)
        invoke(a,m,pilot_path,root,'pilot',min(deadline,time.monotonic()+a['pilot_maximum_seconds']))
        pilot_receipt=m.identity(Path(pilot['output_root'])/'receipt.json');pilot_record=read(pilot_receipt['path'])
        assessment=m.assess_pilot(pilot_receipt,pilot);pilot_assessment=m.identity(Path(pilot['output_root'])/'pilot_assessment.json')
        require(read(pilot_assessment['path'])==assessment,'Actual pilot assessment differs; no inventory launch')
        remaining=int(deadline-time.monotonic());require(remaining>0,'No time left after pilot')
        inventory=child_auth(a,m,'inventory',terminal_ref,settled,[dict(receipt=pilot_receipt,ledger=pilot_record['ledger'])],
            [t['task']['source_key'] for t in p['tasks']],remaining,m.LIMITS['total_attempts']-pilot_record['new_attempts'],pilot_assessment)
        inventory['settled_partial_index']=older
        inventory['historical_ledger_ancestry']=[dict(identity=older['ledger'],prefix=False) if r['identity']['path']==older['ledger']['path'] else r
            for r in inventory['historical_ledger_ancestry']]
        path=root/'inventory_authorization.json';m.save(path,inventory)
        invoke(a,m,path,root,'inventory',deadline)
        receipt=m.identity(Path(inventory['output_root'])/'receipt.json');record=read(receipt['path'])
        require(record['status']=='metadata_complete' and len(record['parent_results'])==960,'Full metadata cost inventory is incomplete')
        result.update(status='metadata_complete',pilot_receipt=pilot_receipt,pilot_assessment=pilot_assessment,inventory_receipt=receipt,
            cumulative_attempts=record['cumulative_metadata_attempts'],cumulative_body_bytes=record['cumulative_metadata_body_bytes'],cumulative_header_bytes=record['cumulative_metadata_header_bytes'])
    except Exception as error:result['reason']=dict(type=type(error).__name__,message=str(error))
    result['finished_utc']=m.now();guard(a,m,incoming=65536);pending=root/'receipt.pending.json';m.save(pending,result)
    guard(a,m,incoming=4096);pending.rename(root/'receipt.json');return dict(status=result['status'],receipt=m.identity(root/'receipt.json'),**m.FLAGS)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--authorization',type=Path);args=p.parse_args(argv)
    if not args.execute:print(json.dumps(dict(status='plan_only',network_requests=0,model_fits_started=0,automatic_restarts=0)));return 0
    a,plan,m=validate(args.authorization);result=run(a,plan,m);print(json.dumps(result,indent=2));return 0 if result['status']=='metadata_complete' else 2
if __name__=='__main__':raise SystemExit(main())
