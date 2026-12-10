"""Offline new-selector, ancestry, transport and scoped-routing regressions."""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import types
import pytest
PATH=Path(__file__).resolve().parents[2]/'scripts/complete_glofas_ldd_qualification.py'
spec=importlib.util.spec_from_file_location('ldd_completion',PATH);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
FIXTURE=m.PRIOR/'sources/test_qualify_glofas_coherent_response.py'
# Only qualified fixture definitions from the earlier, frozen native test.
p=m.native.PARENT/'sources/test_qualify_glofas_native_routing.py'
assert m.identity(p)['sha256']=='eff4b2751074281af542793395eac8317b3d6c6242d06036e4c21ce50a24c7e2'
helpers=types.ModuleType('bound_fixture');helpers.__dict__.update(m=m.native.old,struct=struct,io=io)
tree=ast.parse(p.read_text());tree.body=[n for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef)) and n.name in {'NativeFixture','packname','attrs','Socket','Connection','response'}]
exec(compile(tree,str(p),'exec'),helpers.__dict__)


@pytest.fixture(autouse=True)
def isolated_worker_RSS(monkeypatch):
    # The host pytest/plugin process is not the finite native worker. Only the
    # fresh-process memory fixtures exercise the real OS high-water mark.
    monkeypatch.setattr(m,'peak_rss_bytes',lambda:64*1024**2)


def pages():
    previous=m.read(m.PRIOR/'ldd.metadata.response');current=deepcopy(previous)
    current['limit']=2;current['_links'].pop('next',None)
    return current,previous


def budget(path):return m.Budget(path,lambda **kw:None,time.monotonic()+30,m.parent())
def metadata_task():return dict(kind='metadata',method='GET',url=m.NEW_METADATA,body_cap=8192)


def test_peak_RSS_boundary_is_explicit_and_prevents_more_requests(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'peak_rss_bytes',lambda:256*1024**2);assert m.check_peak()==256*1024**2
    b=budget(tmp_path);monkeypatch.setattr(m,'peak_rss_bytes',lambda:256*1024**2+1)
    with pytest.raises(ValueError,match='peak RSS'):b.before(metadata_task())
    assert b.c['attempts']==4 and not (tmp_path/'requests.jsonl').exists()


def test_parent_closed_cumulative_proofs_are_preserved_without_uparea_redecode():
    p=m.parent();assert p['costs']==dict(attempts=4,body=21646195,header=3516,uncertain_body=0,uncertain_header=0)
    assert len(p['prior_keys'])==4 and p['uparea_native_proof']['fixed_scalar']==98720064
    assert m.plan()['limits']['total_attempts']==6 and m.plan()['no_uparea_redownload']


def test_new_page_confirms_only_exact_old_ldd_attachment():
    current,previous=pages();r=m.selection(current,previous)
    assert r['attachment_id']=='304227214' and r['attachment_version']==1
    assert '1670000030585' in r['url'] and m.NEW_METADATA not in [v[1] for v in m.parent()['prior_keys']]


@pytest.mark.parametrize('change',['next','two','id','version','length','title','host','limit','start'])
def test_ambiguity_or_source_revision_cannot_be_silently_selected(change):
    c,p=pages();row=c['results'][0]
    if change=='next':c['_links']['next']='anything'
    elif change=='two':c['results'].append(deepcopy(row));c['size']=2
    elif change=='id':row['id']='other'
    elif change=='version':row['version']['number']=2
    elif change=='length':row['extensions']['fileSize']+=1
    elif change=='title':row['title']='other.nc'
    elif change=='host':row['_links']['download']='https://evil.invalid/f'
    elif change=='limit':c['limit']=1
    elif change=='start':c['start']=1
    with pytest.raises(Exception):m.selection(c,p)


