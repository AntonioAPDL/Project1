"""One-shot wrapper orchestration only; every child is fake, no HTTP."""
import importlib.util
import json
from pathlib import Path
import signal
import subprocess
import sys

import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/monitor_gefs_mean_continuation.py'
spec=importlib.util.spec_from_file_location('continuation_outer_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def setup(tmp_path,monkeypatch):
    future=tmp_path/'future_mean';future.mkdir();status=tmp_path/'continuation_controller';entry=future/'entry.py';entry.write_text('# fake\n')
    for name in ('manifest.json','continue_authorization.json'):(future/name).write_text('{}')
    (future/'requests.jsonl').write_bytes(b'')
    monkeypatch.setattr(m,'STAGE',tmp_path);monkeypatch.setattr(m,'RUNTIME',future)
    monkeypatch.setattr(m,'STATUS',status);monkeypatch.setattr(m,'ENTRY',entry)
    auth=dict(root_review_approved=True,wrapper=m.identity(m.__file__),entry=m.identity(entry),
        manifest=m.identity(future/'manifest.json'),execution_authorization=m.identity(future/'continue_authorization.json'),
        continuation_invocations=1,offline_replay_invocations_on_success=1,automatic_restarts=0,python_executable=sys.executable)
    auth.update(typed_origin_conversions_on_success=51,output_root=str(tmp_path/'summaries'))
    (tmp_path/'continuation_outer_authorization.r01.json').write_text(json.dumps(auth))
    monkeypatch.setattr(m,'OUTPUT',tmp_path/'summaries')
    monkeypatch.setattr(m,'conversion_sources',lambda auth:entry)
    monkeypatch.setattr(m,'r_environment',lambda auth:None)
    monkeypatch.setattr(m,'probe_qualification',lambda auth:None)
    monkeypatch.setattr(m,'convert',lambda receipt,manifest,auth,results:results.extend([{}]*51))
    monkeypatch.setattr(sys,'argv',[str(SOURCE),'--execute'])
    calls=[]
    def fake(phase):
        calls.append(phase)
        if phase=='continue':
            receipt=dict(status='complete',historical_requests=0,completed_origins=[{}]*51,
                model_fits_started=0,source_adopted=False,fitting_authorized=False,complete_source_release=False,
                ledger=m.identity(future/'requests.jsonl'))
            (future/'continue_receipt.json').write_text(json.dumps(receipt))
        else:
            (status/'outer_replay.log').write_text(json.dumps(dict(status='passed',checked_native_fields=22848,
                network_requests=0,model_fits_started=0,source_adopted=False,fitting_authorized=False)))
        return 0
    monkeypatch.setattr(m,'invoke',fake)
    return calls


def test_success_exactly_one_controller_and_replay(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch);assert m.main()==0
    assert calls==['continue','replay']
    result=m.read(m.STATUS/'outer_receipt.json')
    assert result['closed_ledger_before_replay']==result['closed_ledger_after_replay']
    assert result['status']=='complete' and result['automatic_restarts']==0
    assert len(result['typed_summary_receipts'])==51


def test_controller_failure_never_replays_or_restarts(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'invoke',lambda phase:(calls.append(phase),2)[1])
    assert m.main()==2 and calls==['continue']
    with pytest.raises(FileExistsError):m.main()
    assert calls==['continue']


def test_bad_source_binding_stops_before_child(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch);m.ENTRY.write_text('# changed\n')
    with pytest.raises(ValueError,match='authorization'):m.main()
    assert calls==[] and not(m.STATUS/'outer_started.json').exists()


def test_failed_monitor_terminates_whole_group_then_kills_if_stuck(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'STATUS',tmp_path);actions=[]
    class Child:
        pid=12345
        def poll(self):return None
        def wait(self,timeout):
            actions.append(('wait',timeout))
            if timeout==35:raise subprocess.TimeoutExpired('fixture',timeout)
            return -9
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:Child())
    monkeypatch.setattr(m.os,'killpg',lambda pid,sig:actions.append((pid,sig)))
    def failed(_):raise ValueError('fixture monitor failed')
    monkeypatch.setattr(m,'status',failed)
    with pytest.raises(ValueError,match='monitor failed'):m.invoke('continue')
    assert actions==[(12345,signal.SIGTERM),('wait',35),(12345,signal.SIGKILL),('wait',10)]


