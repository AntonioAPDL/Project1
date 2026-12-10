#!/usr/bin/env python3
"""Versioned bridge from the preserved order-sensitive HOLD to a fresh audit.

This module never acquires, signals, rewrites an authority or grants a model
input release. Only an actual r02 numerical PASS can qualify the adapter.
"""
import ast
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
COMMON=BASE/'common_input_release_20261209_r01'
OLDROOT=BASE/'overnight_input_preparation_20261210_r01'
ROOT=BASE/'terminal_reconciliation_20261210_r01'
OLD_AUDITOR=COMMON/'terminal_audit_source_r01.py'
OLD_SHA='f70419daf59ac064f5b5d9b5f3fd3e1cbe1eb3a792c6424e04f071ca60c75815'
OLD_AUTH=COMMON/'terminal_audit_authorization.r01.json'
OLD_AUTH_SHA='c9d108187c30d129d8275ddb42d9f1edce1afd77ea9b8bc0112a16cf438e9a06'
NEW_AUDITOR=ROOT/'sources/audit_gefs_mean_terminal.py'
NEW_AUTH=ROOT/'terminal_audit_authorization.r02.json'
OLD_OUTPUT=COMMON/'terminal_audit_r01'
NEW_OUTPUT=ROOT/'terminal_audit_r02'
OLD_RESOURCE=OLDROOT/'sources/audit_overnight_source_resources.py'
OLD_RESOURCE_SHA='b0d8c5410d36605debec76152a8a99a65fa33974d51e9ba33051d40ac3c97a8d'
OLD_LAUNCH_SHA='c534a7e41246c180afba7f4bf9effe3076e8035418e38facddaee19720400af7'
OLD_SUPERVISOR_AUTH_SHA='ade46afa08d937acc8751bc38fa1198b5222bdd31b5d0e48695eff87134d9374'
FLAGS=dict(network_requests=0,model_fits_started=0,source_adopted=False,
    fitting_authorized=False,input_release_promoted=False,reference_results_modified=False,
    existing_authorities_modified=False,existing_ledgers_modified=False,processes_signalled=0)
_CERT_CACHE={}
_LEDGER_CACHE={}


def require(ok,message):
    if not ok:raise ValueError(message)


def raw(path,maximum=2*1024**2):
    p=Path(path);require(p.is_file() and not p.is_symlink(),'Regular bound evidence required')
    with p.open('rb') as f:value=f.read(maximum+1)
    require(len(value)<=maximum,'Bounded evidence read exceeded')
    return value


def identity(path,maximum=2*1024**2):
    p=Path(path);value=raw(p,maximum)
    return dict(path=str(p.resolve()),bytes=len(value),sha256=hashlib.sha256(value).hexdigest())


def checked(ref,maximum=2*1024**2):
    require(identity(ref['path'],maximum)==ref,'Bound bridge evidence changed')
    return Path(ref['path'])


def read(path,maximum=2*1024**2):return json.loads(raw(path,maximum))
def aware(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00'))
    require(d.tzinfo is not None,'Aware timestamp required')
    return d.astimezone(timezone.utc)


def stamp(path):
    p=Path(path);require(p.is_file() and not p.is_symlink(),'Regular stable bridge evidence required')
    s=p.stat();return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)


def checked_closed_ledger(ref):
    before=stamp(ref['path']);require(before[2]==ref['bytes']and ref['bytes']<=128*1024**2,'Closed ledger size differs')
    key=(ref['path'],ref['bytes'],ref['sha256'])
    if _LEDGER_CACHE.get(key)!=before:
        digest=hashlib.sha256();count=0
        with Path(ref['path']).open('rb')as stream:
            while True:
                block=stream.read(65536)
                if not block:break
                count+=len(block);require(count<=ref['bytes'],'Closed ledger grew during verification');digest.update(block)
        require(count==ref['bytes']and digest.hexdigest()==ref['sha256']and stamp(ref['path'])==before,'Closed ledger bytes changed')
        _LEDGER_CACHE[key]=before
    return before


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m;spec.loader.exec_module(m);return m


