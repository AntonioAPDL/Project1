#!/usr/bin/env python3
"""Two-row real-parser qualification using memory-only fictional HTTP replies."""
from collections import Counter
import hashlib
import importlib.util
from pathlib import Path
import sys
import time

import continue_gefs_bounded_metadata as library
import gefs_partial_batch as batch
import prepare_gefs_partial_handoff as handoff_module


def need(ok):
    if not ok:
        raise ValueError('PARTIAL_OFFLINE_CAPTURE_REFUSED')


def forbid_network(event,args):
    if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.exec','os.posix_spawn'):
        raise RuntimeError('PARTIAL_OFFLINE_CAPTURE_NETWORK_FORBIDDEN')


def qualify(plan,handoff,projection,worker,selector,adapter,compatibility,guard,root):
    """Exercise both fresh-query modes with unchanged capture and independent audit.

    The caller owns this separate qualification process and supplies its actual
    resource guard. This function permanently denies network/process egress in
    that process; it cannot turn qualification into production collection.
    """
    sys.addaudithook(forbid_network)
    need(projection['status']=='PROJECTED_NOT_AUTHORIZED' and projection['full_ancestry_replayed'] is True
         and projection['acquisition_authorized'] is False
         and projection['handoff']['sha256']==handoff_module.digest(handoff))
    root=Path(root);need(root.is_absolute() and root.resolve()==root and root.is_dir())
    output=root/'offline_capture';need(not output.exists())
    rows=[next(row for row in handoff['rows'] if 'journal_derived_parent_evidence' in row),
          next(row for row in handoff['rows'] if row['parent'] is None and row['index_payload'] is None)]
    need(rows[0]['index_payload'] is None and rows[0]['parent'] is not None)
    domain=set(handoff_module.diagnostic.query_domain(rows));need(len(domain)==3
        and not domain.intersection(map(tuple,handoff['spent_requests'])))
    projected={(row['method'],row['url']):row['historical_count'] for row in projection['projection']}
    need(all(query in projected and type(projected[query]) is int and 0<=projected[query]<2 for query in domain))
    # Reuse the immutable controller solely to obtain its qualified local byte
    # fixtures and independent native-index auditor, never its provider path.
    original=handoff_module.diagnostic.Reader().bound_json(handoff['original_plan'])
    source=original['source'];handoff_module.diagnostic.Reader().read(source['path'],128*1024,source)
    spec=importlib.util.spec_from_file_location('_partial_capture_original_controller',source['path'])
    controller=importlib.util.module_from_spec(spec);sys.modules[spec.name]=controller;spec.loader.exec_module(controller)
    ctx,_=controller.baseline()
    diagnosis=ctx.c.old_role(ctx.producer).legacy().diagnosis
    calls=[]
    def actual_guard(incoming=0):
        result=guard(incoming);need(result is True or type(result) is dict and result.get('status')=='ALLOW')
        calls.append(incoming);return result
    requests={}
    for row in rows:
        item=row['task'];raw=diagnosis.fixture_index(item)
        if row['parent'] is None:
            requests['HEAD',item['url']]=diagnosis.http_fixture(b'',150)
        requests['GET',item['url']+'.idx']=diagnosis.http_fixture(raw,len(raw)).replace(
            b'"offline-fixture"',('"'+hashlib.md5(raw).hexdigest()+'"').encode())
    need(set(requests)==domain)
    actual_guard(512*1024);output.mkdir();(output/'parents').mkdir();(output/'indexes').mkdir();(output/'requests.jsonl').touch()
    inherited=handoff['inherited_costs']
    spend=dict(attempts=inherited['attempts'],body_bytes=inherited['body'],header_bytes=inherited['header'],
        attempt_keys={worker.exact(*query) for query in handoff['spent_requests']})
    history=Counter({worker.exact(*query):projected[query] for query in domain})
    budget=library.one_pass_budget(worker,domain,output,history,spend,actual_guard,3,time.monotonic()+1200)
    proxy=batch.WorkerProxy(worker,compatibility,rows,lambda phase,incoming=0:actual_guard(incoming or 1))
    transport=diagnosis.fixture_transport(worker,requests);refs={}
    started=time.monotonic()
    for row in rows:
        refs[row['task']['source_key']]=adapter.capture_parent(proxy,selector,row,output,budget,transport,actual_guard)
    proof=controller.audit_records(original,rows,refs,budget.ledger)
    need(proof['parents']==2 and proof['requests']==3 and budget.new==3
         and budget.uncertain_body==budget.uncertain_header==0)
    raw=worker.checked(refs[rows[0]['task']['source_key']]).read_bytes()
    captured=handoff_module.diagnostic.strict_json(raw)
    need(captured['journal_derived_parent_evidence']==handoff['trailing_HEAD_evidence'])
    return dict(kind='gefs_partial_real_parser_offline_capture_v1',status='PASS_OFFLINE_ONLY',
        source=batch.file_identity(Path(__file__).resolve()),rows=2,simulated_requests=3,
        modes=dict(journal_HEAD_reused_index_GET=1,both_missing=1),simulated_body_bytes=budget.body,
        simulated_header_bytes=budget.header,simulated_uncertainty_bytes=budget.uncertain_body+budget.uncertain_header,
        guard_calls=len(calls),guard_incoming_max=max(calls),wall_seconds=time.monotonic()-started,
        independent_audit=proof,derivative_HEAD_provenance_preserved=True,
        actual_metadata_spending_unchanged=True,scientific_evidence=False,new_HTTP_requests=0,
        acquisition_authorized=False,source_adopted=False,fitting_authorized=False,model_fits_started=0)