def test_conversion_failure_stops_after_successful_replay_without_restarting(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch)
    def failed(receipt,manifest,auth,results):
        results.append({'completed':'first'})
        raise ValueError('fixture converter failed')
    monkeypatch.setattr(m,'convert',failed)
    assert m.main()==2 and calls==['continue','replay']
    result=m.read(m.STATUS/'outer_receipt.json')
    assert result['status']=='failed' and result['typed_summary_receipts']==[{'completed':'first'}]
    assert result['automatic_restarts']==0


def test_ancillary_and_joint_space_reservations_before_conversion(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'STAGE',tmp_path);monkeypatch.setattr(m,'RUNTIME',tmp_path/'future')
    monkeypatch.setattr(m,'PARENT_STAGE',tmp_path/'absent_parent');monkeypatch.setattr(m,'MEAN_PARENT',tmp_path/'absent_mean')
    (tmp_path/'meta').write_bytes(b'123')
    bound=74*1024**3+320*1024**2
    monkeypatch.setattr(m.shutil,'disk_usage',lambda _:type('Space',(),{'free':bound+100})())
    m.ancillary_guard(100)
    with pytest.raises(ValueError,match='free reserve'):m.ancillary_guard(101)
    with pytest.raises(ValueError,match='Ancillary64MiB'):m.ancillary_guard(64*1024**2)


def test_converted_receipt_requires_source_lineage_and_unqualified_flags(tmp_path):
    def save(name,value):
        p=tmp_path/name;p.write_text(json.dumps(value));return m.identity(p)
    source=save('source',{});daily=save('daily',{});native=save('native',{});catalogue=save('catalogue',{})
    ancestor_receipt=save('ancestor_receipt',{})
    completion=save('completion',dict(producer_source=source,daily_means=daily,native_provenance=native,recovery_ancestor=ancestor_receipt))
    ancestor_manifest=save('ancestor_manifest',{});ancestor_receipt=save('ancestor_receipt',{});ledger=save('ledger',{})
    manifest=save('manifest',dict(catalogue=catalogue,ancestor_manifest=ancestor_manifest,ancestor_receipt=ancestor_receipt,inherited_ledger=ledger))
    validator=save('validator',{});converter=save('converter',{});repository_source=save('repo_source',{})
    legacy=save('legacy_converter',{});auth=dict(r_validator=validator,converter=converter,converter_repository_source=repository_source,legacy_converter=legacy)
    value=dict(kind='shared_mean_weather_summary_preparation',status='prepared_unqualified',daily_rows=28,
        native_field_references=448,model_fits_started=0,network_requests=0,completion=completion,
        manifest=manifest,producer_source=source,daily_means=daily,native_provenance=native,catalogue=catalogue,
        validator=validator,converter=converter,converter_repository_source=repository_source,
        fixed_point=save('fixed',{}),weather_summary=save('weather',{}),lineage=save('lineage',{}))
    for key in ('source_adopted','source_editions_qualified','historical_availability_qualified','fitting_authorized',
        'history_or_response_columns_read','conditional_bounds_are_forecast_uncertainty','native_decoding_repeated'):value[key]=False
    value['continuation_lineage']=dict(ancestor_manifest=ancestor_manifest,ancestor_receipt=ancestor_receipt,inherited_ledger=ledger,recovery_ancestor=ancestor_receipt,ancestor_status='failed',numerical_validator_engine=legacy)
    value['validator_adapter']=dict(kind='exact_four_literal_lineage_adapter_v1',numerical_expressions_changed=False,changed_literal_counts=dict(a=1,b=1,c=1,d=1))
    path=tmp_path/'receipt';path.write_text(json.dumps(value))
    assert m.conversion_receipt(path,completion,manifest,auth)['status']=='prepared_unqualified'
    value['daily_means']=native;path.write_text(json.dumps(value))
    with pytest.raises(ValueError,match='lineage differs: daily_means'):m.conversion_receipt(path,completion,manifest,auth)
    value['daily_means']=daily;value['source_adopted']=True;path.write_text(json.dumps(value))
    with pytest.raises(ValueError,match='offline unqualified'):m.conversion_receipt(path,completion,manifest,auth)


