"""Finite native attribution controls; synthetic sockets and tiny HDF5 only."""
import hashlib
import io
import json
from pathlib import Path
import pickle
import sys
import time

import h5py
import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import resolve_nwm_native_attribution as p
import replay_nwm_native_attribution as independent
ORIGINAL_CHECK_RSS=p.check_rss


@pytest.fixture(autouse=True)
def forbid_real_network(monkeypatch):
    def forbidden(*a,**k): raise AssertionError('Tests cannot create a real socket')
    monkeypatch.setattr(p.http.client,'HTTPSConnection',forbidden)
    # Pytest's historical peak belongs to its hosting process. Production child
    # RSS is measured unchanged; guard arithmetic has dedicated cases below.
    monkeypatch.setattr(p,'check_rss',lambda:None)


def key(day,cycle,member,lead):
    return (f'nwm.{day.replace("-", "")}/medium_range_mem{member}/'
            f'nwm.t{cycle:02d}z.medium_range.channel_rt_{member}.f{lead:03d}.conus.nc')


def selected():
    return dict(name='primary_v20',key=key('2021-01-23',12,1,12),
        url='https://storage.googleapis.com/national-water-model/'+key('2021-01-23',12,1,12),
        issue='2021-01-23',cycle_utc=12,member=1,lead_hours=12,
        valid_utc='2021-01-24T00:00:00+00:00',origin_role='calibration',
        purpose='primary_consumed',consumed_forecast_support=True,
        archived_raw_cms=57*float(np.float32(.01)))


def fixture_file(ids=(17684066,99,17682474),packed=(57,17,90),*,scale=np.float32(.01),
                 missing=None,time_shift=0,units='m3 s-1',dimension=True,
                 init='2021-01-23_12:00:00',valid=None,valid_range=None):
    out=io.BytesIO()
    with h5py.File(out,'w') as h:
        feature=h.create_dataset('feature_id',data=np.asarray(ids,dtype='i8'),chunks=(2,),compression='gzip')
        feature.make_scale('feature_id')
        flow=h.create_dataset('streamflow',data=np.asarray(packed,dtype='i4'),chunks=(2,),compression='gzip')
        if dimension: flow.dims[0].attach_scale(feature)
        flow.attrs['scale_factor']=scale;flow.attrs['add_offset']=np.float32(0)
        flow.attrs['units']=units
        if missing is not None: flow.attrs['_FillValue']=np.int32(missing)
        if valid_range is not None:flow.attrs['valid_range']=np.asarray(valid_range)
        h.attrs['model_initialization_time']=init
        h.attrs['model_output_valid_time']=valid or f'2021-01-24_{time_shift:02d}:00:00'
    return out.getvalue()


def test_restricted_selection_is_one_exhausted_pass(tmp_path,monkeypatch):
    controls=p.read(p.OLD_CONTROLS)
    old={r['key']:r['expected_local_archive_value_cms'] for r in controls['controls']}
    data={key(d,c,m,l):old.get(key(d,c,m,l),1.25) for _,d,c,m,l,_,_ in p.SELECTORS}
    archive=tmp_path/'small.pkl';archive.write_bytes(pickle.dumps(data,protocol=4))
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    result=p.select_records(archive,expected_sha=digest,expected_bytes=archive.stat().st_size,expected_pairs=6)
    assert result['archive']['pairs_scanned']==6
    assert [r['consumed_forecast_support'] for r in result['records']]==[True,True,True,True,False,False]
    assert result['archive_loaded_as_object'] is False


def test_restricted_selection_refuses_nonexecuting_opcode(tmp_path):
    path=tmp_path/'unsafe.pkl';path.write_bytes(b'\x80\x04cos\nsystem\n.')
    with pytest.raises(ValueError,match='Unsupported pickle opcode'):
        p.select_records(path,expected_sha=p.sha(path),expected_bytes=path.stat().st_size,expected_pairs=6)


def test_restricted_selection_refuses_missing_key(tmp_path):
    path=tmp_path/'empty.pkl';path.write_bytes(pickle.dumps({},protocol=4))
    with pytest.raises(ValueError,match='predeclared key is absent'):
        p.select_records(path,expected_sha=p.sha(path),expected_bytes=path.stat().st_size,expected_pairs=0)


