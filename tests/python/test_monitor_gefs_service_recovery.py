"""Fake children, local receipts, no HTTP or model fits."""
import importlib.util
import json
from pathlib import Path
import signal
import subprocess
import sys
from types import SimpleNamespace
import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/monitor_gefs_service_recovery.py'
spec=importlib.util.spec_from_file_location('service_monitor_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value));return m.identity(path)


def test_closed_prefix_valid_after_append_and_rejects_mutation(tmp_path):
    p=tmp_path/'ledger';p.write_bytes(b'closed');ref=m.identity(p)
    with p.open('ab') as out:out.write(b'later legal append')
    assert m.prefix(ref)==ref
    p.write_bytes(b'changed later legal append')
    with pytest.raises(ValueError,match='prefix changed'):m.prefix(ref)


@pytest.mark.parametrize('state,code',[(x,0) for x in ('phase_complete','checkpoint','finished_with_holds','deferred_service')]+[('fatal',2)])
def test_typed_terminal_states_independent_of_registered_completion(tmp_path,state,code):
    p=tmp_path/'ledger';p.write_bytes(b'');manifest=save(tmp_path/'manifest',{})
    r=dict(status=state,manifest=manifest,pending_requests=0,active_reservations=0,historical_requests=0,
        source_adopted=False,fitting_authorized=False,model_fits_started=0,ledger_prefix=m.identity(p),registered_scope_complete=False)
    assert m.validate_window(r,manifest,code)==state
    if code==0:
        with pytest.raises(ValueError,match='contradicts'):m.validate_window(r,manifest,2)
    r['pending_requests']=1
    with pytest.raises(ValueError,match='unsettled'):m.validate_window(r,manifest,code)


def test_unknown_status_never_enables_partial_export(tmp_path):
    with pytest.raises(ValueError,match='Unknown terminal'):m.validate_window(dict(status='success-ish'),{},0)


def test_parent_receipts_keep_actual_mixed_producer_identities(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'producer_profile',lambda *a:None)
    converter=save(tmp_path/'converter',{});validator=save(tmp_path/'validator',{})
    producer=save(tmp_path/'actual_old_producer',{});daily=save(tmp_path/'daily',{});native=save(tmp_path/'native',{})
    catalogue=save(tmp_path/'catalogue',{});manifest=save(tmp_path/'manifest',dict(catalogue=catalogue))
    completion=save(tmp_path/'completion',dict(producer_source=producer,daily_means=daily,native_provenance=native,origin='2021-01-23'))
    value=dict(kind='shared_mean_weather_summary_preparation',status='prepared_unqualified',daily_rows=28,native_field_references=448,
        completion=completion,manifest=manifest,producer_source=producer,daily_means=daily,native_provenance=native,catalogue=catalogue,
        converter=converter,converter_repository_source=converter,validator=validator,weather_summary=save(tmp_path/'rds',{}),
        fixed_point=save(tmp_path/'point',{}),lineage=save(tmp_path/'lineage',{}),model_fits_started=0,network_requests=0)
    for k in ('source_adopted','source_editions_qualified','historical_availability_qualified','fitting_authorized',
        'history_or_response_columns_read','conditional_bounds_are_forecast_uncertainty','native_decoding_repeated'):value[k]=False
    receipt=save(tmp_path/'receipt',value)
    auth=dict(inherited_conversions=[dict(completion=completion,manifest=manifest,validation_receipt=receipt,weather_summary=value['weather_summary'])])
    assert m.inherited(auth)[0]['validation_receipt']==receipt
    before=(tmp_path/'receipt').read_bytes();assert m.verify_conversion(receipt,completion,manifest,{},legacy=True)['producer_source']==producer
    assert (tmp_path/'receipt').read_bytes()==before
    value['producer_source']=converter;receipt=save(tmp_path/'forged_receipt',value)
    with pytest.raises(ValueError,match='lineage differs'):m.verify_conversion(receipt,completion,manifest,{},legacy=True)


def test_stopped_monitor_terminates_child_process_group(tmp_path,monkeypatch):
    actions=[]
    class Child:
        pid=12345
        def poll(self):return None
        def wait(self,timeout):
            actions.append(('wait',timeout))
            if timeout==35:raise subprocess.TimeoutExpired('fake',timeout)
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:Child())
    monkeypatch.setattr(m.os,'killpg',lambda pid,sig:actions.append((pid,sig)))
    monkeypatch.setattr(m.time,'sleep',lambda _:(_ for _ in ()).throw(InterruptedError('stop')))
    with pytest.raises(InterruptedError):m.invoke(['fake'],tmp_path/'log')
    assert actions==[(12345,signal.SIGTERM),('wait',35),(12345,signal.SIGKILL),('wait',10)]


