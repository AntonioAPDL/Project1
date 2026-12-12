"""Focused guardian publication/configuration tests with fabricated processes."""
from datetime import timedelta
import json
import os
from pathlib import Path
import signal
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import guard_gefs_existing_parent as g
from test_guard_gefs_existing_parent_independent import fixture,PARENT,OUTER,DEADLINE,write


@pytest.mark.parametrize('key,value',[
    ('cleanup_seconds',31),('cleanup_seconds',True),('kill_wait_seconds',11),
    ('poll_seconds',60.0),('original_review_utc','2026-12-12T20:01:00+00:00'),
    ('root_review_approved',False),('deadline_utc','2026-12-12T20:06:00+00:00'),
])
def test_fixed_authority_refuses_policy_changes(tmp_path,monkeypatch,key,value):
    path,a,w=fixture(tmp_path,monkeypatch);a[key]=value;write(path,a)
    with pytest.raises(ValueError):w.run()
    assert not w.events and not(path.parent/'launch.json').exists()


def test_source_and_authority_are_separate_frozen_objects(tmp_path,monkeypatch):
    path,a,w=fixture(tmp_path,monkeypatch)
    Path(a['original_authority']['path']).write_text('{"changed":true}')
    report=w.run()
    assert report['status']=='HOLD' and not w.events
    assert not(path.parent/'heartbeat.json').exists()


def test_duplicate_authority_json_keys_are_not_silently_accepted(tmp_path,monkeypatch):
    path,a,w=fixture(tmp_path,monkeypatch)
    raw=path.read_text();path.write_text(raw.replace('"poll_seconds": 60','"poll_seconds": 60,"poll_seconds": 60'))
    with pytest.raises(ValueError):w.run()
    assert not w.events


def test_controls_are_single_use_and_existing_bytes_preserved(tmp_path,monkeypatch):
    path,a,w=fixture(tmp_path,monkeypatch)
    (path.parent/'heartbeat.json').write_bytes(b'preserve earlier ownership')
    report=w.run()
    assert report['status']=='HOLD' and not w.events
    assert (path.parent/'heartbeat.json').read_bytes()==b'preserve earlier ownership'
    assert report['control_reservation_bytes']==24*1024 and report['retained_control_bytes'] is None


def test_frozen_guardian_copy_remains_under_named_retention_caps(tmp_path,monkeypatch):
    path,a,w=fixture(tmp_path,monkeypatch)
    w.after_sleep=lambda world:world.states.update({PARENT:world.absent(PARENT)})
    report=w.run();root=path.parent
    assert report['status']=='COMPLETE_PARENT_CLOSED'
    assert (root/'guard.source.py').stat().st_size<=24*1024
    assert (root/'authority.json').stat().st_size<=12*1024
    assert (root/'launch.json').stat().st_size<=4*1024
    assert (root/'heartbeat.json').stat().st_size<=4*1024
    assert (root/'final.json').stat().st_size<=16*1024
    assert report['retained_control_bytes']==sum(p.stat().st_size for p in root.iterdir())<=64*1024
    stored=json.loads((root/'final.json').read_bytes())
    assert stored['final_identity'] is None and stored['retained_control_bytes'] is None
    assert report['nonchild_reaping_claimed'] is False and report['collectors_started']==0


@pytest.mark.parametrize('bad',[None,True,float('nan')])
def test_invalid_monotonic_clock_holds_without_signal(tmp_path,monkeypatch,bad):
    path,a,w=fixture(tmp_path,monkeypatch)
    report=g.run(path,clock=w.clock,sleep=w.sleep,process=w.process,send=w.send,monotonic=lambda:bad)
    assert report['status']=='HOLD' and not w.events


def test_source_failure_after_intent_never_causes_a_signal(tmp_path,monkeypatch):
    path,a,w=fixture(tmp_path,monkeypatch,before=0);old=g._fill
    def change(path,inode,value,maximum):
        result=old(path,inode,value,maximum)
        if value.get('signal_events'):
            Path(a['parent']['source']['path']).write_text('# changed fixture\n')
        return result
    monkeypatch.setattr(g,'_fill',change)
    report=w.run()
    assert report['status']=='HOLD' and not w.events
    assert len(report['signal_events'])==1 and report['signal_events'][0]['delivery']=='UNKNOWN'


def test_signal_intent_exists_before_injected_delivery(tmp_path,monkeypatch):
    path,a,w=fixture(tmp_path,monkeypatch,before=0)
    def verify(world,pid,number):
        stored=json.loads((path.parent/'heartbeat.json').read_bytes())
        assert stored['signal_events'][-1]['pid']==pid
        assert stored['signal_events'][-1]['delivery']=='INTENT'
        world.states[PARENT]=world.absent(PARENT)
    w.after_send=verify;report=w.run()
    assert report['status']=='DEADLINE_STOPPED' and len(w.events)==1
    assert report['signal_events'][0]['delivery']=='CONFIRMED'


def test_proc_handle_reads_are_bounded_before_decoding(monkeypatch):
    reads=[];opened=[];closed=[]
    monkeypatch.setattr(g.os,'open',lambda name,*a,**k:opened.append((name,k)) or 123)
    monkeypatch.setattr(g.os,'read',lambda fd,size:reads.append(size) or b'x'*size)
    monkeypatch.setattr(g.os,'close',lambda fd:closed.append(fd))
    with pytest.raises(ValueError):g._from_handle(55,999999)
    assert reads==[8193] and opened[0][1]['dir_fd']==55 and closed==[123]


def test_pinned_sender_refuses_changed_identity_and_closes_handle(monkeypatch):
    delivered=[];closed=[]
    monkeypatch.setattr(g,'_open_process_handle',lambda pid:123)
    monkeypatch.setattr(g,'_from_handle',lambda fd,pid:dict(alive=True,start_ticks=999,argv=['different']))
    monkeypatch.setattr(g.signal,'pidfd_send_signal',lambda *a:delivered.append(a))
    monkeypatch.setattr(g.os,'close',lambda fd:closed.append(fd))
    with pytest.raises(ValueError):g._send_pinned(dict(pid=999999,start_ticks=1,argv=['expected']),signal.SIGTERM,lambda:None)
    assert not delivered and closed==[123]