def test_missing_optional_reserves_do_not_repeat_the_scan(tmp_path):
    controls=p.read(p.OLD_CONTROLS)
    old={r['key']:r['expected_local_archive_value_cms'] for r in controls['controls']}
    data={key(d,c,m,l):old.get(key(d,c,m,l),1.25)
          for _,d,c,m,l,_,scope in p.SELECTORS if scope!='reserve_not_authorized'}
    archive=tmp_path/'small.pkl';archive.write_bytes(pickle.dumps(data,protocol=4))
    result=p.select_records(archive,expected_sha=p.sha(archive),expected_bytes=archive.stat().st_size,expected_pairs=4)
    assert result['missing_optional_reserves']==['reserve_v20','reserve_v21']
    assert len(result['records'])==4 and result['archive']['pairs_scanned']==4


@pytest.mark.parametrize('kib,allowed',[(512*1024,True),(512*1024+1,False)])
def test_production_rss_ceiling_arithmetic(monkeypatch,kib,allowed):
    from types import SimpleNamespace
    monkeypatch.setattr(p.resource,'getrusage',lambda who:SimpleNamespace(ru_maxrss=kib))
    if allowed: ORIGINAL_CHECK_RSS()
    else:
        with pytest.raises(ValueError,match='RSS ceiling exceeded'): ORIGINAL_CHECK_RSS()


def test_native_pair_uses_shuffled_native_coordinates_and_stored_scale():
    row=p.decode_pair(io.BytesIO(fixture_file()),selected())
    assert row['exact_match_feature_ids']==[17684066]
    assert [v['feature_index'] for v in row['candidates']]==[2,0]
    assert row['scale_factor']!=.01
    assert row['outcome']=='UNIQUE_EXACT_MATCH'


@pytest.mark.parametrize('packed,expected', [((57,17,57),'INCONCLUSIVE_TIE'),((90,17,91),'NEITHER_EXACT_MATCH')])
def test_tie_and_neither_are_not_nearest_match(packed,expected):
    assert p.decode_pair(io.BytesIO(fixture_file(packed=packed)),selected())['outcome']==expected


@pytest.mark.parametrize('options,pattern',[
    ({'ids':(17684066,99,17684066)},'more than once'),
    ({'ids':(17684066,99,100)},'uniquely'),
    ({'missing':57},'missing'),
    ({'time_shift':1},'time differs'),
    ({'units':'cfs'},'units differ'),
    ({'dimension':False},'dimension is not feature_id')])
def test_native_physical_refusals(options,pattern):
    with pytest.raises(ValueError,match=pattern):
        p.decode_pair(io.BytesIO(fixture_file(**options)),selected())


@pytest.mark.parametrize('bounds,pattern',[((0,56),'outside valid_range'),((90,0),'valid_range malformed'),
                                         ((0,float('nan')),'valid_range malformed'),((0,100,200),'valid_range malformed')])
def test_cf_packed_valid_range_refusals(bounds,pattern):
    with pytest.raises(ValueError,match=pattern):
        p.decode_pair(io.BytesIO(fixture_file(valid_range=bounds)),selected())


def headers(*,status=200,length=100,generation='123456789',etag='"'+'a'*32+'"',extra=()):
    rows=[f'HTTP/1.1 {status} OK',f'Content-Length: {length}',f'x-goog-generation: {generation}',
          f'ETag: {etag}','Accept-Ranges: bytes','Last-Modified: Sat, 23 Jan 2021 17:00:00 GMT']
    rows.extend(extra)
    return ('\r\n'.join(rows)+'\r\n\r\n').encode()


class FragmentStream(io.BytesIO):
    def read(self,n=-1): return super().read(min(n,7) if n>=0 else 7)


def connection(wire,calls):
    class Socket:
        def makefile(self,mode,buffering=None):
            assert buffering==0
            return FragmentStream(wire)
        def settimeout(self,value): assert value>0
    class Connection:
        def __init__(self,*a,**k): pass
        def connect(self): pass
        def request(self,method,path,headers): self.method=method;calls.append((method,path,headers))
        def getresponse(self):
            value=self.response_class(Socket(),method=self.method);value.begin();return value
        def close(self): pass
    return Connection


def fragment_timeout_connection(wire,body_first,calls):
    header_end=wire.index(b'\r\n\r\n')+4
    class TimeoutStream(FragmentStream):
        def read(self,n=-1):
            if self.tell()>=header_end+body_first:raise TimeoutError('fixture fragment then timeout')
            return super().read(n)
    class Socket:
        def makefile(self,mode,buffering=None):
            assert buffering==0
            return TimeoutStream(wire)
        def settimeout(self,value):pass
    class Connection:
        def __init__(self,*a,**k):pass
        def connect(self):pass
        def request(self,method,path,headers):self.method=method;calls.append((method,path))
        def getresponse(self):
            value=self.response_class(Socket(),method=self.method);value.begin();return value
        def close(self):pass
    return Connection


