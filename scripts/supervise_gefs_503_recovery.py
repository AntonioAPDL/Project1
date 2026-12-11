#!/usr/bin/env python3
"""Finite private-/tmp bootstrap; acquisition starts only after full admission."""
from datetime import datetime, timezone
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import selectors
import subprocess
import sys
import time

sys.dont_write_bytecode = True
BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = BASE/'gefs_503_index_recovery_20261210_r01'
LATEST = datetime(2026,12,11,12,tzinfo=timezone.utc)
REVIEW = datetime(2026,12,11,16,tzinfo=timezone.utc)
EXPIRY = datetime(2026,12,11,20,tzinfo=timezone.utc)
TOTAL = 1024**2
FILE_LIMIT = 256*1024
RESERVE = 16384
POLL = 300
RESOURCE_HOLDS = {'Dynamic unused-capacity free-space reserve does not fit'}
STORAGE_POLICY = 'gefs_503_dynamic_unused_capacity_v2'
RETIREMENT = Path('/tmp/project1_gefs_503_recovery_20261211_r01/retirement.root.json')
RETIREMENT_SHA = '03a9068c3243e45a660e37337a6aba28b2ef66d6b0b67c0853411577f14186b2'


def need(ok,message):
    if not ok:raise ValueError(message)


def now():return datetime.now(timezone.utc)


def identity(path):
    p=Path(path);need(p.is_absolute() and p==p.resolve() and p.is_file() and not p.is_symlink()
        and p.stat().st_size<=2*TOTAL,'Canonical bounded source required')
    before=p.stat();raw=p.read_bytes();after=p.stat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
        (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),'Source changed during read')
    return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    need(identity(ref['path'])==ref,'Bound bootstrap source changed');return Path(ref['path'])


def read(path):
    p=Path(path);need(p.is_file() and not p.is_symlink() and p.stat().st_size<=FILE_LIMIT,'Bounded JSON required')
    return json.loads(p.read_bytes())


def module(ref,name):
    path=checked(ref);spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec);sys.modules[name]=value;spec.loader.exec_module(value);return value


def private_root(root):
    p=Path(root);need(p.is_absolute() and p==p.resolve() and Path('/tmp') in p.parents
        and p.is_dir() and not p.is_symlink(),'Canonical private /tmp directory required')
    st=p.stat();need(st.st_uid==os.getuid() and st.st_mode&0o777==0o700,'Private owned directory required')
    need(st.st_dev!=BASE.stat().st_dev,'Bootstrap must use another filesystem')
    return p


def private_usage(root):
    p=private_root(root);total=p.stat().st_blocks*512;entries=list(p.iterdir())
    need(len(entries)<=24,'Bootstrap entry bound exceeded')
    for q in entries:
        st=q.lstat();need(q.is_file() and not q.is_symlink() and st.st_uid==os.getuid()
            and st.st_nlink==1 and st.st_mode&0o077==0,'Unsafe bootstrap entry')
        total+=max(st.st_size,st.st_blocks*512)
    need(total<=TOTAL,'Bootstrap total exceeded');return total


def local_save(root,name,value,replace=False,cleanup=False):
    need('/' not in name and name not in ('','.','..'),'Simple bootstrap filename required')
    p=private_root(root)/name;raw=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=FILE_LIMIT and private_usage(root)+((len(raw)+4095)//4096)*4096+
        (0 if cleanup else RESERVE)<=TOTAL,'Finite bootstrap reserve exhausted')
    target=p.with_name('.'+p.name+'.pending') if replace else p
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if replace:os.replace(target,p)
    return identity(p)


