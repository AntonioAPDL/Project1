"""Admission and transport-contract checks; providers and real secrets forbidden."""
from copy import deepcopy
import json
from pathlib import Path
import ssl
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import history_batch_runtime as r
import qualify_history_tls_runtime as fixture

REPO = Path(__file__).resolve().parents[2]
VIEW = Path('/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/final_r02/source_evidence_view.r03.json')


def spec(tmp_path, component='nldas'):
    now = time.monotonic()
    return dict(kind='finite_history_batch_runtime_v1', component=component,
        selection=[1] if component=='nldas' else [0], preparation=r.owned.identity(
            REPO/'docs/model_audit/remaining_history_preparation_20261213.json', maximum=4*r.MIB),
        source_view=r.owned.identity(VIEW), analysis_context=None if component=='nldas' else
            fixture.gauge_context(tmp_path), credential_path=str(tmp_path/'must-not-open.netrc')
            if component=='nldas' else None, artifact_root=str(tmp_path/'must-not-create'),
        mode='provider', tls_fixture=None, review_deadline=now+60, closeout_deadline=now+65,
        limits=dict(retained_bytes=16*r.MIB, free_floor_bytes=30*r.GIB,
            address_space_bytes=512*r.MIB, cpu_seconds=30, file_size_bytes=5*r.MIB,
            wall_seconds=55, term_seconds=.2, kill_seconds=1))


@pytest.mark.parametrize('component', ['nldas','gauge'])
def test_actual_held_source_refuses_before_space_credentials_or_child(tmp_path, component):
    c = spec(tmp_path, component)
    with patch.object(r, 'resource_guard', side_effect=AssertionError('space reached')), \
         patch.object(r.subprocess, 'Popen', side_effect=AssertionError('child reached')), \
         patch.object(r.owned, 'load_credentials', side_effect=AssertionError('private read')):
        result = r.supervise(c)
    assert result['status']=='HOLD' and result['failure_category']=='HOLD_SOURCE_QUALIFICATION'
    assert not result['spawned'] and not Path(c['artifact_root']).exists()
    assert len(result['held_profiles'])==len(r.PROFILES[component])
    assert result['provider_requests_observed'] is None
    assert not result['source_adopted'] and not result['fitting_authorized']


def test_component_eligibility_is_not_the_eleven_profile_bundle_union(tmp_path):
    view = r.document(spec(tmp_path)['source_view'])
    held = r.source_review(view, 'nldas')
    view['profiles']['nwm_history'] = dict(numerical_edition_status='BAD_UNRELATED')
    assert r.source_review(view, 'nldas')==held


def test_fictional_positive_statuses_cannot_authorize_provider(tmp_path):
    c = spec(tmp_path)
    c['source_view'] = fixture.reviewed_fixture(tmp_path)
    with pytest.raises(ValueError, match='Fixture/provider'):
        r.supervise(c)
    assert not Path(c['artifact_root']).exists()


def test_nonempty_bound_evidence_is_required_even_for_positive_fixture(tmp_path):
    ref = fixture.reviewed_fixture(tmp_path)
    v = r.document(ref)
    evidence = v['profiles']['nldas_fora_rainf_prefix']['evidence'][0]
    Path(evidence['path']).write_bytes(b'altered')
    with pytest.raises(ValueError, match='scientific evidence'):
        r.source_review(v, 'nldas', fixture=True)


def test_changed_source_view_is_refused(tmp_path):
    c = spec(tmp_path)
    c['source_view'] = dict(c['source_view'], sha256='0'*64)
    with pytest.raises(ValueError, match='Changed public input'):
        r.supervise(c)


@pytest.mark.parametrize('field,value', [('provider_dataset_id','OTHER_PRODUCT'),
    ('native_field_id','SoilM_0_100cm'), ('fixed_native_point',dict(latitude=37.,longitude=-122.))])
