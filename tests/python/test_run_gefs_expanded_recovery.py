"""Recovery preserves spent queries and reuses the settled orphan HEAD exactly.

All HTTP responses below use the real bounded reader over in-memory sockets.
No provider requests, original data mutation or model fitting are permitted.
"""
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import socket
import sys
import time
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0, str(SCRIPTS))
import inventory_rolling_gefs_metadata as transport
import prepare_gefs_expanded_scope as scope
import run_gefs_expanded_recovery as m

STAMP = 'Thu, 10 Feb 2022 04:10:35 GMT'
PARENT = dict(size=60, etag='"'+'0'*32+'"', last_modified=STAMP)
PRIOR = dict(requests=5727, settled=5727, body_bytes=15773382, header_bytes=2293066,
    uncertain_body_bytes=0, uncertain_header_bytes=0, unsettled_requests=0)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError('Recovery tests must not open a network connection')
    monkeypatch.setattr(socket, 'create_connection', refused)


def row(issue='2022-02-10', role='provider_mean', lead=54):
    task = scope.source_task(issue, role, lead)
    from datetime import date, timedelta
    task['historical_targets']=[(date.fromisoformat(issue)+timedelta(days=2)).isoformat()]
    return dict(parent_key=task['source_key'], task=task,
        needed_methods=['HEAD','GET'], head_reuse=None)


def raw_index(item):
    task=item['task'];issue=task['weather_issue_date'].replace('-','')+'00';lead=task['lead_hours']
    marker='ens mean' if task['role']=='provider_mean' else 'ENS=low-res ctl'
    descriptors=[('HGT','surface',f'{lead} hour fcst'),
        ('SOILW','0-0.1 m below ground',f'{lead} hour fcst'),
        ('APCP','surface',f'{lead-6}-{lead} hour acc fcst'),
        ('TMP','surface',f'{lead} hour fcst')]
    return ''.join(f'{i+1}:{offset}:d={issue}:{variable}:{level}:{description}:{marker}\n'
        for i,(offset,(variable,level,description)) in enumerate(zip([0,10,30,50],descriptors))).encode()


def response(body=b'',status=200,**headers):
    values={'Content-Length':str(len(body)), 'ETag':PARENT['etag'],
        'Last-Modified':STAMP, **headers}
    return (f'HTTP/1.1 {status} status\r\n'+''.join(f'{k}: {v}\r\n' for k,v in values.items())+'\r\n').encode()+body


def connection(raw,calls):
    class MemorySocket:
        def makefile(self,*args):return io.BytesIO(raw)
    class MemoryConnection:
        def __init__(self,*args,**kwargs):calls.append(('open',args,kwargs))
        def request(self,method,path,headers):
            self.method=method;calls.append((method,path,headers))
        def getresponse(self):
            result=self.response_class(MemorySocket(),method=self.method);result.begin();return result
        def close(self):calls.append(('close',))
    return MemoryConnection


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(m.e.canonical(value))
    return m.e.identity(path)


def inherited_fixture(tmp_path,item=None):
    item=deepcopy(item or row());folder=tmp_path/'old';folder.mkdir(parents=True)
    b=m.Budget(folder,[('HEAD',item['task']['url'])],lambda **kw:None,time.monotonic()+30)
    result=transport.request_once('HEAD',item['task']['url'],b,
        connection(response(**{'Content-Length':str(PARENT['size'])}),[]))
    b.close()
    raw=[json.loads(s) for s in (folder/'requests.jsonl').read_text().splitlines()]
    saved=next(v for v in raw if v['event']=='metadata_response')
    item.update(needed_methods=['GET'],head_reuse=dict(generation=result['metadata'],
        ledger=m.e.identity(folder/'requests.jsonl'),request_id='1',response=saved,
        source=m.e.identity(Path(m.e.__file__).resolve())))
    return item


def budget(tmp_path,allowed,prior=None):
    return m.Budget(tmp_path,allowed,lambda **kw:None,time.monotonic()+30,
        prior_costs=PRIOR if prior is None else prior)


def test_orphan_get_is_first_without_repeating_settled_head(tmp_path):
    orphan=inherited_fixture(tmp_path);ordinary=row('2022-02-11')
    assert m.query_order([orphan,ordinary])==[('GET',orphan['task']['url']+'.idx'),
        ('HEAD',ordinary['task']['url']),('GET',ordinary['task']['url']+'.idx')]
    assert m.inherited_head(orphan)==PARENT