def log(root,event,**detail):
    path=Path(root)/'events.jsonl';raw=(json.dumps(dict(at_utc=now().isoformat(),event=event,**detail),
        sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=8192 and (path.stat().st_size if path.exists() else 0)+len(raw)<=FILE_LIMIT
        and private_usage(root)+len(raw)+4096+RESERVE<=TOTAL,'Bootstrap log bound reached')
    fd=os.open(path,os.O_WRONLY|os.O_APPEND|os.O_CREAT,0o600)
    with os.fdopen(fd,'ab') as f:f.write(raw);f.flush();os.fsync(f.fileno())


def retirement_evidence(*, require_empty_runtime=False):
    """Prove the previous zero-HTTP bootstrap was stopped before replacement."""
    ref=identity(RETIREMENT)
    need(ref['sha256']==RETIREMENT_SHA,'Exact root retirement proof required')
    proof=read(RETIREMENT)
    need(proof['kind']=='gefs_503_policy_revision_retirement_v1'
        and proof['reason']=='Prospective user-authorized storage-policy revision'
        and proof['process_stopped'] is True and proof['old_intent_will_not_restart'] is True
        and proof['acquisition_runtime_exists'] is False
        and type(proof['scientific_requests_started']) is int and proof['scientific_requests_started']==0,
        'Stopped zero-HTTP predecessor required')
    launch=proof['launch'];old_intent=read(checked(launch['intent']))
    old_root=private_root(old_intent['private_root'])
    need(RETIREMENT.parent==old_root and launch['private_root']==str(old_root)
        and old_intent['runtime']==str(ROOT) and old_intent['automatic_restarts']==0,
        'Retirement predecessor or runtime differs')
    started=read(old_root/'started.json');status=read(old_root/'status.json')
    need(started['intent']==launch['intent'] and started['pid']==launch['pid']
        and status['status']=='WAIT_RESOURCE_CAPACITY'
        and all(type(status.get(k)) is int and status[k]==0 for k in ('new_HTTP_requests','new_authorities'))
        and not any((old_root/name).exists() for name in
            ('admission.started.json','collector.launch.started.json','monitor.launch.started.json')),
        'Predecessor started acquisition or authority admission')
    proc=Path('/proc')/str(launch['pid'])/'stat'
    if proc.exists():
        fields=proc.read_text().split(') ',1)[1].split()
        need(int(fields[19])!=launch['start_ticks'] or fields[0]=='Z',
            'Predecessor bootstrap remains live')
    if require_empty_runtime:need(not ROOT.exists(),'Acquisition runtime already exists before revised bootstrap')
    return ref


def prepare_bootstrap(private_tmp_root,root_plan,resource_source,collector_source,monitor_source):
    p=Path(private_tmp_root)
    need(not p.exists() and p.is_absolute() and p.parent==p.parent.resolve()
        and (p.parent==Path('/tmp') or Path('/tmp') in p.parent.parents)
        and p.parent.stat().st_dev!=BASE.stat().st_dev,'Fresh separate-filesystem bootstrap required')
    retirement=retirement_evidence(require_empty_runtime=True)
    p.mkdir(mode=0o700)
    intent=dict(kind='gefs_503_bootstrap_intent_v2',root_review_approved=True,
        user_authorized_storage_policy_revision=True,storage_policy_kind=STORAGE_POLICY,
        predecessor_retirement=retirement,
        private_root=str(p),runtime=str(ROOT),python_executable=sys.executable,
        sources=dict(supervisor=identity(Path(__file__).resolve()),root_plan=identity(root_plan),
            resources=identity(resource_source),collector=identity(collector_source),monitor=identity(monitor_source)),
        poll_seconds=POLL,last_start_utc=LATEST.isoformat(),review_utc=REVIEW.isoformat(),expiry_utc=EXPIRY.isoformat(),
        maximum_private_bytes=TOTAL,maximum_private_file_bytes=FILE_LIMIT,
        startup_acknowledgement_seconds=180,
        supervisor_address_space_bytes=1024**3,
        child_address_space_bytes=2*1024**3,child_file_bytes=256*1024**2,
        new_authorities_before_full_admission=0,automatic_restarts=0,model_fits_started=0,
        source_adoption_authorized=False)
    return local_save(p,'intent.json',intent)


def validate(intent):
    need(intent['kind']=='gefs_503_bootstrap_intent_v2' and intent['root_review_approved'] is True
        and intent['runtime']==str(ROOT) and intent['python_executable']==sys.executable,'Exact bootstrap intent required')
    need(intent['user_authorized_storage_policy_revision'] is True
        and intent['storage_policy_kind']==STORAGE_POLICY
        and intent['predecessor_retirement']==retirement_evidence(),
        'Prospective storage policy and stopped predecessor required')
    need(intent['sources']['supervisor']==identity(Path(__file__).resolve())
        and set(intent['sources'])=={'supervisor','root_plan','resources','collector','monitor'},'Exact source closure required')
    for ref in intent['sources'].values():checked(ref)
    expected=dict(poll_seconds=POLL,last_start_utc=LATEST.isoformat(),review_utc=REVIEW.isoformat(),
        expiry_utc=EXPIRY.isoformat(),maximum_private_bytes=TOTAL,maximum_private_file_bytes=FILE_LIMIT,
        startup_acknowledgement_seconds=180,
        supervisor_address_space_bytes=1024**3,
        child_address_space_bytes=2*1024**3,child_file_bytes=256*1024**2,
        new_authorities_before_full_admission=0,automatic_restarts=0,model_fits_started=0,source_adoption_authorized=False)
    need(all(type(intent.get(k)) is type(v) and intent[k]==v for k,v in expected.items()),'Bootstrap scope or clocks changed')
    private_usage(intent['private_root']);need(now()<EXPIRY,'Bootstrap expired')


def launch_window():
    need(now()<LATEST and now()<REVIEW,'Latest bootstrap launch boundary reached; no new child')


def preflight(resources):
    """Revised actual-free-space calculation without creating any /data file."""
    need(resources.POLICY==STORAGE_POLICY,'Exact prospective storage policy helper required')
    return resources.preflight(incoming=65536,packet='control')


def recoverable_space_hold(intent,error):
    # Only the new helper's final physical-capacity comparison can wait. Its
    # preceding ancestry and all non-free-space checks must already have passed.
    return (intent.get('storage_policy_kind')==STORAGE_POLICY
        and intent.get('user_authorized_storage_policy_revision') is True
        and str(error) in RESOURCE_HOLDS)


def child_limits(intent):
    # Keep the supervisor's small soft file bound; relax only this owned child
    # so it can append to the already178MB campaign ledger.
    resource.setrlimit(resource.RLIMIT_AS,(intent['child_address_space_bytes'],intent['child_address_space_bytes']))
    _,hard=resource.getrlimit(resource.RLIMIT_FSIZE)
    need(hard==resource.RLIM_INFINITY or hard>=intent['child_file_bytes'],'Inherited hard file bound too small')
    resource.setrlimit(resource.RLIMIT_FSIZE,(intent['child_file_bytes'],hard))


def command(intent,role,*args):
    return [intent['python_executable'],'-B',intent['sources'][role]['path'],*map(str,args)]


def environment():
    return dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')


def bounded_child(intent,role,args,seconds):
    validate(intent);launch_window();need(now().timestamp()+seconds+30<REVIEW.timestamp(),'Insufficient child review runway')
    process=subprocess.Popen(command(intent,role,*args),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
        start_new_session=True,env=environment(),preexec_fn=lambda:child_limits(intent))
    selector=selectors.DefaultSelector();selector.register(process.stdout,selectors.EVENT_READ)
    output=bytearray();deadline=time.monotonic()+seconds
    try:
        while selector.get_map():
            need(time.monotonic()<deadline,'Owned bootstrap child timeout; accounting review required')
            for key,_ in selector.select(min(1,max(0,deadline-time.monotonic()))):
                b=os.read(key.fileobj.fileno(),4096)
                if not b:selector.unregister(key.fileobj)
                else:output.extend(b);need(len(output)<=65536,'Owned bootstrap child output cap reached')
        code=process.wait(timeout=max(.1,deadline-time.monotonic()))
        need(code==0,'Owned bootstrap child failed: '+output[-2048:].decode(errors='replace'))
        return dict(returncode=code,output_bytes=len(output))
    finally:
        selector.close();process.stdout.close()
        if process.poll() is None:
            process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)


