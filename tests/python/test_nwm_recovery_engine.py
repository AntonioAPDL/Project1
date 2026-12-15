import importlib.util
import io
import json
from pathlib import Path
import time
import pytest

SPEC=importlib.util.spec_from_file_location('engine',Path(__file__).resolve().parents[2]/'scripts/nwm_recovery_engine.py')
e=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(e)
K='nwm.20220602/medium_range_mem1/nwm.t12z.medium_range.channel_rt_1.f012.conus.nc'


def native(**changes):
    h5py=pytest.importorskip('h5py');np=pytest.importorskip('numpy');out=io.BytesIO()
    with h5py.File(out,'w') as h:
        ids=h.create_dataset('feature_id',data=np.array([99,17682474],dtype='i4'));ids.make_scale('feature_id')
        flow=h.create_dataset('streamflow',data=np.array([11,72],dtype='i4'));flow.dims[0].attach_scale(ids)
        flow.attrs.update(units='m3 s-1',scale_factor=np.float32(.01),add_offset=0.,valid_range=[0,100],_FillValue=-9999)
        h.attrs.update(NWM_version_number='v2.1',model_configuration='medium_range',model_output_type='channel_rt',ensemble_member_number='1',model_initialization_time='2022-06-02_12:00:00',model_output_valid_time='2022-06-03_00:00:00')
        for k,v in changes.items():
            if k.startswith('flow:'):flow.attrs[k[5:]]=v
            elif k=='raw':flow[1]=v
            else:h.attrs[k]=v
    return out.getvalue()


def test_native_and_independent_arithmetic():
    raw=native();r=e.decode(io.BytesIO(raw),dict(key=K,index=1))
    assert r['value_cms']==72*0.009999999776482582
    assert e.independent_scalar(io.BytesIO(raw),1)==r['value_cms']
    assert e.decode(io.BytesIO(raw),dict(key=K,allow_scan=True))==r


@pytest.mark.parametrize('changes,pattern',[
    ({'NWM_version_number':'v2.2'},'VERSION'),({'model_output_valid_time':'2022-06-03_01:00:00'},'TIME'),
    ({'ensemble_member_number':'2'},'MEMBER'),({'flow:units':'ft3/s'},'UNITS'),
    ({'raw':-9999},'MISSING'),({'flow:valid_range':[0,50]},'RANGE'),
    ({'flow:scale_factor':0.},'PHYSICAL'),({'flow:_Unsigned':'true'},'UNSIGNED')])
def test_native_refusals(changes,pattern):
    with pytest.raises(ValueError,match=pattern):e.decode(io.BytesIO(native(**changes)),dict(key=K,index=1))


def test_wrong_index_no_scan_fallback():
    with pytest.raises(ValueError,match='INDEX'):e.decode(io.BytesIO(native()),dict(key=K,index=0))


def test_v12_uses_explicit_older_native_version():
    h5py=pytest.importorskip('h5py');raw=io.BytesIO(native())
    with h5py.File(raw,'r+') as h:
        for k in ('NWM_version_number','model_configuration','model_output_type','ensemble_member_number'):del h.attrs[k]
        h.attrs['model_version']='NWM 1.2';h.attrs['model_initialization_time']='2018-12-31_00:00:00';h.attrs['model_output_valid_time']='2019-01-01_00:00:00'
    k='nwm.20181231/medium_range/nwm.t00z.medium_range.channel_rt.f024.conus.nc'
    assert e.decode(io.BytesIO(raw.getvalue()),dict(key=k,index=1))['expected_version']=='v1.2'
    with h5py.File(raw,'r+') as h:h.attrs['model_version']='NWM 2.0'
    with pytest.raises(ValueError,match='V12'):e.decode(io.BytesIO(raw.getvalue()),dict(key=k,index=1))


@pytest.mark.parametrize('bad',['../file','nwm.20220602/medium_range_mem2/nwm.t12z.medium_range.channel_rt_1.f012.conus.nc','https://other'])
def test_unsafe_key(bad):
    with pytest.raises(ValueError):e.selection(bad)


def test_cache_only_never_supplies_zeros():
    r=e.Ranges(None,dict(length=65536),{0:b'a'*65536});r.seek(4);assert r.read(3)==b'aaa'
    with pytest.raises(ValueError,match='CACHE'):e.Ranges(None,dict(length=65536)).read(8)


class Socket:
    def __init__(self,raw):self.raw=raw
    def makefile(self,*a,**k):return io.BytesIO(self.raw)
    def settimeout(self,*a):pass


class Connection:
    def __init__(self,raw):self.raw=raw
    def request(self,*args,**kw):self.sent=(args,kw)
    def getresponse(self):
        r=self.response_class(Socket(self.raw));r.begin();return r
    def close(self):pass


def transport(raw):
    return e.Transport(K,time.monotonic()+60,connection_factory=lambda *a,**k:Connection(raw))


def response(status=206,**override):
    h={'Content-Length':'4','Content-Range':'bytes 0-3/100','ETag':'"'+'a'*32+'"','x-goog-generation':'123'};h.update(override)
    return (f'HTTP/1.1 {status} Test\r\n'+''.join(f'{k}: {v}\r\n' for k,v in h.items())+'\r\n').encode()+b'abcd'


def test_real_http_parser_and_pinned_range():
    t=transport(response());h,data=t.request('GET',generation='123',etag='"'+'a'*32+'"',start=0,end=3,length=100)
    assert data==b'abcd' and t.body==4 and t.requests[0]['uncertain_body']==0


@pytest.mark.parametrize('raw',[response(status=200),response(**{'x-goog-generation':'124'}),response(**{'Content-Range':'bytes 0-3/101'}),response(**{'Content-Encoding':'gzip'}),response(**{'Location':'https://other'}),response(status=503)])
def test_transport_refuses_unqualified_response(raw):
    t=transport(raw)
    with pytest.raises(RuntimeError):t.request('GET',generation='123',etag='"'+'a'*32+'"',start=0,end=3,length=100)
    assert t.body==4 and len(t.requests)==1


def test_head_and_duplicate_headers():
    raw=response(status=200,**{'Content-Length':'100'})
    t=transport(raw);h,data=t.request('HEAD');assert data==b'' and t.body==0
    bad=response().replace(b'ETag: ',b'x-goog-generation: 123\r\nETag: ')
    with pytest.raises(RuntimeError,match='DUPLICATE'):transport(bad).request('GET',generation='123',etag='"'+'a'*32+'"',start=0,end=3,length=100)


def test_batch_refuses_engine_mismatch_before_requests(tmp_path):
    manifest=tmp_path/'m.json';manifest.write_text(json.dumps(dict(engine_sha256='0'*64,workers=1,tasks=[])))
    with pytest.raises(ValueError,match='ENGINE'):e.batch(manifest,tmp_path/'out')
