"""Prospective launch rights and residual binding, with fictional records only."""
import copy
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_gefs_partial_launch as q
from test_gefs_partial_batch import synthetic_handoff,ref


def fixture():
    h,_=synthetic_handoff()
    h.update(metadata_ledgers_replayed=7,final_input_identities_rechecked=True)
    h['full_ancestry']['distinct_keys']=200000
    reference=ref('handoff.json')
    rows=[dict(method=method,url=url,historical_count=0) for method,url in h['residual_requests']]
    p=dict(kind='gefs_partial_cold_ancestry_projection_v1',status='PROJECTED_NOT_AUTHORIZED',
        handoff=reference,projection_queries=755,full_ancestry_replayed=True,
        absent_keys_evaluated_after_complete_replay=True,final_immutable_witnesses_rechecked=True,
        metadata_requests_replayed=1141,prospective_metadata_retries_authorized=False,
        acquisition_authorized=False,source_adopted=False,fitting_authorized=False,
        model_fits_started=0,new_HTTP_requests=0,projection=rows,projection_sha256=q.handoff_module.digest(rows),
        full_native_ledger_refs=h['full_ancestry']['ledger_refs'],metadata_ledger_refs=[],
        old_prefix_reproduced={key:h['full_ancestry'][key] for key in ('distinct_keys','attempts','counts_sha256')},
        immutable_stat_witnesses={},immutable_witness_references=[])
    h['metadata_ledger_refs']=[]
    return h,p,reference


def test_fictional_finite_spec_semantics_preserve_inputs():
    h,p,r=fixture();before=copy.deepcopy((h,p,r))
    q.validate(h,p,r)
    assert (h,p,r)==before
    slots=q.slots()
    assert len(slots)==21 and slots['qualification.json']==128*1024
    assert slots['watch.heartbeat.json']==8*1024 and max(slots.values())<=128*1024


@pytest.mark.parametrize('change',['wrong_handoff','replayed_lifetime_ceiling','scientific_promotion',
    'wrong_query_order','changed_ancestry','bool_count','changed_cost','false_complete_replay'])
def test_incompatible_evidence_cannot_become_launch_spec(change):
    h,p,r=fixture()
    if change=='wrong_handoff':p['handoff']=ref('other.json')
    elif change=='replayed_lifetime_ceiling':
        p['projection'][0]['historical_count']=2;p['projection_sha256']=q.handoff_module.digest(p['projection'])
    elif change=='scientific_promotion':p['source_adopted']=True
    elif change=='wrong_query_order':
        p['projection'][:2]=reversed(p['projection'][:2]);p['projection_sha256']=q.handoff_module.digest(p['projection'])
    elif change=='changed_ancestry':p['old_prefix_reproduced']['counts_sha256']='0'*64
    elif change=='bool_count':p['projection_queries']=True
    elif change=='changed_cost':h['inherited_costs']['attempts']=0
    else:p['full_ancestry_replayed']=False
    with pytest.raises(ValueError):q.validate(h,p,r)
