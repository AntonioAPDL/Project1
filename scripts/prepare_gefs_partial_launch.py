#!/usr/bin/env python3
"""Build one explicit prospective launch specification; perform no admission.

Only exact already-qualified handoff/projection JSON and source references are
read. This builder neither replays old scientific histories nor calls providers,
creates a runtime namespace, acquires locks, issues a grant, or fits a model.
The printed specification must pass separate fresh admission and owned offline
qualification before any distinct production permission can be published.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import sys

import gefs_partial_resources as resources
import prepare_gefs_partial_handoff as handoff_module
import prepare_gefs_partial_projection as projection_module

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_HANDOFF=ROOT/'docs/model_audit/gefs_partial_handoff_20261212.json'
DEFAULT_PROJECTION=ROOT/'docs/model_audit/gefs_partial_projection_20261212.json'
DEFAULT_SPEC=ROOT/'docs/model_audit/gefs_partial_launch_spec_r02_20261212.json'
COPY_SOURCES=('gefs_partial_batch.py','run_gefs_partial_continuation.py','gefs_partial_resources.py',
    'supervise_gefs_partial_batches.py','prepare_gefs_partial_handoff.py',
    'audit_gefs_capacity_partial_closeout.py','continue_gefs_bounded_metadata.py',
    'guard_gefs_existing_parent.py','qualify_gefs_partial_capture.py')


def need(ok,message='PARTIAL_LAUNCH_SPEC_REFUSED'):
    if not ok:raise ValueError(message)


def validate(handoff,projection,handoff_ref):
    """Validate the finite technical contracts without renewing their authority."""
    need(handoff['kind']=='gefs_partial_metadata_handoff_v1'
         and handoff['status']=='TECHNICAL_HANDOFF_QUALIFIED_NOT_AUTHORIZED')
    need(all(type(handoff.get(key)) is type(value) and handoff.get(key)==value
             for key,value in handoff_module.FLAGS.items()))
    need(handoff['prior_accepted_parents']==521 and type(handoff['prior_accepted_parents']) is int
         and handoff['qualified_partial_parents']==61 and type(handoff['qualified_partial_parents']) is int
         and handoff['technically_complete_parents']==582 and type(handoff['technically_complete_parents']) is int
         and handoff['old_HOLD_preserved'] is True and handoff['scientific_eligibility_qualified'] is False
         and handoff['journal_HEAD_is_not_an_old_parent_record'] is True
         and handoff['metadata_ledgers_replayed']==7 and type(handoff['metadata_ledgers_replayed']) is int
         and handoff['final_input_identities_rechecked'] is True)
    costs=dict(attempts=1141,body=3115427,header=455886,uncertain_body=0,uncertain_header=0)
    need(handoff['inherited_costs']==costs and all(type(value) is int for value in handoff['inherited_costs'].values()))
    need(handoff['global_caps']==dict(attempts=1896,body=128*resources.MIB,header=32*resources.MIB,retained=24*resources.MIB)
         and all(type(value) is int for value in handoff['global_caps'].values()))
    rows=handoff['rows'];batches=handoff['batch_row_indices']
    need(type(rows) is list and len(rows)==378 and type(batches) is list
         and batches==[list(range(0,128)),list(range(128,256)),list(range(256,378))]
         and all(type(value) is int for batch in batches for value in batch)
         and handoff['batch_parent_counts']==[128,128,122] and handoff['batch_query_counts']==[255,256,244]
         and all(type(value) is int for value in handoff['batch_parent_counts']+handoff['batch_query_counts']))
    residual=[tuple(row) for row in handoff['residual_requests']];spent=[tuple(row) for row in handoff['spent_requests']]
    need(len(residual)==len(set(residual))==755 and len(spent)==len(set(spent))==1141
         and not set(residual).intersection(spent)
         and handoff_module.digest(residual)==handoff['residual_requests_sha256']
         and handoff_module.digest(spent)==handoff['spent_requests_sha256']
         and handoff_module.diagnostic.query_domain(rows)==residual
         and [len(handoff_module.diagnostic.query_domain([rows[i] for i in batch])) for batch in batches]==[255,256,244]
         and len({row['task']['source_key'] for row in rows})==378)
    derived=[row for row in rows if 'journal_derived_parent_evidence' in row]
    need(len(derived)==1 and derived[0]==rows[0] and rows[0]['parent'] is not None
         and rows[0]['index_payload'] is None
         and rows[0]['journal_derived_parent_evidence']==handoff['trailing_HEAD_evidence'])
    need(projection['kind']=='gefs_partial_cold_ancestry_projection_v1'
         and projection['status']=='PROJECTED_NOT_AUTHORIZED' and projection['handoff']==handoff_ref
         and projection['projection_queries']==755 and type(projection['projection_queries']) is int
         and projection['full_ancestry_replayed'] is True
         and projection['absent_keys_evaluated_after_complete_replay'] is True
         and projection['final_immutable_witnesses_rechecked'] is True
         and projection['metadata_requests_replayed']==1141 and type(projection['metadata_requests_replayed']) is int)
    for key in ('prospective_metadata_retries_authorized','acquisition_authorized','source_adopted','fitting_authorized'):
        need(projection[key] is False)
    for key in ('model_fits_started','new_HTTP_requests'):
        need(type(projection[key]) is int and projection[key]==0)
    values=projection['projection']
    need(type(values) is list and len(values)==755
         and [(value['method'],value['url']) for value in values]==residual
         and all(type(value['historical_count']) is int and 0<=value['historical_count']<2 for value in values)
         and handoff_module.digest(values)==projection['projection_sha256'])
    need(projection['full_native_ledger_refs']==handoff['full_ancestry']['ledger_refs']
         and projection['metadata_ledger_refs']==handoff['metadata_ledger_refs']
         and projection['old_prefix_reproduced']=={key:handoff['full_ancestry'][key]
             for key in ('distinct_keys','attempts','counts_sha256')})
    witnesses=projection['immutable_stat_witnesses'];refs=projection['immutable_witness_references']
    need(type(witnesses) is dict and type(refs) is list and len(witnesses)==len(refs)
         and set(witnesses)=={ref['path'] for ref in refs})
    need(all(type(value) is list and len(value)==7 and all(type(item) is int for item in value)
             for value in witnesses.values()))


def _dedup(refs):
    result={}
    for ref in refs:
        need(ref['path'] not in result or result[ref['path']]==ref,'Conflicting source binding')
        result[ref['path']]=ref
    return [result[path] for path in sorted(result)]


def slots():
    result={'qualification.json':128*1024,'qualification.launch.json':16*1024,'qualification.exit.json':32*1024,
        'production.grant.json':16*1024,'parent.started.json':16*1024,'parent.final.json':16*1024,
        'watch.launch.json':16*1024,'watch.heartbeat.json':8*1024,'watch.final.json':16*1024}
    for number in (1,2,3):
        for name,size in (('intent',16),('launch',16),('exit',32),('accepted',64)):
            result['batch%02d.%s.json'%(number,name)]=size*1024
    need(len(result)==21)
    return result


def prepare(*,handoff_path=DEFAULT_HANDOFF,projection_path=DEFAULT_PROJECTION):
    handoff_path=Path(handoff_path).resolve();projection_path=Path(projection_path).resolve()
    handoff_ref=resources.identity(handoff_path,resources.MIB);projection_ref=resources.identity(projection_path,resources.MIB)
    handoff=resources.bound(handoff_ref,resources.MIB);projection=resources.bound(projection_ref,resources.MIB)
    validate(handoff,projection,handoff_ref)
    need(handoff['source']==resources.identity(ROOT/'scripts/prepare_gefs_partial_handoff.py',128*1024)
         and projection['source']==resources.identity(ROOT/'scripts/prepare_gefs_partial_projection.py',128*1024))
    copies={name:resources.identity(ROOT/'scripts'/name,128*1024) for name in COPY_SOURCES}
    copies.update({'handoff.json':handoff_ref,'projection.json':projection_ref})
    plan=resources.bound(handoff['original_plan'],128*1024)
    need(plan['source']==projection['old_controller'] and plan['sources']['worker']==projection['original_worker']
         and plan['sources']==handoff['original_sources'])
    # Reuse the exact original bounded library already identified by the plan.
    need(copies['continue_gefs_bounded_metadata.py']['bytes']==plan['sources']['controller_library']['bytes']
         and copies['continue_gefs_bounded_metadata.py']['sha256']==plan['sources']['controller_library']['sha256'])
    interpreter=resources.identity(Path(sys.executable).resolve(),32*resources.MIB)
    superseded=resources.superseded_setup()
    refs=[*superseded['immutable_references'],*copies.values(),*plan['sources'].values(),plan['source'],handoff['source'],projection['source'],
        handoff['diagnostic'],resources.identity(Path(__file__).resolve(),128*1024),interpreter]
    # The diagnostic's own executing source is a distinct explicit binding.
    diagnostic=resources.bound(handoff['diagnostic'],256*1024);refs.append(diagnostic['source'])
    source_bindings=_dedup(refs)
    for ref in source_bindings:resources.checked(ref,32*resources.MIB if ref==interpreter else resources.MIB)
    spec=dict(kind='gefs_partial_joint_resource_spec_v1',root_review_approved=True,
        new_root=str(resources.NEW_ROOT),output_roots=list(resources.OUTPUT_ROOTS),control_cap_bytes=4*resources.MIB,
        superseded_setup_root=str(resources.SUPERSEDED_ROOT),
        superseded_setup_authority_ref=resources.SUPERSEDED_AUTHORITY_REF,
        superseded_setup_exit_ref=resources.SUPERSEDED_EXIT_REF,
        superseded_setup_spec_ref=resources.SUPERSEDED_SPEC_REF,
        metadata_file_growth_cap=800,metadata_directory_growth_cap=12,pending_write_cap_bytes=resources.MIB,
        review_utc=resources.REVIEW,expires_utc=resources.EXPIRY,slots=slots(),source_copies=copies,
        child_source_copy='run_gefs_partial_continuation.py',resource_source_copy='gefs_partial_resources.py',
        qualification_root='offline_capture',source_bindings=source_bindings,interpreter_ref=interpreter,
        handoff_ref=handoff_ref,partial_closeout_ref=handoff['diagnostic'])
    resources._spec(spec)
    need(resources.identity(handoff_path,resources.MIB)==handoff_ref
         and resources.identity(projection_path,resources.MIB)==projection_ref)
    for ref in source_bindings:resources.checked(ref,32*resources.MIB if ref==interpreter else resources.MIB)
    return spec


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handoff',type=Path,default=DEFAULT_HANDOFF)
    parser.add_argument('--projection',type=Path,default=DEFAULT_PROJECTION)
    args=parser.parse_args(argv)
    print(resources.canonical(prepare(handoff_path=args.handoff,projection_path=args.projection)).decode(),end='')


if __name__=='__main__':main()
