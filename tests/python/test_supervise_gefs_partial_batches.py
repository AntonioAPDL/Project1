from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import supervise_gefs_partial_batches as s


def publisher(tmp_path):
    sizes={'slot.json':4096}
    slots={}
    for name,size in sizes.items():
        p=tmp_path/name;p.write_bytes(b'\0'*size);st=p.stat()
        slots[name]=dict(bytes=size,device=st.st_dev,inode=st.st_ino)
    return s.ReservedPublisher(tmp_path,slots)


def test_reserved_publication_keeps_extent_and_identity(tmp_path):
    p=publisher(tmp_path);before=(tmp_path/'slot.json').stat()
    ref=p('slot.json',{'status':'HOLD','new_work_authorized':False})
    after=(tmp_path/'slot.json').stat()
    assert ref['bytes']==4096 and before.st_ino==after.st_ino
    assert s.read(tmp_path/'slot.json')=={'status':'HOLD','new_work_authorized':False}
    assert (tmp_path/'slot.json').read_bytes().endswith(b'\0')


@pytest.mark.parametrize('mode',['replacement','hardlink','too_large','unknown'])
def test_reserved_publication_refuses_scope_change(tmp_path,mode):
    p=publisher(tmp_path)
    if mode=='replacement':
        (tmp_path/'other').write_bytes(b'\0'*4096);os.replace(tmp_path/'other',tmp_path/'slot.json')
    if mode=='hardlink':os.link(tmp_path/'slot.json',tmp_path/'alias')
    with pytest.raises(ValueError):
        p('unknown' if mode=='unknown' else 'slot.json',{'payload':'X'*5000} if mode=='too_large' else {})


def contract(tmp_path,body='time.sleep(.1)'):
    entry=tmp_path/'entry.py';entry.write_text('import time,sys\n'+body+'\n')
    ref=s.identity(entry)
    return dict(kind='gefs_partial_supervisor_contract_v1',
        children=[dict(argv=[sys.executable,'-B',str(entry),str(i)],source=ref) for i in range(1,4)],
        child_wall_seconds=2,review_utc=(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat(),
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=4)).isoformat(),
        environment={'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1'})


def test_actual_three_direct_children_close_in_order(tmp_path):
    events=[];proofs=[]
    result=s.run(contract(tmp_path),admit=lambda *args:True,
        publish=lambda name,value:events.append((name,value)),
        verify_closed=lambda i,*args:proofs.append(i) or {'status':'PASS'},source_check=lambda:True)
    assert result['status']=='ALL_THREE_BATCHES_CLOSED' and proofs==[1,2,3]
    launches=[v['process'] for name,v in events if name.endswith('.launch.json')]
    assert len(launches)==3 and all(not s.live(v) for v in launches)
    assert len({v['pid'] for v in launches})==3


def test_failed_child_forbids_later_launches_and_private_diagnostics(tmp_path):
    events=[]
    result=s.run(contract(tmp_path,"time.sleep(.1);sys.stderr.write('PRIVATE_CANARY');sys.exit(2)"),
        admit=lambda *args:True,publish=lambda name,value:events.append((name,value)),
        verify_closed=lambda *args:pytest.fail('Failed child cannot be verified'),source_check=lambda:True)
    assert result['status']=='HOLD' and result['completed_batch_numbers']==[]
    assert sum(name.endswith('.launch.json') for name,_ in events)==1
    assert 'PRIVATE_CANARY' not in json.dumps(events)


def test_deadline_stops_owned_child(tmp_path):
    c=contract(tmp_path,'time.sleep(30)');c['child_wall_seconds']=.15
    events=[];started=time.monotonic()
    result=s.run(c,admit=lambda *args:True,publish=lambda name,value:events.append((name,value)),
        verify_closed=lambda *args:pytest.fail('Timed out child cannot be verified'),source_check=lambda:True)
    assert time.monotonic()-started<4 and result['status']=='HOLD'
    launch=next(value for name,value in events if name.endswith('.launch.json'))
    assert not s.live(launch['process'])


def test_admission_refusal_has_no_child(tmp_path):
    events=[]
    result=s.run(contract(tmp_path),admit=lambda *args:False,
        publish=lambda name,value:events.append((name,value)),
        verify_closed=lambda *args:pytest.fail('No closed child'),source_check=lambda:True,
        popen=lambda *args,**kw:pytest.fail('No spawn before admission'))
    assert result['status']=='HOLD' and [name for name,_ in events]==['parent.final.json']


