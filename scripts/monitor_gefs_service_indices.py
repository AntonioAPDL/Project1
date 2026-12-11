#!/usr/bin/env python3
"""Finite independent observer for the new index-only service continuation.

This process never starts a download, restarts a collector, or fits a model.
It verifies the terminal inventory and lifetime ledger, then records the
separate metadata timing hold. Earlier closed authorities remain unchanged.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import resume_gefs_service_indices as collector

ROOT = collector.RUNTIME
MONITOR = ROOT/'monitor'
AUTHORITY = ROOT/'control/monitor.authority.json'
POLL = 300
REVIEW = datetime.fromisoformat(collector.REVIEW)
EXPIRY = datetime.fromisoformat(collector.EXPIRY)
FLAGS = dict(network_requests=0, native_GRIB_GETs=0, model_fits_started=0,
    new_children_started=0, automatic_restarts=0, existing_processes_signalled=0,
    source_adopted=False, fitting_authorized=False, article_changed=False,
    reference_fits_modified=False, input_release_promoted=False)
need, identity, checked, read = collector.require, collector.identity, collector.checked, collector.read


def now():
    return datetime.now(timezone.utc)


def load(ref, name):
    path=checked(ref);spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module


def make_authority(root_plan,resource_source,qualification):
    old=read(collector.PREVIOUS/'control/monitor.plan.json')
    return dict(kind='gefs_service_index_monitor_authority_v1',root_review_approved=True,
        runtime=str(ROOT),source=identity(Path(__file__).resolve()),
        collector_source=identity(Path(collector.__file__).resolve()),
        collector_authority=identity(collector.AUTHORITY),root_plan=identity(root_plan),
        resource_source=identity(resource_source),observer_source=old['sources']['observer'],
        old_binding=identity(collector.ANCESTOR/'source_binding.json'),
        offline_timing_report=identity(qualification),
        poll_seconds=POLL,review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),
        python_executable=sys.executable,**FLAGS)


def validate(path=None):
    path=AUTHORITY if path is None else path
    need(Path(path)==AUTHORITY,'Exact monitor authority required')
    a=read(path)
    fixed=dict(kind='gefs_service_index_monitor_authority_v1',root_review_approved=True,
        runtime=str(ROOT),source=identity(Path(__file__).resolve()),
        collector_source=identity(Path(collector.__file__).resolve()),
        collector_authority=identity(collector.AUTHORITY),poll_seconds=POLL,
        review_utc=REVIEW.isoformat(),expires_utc=EXPIRY.isoformat(),
        python_executable=sys.executable,**FLAGS)
    need(all(type(a.get(k)) is type(v) and a.get(k)==v for k,v in fixed.items()),
        'Monitor source, scope or finite clock differs')
    for key in ('root_plan','resource_source','observer_source','old_binding','offline_timing_report'):
        checked(a[key])
    ca=read(checked(a['collector_authority']))
    need(ca['source']==a['collector_source'] and ca['resource_helper']==a['resource_source']
        and ca['root_plan']==a['root_plan'],'Monitor and collector authority closure differs')
    need(now()<EXPIRY,'Monitor authority expired')
    return a


def resources(a):
    return load(a['resource_source'],'_service_monitor_resources')


def save(helper,path,value,immutable=True):
    # Keep a32KiB logical/physical closeout margin during ordinary writes.
    raw=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode()
    with helper.packet_lock():
        helper.guard(len(raw)+32768,packet='monitor')
        return helper.save(path,value,packet='monitor',immutable=immutable)


def audit_inventory(path,binding):
    """Independent coverage and original-quarantine check, without producers."""
    value=read(path);cfg=read(checked(binding['original_source']['configuration']))
    expected_origins={x['study_origin']:x['inventory'] for x in cfg['origins']}
    need(value['kind']=='gefs_503_index_inventory_with_quarantine_v1'
        and value['status']=='inventory_complete_with_quarantine'
        and {k:value[k] for k in collector.FINAL_COUNTS}==collector.FINAL_COUNTS,
        'Exact50-origin inventory coverage required')
    entries=value['origins'];need(len(entries)==50 and
        len({x['study_origin'] for x in entries})==50 and
        {x['study_origin'] for x in entries}==set(expected_origins),'Origin calendar differs')
    complete=quarantined=tasks=0
    for entry in entries:
        need(now()<REVIEW,'Review boundary reached during inventory replay')
        p=read(checked(entry['plan']));origin=entry['study_origin'];rows=p['tasks']
        need(p['study_origin']==origin and p['inventory']==expected_origins[origin],
            'Origin inventory binding differs');checked(p['inventory'])
        keys=[(r['task']['member'],r['task']['lead_hours']) for r in rows]
        need(len(keys)==len(set(keys)),'Duplicate descriptor')
        expected={(m,h) for m in range(31) for h in range(54,721,6)}
        issue=(date.fromisoformat(origin)-timedelta(days=1)).isoformat()
        for row in rows:
            t=row['task'];stem='gec00' if t['member']==0 else 'gep%02d'%t['member']
            key='gefs.%s/00/atmos/pgrb2ap5/%s.t00z.pgrb2a.0p50.f%03d'%(issue.replace('-',''),stem,t['lead_hours'])
            need(t['study_origin']==origin and t['weather_issue_date']==issue and
                t['object_url']=='https://noaa-gefs-pds.s3.amazonaws.com/'+key,'Task source/issue differs')
        blocked=p.get('quarantined_tasks',[])
        if blocked:
            need(len(blocked)==1 and blocked[0]['task']==binding['quarantine_task']
                and blocked[0]['status']=='quarantined'
                and blocked[0]['reason']=='proven_truncated_archived_parent'
                and blocked[0]['selected_field_values_produced'] is False
                and p['complete'] is False and entry['complete'] is False,'Original quarantine differs')
            t=blocked[0]['task'];expected.remove((t['member'],t['lead_hours']))
            native=read(checked(blocked[0]['native_audit']))
            need(native['status']=='quarantined' and native['candidate_fields']==native['derived_ranges']==[]
                and native['framing']['problem']['reason']=='declared_message_exceeds_parent_or_too_short',
                'Quarantine diagnostic differs');quarantined+=1
        else:
            need(entry['complete'] is True,'Undocumented partial origin');complete+=1
        need(set(keys)==expected,'Descriptor coverage differs');tasks+=len(rows)
    need((complete,quarantined,tasks)==(49,1,173599),'Independent inventory totals differ')
    need(all(value.get(k)==v and type(value.get(k)) is type(v) for k,v in collector.FLAGS.items()),
        'Inventory permission changed')
    return dict(origins=50,complete_origins=complete,quarantined_origins=quarantined,qualified_tasks=tasks)


def reconcile(a):
    """Require a stopped successful writer before full immutable replay."""
    result=collector.terminal_handoff()
    if result is None:return None
    need(result['status']=='INVENTORY_COMPLETE_WITH_QUARANTINE','Collector stopped without successful inventory')
    binding=read(checked(result['source_binding']))
    need(binding['source']==a['collector_source'] and binding['authority']==a['collector_authority'],
        'Terminal producer closure differs')
    plan=read(checked(binding['plan']));checked(plan['stopped_ledger_prefix'],prefix=True)
    ledger=checked(result['ledger_after'])
    observer=load(a['observer_source'],'_service_independent_observer')
    counts,attempts=observer.legacy_ledger(ledger,deadline=REVIEW)
    seed=result['diagnostic_seed']
    need(seed==dict(attempts=5,charged=10076160,observed=10076160,uncertain=0),'Diagnostics differ')
    stage=read(checked(result['stage_receipt']))
    totals=dict(bytes=counts['bytes']+seed['charged'],observed_bytes=counts['observed_bytes']+seed['observed'],
        uncertain_bytes=counts['uncertain_bytes']+seed['uncertain'],index_bytes=counts['index_bytes'],
        request_attempts=counts['request_attempts']+seed['attempts'],new_requests=stage['new_network_attempts'])
    need(totals==result['cumulative_costs'] and totals['uncertain_bytes']==0,'Ledger/receipt totals differ')
    need(all(type(n) is int and n<=2 for n in attempts.values()),'Exact-request cap exceeded')
    proof=audit_inventory(checked(result['inventory_ref']),read(checked(a['old_binding'])))
    need(identity(ledger)==result['ledger_after'],'Ledger changed during replay')
    return dict(terminal=identity(ROOT/'control/controller_final_receipt.json'),
        inventory=result['inventory_ref'],inventory_proof=proof,lifetime_counters=totals,
        ledger=result['ledger_after'])


def run(authority_path=None,sleep=time.sleep):
    a=validate(authority_path);helper=resources(a)
    need(not (MONITOR/'started.json').exists() and not (MONITOR/'receipt.json').exists(),'Monitor already consumed')
    pid=os.getpid();ticks=int(Path(f'/proc/{pid}/stat').read_text().split(') ',1)[1].split()[19])
    started=dict(kind='gefs_service_monitor_started_v1',started_utc=now().isoformat(),pid=pid,
        start_ticks=ticks,authority=identity(AUTHORITY),**FLAGS)
    save(helper,MONITOR/'started.json',started)
    with (MONITOR/'.owner.lock').open('a') as owner:
        fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            while now()<REVIEW:
                a=validate(authority_path);ready=reconcile(a)
                if ready is not None:
                    result=dict(kind='gefs_service_monitor_receipt_v1',
                        status='INDEX_VERIFIED_METADATA_TIMING_HOLD',finished_utc=now().isoformat(),
                        independent_index_reconciliation=ready,offline_timing_report=a['offline_timing_report'],
                        metadata_execution_qualified=False,
                        next_action='Qualify a bounded efficient metadata guard, then authorize its pilot separately',**FLAGS)
                    save(helper,MONITOR/'receipt.json',result);return result
                progress=read(ROOT/'control/progress.json') if (ROOT/'control/progress.json').exists() else None
                state=dict(kind='gefs_service_monitor_status_v1',status='OBSERVING',observed_utc=now().isoformat(),
                    collector_progress=progress,authority=identity(AUTHORITY),**FLAGS)
                save(helper,MONITOR/'status.json',state,immutable=False)
                sleep(min(POLL,max(0,(REVIEW-now()).total_seconds())))
            raise ValueError('Finite review boundary reached; no restart')
        except Exception as error:
            result=dict(kind='gefs_service_monitor_receipt_v1',status='HOLD_INDEPENDENT_REVIEW',
                finished_utc=now().isoformat(),error_type=type(error).__name__,error=str(error)[:2048],**FLAGS)
            helper.cleanup_save(MONITOR/'receipt.json',result,packet='monitor');return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--authority',type=Path,default=AUTHORITY)
    args=p.parse_args();value=run(args.authority);print(json.dumps(value,sort_keys=True))
    return 0 if value['status']=='INDEX_VERIFIED_METADATA_TIMING_HOLD' else 2


if __name__=='__main__':raise SystemExit(main())