@pytest.mark.parametrize('fail_at',[None,3])
def test_actual_conversion_dispatches51_once_or_stops_immediately(tmp_path,monkeypatch,fail_at):
    from datetime import date,timedelta
    out=tmp_path/'summaries';monkeypatch.setattr(m,'OUTPUT',out)
    monkeypatch.setattr(m,'ancillary_guard',lambda *args:None)
    converter=tmp_path/'converter.R';converter.write_text('#fake')
    monkeypatch.setattr(m,'conversion_sources',lambda _:converter)
    manifest=tmp_path/'manifest.json';manifest.write_text(json.dumps(dict(tasks=[dict(origin=(date(2021,1,23)+timedelta(days=k)).isoformat()) for k in range(51)])));manifest_ref=m.identity(manifest)
    completed=[]
    for k in range(51):
        p=tmp_path/('c'+str(k));p.write_text(json.dumps(dict(origin=(date(2021,1,23)+timedelta(days=k)).isoformat(),manifest=manifest_ref)))
        completed.append(m.identity(p))
    calls=[]
    def invoke(phase,command):
        calls.append(command)
        if len(calls)==fail_at:return 2
        directory=Path(command[command.index('--output-dir')+1]);directory.mkdir()
        (directory/'validation_receipt.json').write_text('{}');return 0
    monkeypatch.setattr(m,'invoke',invoke);monkeypatch.setattr(m,'conversion_receipt',lambda *args:{})
    results=[];auth=dict(rscript_path='/usr/bin/Rscript',repo_root=str(tmp_path))
    if fail_at:
        with pytest.raises(ValueError,match='conversion failed'):m.convert(dict(completed_origins=completed),manifest_ref,auth,results)
        assert len(calls)==3 and len(results)==2
    else:
        assert len(m.convert(dict(completed_origins=completed),manifest_ref,auth,results))==51
        assert len(calls)==51 and len({x[x.index('--output-dir')+1] for x in calls})==51


def test_probe_requires_closed_matching_ledger_and_root_reconciliation(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'RUNTIME',tmp_path);(tmp_path/'requests.jsonl').write_text('closed synthetic ledger')
    ledger=m.identity(tmp_path/'requests.jsonl')
    def save(name,value):
        p=tmp_path/name;p.write_text(json.dumps(value));return m.identity(p)
    probe=save('probe.json',dict(status='checkpoint',error=None,new_wire_attempts=25,
        additional_body_bytes=16*1024**2,ledger=ledger))
    proof=save('proof.json',dict(status='passed',network_requests=0,ledger=ledger,probe_receipt=probe))
    execution=save('authorization.json',dict(probe_receipt=probe));auth=dict(probe_reconciliation=proof,execution_authorization=execution)
    assert m.probe_qualification(auth)['ledger']==ledger
    (tmp_path/'requests.jsonl').write_text('changed ledger')
    with pytest.raises(ValueError,match='Reconciled closed probe'):m.probe_qualification(auth)


@pytest.mark.parametrize('field,value',[('new_wire_attempts',26),('additional_body_bytes',16*1024**2+1),('error',{'message':'failed'})])
def test_probe_cannot_exceed_bound_or_hide_failure(tmp_path,monkeypatch,field,value):
    monkeypatch.setattr(m,'RUNTIME',tmp_path);(tmp_path/'requests.jsonl').write_bytes(b'')
    ledger=m.identity(tmp_path/'requests.jsonl');probe=dict(status='checkpoint',error=None,
        new_wire_attempts=25,additional_body_bytes=16*1024**2,ledger=ledger);probe[field]=value
    (tmp_path/'probe').write_text(json.dumps(probe));ref=m.identity(tmp_path/'probe')
    (tmp_path/'proof').write_text(json.dumps(dict(status='passed',network_requests=0,ledger=ledger,probe_receipt=ref)))
    with pytest.raises(ValueError,match='Finite successful'):m.probe_qualification(dict(probe_reconciliation=m.identity(tmp_path/'proof')))