def test_actual_term_then_kill_reaps_direct_child(tmp_path):
    entry=tmp_path/'ignore.py';entry.write_text('import signal,time\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\ntime.sleep(30)\n')
    argv=[sys.executable,'-B',str(entry)]
    p=subprocess.Popen(argv,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    try:
        witness=s.record(p,argv,s.identity(entry));time.sleep(.1)
        s.stop_child(p,witness,term_seconds=.05,kill_seconds=1)
        assert p.returncode==-signal.SIGKILL
    finally:
        if p.poll() is None:p.kill();p.wait()


def test_watch_natural_closed_parent_sends_no_signal(tmp_path,monkeypatch):
    for number in range(1,4):(tmp_path/('batch%02d.launch.json'%number)).write_bytes(b'\0'*1024)
    (tmp_path/'parent.final.json').write_bytes(b'\0'*1024)
    monkeypatch.setattr(s,'live',lambda _:False)
    monkeypatch.setattr(s.pinned,'_send_pinned',lambda *args:pytest.fail('No deadline signal'))
    output=[]
    result=s.watch(dict(kind='gefs_partial_watch_contract_v1',parent={},control_root=str(tmp_path),
        review_utc=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()),
        publish=lambda name,value:output.append((name,value)),source_check=lambda:True)
    assert result['status']=='CLOSED_OBSERVATION' and result['signal_events']==[]


def test_watch_source_refusal_retains_hold(tmp_path):
    # Initial admission refuses before an observer can claim to be active.
    with pytest.raises(ValueError):
        s.watch(dict(kind='gefs_partial_watch_contract_v1'),publish=lambda *args:None,source_check=lambda:False)


def test_final_receipt_does_not_close_still_live_parent(tmp_path,monkeypatch):
    for number in range(1,4):(tmp_path/('batch%02d.launch.json'%number)).write_bytes(b'\0'*1024)
    (tmp_path/'parent.final.json').write_bytes(s.canonical({'status':'HOLD'}))
    state={'live':True,'sleeps':0};output=[]
    monkeypatch.setattr(s,'live',lambda _:state['live'])
    monkeypatch.setattr(s.pinned,'_send_pinned',lambda *args:pytest.fail('No early signal'))
    def sleep(_):
        state.update(live=False,sleeps=state['sleeps']+1)
    result=s.watch(dict(kind='gefs_partial_watch_contract_v1',parent={},control_root=str(tmp_path),
        review_utc=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()),
        publish=lambda name,value:output.append((name,value)),source_check=lambda:True,sleep=sleep)
    assert state['sleeps']==1 and result['observations']==2


def test_watch_utc_forward_boundary_acts_before_fixed_monotonic_end(tmp_path,monkeypatch):
    for number in range(1,4):(tmp_path/('batch%02d.launch.json'%number)).write_bytes(b'\0'*1024)
    (tmp_path/'parent.final.json').write_bytes(b'\0'*1024)
    origin=datetime.now(timezone.utc);calls={'clock':0,'live':True,'signals':[]}
    def utc():
        calls['clock']+=1
        return origin if calls['clock']==1 else origin+timedelta(hours=2)
    monkeypatch.setattr(s,'live',lambda _:calls['live'])
    def send(target,number,check):
        check();calls['signals'].append(number);calls['live']=False
    monkeypatch.setattr(s.pinned,'_send_pinned',send)
    result=s.watch(dict(kind='gefs_partial_watch_contract_v1',parent={'pid':1,'start_ticks':1},
        control_root=str(tmp_path),review_utc=(origin+timedelta(hours=1)).isoformat()),
        publish=lambda *args:None,source_check=lambda:True,clock=lambda:100,sleep=lambda _:None,utc_clock=utc)
    assert calls['signals']==[signal.SIGTERM] and result['status']=='CLOSED_OBSERVATION'


def test_natural_exit_during_pinned_signal_does_not_report_false_failure(tmp_path,monkeypatch):
    for number in range(1,4):(tmp_path/('batch%02d.launch.json'%number)).write_bytes(b'\0'*1024)
    (tmp_path/'parent.final.json').write_bytes(b'\0'*1024)
    origin=datetime.now(timezone.utc);state={'live':True,'clock':0}
    def utc():
        state['clock']+=1
        return origin if state['clock']==1 else origin+timedelta(hours=2)
    monkeypatch.setattr(s,'live',lambda _:state['live'])
    def send(*args):
        state['live']=False;raise ProcessLookupError()
    monkeypatch.setattr(s.pinned,'_send_pinned',send)
    result=s.watch(dict(kind='gefs_partial_watch_contract_v1',parent={'pid':1,'start_ticks':1},
        control_root=str(tmp_path),review_utc=(origin+timedelta(hours=1)).isoformat()),
        publish=lambda *args:None,source_check=lambda:True,clock=lambda:100,sleep=lambda _:None,utc_clock=utc)
    assert result['status']=='CLOSED_OBSERVATION'
