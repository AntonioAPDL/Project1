"""Actual retained scopes, precise source claims and no automatic acceptance."""
from collections import Counter
import copy
import json
from pathlib import Path
import socket
import sys

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import resolve_source_evidence as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Evidence-only test attempted network'))


def saved(tmp_path,name,value):
    path=tmp_path/name;path.write_text(json.dumps(value));return m.identity(path)


def test_actual_C2_samples_reuse_native_and_independent_structural_scope():
    before=[m.identity(p) for p in (m.C1C3,m.OBSERVATIONS,m.INDEPENDENT)]
    c=m.c2_quantity_review()
    assert c['structural_messages_already_checked']==8 and c['soil_structural_samples_already_checked']==4
    assert len(c['complete_native_exports'])==6
    assert [x['sample_id'] for x in c['C2_soil_samples_reviewed']]==['year_start_after','march_before']
    assert all(x['dataset']=='d094001' and x['selected_headers']['parameterNumber']==192 for x in c['C2_soil_samples_reviewed'])
    assert not c['C2_whole_cohort_qualified'] and c['exact_parent_export_conversion_lineage']=='UNKNOWN'
    assert not c['historical_numerical_edition_qualified'] and not c['historical_publication_qualified']
    assert not c['source_adopted'] and c['native_decoder_runs']==c['network_requests']==c['model_fits_started']==0
    assert before==[m.identity(p) for p in (m.C1C3,m.OBSERVATIONS,m.INDEPENDENT)]


@pytest.mark.parametrize('key,value',[('parameterNumber',22),('parameterCategory',3),('bottomLevel',1),
    ('units','kg m-2'),('stepType','avg'),('endStep',3),('localTablesVersion',0)])
def test_liquid_layer_unit_operator_and_table_changes_refused(key,value):
    data,_=m.read(m.OBSERVATIONS);header=copy.deepcopy(next(x['headers'] for x in data['observations'] if x['variable']=='soil'))
    header[key]=value
    with pytest.raises(ValueError):m.validate_soil_header(header)


def test_message_hash_membership_is_bound_to_complete_native_bytes(tmp_path):
    c=m.c2_quantity_review();ref=c['C2_soil_samples_reviewed'][0]['source_export']
    raw=Path(ref['path']).read_bytes();path=tmp_path/'truncated.grb2';path.write_bytes(raw[:-1])
    with pytest.raises(ValueError):m.native_message_hashes(m.identity(path))
    assert c['C2_soil_samples_reviewed'][0]['message_sha256'] in m.native_message_hashes(ref)


def test_changed_frozen_transition_report_refused(tmp_path):
    data,_=m.read(m.OBSERVATIONS);data['observations'][0]['time']['valid_utc']='2011-01-02T00:00:00+00:00'
    ref=saved(tmp_path,'changed.json',data)
    with pytest.raises(ValueError,match='Frozen evidence'):m.c2_quantity_review(observations=Path(ref['path']))


def test_new_view_links_completed_boundaries_and_typed_reader_without_promoting_sources(tmp_path):
    old,oldref=m.read(m.PRIOR_VIEW);c2=saved(tmp_path,'c2.json',m.c2_quantity_review());v=m.updated_view(c2)
    assert v['supersedes']==oldref and v['kind']==old['kind'] and v['schema_version']==1
    assert len(v['profiles'])==15 and len(v['recipes']['nldas_prefix_gefs_recent']['required_profile_ids'])==11
    assert v['origin_roles']==old['origin_roles'] and v['recipes']==old['recipes']
    assert Counter(v['origin_roles'].values())==dict(calibration=21,separation=3,assessment=23,illustration=4)
    for name,p in v['profiles'].items():
        assert all(p[k]==old['profiles'][name][k] for k in m.CRITERIA)
        assert not p['accepted_for_model_inputs'] and not p['complete_consumed_support'] and p['accepted_source_decisions']==[]
    for name in ('nldas_fora_rainf_prefix','nldas_noah_soil0_10_prefix'):
        assert len(v['profiles'][name]['evidence'])==len(old['profiles'][name]['evidence'])+5
        assert v['profiles'][name]['new_boundary_scope']['native_parity_assessment']==m.PARITY
        assert v['profiles'][name]['scope']['carry_in_before1993_covered'] is False
    assert v['profiles']['cfs_d093001_soil']['transition_scoped_evidence']['matching_collection_quantity_samples']==1
    assert v['profiles']['cfs_d094001_soil']['transition_scoped_evidence']['matching_collection_quantity_samples']==3
    assert v['profiles']['cfs_d094001_soil']['C2_quantity_scope_update']['product_interpretation_supported_for_two_samples']
    assert v['profiles']['cfs_d094001_soil']['scope']['C2_native_transition_qualified'] is False
    assert all(v['profiles'][n]['typed_composite_reader_checked'] for n in ('gefs_future_ppt','gefs_future_soil'))