@pytest.mark.parametrize('change',['missing_head','head_only','get_head','native','key','url','role','cycle','lead','duplicate'])
def test_recovery_query_domain_cannot_expand_or_repeat(tmp_path,change):
    orphan=inherited_fixture(tmp_path);ordinary=row('2022-02-11');rows=[orphan,ordinary]
    if change=='missing_head':orphan['head_reuse']=None
    elif change=='head_only':ordinary['needed_methods']=['HEAD']
    elif change=='get_head':ordinary['needed_methods']=['GET','HEAD']
    elif change=='native':ordinary['needed_methods']=['GET_NATIVE']
    elif change=='key':ordinary['parent_key']+='x'
    elif change=='url':ordinary['task']['url']=ordinary['task']['url'].replace('noaa-gefs-pds.s3.amazonaws.com','other.invalid')
    elif change=='role':ordinary['task']['role']='perturbed_member'
    elif change=='cycle':ordinary['task']['cycle_hour_utc']=12
    elif change=='lead':ordinary['task']['lead_hours']=55
    else:rows.append(deepcopy(ordinary))
    with pytest.raises(ValueError):m.query_order(rows)


@pytest.mark.parametrize('change',['body_hash','request_id','url','generation','response','source_hash','pending','uncertainty','status'])
def test_inherited_head_requires_literal_closed_generation_witness(tmp_path,change):
    item=inherited_fixture(tmp_path);inherit=item['head_reuse'];path=Path(inherit['ledger']['path'])
    if change=='body_hash':inherit['ledger']['sha256']='0'*64
    elif change=='request_id':inherit['request_id']='99'
    elif change=='url':item['task']['url']+='x'
    elif change=='generation':inherit['generation']['size']+=1
    elif change=='response':inherit['response']['headers']['ETag']='"'+'1'*32+'"'
    elif change=='source_hash':inherit['source']['sha256']='0'*64
    else:
        events=[json.loads(s) for s in path.read_text().splitlines()]
        if change=='pending':events=events[:-1]
        elif change=='uncertainty':
            charge=next(x for x in events if x['event']=='metadata_header_charge' and x['observed_bytes']>0)
            charge['observed_bytes']-=1;charge['uncertain_bytes']=1
        else:
            next(x for x in events if x['event']=='metadata_response')['status']=503
        path.write_bytes(b''.join(m.e.canonical(e) for e in events));inherit['ledger']=m.e.identity(path)
    with pytest.raises(ValueError):m.inherited_head(item)


def test_missing_other_response_cannot_masquerade_as_a_closed_inherited_ledger(tmp_path):
    item=row();url=item['task']['url'];raw=raw_index(item)
    b=m.Budget(tmp_path,[('HEAD',url),('GET',url+'.idx')],lambda **kw:None,time.monotonic()+30)
    parent=transport.request_once('HEAD',url,b,
        connection(response(**{'Content-Length':str(PARENT['size'])}),[]))['metadata']
    transport.request_once('GET',url+'.idx',b,connection(response(raw),[]));b.close()
    path=tmp_path/'requests.jsonl';events=[json.loads(s) for s in path.read_text().splitlines()]
    wanted=next(x for x in events if x['event']=='metadata_response' and x['request_id']=='1')
    # Preserve two successful settlements and the desired HEAD response, but
    # remove the unrelated GET's response. Merely counting settlements and
    # requiring all *present* statuses to be200 would overlook this omission.
    events=[x for x in events if not (x['event']=='metadata_response' and x['request_id']=='2')]
    path.write_bytes(b''.join(m.e.canonical(x) for x in events))
    item.update(needed_methods=['GET'],head_reuse=dict(generation=parent,ledger=m.e.identity(path),
        request_id='1',response=wanted,source=m.e.identity(Path(m.e.__file__).resolve())))
    assert m.replay_ledger(path,[('HEAD',url),('GET',url+'.idx')])['costs']['settled']==2
    with pytest.raises(ValueError):m.inherited_head(item)


