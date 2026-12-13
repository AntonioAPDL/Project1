"""Offline qualification custody, reference equivalence and audit-hook checks."""
from copy import deepcopy
import hashlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import qualify_gefs_dual_site as q
import gefs_parallel_native as p
import test_gefs_parallel_native as fixture


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(p.os,'fsync',lambda _:None)
    monkeypatch.setattr(q.sys,'addaudithook',lambda hook:None)
    monkeypatch.setattr(p.qualification,'qualify_field',fixture.qualify)
    monkeypatch.setattr(fixture.socket,'create_connection',
                        lambda *a,**k:pytest.fail('Actual network forbidden'))


def reference(root):
    root.mkdir()
    (root/'pilot').mkdir(); (root/'pilot'/'qualified').mkdir(); (root/'pilot'/'native').mkdir()
    rows=fixture.fields(q.DAYS); records=[]
    for row in rows:
        row['target_date']=p.qualification.field_identity(row)['target_date']
        raw=b'x'*100
        native=root/'pilot'/'native'/(row['field_id']+'.grib2')
        native.write_bytes(raw)
        record=fixture.qualify(raw,row,response=fixture.fixture.response(row))
        record['native_payload']=q.identity(native)
        (root/'pilot'/'qualified'/(row['field_id']+'.json')).write_bytes(p.canonical(record))
        records.append(record)
    (root/'native_manifest.json').write_bytes(p.canonical(dict(fields=rows)))
    daypath=root/'pilot'/'daily.json'
    daypath.write_bytes(p.canonical(dict(source_adopted=False,independent_replay=dict(status='PASS'),
                                        days=p.qualification.aggregate_days(records))))
    accepted=dict(status='PASS_COMPLETE_TECHNICAL_NATIVE_PACKET',
                  manifest=q.identity(root/'native_manifest.json'),daily_products=[q.identity(daypath)])
    (root/'packet.closed.json').write_bytes(p.canonical(accepted))
    return root


def prepared(tmp_path):
    ref=reference(tmp_path/'reference')
    q.prepare_fixture(ref,tmp_path/'fixture')
    return ref,tmp_path/'fixture'/'fixture.json'


def test_prepare_and_both_worker_counts_match_original_daily(tmp_path):
    _,path=prepared(tmp_path)
    fixture_doc=p.read_json(path)
    assert len(fixture_doc['rows'])==32 and fixture_doc['days']==list(q.DAYS)
    result=q.qualify(path,tmp_path/'qualification')
    assert result['status']=='PASS_OFFLINE_FIXTURE'
    assert result['tested_workers']==[1,4]
    assert result['actual_HTTP_requests']==0
    assert result['accepted_original_daily_equal'] and result['source_identity_pre_post_equal']
    assert len(result['source_refs'])==5
    assert result['model_fits_started']==0


@pytest.mark.parametrize('change',['status','manifest','daily','native','binding','domain'])
def test_original_acceptance_custody_is_checked(tmp_path,change):
    root=reference(tmp_path/'reference')
    accepted=p.read_json(root/'packet.closed.json')
    if change=='status':
        accepted['status']='PASS_FAKE'; (root/'packet.closed.json').write_bytes(p.canonical(accepted))
    elif change=='manifest': (root/'native_manifest.json').write_bytes(b'{}\n')
    elif change=='daily': (root/'pilot'/'daily.json').write_bytes(b'{}\n')
    elif change=='native': next((root/'pilot'/'native').iterdir()).write_bytes(b'y'*100)
    elif change=='binding':
        path=next((root/'pilot'/'qualified').iterdir()); record=p.read_json(path)
        record['metadata_plan_binding']['url']+='different'; path.write_bytes(p.canonical(record))
    elif change=='domain':
        path=root/'native_manifest.json'; manifest=p.read_json(path); manifest['fields'].pop()
        path.write_bytes(p.canonical(manifest)); accepted['manifest']=q.identity(path)
        (root/'packet.closed.json').write_bytes(p.canonical(accepted))
    with pytest.raises((ValueError,KeyError)): q.prepare_fixture(root,tmp_path/'fixture')


@pytest.mark.parametrize('change',['kind','fixtureflag','httpcount','days','count','duplicate',
                                   'path','name','hash','bytes','target','accepted_domain'])
def test_fixture_changes_are_refused(tmp_path,change):
    _,path=prepared(tmp_path); doc=p.read_json(path)
    if change=='kind': doc['kind']='other'
    elif change=='fixtureflag': doc['fixture_only']=False
    elif change=='httpcount': doc['actual_HTTP_requests']=1
    elif change=='days': doc['days'].reverse()
    elif change=='count': doc['rows'].pop()
    elif change=='duplicate': doc['rows'][-1]=deepcopy(doc['rows'][0])
    elif change=='path': doc['rows'][0]['native']['path']='../escape.grib2'
    elif change=='name': doc['rows'][0]['native']['path']='different.grib2'
    elif change=='hash': doc['rows'][0]['native']['sha256']='0'*64
    elif change=='bytes': doc['rows'][0]['native']['bytes']+=1
    elif change=='target': doc['rows'][0]['field']['task']['weather_issue_date']='2021-03-01'
    elif change=='accepted_domain': doc['accepted_daily'].pop()
    path.write_bytes(p.canonical(doc))
    with pytest.raises((ValueError,KeyError)): q.qualify(path,tmp_path/'qualification')


def test_wrong_reference_daily_values_are_detected_even_when_parallel_agrees(tmp_path):
    _,path=prepared(tmp_path); doc=p.read_json(path)
    doc['accepted_daily'][0]['ppt_mm']+=1
    path.write_bytes(p.canonical(doc))
    with pytest.raises(ValueError,match='ACCEPTED_REFERENCE_DAILY_VALUES_CHANGED'):
        q.qualify(path,tmp_path/'qualification')


@pytest.mark.parametrize('event',['socket.connect','socket.connect_ex','socket.getaddrinfo',
    'socket.gethostbyname','socket.gethostbyname_ex','subprocess.Popen','os.system','os.exec','os.posix_spawn'])
def test_network_and_process_audit_events_are_blocked(event):
    with pytest.raises(RuntimeError,match='OFFLINE_FIXTURE_NETWORK_OR_PROCESS_REFUSED'):
        q.offline_guard(event,())
    q.offline_guard('open',())


def test_existing_fixture_and_output_are_not_reused(tmp_path):
    root,path=prepared(tmp_path)
    with pytest.raises(ValueError): q.prepare_fixture(root,path.parent)
    out=tmp_path/'qualification';out.mkdir()
    with pytest.raises(ValueError): q.qualify(path,out)


def test_local_source_change_during_qualification_is_detected(tmp_path,monkeypatch):
    _,path=prepared(tmp_path); original=q.identity; counts={}
    def changing(value):
        result=original(value)
        if Path(value).name=='gefs_parallel_native.py':
            counts[str(value)]=counts.get(str(value),0)+1
            if counts[str(value)]>1: result['sha256']='0'*64
        return result
    monkeypatch.setattr(q,'identity',changing)
    with pytest.raises(ValueError,match='QUALIFICATION_INPUT_OR_SOURCE_CHANGED'):
        q.qualify(path,tmp_path/'qualification')