def process_state(pid,command):
    require(type(pid)is int and pid>0 and command and all(isinstance(v,str)for v in command),'Exact original PID/command required')
    p=Path('/proc')/str(pid)
    if not p.exists():return dict(pid=pid,alive=False,identity='ABSENT')
    try:
        value=raw(p/'cmdline',16384).rstrip(b'\0').split(b'\0')
        text=raw(p/'stat',16384).decode();state=text[text.rfind(')')+2:].split()[0]
        matching=value==[v.encode()for v in command]
        return dict(pid=pid,alive=matching and state!='Z',identity='MATCH'if matching else'PID_REUSED',state=state)
    except (FileNotFoundError,ProcessLookupError):return dict(pid=pid,alive=False,identity='ABSENT')
    except (OSError,ValueError,IndexError,UnicodeError):return dict(pid=pid,alive=None,identity='UNKNOWN')


def assert_only_order_correction(old_path,new_path):
    """All unchanged top-level code must remain identical as Python syntax."""
    old,new=[ast.parse(raw(p),filename=str(p))for p in(old_path,new_path)]
    allowed={'terminal_receipts','completed_origin_scope_proof'}
    def rest(tree):return ast.dump(ast.Module(body=[n for n in tree.body if not(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))and n.name in allowed)],type_ignores=[]),include_attributes=False)
    require(rest(old)==rest(new),'Audit changed outside the reviewed completion-order correction')
    names=[n.name for n in new.body if isinstance(n,ast.FunctionDef)]
    require(names.count('completed_origin_scope_proof')==names.count('terminal_receipts')==1,'Exact corrected audit functions required')


def authority_correspondence(old,new):
    changed={'auditor','source_bindings','output_root','maximum_output_bytes',
        'additional_retention_roots','additional_ancillary_roots','additional_summary_roots','software_qualification'}
    added={'reconciliation_parent_authorization','reconciliation_parent_completion','reconciliation_change'}
    require(set(new)-set(old)==added and not set(old)-set(new)and all(old[k]==new[k]for k in old if k not in changed),
            'Re-audit cannot change parents, clocks, ledgers, limits or scientific authority')
    require(new['reconciliation_parent_authorization']==identity(OLD_AUTH)and
        new['reconciliation_parent_completion']==identity(OLD_OUTPUT/'completion.json')and
        new['reconciliation_change']=='completed_origins_order_only_with_checked_unique_origin_identities',
        'Exact preserved reconciliation parents/change required')
    checked(old['software_qualification'])
    qualification=read(checked(new['software_qualification']))
    require(qualification['kind']=='gefs_order_reconciliation_software_qualification_v1'and
        qualification['status']=='PASS'and qualification['source']==identity(NEW_AUDITOR)and
        set(qualification['allowed_AST_changes'])=={'completed_origin_scope_proof','terminal_receipts'}and
        qualification['network_requests']==qualification['model_fits_started']==0 and
        qualification['original_cases']==52 and qualification['added_regression_cases']>=16 and
        qualification['cases_passed']==qualification['original_cases']+qualification['added_regression_cases'],
        'Bound corrected-auditor software qualification required')
    checked(qualification['test']);checked(qualification['output'])
    require(new['auditor']==identity(NEW_AUDITOR) and new['output_root']==str(NEW_OUTPUT) and
        new['maximum_output_bytes']==2*1024**2,'Exact bounded r02 output/auditor required')
    required={str(COMMON),str(COMMON.parent/'common_input_qualification_20261209_r01'),str(OLDROOT),str(ROOT)}
    for key in('additional_retention_roots','additional_ancillary_roots'):
        require(set(old[key])<=set(new[key]) and required<=set(new[key]),'Every old and new preparation root must count')
    require(set(old['additional_summary_roots'])<=set(new['additional_summary_roots']),'Summary obligations cannot be dropped')
    original={(r['original']['path'],r['original']['sha256'])for r in old['source_bindings']if r['frozen']!=old['auditor']}
    replacement={(r['original']['path'],r['original']['sha256'])for r in new['source_bindings']if r['frozen']!=new['auditor']}
    require(original==replacement,'Unrelated source closure changed')
    for row in new['source_bindings']:
        checked(row['original']);checked(row['frozen'])
        require(row['original']['sha256']==row['frozen']['sha256']and row['original']['bytes']==row['frozen']['bytes'],'New frozen source is not an exact copy')
    require(any(r['frozen']==new['auditor']for r in new['source_bindings']),'Actual r02 auditor must be source-bound')