def test_real_get_only_reader_keeps_all_old_spending(tmp_path):
    item=row();raw=raw_index(item);calls=[]
    b=budget(tmp_path,[('GET',item['task']['url']+'.idx')])
    result=transport.request_once('GET',item['task']['url']+'.idx',b,connection(response(raw),calls));b.close()
    assert result['body']==raw and b.prior==PRIOR
    assert b.summary()['requests']==b.summary()['settled']==1
    assert b.summary()['body_bytes']==len(raw) and b.summary()['uncertain_body_bytes']==0
    assert [v[0] for v in calls if v[0] in ('HEAD','GET')]==['GET']
    with pytest.raises(ValueError):b.before('HEAD',item['task']['url'])
    report=m.replay_ledger(tmp_path/'requests.jsonl',[('GET',item['task']['url']+'.idx')])
    assert report['order']==[('GET',item['task']['url']+'.idx')]
    assert report['costs']==b.summary()


@pytest.mark.parametrize('prior,method',[(dict(PRIOR,body_bytes=64*1024**2),'GET'),
    (dict(PRIOR,header_bytes=16*1024**2),'HEAD')])
def test_prior_exposure_exhaustion_prevents_any_new_wire(tmp_path,prior,method):
    item=row();url=item['task']['url']+('.idx' if method=='GET' else '')
    b=budget(tmp_path,[(method,url)],prior)
    with pytest.raises(ValueError):
        transport.request_once(method,url,b,lambda *a,**kw:pytest.fail('No new wire permitted'))
    assert b.new==0


def chunk_fixture(tmp_path):
    orphan=inherited_fixture(tmp_path/'inherited');ordinary=row('2022-02-11');rows=[orphan,ordinary]
    root=tmp_path/'recovery';out=root/'metadata/chunk=2022-02'
    (out/'parents').mkdir(parents=True);(out/'indexes').mkdir()
    source=write(root/'source.json',dict(source='test'))
    a=dict(root=str(root),source=source,plan=write(root/'handoff.json',dict(test='handoff')),
        scope_plan=write(root/'scope.json',dict(test='original scope')))
    b=m.Budget(out,m.query_order(rows),lambda **kw:None,time.monotonic()+30,prior_costs=PRIOR)
    refs=[]
    for item in rows:
        url=item['task']['url']
        if item['head_reuse']:
            parent=m.inherited_head(item)
        else:
            parent=transport.request_once('HEAD',url,b,
                connection(response(**{'Content-Length':str(PARENT['size'])}),[]))['metadata']
        raw=raw_index(item)
        transport.request_once('GET',url+'.idx',b,connection(response(raw),[]))
        key=hashlib.sha256(item['parent_key'].encode()).hexdigest();index_path=out/'indexes'/(key+'.idx')
        index_path.write_bytes(raw)
        ranges=m.selected_ranges(item['task'],raw,parent['size'])
        record=dict(kind='rolling_gefs_parent_metadata_inventory',task=item['task'],parent=parent,
            index_payload=m.e.identity(index_path),ranges=ranges,
            selected_native_bytes=sum(r['end']-r['start']+1 for r in ranges),native_cache_bytes=0,
            source=a['source'],handoff=a['plan'],scope_plan=a['scope_plan'],
            parent_retrieval='inherited_closed_HEAD' if item['head_reuse'] else 'current_HEAD',
            index_retrieval='current_index_GET',request_ledger_path=str(b.ledger),
            inherited_head=item['head_reuse'],**m.FLAGS)
        refs.append(write(out/'parents'/(key+'.json'),record))
    costs=b.summary();b.close()
    receipt=dict(kind='gefs_expanded_recovery_chunk_receipt_v1',status='PASS',chunk='2022-02',
        source=a['source'],handoff=a['plan'],scope_plan=a['scope_plan'],
        parent_results=refs,ledger=m.e.identity(out/'requests.jsonl'),costs=costs,**m.FLAGS)
    write(out/'receipt.json',receipt)
    return a,rows,receipt


def test_mixed_get_only_and_paired_rows_close_by_explicit_query_ids(tmp_path):
    a,rows,receipt=chunk_fixture(tmp_path)
    result=m.audit_chunk(a,'2022-02',rows,receipt)
    assert result['status']=='PASS' and result['parents']==2 and result['fields']==4
    assert result['costs']['requests']==3 and result['costs']['settled']==3
    assert result['selected_native_bytes']==80
    assert result['native_GRIB_GETs']==0 and result['fitting_authorized'] is False