def test_family_resource_roots_not_duplicated_or_renewed(tmp_path,monkeypatch):
    root=tmp_path/'root';root.mkdir();(root/'x').write_bytes(b'x')
    auth=dict(candidate_roots=[str(root)],ancillary_roots=[str(root)],summary_roots=[str(root)],output_root=str(root),repo_root=str(tmp_path))
    monkeypatch.setattr(m.shutil,'disk_usage',lambda _:SimpleNamespace(free=m.CAPS['joint_free_bytes']+10))
    m.resource_guard(auth,incoming=10)
    with pytest.raises(ValueError,match='free-space'):m.resource_guard(auth,incoming=11)
    auth['candidate_roots']*=2
    with pytest.raises(ValueError,match='Duplicate'):m.resource_guard(auth)


def hook_fixture(tmp_path,monkeypatch):
    runtime=tmp_path/'runtime';origin=runtime/'origin=2021-02-07';origin.mkdir(parents=True)
    ledger=runtime/'requests.jsonl';ledger.write_bytes(b'closed')
    producer=save(tmp_path/'producer',{});manifest=save(runtime/'manifest.json',{})
    completion=save(origin/'completion.json',dict(origin='2021-02-07',status='complete',manifest=manifest,producer_source=producer))
    replay=save(origin/'replay.json',dict(status='passed',checked_native_fields=448,completion=completion,manifest=manifest,
        producer_source=producer,network_requests=0,ledger_prefix=m.identity(ledger),pending_requests=0,active_reservations=0,
        model_fits_started=0,source_adopted=False,fitting_authorized=False))
    converter=save(tmp_path/'converter.R',{});q=save(tmp_path/'qualification',{})
    auth=dict(output_root=str(tmp_path/'summaries'),rscript_path='/usr/bin/Rscript',repo_root=str(tmp_path),converter=converter,producer_qualification=q)
    authfile=tmp_path/'consumer_auth.json';authfile.write_text(json.dumps(auth))
    monkeypatch.setattr(m,'source_environment',lambda _:None);monkeypatch.setattr(m,'resource_guard',lambda *a,**k:None)
    monkeypatch.setattr(m,'verify_conversion',lambda *a,**k:dict(weather_summary=save(tmp_path/'typed_rds',{})))
    def invoke(command,log,**kwargs):
        out=Path(command[command.index('--output-dir')+1]);out.mkdir();(out/'validation_receipt.json').write_text('{}');return 0
    monkeypatch.setattr(m,'invoke',invoke)
    args=SimpleNamespace(consumer_authorization=authfile,completion=Path(completion['path']),manifest=Path(manifest['path']),replay_proof=Path(replay['path']))
    return args,ledger,origin


def test_complete_origin_converts_while_other50_unfinished(tmp_path,monkeypatch):
    args,ledger,origin=hook_fixture(tmp_path,monkeypatch);before=ledger.read_bytes()
    result=m.origin_hook(args)
    assert result['status']=='prepared_unqualified' and result['network_requests']==result['model_fits_started']==0
    assert (origin/'conversion.json').is_file() and ledger.read_bytes()==before


def test_origin_hook_refuses_partial_native_scope_and_concurrent_append(tmp_path,monkeypatch):
    args,ledger,origin=hook_fixture(tmp_path,monkeypatch)
    proof=m.read(args.replay_proof);proof['checked_native_fields']=447;save(args.replay_proof,proof)
    with pytest.raises(ValueError,match='complete-origin'):m.origin_hook(args)
    proof['checked_native_fields']=448;save(args.replay_proof,proof)
    with ledger.open('ab') as out:out.write(b'concurrent append')
    with pytest.raises(ValueError,match='paused settled'):m.origin_hook(args)


