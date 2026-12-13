"""Offline transport/accounting/concurrency tests for the shared GEFS engine."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import socket
import sys
import threading
import time
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gefs_parallel_native as p
import test_qualify_gefs_native_daily as fixture


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(p.os, 'fsync', lambda descriptor: None)
    monkeypatch.setattr(socket, 'create_connection',
                        lambda *a, **k: pytest.fail('Actual network forbidden'))


def fields(days=('2021-01-24',)):
    rows = [fixture.field(variable, role, lead, day) for day in days
            for role in fixture.q.ROLES for variable in fixture.q.VARIABLES
            for lead in (54, 60, 66, 72)]
    for row in rows:
        row['field_id'] = hashlib.sha256(json.dumps([row['url'], row['range']['start'],
            row['range']['end'], row['range']['short_name']], separators=(',', ':')).encode()).hexdigest()
    return rows


def batch(days=('2021-01-24',), workers=8):
    value = dict(kind='gefs_parallel_native_batch_v1', batch_id='offline-test', site='local',
                 fields=fields(days), deadline_epoch=time.time()+120, caps={})
    value['caps'] = dict(requests=len(value['fields']), body_bytes=len(value['fields'])*100,
        header_bytes=len(value['fields'])*p.HEADER_RESERVE, maximum_workers=workers,
        wall_seconds=120, **p.minimum_storage(value))
    return value


def fetch(row, deadline_epoch):
    assert time.time() < deadline_epoch
    response = fixture.response(row)
    response['url'] = row['url']
    return dict(raw=b'x'*100, response=response,
                observed_header_bytes=p._header_charge(response['headers']))


def qualify(raw, row, *, response):
    assert fixture.q.validate_response(row, response)
    ref = fixture.q.field_identity(row)
    record = fixture.native_record(ref['variable'], ref['role'],
                                   ref['lead_hours'], ref['target_date'])
    record['field_id'] = row['field_id']
    record['message_sha256'] = hashlib.sha256(raw).hexdigest()
    record['message_bytes'] = len(raw)
    record['metadata_plan_binding'] = {key: deepcopy(row[key]) for key in
                                     ('field_id', 'url', 'parent', 'range', 'task')}
    record['matching_http_generation_checked'] = True
    return record


DECODER = SimpleNamespace(qualify_field=qualify, aggregate_days=fixture.q.aggregate_days)


def execute(tmp_path, *, value=None, workers=4, fetcher=fetch, decoder=DECODER, guard=None):
    value = value or batch()
    out = tmp_path/'batch-output'
    result = p.run_batch(value, out, workers, fetcher=fetcher, decoder=decoder, guard=guard)
    return value, out, result


def events(out):
    return [json.loads(line) for line in (out/'requests.jsonl').read_text().splitlines()]


def rewrite_events(out, values):
    (out/'requests.jsonl').write_bytes(b''.join(p.canonical(x) for x in values))


def test_success_replays_bytes_decode_and_daily(tmp_path):
    value, out, result = execute(tmp_path)
    assert result['status'] == 'PASS_TECHNICAL_NATIVE_BATCH'
    assert result['requests'] == result['qualified_fields'] == 16
    assert result['daily_count'] == 1 and result['uncertain_body_bytes'] == 0
    assert result['header_reserved_or_observed_bytes'] == 16*p.HEADER_RESERVE
    assert result['conservative_header_charging'] == 'full_parser_reservation_per_issued_request'
    assert result['parsed_header_diagnostic_bytes'] < result['header_reserved_or_observed_bytes']
    assert p.audit_batch(value, out, decoder=DECODER)['status'] == result['status']
    assert fixture.q.aggregate_days([qualify(b'x'*100, row, response=fixture.response(row))
                                   for row in value['fields']]) == p.read_json(out/'daily.json')
    assert not result['source_adopted'] and result['model_fits_started'] == 0


@pytest.mark.parametrize('workers', [1, 2, 4, 8])
def test_worker_concurrency_is_bounded_and_decoding_is_serial(tmp_path, workers):
    lock = threading.Lock(); active = 0; peak = 0; download_threads=set(); decode_threads=set()
    def slow(row, deadline):
        nonlocal active, peak
        with lock:
            active += 1; peak = max(peak, active); download_threads.add(threading.get_ident())
        time.sleep(.003)
        result=fetch(row, deadline)
        with lock: active-=1
        return result
    def serial(raw, row, **kwargs):
        decode_threads.add(threading.get_ident())
        return qualify(raw, row, **kwargs)
    decoder=SimpleNamespace(qualify_field=serial, aggregate_days=fixture.q.aggregate_days)
    _, _, result=execute(tmp_path, workers=workers, fetcher=slow, decoder=decoder)
    assert result['status']=='PASS_TECHNICAL_NATIVE_BATCH'
    assert peak<=workers and len(download_threads)<=workers
    assert decode_threads=={threading.get_ident()}
    assert result['peak_in_flight']<=workers


@pytest.mark.parametrize('change', ['kind','site','id','fieldid','duplicate','partial_day',
    'url','etag','layer','range','requests','body','header','logical','allocated',
    'workers','expired','nan','promotion','wall'])
def test_invalid_batch_is_refused_before_output_or_http(tmp_path, change):
    value=batch(); called=[]
    if change=='kind': value['kind']='other'
    elif change=='site': value['site']='other'
    elif change=='id': value['batch_id']='../escape'
    elif change=='fieldid': value['fields'][0]['field_id']='a/b'
    elif change=='duplicate': value['fields'][-1]=deepcopy(value['fields'][0])
    elif change=='partial_day': value['fields'].pop()
    elif change=='url': value['fields'][0]['url'] += '.idx'
    elif change=='etag': value['fields'][0]['parent']['etag']='W/"test"'
    elif change=='layer': value['fields'][0]['range']['level']='other-layer'
    elif change=='range': value['fields'][0]['range']['end']=10000
    elif change=='requests': value['caps']['requests']-=1
    elif change=='body': value['caps']['body_bytes']-=1
    elif change=='header': value['caps']['header_bytes']-=1
    elif change=='logical': value['caps']['logical_bytes']-=1
    elif change=='allocated': value['caps']['allocated_bytes']-=1
    elif change=='workers': value['caps']['maximum_workers']=9
    elif change=='expired': value['deadline_epoch']=time.time()-1
    elif change=='nan': value['deadline_epoch']=float('nan')
    elif change=='promotion': value['source_adopted']=True
    elif change=='wall': value['caps']['wall_seconds']=True
    def unexpected(*a): called.append(1); raise AssertionError()
    out=tmp_path/'refused'
    with pytest.raises((ValueError, KeyError)):
        p.run_batch(value,out,4,fetcher=unexpected,decoder=DECODER)
    assert not out.exists() and not called


@pytest.mark.parametrize('workers',[0,9,True,2.0])
def test_invalid_requested_workers(tmp_path,workers):
    with pytest.raises(ValueError): execute(tmp_path,workers=workers)


def test_existing_output_is_never_resumed(tmp_path):
    value,out,_=execute(tmp_path)
    with pytest.raises(FileExistsError):
        p.run_batch(value,out,4,fetcher=fetch,decoder=DECODER)


def test_guard_runs_before_durable_intent_and_request(tmp_path):
    calls=[]
    def guard(*,incoming):
        assert incoming==100
        calls.append('guard')
    def checked(row, deadline):
        assert 'guard' in calls
        log=tmp_path/'batch-output'/'requests.jsonl'
        assert any(x['event']=='intent' and x['field_id']==row['field_id'] for x in events(log.parent))
        return fetch(row,deadline)
    _,_,result=execute(tmp_path,guard=guard,fetcher=checked)
    assert result['status']=='PASS_TECHNICAL_NATIVE_BATCH' and len(calls)==16


def test_guard_failure_stops_without_spending_request(tmp_path):
    def refused(**kwargs): raise RuntimeError('private details not logged')
    _,out,result=execute(tmp_path,guard=refused)
    assert result['status']=='HOLD' and result['requests']==0
    assert 'private details' not in (out/'requests.jsonl').read_text()


@pytest.mark.parametrize('failure',['exception','truncated','generation','status','redirect','headercharge'])
def test_failures_stop_assignments_drain_and_retain_full_exposure(tmp_path,failure):
    counter=0; lock=threading.Lock()
    def broken(row,deadline):
        nonlocal counter
        with lock: counter+=1; n=counter
        if n!=1:
            time.sleep(.03)
            return fetch(row,deadline)
        if failure=='exception':
            raise p.FetchFailure('HTTP_OR_PAYLOAD_FAILURE',body_bytes=20,header_bytes=5000)
        result=fetch(row,deadline)
        if failure=='truncated': result['raw']=b'xx'
        elif failure=='generation': result['response']['headers']['ETag']='"'+'1'*32+'"'
        elif failure=='status': result['response']['status']=200
        elif failure=='redirect': result['response']['url']+='evil'
        elif failure=='headercharge': result['observed_header_bytes']=1
        return result
    value,out,result=execute(tmp_path,fetcher=broken)
    assert result['status']=='HOLD'
    assert 1<=result['requests']<=4
    assert result['uncertain_body_bytes']==100
    assert result['uncertain_header_bytes']==p.HEADER_RESERVE
    failed=[x for x in events(out) if x['event']=='outcome' and not x['success']]
    assert len(failed)==1
    assert result['body_reserved_or_observed_bytes']==result['requests']*100
    assert p.audit_batch(value,out,decoder=DECODER)['status']=='HOLD'


@pytest.mark.parametrize('change',['native','qualified','daily','intent','headercharge','final',
                                   'unlisted','torn','duplicate_outcome','sequence','symlink'])
def test_independent_audit_detects_changes(tmp_path,change):
    value,out,_=execute(tmp_path)
    key=value['fields'][0]['field_id']
    if change=='native': (out/'native'/f'{key}.grib2').write_bytes(b'y'*100)
    elif change=='qualified':
        path=out/'qualified'/f'{key}.json'; record=p.read_json(path); record['value']+=1
        path.write_bytes(p.canonical(record))
    elif change=='daily':
        path=out/'daily.json'; record=p.read_json(path); record[0]['ppt_mm']+=1
        path.write_bytes(p.canonical(record))
    elif change=='final':
        path=out/'batch.final.json'; record=p.read_json(path); record['qualified_fields']-=1
        path.write_bytes(p.canonical(record))
    elif change=='unlisted': (out/'extra').write_text('x')
    elif change=='torn':
        path=out/'requests.jsonl'; path.write_bytes(path.read_bytes()[:-1])
    elif change=='symlink':
        path=out/'native'/f'{key}.grib2'; target=tmp_path/'other'; path.rename(target); path.symlink_to(target)
    else:
        values=events(out)
        if change=='intent': values[0]['reserved_body_bytes']-=1
        elif change=='headercharge':
            next(x for x in values if x['event']=='outcome')['observed_header_bytes']-=1
        elif change=='duplicate_outcome': values.append(next(x for x in values if x['event']=='outcome'))
        elif change=='sequence': values[-1]['sequence']+=1
        rewrite_events(out,values)
    with pytest.raises(ValueError): p.audit_batch(value,out,decoder=DECODER)


def test_incomplete_crash_intent_keeps_full_reservation(tmp_path):
    value,out,_=execute(tmp_path,workers=1)
    first=events(out)[0]
    rewrite_events(out,[first])
    for path in (out/'native').iterdir(): path.unlink()
    for path in (out/'qualified').iterdir(): path.unlink()
    (out/'daily.json').unlink(); (out/'batch.final.json').unlink()
    result=p.audit_batch(value,out,decoder=DECODER)
    assert result['status']=='HOLD' and result['requests']==1
    assert result['uncertain_body_bytes']==100
    assert result['body_reserved_or_observed_bytes']==100
    assert result['uncertain_header_bytes']==p.HEADER_RESERVE


def test_source_reference_is_verified_at_admission_and_closure(tmp_path):
    source=tmp_path/'source.py'; source.write_text('source-v1')
    value=batch(); value['source_root']=str(tmp_path)
    value['source_refs']=[dict(path=source.name,bytes=source.stat().st_size,
                             sha256=hashlib.sha256(source.read_bytes()).hexdigest())]
    value,out,result=execute(tmp_path,value=value)
    assert result['status']=='PASS_TECHNICAL_NATIVE_BATCH'
    source.write_text('source-v2')
    with pytest.raises(ValueError,match='SOURCE_CHANGED'): p.audit_batch(value,out,decoder=DECODER)


def test_free_space_reservation_refuses_before_http(tmp_path,monkeypatch):
    value=batch(); value['caps']['free_floor_bytes']=100
    monkeypatch.setattr(p.shutil,'disk_usage',lambda _:SimpleNamespace(free=value['caps']['allocated_bytes']+99))
    with pytest.raises(ValueError,match='FREE_SPACE'): execute(tmp_path,value=value)


def test_json_reader_refuses_duplicates_nonfinite_and_hardlinks(tmp_path):
    for raw in (b'{"x":1,"x":2}',b'{"x":NaN}'):
        with pytest.raises(ValueError): p.parse_json(raw)
    source=tmp_path/'file'; source.write_text('x')
    import os
    os.link(source,tmp_path/'alias')
    with pytest.raises(ValueError): p.bound_bytes(source)


def test_native_qualification_failure_is_hold_and_not_retried(tmp_path):
    calls=[]
    def bad_decoder(raw,row,**kwargs):
        calls.append(row['field_id'])
        raise RuntimeError('untrusted decoder exception text')
    decoder=SimpleNamespace(qualify_field=bad_decoder,aggregate_days=fixture.q.aggregate_days)
    _,out,result=execute(tmp_path,decoder=decoder)
    assert result['status']=='HOLD' and result['qualified_fields']==0
    assert 1<=len(calls)<=4
    assert 'untrusted decoder exception text' not in (out/'requests.jsonl').read_text()


def test_uncertain_partial_bytes_are_not_double_charged(tmp_path):
    def failed(row,deadline):
        raise p.FetchFailure('HTTP_OR_PAYLOAD_FAILURE',body_bytes=37,header_bytes=4900)
    _,_,result=execute(tmp_path,fetcher=failed,workers=1)
    assert result['requests']==1
    assert result['body_reserved_or_observed_bytes']==100
    assert result['header_reserved_or_observed_bytes']==p.HEADER_RESERVE


def test_header_count_and_exact_framing_are_bounded_without_actual_network(monkeypatch):
    row=fields()[0]; received=[]
    evidence=fixture.response(row)
    class Headers:
        def getlist(self,name): return [evidence['headers'][name]]
    class Raw:
        headers=Headers()
        def read(self,size,decode_content):
            assert decode_content is False
            return b'x'*min(size,100)
    class Response:
        status_code=206; headers=evidence['headers']; raw=Raw(); url=row['url']
        def close(self): received.append('close')
    class Cookies:
        def clear(self): received.append('clear')
    class Session:
        cookies=Cookies()
        def get(self,url,**kwargs):
            received.append(kwargs)
            return Response()
    fetcher=p.HTTPFetcher()
    monkeypatch.setattr(fetcher,'_session',lambda:Session())
    fetcher.local.session=Session()
    result=fetcher(row,time.time()+10)
    assert result['raw']==b'x'*100
    assert result['observed_header_bytes']==p._header_charge(evidence['headers'])
    options=received[0]
    assert options['allow_redirects'] is False and options['stream'] is True
    assert options['headers']['If-Match']==row['parent']['etag']
    assert options['headers']['Range']==f"bytes={row['range']['start']}-{row['range']['end']}"
    assert received[-2:]==['close','clear']
    assert p.http.client._MAXLINE==4096 and p.http.client._MAXHEADERS==64


@pytest.mark.parametrize('failure',['duplicate','transfer','content_encoding','timeout','truncated','redirect','status'])
def test_default_transport_failure_categories_are_fixed(monkeypatch,failure):
    row=fields()[0]; evidence=fixture.response(row)
    if failure=='transfer': evidence['headers']['Transfer-Encoding']='chunked'
    elif failure=='content_encoding': evidence['headers']['Content-Encoding']='gzip'
    class Headers:
        def getlist(self,name):
            return [evidence['headers'][name]]*(2 if failure=='duplicate' else 1)
    class Raw:
        headers=Headers()
        def read(self,*a,**k): return b'' if failure=='truncated' else b'x'*100
    class Response:
        status_code=200 if failure=='status' else 206
        headers=evidence['headers']; raw=Raw()
        url=row['url']+'different' if failure=='redirect' else row['url']
        def close(self): pass
    class Session:
        cookies=SimpleNamespace(clear=lambda:None)
        def get(self,*a,**k):
            if failure=='timeout': raise RuntimeError('private runtime details')
            return Response()
    fetcher=p.HTTPFetcher(); fetcher.local.session=Session()
    with pytest.raises(p.FetchFailure,match='^HTTP_OR_PAYLOAD_FAILURE$'):
        fetcher(row,time.time()+10)


def test_header_undercharge_is_detected_in_independent_replay(tmp_path):
    value,out,_=execute(tmp_path)
    values=events(out)
    event=next(x for x in values if x['event']=='outcome')
    event['observed_header_bytes']=1
    rewrite_events(out,values)
    with pytest.raises(ValueError): p.audit_batch(value,out,decoder=DECODER)


def test_source_relative_path_escape_and_nonfinite_caps_refused(tmp_path):
    value=batch(); value['source_refs']=[dict(path='../escape',bytes=1,sha256='0'*64)]
    with pytest.raises(ValueError,match='SOURCE_PATH_ESCAPE'): p.validate_batch(value,4)
    value=batch(); value['caps']['requests']=True
    with pytest.raises(ValueError): p.validate_batch(value,4)


def test_source_changes_during_download_prevent_acceptance(tmp_path):
    source=tmp_path/'owned.py'; source.write_text('v1')
    value=batch(); value['source_refs']=[dict(path=str(source),bytes=2,
                        sha256=hashlib.sha256(source.read_bytes()).hexdigest())]
    changed=threading.Event()
    def mutate(row,deadline):
        if not changed.is_set():
            changed.set(); source.write_text('v2')
        return fetch(row,deadline)
    _,_,result=execute(tmp_path,value=value,fetcher=mutate)
    assert result['status']=='HOLD' and result['category']=='INDEPENDENT_REPLAY_FAILURE'


def test_intent_is_fsynced_before_thread_start(tmp_path,monkeypatch):
    synced=set(); lock=threading.Lock()
    def sync(descriptor):
        import os
        try: target=os.readlink(f'/proc/self/fd/{descriptor}')
        except OSError: return
        if target.endswith('requests.jsonl'):
            with lock:
                for event in events(Path(target).parent):
                    if event['event']=='intent': synced.add(event['field_id'])
    monkeypatch.setattr(p.os,'fsync',sync)
    def checked(row,deadline):
        with lock: assert row['field_id'] in synced
        return fetch(row,deadline)
    _,_,result=execute(tmp_path,fetcher=checked)
    assert result['status']=='PASS_TECHNICAL_NATIVE_BATCH'


def test_source_is_not_rehashed_for_each_http_assignment(tmp_path,monkeypatch):
    calls=[]; original=p._sources
    def sources(value): calls.append(True); return original(value)
    monkeypatch.setattr(p,'_sources',sources)
    _,_,result=execute(tmp_path)
    assert result['status']=='PASS_TECHNICAL_NATIVE_BATCH' and len(calls)==2
