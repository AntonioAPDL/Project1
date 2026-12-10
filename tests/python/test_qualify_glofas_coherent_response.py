"""Offline checks for the explicit whole-response revision; no network egress."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import time
import types
import pytest

PATH=Path(__file__).resolve().parents[2]/'scripts/qualify_glofas_coherent_response.py'
if not PATH.is_file():PATH=Path(__file__).with_name('qualify_glofas_coherent_response.py')
spec=importlib.util.spec_from_file_location('coherent',PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
FIXTURE=m.PARENT/'sources/test_qualify_glofas_native_routing.py'
assert m.identity(FIXTURE)['sha256']=='eff4b2751074281af542793395eac8317b3d6c6242d06036e4c21ce50a24c7e2'
names={'NativeFixture','packname','attrs','Socket','Connection','response'}
helpers=types.ModuleType('qualified_fixture');helpers.__dict__.update(m=m.old,struct=struct,io=io)
node=ast.parse(FIXTURE.read_text());node.body=[n for n in node.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
exec(compile(node,str(FIXTURE),'exec'),helpers.__dict__)

def budget(root,guard=lambda **kw:None):return m.Budget(root,guard,time.monotonic()+30,m.parent())
def task():return dict(kind='metadata',method='GET',url=m.old.metadata_url(m.old.FILES[1]),body_cap=8192)
def whole(size=40000):
    p=m.parent()['attachment'];return dict(kind='whole',method='GET',url=p['url'],filename=m.old.FILES[0],version=p['attachment_version'],body_cap=size,expected_size=size)
def http(root,raw,t=None,fragment=False):
    b=budget(root);c=helpers.Connection(raw,fragment)
    return m.request_once(t or task(),b,lambda *a,**kw:c),b,c

def test_parent_ancestry_preserves_old_closed_costs_and_exact_selector():
    p=m.parent();assert p['costs']==dict(attempts=2,body=2044,header=1758,uncertain_body=0,uncertain_header=0)
    assert p['uparea_size']==21642012 and len(p['prior_keys'])==2
    assert m.plan()['policy']==m.POLICY and m.plan()['no_automatic_fallback']
    assert m.spatial_definition()['shape']==[9,9]

def test_current_explicit_policy_accepts_complete_coherent_no_etag_entity(tmp_path):
    payload=b'x'*40000;(raw,h,sha),b,c=http(tmp_path,helpers.response(payload),whole(),True)
    assert raw==payload and sha==hashlib.sha256(payload).hexdigest() and h['ETag'] is None
    assert b.c['attempts']==3 and b.c['body']==2044+40000
    assert 'Range' not in c.sent[1]['headers'] and 'If-Match' not in c.sent[1]['headers']
    assert m.reconcile(tmp_path/'requests.jsonl',m.parent()['costs'])['costs']==b.c

@pytest.mark.parametrize('headers,status',[
    ({'Content-Length':'40001'},'200 OK'),({'Content-Encoding':'gzip'},'200 OK'),
    ({'Transfer-Encoding':'chunked'},'200 OK'),({'Location':'https://evil.invalid'},'302 Found'),
    ({'Retry-After':'60'},'429 Too Many Requests')])
def test_changed_framing_redirect_encoding_holds_full_reservation(tmp_path,headers,status):
    b=budget(tmp_path);c=helpers.Connection(helpers.response(b'abc',status,headers))
    with pytest.raises(Exception):m.request_once(whole(),b,lambda *a,**kw:c)
    assert b.c['body']==2044+40000 and b.c['attempts']==3
    assert m.reconcile(tmp_path/'requests.jsonl',m.parent()['costs'])['costs']==b.c
    with pytest.raises(ValueError,match='Previously attempted'):m.request_once(whole(),b,lambda *a,**kw:c)

def test_truncation_and_open_durable_request_carry_full_uncertainty(tmp_path):
    b=budget(tmp_path);c=helpers.Connection(helpers.response(b'ab',headers={'Content-Length':'10'}))
    with pytest.raises(ValueError):m.request_once(task(),b,lambda *a,**kw:c)
    assert b.c['body']==2044+8192 and b.c['uncertain_body']==8190
    p=tmp_path/'open';p.mkdir();b=budget(p);b.before(task())
    r=m.reconcile(p/'requests.jsonl',m.parent()['costs'])
    assert r['unsettled'] and r['costs']['body']==2044+8192 and r['costs']['header']==1758+16384
    with (p/'requests.jsonl').open('ab') as f:f.write(b'{"event":')
    assert m.reconcile(p/'requests.jsonl',m.parent()['costs'])['incomplete_tail']

def test_slow_resource_guard_cannot_send_after_deadline(tmp_path):
    b=budget(tmp_path);c=helpers.Connection(helpers.response(b'{}'))
    b.guard=lambda **kw:setattr(b,'deadline',time.monotonic()-1)
    with pytest.raises(ValueError,match='before HTTP send'):m.request_once(task(),b,lambda *a,**kw:c)
    assert c.sent is None and b.c['body']==2044+8192 and b.c['header']==1758+16384

def test_closed_parent_get_and_head_are_not_retried(tmp_path):
    b=budget(tmp_path);p=m.parent()
    for method,url in p['prior_keys']:
        with pytest.raises(ValueError,match='Previously attempted'):b.before(dict(method=method,url=url,body_cap=8192))
    assert b.c==p['costs'] and not (tmp_path/'requests.jsonl').exists()

@pytest.mark.parametrize('filename,version,coordinate_type',[(m.old.FILES[0],1,6),(m.old.FILES[1],2,5)])
def test_coherent_global_fixture_independently_decodes_fixed_cell_and_region(tmp_path,filename,version,coordinate_type):
    f=helpers.NativeFixture(filename,version,coordinate_type);raw=f.fetch(0,f.size-1)
    result=m.decode(raw,filename,tmp_path,'native')
    assert result['fixed_scalar']==f.value and result['independent_values_checked']==81
    assert result['coordinate_support']['latitude']['index']==529
    assert result['coordinate_support']['longitude']['index']==579
    assert result['region_values'][4][4]==f.value and not result['whole_native_body_retained']
    assert m.retained(tmp_path)<2048
    assert result['region_latitudes']==sorted(result['region_latitudes'],reverse=True)
    assert result['region_longitudes']==sorted(result['region_longitudes'])

def test_global_coordinate_sequence_damage_cannot_hide_outside_selected_cuts(tmp_path):
    f=helpers.NativeFixture();raw=bytearray(f.fetch(0,f.size-1))
    raw[f.lon_offset+1000*8:f.lon_offset+1001*8]=struct.pack('>d',42.)
    with pytest.raises(ValueError,match='regular/monotone'):m.decode(bytes(raw),f.filename,tmp_path,'bad')

@pytest.mark.parametrize('version',[1,2])
def test_scipy_independent_reader_uses_memoryview_without_whole_file_copy(tmp_path,version):
    np=pytest.importorskip('numpy');scipy=pytest.importorskip('scipy.io')
    p=tmp_path/'small.nc'
    with scipy.netcdf_file(p,'w',version=version) as f:
        f.createDimension('n',20000);v=f.createVariable('a','f',('n',));v[:]=np.arange(20000)
    raw=p.read_bytes();view=m.MemoryViewFile(raw)
    assert isinstance(view.read(len(raw)),memoryview)
    view.seek(0)
    with scipy.netcdf_file(view,'r',mmap=False) as f:assert float(f.variables['a'][19999])==19999

@pytest.mark.parametrize('raw',[b'CDF\x05'+b'\0'*100,b'\x89HDF\r\n\x1a\n'+b'\0'*100])
def test_unsupported_native_containers_stop_without_other_decoder(tmp_path,raw):
    with pytest.raises(Exception,match='container'):m.decode(raw,m.old.FILES[0],tmp_path,'unsupported')
    assert not list(tmp_path.iterdir())

def test_settlement_log_failure_keeps_reservation_for_final_receipt(tmp_path,monkeypatch):
    b=budget(tmp_path);original=b.event
    def event(name,**fields):
        if name=='request_settled':raise OSError('fixture interrupted durable settlement')
        return original(name,**fields)
    monkeypatch.setattr(b,'event',event);c=helpers.Connection(helpers.response(b'{}'))
    with pytest.raises(OSError):m.request_once(task(),b,lambda *a,**kw:c)
    r=m.reconcile(tmp_path/'requests.jsonl',m.parent()['costs'])
    assert r['unsettled'] and r['costs']['body']==2044+8192 and r['costs']['header']==1758+16384

def test_execute_unsupported_entity_stops_before_ldd_and_releases_lock(tmp_path,monkeypatch):
    out=tmp_path/'packet';out.mkdir();monkeypatch.setattr(m,'OUTPUT',out);monkeypatch.setattr(m,'BASE',tmp_path)
    p=m.plan();p['parent']['uparea_size']=40000;monkeypatch.setattr(m,'plan',lambda:p)
    pp=out/'plan.json';pp.write_text(json.dumps(p));a=dict(kind='glofas_coherent_authorization_v1',root_review_approved=True,
        network_token='root_serial_glofas_coherent_r01',plan=m.identity(pp),sources=m.sources(),limits=m.LIMITS,policy=m.POLICY,
        output=str(out),external_timeout_seconds=300,external_cleanup_seconds=15,expires_utc='2099-01-01T00:00:00Z')
    ap=out/'authority.json';ap.write_text(json.dumps(a));calls=[]
    def transport(t,b):
        calls.append(t);b.before(t);raw=b'\x89HDF\r\n\x1a\n'+b'\0'*(40000-8);b.c['body']+=len(raw)
        b.event('request_settled',request=b.current,clean=True,cumulative=dict(b.c))
        return raw,{},hashlib.sha256(raw).hexdigest()
    r=m.execute(pp,ap,lambda **kw:None,transport)
    assert r['status']=='HOLD' and len(calls)==1 and r['costs']['attempts']==3
    assert r['products'][0]['entity_bytes']==40000 and len((out/'receipt.json').read_bytes())<=16384
    assert not list(out.glob('*.nc')) and m.retained(out)<m.LIMITS['retained_bytes']
    import fcntl
    with (tmp_path/'packet.lock').open('a+b') as f:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    with pytest.raises(ValueError,match='restart'):m.execute(pp,ap,lambda **kw:None,transport)

def test_complete_two_product_fixture_receipt_is_bounded_and_routing_stays_separate(tmp_path,monkeypatch):
    out=tmp_path/'packet';out.mkdir();monkeypatch.setattr(m,'OUTPUT',out);monkeypatch.setattr(m,'BASE',tmp_path)
    fixtures=[helpers.NativeFixture(name) for name in m.old.FILES];p=m.plan();p['parent']['uparea_size']=fixtures[0].size
    monkeypatch.setattr(m,'plan',lambda:p);pp=out/'plan.json';pp.write_text(json.dumps(p))
    a=dict(kind='glofas_coherent_authorization_v1',root_review_approved=True,network_token='root_serial_glofas_coherent_r01',
        plan=m.identity(pp),sources=m.sources(),limits=m.LIMITS,policy=m.POLICY,output=str(out),
        external_timeout_seconds=300,external_cleanup_seconds=15,expires_utc='2099-01-01T00:00:00Z')
    ap=out/'authority.json';ap.write_text(json.dumps(a))
    def transport(t,b):
        b.before(t)
        if t['kind']=='metadata':
            payload=dict(results=[dict(type='attachment',title=m.old.FILES[1],id='att321',version=dict(number=1),
                extensions=dict(fileSize=fixtures[1].size),_links=dict(download='/download/attachments/242067380/'+m.old.FILES[1]+'?version=1&api=v2'))])
            raw=json.dumps(payload).encode()
        else:
            f=fixtures[m.old.FILES.index(t['filename'])];raw=f.fetch(0,f.size-1)
        b.c['body']+=len(raw);b.event('request_settled',request=b.current,clean=True,cumulative=dict(b.c))
        return raw,{},hashlib.sha256(raw).hexdigest()
    r=m.execute(pp,ap,lambda **kw:None,transport)
    assert len(r['products'])==2 and all(v['status']=='NATIVE_FIXED_CELL_AND_REGION_VERIFIED' for v in r['products'])
    assert r['routing']['status']=='INCOMPLETE_MISSING_OR_BOUNDARY' and r['routing']['scientific_catchment_correspondence']=='UNKNOWN'
    assert r['costs']['attempts']==5 and not r['source_eligibility'] and not r['historical_edition_certified']
    assert len((out/'receipt.json').read_bytes())<=16384 and m.retained(out)<48*1024

@pytest.mark.parametrize('size,allowed',[(39999,True),(40000,False)])
def test_exact_ldd_object_size_must_fit_remaining_cumulative_allowance(tmp_path,size,allowed):
    b=budget(tmp_path);b.c.update(attempts=4,body=m.LIMITS['body_wire_bytes']-39999)
    t=whole(size);t.update(filename=m.old.FILES[1],url=t['url'].replace(m.old.FILES[0],m.old.FILES[1]))
    guards=[];b.guard=lambda **kw:guards.append(kw)
    if allowed:
        b.before(t);assert b.c['attempts']==5 and len(guards)==1
    else:
        c=helpers.Connection(helpers.response(b'x'*size))
        with pytest.raises(ValueError,match='cumulative allowance'):m.request_once(t,b,lambda *a,**kw:c)
        assert c.sent is None and guards==[] and b.c['attempts']==4 and not (tmp_path/'requests.jsonl').exists()
