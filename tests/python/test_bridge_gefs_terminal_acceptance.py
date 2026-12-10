"""Order-only acceptance bridge; no HTTP, processes or source mutation."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

P=Path(__file__).resolve().parents[2]/'scripts/bridge_gefs_terminal_acceptance.py'
s=importlib.util.spec_from_file_location('order_bridge',P);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True)+'\n')
    return m.identity(path)


def case(tmp_path,monkeypatch):
    common,oldroot,root=[tmp_path/n for n in('common','oldroot','newroot')]
    paths=dict(COMMON=common,OLDROOT=oldroot,ROOT=root,OLD_AUDITOR=common/'old.py',NEW_AUDITOR=root/'sources/new.py',
        OLD_AUTH=common/'old.authorization.json',NEW_AUTH=root/'new.authorization.json',
        OLD_OUTPUT=common/'terminal_r01',NEW_OUTPUT=root/'terminal_audit_r02')
    for name,value in paths.items():monkeypatch.setattr(m,name,value)
    m._CERT_CACHE.clear();m._LEDGER_CACHE.clear()
    paths['OLD_AUDITOR'].parent.mkdir(parents=True)
    paths['NEW_AUDITOR'].parent.mkdir(parents=True)
    old='def unchanged():\n    return False\n\ndef terminal_receipts():\n    return False\n'
    new='def unchanged():\n    return False\n\ndef completed_origin_scope_proof():\n    return {}\n\ndef terminal_receipts():\n    return True\n'
    paths['OLD_AUDITOR'].write_text(old);paths['NEW_AUDITOR'].write_text(new)
    monkeypatch.setattr(m,'OLD_SHA',m.identity(paths['OLD_AUDITOR'])['sha256'])
    runtime=tmp_path/'future';runtime.mkdir();(runtime/'requests.jsonl').write_text('closed ledger\n')
    ledger=m.identity(runtime/'requests.jsonl')
    refs=[]
    for origin in('2021-01-23','2021-02-07'):
        refs.append(put(runtime/('origin='+origin)/'completion.json',dict(origin=origin,status='complete')))
    window=dict(kind='window',completed_origins=dict(zip(('2021-01-23','2021-02-07'),refs)),
        ledger_prefix=ledger,status='finished_with_holds',counters=dict(request_attempts=7))
    generation=dict(window,kind='generation',completed_origins=list(reversed(refs)),ledger=ledger,closed=True)
    put(runtime/'windows/collect_r01/receipt.json',window)
    gref=put(runtime/'campaign_receipt.json',generation);put(runtime/'GENERATION_CLOSED.json',dict(receipt=gref))
    base=dict(kind='terminal_authorization',runtime=str(runtime),active_window_id='collect_r01',
        wait_until_utc='2026-12-11T02:51:06+00:00',audit_until_utc='2026-12-11T03:46:06+00:00',
        auditor=m.identity(paths['OLD_AUDITOR']),source_bindings=[dict(original=m.identity(paths['OLD_AUDITOR']),frozen=m.identity(paths['OLD_AUDITOR']))],
        output_root=str(paths['OLD_OUTPUT']),maximum_output_bytes=16*1024**2,
        additional_retention_roots=[str(common)],additional_ancillary_roots=[str(common)],additional_summary_roots=[],
        software_qualification=put(common/'old_qualification.json',dict(status='PASS')),
        source_adopted=False,fitting_authorized=False,model_fits_started=0)
    put(paths['OLD_AUTH'],base);monkeypatch.setattr(m,'OLD_AUTH_SHA',m.identity(paths['OLD_AUTH'])['sha256'])
    roots=[str(common),str(common.parent/'common_input_qualification_20261209_r01'),str(oldroot),str(root)]
    fresh=dict(base,auditor=m.identity(paths['NEW_AUDITOR']),source_bindings=[dict(original=m.identity(paths['NEW_AUDITOR']),frozen=m.identity(paths['NEW_AUDITOR']))],
        output_root=str(paths['NEW_OUTPUT']),maximum_output_bytes=2*1024**2,
        additional_retention_roots=roots,additional_ancillary_roots=roots)
    put(paths['NEW_AUTH'],fresh)
    flags=dict(source_adopted=False,fitting_authorized=False,model_fits_started=0,network_requests=0)
    old_assessment=dict(status='HOLD',numerical_terminal_accepted=False,ledger_before=ledger,
        independent_accounting=dict(counters=window['counters']),reason=dict(type='Hold',message='Window and generation scopes differ'),**flags)
    oldref=put(paths['OLD_OUTPUT']/'assessment.json',old_assessment)
    old_completion=put(paths['OLD_OUTPUT']/'completion.json',dict(status='HOLD',numerical_terminal_accepted=False,assessment=oldref,**flags))
    test=common/'test.py';test.write_text('# bound test\n')
    log=common/'test.log';log.write_text('68 passed\n')
    qualification=put(root/'new_qualification.json',dict(kind='gefs_order_reconciliation_software_qualification_v1',
        status='PASS',source=m.identity(paths['NEW_AUDITOR']),allowed_AST_changes=['completed_origin_scope_proof','terminal_receipts'],
        network_requests=0,model_fits_started=0,original_cases=52,added_regression_cases=16,cases_passed=68,
        test=m.identity(test),output=m.identity(log)))
    fresh.update(reconciliation_parent_authorization=m.identity(paths['OLD_AUTH']),
        reconciliation_parent_completion=old_completion,reconciliation_change='completed_origins_order_only_with_checked_unique_origin_identities',
        software_qualification=qualification)
    put(paths['NEW_AUTH'],fresh)
    new_assessment=dict(status='PASS',numerical_terminal_accepted=True,ledger_before=ledger,ledger_after=ledger,
        independent_accounting=old_assessment['independent_accounting'],registered_scope_complete=False,
        terminal_receipts=dict(generation=gref,completion_scope_proof=m.independent_origin_proof(window['completed_origins'],generation['completed_origins'])),
        actual_replay=dict(status='passed',ledger_prefix=ledger,network_requests=0,model_fits_started=0),**flags)
    newref=put(paths['NEW_OUTPUT']/'assessment.json',new_assessment)
    completion=dict(kind='gefs_mean_terminal_audit_completion',status='PASS',numerical_terminal_accepted=True,
        assessment=newref,registered_scope_complete=False,**flags)
    put(paths['NEW_OUTPUT']/'completion.json',completion)
    return SimpleNamespace(paths=paths,runtime=runtime,ledger=ledger,window=window,generation=generation,
        old_auth=base,new_auth=fresh,old_assessment=old_assessment,new_assessment=new_assessment,completion=completion)


def update_new(c):
    c.completion['assessment']=put(c.paths['NEW_OUTPUT']/'assessment.json',c.new_assessment)
    put(c.paths['NEW_OUTPUT']/'completion.json',c.completion)


def test_real_auditor_diff_is_limited_to_the_reviewed_order_correction():
    m.assert_only_order_correction(m.OLD_AUDITOR,P.with_name('audit_gefs_mean_terminal.py'))


def test_certificate_requires_real_numerical_pass_and_preserves_original_hold(tmp_path,monkeypatch):
    c=case(tmp_path,monkeypatch);before=m.identity(c.paths['OLD_OUTPUT']/'assessment.json')
    certificate=m.make_certificate()
    assert certificate['origin_scope_proof']['origin_count']==2
    assert certificate['origin_scope_proof']['serialized_order_differed']
    assert not certificate['registered_scope_complete']and certificate['network_requests']==0
    assert certificate['parent_ledger']==c.ledger and not certificate['source_edition_and_publication_acceptance']
    assert m.identity(c.paths['OLD_OUTPUT']/'assessment.json')==before


def test_large_generation_receipt_has_exact_scoped_bound_not_generic_json_exemption(tmp_path,monkeypatch):
    c=case(tmp_path,monkeypatch);c.generation['task_diagnostics']='x'*(2*1024**2)
    path=c.runtime/'campaign_receipt.json';path.write_text(json.dumps(c.generation))
    ref=m.identity(path,8*1024**2);put(c.runtime/'GENERATION_CLOSED.json',dict(receipt=ref))
    c.new_assessment['terminal_receipts']['generation']=ref;update_new(c)
    assert m.make_certificate()['native_generation']==ref
    with pytest.raises(ValueError,match='Bounded evidence'):m.read(path)
    c.new_assessment['terminal_receipts']['generation']['bytes']=8*1024**2+1;update_new(c)
    with pytest.raises(ValueError,match='bounded generation'):m.make_certificate()


@pytest.mark.parametrize('change',['old_reason','new_hold','new_network','new_fits','replay_missing','scope','accounting','resource_failure'])
def test_non_order_problem_or_incomplete_reaudit_cannot_bridge(tmp_path,monkeypatch,change):
    c=case(tmp_path,monkeypatch)
    if change=='old_reason':
        c.old_assessment['reason']['message']='another failure'
        r=put(c.paths['OLD_OUTPUT']/'assessment.json',c.old_assessment)
        old=m.read(c.paths['OLD_OUTPUT']/'completion.json');old['assessment']=r;put(c.paths['OLD_OUTPUT']/'completion.json',old)
    elif change=='new_hold':c.new_assessment['status']='HOLD'
    elif change=='new_network':c.new_assessment['network_requests']=1
    elif change=='new_fits':c.new_assessment['fitting_authorized']=True
    elif change=='replay_missing':c.new_assessment['actual_replay']['status']='not_run'
    elif change=='scope':c.completion['registered_scope_complete']=True
    elif change=='accounting':c.new_assessment['independent_accounting']=dict(other=1)
    else:put(c.paths['NEW_OUTPUT']/'resource_failure.json',dict(status='HOLD'))
    update_new(c)
    with pytest.raises((ValueError,KeyError)):m.make_certificate()


@pytest.mark.parametrize('change',['clock','flag','roots','extra_source_change'])
def test_unchanged_authority_and_unrelated_source_are_strict(tmp_path,monkeypatch,change):
    c=case(tmp_path,monkeypatch)
    if change=='clock':c.new_auth['audit_until_utc']='2027-01-01T00:00:00Z'
    elif change=='flag':c.new_auth['fitting_authorized']=True
    elif change=='roots':c.new_auth['additional_ancillary_roots'].remove(str(m.OLDROOT))
    else:c.paths['NEW_AUDITOR'].write_text(c.paths['NEW_AUDITOR'].read_text().replace('return False','return True',1))
    put(c.paths['NEW_AUTH'],c.new_auth)
    with pytest.raises(ValueError):m.make_certificate()


@pytest.mark.parametrize('change',['duplicate','wrongkey','changed_ref','missing'])
def test_independent_keyed_reference_proof_refuses_all_but_order(tmp_path,monkeypatch,change):
    c=case(tmp_path,monkeypatch);a=copy.deepcopy(c.window['completed_origins']);b=copy.deepcopy(c.generation['completed_origins'])
    if change=='duplicate':b.append(b[0])
    elif change=='wrongkey':a['2021-01-24']=a.pop('2021-01-23')
    elif change=='changed_ref':b[0]['sha256']='0'*64
    else:b.pop()
    with pytest.raises(ValueError):m.independent_origin_proof(a,b)


def test_cached_certificate_invalidates_changed_native_completion(tmp_path,monkeypatch):
    c=case(tmp_path,monkeypatch);ref=put(m.ROOT/'certificate.json',m.make_certificate())
    assert m.validate_certificate(ref)['parent_ledger']==c.ledger
    child=Path(next(iter(c.window['completed_origins'].values()))['path'])
    child.write_text(child.read_text().replace('complete','changed_'))
    with pytest.raises(ValueError):m.validate_certificate(ref)


def test_same_length_ledger_change_is_detected_without_unbounded_read(tmp_path,monkeypatch):
    c=case(tmp_path,monkeypatch);m.make_certificate()
    path=Path(c.ledger['path']);value=path.read_bytes();path.write_bytes(b'X'+value[1:])
    with pytest.raises(ValueError,match='ledger bytes'):m.make_certificate()


def test_bridge_cache_force_and_evidence_tamper(tmp_path,monkeypatch):
    c=case(tmp_path,monkeypatch);ref=put(m.ROOT/'certificate.json',m.make_certificate())
    assert m.validate_certificate(ref)==m.validate_certificate(ref,force_deep=True)
    c.new_assessment['network_requests']=1;update_new(c)
    with pytest.raises(ValueError):m.validate_certificate(ref)


def test_resource_adapter_keeps_actual_closure_checks_and_adds_four_roots(tmp_path,monkeypatch):
    c=case(tmp_path,monkeypatch);ref=put(m.ROOT/'certificate.json',m.make_certificate())
    resource=m.ROOT/'oldresource.py';resource.write_text('# Bound private adapter fixture\n')
    monkeypatch.setattr(m,'OLD_RESOURCE',resource);monkeypatch.setattr(m,'OLD_RESOURCE_SHA',m.identity(resource)['sha256'])
    calls=[];corrected=object()
    old=SimpleNamespace(resource_profile=lambda a,e,common:dict(additional_retention_roots=[str(common),str(e)],additional_ancillary_roots=[str(common),str(e)]))
    def verify(auth,manifest,auditor,force_deep=False):calls.append((auditor,force_deep));return dict(closed_and_settled=True)
    def snapshot(root,force_deep=False):return dict(profile=old.resource_profile({},root,m.COMMON),state=old.verified_future_state({},None,None,force_deep=force_deep))
    old.verified_future_state=verify;old.resource_snapshot=snapshot
    monkeypatch.setattr(m,'module',lambda path,name:old if Path(path)==resource else corrected)
    adapted=m.resource_adapter(ref);result=adapted.resource_snapshot(m.ROOT,force_deep=True)
    assert calls==[(corrected,True)]and result['numerical_acceptance']==m.identity(m.NEW_OUTPUT/'completion.json')
    assert {str(m.COMMON),str(m.OLDROOT),str(m.ROOT)}<=set(result['profile']['additional_ancillary_roots'])
    assert {str(m.COMMON),str(m.OLDROOT),str(m.ROOT)}<=set(result['extra_roots'])


def supervisor_case(tmp_path,monkeypatch):
    old=tmp_path/'old';old.mkdir();monkeypatch.setattr(m,'OLDROOT',old)
    source=old/'source.py';source.write_text('# Original frozen waiting supervisor\n')
    auth=dict(runtime=str(old),source=m.identity(source),until_utc='2026-12-11T20:00:00Z',review_utc='2026-12-11T16:00:00Z')
    aref=put(old/'authorization.json',auth)
    launch=dict(pid=9,command=['python',str(source)],source=m.identity(source),authorization=aref)
    lref=put(old/'launch.json',launch)
    monkeypatch.setattr(m,'OLD_LAUNCH_SHA',lref['sha256']);monkeypatch.setattr(m,'OLD_SUPERVISOR_AUTH_SHA',aref['sha256'])
    put(old/'status.json',dict(tasks={n:dict(status='WAITING_DEPENDENCIES')for n in('nwm','usgs','metadata')}))
    (old/'.owner.lock').touch();monkeypatch.setattr(m,'process_state',lambda p,c:dict(pid=p,alive=False,identity='ABSENT'))
    return old


def test_zero_supervisor_handoff_requires_stopped_owner_and_no_packet(tmp_path,monkeypatch):
    old=supervisor_case(tmp_path,monkeypatch)
    proof=m.zero_supervisor_handoff();assert proof['owner_lock_free']and not proof['new_attempt_allowance']
    (old/'nwm.started').touch()
    with pytest.raises(ValueError,match='launched packet'):m.zero_supervisor_handoff()


def test_live_or_uncertain_original_supervisor_cannot_be_superseded(tmp_path,monkeypatch):
    supervisor_case(tmp_path,monkeypatch)
    for state in(True,None):
        monkeypatch.setattr(m,'process_state',lambda p,c:dict(pid=p,alive=state))
        with pytest.raises(ValueError,match='stopped'):m.zero_supervisor_handoff()


def test_retained_supervisor_handoff_allows_new_packet_outputs_not_new_old_owner(tmp_path,monkeypatch):
    old=supervisor_case(tmp_path,monkeypatch)
    ref=put(tmp_path/'retirement.json',m.zero_supervisor_handoff())
    (old/'nwm_headers_r01').mkdir();(old/'nwm_headers_r01/requests.jsonl').write_text('new authorized packet\n')
    (old/'usgs_month_r01').mkdir();(old/'usgs_month.used.json').write_text('{}')
    assert m.validate_supervisor_handoff(ref)['launch']==m.identity(old/'launch.json')
    with pytest.raises(ValueError,match='launched packet'):m.zero_supervisor_handoff()
    (old/'metadata.started').touch()
    with pytest.raises(ValueError,match='launch marker'):m.validate_supervisor_handoff(ref)


def test_retained_supervisor_handoff_refuses_changed_initial_evidence(tmp_path,monkeypatch):
    old=supervisor_case(tmp_path,monkeypatch);ref=put(tmp_path/'retirement.json',m.zero_supervisor_handoff())
    (old/'status.json').write_text('{}')
    with pytest.raises(ValueError,match='evidence changed'):m.validate_supervisor_handoff(ref)


def test_retained_supervisor_handoff_refuses_reactivated_pid(tmp_path,monkeypatch):
    supervisor_case(tmp_path,monkeypatch);ref=put(tmp_path/'retirement.json',m.zero_supervisor_handoff())
    monkeypatch.setattr(m,'process_state',lambda p,c:dict(pid=p,alive=True))
    with pytest.raises(ValueError,match='remain stopped'):m.validate_supervisor_handoff(ref)


def test_closed_zero_metadata_hold_can_handoff_before_old_expiry(tmp_path,monkeypatch):
    root=tmp_path/'inventory';watch=root/'watch_r02';watch.mkdir(parents=True)
    source=root/'watcher.py';source.write_text('# frozen\n');controller=root/'controller.py';controller.write_text('# frozen controller\n')
    a=dict(watcher=m.identity(source),controller=m.identity(controller),python_executable='python',
        inventory_root=str(root),watch_root=str(watch),wait_until_utc='2099-01-01T00:00:00Z')
    ar=put(root/'authorization.json',a);lr=put(root/'launch.json',dict(pid=9,authorization=ar,watcher=a['watcher']))
    put(watch/'receipt.json',dict(status='HOLD',reason=dict(message='Parent terminal audit did not pass'),model_fits_started=0,native_GRIB_GETs=0,source_adopted=False))
    monkeypatch.setattr(m,'process_state',lambda p,c:dict(pid=p,alive=False))
    result=m.zero_metadata_waiter_handoff(ar,lr)
    assert not result['old_deadline_rewritten']and result['additional_attempts_granted']==0
    (root/'run=pilot').mkdir()
    with pytest.raises(ValueError,match='acquisition'):m.zero_metadata_waiter_handoff(ar,lr)


def test_absent_process_is_false_and_unknown_pid_is_never_guessed():
    assert m.process_state(2147483647,['known'])['alive']is False
    with pytest.raises(ValueError):m.process_state(True,['known'])