def test_family_guard_includes_failed_ancestor_as_candidate_not_ancillary(tmp_path,monkeypatch):
    stage=tmp_path/'recovery';stage.mkdir();parent=tmp_path/'parent';parent.mkdir();future=parent/'future_mean';future.mkdir()
    (future/'large.dat').write_bytes(b'x'*100)
    monkeypatch.setattr(m,'STAGE',stage);monkeypatch.setattr(m,'RUNTIME',stage/'future_mean')
    monkeypatch.setattr(m,'PARENT_STAGE',parent);monkeypatch.setattr(m,'MEAN_PARENT',tmp_path/'none')
    monkeypatch.setattr(m.shutil,'disk_usage',lambda _:type('Space',(),{'free':100*1024**3})())
    m.ancillary_guard(64*1024**2)
    (parent/'ancillary').write_bytes(b'x')
    with pytest.raises(ValueError,match='Ancillary64MiB'):m.ancillary_guard(64*1024**2)


def test_valid_retained_conversion_reused_without_child(tmp_path,monkeypatch):
    from datetime import date,timedelta
    monkeypatch.setattr(m,'OUTPUT',tmp_path/'summaries');m.OUTPUT.mkdir()
    monkeypatch.setattr(m,'ancillary_guard',lambda *a:None)
    converter=tmp_path/'converter';converter.write_text('#fixture')
    monkeypatch.setattr(m,'conversion_sources',lambda _:converter)
    manifest=tmp_path/'manifest';manifest.write_text(json.dumps(dict(tasks=[dict(origin=(date(2021,1,23)+timedelta(days=k)).isoformat()) for k in range(51)])));manifest=m.identity(manifest)
    refs=[]
    from datetime import date,timedelta
    for k in range(51):
        origin=(date(2021,1,23)+timedelta(days=k)).isoformat()
        p=tmp_path/('completion'+str(k));p.write_text(json.dumps(dict(origin=origin,manifest=manifest)));refs.append(m.identity(p))
        out=m.OUTPUT/('origin='+origin);out.mkdir();(out/'validation_receipt.json').write_text('{}')
    calls=[];monkeypatch.setattr(m,'invoke',lambda *a:calls.append(a))
    monkeypatch.setattr(m,'conversion_receipt',lambda *a:{})
    assert len(m.convert(dict(completed_origins=refs),manifest,dict(rscript_path='/usr/bin/Rscript',repo_root=str(tmp_path))))==51
    assert calls==[]


def test_r_environment_checks_current_metadata_and_hash(tmp_path,monkeypatch):
    value=dict(kind='continued_mean_weather_r_environment',R_version='R fixture',packages=dict(digest='x',jsonlite='y'))
    path=tmp_path/'environment';path.write_text(json.dumps(value))
    auth=dict(r_environment=m.identity(path),rscript_path='/usr/bin/Rscript')
    calls=[]
    def run(command,**kwargs):
        calls.append(command);return type('Result',(),{'stdout':json.dumps({k:value[k] for k in ('R_version','packages')})})()
    monkeypatch.setattr(m.subprocess,'run',run);m.r_environment(auth)
    assert len(calls)==1 and calls[0][1]=='--vanilla'
    value['packages']['digest']='changed';path.write_text(json.dumps(value))
    with pytest.raises(ValueError,match='Bound conversion source changed'):m.r_environment(auth)


