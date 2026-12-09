"""One-shot wrapper orchestration only; every child is fake, no HTTP."""
import importlib.util
import json
from pathlib import Path
import signal
import subprocess
import sys

import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/monitor_gefs_mean_future.py'
spec=importlib.util.spec_from_file_location('future_outer_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def setup(tmp_path,monkeypatch):
    future=tmp_path/'future_mean';future.mkdir();status=tmp_path/'future_controller';entry=future/'entry.py';entry.write_text('# fake\n')
    for name in ('manifest.json','execution_authorization.json'):(future/name).write_text('{}')
    (future/'requests.jsonl').write_bytes(b'')
    monkeypatch.setattr(m,'STAGE',tmp_path);monkeypatch.setattr(m,'RUNTIME',future)
    monkeypatch.setattr(m,'STATUS',status);monkeypatch.setattr(m,'ENTRY',entry)
    auth=dict(root_review_approved=True,wrapper=m.identity(m.__file__),entry=m.identity(entry),
        manifest=m.identity(future/'manifest.json'),execution_authorization=m.identity(future/'execution_authorization.json'),
        controller_invocations=1,offline_replay_invocations_on_success=1,automatic_restarts=0,python_executable=sys.executable)
    auth.update(typed_origin_conversions_on_success=51,output_root=str(tmp_path/'summaries'))
    (tmp_path/'future_outer_authorization.r02.json').write_text(json.dumps(auth))
    monkeypatch.setattr(m,'OUTPUT',tmp_path/'summaries')
    monkeypatch.setattr(m,'conversion_sources',lambda auth:entry)
    monkeypatch.setattr(m,'convert',lambda receipt,manifest,auth,results:results.extend([{}]*51))
    monkeypatch.setattr(sys,'argv',[str(SOURCE),'--execute'])
    calls=[]
    def fake(phase):
        calls.append(phase)
        if phase=='controller':
            receipt=dict(status='complete',historical_requests=0,completed_origins=[{}]*51,
                model_fits_started=0,source_adopted=False,fitting_authorized=False,complete_source_release=False,
                ledger=m.identity(future/'requests.jsonl'))
            (future/'receipt.json').write_text(json.dumps(receipt))
        else:
            (status/'outer_replay.log').write_text(json.dumps(dict(status='passed',checked_native_fields=22848,
                network_requests=0,model_fits_started=0,source_adopted=False)))
        return 0
    monkeypatch.setattr(m,'invoke',fake)
    return calls


def test_success_exactly_one_controller_and_replay(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch);assert m.main()==0
    assert calls==['controller','replay']
    result=m.read(m.STATUS/'outer_receipt.json')
    assert result['closed_ledger_before_replay']==result['closed_ledger_after_replay']
    assert result['status']=='complete' and result['automatic_restarts']==0
    assert len(result['typed_summary_receipts'])==51


def test_controller_failure_never_replays_or_restarts(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'invoke',lambda phase:(calls.append(phase),2)[1])
    assert m.main()==2 and calls==['controller']
    with pytest.raises(FileExistsError):m.main()
    assert calls==['controller']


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
    with pytest.raises(ValueError,match='monitor failed'):m.invoke('controller')
    assert actions==[(12345,signal.SIGTERM),('wait',35),(12345,signal.SIGKILL),('wait',10)]


def test_conversion_failure_stops_after_successful_replay_without_restarting(tmp_path,monkeypatch):
    calls=setup(tmp_path,monkeypatch)
    def failed(receipt,manifest,auth,results):
        results.append({'completed':'first'})
        raise ValueError('fixture converter failed')
    monkeypatch.setattr(m,'convert',failed)
    assert m.main()==2 and calls==['controller','replay']
    result=m.read(m.STATUS/'outer_receipt.json')
    assert result['status']=='failed' and result['typed_summary_receipts']==[{'completed':'first'}]
    assert result['automatic_restarts']==0


def test_ancillary_and_joint_space_reservations_before_conversion(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'STAGE',tmp_path);monkeypatch.setattr(m,'RUNTIME',tmp_path/'future')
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
    completion=save('completion',dict(producer_source=source,daily_means=daily,native_provenance=native))
    manifest=save('manifest',dict(catalogue=catalogue))
    validator=save('validator',{});converter=save('converter',{});repository_source=save('repo_source',{})
    auth=dict(r_validator=validator,converter=converter,converter_repository_source=repository_source)
    value=dict(kind='shared_mean_weather_summary_preparation',status='prepared_unqualified',daily_rows=28,
        native_field_references=448,model_fits_started=0,network_requests=0,completion=completion,
        manifest=manifest,producer_source=source,daily_means=daily,native_provenance=native,catalogue=catalogue,
        validator=validator,converter=converter,converter_repository_source=repository_source,
        fixed_point=save('fixed',{}),weather_summary=save('weather',{}),lineage=save('lineage',{}))
    for key in ('source_adopted','source_editions_qualified','historical_availability_qualified','fitting_authorized',
        'history_or_response_columns_read','conditional_bounds_are_forecast_uncertainty','native_decoding_repeated'):value[key]=False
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
    manifest=tmp_path/'manifest.json';manifest.write_text('{}');manifest_ref=m.identity(manifest)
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
