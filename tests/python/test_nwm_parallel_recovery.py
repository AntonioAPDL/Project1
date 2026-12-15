import base64
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import sys
import time
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import nwm_recovery_engine as engine
import audit_nwm_recovery as audit
import run_nwm_parallel_recovery as controller
import verify_nwm_candidate_release as final_readback


def connection():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript('''CREATE TABLE tasks(key TEXT PRIMARY KEY,priority INTEGER,state TEXT,attempts INTEGER DEFAULT 0,batch TEXT,record TEXT,not_before REAL DEFAULT 0,control INTEGER DEFAULT 0);
    CREATE TABLE uses(key TEXT,role TEXT,origin TEXT,target TEXT,member INTEGER,hour INTEGER);
    CREATE TABLE batches(id TEXT PRIMARY KEY,site TEXT,phase TEXT,level INTEGER,state TEXT,manifest TEXT,pid INTEGER,start_ticks TEXT,job TEXT,created REAL,closed REAL,report TEXT);
    CREATE TABLE events(stamp REAL,category TEXT,detail TEXT);''')
    return c


def config():return dict(hints={'v2.1':1},engine_sha256='0'*64,deadline_epoch=time.time()+3600,free_reserve_bytes=0)


def k(hour):return f'nwm.20220602/medium_range_mem1/nwm.t12z.medium_range.channel_rt_1.f{12+hour:03d}.conus.nc'


def test_disjoint_site_grants_and_ownership_reservations(tmp_path):
    c=connection();(tmp_path/'batches').mkdir()
    c.executemany("INSERT INTO tasks(key,priority,state) VALUES(?,0,'PENDING')",[(k(i),) for i in range(4)])
    a=controller.reserve_batch(c,tmp_path,config(),'local','production',4,2)
    b=controller.reserve_batch(c,tmp_path,config(),'hummingbird','production',4,2)
    assert not {x['key'] for x in a['manifest']['tasks']} & {x['key'] for x in b['manifest']['tasks']}
    assert controller.active_reservation(c)==4*8*1024**2
    c.execute("UPDATE batches SET state='HOLD_OWNERSHIP'")
    assert controller.choose_keys(c,'production',4)==[]
    assert controller.active_reservation(c)==4*8*1024**2


def test_future_retry_is_not_qualification_completion():
    c=connection();key=k(0)
    c.execute("INSERT INTO tasks(key,priority,state,not_before) VALUES(?,0,'PENDING',?)",(key,time.time()+600))
    c.execute("INSERT INTO uses VALUES(?,'forecast','2021-04-23','2021-04-24',1,0)",(key,))
    assert controller.choose_keys(c,'qualification',10,'local')==[]
    assert controller.qualification_remaining(c,'local')==1


def test_cancel_refuses_another_job_identity(tmp_path,monkeypatch):
    calls=[]
    def remote(args,*a,**k):
        calls.append(args);return 'another_user|nwm-b00001|/somewhere'
    monkeypatch.setattr(controller,'ssh',remote)
    b=dict(site='hummingbird',id='b00001',job='123')
    with pytest.raises(ValueError,match='OWNERSHIP'):controller.stop_owned_batch(tmp_path,{'remote_root':'/owned'},b)
    assert len(calls)==1 and calls[0][0]=='squeue'


def test_only_explicit_source_revisions_allowed(tmp_path):
    assert controller.source_directory(tmp_path,{'source_directory':'sources_r02'})==tmp_path/'sources_r02'
    with pytest.raises(ValueError):controller.source_directory(tmp_path,{'source_directory':'../other'})


def test_final_audit_refuses_fitting_or_source_adoption(tmp_path):
    (tmp_path/'campaign.json').write_text(json.dumps({'source_adopted':False,'fitting_authorized':True}))
    with pytest.raises(ValueError,match='APPROVAL'):final_readback.verify(tmp_path)


def test_physical_aggregation_precedes_log_transform(tmp_path):
    c=connection();(tmp_path/'products').mkdir()
    for hour,value in [(0,0.),(1,8.)]:
        key=k(hour);c.execute("INSERT INTO tasks(key,priority,state,record) VALUES(?,0,'COMPLETE',?)",(key,json.dumps({'point':{'value_cms':value}})))
        c.execute("INSERT INTO uses VALUES(?,'forecast','2022-06-02','2022-06-03',1,?)",(key,hour))
        c.execute("INSERT INTO uses VALUES(?,'history','','2022-06-03',1,?)",(key,hour))
    controller.reduce_products(c,tmp_path,True)
    import csv,math
    row=next(csv.DictReader((tmp_path/'products/forecast_daily.csv').open()))
    assert float(row['value_cms'])==4. and float(row['log1p_value'])==math.log1p(4.)
    c.execute("UPDATE tasks SET state='HOLD' WHERE key=?",(k(1),))
    controller.reduce_products(c,tmp_path,True)
    assert list(csv.DictReader((tmp_path/'products/forecast_daily.csv').open()))==[]