@pytest.mark.parametrize('change',['missing_parent','source','scope','spent_head_label','generation','index_body','native_credit','flag'])
def test_mixed_recovery_chunk_cannot_hide_inherited_or_new_evidence(tmp_path,change):
    a,rows,receipt=chunk_fixture(tmp_path)
    if change=='missing_parent':receipt['parent_results'].pop()
    elif change=='source':receipt['source']=a['scope_plan']
    elif change=='scope':receipt['scope_plan']=a['plan']
    else:
        p=Path(receipt['parent_results'][0]['path']);value=json.loads(p.read_text())
        if change=='spent_head_label':value['parent_retrieval']='current_HEAD'
        elif change=='generation':value['parent']['size']+=1
        elif change=='index_body':
            ip=Path(value['index_payload']['path']);ip.write_bytes(ip.read_bytes().replace(b'2022021000',b'2022020900'))
            value['index_payload']=m.e.identity(ip)
        elif change=='native_credit':value['native_cache_bytes']=1
        else:value['fitting_authorized']=True
        receipt['parent_results'][0]=write(p,value)
    with pytest.raises(ValueError):m.audit_chunk(a,'2022-02',rows,receipt)


def test_recovery_has_no_scientific_adoption_or_automatic_refit_flags():
    assert m.FLAGS['source_adopted'] is False and m.FLAGS['fitting_authorized'] is False
    assert m.FLAGS['model_fits_started']==0 and m.FLAGS['native_GRIB_GETs']==0
    assert m.FLAGS['native_acquisition_authorized'] is False and m.FLAGS['old_allowances_reset'] is False


def qualification_fixture(tmp_path,monkeypatch):
    path=tmp_path/'recovery.authority.json'
    source_path=tmp_path/'entry.py';source_path.write_text('pass\n')
    a=dict(root=str(tmp_path),source=m.e.identity(source_path))
    write(path,a)
    q=dict(status='PASS',source=a['source'],authority=m.e.identity(path),
        process=dict(pid=97531,start_ticks=123,argv=[sys.executable,'-B',a['source']['path'],
            '--authority',str(path),'--qualify']),
        actual_rlimits=dict(RLIMIT_AS=[2*1024**3]*2,RLIMIT_CPU=[600,660],
            RLIMIT_FSIZE=[4*1024**2]*2,RLIMIT_NOFILE=[128]*2),
        network_requests=0,**m.FLAGS)
    write(tmp_path/'qualification.json',q)
    monkeypatch.setattr(m,'process',lambda pid:dict(exists=False,alive=False,pid=pid))
    return path,a,q


def test_launch_qualification_requires_a_closed_offline_exact_process(tmp_path,monkeypatch):
    path,a,q=qualification_fixture(tmp_path,monkeypatch)
    assert m.validate_qualification(path,a)==q
    monkeypatch.setattr(m,'process',lambda pid:dict(exists=True,alive=True,pid=pid,start_ticks=123))
    with pytest.raises(ValueError,match='physically close'):m.validate_qualification(path,a)


@pytest.mark.parametrize('change',['status','authority','source','network','limits','argv','flag','boolean_alias','missing'])
def test_saved_qualification_cannot_replace_actual_limits_or_approval(tmp_path,monkeypatch,change):
    path,a,q=qualification_fixture(tmp_path,monkeypatch)
    if change=='status':q['status']='HOLD'
    elif change=='authority':write(path,dict(a,changed=True))
    elif change=='source':q['source']=m.e.identity(path)
    elif change=='network':q['network_requests']=1
    elif change=='limits':q['actual_rlimits']['RLIMIT_AS']=[512*1024**2]*2
    elif change=='argv':q['process']['argv'][-1]='--worker'
    elif change=='flag':q['old_allowances_reset']=True
    elif change=='boolean_alias':q['native_GRIB_GETs']=False
    else:(tmp_path/'qualification.json').unlink()
    if change!='missing':write(tmp_path/'qualification.json',q)
    with pytest.raises((ValueError,FileNotFoundError)):m.validate_qualification(path,a)


@pytest.mark.parametrize('spent',['recovery.launch.json','recovery.final.json'])
def test_spent_recovery_namespace_never_spawns_children(tmp_path,monkeypatch,spent):
    write(tmp_path/spent,dict(status='HOLD'))
    monkeypatch.setattr(m,'authority',lambda *a,**kw:(dict(root=str(tmp_path)),{},{}))
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**kw:pytest.fail('Spent namespace must not spawn'))
    with pytest.raises(ValueError,match='relaunch'):m.launch(tmp_path/'authority.json')