def budget(tmp_path,phase):
    return p.Budget(tmp_path,phase,time.monotonic()+30,lambda incoming=0:None)


def test_actual_wire_head_never_reads_entity(tmp_path):
    calls=[];b=budget(tmp_path,'metadata')
    row=p.fetch(dict(method='HEAD',url=selected()['url']),b,connection(headers()+b'not read',calls))
    assert row['complete'] and row['status']==200
    assert b.costs['body']==0 and b.costs['uncertain_body']==0
    assert calls[0][0]=='HEAD'
    assert p.replay_accounting(dict(ledger=p.identity(tmp_path/'requests.jsonl'),costs=b.costs,limits=b.limits))==b.costs


@pytest.mark.parametrize('extra', [('Content-Length: 100',),('Location: https://foreign.test/',),('Content-Encoding: gzip',)])
def test_actual_wire_head_rejects_ambiguous_or_foreign_headers(tmp_path,extra):
    row=p.fetch(dict(method='HEAD',url=selected()['url']),budget(tmp_path,'metadata'),connection(headers(extra=extra),[]))
    assert not row['complete']


def native_task():
    return dict(method='GET',url=selected()['url']+'?generation=123456789',generation='123456789',
        etag='"'+'a'*32+'"',object_bytes=100,start=0,end=99,range='bytes=0-99')


def test_actual_wire_range_fragmented_exact_read_and_no_retry(tmp_path):
    calls=[];b=budget(tmp_path,'native');raw=bytes(range(100))
    row=p.fetch(native_task(),b,connection(headers(status=206,extra=('Content-Range: bytes 0-99/100',))+raw,calls))
    assert row['complete'] and Path(row['body']['path']).read_bytes()==raw
    assert b.costs['body']==100 and b.costs['uncertain_body']==0
    assert calls[0][2]['Range']=='bytes=0-99'
    with pytest.raises(ValueError,match='used or attempt'):
        p.fetch(native_task(),b,connection(b'',calls))
    assert len(calls)==1


@pytest.mark.parametrize('wire',[
    headers(status=200)+bytes(100),
    headers(status=206,generation='999',extra=('Content-Range: bytes 0-99/100',))+bytes(100),
    headers(status=206,extra=('Content-Range: bytes 1-100/100',))+bytes(100),
    headers(status=206,extra=('Content-Range: bytes 0-99/100',))+b'short'])
def test_range_status_identity_and_partial_exposure(tmp_path,wire):
    b=budget(tmp_path,'native');row=p.fetch(native_task(),b,connection(wire,[]))
    assert not row['complete'] and b.costs['body']==100
    assert len(Path(row['body']['path']).read_bytes())+b.costs['uncertain_body']==100
    p.replay_accounting(dict(ledger=p.identity(tmp_path/'requests.jsonl'),costs=b.costs,limits=b.limits))


def test_failed_connection_conservatively_charges_header_and_body(tmp_path):
    class Failure:
        def __init__(self,*a,**k): pass
        def connect(self): raise TimeoutError('fixture')
        def close(self): pass
    b=budget(tmp_path,'native');row=p.fetch(native_task(),b,Failure)
    assert not row['complete'] and b.costs['uncertain_header']==16384 and b.costs['uncertain_body']==100


def test_fragment_then_timeout_retains_every_observed_byte_and_independent_accounting(tmp_path):
    raw=bytes(range(100));wire=headers(status=206,extra=('Content-Range: bytes 0-99/100',))+raw
    b=budget(tmp_path,'native')
    row=p.fetch(native_task(),b,fragment_timeout_connection(wire,14,[]))
    assert not row['complete']
    assert Path(row['body']['path']).read_bytes()==raw[:14]
    assert b.costs['body']==100 and b.costs['uncertain_body']==86
    receipt=dict(ledger=p.identity(tmp_path/'requests.jsonl'),costs=b.costs,limits=b.limits)
    p.replay_accounting(receipt)
    assert independent.ledger_check(receipt)[0]==b.costs


def test_budget_checked_again_after_slow_guard(tmp_path):
    b=budget(tmp_path,'native')
    def guard(incoming=0): b.deadline=time.monotonic()-1
    b.guard=guard
    with pytest.raises(ValueError,match='after admission'): b.reserve(native_task(),100)
    assert not (tmp_path/'requests.jsonl').exists()


def test_native_budget_rejects_129th_get(tmp_path):
    b=budget(tmp_path,'native');b.costs['attempts']=128
    with pytest.raises(ValueError,match='attempt ceiling'): b.reserve(native_task(),100)


