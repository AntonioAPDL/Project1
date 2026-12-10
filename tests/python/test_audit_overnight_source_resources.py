"""Shared-cap, closure and process-identity regressions without egress or writes."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

PATH=Path(__file__).resolve().parents[2]/'scripts/audit_overnight_source_resources.py'
spec=importlib.util.spec_from_file_location('overnight_resources',PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def progress():return dict(total_origins=51,completed_origins=26,complete_origin_dates=[f'origin{i}' for i in range(26)],held_origins={'held':'exhausted'})
def state(closed=False):return dict(closed_and_settled=closed,processes_stopped_verified=closed)
def snapshot(closed=True):
    return dict(resources=dict(candidate=dict(logical_bytes=1500*m.MIB),ancillary=dict(logical_bytes=50*m.MIB),
        summaries=dict(logical_bytes=m.MIB),free_bytes=m.CAPS['free']+4*m.GIB),
        growth=m.forecast_existing_growth(progress(),state(closed),446173),terminal_reservation_bytes=0,errors=[],glofas=dict(closed_and_stopped_verified=True,reservation_bytes=0))


def test_registered_pending_count_includes_held_until_verified_closure():
    r=m.forecast_existing_growth(progress(),state(),446173)
    assert r['remaining_registered_origins_including_held']==25
    assert r['reservation_bytes']==25*m.MIB and r['empirical_plan_only_estimate_bytes']==25*446173
    assert not r['candidate_native_growth_bound_known'] and r['candidate_native_growth_upper_bound_bytes'] is None
    assert r['empirical_estimate_is_not_the_reservation'] and not r['existing_producer_enforcement']


def test_progress_finished_or_zero_pending_cannot_release_live_writer_reservation():
    p=progress();p.update(phase='complete',status='complete',completed_origins=51,complete_origin_dates=[str(i) for i in range(51)],held_origins={})
    r=m.forecast_existing_growth(p,state(),446173)
    assert r['reservation_bytes']==m.MIB and not r['future_writer_closed_and_settled']
    assert m.forecast_existing_growth(p,dict(closed_and_settled=True,processes_stopped_verified=False))['reservation_bytes']==m.MIB
    assert m.forecast_existing_growth(p,state(True))['reservation_bytes']==0


@pytest.mark.parametrize('change',['duplicate','badcount','overlap','scope'])
def test_bad_growth_evidence_refused(change):
    p=progress()
    if change=='duplicate':p['complete_origin_dates'][1]=p['complete_origin_dates'][0]
    if change=='badcount':p['completed_origins']+=1
    if change=='overlap':p['held_origins'][p['complete_origin_dates'][0]]='bad'
    if change=='scope':p['total_origins']=50
    with pytest.raises(ValueError):m.forecast_existing_growth(p,state())


def test_active_future_blocks_new_http_even_if_actual_storage_is_small():
    s=snapshot(False);s['resources']['ancillary']['logical_bytes']=m.MIB
    r=m.admit_follow_on(s,0)
    assert not r['allowed'] and 'HOLD_FUTURE_OWNER_UNCLOSED_NATIVE_GROWTH_UNKNOWN' in r['reasons']
    assert r['minimum_headroom_bytes']==0 and not r['process_control']


def test_forecast_accounts_for_existing_future_and_terminal_before_new_packet():
    s=snapshot(False);s['terminal_reservation_bytes']=16*m.MIB
    r=m.admit_follow_on(s,128*1024)
    assert r['projected_bytes']['ancillary']==(50+25+16)*m.MIB+128*1024
    assert 'HOLD_PROJECTED_ANCILLARY' in r['reasons']
    assert s['resources']['ancillary']['logical_bytes']==50*m.MIB


def test_observed_15MiB_residual_is_not_a24MiB_metadata_allowance():
    s=snapshot();s['resources']['ancillary']['logical_bytes']=51_299_732
    assert m.admit_follow_on(s,128*1024)['allowed']
    assert not m.admit_follow_on(s,24*m.MIB)['allowed']
    s['terminal_reservation_bytes']=16*m.MIB
    assert not m.admit_follow_on(s,0)['allowed']


@pytest.mark.parametrize('key',['candidate','ancillary','summaries','free'])
def test_each_hard_limit_independently_prevents_admission(key):
    s=snapshot()
    if key=='free':s['resources']['free_bytes']=m.CAPS['free']-1
    else:s['resources'][key]['logical_bytes']=m.CAPS[key]+1
    r=m.admit_follow_on(s,0)
    assert not r['allowed'] and r['minimum_headroom_bytes']==0


def test_admission_headroom_uses_smallest_class_and_never_borrows_summary_space():
    s=snapshot();s['resources']['ancillary']['logical_bytes']=m.CAPS['ancillary']-4096
    r=m.admit_follow_on(s,1024)
    assert r['allowed'] and r['minimum_headroom_bytes']==3072
    assert r['summary_headroom_bytes']==15*m.MIB and r['incoming_classification'].startswith('candidate_and_ancillary')
    assert m.admit_follow_on(s,4096)['allowed']
    assert not m.admit_follow_on(s,4097)['allowed']
    s['resources']['ancillary']['logical_bytes']=m.MIB;s['resources']['free_bytes']=m.CAPS['free']+4096
    assert m.admit_follow_on(s,1024)['minimum_headroom_bytes']==3072


def test_declared_negative_or_boolean_incoming_and_reservations_refused():
    for value in (-1,True,1.5):
        with pytest.raises(ValueError):m.admit_follow_on(snapshot(),value)
    s=snapshot();s['growth']['reservation_bytes']=-1
    with pytest.raises(ValueError):m.admit_follow_on(s,0)


def test_small_report_is_local_only_and_still_obeys_actual_hard_caps():
    s=snapshot(False);s['terminal_reservation_bytes']=16*m.MIB
    assert not m.admit_follow_on(s,0)['allowed']
    r=m.admit_report(s,16384)
    assert r['allowed'] and not r['follow_on_HTTP_authorized'] and r['network_requests']==0
    with pytest.raises(ValueError):m.admit_report(s,16385)
    s['resources']['ancillary']['logical_bytes']=m.CAPS['ancillary']-1
    assert not m.admit_report(s,2)['allowed']


def test_profiles_add_both_common_roots_and_extra_without_exclusion_or_mutation(tmp_path):
    common=tmp_path/'common';extra=tmp_path/'extra'
    auth=dict(additional_retention_roots=[str(common)],additional_ancillary_roots=[str(common)])
    old=deepcopy(auth);p=m.resource_profile(auth,extra,common)
    needed={str(common),str(common.parent/'common_input_qualification_20261209_r01'),str(extra)}
    assert set(p['additional_retention_roots'])==needed==set(p['additional_ancillary_roots']) and auth==old


def test_usage_deduplicates_nested_roots_and_counts_every_new_byte(tmp_path):
    root=tmp_path/'root';(root/'nested').mkdir(parents=True)
    (root/'a').write_bytes(b'a'*100);(root/'nested/b').write_bytes(b'b'*17)
    result=m.measure_usage([root,root/'nested',root,root/'a'])
    assert result['logical_bytes']==117 and result['files']==2
    (root/'link').symlink_to(root/'a')
    with pytest.raises(ValueError,match='Symlink'):m.measure_usage([root])


def proc(tmp_path,pid=9,command=('python','known.py'),state='S',rss='12',hwm='14'):
    p=tmp_path/str(pid);p.mkdir();(p/'stat').write_text(f'{pid} (python worker) {state} 0')
    (p/'cmdline').write_bytes(b'\0'.join(v.encode() for v in command)+b'\0')
    (p/'status').write_text(f'Name:\tpython\nVmRSS:\t{rss} kB\nVmHWM:\t{hwm} kB\n')
    return p


def test_process_identity_is_exact_and_rss_is_bounded_without_disclosing_foreign_args(tmp_path):
    proc(tmp_path)
    r=m.process_observation(9,['python','known.py'],tmp_path)
    assert r['alive'] is True and r['rss_bytes']==12*1024 and r['peak_rss_bytes']==14*1024
    r=m.process_observation(9,['python','known.py','extra'],tmp_path)
    assert r['alive'] is False and r['identity']=='PID_REUSED' and 'known.py' not in json.dumps(r)
    assert m.process_observation(99,['python'],tmp_path)['identity']=='ABSENT'


def test_zombie_cannot_write_and_unreadable_or_truncated_identity_is_unknown(tmp_path):
    p=proc(tmp_path,state='Z');assert m.process_observation(9,['python','known.py'],tmp_path)['alive'] is False
    (p/'status').write_text('VmRSS: -1 bytes\n')
    assert m.process_observation(9,['python','known.py'],tmp_path)['alive'] is None
    (p/'cmdline').write_bytes(b'x'*16385)
    assert m.process_observation(9,['python','known.py'],tmp_path)['identity']=='UNKNOWN'


def closure_fixture(tmp_path,monkeypatch,live=False,settled=True,lock_free=True):
    runtime=tmp_path/'future';window=runtime/'windows/w';(window/'monitor').mkdir(parents=True)
    launch_path=tmp_path/'launch.json';monitor_auth=tmp_path/'monitor_auth.json';manifest=tmp_path/'manifest.json';consumer=tmp_path/'consumer.json'
    for p in (manifest,consumer):p.write_text('{}')
    auth=dict(runtime=str(runtime),active_window_id='w',manifest=m.identity(manifest),consumer_authorization=m.identity(consumer),
        frozen_monitor=dict(path='known_monitor.py'),collector=dict(path='known_child.py'),active_window_authorization=dict(path='window_auth'))
    ma=dict(monitor=auth['frozen_monitor'],entry=auth['collector'],window_authorization=auth['active_window_authorization'],python_executable='python')
    monitor_auth.write_text(json.dumps(ma));launch=dict(manifest=auth['manifest'],consumer_authorization=auth['consumer_authorization'],
        authorization=m.identity(monitor_auth),monitor_pid=5,command=['python','known_monitor.py'])
    launch_path.write_text(json.dumps(launch));monkeypatch.setattr(m,'LAUNCH',launch_path);monkeypatch.setattr(m,'LAUNCH_SHA',m.identity(launch_path)['sha256'])
    (window/'monitor/status.json').write_text(json.dumps(dict(monitor_pid=5,child_pid=6)))
    receipt=dict(status='complete',pending_requests=0,active_reservations=0,counters=dict(n=1))
    (window/'receipt.json').write_text(json.dumps(receipt));(runtime/'requests.jsonl').write_text('{"event":"settled"}\n')
    calls=[]
    def process(pid,command):return dict(pid=pid,alive=live,identity='MATCH')
    def check(*args):
        calls.append('receipts')
        if not settled:raise ValueError('fixture unbound ledger')
        return {}
    def owner(*args):
        calls.append('locks')
        if not lock_free:raise ValueError('fixture still-owned lock')
    monkeypatch.setattr(m,'process_observation',process)
    auditor=SimpleNamespace(SETTLED={'complete'},terminal_receipts=check,probe_owner=owner)
    return auth,auditor,calls


def test_zero_growth_requires_both_stopped_owners_bound_receipts_and_free_locks(tmp_path,monkeypatch):
    a,o,c=closure_fixture(tmp_path,monkeypatch)
    r=m.verified_future_state(a,{},o)
    assert r['closed_and_settled'] and r['processes_stopped_verified'] and c==['receipts','locks']
    assert len(r['closure_evidence'])==2


@pytest.mark.parametrize('problem',['live','receipt','lock'])
def test_failed_closed_writer_proof_keeps_growth_reserved(tmp_path,monkeypatch,problem):
    a,o,c=closure_fixture(tmp_path,monkeypatch,live=problem=='live',settled=problem!='receipt',lock_free=problem!='lock')
    r=m.verified_future_state(a,{},o)
    assert not r['closed_and_settled']
    assert m.forecast_existing_growth(progress(),r)['reservation_bytes']==25*m.MIB
    if problem=='live':assert c==[]


def test_bounded_local_json_refuses_large_or_symlinked_input(tmp_path):
    p=tmp_path/'status';p.write_text('{"x":1}')
    value,ref=m.read_json_status(p,100)
    assert value=={'x':1} and ref['bytes']==7
    with pytest.raises(ValueError):m.read_json_status(p,3)
    q=tmp_path/'link';q.symlink_to(p)
    with pytest.raises(ValueError):m.read_json_status(q)


def test_stable_closed_ledger_is_cached_but_owners_and_locks_rechecked(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'_CLOSURE_CACHE',None);a,o,c=closure_fixture(tmp_path,monkeypatch)
    first=m.verified_future_state(a,{},o);second=m.verified_future_state(a,{},o)
    assert first['closed_and_settled'] and second['closure_verified_from_cache']
    assert c==['receipts','locks','locks']
    third=m.verified_future_state(a,{},o,force_deep=True)
    assert not third['closure_verified_from_cache'] and c[-2:]==['receipts','locks']
    ledger=Path(a['runtime'])/'requests.jsonl';ledger.write_text(ledger.read_text()+'changed\n')
    fourth=m.verified_future_state(a,{},o)
    assert not fourth['closure_verified_from_cache'] and c[-2:]==['receipts','locks']


def test_cached_closure_cannot_survive_reappearing_process_or_owned_lock(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'_CLOSURE_CACHE',None);a,o,c=closure_fixture(tmp_path,monkeypatch)
    assert m.verified_future_state(a,{},o)['closed_and_settled']
    monkeypatch.setattr(m,'process_observation',lambda pid,command:dict(pid=pid,alive=True,identity='MATCH'))
    assert not m.verified_future_state(a,{},o)['closed_and_settled']


def test_verified_json_cache_invalidates_on_changed_stamp_or_forced_hash(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'_DOCUMENT_CACHE',{});p=tmp_path/'json';p.write_text('{"x":1}')
    ref=m.identity(p);assert m.verified_json(ref)=={'x':1}
    original=m.bounded_bytes;calls=[]
    monkeypatch.setattr(m,'bounded_bytes',lambda path,maximum:(calls.append(path),original(path,maximum))[1])
    assert m.verified_json(ref)=={'x':1} and not calls
    assert m.verified_json(ref,force_deep=True)=={'x':1} and len(calls)==1
    p.write_text('{"x":2}')
    with pytest.raises(ValueError,match='changed'):m.verified_json(ref)


def glofas(**changes):
    args=dict(retained_bytes=90*1024,sources_verified=True,process_stopped=True,lock_free=True,
        queue_state='HOLD_DEADLINE',native_started=False,native_marker=False,native_receipt_verified=False,child_settled=False,expired=True)
    args.update(changes);return m.glofas_reservation_state(**args)


def test_pending_or_live_glofas_reserves_remaining_envelope_and_has_priority():
    r=glofas(process_stopped=False,queue_state='WAITING_CAPACITY',expired=False)
    assert not r['closed_and_stopped_verified'] and r['reservation_bytes']==38*1024
    s=snapshot();s['glofas']=r;d=m.admit_follow_on(s,0)
    assert not d['allowed'] and 'HOLD_GLOFAS_CAPTURE_PENDING_OR_ACTIVE' in d['reasons']
    assert d['glofas_reservation_bytes']==38*1024


@pytest.mark.parametrize('failure',[dict(sources_verified=False),dict(process_stopped=False),dict(lock_free=False),
    dict(queue_state='WAITING_CAPACITY',expired=False),dict(native_started=True,native_marker=True),dict(retained_bytes=129*1024)])
def test_glofas_reservation_cannot_release_from_only_absent_activity_claim(failure):
    assert not glofas(**failure)['closed_and_stopped_verified']


def test_failed_closed_glofas_releases_unused_space_without_scientific_acceptance():
    assert glofas()['closed_and_stopped_verified']
    r=glofas(queue_state='HOLD_NATIVE',native_started=True,native_marker=True,child_settled=True)
    assert r['closed_and_stopped_verified'] and r['reservation_bytes']==0 and not r['scientific_source_acceptance']
    assert glofas(queue_state='NATIVE_STARTING',native_started=True,native_marker=True,native_receipt_verified=True)['closed_and_stopped_verified']


def test_cached_closure_refuses_new_accounting_owner(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'_CLOSURE_CACHE',None);a,o,c=closure_fixture(tmp_path,monkeypatch)
    assert m.verified_future_state(a,{},o)['closed_and_settled']
    def busy(*args):raise ValueError('fixture new accounting owner')
    o.probe_owner=busy
    assert not m.verified_future_state(a,{},o)['closed_and_settled']


def test_actual_glofas_state_reader_requires_bound_closed_source_and_status(tmp_path,monkeypatch):
    g=tmp_path/'glo';g.mkdir();(tmp_path/'packet.lock').touch()
    source=g/'queue.py';source.write_text('# fixture source\n');worker=g/'worker.py';worker.write_text('# fixture worker\n')
    qa=g/'queue_authorization.json';qa.write_text(json.dumps(dict(queue_source=m.identity(source),native_worker=m.identity(worker),
        maximum_retained_bytes=128*1024,until_utc='2026-12-11T20:00:00Z')))
    launch=g/'queue_launch.r01.json';launch.write_text(json.dumps(dict(source=m.identity(source),native_worker=m.identity(worker),authorization=m.identity(qa),pid=77)))
    status=g/'queue.status.json';status.write_text(json.dumps(dict(authorization_sha256=m.identity(qa)['sha256'],
        until_utc='2026-12-11T20:00:00Z',status='HOLD_DEADLINE',native_started=False)))
    monkeypatch.setattr(m,'GLOFAS',g);monkeypatch.setattr(m,'GLOFAS_LAUNCH_SHA',m.identity(launch)['sha256'])
    monkeypatch.setattr(m,'process_observation',lambda *args:dict(pid=77,alive=False,identity='ABSENT'))
    result=m.glofas_execution_state()
    assert result['closed_and_stopped_verified'] and result['reservation_bytes']==0
    assert not result['scientific_source_acceptance']
    source.write_text('# source changed\n')
    held=m.glofas_execution_state()
    assert not held['closed_and_stopped_verified'] and held['reservation_bytes']>0


def test_measurement_occurs_after_closure_reservations_are_determined(tmp_path,monkeypatch):
    extra=tmp_path/'extra';common=tmp_path/'common';common.mkdir();future=tmp_path/'future';future.mkdir()
    (future/'progress.json').write_text(json.dumps(progress()))
    auth=dict(runtime=str(future),manifest={'path':'manifest'},consumer_authorization={'path':'consumer'},collector={'path':'code'},frozen_monitor={'path':'monitor'})
    ap=common/'auth';ap.write_text(json.dumps(auth));code=common/'code';code.write_text('bound')
    monkeypatch.setattr(m,'AUTH',ap);monkeypatch.setattr(m,'AUTH_SHA',m.identity(ap)['sha256']);monkeypatch.setattr(m,'EXTRA_ROOT',extra)
    monkeypatch.setattr(m,'AUDITOR',code);monkeypatch.setattr(m,'HELPER',code)
    order=[]
    monkeypatch.setattr(m,'frozen_modules',lambda:(None,SimpleNamespace(remaining_terminal_reservation=lambda:(order.append('terminal'),0)[1])))
    monkeypatch.setattr(m,'verified_json',lambda *args,**kw:{})
    monkeypatch.setattr(m,'checked',lambda *args:code)
    monkeypatch.setattr(m,'resource_profile',lambda *args:{})
    monkeypatch.setattr(m,'verified_future_state',lambda *args,**kw:(order.append('future'),state(True))[1])
    monkeypatch.setattr(m,'glofas_execution_state',lambda:(order.append('glofas'),dict(closed_and_stopped_verified=True,reservation_bytes=0))[1])
    monkeypatch.setattr(m,'measured_resources',lambda *args:(order.append('measure'),snapshot()['resources'])[1])
    r=m.resource_snapshot(extra)
    assert order==['future','terminal','glofas','measure'] and r['terminal_reservation_bytes']==0


def test_old_fullmember_obligation_stays_reserved_after_index_or_future_closure():
    assert m.FREE_COMPONENTS['older_fullmember_forecast_obligation_bytes']==40*m.GIB
    assert sum(m.FREE_COMPONENTS.values())==m.CAPS['free']
    s=snapshot(True);s['resources']['free_bytes']=m.CAPS['free']-1
    assert not m.admit_follow_on(s,0)['allowed']