def test_unqualified_launch_never_admits_or_spawns(tmp_path,monkeypatch):
    import gefs_expanded_recovery_resources as resources
    monkeypatch.setattr(m,'authority',lambda *a,**kw:(dict(root=str(tmp_path)),{},{}))
    def refused(*args):raise ValueError('qualification missing')
    monkeypatch.setattr(m,'validate_qualification',refused)
    monkeypatch.setattr(resources,'guard',lambda *a,**kw:pytest.fail('No admission before qualification'))
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**kw:pytest.fail('No spawn before qualification'))
    with pytest.raises(ValueError,match='qualification missing'):m.launch(tmp_path/'authority.json')


def test_failed_observer_binding_closes_both_owned_children(tmp_path,monkeypatch):
    import gefs_expanded_recovery_resources as resources
    import supervise_gefs_partial_batches as supervision
    path=tmp_path/'authority.json';write(path,dict(test='authority'))
    a=dict(root=str(tmp_path),wall_seconds=28800)
    monkeypatch.setattr(m,'authority',lambda *args,**kw:(a,{},{}))
    monkeypatch.setattr(m,'validate_qualification',lambda *args:dict(status='PASS'))
    monkeypatch.setattr(resources,'guard',lambda *args,**kw:dict(status='ALLOW'))
    children=[];stopped=[]
    def spawn(*args,**kwargs):
        child=SimpleNamespace(pid=7000+len(children));children.append(child);return child
    def record(child,argv,source):
        if len(children)>1 and child is children[1]:raise ValueError('observer identity failed')
        return dict(pid=child.pid,start_ticks=123,argv=argv,source=source)
    monkeypatch.setattr(m.subprocess,'Popen',spawn)
    monkeypatch.setattr(supervision,'record',record)
    monkeypatch.setattr(supervision,'stop_child',lambda child,witness:stopped.append((child,witness)))
    with pytest.raises(ValueError,match='observer identity failed'):m.launch(path)
    assert len(children)==2 and [x[0] for x in stopped]==[children[1],children[0]]
    assert stopped[0][1] is None and stopped[1][1]['pid']==children[0].pid


def test_existing_final_receipt_cannot_skip_physical_worker_closure(tmp_path,monkeypatch):
    path=tmp_path/'authority.json';write(path,dict(test='authority'))
    source=write(tmp_path/'source.json',dict(test='source'))
    a=dict(root=str(tmp_path),source=source,sources=[])
    target=dict(pid=97532,start_ticks=124,argv=['fixture'],source=source)
    write(tmp_path/'recovery.launch.json',dict(worker=target,deadline_epoch=time.time()+300))
    write(tmp_path/'recovery.final.json',dict(status='PASS'))
    monkeypatch.setattr(m,'authority',lambda *args,**kw:(a,{},{}))
    monkeypatch.setattr(m,'process',lambda pid:dict(pid=pid,start_ticks=125,argv=['fixture']))
    import guard_gefs_existing_parent as pinned
    live={'value':True};calls=[];hooks=[]
    monkeypatch.setattr(pinned,'_live',lambda *args:live['value'])
    def slept(seconds):calls.append('wait-for-worker');live['value']=False
    monkeypatch.setattr(m.time,'sleep',slept)
    monkeypatch.setattr(m.signal,'signal',lambda *args:None)
    monkeypatch.setattr(m.signal,'setitimer',lambda *args:None)
    monkeypatch.setattr(m.sys,'addaudithook',hooks.append)
    def audit(authority):
        assert not live['value'] and calls==['wait-for-worker'];calls.append('offline-audit')
        return dict(status='PASS')
    monkeypatch.setitem(sys.modules,'audit_gefs_expanded_recovery',SimpleNamespace(audit_phase=audit))
    result=m.watch(path)
    assert result['status']=='PASS' and result['process_closed'] is True
    assert result['signals']==[] and calls==['wait-for-worker','offline-audit']
    assert len(hooks)==1
    for event in ('socket.connect','socket.getaddrinfo','subprocess.Popen'):
        with pytest.raises(RuntimeError,match='offline'):hooks[0](event,())