def test_private_transport_adaptation_accepts_only_new_metadata_url(tmp_path):
    fn=m.metadata_transport();raw=json.dumps(pages()[0]).encode();connection=helpers.Connection(helpers.response(raw),True)
    b=budget(tmp_path);payload,h,sha=fn(metadata_task(),b,lambda *a,**kw:connection)
    assert payload==raw and hashlib.sha256(raw).hexdigest()==sha
    assert b.c['attempts']==5 and b.c['body']==21646195+len(raw)
    assert m.reconcile(tmp_path/'requests.jsonl',m.parent())['costs']==b.c
    old=dict(metadata_task(),url=m.native.old.metadata_url(m.native.old.FILES[1]))
    with pytest.raises(ValueError):fn(old,b,lambda *a,**kw:pytest.fail('oldURL cannot send'))


def test_partial_wire_failure_remains_fully_charged_and_never_retried(tmp_path):
    b=budget(tmp_path);fn=m.metadata_transport();connection=helpers.Connection(helpers.response(b'ab',headers={'Content-Length':'9'}))
    with pytest.raises(Exception):fn(metadata_task(),b,lambda *a,**kw:connection)
    assert b.c['body']==21646195+8192 and b.c['uncertain_body']==8190
    with pytest.raises(ValueError,match='Previously attempted'):fn(metadata_task(),b,lambda *a,**kw:connection)
    assert m.reconcile(tmp_path/'requests.jsonl',m.parent())['costs']==b.c


def test_unsettled_reservation_cannot_disappear(tmp_path):
    b=budget(tmp_path);b.before(metadata_task());r=m.reconcile(tmp_path/'requests.jsonl',m.parent())
    assert r['unsettled'] and r['costs']['attempts']==5 and r['costs']['body']==21646195+8192 and r['costs']['header']==3516+16384


def test_slow_resource_guard_stops_before_send(tmp_path):
    b=budget(tmp_path);b.guard=lambda **kw:setattr(b,'deadline',time.monotonic()-1)
    c=helpers.Connection(helpers.response(b'{}'))
    with pytest.raises(ValueError,match='before HTTP send'):m.metadata_transport()(metadata_task(),b,lambda *a,**kw:c)
    assert c.sent is None and m.reconcile(tmp_path/'requests.jsonl',m.parent())['costs']==b.c


def test_failed_pre_egress_reservation_write_does_not_invent_attempt(tmp_path,monkeypatch):
    b=budget(tmp_path);monkeypatch.setattr(b,'event',lambda *a,**kw:(_ for _ in ()).throw(OSError('fixture ledger unavailable')))
    with pytest.raises(OSError):b.before(metadata_task())
    assert b.c['attempts']==4 and not (tmp_path/'requests.jsonl').exists()


def test_exact_ldd_size_is_inside_remaining_cumulative_allowance(tmp_path):
    b=budget(tmp_path);b.c['body']=m.LIMITS['body_wire_bytes']-5451168
    t=dict(kind='whole',method='GET',url=m.selection(*pages())['url'],filename=m.native.old.FILES[1],version=1,expected_size=5451169,body_cap=5451169)
    c=helpers.Connection(helpers.response(b''))
    with pytest.raises(ValueError,match='allowance'):m.metadata_transport()(t,b,lambda *a,**kw:c)
    assert c.sent is None


def test_scope_uses_fixed_native_uparea_and_retains_gauge_context_caveat():
    r=m.physical_summary(m.parent())
    assert r['native_upstream_area_km2']==98.720064 and abs(r['gauge_area_context_km2']-274.538739695616)<1e-9
    assert .359<r['upstream_to_gauge_context_ratio']<.360 and not r['source_eligibility']
    assert r['routing'] is None and 'no arbitrary' in r['interpretation']


def test_same_qualified_native_ldd_region_and_graph_can_be_replayed_locally(tmp_path):
    f=helpers.NativeFixture(m.native.old.FILES[1],2,5);raw=f.fetch(0,f.size-1)
    result=m.native.decode(raw,f.filename,tmp_path,'ldd')
    s=m.physical_summary(m.parent(),result)
    assert result['fixed_scalar']==2 and result['independent_values_checked']==81
    assert s['routing']['status']=='INCOMPLETE_MISSING_OR_BOUNDARY' and not s['source_adopted']