def save_data(resources,path,value,packet='control'):
    with resources.packet_lock():return resources.save(path,value,packet=packet)


def verify_stage(collector,stage):
    path=ROOT/'control'/(stage+'.receipt.json');value=read(path)
    need(value['kind']=='gefs_503_index_continuation_stage_v1' and value['stage']==stage,'Actual stage receipt required')
    expected=('STAGE_COMPLETED',) if stage=='retry' else ('QUALIFICATION_WINDOW_COMPLETED','STAGE_COMPLETED')
    need(value['status'] in expected,'Actual bounded stage did not qualify')
    count=value['new_network_attempts'];need(type(count) is int and
        (count==1 if stage=='retry' else 0<=count<=63),'Stage attempt window differs')
    before,after=value['lifetime_counters_before'],value['lifetime_counters_after']
    need(after['request_attempts']-before['request_attempts']==count
        and after['bytes']-before['bytes']==after['index_bytes']-before['index_bytes']
        and after['bytes']==after['observed_bytes']+after['uncertain_bytes'], 'Stage cumulative arithmetic differs')
    need(value['diagnostic_totals_added_once']==dict(attempts=5,charged=10076160,observed=10076160,uncertain=0)
        and value['maximum_new_requests']==(1 if stage=='retry' else 63)
        and not value['ledger_attempt_summary']['unresolved_request_ids']
        and all(value[k] is False for k in ('native_authorized','complete_index_release_authorized','source_recipe_adopted','fitting_authorized')),
        'Stage accounting or scope differs')
    collector.checked(value['ledger_after']);collector.checked(collector.PREFIX,prefix=True)
    need(value['authority']==collector.identity(collector.AUTHORITY),'Stage authority changed')
    return identity(path)


