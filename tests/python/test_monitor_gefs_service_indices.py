"""No-download fixtures for the independent finite service observer."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import monitor_gefs_service_indices as m


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network permitted'))
    root=tmp_path/'runtime';control=root/'control';control.mkdir(parents=True)
    monkeypatch.setattr(m,'ROOT',root);monkeypatch.setattr(m,'MONITOR',root/'monitor')
    monkeypatch.setattr(m,'AUTHORITY',control/'monitor.authority.json')
    monkeypatch.setattr(m.collector,'AUTHORITY',control/'authority.json')
    monkeypatch.setattr(m.collector,'PREVIOUS',tmp_path/'previous')
    monkeypatch.setattr(m,'now',lambda:datetime(2026,12,11,19,tzinfo=timezone.utc))
    source=tmp_path/'source.py';source.write_text('# fixture\n');ref=m.identity(source)
    rootplan=tmp_path/'plan.md';rootplan.write_text('Fixture plan\n')
    qualification=tmp_path/'qualification.json';put(qualification,dict(status='HOLD',network_requests=0))
    put(m.collector.PREVIOUS/'control/monitor.plan.json',dict(sources=dict(observer=ref)))
    monkeypatch.setattr(m.collector,'ANCESTOR',tmp_path/'ancestor')
    put(m.collector.ANCESTOR/'source_binding.json',dict(fixture=True))
    put(m.collector.AUTHORITY,dict(source=m.identity(Path(m.collector.__file__).resolve()),
        resource_helper=ref,root_plan=m.identity(rootplan)))
    authority=m.make_authority(rootplan,source,qualification);put(m.AUTHORITY,authority)
    writes=[]
    @contextmanager
    def lock():yield
    def save(path,value,packet,immutable=True):
        assert packet=='monitor';writes.append((path,value));return put(path,value)
    helper=SimpleNamespace(packet_lock=lock,guard=lambda *a,**k:None,save=save,
        cleanup_save=lambda path,value,packet:save(path,value,packet))
    monkeypatch.setattr(m,'resources',lambda _:helper)
    return SimpleNamespace(root=root,source=source,authority=authority,writes=writes)


def test_source_bound_authority_and_no_acquisition_scope(setup):
    a=m.validate();assert a==setup.authority
    assert a['network_requests']==a['new_children_started']==a['model_fits_started']==0


@pytest.mark.parametrize('field,value',[('root_review_approved',False),('network_requests',1),
    ('model_fits_started',False),('automatic_restarts',1),('poll_seconds',1),
    ('expires_utc','2027-01-01T00:00:00Z'),('review_utc','2027-01-01T00:00:00Z'),
    ('python_executable','/different/python')])
def test_authority_cannot_widen_scope_or_clock(setup,field,value):
    put(m.AUTHORITY,dict(setup.authority,**{field:value}))
    with pytest.raises(ValueError):m.validate()


def test_changed_dependency_or_expired_monitor_refuses(setup,monkeypatch):
    setup.source.write_text('changed')
    with pytest.raises(ValueError,match='changed'):m.validate()
    setup.source.write_text('# fixture\n');monkeypatch.setattr(m,'now',lambda:m.EXPIRY)
    with pytest.raises(ValueError,match='expired'):m.validate()


def test_failed_collector_never_releases_followon(setup,monkeypatch):
    monkeypatch.setattr(m.collector,'terminal_handoff',lambda:dict(status='TERMINAL_FAILURE'))
    with pytest.raises(ValueError,match='without successful'):m.reconcile(setup.authority)


def test_waiting_is_read_only_and_has_no_followon(setup,monkeypatch):
    monkeypatch.setattr(m.collector,'terminal_handoff',lambda:None)
    assert m.reconcile(setup.authority) is None and not setup.writes


def test_successful_index_proof_records_explicit_metadata_hold_without_HTTP(setup,monkeypatch):
    monkeypatch.setattr(m,'reconcile',lambda _:dict(independent=True,qualified_tasks=173599))
    result=m.run()
    assert result['status']=='INDEX_VERIFIED_METADATA_TIMING_HOLD'
    assert result['metadata_execution_qualified'] is False
    assert result['network_requests']==result['native_GRIB_GETs']==result['new_children_started']==0
    assert len(setup.writes)==2


def test_review_closes_without_polling_or_launching(setup,monkeypatch):
    monkeypatch.setattr(m,'now',lambda:m.REVIEW)
    monkeypatch.setattr(m,'reconcile',lambda _:pytest.fail('Review crossed into reconciliation'))
    result=m.run()
    assert result['status']=='HOLD_INDEPENDENT_REVIEW'
    assert result['network_requests']==0 and result['new_children_started']==0


def test_duplicate_monitor_does_not_rewrite_receipt(setup,monkeypatch):
    old={'original':True};put(m.MONITOR/'started.json',old)
    monkeypatch.setattr(m,'reconcile',lambda _:pytest.fail('Duplicate monitor ran'))
    with pytest.raises(ValueError,match='already consumed'):m.run()
    assert m.read(m.MONITOR/'started.json')==old and not setup.writes


def test_reconciliation_error_closes_as_hold_and_never_starts_child(setup,monkeypatch):
    def failed(_):raise ValueError('Unsettled ledger fixture')
    monkeypatch.setattr(m,'reconcile',failed)
    result=m.run();assert result['status']=='HOLD_INDEPENDENT_REVIEW'
    assert 'Unsettled ledger' in result['error'] and result['network_requests']==0


def test_inventory_wrong_schema_refused_before_origin_read(tmp_path):
    cfg=tmp_path/'cfg.json';put(cfg,dict(origins=[]))
    path=tmp_path/'inventory.json';put(path,dict(kind='wrong'))
    with pytest.raises(ValueError,match='inventory coverage'):
        m.audit_inventory(path,dict(original_source=dict(configuration=m.identity(cfg))))