@pytest.mark.parametrize('raw',[b'CDF\x05'+b'\0'*100,b'\x89HDF\r\n\x1a\n'+b'\0'*100])
def test_unsupported_native_layout_never_uses_fallback(raw,tmp_path):
    with pytest.raises(Exception,match='container'):m.native.decode(raw,m.native.old.FILES[1],tmp_path,'unsupported')
    assert not list(tmp_path.iterdir())


def hdf5_fixture(path,case='valid',ascending=False,unsigned=False,swapped=False,dense=False):
    """Synthetic global shape, never an acquired native entity."""
    import netCDF4,numpy as np
    with netCDF4.Dataset(path,'w',format='NETCDF4') as d:
        d.createDimension('latitude',1500);d.createDimension('longitude',3600)
        lat=d.createVariable('latitude','f4',('latitude',));lon=d.createVariable('longitude','f4',('longitude',))
        lat.units='degrees_north';lon.units='degrees_east'
        ys=np.arange(1500)*(-.1)+74.95
        if ascending:ys=ys[::-1]
        xs=np.arange(3600)*.1-179.95
        if unsigned:xs=(np.arange(3600)*.1+.05)
        if case=='coordinate':ys[1]=ys[0]
        lat[:]=ys;lon[:]=xs
        dims=('longitude','latitude') if swapped else ('latitude','longitude')
        chunk=(1500,3600) if case in ('chunk','global_chunk') else (50,100)
        field=d.createVariable('ldd','u4' if case=='chunk' else 'u1',dims,fill_value=255,zlib=not dense,chunksizes=None if dense else chunk)
        field.units='-' if case!='units' else 'm'
        if case=='packing':field.scale_factor=2
        field.set_auto_maskandscale(False)
        yi=int(np.argmin(abs(ys-37.05)));xi=int(np.argmin(abs(xs-(-122.05 if not unsigned else 237.95))))
        index=(xi,yi) if swapped else (yi,xi)
        if dense or case=='global_chunk':field[:]=np.full(field.shape,2,dtype='u1')
        field[index]=2
        if case=='code':field[(xi,yi-1) if swapped else (yi-1,xi)]=10
        if case=='missing_center':field[index]=255
    return path.read_bytes()


@pytest.mark.parametrize('ascending,unsigned,swapped',[(False,False,False),(True,False,False),(False,True,False),(False,False,True)])
def test_in_memory_hdf5_pair_validates_global_coordinates_and_fixed_subset(tmp_path,ascending,unsigned,swapped):
    raw=hdf5_fixture(tmp_path/'synthetic.nc',ascending=ascending,unsigned=unsigned,swapped=swapped)
    out=tmp_path/'retained';out.mkdir();result=m.decode_ldd(raw,out,'ldd')
    assert result['container']=='netCDF4_HDF5' and result['fixed_scalar']==2
    assert result['independent_values_checked']==81 and result['region_values'][4][4]==2
    assert result['region_latitudes'][0]>result['region_latitudes'][-1]
    assert result['region_longitudes'][0]<result['region_longitudes'][-1]
    assert not result['compressed_native_offsets_claimed'] and not result['whole_native_body_retained']
    assert (out/'ldd.hdf5_signature.bin').read_bytes()==raw[:64]
    proof=json.loads((out/'ldd.decoded_subset.json').read_bytes())
    assert proof['evidence_encoding']=='decoded_values_not_compressed_byte_offsets'
    assert m.physical_summary(m.parent(),result)['shared_native_grid_support_verified']
    assert m.native.retained(out)<8192


