"""Offline qualifier representation, preserving native types and scientific masks."""
import copy
import gzip
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import reconcile_usgs_array_qualifiers as m


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Offline only'))


def collection(values):
    return dict(type='FeatureCollection', features=[dict(type='Feature',id=str(i),
        properties=dict(time='2010-01-01T00:00:00Z',qualifier=value))
        for i,value in enumerate(values)])


def test_arrays_become_reversible_opaque_text_in_a_copy_not_mutated_native():
    original=collection([None,'known-opaque-string',['ESTIMATED'],[],['a','b']]); before=copy.deepcopy(original)
    adapted,report=m.adapt(original)
    assert original==before and report['changed_features']==3
    assert [f['properties']['qualifier'] for f in adapted['features']][:2]==[None,'known-opaque-string']
    for row in report['changes']:
        assert json.loads(row['parser_representation'])==row['original_native_value']
    assert not report['quality_policy_adopted'] and not report['qualifier_semantics_decoded']
    assert report['empty_arrays_conservatively_remain_flagged']


@pytest.mark.parametrize('value',[{},91,True,[91],[None],['a',{}]])
def test_other_unknown_native_types_still_hold(value):
    with pytest.raises(ValueError,match='arrays of strings'):m.adapt(collection([value]))


def test_actual_retained_archive_resolves_representation_and_preserves_numeric_and_quality_difference():
    original=m.read(m.ROOT/'201001/receipt.json')
    raw=gzip.decompress(m.checked(original['native_archive']['gzip']).read_bytes())
    plan=m.read(m.resources.ROOT/'gauge.plan.json')
    days,summary,representation=m.analyze(raw,plan,original['task'])
    assert summary['native_points']==2976 and representation['changed_features']==18
    assert summary['numerically_complete_days']==31
    assert summary['approved_no_other_flag_candidate_days'] < 31
    assert all(day['numerically_complete'] for day in days)
    assert not summary['quality_policy_adopted'] and not summary['legacy_91_meaning_resolved']
    assert summary['largest_observed_spacing_seconds']==1800
    assert m.read(m.ROOT/'201001/receipt.json')['status']=='HOLD'


def test_different_raw_native_identity_cannot_be_reconciled_under_this_qualification():
    with pytest.raises(ValueError,match='exact retained'):
        m.analyze(b'{}',{}, {})
