import importlib.util
import json
from pathlib import Path
from datetime import datetime,timezone,timedelta
from types import SimpleNamespace
import sys
import pytest

PATH=Path(__file__).resolve().parents[2]/'scripts/run_overnight_input_preparation.py'
spec=importlib.util.spec_from_file_location('overnight_test_controller',PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_aware_rejects_naive():
    with pytest.raises(ValueError,match='Timezone'):m.aware('2026-12-11T20:00:00')

def test_aware_accepts_z_and_offset():
    assert m.aware('2026-12-11T20:00:00Z')==m.aware('2026-12-11T12:00:00-08:00')

def test_save_no_overwrite_and_atomic_replace(tmp_path):
    path=tmp_path/'status.json';m.save(path,{'old':1})
    with pytest.raises(FileExistsError):m.save(path,{'new':2})
    m.save(path,{'new':2},replace=True)
    assert m.read(path)=={'new':2} and not path.with_name('status.json.pending').exists()

def test_oversize_report_refused_before_write(tmp_path):
    with pytest.raises(ValueError,match='Bounded'):m.save(tmp_path/'s',{'a':'x'*100},maximum=20)
    assert not (tmp_path/'s').exists()

def test_bound_identity_change_and_symlink(tmp_path):
    path=tmp_path/'s';path.write_text('before');ref=m.identity(path);path.write_text('after')
    with pytest.raises(ValueError,match='changed'):m.checked(ref)
    alias=tmp_path/'alias';alias.symlink_to(path)
    with pytest.raises(ValueError,match='regular'):m.identity(alias)

@pytest.mark.parametrize('space,expected',[(0,0),(512*1024-1,0),(512*1024,0),(768*1024,1),(1024**2,2),(10*1024**2,8)])
def test_wave_has_fixed_closure_and_worst_case_parent_cost(space,expected):
    assert len(m.choose_wave(list(range(20)),set(),space))==expected

def test_wave_excludes_already_qualified_and_preserves_order():
    assert m.choose_wave(['a','b','c'],{'a'},2*1024**2,maximum=1)==['b']

def old_setup(tmp_path,monkeypatch):
    old=tmp_path/'old';old.mkdir();watch=old/'watch_r02';watch.mkdir()
    auth=tmp_path/'oldauth.json';auth.write_text('{}')
    monkeypatch.setattr(m,'OLD_META',old);monkeypatch.setattr(m,'OLD_AUTH',auth)
    base={'watch_root':str(watch),'watcher':{'path':'frozenwatcher'},'_launch':{'pid':123},
          'wait_until_utc':'2026-12-11T03:46:06Z'}
    (watch/'status.json').write_text('{"phase":"waiting"}')
    return old,watch,base

def test_active_old_waiter_never_replaced(tmp_path,monkeypatch):
    _,_,base=old_setup(tmp_path,monkeypatch);monkeypatch.setattr(m,'alive',lambda *a:True)
    assert m.old_metadata_outcome(base,time_now=m.FINAL)['status']=='WAITING_OLD_WAITER'

def test_old_waiter_deadline_not_extended(tmp_path,monkeypatch):
    _,_,base=old_setup(tmp_path,monkeypatch);monkeypatch.setattr(m,'alive',lambda *a:False)
    assert m.old_metadata_outcome(base,time_now=m.aware(base['wait_until_utc']))['status']=='WAITING_OLD_DEADLINE'

@pytest.mark.parametrize('prior',['run=pilot_r01','authorization'])
def test_any_prior_acquisition_requires_scoped_review(tmp_path,monkeypatch,prior):
    old,watch,base=old_setup(tmp_path,monkeypatch);monkeypatch.setattr(m,'alive',lambda *a:False)
    if prior=='authorization':(watch/'pilot_authorization.json').write_text('{}')
    else:(old/prior).mkdir()
    assert m.old_metadata_outcome(base,time_now=m.FINAL)['status'].startswith('HOLD_PRIOR')

def test_zero_acquisition_closure_binds_observed_evidence(tmp_path,monkeypatch):
    _,watch,base=old_setup(tmp_path,monkeypatch);monkeypatch.setattr(m,'alive',lambda *a:False)
    result=m.old_metadata_outcome(base,time_now=m.FINAL)
    assert result['status']=='CLOSED_ZERO_ACQUISITION'
    assert result['outcome']['status.json']==m.identity(watch/'status.json')
    assert result['new_deadline_does_not_rewrite_old'] is True

def test_metadata_authority_closes_both_ledger_prefixes_and_adds_counted_root(tmp_path):
    fields=('plan','source_binding','python_executable','selector_source','resource_auditor','resource_manifest',
            'consumer_authorization','inventory_root','limits','partial_index_support')
    base={key:{} for key in fields};base['controller']={'path':'oldworker'}
    base.update(additional_preparation_roots=['one','two'],historical_ledger_ancestry=[
        {'identity':{'path':'future','bytes':1},'prefix':True},
        {'identity':{'path':'older','bytes':2},'prefix':True},
        {'identity':{'path':'closed','bytes':3},'prefix':False}])
    auth=m.metadata_authority(base,SimpleNamespace(FLAGS={'model_fits_started':0}),tmp_path,{'path':'terminal'},
        {'path':'future','bytes':10},{'ledger':{'path':'older','bytes':20}},phase='pilot',keys=['key'],prior=[],seconds=120,attempts=2)
    assert all(not row['prefix'] for row in auth['historical_ledger_ancestry'])
    assert [row['identity']['bytes'] for row in auth['historical_ledger_ancestry']]==[10,20,3]
    assert str(tmp_path) in auth['additional_preparation_roots']
    assert auth['maximum_new_attempts']==2 and auth['source']==base['controller']

def test_only_own_new_child_is_invoked_and_log_is_small(tmp_path):
    outcome=m.invoke([sys.executable,'-c','print("fixture")'],tmp_path/'child.log',seconds=5)
    assert outcome['returncode']==0 and (tmp_path/'child.log').read_text().strip()=='fixture'

def test_own_new_child_timeout_is_finite(tmp_path):
    with pytest.raises(ValueError,match='deadline'):
        m.invoke([sys.executable,'-c','import time;time.sleep(20)'],tmp_path/'child.log',seconds=.05)

def test_oversized_child_output_is_not_silently_accepted(tmp_path):
    with pytest.raises(ValueError,match='log limit'):
        m.invoke([sys.executable,'-c','print("x"*5000)'],tmp_path/'child.log',seconds=5)
    assert (tmp_path/'child.log').stat().st_size<=4096

def test_flags_no_fits_no_existing_process_control():
    assert m.FLAGS['model_fits_started']==m.FLAGS['existing_processes_signalled']==0
    assert m.FLAGS['source_adopted'] is m.FLAGS['existing_controllers_changed'] is False

def test_packet_guard_forces_fresh_deep_proof(monkeypatch):
    calls=[]
    helper=SimpleNamespace(resource_snapshot=lambda root,**kw:calls.append(kw) or {},
                           admit_follow_on=lambda *a:{'allowed':True})
    monkeypatch.setattr(m,'resource_module',lambda a:helper)
    monkeypatch.setattr(m,'now',lambda:m.FINAL-timedelta(days=1))
    m.packet_guard({'until_utc':m.FINAL.isoformat(),'dependencies':[]},10)
    assert calls==[{'force_deep':True}]

def test_packet_guard_rejects_expiry_before_resource_or_network(monkeypatch):
    monkeypatch.setattr(m,'now',lambda:m.FINAL)
    monkeypatch.setattr(m,'resource_module',lambda a:pytest.fail('expired guard must not progress'))
    with pytest.raises(ValueError,match='expired'):m.packet_guard({'until_utc':m.FINAL.isoformat()})

def test_emergency_report_reuses_reserved_capacity(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path)
    (tmp_path/'emergency.output.reserve').write_bytes(b'\0'*16384)
    result=m.emergency_hold('resource limit')
    assert Path(result['path']).stat().st_size<4096
    assert (tmp_path/'emergency.output.reserve').stat().st_size==0
    assert m.read(result['path'])['status']=='HOLD'

def test_expired_supervision_closes_waiting_tasks_without_invocation(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path);moments=iter([m.FINAL-timedelta(seconds=1),m.FINAL])
    monkeypatch.setattr(m,'now',lambda:next(moments,m.FINAL))
    helper=SimpleNamespace(resource_snapshot=lambda root:{},admit_report=lambda *a:{'allowed':True},
                           admit_follow_on=lambda *a:{'allowed':False,'reasons':['capacity']})
    monkeypatch.setattr(m,'resource_module',lambda a:helper)
    monkeypatch.setattr(m,'invoke',lambda *a,**kw:pytest.fail('no child may start'))
    result=m.supervise({'until_utc':m.FINAL.isoformat(),'review_utc':m.REVIEW.isoformat()})
    report=m.read(result['path'])
    assert report['status']=='FINISHED_WITH_DEPENDENCY_HOLDS'
    assert all(x['status'].startswith('HOLD') for x in report['tasks'].values())

def test_child_exit_without_scientific_receipt_is_held(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path)
    assert m.packet_outcome('usgs',{'returncode':0})['status']=='HOLD_MISSING_PACKET_RECEIPT'

def test_child_exit_does_not_promote_scientific_hold(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path);out=tmp_path/'usgs_month_r01';out.mkdir()
    m.save(out/'receipt.json',dict(status='HOLD',source_adopted=False,model_fits_started=0))
    assert m.packet_outcome('usgs',{'returncode':0})['status']=='HOLD_PACKET_RESULT'

def test_completed_diagnostic_does_not_establish_source_acceptance(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path);out=tmp_path/'usgs_month_r01';out.mkdir()
    m.save(out/'receipt.json',dict(status='DIAGNOSTIC_MONTH_CAPTURED',source_adopted=False,
            model_fits_started=0,full_month_numerically_complete=False))
    outcome=m.packet_outcome('usgs',{'returncode':0})
    assert outcome['status']=='COMPLETED_SCOPED_PREPARATION'
    assert outcome['source_acceptance'] is False and outcome['diagnostic_full_month_complete'] is False

def test_metadata_pilot_requires_fresh_admission_before_creating_output(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path);monkeypatch.setattr(m,'now',lambda:m.REVIEW-timedelta(hours=1))
    calls=[]
    def refuse(a,incoming):calls.append(incoming);raise ValueError('fixture admission refusal')
    monkeypatch.setattr(m,'packet_guard',refuse)
    with pytest.raises(ValueError,match='admission refusal'):m.run_metadata({}, {},None)
    assert calls==[1024**2] and not (tmp_path/'metadata_handoff_r01').exists()

def test_metadata_start_rechecks_review_bound(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'now',lambda:m.REVIEW)
    monkeypatch.setattr(m,'packet_guard',lambda *a:pytest.fail('review-bound launch forbidden'))
    with pytest.raises(ValueError,match='review bound'):m.run_metadata({}, {},None)

@pytest.mark.parametrize('code,phase,error,present,expected',[
    (0,'phase_complete',None,True,'BOUNDED_METADATA_SAMPLE_FINISHED'),
    (0,'fatal',{'message':'held'},True,'HOLD_INVENTORY_CHILD'),
    (0,'phase_complete',None,False,'HOLD_INVENTORY_CHILD'),
    (2,'phase_complete',None,True,'HOLD_INVENTORY_CHILD')])
def test_metadata_inventory_requires_actual_successful_receipt(tmp_path,monkeypatch,code,phase,error,present,expected):
    monkeypatch.setattr(m,'ROOT',tmp_path);old=tmp_path/'original_inventory';old.mkdir();monkeypatch.setattr(m,'OLD_META',old)
    monkeypatch.setattr(m,'now',lambda:m.REVIEW-timedelta(hours=1));monkeypatch.setattr(m,'packet_guard',lambda *a:None)
    plan=tmp_path/'plan.json';m.save(plan,{'tasks':[{'task':{'source_key':key}} for key in ('a','b')]})
    fields=('source_binding','python_executable','selector_source','resource_auditor','resource_manifest',
            'consumer_authorization','inventory_root','limits','partial_index_support')
    base={key:{} for key in fields};base.update(plan=m.identity(plan),pilot_task_keys=['a'],
        historical_ledger_ancestry=[],additional_preparation_roots=[],controller={'path':'fixture_worker'})
    assessment={'kind':'fixture_actual_assessment'}
    worker=SimpleNamespace(FLAGS={},identity=m.identity,assess_pilot=lambda *a:assessment)
    ready=dict(base=base,worker=worker,older={'ledger':{'path':'older'}},terminal={'path':'terminal'},
               settled={'path':'future'},outcome={'status':'CLOSED_ZERO_ACQUISITION'})
    helper=SimpleNamespace(resource_snapshot=lambda *a:{},admit_follow_on=lambda *a:{'allowed':True,'minimum_headroom_bytes':2*1024**2})
    def invoke(command,log,**kw):
        auth=m.read(command[-1]);output=Path(auth['output_root']);output.mkdir()
        if auth['phase']=='pilot':
            m.save(output/'receipt.json',{'parent_results':{'a':{}},'new_attempts':2,'ledger':{'path':'pilot_ledger'}})
            m.save(output/'pilot_assessment.json',assessment);return {'returncode':0}
        if present:m.save(output/'receipt.json',{'parent_results':{'b':{}},'new_attempts':2,'status':phase,'error':error})
        return {'returncode':code}
    monkeypatch.setattr(m,'invoke',invoke)
    result=m.run_metadata({'metadata_maximum_parents':9},ready,helper)
    assert m.read(result['path'])['status']==expected