@pytest.mark.parametrize('case',['coordinate','units','packing','code','missing_center','chunk'])
def test_hdf5_bad_scientific_fields_cannot_be_accepted(tmp_path,case):
    raw=hdf5_fixture(tmp_path/'synthetic.nc',case);out=tmp_path/'retained';out.mkdir()
    with pytest.raises(Exception):m.decode_ldd(raw,out,'ldd')
    assert not list(out.iterdir())


@pytest.mark.parametrize('raw',[b'CDF\x05'+b'\0'*100,b'\x89HDF\r\n\x1a\n'+b'\0'*100])
def test_cdf5_and_corrupted_hdf5_stop_without_decoder_retries(tmp_path,raw):
    with pytest.raises(Exception):m.decode_ldd(raw,tmp_path,'ldd')
    assert not list(tmp_path.iterdir())


def test_hdf5_external_link_is_rejected_before_target_resolution(tmp_path):
    import h5py
    with h5py.File(tmp_path/'external.h5','w') as f:f['latitude']=h5py.ExternalLink('/definitely/not/read','latitude')
    out=tmp_path/'out';out.mkdir()
    with pytest.raises(ValueError,match='External HDF5 links'):m.decode_ldd((tmp_path/'external.h5').read_bytes(),out,'ldd')
    assert not list(out.iterdir())


def test_hdf5_indirect_ldd_link_cannot_traverse_nested_external_target(tmp_path):
    import h5py
    p=tmp_path/'indirect.nc';hdf5_fixture(p)
    with h5py.File(p,'a') as f:
        del f['ldd'];g=f.create_group('nested');g['remote']=h5py.ExternalLink('/definitely/not/read','ldd')
        f['ldd']=h5py.SoftLink('/nested/remote')
    out=tmp_path/'out';out.mkdir()
    with pytest.raises(ValueError,match='Indirect or absent LDD links'):m.decode_ldd(p.read_bytes(),out,'ldd')
    assert not list(out.iterdir())


@pytest.mark.parametrize('compressed',[False,True])
def test_fresh_process_global_hdf5_pair_fits_explicit_worker_RSS_envelope(tmp_path,compressed):
    raw=hdf5_fixture(tmp_path/'synthetic.nc',dense=not compressed,case='global_chunk' if compressed else 'valid')
    assert (compressed or 5*1024**2<len(raw)) and len(raw)<=5451169
    source='''import importlib.util,json,resource,sys
from pathlib import Path
p=Path(sys.argv[1]);s=importlib.util.spec_from_file_location('fixture_ldd',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
if sys.argv[4]=='guard':
    guard=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/overnight_input_preparation_20261210_r01/sources/audit_overnight_source_resources.py')
    assert m.identity(guard)['sha256']=='b0d8c5410d36605debec76152a8a99a65fa33974d51e9ba33051d40ac3c97a8d'
    gs=importlib.util.spec_from_file_location('fixture_guard',guard);gm=importlib.util.module_from_spec(gs);gs.loader.exec_module(gm)
    snapshot=gm.resource_snapshot(guard.parents[1],force_deep=True)
environment=m.decoder_environment();root=Path(sys.argv[3]);root.mkdir();raw=Path(sys.argv[2]).read_bytes();r=m.decode_ldd(raw,root,'synthetic')
print(json.dumps(dict(body_bytes=len(raw),RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,checked=r['independent_values_checked'],retained=m.native.retained(root))))
'''
    run=subprocess.run([sys.executable,'-B','-c',source,str(PATH),str(tmp_path/'synthetic.nc'),str(tmp_path/'retained'),'without_guard' if compressed else 'guard'],text=True,capture_output=True,timeout=90,check=True)
    r=json.loads(run.stdout)
    assert r['body_bytes']==len(raw) and r['checked']==81 and r['retained']<8192
    assert r['RSS_bytes']<=m.plan()['new_worker_peak_RSS_limit_bytes']==256*1024**2
    print(json.dumps(dict(synthetic_memory_check=r,included_guard=not compressed),sort_keys=True))