def test_conversion_only_recovery_never_dispatches_acquisition_or_replay(tmp_path,monkeypatch):
    future=tmp_path/'future_mean';future.mkdir();entry=future/'entry.py';entry.write_text('#fixture')
    (future/'manifest.json').write_text('{}');(future/'requests.jsonl').write_bytes(b'closed')
    monkeypatch.setattr(m,'STAGE',tmp_path);monkeypatch.setattr(m,'RUNTIME',future);monkeypatch.setattr(m,'ENTRY',entry)
    monkeypatch.setattr(m,'OUTPUT',tmp_path/'summaries');ledger=m.identity(future/'requests.jsonl')
    def save(name,value):
        p=tmp_path/name;p.write_text(json.dumps(value));return m.identity(p)
    campaign=save('closed.json',dict(status='complete',ledger=ledger,completed_origins=[{}]*51,
        source_adopted=False,fitting_authorized=False,model_fits_started=0))
    replay=save('replay.json',dict(status='passed',checked_native_fields=22848,network_requests=0))
    save('continuation_conversion_authorization.r01.json',dict(root_review_approved=True,wrapper=m.identity(m.__file__),
        entry=m.identity(entry),manifest=m.identity(future/'manifest.json'),continuation_invocations=0,
        automatic_restarts=0,output_root=str(m.OUTPUT),python_executable=sys.executable,
        closed_campaign_receipt=campaign,complete_replay=replay,replay_ledger=ledger))
    monkeypatch.setattr(m,'conversion_sources',lambda _:None);monkeypatch.setattr(m,'r_environment',lambda _:None)
    monkeypatch.setattr(m,'invoke',lambda *a:pytest.fail('Conversion recovery dispatched acquisition or replay'))
    monkeypatch.setattr(m,'convert',lambda receipt,manifest,auth,results:results.extend([{}]*51))
    assert m.conversion_only()==0
    result=m.read(m.STATUS/'outer_receipt.json')
    assert result['continuation_invocations']==result['network_requests']==0
    assert result['ledger']==ledger and len(result['typed_summary_receipts'])==51


def test_duplicate_origin_set_refused_before_any_converter(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'OUTPUT',tmp_path/'summaries');monkeypatch.setattr(m,'ancillary_guard',lambda *a:None)
    c=tmp_path/'completion';c.write_text(json.dumps(dict(origin='2021-01-23')))
    monkeypatch.setattr(m,'invoke',lambda *a:pytest.fail('Duplicate origins dispatched converter'))
    with pytest.raises(ValueError,match='distinct origin'):m.convert(dict(completed_origins=[m.identity(c)]*51),{}, {})


def test_changed_replay_ledger_stops_before_conversion(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch);original=m.invoke
    def mutate(phase):
        code=original(phase)
        if phase=='replay':(m.RUNTIME/'requests.jsonl').write_bytes(b'forbidden offline ledger mutation')
        return code
    monkeypatch.setattr(m,'invoke',mutate)
    monkeypatch.setattr(m,'convert',lambda *a:pytest.fail('Ledger mutation reached converter'))
    assert m.main()==2
    result=m.read(m.STATUS/'outer_receipt.json')
    assert result['error']['message']=='Offline replay changed acquisition ledger'
    assert calls==['continue','replay']


def test_conversion_only_dry_plan_reports_no_acquisition_or_replay(monkeypatch,capsys):
    monkeypatch.setattr(sys,'argv',[str(SOURCE),'--conversion-only'])
    assert m.main()==0
    result=json.loads(capsys.readouterr().out)
    assert result['continuation_invocations']==result['offline_replay_invocations_on_complete_success']==result['network_requests']==0


def test_only_continuation_discards_duplicate_result_stdout_and_retains_stderr(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'STATUS',tmp_path);monkeypatch.setattr(m,'RUNTIME',tmp_path/'absent_runtime')
    calls=[]
    class Child:
        pid=12345
        def poll(self):return 0
    def spawn(command,**kwargs):
        calls.append(kwargs.copy());return Child()
    monkeypatch.setattr(m.subprocess,'Popen',spawn)
    assert m.invoke('continue')==0
    assert m.invoke('replay')==0
    assert m.invoke('convert_2021-01-23',['Rscript','fixture.R'])==0
    assert calls[0]['stdout']==subprocess.DEVNULL
    assert calls[0]['stderr'].name.endswith('outer_continue.log')
    for call in calls[1:]:
        assert call['stdout'].name.endswith('.log') and call['stderr']==subprocess.STDOUT
    assert all(call['start_new_session'] is True for call in calls)
