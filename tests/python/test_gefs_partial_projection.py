"""Pure cold-ancestry projection seams; no old ledger or service is opened."""
from collections import Counter
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_gefs_partial_projection as q
import prepare_gefs_metadata_handoff as prior
from test_gefs_partial_batch import synthetic_handoff


def fixture():
    handoff,_=synthetic_handoff()
    exact=lambda method,url: method+' '+url
    keys=[exact(*query) for query in handoff['spent_requests']]
    parts=[]; offset=0
    for count in (100,100,54,252,256,256,123):
        parts.append(Counter({key:1 for key in keys[offset:offset+count]})); offset+=count
    # One requested key has one earlier attempt; other missing keys are known
    # absent only because this entire fictional base counter was replayed.
    base=Counter({exact(*handoff['residual_requests'][0]):1,'older unrelated request':2})
    prefix=base.copy()
    for part in parts[:3]:prefix.update(part)
    expected=dict(distinct_keys=len(prefix),attempts=sum(prefix.values()),counts_sha256=prior.counts_digest(prefix))
    return base,parts,handoff,expected,exact


def test_complete_replay_distinguishes_one_earlier_attempt_from_true_absence():
    base,parts,handoff,expected,exact=fixture()
    result=q.compile_projection(base,parts,handoff,expected,exact=exact,counts_digest=prior.counts_digest)
    assert result['projection'][0]['historical_count']==1
    assert {row['historical_count'] for row in result['projection'][1:]}=={0}
    assert result['old_prefix_reproduced']==expected and result['metadata_requests_replayed']==1141
    assert result['full_replayed_ancestry']['attempts']==sum(base.values())+1141
    assert result['full_ancestry_replayed'] and not result['acquisition_authorized']


@pytest.mark.parametrize('mutation',['prefix','duplicate','bool','exhausted','missing_metadata'])
def test_incomplete_mixed_or_exhausted_ancestry_refuses(mutation):
    base,parts,handoff,expected,exact=fixture()
    if mutation=='prefix':expected['counts_sha256']='0'*64
    elif mutation=='duplicate':parts[3].update(parts[0])
    elif mutation=='bool':parts[0][next(iter(parts[0]))]=True
    elif mutation=='exhausted':
        key=exact(*handoff['residual_requests'][0]);base[key]=2
        prefix=base.copy()
        for part in parts[:3]:prefix.update(part)
        expected=dict(distinct_keys=len(prefix),attempts=sum(prefix.values()),counts_sha256=prior.counts_digest(prefix))
    else:parts[-1].pop(next(iter(parts[-1])))
    with pytest.raises(ValueError,match='PARTIAL_PROJECTION_REFUSED'):
        q.compile_projection(base,parts,handoff,expected,exact=exact,counts_digest=prior.counts_digest)


def test_actual_native_ancestry_wrapper_retains_prefix_contract():
    ref=dict(path='/fictional/ledger.jsonl',bytes=100,sha256='a'*64)
    refs,prefixes=q.ancestry_references([dict(identity=ref,prefix=True)])
    assert refs==[ref] and prefixes=={ref['path']:True}
    with pytest.raises(ValueError,match='PARTIAL_PROJECTION_REFUSED'):
        q.ancestry_references([dict(identity=ref,prefix=1)])