def test_positive_evidence_for_another_product_or_point_is_refused(tmp_path, field, value):
    view=r.document(fixture.reviewed_fixture(tmp_path))
    view['profiles']['nldas_noah_soil0_10_prefix'][field]=value
    with pytest.raises(ValueError,match='fixed query'):
        r.source_review(view,'nldas',fixture=True)


@pytest.mark.parametrize('component,selection', [('nldas',[0]), ('nldas',[332]),
    ('nldas',[1,1]), ('nldas',[1,2,3]), ('nldas',[True]), ('gauge',[335])])
def test_retained_or_out_of_scope_requests_refused(tmp_path, component, selection):
    c = spec(tmp_path, component); c['selection']=selection
    with pytest.raises(ValueError):
        r.validate(c)


@pytest.mark.parametrize('change', ['deadline','typed_limit','provider_ca','retry','gauge_credentials'])
def test_expired_ambiguous_or_expanded_contracts_refused(tmp_path, change):
    c = spec(tmp_path, 'gauge' if change=='gauge_credentials' else 'nldas')
    if change=='deadline': c['review_deadline']=time.monotonic()-1
    if change=='typed_limit': c['limits']['wall_seconds']=True
    if change=='provider_ca': c['tls_fixture']=dict(port=1234, ca={})
    if change=='retry': c['retries']=1
    if change=='gauge_credentials': c['credential_path']='/private/should-not-open'
    with pytest.raises(ValueError):
        r.validate(c)


def test_dependency_closure_includes_both_unchanged_scientific_paths():
    names={Path(x['path']).name for x in r.sources()}
    assert {'history_batch_runtime.py','prepared_history_batches.py','nldas_monthly_session.py',
        'nldas_monthly_native.py','prepare_verification_gauge.py','qualify_usgs_utc_daily.py',
        'audit_nldas_monthly_campaign.py','nldas_owned_worker.py'} <= names


def test_provider_factory_uses_system_verified_tls_and_fixed_host(tmp_path):
    c = spec(tmp_path)
    with patch.object(r.http.client,'HTTPSConnection') as connection:
        r.factory(c, 'api.giovanni.earthdata.nasa.gov', timeout=1, context=object())
        context = connection.call_args.kwargs['context']
        assert context.verify_mode==ssl.CERT_REQUIRED and context.check_hostname
        with pytest.raises(ValueError, match='Unexpected provider'):
            r.factory(c, 'unapproved.example', timeout=1, context=None)
        assert connection.call_count==1


def test_whole_history_space_obligations_survive_a_small_batch(tmp_path):
    c = spec(tmp_path)
    with patch.object(r.shutil,'disk_usage',return_value=SimpleNamespace(free=31*r.GIB)):
        with pytest.raises(ValueError,match='Fresh filesystem'):
            r.resource_guard(c,'INITIAL',{})
    assert not Path(c['artifact_root']).exists()


def test_symlink_output_does_not_supply_retained_capacity(tmp_path):
    target=tmp_path/'actual'; target.write_bytes(b'fixture')
    root=tmp_path/'output'; root.mkdir(); (root/'alias').symlink_to(target)
    with pytest.raises(ValueError, match='alias'):
        r.usage(root)


def test_gauge_conservative_prewindow_reservation_needs_more_than_eight_mib(tmp_path):
    c=spec(tmp_path,'gauge'); c['limits']['retained_bytes']=8*r.MIB
    with pytest.raises(ValueError,match='Retained allocation'):
        r.resource_guard(c,'BEFORE_GAUGE_WINDOW',dict(incoming_bytes=8*r.MIB+98304))


def test_duplicate_publication_preserves_existing_files(tmp_path):
    c=spec(tmp_path); root=Path(c['artifact_root']); root.mkdir()
    old=root/'supervisor.result.json'; old.write_bytes(b'prior result')
    c['source_view']=fixture.reviewed_fixture(tmp_path)
    c['mode']='loopback_tls'; c['tls_fixture']=dict(port=12345,ca=c['source_view'])
    with pytest.raises(ValueError,match='Fresh exclusive'):
        r.supervise(c)
    assert old.read_bytes()==b'prior result'