def independent_origin_proof(window,generation):
    """Independent checked-reference map, with no reference to list positions."""
    require(isinstance(window,dict)and isinstance(generation,list),'Native completion map/list required')
    maps=[]
    for named,values in((True,list(window.items())),(False,[(None,r)for r in generation])):
        found={}
        for key,ref in values:
            require(isinstance(ref,dict)and set(ref)=={'path','bytes','sha256'},'Complete exact reference required')
            item=read(checked(ref));origin=item.get('origin')
            require(isinstance(origin,str)and re.fullmatch(r'\d{4}-\d{2}-\d{2}',origin)and item.get('status')=='complete','Checked completion origin/status missing')
            datetime.strptime(origin,'%Y-%m-%d')
            require((not named or key==origin)and origin not in found,'Relabelled or duplicate complete origin')
            found[origin]=ref
        maps.append(found)
    require(maps[0]==maps[1],'Native origin-keyed references disagree')
    return dict(kind='checked_origin_identity_equivalence_v1',origin_count=len(maps[0]),origins=sorted(maps[0]),
        identity_map_sha256=hashlib.sha256(json.dumps(maps[0],sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        serialized_order_differed=generation!=list(window.values()),numerical_validation_performed=False)


def make_certificate():
    """Read-only construction, permitted only after the actual frozen r02 PASS."""
    require(identity(OLD_AUDITOR)['sha256']==OLD_SHA and identity(OLD_AUTH)['sha256']==OLD_AUTH_SHA,'Original frozen audit authority changed')
    assert_only_order_correction(OLD_AUDITOR,NEW_AUDITOR)
    old_auth,new_auth=read(OLD_AUTH),read(NEW_AUTH)
    authority_correspondence(old_auth,new_auth)
    old_completion=read(OLD_OUTPUT/'completion.json');old_assessment=read(checked(old_completion['assessment']))
    new_completion=read(NEW_OUTPUT/'completion.json');new_assessment=read(checked(new_completion['assessment']))
    require(old_completion['status']=='HOLD'and old_completion['numerical_terminal_accepted']is False and
        old_assessment['reason']==dict(type='Hold',message='Window and generation scopes differ'),
        'Only the preserved observed order-sensitive HOLD is bridged')
    for value in(new_completion,new_assessment):
        require(value['status']=='PASS'and value['numerical_terminal_accepted']is True and
            value['source_adopted']is False and value['fitting_authorized']is False and
            value['model_fits_started']==value['network_requests']==0,'Actual offline numerical re-audit PASS required')
    require(new_completion['kind']=='gefs_mean_terminal_audit_completion'and
        new_completion['assessment']['path']==str(NEW_OUTPUT/'assessment.json')and
        not(NEW_OUTPUT/'resource_failure.json').exists(),'Atomic bounded r02 completion required')
    ledger=new_assessment['ledger_after']
    require(new_assessment['ledger_before']==ledger==old_assessment['ledger_before']and
        new_assessment['independent_accounting']==old_assessment['independent_accounting'],
        'New acceptance cannot change ledger bytes or accounting')
    # The original resource module independently hashes this stopped large
    # ledger once and checks its locks. Do not repeat that hash every heartbeat.
    require(ledger['path']==str(Path(new_auth['runtime'])/'requests.jsonl'),'Wrong closed parent ledger path')
    checked_closed_ledger(ledger)
    runtime=Path(new_auth['runtime']);window=runtime/'windows'/new_auth['active_window_id']/'receipt.json'
    generation=runtime/'campaign_receipt.json';closed=runtime/'GENERATION_CLOSED.json'
    generation_ref=new_assessment['terminal_receipts']['generation']
    require(generation_ref['path']==str(generation)and generation_ref['bytes']<=8*1024**2,
        'Exact bounded generation receipt required')
    checked(generation_ref,8*1024**2)
    w,g=read(window),read(generation,8*1024**2)
    require(all(g.get(k)==v for k,v in w.items()if k not in('kind','completed_origins'))and
        read(closed)['receipt']==generation_ref and g['ledger']==ledger and g['closed']is True,
        'Native generation differs beyond completion serialization order')
    proof=independent_origin_proof(w['completed_origins'],g['completed_origins'])
    require(new_assessment['terminal_receipts']['completion_scope_proof']==proof,'Independent keyed-reference proof differs')
    replay=new_assessment['actual_replay']
    require(replay['ledger_prefix']==ledger and replay['status']=='passed'and
        replay['network_requests']==replay['model_fits_started']==0,'Actual native replay is missing')
    require(new_assessment['registered_scope_complete']==new_completion['registered_scope_complete'], 'r02 scope disagrees')
    return dict(kind='gefs_order_only_acceptance_bridge_v1',root_review_approved=True,
        old_auditor=identity(OLD_AUDITOR),new_auditor=identity(NEW_AUDITOR),
        old_authorization=identity(OLD_AUTH),new_authorization=identity(NEW_AUTH),
        new_software_qualification=new_auth['software_qualification'],
        old_completion=identity(OLD_OUTPUT/'completion.json'),old_assessment=old_completion['assessment'],
        new_completion=identity(NEW_OUTPUT/'completion.json'),new_assessment=new_completion['assessment'],
        parent_ledger=ledger,parent_ledger_stat=list(stamp(ledger['path'])),
        native_window=identity(window),native_generation=generation_ref,native_generation_closed=identity(closed),
        origin_scope_proof=proof,registered_scope_complete=new_completion['registered_scope_complete'],
        covered_change='completed_origins_serialization_order_only',
        source_edition_and_publication_acceptance=False,**FLAGS)


def validate_certificate(ref,*,force_deep=False):
    path=checked(ref);value=read(path)
    require(value['kind']=='gefs_order_only_acceptance_bridge_v1'and value['root_review_approved']is True and
        value['covered_change']=='completed_origins_serialization_order_only','Exact order-only bridge required')
    for key,expected in FLAGS.items():require(value.get(key)==expected,'Bridge exceeds preparation authority')
    evidence=[value[k]for k in('old_auditor','new_auditor','old_authorization','new_authorization',
        'old_completion','old_assessment','new_completion','new_assessment','new_software_qualification',
        'native_window','native_generation','native_generation_closed')]
    stamps=[(r['path'],stamp(r['path']))for r in evidence]
    window=read(value['native_window']['path'])
    stamps.extend((r['path'],stamp(r['path']))for r in window['completed_origins'].values())
    require(list(stamp(value['parent_ledger']['path']))==value['parent_ledger_stat'],'Closed parent ledger stamp changed')
    key=(ref['path'],ref['sha256']);cached=_CERT_CACHE.get(key)
    if force_deep or not cached or cached!=stamps:
        require(value==make_certificate(),'Bridge certificate differs from independently checked actual re-audit')
        _CERT_CACHE[key]=stamps
    return value


def resource_adapter(certificate_ref):
    """Fresh private resource module; old source/authority objects stay untouched."""
    certificate=validate_certificate(certificate_ref)
    require(identity(OLD_RESOURCE)['sha256']==OLD_RESOURCE_SHA,'Original frozen admission module changed')
    m=module(OLD_RESOURCE,'_order_bridge_private_resources')
    corrected=module(checked(certificate['new_auditor']),'_order_bridge_corrected_auditor')
    original_verify=m.verified_future_state;original_profile=m.resource_profile;original_snapshot=m.resource_snapshot
    m.EXTRA_ROOT=ROOT
    def profile(auth,extra_root,common=COMMON):
        result=original_profile(auth,extra_root,common)
        for field in('additional_retention_roots','additional_ancillary_roots'):
            result[field]=sorted(set(result[field]+[str(OLDROOT),str(ROOT)]))
        return result
    def verify(auth,manifest,auditor,force_deep=False):
        validate_certificate(certificate_ref,force_deep=force_deep)
        return original_verify(auth,manifest,corrected,force_deep=force_deep)
    m.resource_profile=profile;m.verified_future_state=verify
    def snapshot(extra_root,*,force_deep=False):
        require(Path(extra_root)==ROOT,'Exact versioned bridge preparation root required')
        proof=validate_certificate(certificate_ref,force_deep=force_deep)
        result=original_snapshot(extra_root,force_deep=force_deep)
        result['extra_roots']=sorted(set(result.get('extra_roots',[])+[str(COMMON),str(OLDROOT),str(ROOT)]))
        result.update(order_only_bridge=certificate_ref,original_frozen_resource_source=identity(OLD_RESOURCE),
            corrected_auditor=proof['new_auditor'],numerical_acceptance=proof['new_completion'],
            original_failed_audit_preserved=proof['old_completion'])
        return result
    m.resource_snapshot=snapshot
    return m


def owner_lock_free(root):
    path=Path(root)/'.owner.lock'
    require(path.is_file(),'Original owner lock must exist')
    with path.open('rb') as stream:
        try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB);return True
        except BlockingIOError:return False


def zero_supervisor_handoff():
    """Proof only; root must separately stop the exact zero-request old owner."""
    launch_ref=identity(OLDROOT/'launch.json');launch=read(launch_ref['path'])
    auth_ref=identity(OLDROOT/'authorization.json');auth=read(auth_ref['path'])
    require(launch_ref['sha256']==OLD_LAUNCH_SHA and auth_ref['sha256']==OLD_SUPERVISOR_AUTH_SHA,
        'Exact original zero-request supervisor authority required')
    require(launch['authorization']==auth_ref and launch['source']==auth['source']and launch['source']==identity(launch['source']['path'])and
        auth['runtime']==str(OLDROOT),'Original supervisor source/authority linkage changed')
    process=process_state(launch['pid'],launch['command'])
    require(process['alive']is False and owner_lock_free(OLDROOT),'Old supervisor must be stopped and its owner lock released')
    status_ref=identity(OLDROOT/'status.json');status=read(status_ref['path'])
    require(set(status['tasks'])=={'nwm','usgs','metadata'}and
        all(v['status']=='WAITING_DEPENDENCIES'for v in status['tasks'].values()),'Only a wholly unlaunched supervisor can be superseded')
    prohibited=[OLDROOT/name for name in('nwm.started','usgs.started','metadata.started','nwm.child.log','usgs.child.log','metadata_handoff_r01')]
    prohibited += [OLDROOT/'nwm_headers_r01'/name for name in('network.used.json','requests.jsonl','receipt.json')]
    prohibited += [OLDROOT/'usgs_month_r01',OLDROOT/'usgs_month.used.json']
    require(not any(p.exists()for p in prohibited),'Any launched packet requires scoped accounting, not zero-acquisition supersession')
    return dict(kind='overnight_supervisor_zero_acquisition_handoff_v1',root_review_approved=True,
        launch=launch_ref,authorization=auth_ref,status=status_ref,stopped_process=process,
        owner_lock_free=True,new_attempt_allowance=False,packet_approvals_preserved=True,
        old_until_utc=auth['until_utc'],old_review_utc=auth['review_utc'],**FLAGS)


def validate_supervisor_handoff(ref):
    """Validate the immutable retirement proof after separately approved pilots.

    Initial zero-acquisition is a historical assertion in the retained proof.
    New packet outputs do not recreate the retired supervisor or invalidate that
    assertion. Its own launch, authority, source, status and markers stay fixed.
    """
    proof=read(checked(ref))
    require(proof.get('kind')=='overnight_supervisor_zero_acquisition_handoff_v1'and
        proof.get('root_review_approved')is True and proof.get('new_attempt_allowance')is False and
        proof.get('packet_approvals_preserved')is True and proof.get('owner_lock_free')is True and
        all(proof.get(k)==v for k,v in FLAGS.items()),'Exact retained zero-acquisition handoff required')
    launch_ref=identity(OLDROOT/'launch.json');auth_ref=identity(OLDROOT/'authorization.json')
    require(launch_ref['sha256']==OLD_LAUNCH_SHA and auth_ref['sha256']==OLD_SUPERVISOR_AUTH_SHA and
        proof['launch']==launch_ref and proof['authorization']==auth_ref and
        proof['status']==identity(OLDROOT/'status.json'),'Retired supervisor evidence changed')
    launch=read(checked(launch_ref));auth=read(checked(auth_ref));status=read(checked(proof['status']))
    require(launch['authorization']==auth_ref and launch['source']==auth['source']and
        launch['source']==identity(launch['source']['path'])and auth['runtime']==str(OLDROOT),
        'Retired supervisor source/authority linkage changed')
    require(set(status['tasks'])=={'nwm','usgs','metadata'}and
        all(v['status']=='WAITING_DEPENDENCIES'for v in status['tasks'].values())and
        proof['old_until_utc']==auth['until_utc']and proof['old_review_utc']==auth['review_utc'],
        'Retired supervisor scope/deadline changed')
    process=process_state(launch['pid'],launch['command'])
    require(proof['stopped_process']['pid']==launch['pid']and proof['stopped_process']['alive']is False and
        process['alive']is False and owner_lock_free(OLDROOT),'Retired supervisor must remain stopped with its owner lock free')
    markers=[OLDROOT/name for name in('nwm.started','usgs.started','metadata.started','nwm.child.log','usgs.child.log','metadata_handoff_r01')]
    require(not any(p.exists()for p in markers),'Retired supervisor acquired a new launch marker')
    return proof


def zero_metadata_waiter_handoff(authority_ref,launch_ref):
    """A closed zero-acquisition HOLD may be superseded before its old expiry."""
    a=read(checked(authority_ref));launch=read(checked(launch_ref))
    require(launch['authorization']==authority_ref and launch['watcher']==a['watcher'],'Exact closed metadata waiter linkage required')
    checked(a['watcher']);checked(a['controller'])
    command=[a['python_executable'],'-B',a['watcher']['path'],'--authorization',authority_ref['path']]
    process=process_state(launch['pid'],command)
    require(process['alive']is False,'Old metadata waiter must be stopped')
    inventory=Path(a['inventory_root']);watch=Path(a['watch_root'])
    require(not list(inventory.glob('run=*'))and not list(inventory.rglob('requests.jsonl'))and
        not list(inventory.glob('watch_*/pilot_authorization.json'))and
        not list(inventory.glob('watch_*/inventory_authorization.json')),'Existing historical acquisition cannot be superseded as zero')
    receipt_ref=identity(watch/'receipt.json');receipt=read(receipt_ref['path'])
    require(receipt['status']=='HOLD'and receipt['reason']['message']=='Parent terminal audit did not pass'and
        receipt['model_fits_started']==receipt['native_GRIB_GETs']==0 and receipt['source_adopted']is False,
        'Exact observed closed zero-acquisition HOLD required')
    return dict(kind='rolling_metadata_closed_zero_acquisition_handoff_v1',root_review_approved=True,
        authorization=authority_ref,launch=launch_ref,receipt=receipt_ref,stopped_process=process,
        old_wait_until_utc=a['wait_until_utc'],old_deadline_rewritten=False,
        new_controller_may_wait_under_separate_finite_authority=True,
        prior_requests_preserved=True,additional_attempts_granted=0,**FLAGS)
