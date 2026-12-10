"""Source-grid-specific fixed geographical rule; no data acquisition or fitting."""
from copy import deepcopy
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import qualify_nldas_fixed_regional_rule as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Geographic proof is offline'))


def test_complete_analytic_domain_yields_unique_nearest_supported_candidate():
    nodes=m.grid_nodes()
    assert len(nodes)==12 and (nodes[0]['global_row'],nodes[0]['global_column'])==(96,23)
    assert nodes[0]['distance_km']==pytest.approx(2.1990053419572,abs=1e-10)
    assert nodes[1]['distance_km']>10 and all(n['distance_km']<=25 for n in nodes)
    assert m.distance(*m.SITE)==0


@pytest.mark.parametrize('argument',[{'grid':dict(m.GRID,step=.25)}, {'site':(37.1,-122.1)}, {'radius':30}])
def test_unreviewed_grid_gauge_or_search_radius_cannot_change_fixed_rule(argument):
    with pytest.raises(ValueError,match='Fixed native'):m.grid_nodes(**argument)


def test_actual_retained_native_support_reproduces_scoped_conformance_only():
    result=m.build()
    assert result['status']=='SAMPLED_FIXED_REGIONAL_RULE_CONFORMS' and result['same_regional_rule']
    assert result['sampled_fields_checked']==dict(Rainf=98,SoilM_0_10cm=18)
    assert result['historical_numerical_cohort_identity']==result['historical_publication_by_cutoff']=='UNKNOWN'
    assert not result['source_adopted'] and not result['full_history_support_qualified']
    assert not result['exact_cells_across_different_grids_required'] and not result['basin_mean_claimed']


def test_altered_native_identity_is_refused_instead_of_switching_point(tmp_path):
    path=tmp_path/'native';path.write_bytes(b'original');ref=m.resources.identity(path);path.write_bytes(b'changed')
    with pytest.raises(ValueError,match='changed'):m.native_support(ref,'SoilM_0_10cm')


@pytest.mark.parametrize('field',['SMLiq_0_10cm','SOILW','Rainf_monthly'])
def test_undeclared_quantity_cannot_use_known_support(field):
    with pytest.raises(ValueError,match='Declared'):m.native_support({},field)
