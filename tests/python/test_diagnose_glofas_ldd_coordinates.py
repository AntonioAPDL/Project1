"""Evidence-first coordinate diagnostics; no live HTTP or old-source mutation."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import time
from types import SimpleNamespace
import pytest
import numpy as np

PATH=Path(__file__).resolve().parents[2]/'scripts/diagnose_glofas_ldd_coordinates.py'
s=importlib.util.spec_from_file_location('coordinate_diagnostic',PATH);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)


@pytest.fixture(autouse=True)
def worker_memory(monkeypatch):monkeypatch.setattr(m.old,'peak_rss_bytes',lambda:100*1024**2)


def vector(axis,mode='direct',ascending=False,positive=False):
    n=1500 if axis=='latitude' else 3600;start=89.95 if axis=='latitude' else (.05 if positive else -179.95);step=-.1 if axis=='latitude' else .1
    if mode=='arange':v=np.arange(start,start+n*step,step)[:n]
    elif mode=='drift':v=np.arange(np.float32(start),np.float32(start+n*step),np.float32(step),dtype='f4')[:n].astype('f8')
    else:
        v=start+np.arange(n)*step
        if mode=='promoted':v=v.astype('f4').astype('f8')
        if mode=='float32':v=v.astype('f4')
        if mode=='shift':v+=.05
        if mode=='outlier':v[n//2]+=1.e-7
        if mode=='nonmonotone':v[1]=v[0]
    return v[::-1] if ascending else v


def assessment(axis,mode='direct',**kwargs):
    v=vector(axis,mode,**kwargs);return m.assess_axis(v,v.dtype,axis,dict(units='degrees_north' if axis=='latitude' else 'degrees_east'))


@pytest.mark.parametrize('axis',['latitude','longitude'])
@pytest.mark.parametrize('mode',['direct','arange','promoted','float32'])
def test_precise_construction_and_exact_float32_quantization_qualify(axis,mode):
    r=assessment(axis,mode)
    assert r['status']=='PASS' and r['bad_count']==0
    assert r['fixed_index']==(529 if axis=='latitude' else 579)
    assert r['region_canonical_centidegrees'][4]==(3705 if axis=='latitude' else -12205)
    if mode in ('promoted','float32'):assert r['encoding']=='exact_nominal_binary32_quantization'


@pytest.mark.parametrize('axis',['latitude','longitude'])
@pytest.mark.parametrize('mode',['drift','shift','outlier','nonmonotone'])
def test_accumulated_drift_wrong_cell_and_malformed_vectors_remain_HOLD(axis,mode):
    assert assessment(axis,mode)['status']=='HOLD'


def test_axis_orientation_and_longitude_convention_are_canonical():
    for axis,kw in [('latitude',dict(ascending=True)),('longitude',dict(ascending=True)),('longitude',dict(positive=True))]:
        a=assessment(axis,'arange',**kw);b=assessment(axis,'direct')
        assert a['status']=='PASS' and a['region_canonical_centidegrees']==b['region_canonical_centidegrees']


@pytest.mark.parametrize('fill,status',[(1000.,'PASS'),(89.95,'HOLD'),('unsupported','HOLD')])
def test_coordinate_declared_missing_values_are_checked(fill,status):
    v=vector('latitude');a=dict(units='degrees_north',_FillValue=fill)
    assert m.assess_axis(v,v.dtype,'latitude',a)['status']==status


def fixture(path,mode='arange',case='valid'):
    import netCDF4
    with netCDF4.Dataset(path,'w',format='NETCDF4') as d:
        for axis in ('latitude','longitude'):
            a=vector(axis,mode);d.createDimension(axis,len(a));v=d.createVariable(axis,'f8',(axis,));v.units='degrees_north' if axis=='latitude' else 'degrees_east';v[:]=a
        f=d.createVariable('ldd','u1',('latitude','longitude'),fill_value=255);f.units='-' if case!='units' else 'm';f[529,579]=10 if case=='code' else 2
    return path.read_bytes()


def test_capture_preserves_full_vectors_and_independent_oracle_before_failed_contract(tmp_path):
    raw=fixture(tmp_path/'synthetic.nc','drift');out=tmp_path/'out';out.mkdir()
    vectors,layout=m.capture(raw,out)
    assert (out/'latitude.decoded_vector.bin').stat().st_size==12000
    assert (out/'longitude.decoded_vector.bin').stat().st_size==28800
    assert all(r['same_values'] for r in m.read(out/'ldd.coordinate_oracle.json').values())
    assert all(m.assess_axis(v,v.dtype,a,layout['coordinates'][a]['attributes'])['status']=='HOLD' for a,v in vectors.items())
    for axis in vectors:
        ref=layout['coordinates'][axis]['decoded_vector'];assert m.identity(ref['path'])==ref
        assert np.array_equal(np.frombuffer(Path(ref['path']).read_bytes(),dtype=layout['coordinates'][axis]['dtype']),vectors[axis])
    assert m.old.native.retained(out)<50*1024


@pytest.mark.parametrize('mode',['arange','promoted'])
def test_independent_field_decode_and_nominal_pair_support_survive_encoding_differences(tmp_path,mode):
    raw=fixture(tmp_path/'synthetic.nc',mode);out=tmp_path/'out';out.mkdir();vectors,layout=m.capture(raw,out)
    aa={axis:m.assess_axis(v,v.dtype,axis,layout['coordinates'][axis]['attributes']) for axis,v in vectors.items()}
    region=m.decode_field(raw,out,vectors,layout,aa);p=m.physical(m.parent(),aa,region)
    assert region['fixed_scalar']==2 and region['independent_values_checked']==81
    assert p['shared_nominal_grid_support_verified'] and not p['bitwise_native_grid_equality'] and not p['source_adopted']
    assert p['native_upstream_area_km2']==98.720064 and p['routing']['status']=='INCOMPLETE_MISSING_OR_BOUNDARY'


@pytest.mark.parametrize('case',['code','units'])
def test_scientific_field_errors_keep_evidence_and_fail(tmp_path,case):
    raw=fixture(tmp_path/'synthetic.nc',case=case);out=tmp_path/'out';out.mkdir();vv,ll=m.capture(raw,out)
    aa={a:m.assess_axis(v,v.dtype,a,ll['coordinates'][a]['attributes']) for a,v in vv.items()}
    with pytest.raises(ValueError):m.decode_field(raw,out,vv,ll,aa)
    assert (out/'ldd.layout.json').exists() and (out/'longitude.decoded_vector.bin').exists()
    assert m.read(out/'ldd.raw_region.json')['original_integer_values'][4][4]==(10 if case=='code' else 2)


@pytest.mark.parametrize('case',['nan_fill','zero_dimensional','large_attribute'])
def test_unsupported_scientific_attributes_cannot_prevent_original_evidence_capture(tmp_path,case):
    import h5py
    path=tmp_path/'synthetic.nc';fixture(path)
    with h5py.File(path,'a') as f:
        if case=='nan_fill':f['ldd'].attrs['_FillValue']=np.asarray(float('nan'))
        elif case=='zero_dimensional':f['ldd'].attrs['scale_factor']=np.asarray(float('nan'))
        else:f['ldd'].attrs['units']='x'*4096
    out=tmp_path/'out';out.mkdir();vv,ll=m.capture(path.read_bytes(),out)
    assert m.attr(np.asarray(1.0))==1.0
    assert (out/'latitude.decoded_vector.bin').stat().st_size==12000
    assert (out/'longitude.decoded_vector.bin').stat().st_size==28800
    assert m.read(out/'ldd.raw_region.json')['original_integer_values'][4][4]==2
    aa={a:m.assess_axis(v,v.dtype,a,ll['coordinates'][a]['attributes']) for a,v in vv.items()}
    with pytest.raises(ValueError):m.decode_field(path.read_bytes(),out,vv,ll,aa)
    meta=m.read(out/'ldd.scientific_attributes.json')['field']['attributes']
    if case=='nan_fill':assert meta['_FillValue']['nonfinite_numeric']=='nan'
    elif case=='zero_dimensional':assert meta['scale_factor']['nonfinite_numeric']=='nan'
    else:assert meta['units']['unsupported_large_attribute']


def test_coordinate_nan_fill_does_not_mask_any_finite_coordinate_or_lose_evidence(tmp_path):
    import h5py
    path=tmp_path/'synthetic.nc';fixture(path)
    with h5py.File(path,'a') as f:f['latitude'].attrs['_FillValue']=np.asarray(float('nan'))
    out=tmp_path/'out';out.mkdir();vv,ll=m.capture(path.read_bytes(),out)
    assert ll['coordinates']['latitude']['attributes']['_FillValue']['nonfinite_numeric']=='nan'
    assert m.assess_axis(vv['latitude'],vv['latitude'].dtype,'latitude',ll['coordinates']['latitude']['attributes'])['status']=='PASS'


def test_actual_six_attempt_ancestry_and_revised_costs_are_preserved():
    p=m.parent();assert p['costs']==dict(attempts=6,body=27099395,header=5270,uncertain_body=0,uncertain_header=0)
    assert p['costs']['body']+m.ENTITY_BYTES==32550564<32*1024**2
    assert m.plan()['limits']['total_attempts']==7 and m.plan()['no_metadata_or_HEAD']


def test_one_same_entity_request_full_reservation_and_no_second_request(tmp_path):
    p=m.parent();b=m.Budget(tmp_path,lambda **kw:None,time.monotonic()+30,dict(costs=p['costs'],prior_keys=[]));b.parent_url=p['url']
    task=dict(kind='whole',method='GET',url=p['url'],filename=m.old.native.old.FILES[1],version=1,expected_size=m.ENTITY_BYTES,body_cap=m.ENTITY_BYTES)
    b.before(task);r=m.reconcile(tmp_path/'requests.jsonl',p)
    assert r['unsettled'] and r['costs']['body']==32550564 and r['costs']['uncertain_body']==m.ENTITY_BYTES
    with pytest.raises(ValueError,match='allowance'):b.before(task)


@pytest.mark.parametrize('change',['url','method','body_cap','version'])
def test_other_requests_never_use_the_diagnostic_allowance(tmp_path,change):
    p=m.parent();b=m.Budget(tmp_path,lambda **kw:None,time.monotonic()+30,dict(costs=p['costs'],prior_keys=[]));b.parent_url=p['url']
    task=dict(kind='whole',method='GET',url=p['url'],filename=m.old.native.old.FILES[1],version=1,expected_size=m.ENTITY_BYTES,body_cap=m.ENTITY_BYTES)
    task[change]={'url':'https://example.invalid','method':'HEAD','body_cap':1,'version':2}[change]
    with pytest.raises(ValueError,match='Only explicitly'):b.before(task)
    assert not (tmp_path/'requests.jsonl').exists()


def test_expired_packet_cannot_reserve_another_request(tmp_path):
    p=m.parent();b=m.Budget(tmp_path,lambda **kw:None,time.monotonic()-1,dict(costs=p['costs'],prior_keys=[]));b.parent_url=p['url']
    with pytest.raises(ValueError,match='deadline'):b.before({})
    assert not (tmp_path/'requests.jsonl').exists()


def test_CLI_loads_only_the_exact_authorized_guard_then_calls_bounded_execute(tmp_path,monkeypatch,capsys):
    pp=tmp_path/'plan.json';pp.write_text('{}');helper=tmp_path/'guard.py';helper.write_text('def resource_guard(incoming=0): return True\n')
    ap=tmp_path/'authority.json';ap.write_text(json.dumps(dict(kind='glofas_coordinate_diagnostic_authorization_v1',root_review_approved=True,guard_helper=m.identity(helper))))
    monkeypatch.setattr(m.argparse.ArgumentParser,'parse_args',lambda _:SimpleNamespace(plan=pp,authorization=ap,execute=True))
    calls=[];monkeypatch.setattr(m,'execute',lambda p,a,g:calls.append((p,a,g(incoming=1))) or dict(status='HOLD_TEST_ONLY'))
    m.main();assert calls==[(pp,ap,True)] and json.loads(capsys.readouterr().out)['status']=='HOLD_TEST_ONLY'
    helper.write_text('raise RuntimeError("changed source cannot load")')
    with pytest.raises(ValueError,match='evidence changed'):m.main()


@pytest.mark.parametrize('case',['valid','promoted','drift','wronghash','code'])
def test_complete_single_request_preserves_failed_evidence_and_never_adopts(tmp_path,monkeypatch,case):
    p=m.plan();out=tmp_path/'out';out.mkdir();monkeypatch.setattr(m,'OUTPUT',out);p['output']=str(out)
    raw=fixture(tmp_path/'synthetic.nc','promoted' if case=='promoted' else ('drift' if case=='drift' else 'arange'),'code' if case=='code' else 'valid')
    raw+=b'\0'*(m.ENTITY_BYTES-len(raw));sha=hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(m,'ENTITY_SHA',sha if case!='wronghash' else '0'*64);monkeypatch.setattr(m,'plan',lambda:p)
    pp=out/'plan.json';pp.write_text(json.dumps(p));ap=out/'authorization.json'
    ap.write_text(json.dumps(dict(kind='glofas_coordinate_diagnostic_authorization_v1',root_review_approved=True,
        plan=m.identity(pp),sources=m.sources(),limits=m.LIMITS,output=str(out),expires_utc='2099-01-01T00:00:00Z')))
    calls=[]
    def transport(task,b):
        calls.append(task);b.before(task);b.c['body']+=len(raw);b.event('request_settled',request=7,clean=True,cumulative=dict(b.c));return raw,{},sha
    r=m.execute(pp,ap,lambda **kw:None,transport)
    assert len(calls)==1 and r['costs']['attempts']==7 and r['costs']['body']==32550564 and not r['source_adopted']
    assert not list(out.glob('*.nc')) and m.old.native.retained(out)<=128*1024
    if case in ('valid','promoted'):assert r['status'].startswith('NOMINAL_GRID')
    else:
        assert r['status']=='HOLD' and r['error']
        if case!='wronghash':assert any(ref['path'].endswith('longitude.decoded_vector.bin') for ref in r['retained_evidence'])
    with (out/'packet.lock').open('rb') as f:__import__('fcntl').flock(f,__import__('fcntl').LOCK_EX|__import__('fcntl').LOCK_NB)
