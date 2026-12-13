#!/usr/bin/env python3
"""Independent offline closeout of the exact GEFS metadata successor."""
from pathlib import Path
import sys

import run_gefs_expanded_recovery as c
import audit_gefs_expanded_phase as original


def audit_phase(path):
    a,plan,initial=c.authority(path,check_clock=False);root=Path(a['root'])
    final_ref=c.identity(root/'recovery.final.json');final=c.read(final_ref['path']);c.strict_flags(final)
    c.need(final['status']=='PASS' and final['authority']==c.identity(path) and final['source']==a['source'],
           'Exact successful recovery required for closeout')
    launched=c.read(root/'recovery.launch.json');worker=launched['worker']
    c.need(launched['authority']==final['authority'] and not c.process(worker['pid']).get('alive'),
           'Recovery worker must physically close')
    original.validate_worker_witness(worker,a,path,final)
    profile=c.read(c.checked(final['profile']));names=[g['name'] for g in a['groups']]
    original.validate_profile_chain(initial,profile,names)
    c.need([x['name'] for x in final['chunks']]==names,'Recovery final chunk domain differs')
    import gefs_expanded_recovery_resources as resources
    locks=[]
    try:
        for text in resources.lock_paths(profile):locks.append(c._lock(text))
        before=resources.guard(profile,full=True);reports=[];parents=[]
        for group,item in zip(a['groups'],final['chunks']):
            receipt=c.read(c.checked(item['receipt']));rows=[plan['rows'][i] for i in group['row_indices']]
            replay=c.audit_chunk(a,group['name'],rows,receipt)
            c.need(c.read(c.checked(item['acceptance']))==replay
                   and profile['closed_chunks'][group['name']]['acceptance']==item['acceptance'],
                   'Fresh recovery replay or resource closure differs')
            reports.append(replay);parents.extend(c.read(c.checked(ref)) for ref in receipt['parent_results'])
        costs=original.sum_costs(reports)
        c.need(costs==final['costs'] and costs['requests']==4689 and len(parents)==2345)
        combined=original.sum_costs([dict(costs=plan['prior_costs']),dict(costs=costs)])
        c.need(combined['requests']==combined['settled']==10416
               and combined['body_bytes']<=c.BODY_CAP and combined['header_bytes']<=c.HEADER_CAP,
               'Whole metadata lifetime accounting differs')
        old_parents=[c.read(c.checked(ref)) for ref in plan['completed_parent_records']]
        scope=c.read(c.checked(a['scope_plan']));quote=original.native_quote(scope,old_parents+parents)
        after=resources.guard(profile,full=True)
        value=dict(kind='gefs_expanded_recovery_phase_acceptance_v1',status='PASS',source=a['source'],
            audit_source=c.identity(Path(__file__).resolve()),authority=c.identity(path),handoff=a['plan'],
            scope_plan=a['scope_plan'],final=final_ref,profile=final['profile'],chunks=final['chunks'],
            costs=costs,metadata_lifetime_costs=combined,parents=2345,fields=4690,
            inherited_complete_parents=2863,whole_metadata_parents=5208,whole_metadata_fields=10416,
            inherited_attempts=222659,final_lifetime_attempts=227348,final_lifetime_distinct_keys=225245,
            old_HOLD_preserved=True,worker_physically_closed=True,
            independent_chunk_and_ledger_replay=True,resource_before=before,resource_after=after,**c.FLAGS)
        output=root/'recovery.accepted.json';c.need(not output.exists(),'Recovery acceptance is immutable')
        resources.guard(profile,incoming=len(c.canonical(value)));accepted=c.write_new(output,value)
        quote.update(kind='gefs_expanded_recovery_exact_native_quote_v1',source=a['source'],
            audit_source=value['audit_source'],handoff=a['plan'],scope_plan=a['scope_plan'],
            acceptance=accepted,metadata_lifetime_costs=combined,old_HOLD_preserved=True,
            final_lifetime_attempts=227348,final_lifetime_distinct_keys=225245)
        resources.guard(profile,incoming=len(c.canonical(quote)))
        return dict(status='PASS',acceptance=accepted,native_quote=c.write_new(root/'native.quote.json',quote),**c.FLAGS)
    finally:
        for handle in locks:handle.close()