@pytest.mark.parametrize('change',['whole_cohort','native_parity','source_adoption'])
def test_scoped_evidence_refuses_overclaim(tmp_path,monkeypatch,change):
    if change=='whole_cohort':
        data=m.c2_quantity_review();data['C2_whole_cohort_qualified']=True
        with pytest.raises(ValueError):m.updated_view(saved(tmp_path,'overclaim.json',data))
    else:
        original=m.read
        def changed(path,sha=None):
            data,ref=original(path,sha)
            if str(path).endswith('history_independent_closeout.r01.json'):
                if change=='native_parity':data['native_parity_assessment']='EXACT_NUMERIC_INTERFACE_MATCH'
                else:data['source_adopted']=True
            return data,ref
        monkeypatch.setattr(m,'read',changed)
        with pytest.raises(ValueError):m.diagnostic_boundaries()


def test_decision_packet_is_actionable_without_sending_or_adopting(tmp_path):
    c2=saved(tmp_path,'c2.json',m.c2_quantity_review());v=saved(tmp_path,'view.json',m.updated_view(c2));d=m.decision_packet(v,c2)
    assert len(d['default_required_profiles'])==11 and len(d['minimum_sufficient_cohort_evidence'])==3
    assert len(d['alternatives'])==5 and len(d['finite_leads'])==3
    inquiry=d['finite_leads'][0]
    assert inquiry['send_requires_new_explicit_instruction'] and not inquiry['send_authorized']
    assert not d['source_adopted'] and not d['full_history_acquisition_authorized']
    assert d['provider_messages_sent']==d['scientific_data_requests']==d['model_fits_started']==0
    assert 'Dropping some origins' in d['alternatives'][-1]['remaining']


def test_optional_glofas_scope_removes_unnecessary_UI_boundary_gate_only(tmp_path):
    old,oldref=m.read(m.PRIOR_VIEW);c2=saved(tmp_path,'c2.json',m.c2_quantity_review())
    path=m.resources.ROOT/'evidence/glofas_minor_release.scoped_claim.r01.json'
    v=m.updated_view(c2,path)
    assert v['new_evidence_refs']['GloFAS_minor_release']==m.identity(path)
    assert v['profiles']['glofas_future']['scope']['unresolved_UI_release_cycle']=='2022-12-14T00UTC'
    assert 'unresolved_release_cycle' not in v['profiles']['glofas_future']['scope']
    for name in ('glofas_history','glofas_future'):
        p=v['profiles'][name]
        assert not p['minor_release_scoped_interpretation']['exact_UI_cycle_alone_is_numerical_discontinuity_requirement']
        assert p['minor_release_scoped_interpretation']['actual_file_edition_and_publication_still_required']
        assert all(p[k]==old['profiles'][name][k] for k in m.CRITERIA)
    assert not v['profiles']['glofas_future']['current_entry_access_notice']['global_unavailability_established']
    assert 'current_entry_access_notice' not in v['profiles']['glofas_history']


@pytest.mark.parametrize('change',['edition','adoption','cycle','prior_view'])
def test_glofas_scope_cannot_promote_edition_or_silent_lineage_change(tmp_path,monkeypatch,change):
    path=m.resources.ROOT/'evidence/glofas_minor_release.scoped_claim.r01.json';data,_=m.read(path)
    if change=='edition':data['numerical_edition_status']='QUALIFIED'
    elif change=='adoption':data['source_adopted']=True
    elif change=='cycle':data['scope']['exact_UI_release_cycle_established']=True
    else:data['prior_source_view']['sha256']='0'*64
    ref=saved(tmp_path,'changed_glofas.json',data);monkeypatch.setattr(m,'EXPECTED_GLOFAS',ref['sha256'])
    with pytest.raises(ValueError):m.glofas_documentary_claim(Path(ref['path']),m.identity(m.PRIOR_VIEW))