def spawn_durable(intent,resources,role,args):
    validate(intent);launch_window()
    with resources.packet_lock():resources.guard(65536,packet='control')
    process=subprocess.Popen(command(intent,role,*args),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
        start_new_session=True,env=environment(),preexec_fn=lambda:child_limits(intent))
    ticks=int(Path(f'/proc/{process.pid}/stat').read_text().split(') ',1)[1].split()[19])
    record=dict(pid=process.pid,start_ticks=ticks,role=role,command=command(intent,role,*args),
        source=intent['sources'][role],launched_utc=now().isoformat())
    local_save(intent['private_root'],role+'.launch.started.json',record)
    marker=ROOT/('monitor/started.json' if role=='monitor' else 'control/controller.started.json')
    deadline=time.monotonic()+intent['startup_acknowledgement_seconds']
    while time.monotonic()<deadline:
        need(process.poll() is None,'Durable child exited before startup acknowledgement')
        if marker.exists():
            value=read(marker);actual=value['process'] if role=='monitor' else dict(
                pid=value['controller_pid'],start_ticks=value['controller_start_ticks'])
            need(actual['pid']==process.pid and actual['start_ticks']==ticks,'Startup process identity differs')
            authority=ROOT/('control/monitor.authority.json' if role=='monitor' else 'control/authority.json')
            need(value['authority']==identity(authority) and read(authority)['source']==intent['sources'][role],
                'Startup authority/source differs')
            record['startup_acknowledgement']=identity(marker);return record
        time.sleep(.25)
    raise ValueError('Durable child startup acknowledgement timed out; no restart')


def admit_and_launch(intent):
    validate(intent);launch_window()
    need(not ROOT.exists(),'New runtime already exists; no bootstrap adoption or restart')
    resources=module(intent['sources']['resources'],'_bootstrap_admitted_resources')
    # admit repeats the complete guarded calculation under its shared lock.
    resource_ref=resources.admit(intent['sources']['root_plan']['path'])
    collector=module(intent['sources']['collector'],'_bootstrap_collector_plan')
    plan=collector.build_plan();plan_path=ROOT/'control/plan.json'
    save_data(resources,plan_path,plan)
    authority=collector.make_authority(plan_path,intent['sources']['resources']['path'],intent['sources']['root_plan']['path'])
    save_data(resources,ROOT/'control/authority.json',authority)
    bounded_child(intent,'collector',['prepare'],180)
    bounded_child(intent,'collector',['retry'],180);retry=verify_stage(collector,'retry')
    bounded_child(intent,'collector',['qualification'],600);qualification=verify_stage(collector,'qualification')
    monitor=module(intent['sources']['monitor'],'_bootstrap_monitor_plan')
    monitor_plan=monitor.build_plan(intent['sources']['collector']['path'],intent['sources']['resources']['path'])
    mp=ROOT/'control/monitor.plan.json';save_data(resources,mp,monitor_plan)
    ma=dict(kind='gefs_503_continuation_monitor_authority_v1',root_review_approved=True,
        source=monitor.identity(Path(monitor.__file__).resolve()),plan=monitor.identity(mp),runtime=str(monitor.ROOT),
        python_executable=sys.executable,review_utc=monitor.REVIEW.isoformat(),until_utc=monitor.EXPIRY.isoformat(),**monitor.FLAGS)
    ap=ROOT/'control/monitor.authority.json';save_data(resources,ap,ma)
    bounded_child(intent,'monitor',['--authority',ap,'--deploy'],180)
    # A finite monitor tolerates NOT_LAUNCHED; start it before the collecting owner.
    observer=spawn_durable(intent,resources,'monitor',['--authority',ap,'--execute'])
    local_save(intent['private_root'],'monitor.launch.json',observer)
    owner=spawn_durable(intent,resources,'collector',['controller'])
    local_save(intent['private_root'],'collector.launch.json',owner)
    result=dict(status='LAUNCHED_ONCE',resource_authority=resource_ref,retry=retry,qualification=qualification,
        collector=owner,monitor=observer,automatic_restarts=0,model_fits_started=0)
    save_data(resources,ROOT/'control/bootstrap.launch.json',result)
    return result