def test_interrupted_reservation_retains_full_exposure(tmp_path):
    b=budget(tmp_path,'native');b.reserve(native_task(),100)
    report=p.inspect_interrupted_ledger(tmp_path/'requests.jsonl','native')
    assert report['costs']==dict(attempts=1,body=100,header=16384,uncertain_body=100,uncertain_header=16384)
    assert report['automatic_resume_allowed'] is False
    with (tmp_path/'requests.jsonl').open('ab') as stream:stream.write(b'{"event":"settled"')
    again=p.inspect_interrupted_ledger(tmp_path/'requests.jsonl','native')
    assert again['incomplete_tail'] and again['costs']==report['costs']


@pytest.mark.parametrize('expiry',['2026-12-11T20:00:01+00:00','2026-12-11T19:00:00'])
def test_authority_cannot_extend_resource_expiry_or_omit_timezone(tmp_path,expiry):
    path=tmp_path/'plan.json';path.write_text(json.dumps(dict(limits=p.METADATA_LIMITS,phase='metadata',output='unused')))
    with pytest.raises(ValueError,match='authority expiry'):
        p.make_authority(path,expiry)


def test_independent_cached_replay_matches_without_producer_decode(tmp_path,monkeypatch):
    raw=fixture_file();selection=selected()
    decoded=p.decode_pair(io.BytesIO(raw),selection)
    parent=dict(selected=selection,generation='123456789',etag='"'+'a'*32+'"',object_bytes=len(raw))
    task=dict(method='GET',url=selection['url']+'?generation=123456789',generation='123456789',
        etag=parent['etag'],object_bytes=len(raw),start=0,end=len(raw)-1,range=f'bytes=0-{len(raw)-1}')
    body=tmp_path/'body';body.write_bytes(raw)
    head=tmp_path/'headers';head.write_bytes(headers(status=206,length=len(raw),extra=(f'Content-Range: bytes 0-{len(raw)-1}/{len(raw)}',)))
    record=dict(decoded,generation=parent['generation'],etag=parent['etag'],object_bytes=len(raw),
        native_ranges=[dict(task=task,body=p.identity(body),header=p.identity(head),complete=True)])
    monkeypatch.setattr(p,'decode_pair',lambda *a,**k: (_ for _ in ()).throw(AssertionError('Producer not reused')))
    replay=independent.inspect_record(record)
    assert replay['exact_match_feature_ids']==[17684066]
    record['candidates'][0]['discharge_cms']=0
    with pytest.raises(ValueError,match='comparison differs'): independent.inspect_record(record)


def test_independent_reader_never_fills_missing_bytes():
    reader=independent.RetainedReader(dict(object_bytes=100,selected=selected(),native_ranges=[]))
    with pytest.raises(ValueError,match='never zeros'): reader.read(1)


def test_held_view_stays_unaccepted():
    v=p.read(p.VIEW)
    assert not v['accepted_for_model_inputs']
    assert all(not v['profiles'][name]['accepted_for_model_inputs'] for name in ('nwm_history','nwm_future'))


