"""Bounded offline packet, transport, independent-CDF and finite-routing checks."""
from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path
import struct
import time
import pytest

PATH=Path(__file__).resolve().parents[2]/'scripts/qualify_glofas_native_routing.py'
spec=importlib.util.spec_from_file_location('glofas_native',PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def attachment(filename=m.FILES[0]):
    return dict(size=1,results=[dict(type='attachment',title=filename,id='att123',version=dict(number=1),
        _expandable=dict(container='/rest/api/content/242067380'),
        _links=dict(download='/download/attachments/242067380/'+filename+'?version=1&api=v2'))])

def packname(name):
    raw=name.encode();return struct.pack('>I',len(raw))+raw+b'\0'*((-len(raw))%4)
def attrs(values):
    if not values:return b'\0'*8
    raw=struct.pack('>II',12,len(values))
    for name,kind,value in values:
        body=value.encode() if kind==2 else struct.pack('>'+m.TYPES[kind][0]*len(value),*value)
        n=len(body) if kind==2 else len(value)
        raw+=packname(name)+struct.pack('>II',kind,n)+body+b'\0'*((-len(body))%4)
    return raw

class NativeFixture:
    """Virtual global-sized array with <50 KiB materialized; no large file."""
    def __init__(self,filename=m.FILES[0],version=1,coordinate_type=6):
        self.filename=filename;self.version=version
        cw=m.TYPES[coordinate_type][1];cc=m.TYPES[coordinate_type][0]
        self.lon_offset=1024;self.lat_offset=1024+3600*cw;self.field_offset=self.lat_offset+1500*cw
        kind=5 if filename==m.FILES[0] else 1;self.width=m.TYPES[kind][1]
        self.value=300000000 if kind==5 else 2
        self.size=self.field_offset+1500*3600*self.width
        dims=struct.pack('>II',10,2)+packname('latitude')+struct.pack('>I',1500)+packname('longitude')+struct.pack('>I',3600)
        raw=b'CDF'+bytes([version])+b'\0'*4+dims+attrs([])+struct.pack('>II',11,3)
        specs=[('longitude',[1],coordinate_type,attrs([('units',2,'degrees_east')]),3600*cw,self.lon_offset),
            ('latitude',[0],coordinate_type,attrs([('units',2,'degrees_north')]),1500*cw,self.lat_offset),
            ('uparea' if kind==5 else 'ldd',[0,1],kind,
             attrs([('units',2,'m2' if kind==5 else '-'),('_FillValue',kind,[-3.4028234663852886e38] if kind==5 else [0])]),
             1500*3600*self.width,self.field_offset)]
        for name,ids,k,a,size,begin in specs:
            raw+=packname(name)+struct.pack('>I',len(ids))+struct.pack('>'+'I'*len(ids),*ids)+a+struct.pack('>II',k,size)+struct.pack('>Q' if version==2 else '>I',begin)
        self.parts=[(0,raw),(self.lon_offset,struct.pack('>'+cc*3600,*[-179.95+.1*i for i in range(3600)])),
            (self.lat_offset,struct.pack('>'+cc*1500,*[89.95-.1*i for i in range(1500)])),
            (self.field_offset+(529*3600+579)*self.width,struct.pack('>'+m.TYPES[kind][0],self.value))]
    def fetch(self,start,end):
        out=bytearray(end-start+1)
        for offset,raw in self.parts:
            left=max(start,offset);right=min(end+1,offset+len(raw))
            if left<right:out[left-start:right-start]=raw[left-offset:right-offset]
        return bytes(out)

def metadata_task():return dict(kind='metadata',method='GET',url=m.metadata_url(m.FILES[0]),body_cap=16384)
def budget(tmp_path,deadline=None):return m.Budget(tmp_path,lambda **kw:None,time.monotonic()+30 if deadline is None else deadline)
def response(body=b'{}',status='200 OK',headers=None):
    fields={'Content-Length':str(len(body))};fields.update(headers or {})
    return ('HTTP/1.1 '+status+'\r\n'+''.join(k+': '+v+'\r\n' for k,v in fields.items())+'\r\n').encode()+body

class Socket:
    def __init__(self,raw,fragment=False):self.raw=raw;self.fragment=fragment
    def makefile(self,mode,buffering):
        assert buffering==0
        class Fragments(io.BytesIO):
            def read(self,n=-1):return super().read(min(n,3) if n>=0 else 3)
        return Fragments(self.raw) if self.fragment else io.BytesIO(self.raw)
    def settimeout(self,seconds):assert 0<seconds<=30
class Connection:
    def __init__(self,raw,fragment=False):self.raw=raw;self.fragment=fragment;self.sent=None
    def request(self,*a,**kw):self.sent=(a,kw)
    def getresponse(self):
        r=self.response_class(Socket(self.raw,self.fragment));r.begin();return r
    def close(self):pass

def http(tmp_path,raw,task=None,fragment=False):
    connection=Connection(raw,fragment)
    b=budget(tmp_path)
    result=m.request_once(task or metadata_task(),b,connection_factory=lambda *a,**kw:connection)
    return result,b,connection


def test_metadata_url_and_native_attachment_are_frozen():
    value=m.attachment(attachment(),m.FILES[0])
    assert value['url'].startswith('https://confluence.ecmwf.int/download/attachments/242067380/')
    assert value['attachment_version']==1

@pytest.mark.parametrize('change',['title','type','parent','version','host','scheme','extraquery','fragment','multiple','pagination'])
def test_attachment_refuses_selector_changes(change):
    p=attachment();r=p['results'][0]
    if change=='title':r['title']='other.nc'
    elif change=='type':r['type']='page'
    elif change=='parent':r['_expandable']['container']='/rest/api/content/other'
    elif change=='version':r['version']['number']=2
    elif change=='host':r['_links']['download']='https://evil.invalid/a?version=1'
    elif change=='scheme':r['_links']['download']='http://confluence.ecmwf.int/a?version=1'
    elif change=='extraquery':r['_links']['download']+='&token=secret'
    elif change=='fragment':r['_links']['download']+='#fragment'
    elif change=='multiple':p['results'].append(deepcopy(r))
    elif change=='pagination':p['_links']={'next':'more'}
    with pytest.raises(m.Hold):m.attachment(p,m.FILES[0])

@pytest.mark.parametrize('filename',m.FILES)
@pytest.mark.parametrize('version',[1,2])
def test_virtual_cdf_fixed_coordinate_and_scalar_extraction(filename,version):
    obj=NativeFixture(filename,version);cdf=m.CDF(obj.fetch(0,32767),obj.size)
    result=m.fixed_native(cdf,filename,obj.fetch)
    assert result['native_value']==obj.value
    assert result['field_indices']==[529,579]
    assert result['native_scalar_extraction']=='PASS'
    assert result['source_eligibility'] is False
    assert result['routed_catchment_correspondence']=='UNKNOWN'

@pytest.mark.parametrize('version',[1,2])
def test_scipy_independent_decoder_small_native_values(tmp_path,version):
    np=pytest.importorskip('numpy');scipy=pytest.importorskip('scipy.io')
    path=tmp_path/'small.nc'
    with scipy.netcdf_file(path,'w',version=version) as f:
        f.createDimension('latitude',2);f.createDimension('longitude',3)
        v=f.createVariable('uparea','f',('latitude','longitude'));v.units='m2'
        v[:]=np.array([[10.,20.,30.],[40.,50.,60.]],dtype='float32')
    raw=path.read_bytes();cdf=m.CDF(raw,len(raw));v=cdf.variable_named('uparea')
    with scipy.netcdf_file(path,'r',mmap=False) as independent:
        for i in range(2):
            for j in range(3):
                start=cdf.offset(v,[i,j])
                assert cdf.scalar(v,raw[start:start+4])==float(independent.variables['uparea'][i,j])

@pytest.mark.parametrize('raw',[b'CDF\x05'+b'\0'*100,b'\x89HDF\r\n\x1a\n'+b'\0'*100,b'notCDF'])
def test_unsupported_container_holds_without_fallback(raw):
    with pytest.raises(m.Hold,match='container'):m.CDF(raw,100000)

def test_prefix_truncation_and_impossible_offsets_refused():
    f=NativeFixture();raw=f.fetch(0,32767)
    with pytest.raises(m.Hold):m.CDF(raw[:30],f.size)
    with pytest.raises(m.Hold):m.CDF(raw,1000)
    cdf=m.CDF(raw,f.size);v=cdf.variable_named('uparea')
    with pytest.raises(m.Hold):cdf.offset(v,[1500,0])
    with pytest.raises(m.Hold):cdf.offset(v,[0])
    with pytest.raises(m.Hold):cdf.scalar(v,struct.pack('>f',-3.4028234663852886e38))

def test_coordinate_or_ldd_semantics_cannot_be_changed():
    f=NativeFixture(m.FILES[1]);cdf=m.CDF(f.fetch(0,32767),f.size)
    cdf.variable_named('latitude')['attrs']['units']='radians'
    with pytest.raises(m.Hold):m.fixed_native(cdf,m.FILES[1],f.fetch)
    cdf=m.CDF(f.fetch(0,32767),f.size);cdf.variable_named('ldd')['attrs']['units']='metres'
    with pytest.raises(m.Hold):m.fixed_native(cdf,m.FILES[1],f.fetch)


def test_clean_metadata_uses_counted_unbuffered_wire(tmp_path):
    (body,h),b,c=http(tmp_path,response(b'{"ok":true}'),fragment=True)
    assert body==b'{"ok":true}'
    assert b.c['body']==len(body) and b.c['uncertain_body']==0
    assert b.c['header']>0
    assert c.sent[1]['headers']['Accept-Encoding']=='identity'
    assert c.sent[1]['headers']['Connection']=='close'
    assert [json.loads(line)['event'] for line in (tmp_path/'requests.jsonl').read_text().splitlines()][-1]=='request_settled'

@pytest.mark.parametrize('status,headers',[('503 Service Unavailable',{}),('302 Found',{'Location':'https://other.invalid/'}),
    ('429 Too Many Requests',{'Retry-After':'60'}),('200 OK',{'Content-Encoding':'gzip'}),('200 OK',{'Content-Length':'20000'})])
def test_nonclean_response_conservatively_charges_body_without_retry(tmp_path,status,headers):
    b=budget(tmp_path);c=Connection(response(b'error',status,headers))
    with pytest.raises(m.Hold):m.request_once(metadata_task(),b,lambda *a,**kw:c)
    assert b.c['attempts']==1 and b.c['body']==16384 and b.c['uncertain_body']==16384
    assert b.c['header']>0
    with pytest.raises(m.Hold,match='already attempted'):m.request_once(metadata_task(),b,lambda *a,**kw:c)


def test_truncated_body_and_headers_account_uncertainty(tmp_path):
    b=budget(tmp_path);c=Connection(response(b'ab',headers={'Content-Length':'10'}))
    with pytest.raises(m.Hold):m.request_once(metadata_task(),b,lambda *a,**kw:c)
    assert b.c['body']==16384 and b.c['uncertain_body']==16382
    other=tmp_path/'header';other.mkdir();b=budget(other);c=Connection(b'broken status\r\n')
    with pytest.raises(Exception):m.request_once(metadata_task(),b,lambda *a,**kw:c)
    assert b.c['header']==16384 and b.c['body']==16384


def test_exact_range_and_strong_etag_verified(tmp_path):
    url=m.attachment(attachment(),m.FILES[0])['url'];obj={'size':10000,'etag':'"same"'}
    task=dict(kind='range',method='GET',url=url,start=10,end=13,body_cap=4,object=obj)
    (body,h),b,c=http(tmp_path,response(b'data','206 Partial Content',{'ETag':'"same"','Content-Range':'bytes 10-13/10000'}),task)
    assert body==b'data' and b.c['body']==4
    assert c.sent[1]['headers']['Range']=='bytes=10-13'
    assert c.sent[1]['headers']['If-Match']=='"same"'

@pytest.mark.parametrize('case',['ignored_range','wrong_range','generation','weak_etag','no_etag','chunked'])
def test_native_range_refuses_wrong_object_or_protocol(tmp_path,case):
    url=m.attachment(attachment(),m.FILES[0])['url'];obj={'size':10000,'etag':'"same"'}
    task=dict(kind='range',method='GET',url=url,start=10,end=13,body_cap=4,object=obj)
    status='200 OK' if case=='ignored_range' else '206 Partial Content'
    headers={'ETag':'"same"','Content-Range':'bytes 10-13/10000'}
    if case=='wrong_range':headers['Content-Range']='bytes 11-14/10000'
    if case=='generation':headers['ETag']='"changed"'
    if case=='weak_etag':headers['ETag']='W/"same"'
    if case=='no_etag':headers.pop('ETag')
    if case=='chunked':headers['Transfer-Encoding']='chunked'
    b=budget(tmp_path);c=Connection(response(b'data',status,headers))
    with pytest.raises(m.Hold):m.request_once(task,b,lambda *a,**kw:c)
    assert b.c['body']==4 and b.c['uncertain_body']==4


def test_deadline_and_resource_refusal_precede_http(tmp_path):
    b=budget(tmp_path,time.monotonic()-1)
    with pytest.raises(m.Hold):m.request_once(metadata_task(),b,lambda *a,**kw:pytest.fail('network'))
    assert b.c['attempts']==0
    b=budget(tmp_path);b.guard=lambda **kw:(_ for _ in ()).throw(m.Hold('resource refusal'))
    with pytest.raises(m.Hold):m.request_once(metadata_task(),b,lambda *a,**kw:pytest.fail('network'))
    assert b.c['attempts']==0


def test_closed_local_contributors_do_not_authorize_native_region():
    w=[[5]*5 for _ in range(5)];w[2][1]=6;w[1][2]=2
    result=m.contributors(w,(2,2))
    assert result['status']=='CLOSED_WITHIN_REGION'
    assert result['contributors']==[[1,2],[2,1],[2,2]]
    assert result['regional_native_downloads_executed'] is False

def test_missing_neighbor_and_boundary_contributors_hold_closure():
    w=[[5]*5 for _ in range(5)];w[1][1]=None
    assert m.contributors(w,(2,2))['status']=='INCOMPLETE_MISSING_OR_BOUNDARY'
    w=[[5]*5 for _ in range(5)];w[0][2]=2;w[1][2]=2
    assert m.contributors(w,(2,2))['reachable_boundary'] is True

@pytest.mark.parametrize('problem',['cycle','badcode','missingtarget','oversize'])
def test_invalid_finite_ldd_network_refused(problem):
    w=[[5]*5 for _ in range(5)]
    if problem=='cycle':w[2][1]=6;w[2][2]=4
    elif problem=='badcode':w[1][1]=11
    elif problem=='missingtarget':w[2][2]=0
    elif problem=='oversize':w=[[5]*10 for _ in range(10)]
    with pytest.raises(m.Hold):m.contributors(w,(2,2))


def test_packet_caps_and_output_are_exclusive(tmp_path):
    b=budget(tmp_path);b.c['attempts']=12
    with pytest.raises(m.Hold):b.before(metadata_task())
    m.save(tmp_path,'once.json',{'status':'HOLD'})
    with pytest.raises(m.Hold):m.save(tmp_path,'once.json',{})
    with pytest.raises(m.Hold):m.save_bytes(tmp_path,'too_large',b'x'*m.LIMITS['retained_bytes'])


def prepare_authority(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'STAGE',tmp_path)
    (tmp_path/'scope.r01.json').write_text('{"source_adopted":false}')
    out=tmp_path/'glofas_r01';out.mkdir()
    p=out/'plan.json';p.write_text(json.dumps(m.plan()))
    a=out/'authorization.json';a.write_text(json.dumps(dict(kind='glofas_fixed_native_authorization_v1',root_review_approved=True,
        network_token='root_serial_glofas_r01',plan=m.identity(p),source_bindings=m.source_bindings(),limits=m.LIMITS,
        output=str(out.resolve()),expires_utc='2099-01-01T00:00:00Z',external_timeout_seconds=180,external_cleanup_seconds=15)))
    return p,a,out

@pytest.mark.parametrize('field',['root_review_approved','network_token','limits','source_bindings','expires_utc'])
def test_missing_or_expired_exact_network_authority_refuses_before_transport(tmp_path,monkeypatch,field):
    p,a,out=prepare_authority(tmp_path,monkeypatch);auth=m.read(a)
    auth[field]='2000-01-01T00:00:00Z' if field=='expires_utc' else None;a.write_text(json.dumps(auth))
    with pytest.raises(m.Hold):m.execute(p,a,out,lambda **kw:None,transport=lambda *a:pytest.fail('network'))
    assert not (out/'requests.jsonl').exists()


def fixture_settle(task,b,body,headers):
    b.c['body']+=len(body)
    b.event('request_settled',request=b.current,clean=True,cumulative=dict(b.c))
    return body,headers


def test_full_fixture_packet_extracts_both_fields_without_adoption_or_region(tmp_path,monkeypatch):
    p,a,out=prepare_authority(tmp_path,monkeypatch);fixtures={f:NativeFixture(f) for f in m.FILES}
    def fake(task,b):
        b.before(task)
        f=next(f for f in m.FILES if f in task['url']);v=fixtures[f]
        if task['kind']=='metadata':return fixture_settle(task,b,json.dumps(attachment(f)).encode(),{})
        if task['kind']=='head':return fixture_settle(task,b,b'',{'Content-Length':str(v.size),'ETag':'"stable"'})
        return fixture_settle(task,b,v.fetch(task['start'],task['end']),{})
    receipt=m.execute(p,a,out,lambda **kw:None,transport=fake)
    assert receipt['status']=='FIXED_NATIVE_CELL_VERIFIED_ROUTING_AND_EDITION_HELD'
    assert len(receipt['products'])==2
    assert receipt['source_adopted'] is False and receipt['regional_native_downloads_authorized'] is False
    assert receipt['costs']['attempts']==10
    with pytest.raises(m.Hold,match='consumed'):m.execute(p,a,out,lambda **kw:None,transport=fake)


def test_unsupported_container_saves_hold_and_consumes_single_use_authority(tmp_path,monkeypatch):
    p,a,out=prepare_authority(tmp_path,monkeypatch)
    def fake(task,b):
        b.before(task)
        if task['kind']=='metadata':return fixture_settle(task,b,json.dumps(attachment()).encode(),{})
        if task['kind']=='head':return fixture_settle(task,b,b'',{'Content-Length':'50000','ETag':'"stable"'})
        return fixture_settle(task,b,b'\x89HDF\r\n\x1a\n'+b'\0'*32760,{})
    r=m.execute(p,a,out,lambda **kw:None,transport=fake)
    assert r['status']=='HOLD' and 'container' in r['error']['message']
    assert r['costs']['attempts']==3 and len(r['products'])==1
    assert (out/'receipt.json').exists()


@pytest.mark.parametrize('filename',m.FILES)
def test_float32_coordinate_precision_uses_nominal_step_without_drift(filename):
    obj=NativeFixture(filename,coordinate_type=5)
    cdf=m.CDF(obj.fetch(0,32767),obj.size)
    result=m.fixed_native(cdf,filename,obj.fetch)
    assert result['field_indices']==[529,579]
    assert result['native_value']==obj.value
    assert result['native_coordinate_support']['latitude']['step']==-.1
    assert result['native_coordinate_support']['latitude']['selected_native_precision_bound']<.0001


def test_float32_precision_cannot_admit_a_neighboring_cell():
    obj=NativeFixture(coordinate_type=5);cdf=m.CDF(obj.fetch(0,32767),obj.size)
    v=cdf.variable_named('latitude');offset=cdf.offset(v,[529])
    def wrong(start,end):
        if start==offset:return struct.pack('>f',37.15)
        return obj.fetch(start,end)
    with pytest.raises(m.Hold,match='Selected static coordinate'):m.fixed_native(cdf,m.FILES[0],wrong)



def test_guard_delay_cannot_send_request_after_deadline(tmp_path):
    b=budget(tmp_path)
    b.guard=lambda **kw:setattr(b,'deadline',time.monotonic()-1)
    c=Connection(response())
    with pytest.raises(m.Hold,match='deadline'):m.request_once(metadata_task(),b,lambda *a,**kw:c)
    assert c.sent is None
    assert m.reconcile_ledger(tmp_path/'requests.jsonl')['costs']==b.c


def test_failed_settlement_keeps_full_durable_reservation(tmp_path,monkeypatch):
    b=budget(tmp_path);original=b.event
    def interrupted(event,**fields):
        if event in ('response_headers','request_settled'):raise OSError('fixture ledger interruption')
        return original(event,**fields)
    monkeypatch.setattr(b,'event',interrupted)
    c=Connection(response())
    with pytest.raises(OSError):m.request_once(metadata_task(),b,lambda *a,**kw:c)
    replay=m.reconcile_ledger(tmp_path/'requests.jsonl')
    assert replay['unsettled_request_fully_reserved'] is True
    assert replay['costs']==dict(attempts=1,body=16384,header=16384,uncertain_body=16384,uncertain_header=16384)


def test_partial_last_ledger_record_cannot_reduce_open_reservation(tmp_path):
    b=budget(tmp_path);b.before(metadata_task())
    with (tmp_path/'requests.jsonl').open('ab') as h:h.write(b'{"event":"response_headers"')
    result=m.reconcile_ledger(tmp_path/'requests.jsonl')
    assert result['trailing_incomplete_record'] is True
    assert result['costs']['body']==result['costs']['header']==16384


def test_execute_receipt_preserves_interrupted_accounting(tmp_path,monkeypatch):
    p,a,out=prepare_authority(tmp_path,monkeypatch);original=m.Budget.event
    def interrupted(self,event,**fields):
        if event in ('response_headers','request_settled'):raise OSError('fixture ledger interruption')
        return original(self,event,**fields)
    monkeypatch.setattr(m.Budget,'event',interrupted)
    transport=lambda task,b:m.request_once(task,b,lambda *a,**kw:Connection(response()))
    result=m.execute(p,a,out,lambda **kw:None,transport)
    assert result['status']=='HOLD'
    assert result['accounting']['unsettled_request_fully_reserved'] is True
    assert result['costs']['header']==result['costs']['body']==16384
