"""Existing artifact reconciliation only; fixtures never run R or network."""
import copy
from datetime import timedelta
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/reconcile_current_weather_readback.py'
spec=importlib.util.spec_from_file_location('existing_reader_reconciliation',SOURCE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return path


@pytest.fixture
def f(tmp_path,monkeypatch):
    h=m.original();monkeypatch.setattr(m,'original',lambda:h)
    oldout=tmp_path/'original';converted=oldout/'converted';converted.mkdir(parents=True)
    code={}
    for name in ['R/calibration/shared_inputs_v2.R']+[f'other/{i}.py'for i in range(26)]:
        path=tmp_path/'repo'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('# bound source\n');code[name]=h.identity(path)
    monkeypatch.setattr(h,'code_closure',lambda repo:code)
    def ref(name,value):return h.identity(put(tmp_path/name,value))
    ancestry={k:ref(k+'.json',{'bound':k})for k in m.ANCESTRY}
    oldvalidation=dict(ancestry)
    retained={'completion':ancestry['completion'],'manifest':ancestry['manifest'],
        'producer_qualification':ref('qualification.json',{}),'r_environment':ref('r_environment.json',dict(R_version='test R',packages=dict(digest='x',jsonlite='y'))),
        'weather_summary':ref('retained.rds',{'typed':'fixture'}),'fixed_point':ref('fixed.json',{'fixed':True}),
        'validation_receipt':ref('retained_validation.json',oldvalidation)}
    rscript=ref('Rscript',{'binary':'fixture only'})
    old=dict(kind='current_weather_reader_diagnostic_v1',origin='2021-01-23',repository=str(tmp_path/'repo'),output=str(oldout),executor=h.identity(m.ORIGINAL),code=code,retained=retained,rscript=rscript)
    oldplan=put(tmp_path/'original.plan.json',old)
    oldauth=ref('original.auth.json',dict(executor=old['executor'],plan=h.identity(oldplan)))
    put(oldout/'receipt.json',dict(kind='current_weather_reader_diagnostic_v1',status='HOLD',plan=h.identity(oldplan),authorization=oldauth,
        reason=dict(message='Actual current-reader R child failed; retain bounded evidence')))
    (oldout/'r.stderr.log').write_text('Error: Producer ancestry changed completion\nExecution halted\n')
    generated={k:h.identity(put(converted/name,value))for k,name,value in [('weather_summary','weather_summary.rds',{'typed':'fixture'}),('fixed_point','fixed_point.json',{'fixed':True}),('lineage','lineage.json',{'lineage':'fixture'})]}
    current=dict(ancestry,**generated,validator=code['R/calibration/shared_inputs_v2.R'],status='prepared_unqualified',daily_rows=28,native_field_references=448,
        native_decoding_repeated=False,conditional_bounds_are_forecast_uncertainty=False,history_or_response_columns_read=False,
        network_requests=0,model_fits_started=0,source_adopted=False,source_editions_qualified=False,historical_availability_qualified=False,fitting_authorized=False)
    put(converted/'validation_receipt.json',current)
    output=tmp_path/'newreadback';plan=m.make_plan(oldplan,output);pp=put(tmp_path/'readback.plan.json',plan)
    bridge=ref('bridge.py',{})
    auth=dict(kind=m.AUTH_KIND,root_review_approved=True,plan=h.identity(pp),executor=plan['executor'],maximum_retained_bytes=m.CAP,maximum_r_children=1,
        network_requests=0,model_fits_started=0,expires_utc=m.FINAL.isoformat(),bridge_source=bridge,bridge_certificate={},supervisor_handoff={},terminal_completion={})
    ap=put(tmp_path/'readback.auth.json',auth)
    monkeypatch.setattr(m,'load',lambda *args:SimpleNamespace(validate_certificate=lambda ref:None,validate_supervisor_handoff=lambda ref:None))
    monkeypatch.setattr(h,'terminal_pass',lambda *args:{})
    clock=[m.FINAL-timedelta(hours=1)];monkeypatch.setattr(h,'stamp',lambda value=None:clock[0]if value is None else m.FINAL)
    guards=[]
    def guard(incoming=0):guards.append(incoming)
    return SimpleNamespace(h=h,plan=plan,pp=pp,ap=ap,output=output,guards=guards,guard=guard,auth=auth,current=current,clock=clock,oldout=oldout)


def value(f):
    return dict(kind='current_weather_existing_rds_readback_v1',status='PASS_EXISTING_RDS_READBACK_ONLY',origin='2021-01-23',
        daily_rows=28,daily_columns=17,physical_mean_values=56,conditional_numerical_bound_values=56,native_field_rows=448,
        network_requests=0,model_fits_started=0,**{k:False for k in m.FALSE_FLAGS},
        **{k:True for k in ('exact_typed_object_equal','exact_daily_columns_equal','exact_native_provenance_equal','exact_fixed_point_equal','producer_ancestry_equal','current_reader_revalidated')},
        current_validator=f.plan['code']['R/calibration/shared_inputs_v2.R'],conversion_receipt=f.plan['generated']['validation_receipt'],
        actual_r_environment=dict(R_version='test R',packages=dict(digest='x',jsonlite='y')),diagnosis=dict(exact_named_reference_equal=True))


def test_exact_named_reference_accepts_only_order_and_integral_storage_type():
    a=dict(path='/tmp/a',bytes=12,sha256='a'*64);b=dict(sha256='a'*64,bytes=12.0,path='/tmp/a')
    assert m.reference_equal(a,b)


@pytest.mark.parametrize('bad',[True,12.5,-1,float('inf'),float('nan'),2**53])
def test_invalid_byte_identity_rejected(bad):
    a=dict(path='/tmp/a',bytes=12,sha256='a'*64);b=dict(a,bytes=bad)
    with pytest.raises(ValueError):m.reference_equal(a,b)


@pytest.mark.parametrize('field,value',[('path','/tmp/b'),('bytes',13),('sha256','b'*64)])
def test_changed_identity_field_never_ignored(field,value):
    a=dict(path='/tmp/a',bytes=12,sha256='a'*64)
    with pytest.raises(ValueError):m.reference_equal(a,dict(a,**{field:value}))


def test_missing_extra_and_duplicate_json_field_rejected(f):
    a=dict(path='/tmp/a',bytes=12,sha256='a'*64)
    with pytest.raises(ValueError):m.reference_equal(a,dict(a,extra=1))
    with pytest.raises(ValueError):m.reference_equal(a,{k:v for k,v in a.items()if k!='bytes'})
    path=f.output.parent/'duplicate.json';path.write_text('{"path":"/tmp/a","bytes":1,"bytes":2,"sha256":"a"}')
    with pytest.raises(ValueError,match='Duplicate'):f.h.read(path)


def test_success_uses_existing_artifacts_one_readback_and_preserves_hold(f):
    before=f.h.identity(f.oldout/'receipt.json');calls=[]
    def runner(pp,p,check):calls.append(1);check();put(f.output/'readback.json',value(f))
    result=m.execute(f.pp,f.ap,f.guard,runner=runner)
    assert result['status']=='PASS_EXISTING_RDS_READBACK_ONLY'and calls==[1]
    receipt=f.h.read(result['receipt']['path'])
    assert receipt['original_failure']==before and receipt['original_hold_replaced']is False
    assert f.h.identity(f.oldout/'receipt.json')==before
    assert not (f.output/'converted').exists()
    with pytest.raises(ValueError,match='one-shot'):m.execute(f.pp,f.ap,f.guard,runner=runner)


def test_r_program_reads_existing_rds_without_converter_or_native_execution():
    assert 'readRDS(p$generated$weather_summary$path)'in m.R_READBACK
    assert 'prepare_versioned_weather_summary'not in m.R_READBACK
    assert 'shared_inputs_mean_weather_v3(new,p$origin)'in m.R_READBACK
    assert 'identical(new,old)'in m.R_READBACK and 'same_ref(receipt[[key]],old_receipt[[key]])'in m.R_READBACK


def test_changed_generated_file_refuses_before_child(f):
    Path(f.plan['generated']['weather_summary']['path']).write_text('changed')
    with pytest.raises(ValueError,match='identity changed'):m.execute(f.pp,f.ap,f.guard,runner=lambda *_:pytest.fail('forbidden'))


def test_changed_ancestry_refuses_before_readback(f):
    f.current['completion']=dict(f.current['completion'],bytes=f.current['completion']['bytes']+1)
    put(Path(f.plan['generated']['validation_receipt']['path']),f.current)
    f.plan['generated']['validation_receipt']=f.h.identity(f.plan['generated']['validation_receipt']['path'])
    with pytest.raises(ValueError,match='Changed producer ancestry'):m.retained_evidence(f.plan,f.h)


def test_changed_code_refuses_before_child(f):
    Path(next(iter(f.plan['code'].values()))['path']).write_text('changed')
    with pytest.raises(ValueError):m.execute(f.pp,f.ap,f.guard,runner=lambda *_:pytest.fail('forbidden'))


def test_no_r_after_slow_guard_crosses_expiry(f):
    def guard(incoming=0):f.clock[0]=m.FINAL
    with pytest.raises(ValueError,match='expired after guard'):
        m.execute(f.pp,f.ap,guard,runner=lambda *_:pytest.fail('forbidden'))


def test_failed_readback_retains_new_hold_and_old_hold(f):
    def runner(*_):raise ValueError('Typed objects differ')
    result=m.execute(f.pp,f.ap,f.guard,runner=runner)
    assert result['status']=='HOLD'and f.h.read(result['receipt']['path'])['reason']['message']=='Typed objects differ'
    assert f.h.read(f.oldout/'receipt.json')['status']=='HOLD'


def test_false_current_reader_or_source_acceptance_refuses(f):
    v=value(f);v['source_adopted']=True
    with pytest.raises(ValueError,match='authority widened'):m.validate_readback(f.plan,v,f.h)
    v=value(f);v['current_reader_revalidated']=False
    with pytest.raises(ValueError,match='check failed'):m.validate_readback(f.plan,v,f.h)


def test_missing_bridge_acceptance_prevents_child(f,monkeypatch):
    def bad(*_):raise ValueError('Numerical bridge HOLD')
    monkeypatch.setattr(m,'load',lambda *_:SimpleNamespace(validate_certificate=bad))
    with pytest.raises(ValueError,match='bridge HOLD'):m.execute(f.pp,f.ap,f.guard,runner=lambda *_:pytest.fail('forbidden'))