@pytest.mark.parametrize('closeout_mode',['normal','low_space','expiry','rss'])
def test_source_bound_phases_and_independent_actual_cached_replay(tmp_path,monkeypatch,closeout_mode):
    """Fictional complete transport; no scientific evidence or real output roots."""
    from contextlib import contextmanager
    import source_resolution_resources as real_resources
    root=tmp_path/'fictional_runtime';root.mkdir()
    (root/'resource.authorization.json').write_text('{"fixture_only":true}')
    full_calls=[]
    from datetime import datetime as OriginalDateTime,timedelta,timezone
    expired=[False]
    class FixtureDateTime(OriginalDateTime):
        @classmethod
        def now(cls,tz=None):
            if expired[0]:return cls.fromisoformat(real_resources.EXPIRES)+timedelta(seconds=1)
            return OriginalDateTime.now(tz)
    monkeypatch.setattr(p,'datetime',FixtureDateTime)
    rss_calls=[]
    def rss_check():
        rss_calls.append(True)
        if closeout_mode=='rss' and len(rss_calls)>2:raise ValueError('fixture final RSS exceeds512MiB')
    monkeypatch.setattr(p,'check_rss',rss_check)
    class FixtureResources:
        __file__=real_resources.__file__
        EXPIRES=real_resources.EXPIRES
        @staticmethod
        def measure(path):
            return dict(logical_bytes=sum(x.stat().st_size for x in Path(path).rglob('*') if x.is_file()) if Path(path).exists() else 0)
        @staticmethod
        def guard(incoming=0,packet='control'):
            full_calls.append((incoming,packet))
            if len(full_calls)==2:
                if closeout_mode=='low_space':raise ValueError('fixture low free space at closeout')
                if closeout_mode=='expiry':
                    expired[0]=True
                    raise ValueError('fixture slow full guard crossed hard expiry')
            return dict(free_required=0)
        @staticmethod
        @contextmanager
        def packet_lock(): yield
        @staticmethod
        def save(path,value,packet='control'):
            Path(path).write_bytes(p.encoded(value));return p.identity(path)
    monkeypatch.setattr(p,'ROOT',root)
    monkeypatch.setattr(p,'resources',lambda:FixtureResources)
    rows=[]
    for name,day,cycle,member,lead,role,purpose in p.SELECTORS:
        row=dict(selected(),name=name,key=key(day,cycle,member,lead),issue=day,cycle_utc=cycle,
                 member=member,lead_hours=lead,origin_role=role,purpose=purpose)
        row['url']='https://storage.googleapis.com/national-water-model/'+row['key']
        row['consumed_forecast_support']=purpose!='reference_only'
        from datetime import datetime,timedelta,timezone
        row['valid_utc']=(datetime.fromisoformat(day).replace(hour=cycle,tzinfo=timezone.utc)+timedelta(hours=lead)).isoformat()
        rows.append(row)
    import origin_bundle_nwm
    selection=dict(kind='nwm_consumed_raw_key_selection_v1',archive=dict(sha256=p.ARCHIVE_SHA,after_sha256=p.ARCHIVE_SHA,
        bytes=p.ARCHIVE_BYTES,pairs_scanned=p.ARCHIVE_PAIRS),source=p.identity(p.__file__),
        parser=p.identity(origin_bundle_nwm.__file__),view=p.identity(p.VIEW),old_controls=p.identity(p.OLD_CONTROLS),
        records=rows,missing_optional_reserves=[],archive_loaded_as_object=False,**p.FLAGS)
    selection_path=root/'selection.fixture.json';selection_path.write_bytes(p.encoded(selection))
    native={rows[0]['url']:fixture_file(),rows[1]['url']:fixture_file(init='2022-12-25_12:00:00',valid='2022-12-26_00:00:00')}
    def transport(task,b):
        raw=native[task['url'].split('?')[0]]
        wire=headers(length=len(raw)) if task['method']=='HEAD' else headers(status=206,length=len(raw),
            extra=(f'Content-Range: bytes 0-{len(raw)-1}/{len(raw)}',))+raw
        return p.fetch(task,b,connection(wire,[]))
    metadata_plan=p.make_plan('metadata',selection_path)
    mp=root/'metadata.plan.json';mp.write_bytes(p.encoded(metadata_plan))
    ma=root/'metadata.authority.json';ma.write_bytes(p.encoded(p.make_authority(mp,real_resources.EXPIRES)))
    metadata=p.execute(mp,ma,transport)
    assert metadata['costs']['attempts']==2 and metadata['costs']['body']==0
    mr=root/'nwm/metadata_r01/receipt.json'
    if closeout_mode!='normal':
        assert metadata['status']=='HOLD' and metadata['final_receipt_preservation_only'] is True
        assert independent.replay(mr)['status']=='HOLD_ACCOUNTING_REPLAYED'
        if closeout_mode=='expiry':assert metadata['finished_after_authority_expiry'] is True
        assert len(full_calls)==2
        return
    assert independent.replay(mr)['status']=='METADATA_REPLAY_PASS_SOURCE_HELD'
    np_plan=root/'native.plan.json';np_plan.write_bytes(p.encoded(p.make_plan('native',selection_path,mr)))
    na=root/'native.authority.json';na.write_bytes(p.encoded(p.make_authority(np_plan,real_resources.EXPIRES)))
    result=p.execute(np_plan,na,transport)
    assert result['status']=='NATIVE_PAIRS_CAPTURED_SOURCE_HELD' and result['costs']['attempts']==2
    replay=independent.replay(root/'nwm/native_r01/receipt.json')
    assert replay['status']=='NATIVE_PAIR_REPLAY_PASS_SOURCE_HELD'
    assert [r['exact_match_feature_ids'] for r in replay['records']]==[[17684066],[17684066]]
    assert len(full_calls)==4  # begin/closeout per phase: not per wire fragment
    with pytest.raises(ValueError,match='already used'):
        p.execute(np_plan,na,transport)
