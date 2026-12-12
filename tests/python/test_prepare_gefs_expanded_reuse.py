"""Retained-message qualification rejects substituted bytes and generations."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_gefs_expanded_reuse as q


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError('Offline reuse tests cannot open the network')
    monkeypatch.setattr(socket, 'create_connection', refused)


def file_ref(path, raw):
    path.write_bytes(raw)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def task():
    return dict(issue='2021-01-22', lead=54, origin='2021-01-23', target_day='2021-01-24',
        role='provider_mean', key='gefs.20210122/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f054',
        url=q.daily.HOST+'gefs.20210122/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f054')


@pytest.mark.parametrize('change', ['hash', 'length', 'path', 'mutated'])
def test_body_substitution_refused(tmp_path, change):
    ref=file_ref(tmp_path/'native.grib', b'original')
    evidence=q.Evidence()
    if change == 'hash': ref['sha256']='0'*64
    elif change == 'length': ref['bytes']+=1
    elif change == 'path': ref['path']=str(tmp_path/'absent')
    else:
        evidence.bind(ref)
        (tmp_path/'native.grib').write_bytes(b'replaced')
    with pytest.raises(ValueError): evidence.bind(ref)


def test_cached_identity_still_checks_expected_reference(tmp_path):
    ref=file_ref(tmp_path/'native.grib', b'original')
    evidence=q.Evidence();evidence.bind(ref)
    with pytest.raises(ValueError): evidence.bind(dict(ref,sha256='0'*64))


@pytest.mark.parametrize('change', ['origin','issue','url','lead','target','schema'])
def test_old_schema_cannot_reassign_consumers(change):
    old=task()
    if change=='origin':old['origin']='2021-01-24'
    elif change=='issue':old['issue']='2021-01-21'
    elif change=='url':old['url']+='x'
    elif change=='lead':old['lead']=55
    elif change=='target':old['target_day']='2021-01-25'
    else:old['future_origins']=[]
    with pytest.raises(ValueError):q.normalize_task(old)


def test_independent_index_range_ends_and_layers():
    normalized=q.normalize_task(task())
    raw=(b'1:0:d=2021012200:TMP:surface:54 hour fcst:ens mean\n'
         b'2:100:d=2021012200:SOILW:0-0.1 m below ground:54 hour fcst:ens mean\n'
         b'3:200:d=2021012200:SOILW:0.1-0.4 m below ground:54 hour fcst:ens mean\n'
         b'4:300:d=2021012200:APCP:surface:48-54 hour acc fcst:ens mean\n')
    selected=q.selected_ranges(raw,normalized,dict(size=500))
    assert [(x['short_name'],x['start'],x['end']) for x in selected]==[('SOILW',100,199),('APCP',300,499)]
    with pytest.raises(ValueError):q.selected_ranges(raw.replace(b'2021012200',b'2021012300'),normalized,dict(size=500))
    with pytest.raises(ValueError):q.selected_ranges(raw.replace(b'48-54 hour',b'0-54 hour'),normalized,dict(size=500))


@pytest.mark.parametrize('change', ['etag','generation','range','body','request'])
def test_legacy_sidecar_generation_and_literal_range_required(tmp_path,change):
    e=q.Evidence();parent=dict(size=500,etag='"'+'0'*32+'"',last_modified='2021-01-22T04:04:34Z')
    payload=file_ref(tmp_path/'native.grib',b'0'*100)
    doc=dict(request=dict(url='https://example.invalid/x',byte_start=100,byte_end=199),
        archive_object=deepcopy(parent),payload=payload,
        headers=dict(etag=parent['etag'],last_modified='Fri, 22 Jan 2021 04:04:34 GMT',content_range='bytes 100-199/500'))
    if change=='etag':doc['headers']['etag']='"'+'1'*32+'"'
    elif change=='generation':doc['headers']['last_modified']='Fri, 22 Jan 2021 04:04:35 GMT'
    elif change=='range':doc['headers']['content_range']='bytes 100-200/500'
    elif change=='body':doc['payload']=dict(payload,sha256='0'*64)
    else:doc['request']['byte_start']=101
    ref=file_ref(tmp_path/'receipt.json',q.canonical(doc))
    with pytest.raises(ValueError):q.legacy_sidecar(e,ref,'https://example.invalid/x',parent,payload,100,199)


def test_duplicate_metadata_key_refused():
    with pytest.raises(ValueError):q.parse(b'{"x":1,"x":2}')


def test_actual_retained_native_sample_is_decoded_and_body_bound():
    path=q.BASE/'gefs_service_recovery_20261209_r01/future_mean/campaign_receipt.json'
    if not path.exists():pytest.skip('Local retained archive is not available')
    pytest.importorskip('eccodes')
    receipt=json.loads(path.read_text());parent=json.loads(Path(receipt['parent_records'][0]['path']).read_text())
    field=parent['fields'][0];e=q.Evidence();normalized=q.normalize_task(parent['task'])
    response=json.loads(Path(field['evidence']['receipt']['path']).read_text())
    row=dict(field_id='actual-sample',task=normalized,url=normalized['url'],parent=response['archive_object'],range=field['range'])
    decoded=q.qualify_raw(e.payload(field['evidence']['payload']),row,field['decoded'])
    assert decoded['value']==field['decoded']['value'] and decoded['cell']==q.daily.native.CELL
    wrong=deepcopy(field['decoded']);wrong['value']+=.1
    with pytest.raises(ValueError,match='native decoding differs'):
        q.qualify_raw(e.payload(field['evidence']['payload']),row,wrong)