def test_existing_incomplete_conversion_refused_without_overwrite(tmp_path,monkeypatch):
    args,ledger,origin=hook_fixture(tmp_path,monkeypatch)
    out=tmp_path/'summaries/origin=2021-02-07';out.mkdir(parents=True);(out/'partial').write_text('preserve')
    with pytest.raises(ValueError,match='Incomplete retained'):m.origin_hook(args)
    assert (out/'partial').read_text()=='preserve'


def test_default_plan_does_not_invoke_any_child(monkeypatch,capsys):
    monkeypatch.setattr(m,'invoke',lambda *a,**k:pytest.fail('plan invoked child'))
    assert m.main([])==0
    assert json.loads(capsys.readouterr().out)['network_requests']==0


def test_producer_profile_binds_schema_to_exact_qualified_source(tmp_path):
    producer=save(tmp_path/'producer',{})
    completion=dict(kind='gefs_future_mean_origin_candidate',schema_version=2,producer_source=producer)
    manifest=dict(kind='gefs_future_mean_continuation_campaign',schema_version=2,sources=[dict(original=producer,frozen=producer)])
    q=save(tmp_path/'qualification',dict(producer_sources=[producer],supported_schemas=[dict(manifest_kind=manifest['kind'],
        manifest_schema_version=2,completion_kind=completion['kind'],completion_schema_version=2,producer_sha256=producer['sha256'])]))
    auth=dict(producer_qualification=q);m.producer_profile(completion,manifest,auth)
    completion['schema_version']=1
    with pytest.raises(ValueError,match='qualified for actual schema'):m.producer_profile(completion,manifest,auth)


def window_fixture(tmp_path,monkeypatch,state='phase_complete',code=0):
    runtime=tmp_path/'runtime';window=runtime/'windows/f1';window.mkdir(parents=True)
    (runtime/'sources').mkdir();(runtime/'sources/continue_gefs_mean_future.py').write_text('# frozen fake')
    manifest=save(runtime/'manifest.json',dict(tasks=[dict(origin='origin'+str(k)) for k in range(51)]));(runtime/'requests.jsonl').write_bytes(b'closed')
    core_auth=save(window/'authorization.json',{})
    consumer=save(tmp_path/'consumer.json',{})
    auth=save(tmp_path/'monitor_auth.json',dict(kind='gefs_service_window_monitor_authorization',root_review_approved=True,
        monitor=m.identity(SOURCE),entry=m.identity(runtime/'sources/continue_gefs_mean_future.py'),manifest=manifest,
        phase='index_probe',window_id='f1',consumer_authorization=consumer,window_authorization=core_auth,
        automatic_restarts=0,python_executable=sys.executable))
    monkeypatch.setattr(m,'source_environment',lambda _:None);monkeypatch.setattr(m,'inherited',lambda _:[])
    monkeypatch.setattr(m,'resource_guard',lambda *a,**k:None)
    calls=[]
    def invoke(command,*a,**k):
        calls.append(command)
        save(window/'receipt.json',dict(status=state,phase='index_probe',manifest=manifest,pending_requests=0,active_reservations=0,
            historical_requests=0,source_adopted=False,fitting_authorized=False,model_fits_started=0,
            ledger_prefix=m.identity(runtime/'requests.jsonl'),registered_scope_complete=False,conversions=[]))
        return code
    monkeypatch.setattr(m,'invoke',invoke)
    return SimpleNamespace(runtime=runtime,window_id='f1',authorization=Path(auth['path']),consumer_authorization=Path(consumer['path']),phase='index_probe'),calls,window


@pytest.mark.parametrize('state,code',[('phase_complete',0),('deferred_service',0),('finished_with_holds',0),('fatal',2)])
def test_each_authorized_window_runs_once_and_reports_precise_partial_scope(tmp_path,monkeypatch,state,code):
    args,calls,window=window_fixture(tmp_path,monkeypatch,state,code)
    result=m.execute(args)
    assert len(calls)==1 and result['status']==state and result['registered_scope_complete'] is False
    assert result['automatic_restarts']==0 and result['model_fits_started']==0
    with pytest.raises(FileExistsError):m.execute(args)
    assert len(calls)==1


