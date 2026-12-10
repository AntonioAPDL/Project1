"""Scoped interpretations cannot promote separate edition/publication claims."""
import copy
import json
from pathlib import Path
import socket
import sys

import pytest
sys.path.insert(0,str(Path(__file__).parents[2]/'scripts'))
import record_scoped_physical_claims as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Unexpected live network'))


def inputs():
    register,ref=m.matrix()
    context=json.loads(m.CONTEXT.read_bytes())
    atlas=json.loads(m.verify.read_ref(context['retained_atlas']))
    return register,ref,context,atlas


def test_actual_scoped_claims_preserve_register_and_independent_unknowns():
    before=m.verify.identity(m.MATRIX);geographic,soil=m.build()
    assert geographic['retained_preparation_candidate_latitude_longitude']==[37.05,-122.05]
    assert geographic['drainage_mismatch_flag'] is True
    assert geographic['exact_observed_model_catchment_equality_required_for_statistical_correction'] is False
    assert geographic['same_glofas_mainstem_proven'] is geographic['production_static_edition_certified'] is False
    assert geographic['candidate_replaced'] is geographic['new_weights_assigned'] is False
    assert soil['physical_product_interpretation_supported'] is True
    assert soil['exact_parent_export_conversion_lineage']=='UNKNOWN'
    assert soil['C2_transition_native_sample_qualified'] is False
    assert [row['headers']['generatingProcessIdentifier'] for row in soil['selected_native_messages']]==[82,197]
    for claim in (geographic,soil):
        assert claim['source_adopted'] is claim['historical_edition_certified'] is claim['historical_publication_certified'] is False
        assert claim['existing_edition_publication_claims_promoted'] is claim['existing_register_overwritten'] is False
    assert m.verify.identity(m.MATRIX)==before


@pytest.mark.parametrize('change',['wrong_point','duplicate_gauge','duplicate_channel','missing_native','wrong_count'])
def test_geographic_claim_requires_actual_frozen_unambiguous_footprint(change):
    register,ref,context,atlas=inputs();atlas=copy.deepcopy(atlas)
    selected=next(c for c in atlas['candidates'] if c['contains_nominal_gauge'])
    if change=='wrong_point':selected['longitude']=-122.15
    elif change=='duplicate_gauge':atlas['candidates'][0]['contains_nominal_gauge']=True
    elif change=='duplicate_channel':atlas['candidates'][0]['intersects_gauge_reach_anchor']=True
    elif change=='missing_native':selected['ldd']=None
    elif change=='wrong_count':atlas['candidates'].pop()
    with pytest.raises(ValueError):m.geographic_claim(context,atlas,ref,register['cohorts'])


@pytest.mark.parametrize('key,value',[('parameterCategory',3),('bottomLevel',1.0),('topLevel',0.1),
    ('units','kg m**-2'),('stepType','avg'),('centre',98),('localTablesVersion',2)])
def test_liquid_different_depth_units_operator_or_local_table_is_not_promoted(key,value):
    inventory=json.loads(m.INVENTORY.read_bytes())
    header=copy.deepcopy(inventory['retained_native_headers']['selected_soil_messages'][0]['headers'])
    header[key]=value
    with pytest.raises(ValueError,match='NativeNCEP'):m.validate_soil_header(header)


def test_selected_soil_message_hash_must_match_complete_native_bytes():
    inventory=json.loads(m.INVENTORY.read_bytes());register,ref=m.matrix()
    inventory['retained_native_headers']['selected_soil_messages'][0]['message_sha256']='0'*64
    with pytest.raises(ValueError,match='Selected header/message identity'):m.soil_claim(inventory,ref)


def test_complete_native_framing_does_not_accept_truncated_or_non_grib_bytes(tmp_path):
    path=tmp_path/'field.grb2';path.write_bytes(b'notGRIB')
    with pytest.raises(ValueError,match='nativeGRIB2 framing'):m.grib_message_identities([m.verify.identity(path)])
    path.write_bytes(b'GRIB')
    with pytest.raises(ValueError,match='nativeGRIB2 framing'):m.grib_message_identities([m.verify.identity(path)])
    raw=b'GRIB\x00\x00\x00\x02'+(100).to_bytes(8,'big')+b'7777'
    path.write_bytes(raw)
    with pytest.raises(ValueError,match='Truncated nativeGRIB2'):m.grib_message_identities([m.verify.identity(path)])


def test_wrong_register_scope_is_refused(tmp_path):
    register,ref=m.matrix();register['shared_closing_groups']=23
    path=tmp_path/'register.json';path.write_text(json.dumps(register))
    with pytest.raises(ValueError,match='Existing22group'):m.matrix(path)