@pytest.mark.parametrize('case',['valid','hdf5','unsupported','ambiguous'])
def test_complete_bounded_packet_uses_only_new_scope_and_preserves_old_costs(tmp_path,monkeypatch,case):
    p=m.plan();retained_page=pages()[1];out=tmp_path/'output';out.mkdir();(tmp_path/'packet.lock').touch()
    monkeypatch.setattr(m,'OUTPUT',out);monkeypatch.setattr(m,'PRIOR',tmp_path/'prior')
    p['output']=str(out);monkeypatch.setattr(m,'plan',lambda:p)
    pp=out/'plan.json';pp.write_text(json.dumps(p));ap=out/'authorization.json'
    ap.write_text(json.dumps(dict(kind='glofas_ldd_completion_authorization_v1',root_review_approved=True,
        plan=m.identity(pp),sources=m.source_bindings(),limits=m.LIMITS,output=str(out),expires_utc='2099-01-01T00:00:00Z')))
    calls=[]
    def transport(t,b):
        calls.append(t);b.before(t)
        if t['kind']=='metadata':
            page,_=pages()
            if case=='ambiguous':page['_links']['next']='not accepted'
            raw=json.dumps(page).encode()
        else:
            if case=='unsupported':raw=b'CDF\x05'+b'\0'*(5451169-4)
            elif case=='hdf5':raw=hdf5_fixture(tmp_path/'synthetic.nc');raw+=b'\0'*(5451169-len(raw))
            else:
                f=helpers.NativeFixture(m.native.old.FILES[1],2,5);raw=f.fetch(0,f.size-1);raw+=b'\0'*(5451169-len(raw))
        b.c['body']+=len(raw);b.event('request_settled',request=b.current,clean=True,cumulative=dict(b.c))
        return raw,{},hashlib.sha256(raw).hexdigest()
    # Preserve access to the retained old page after overriding only packetlock root.
    original=m.read
    monkeypatch.setattr(m,'read',lambda path:retained_page if str(path)==p['parent']['metadata']['path'] else original(path))
    # Transport fixture's pages() needs its original retained location too.
    monkeypatch.setattr(m,'PRIOR',tmp_path/'prior')
    metadata_fixture=deepcopy(retained_page);metadata_fixture['limit']=2;metadata_fixture['_links'].pop('next',None)
    monkeypatch.setitem(globals(),'pages',lambda:(deepcopy(metadata_fixture),deepcopy(retained_page)))
    guard_calls=[]
    def guard(**kw):
        guard_calls.append(kw)
        with (tmp_path/'packet.lock').open('rb') as old:__import__('fcntl').flock(old,__import__('fcntl').LOCK_EX|__import__('fcntl').LOCK_NB)
        with (out/'packet.lock').open('rb') as current:
            with pytest.raises(BlockingIOError):__import__('fcntl').flock(current,__import__('fcntl').LOCK_EX|__import__('fcntl').LOCK_NB)
    result=m.execute(pp,ap,guard,transport)
    assert guard_calls
    assert len(calls)==(1 if case=='ambiguous' else 2)
    assert result['costs']['attempts']==4+len(calls) and result['costs']['body']>=21646195
    assert result['source_adopted'] is False and result['source_eligibility'] is False
    assert not list(out.glob('*.nc')) and m.native.retained(out)<m.LIMITS['retained_bytes']
    if case in ('valid','hdf5'):assert result['native']['fixed_scalar']==2 and result['status'].startswith('NATIVE_FIXED_REGION')
    else:assert result['status']=='HOLD' and result['error']
    assert len((out/'receipt.json').read_bytes())<=16384
    with (tmp_path/'packet.lock').open('rb') as f:__import__('fcntl').flock(f,__import__('fcntl').LOCK_EX|__import__('fcntl').LOCK_NB)
    with (out/'packet.lock').open('rb') as f:__import__('fcntl').flock(f,__import__('fcntl').LOCK_EX|__import__('fcntl').LOCK_NB)