def run(intent_path,*,sleep=time.sleep):
    intent=read(intent_path);validate(intent);root=private_root(intent['private_root'])
    need(identity(intent_path)==identity(root/'intent.json'),'Exact private intent path required')
    _,hard=resource.getrlimit(resource.RLIMIT_FSIZE)
    need(hard==resource.RLIM_INFINITY or hard>=256*1024**2,'Child ledger file bound cannot fit')
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_LIMIT,hard))
    _,as_hard=resource.getrlimit(resource.RLIMIT_AS)
    need(as_hard==resource.RLIM_INFINITY or as_hard>=intent['child_address_space_bytes'],'Child address-space bound cannot fit')
    resource.setrlimit(resource.RLIMIT_AS,(intent['supervisor_address_space_bytes'],as_hard))
    with (root/'.owner.lock').open('a') as owner:
        os.chmod(root/'.owner.lock',0o600);fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(not (root/'started.json').exists(),'Bootstrap already consumed; no automatic restart')
        local_save(root,'started.json',dict(pid=os.getpid(),started_utc=now().isoformat(),intent=identity(intent_path)))
        try:
            resources=module(intent['sources']['resources'],'_bootstrap_preflight_resources')
            while now()<LATEST:
                validate(intent);need(not ROOT.exists(),'Runtime appeared before bootstrap admission')
                try:
                    decision=preflight(resources)
                except ValueError as error:
                    if not recoverable_space_hold(intent,error):raise
                    status=dict(status='WAIT_RESOURCE_CAPACITY',observed_utc=now().isoformat(),reason=str(error),
                        next_poll_seconds=POLL,last_start_utc=LATEST.isoformat(),new_authorities=0,new_HTTP_requests=0)
                    local_save(root,'status.json',status,replace=True);log(root,'resource_hold',reason=str(error))
                    sleep(min(POLL,max(0,(LATEST-now()).total_seconds())));continue
                need(decision['status']=='ALLOW','Admission preflight did not allow')
                local_save(root,'admission.started.json',dict(at_utc=now().isoformat(),decision=decision))
                result=admit_and_launch(intent)
                local_save(root,'status.json',result,replace=True);return result
            result=dict(status='HOLD_LATEST_START_REACHED',observed_utc=now().isoformat(),new_authorities=0,new_HTTP_requests=0)
        except Exception as error:
            result=dict(status='HOLD_INDEPENDENT_REVIEW',observed_utc=now().isoformat(),
                error_type=type(error).__name__,error=str(error)[:2048],automatic_restarts=0,
                resource_authority_created=(ROOT/'resource.authorization.json').exists(),model_fits_started=0)
        local_save(root,'status.json',result,replace=True,cleanup=True)
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--intent',type=Path,required=True)
    args=p.parse_args();result=run(args.intent);print(json.dumps(result,sort_keys=True))
    return 0 if result['status']=='LAUNCHED_ONCE' else 2


if __name__=='__main__':raise SystemExit(main())