def test_monitor_records_missing_receipt_failure_and_does_not_restart(tmp_path,monkeypatch):
    args,calls,window=window_fixture(tmp_path,monkeypatch)
    monkeypatch.setattr(m,'invoke',lambda *a,**k:2)
    with pytest.raises(ValueError,match='Regular bound'):m.execute(args)
    assert m.read(window/'monitor/failure.json')['status']=='fatal'


def test_long_collection_needs_separately_approved_complete_pilot(tmp_path,monkeypatch):
    args,calls,window=window_fixture(tmp_path,monkeypatch)
    args.phase='collect';auth=m.read(args.authorization);auth['phase']='collect';auth['pilot_receipt']=save(tmp_path/'pilot',dict(status='checkpoint',phase='pilot',conversions=[]))
    save(args.authorization,auth)
    with pytest.raises(ValueError,match='completed qualified pilot'):m.execute(args)
    assert calls==[]


def test_qualified_original_copy_must_bind_actual_frozen_producer(tmp_path):
    original=save(tmp_path/'original.py',{'source':'qualified'})
    frozen_path=tmp_path/'frozen.py';frozen_path.write_bytes(Path(original['path']).read_bytes());frozen=m.identity(frozen_path)
    completion=dict(kind='gefs_future_mean_origin_candidate',schema_version=2,producer_source=frozen)
    manifest=dict(kind='gefs_future_mean_continuation_campaign',schema_version=2,sources=[dict(original=original,frozen=frozen)])
    q=save(tmp_path/'qualification',dict(producer_sources=[original],supported_schemas=[dict(manifest_kind=manifest['kind'],
        manifest_schema_version=2,completion_kind=completion['kind'],completion_schema_version=2,producer_sha256=original['sha256'])]))
    m.producer_profile(completion,manifest,dict(producer_qualification=q))
    manifest['sources'][0]['original']=save(tmp_path/'unrelated.py',{'source':'other'})
    with pytest.raises(ValueError,match='original-to-frozen'):m.producer_profile(completion,manifest,dict(producer_qualification=q))


def test_converter_wall_timeout_stops_its_process_group(tmp_path,monkeypatch):
    actions=[]
    class Child:
        pid=12345
        def poll(self):return None
        def wait(self,timeout):actions.append(('wait',timeout));return 0
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:Child())
    monkeypatch.setattr(m.os,'killpg',lambda pid,sig:actions.append((pid,sig)))
    ticks=iter([0,181]);monkeypatch.setattr(m.time,'monotonic',lambda:next(ticks))
    with pytest.raises(ValueError,match='wall-time'):m.invoke(['fake'],tmp_path/'log',maximum_seconds=180)
    assert actions==[(12345,signal.SIGTERM),('wait',35)]


def test_ancillary_stage_counts_new_records_without_charging_native_cache(tmp_path,monkeypatch):
    stage=tmp_path/'stage';stage.mkdir();native=stage/'future_mean';native.mkdir()
    (native/'body').write_bytes(b'x'*100);(stage/'metadata').write_bytes(b'x'*9)
    summary=stage/'summaries';summary.mkdir()
    auth=dict(candidate_roots=[str(stage)],ancillary_roots=[],summary_roots=[str(summary)],output_root=str(summary),repo_root=str(stage),
        ancillary_stages=[dict(path=str(stage),excluded_children=['future_mean'])],converter_log_runtimes=[])
    monkeypatch.setattr(m,'CAPS',{**m.CAPS,'ancillary_bytes':10})
    monkeypatch.setattr(m.shutil,'disk_usage',lambda _:SimpleNamespace(free=100*m.GIB))
    m.resource_guard(auth)
    (stage/'new_receipt').write_bytes(b'xx')
    with pytest.raises(ValueError,match='ancillary64MiB'):m.resource_guard(auth)


def test_complete_terminal_label_requires_full_scope(tmp_path):
    ledger=tmp_path/'ledger';ledger.write_bytes(b'')
    r=dict(status='complete',manifest={},pending_requests=0,active_reservations=0,historical_requests=0,
        source_adopted=False,fitting_authorized=False,model_fits_started=0,ledger_prefix=m.identity(ledger),registered_scope_complete=False)
    with pytest.raises(ValueError,match='full registered'):m.validate_window(r,{},0)
    r['registered_scope_complete']=True
    assert m.validate_window(r,{},0)=='complete'