def return_fixture(tmp_path):
    h5py=pytest.importorskip('h5py');np=pytest.importorskip('numpy');raw=io.BytesIO()
    with h5py.File(raw,'w') as h:
        ids=h.create_dataset('feature_id',data=[17682474]);ids.make_scale('feature_id')
        v=h.create_dataset('streamflow',data=np.array([72],dtype='i4'));v.dims[0].attach_scale(ids)
        v.attrs.update(scale_factor=np.float32(.01),add_offset=0.)
        h.attrs.update(model_initialization_time='2022-06-02_12:00:00',model_output_valid_time='2022-06-03_00:00:00')
        h.attrs.update(NWM_version_number='v2.1',model_configuration='medium_range',model_output_type='channel_rt')
    native=raw.getvalue();key=k(0);s=engine.selection(key);scale=float(np.float32(.01));point=dict(**s,index=0,feature_id=17682474,native_attributes={'NWM_version_number':'v2.1','model_configuration':'medium_range','model_output_type':'channel_rt'},packed_value=72,scale=scale,offset=0.,value_cms=72*scale,log1p_value=__import__('math').log1p(72*scale),units='m3/s')
    parent=dict(generation='123',etag='"'+'a'*32+'"',length=len(native))
    headers={'x-goog-generation':'123','ETag':parent['etag'],'Content-Length':str(len(native)),'Content-Range':f'bytes 0-{len(native)-1}/{len(native)}'}
    requests=[dict(method='HEAD',status=200,headers=headers,body=0,header=200,uncertain_body=0,uncertain_header=0,error=None),
              dict(method='GET',status=206,start=0,end=len(native)-1,headers=headers,body=len(native),header=200,uncertain_body=0,uncertain_header=0,error=None,data_sha256=hashlib.sha256(native).hexdigest())]
    row=dict(key=key,status='PASS_NATIVE_POINT',point=point,parent=parent,requests=requests,body=len(native),header=400,uncertain_body=0,uncertain_header=0)
    task=dict(key=key,control=True);control=dict(task=task,parent=parent,point=point,blocks={'0':base64.b64encode(native).decode()})
    manifest=dict(batch_id='b00001',site='local',engine_sha256='0'*64,tasks=[task]);mp=tmp_path/'manifest.json';mp.write_text(json.dumps(manifest))
    out=tmp_path/'out';out.mkdir()
    for name,record in [('points.jsonl.gz',row),('controls.jsonl.gz',control)]:
        with gzip.open(out/name,'wb') as f:f.write(engine.encoded(record))
    (out/'objects.journal.jsonl').write_bytes(engine.encoded(dict(event='start',key=key))+engine.encoded(dict(event='settled',key=key)))
    (out/'capacity.json').write_text('{}');(out/'heartbeat.json').write_text('{}')
    files={p.name:dict(bytes=p.stat().st_size,sha256=audit.sha(p)) for p in out.iterdir()}
    close=dict(kind='nwm_point_batch_closeout_v1',batch_id='b00001',site='local',manifest_sha256=audit.sha(mp),engine_sha256='0'*64,files=files,counts=dict(started=1,pass_count=1,body=len(native),header=400,uncertain_body=0,uncertain_header=0,attempts=2))
    (out/'closeout.json').write_text(json.dumps(close));return mp,out,row,control


def test_independent_native_and_complete_batch(tmp_path):
    mp,out,row,control=return_fixture(tmp_path);rows,report=audit.verify_batch(mp,out)
    assert report['native_controls']==report['points']==1 and report['http_attempts']==2
    assert audit.verify_control(control,row)==k(0)


def test_all_control_batch_has_a_finite_size_derived_envelope(tmp_path,monkeypatch):
    mp,out,row,control=return_fixture(tmp_path)
    manifest=json.loads(mp.read_text())
    manifest['tasks'].extend(dict(key=k(i+1),control=True) for i in range(168))
    mp.write_text(json.dumps(manifest))
    close=json.loads((out/'closeout.json').read_text());close['manifest_sha256']=audit.sha(mp)
    (out/'closeout.json').write_text(json.dumps(close))
    original=audit.lines;limits=[]
    def tracking(path,limit=128*1024**2):
        if Path(path).name=='controls.jsonl.gz':limits.append(limit)
        yield from original(path,limit)
    monkeypatch.setattr(audit,'lines',tracking)
    audit.verify_batch(mp,out)
    assert limits==[169*12*1024**2] and limits[0]<2*1024**3


def test_tampered_return_refused(tmp_path):
    mp,out,row,control=return_fixture(tmp_path)
    with (out/'points.jsonl.gz').open('ab') as f:f.write(b'x')
    with pytest.raises(ValueError,match='HASH'):audit.verify_batch(mp,out)


@pytest.mark.parametrize('change',['generation','time','packing','block'])
def test_identity_time_packing_and_native_tampering(tmp_path,change):
    mp,out,row,control=return_fixture(tmp_path)
    if change=='generation':row['parent']['generation']='124'
    elif change=='time':row['point']['valid_utc']='2022-06-04T00:00:00+00:00'
    elif change=='packing':row['point']['value_cms']+=.001
    else:control['blocks']['0']=base64.b64encode(b'bad').decode()
    with pytest.raises(ValueError):
        if change=='block':audit.verify_control(control,row)
        else:audit.verify_point(row)
