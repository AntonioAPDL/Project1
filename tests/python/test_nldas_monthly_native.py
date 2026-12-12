"""Synthetic public-native capture and strict monthly derivation only."""
import csv
from datetime import datetime, timedelta
import gzip
import hashlib
import io
import json
from pathlib import Path
import random
import socket
import sys
import time
from urllib.parse import urlencode

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import nldas_monthly_native as q


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs): raise AssertionError('No real socket or credential access')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(q.core.frozen, 'credential_pair', forbidden)


def expected(role='precipitation',start_day='1993-01-01',closing='1993-02-01'):
    private = role == 'earthdata_auth'
    return dict(attempt_id='fixture.'+role, task_id=role, method='POST' if private else 'GET',
        url=q.core.frozen.AUTH_URL if private else q.core.frozen.SERVICE+'?'+urlencode(dict(
            data='NLDAS_FORA0125_H_2_0_Rainf' if role == 'precipitation' else 'NLDAS_NOAH0125_H_2_0_SoilM_0_10cm',
            location='[37.0625,-122.0625]', time=start_day+'T'+('01' if role == 'precipitation' else '06')+':00:00/'+closing+'T00:00:00')),
        body_reservation=16384 if private else 65536, header_reservation=16384, private_response=private)


def monthly_csv(role='precipitation', garbage=None, start_day='1993-01-01', closing='1993-02-01'):
    rain = role == 'precipitation'; first=datetime.fromisoformat(start_day)
    start=first+timedelta(hours=1 if rain else 6)
    days=(datetime.fromisoformat(closing)-first).days
    metadata = dict(prod_name='NLDAS_FORA0125_H.2.0' if rain else 'NLDAS_NOAH0125_H.2.0',
        doi='10.5067/THUF4J1RLSYG' if rain else '10.5067/T4OW83T8EXDO',
        param_short_name='Rainf' if rain else 'SoilM_0_10cm', unit='kg m-2', undef='-9999',
        begin_time=start.strftime('%Y-%m-%d %H:%M:%S'), end_time=closing+' 00:00:00',
        lat='37.0625',lon='-122.0625',lat_resolution='.125',lon_resolution='.125')
    output=io.StringIO(newline='');writer=csv.writer(output,lineterminator='\n')
    writer.writerows(metadata.items());output.write('\n');writer.writerow(['Timestamp (UTC)','Data'])
    for i in range(days*24-(0 if rain else 5)):
        writer.writerow([(start+timedelta(hours=i)).strftime('%Y-%m-%d %H:%M:%S'), '1' if rain else '10'])
        if i == 0 and garbage: output.write(garbage+'\n')
    return output.getvalue().encode()


def wire(body, *, status=b'200 OK', headers=b''):
    return b'HTTP/1.1 '+status+b'\r\nContent-Length: '+str(len(body)).encode()+b'\r\n'+headers+b'\r\n'+body


class FakeConnection:
    def __init__(self, raw): self.stream=io.BytesIO(raw);self.closed=False
    def makefile(self,*args,**kwargs): return self.stream
    def settimeout(self,*args,**kwargs): pass
    def request(self,*args,**kwargs): pass
    def getresponse(self):
        response=self.response_class(self);response.begin();return response
    def close(self): self.closed=True


def run(tmp_path, body=None, *, role='precipitation', raw=None, callback_failure=None,
        gzip_cap=65536, header_cap=16384, headers=b'', status=b'200 OK', secrets=('KNOWN_PRIVATE_SECRET',)):
    e=expected(role);j=q.core.AttemptJournal(tmp_path/'attempt.jsonl',e,deadline=time.monotonic()+30)
    if callback_failure:
        event=j.event
        def callback(kind,**fields):
            if kind == callback_failure and (kind != 'wire_charge' or fields['part']=='body'):
                raise OSError('PRIVATE_CALLBACK_DETAIL')
            return event(kind,**fields)
        j.event=callback
    connections=[];body=monthly_csv(role) if body is None else body
    def factory(*args,**kwargs):
        c=FakeConnection(wire(body,status=status,headers=headers) if raw is None else raw)
        connections.append(c);return c
    result=q.run_capture(j,'Basic PRIVATE_AUTHORIZATION' if e['private_response'] else 'Bearer PRIVATE_AUTHORIZATION',
        connection_factory=factory,known_secrets=secrets,output=tmp_path,gzip_cap=gzip_cap,header_cap=header_cap)
    assert all(c.closed and c.stream.closed for c in connections)
    return result,j


@pytest.mark.parametrize('role,rows,value',[('precipitation',744,'24'),('soil',739,'0.1')])
def test_complete_month_retains_one_lossless_entity_and_existing_daily_arithmetic(tmp_path,role,rows,value):
    body=monthly_csv(role);r,j=run(tmp_path,body,role=role);report=r.report()
    assert report['status']=='PASS_PUBLIC_CAPTURE'
    native=report['native'];stored=Path(native['gzip']['path']).read_bytes()
    assert gzip.decompress(stored)==body and native['raw_sha256']==hashlib.sha256(body).hexdigest()
    assert native['complete'] is True and native['representation']=='decoded_http_entity'
    assert report['derived']['service_rows']==rows and len(report['derived']['daily'])==31
    assert all(x['physical_value']==value for x in report['derived']['daily'])
    assert report['derived']['strict_all_nonblank_two_column_precheck'] is True
    assert report['retention']['metadata_bytes']==j.path.stat().st_size
    assert report['retention']['files']==3 and report['retention']['derived_bytes']==0
    assert set(p.name for p in tmp_path.iterdir())=={'attempt.jsonl','native.response.gz','public.headers.json'}
    assert not report['acquisition_authorized'] and not report['fitting_authorized']


@pytest.mark.parametrize('start,closing,days',[('1996-02-01','1996-03-01',29),('2020-09-01','2020-09-26',25)])
@pytest.mark.parametrize('role',['precipitation','soil'])
def test_reused_derivation_respects_leap_and_final_partial_month_support(start,closing,days,role):
    result=q.strict_month(monthly_csv(role,start_day=start,closing=closing),expected(role,start,closing))
    assert len(result['daily'])==days
    assert result['service_rows']==days*24-(0 if role=='precipitation' else 5)
    assert result['daily'][0]['date']==start
    assert result['daily'][-1]['date']==(datetime.fromisoformat(closing)-timedelta(days=1)).date().isoformat()


def test_chunked_complete_response_stores_decoded_entity_without_chunk_framing(tmp_path):
    body=monthly_csv();chunk=f'{len(body):x}\r\n'.encode()+body+b'\r\n0\r\nX-Test: trailer\r\n\r\n'
    raw=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n'+chunk
    r,j=run(tmp_path,body,raw=raw);report=r.report()
    assert report['status']=='PASS_PUBLIC_CAPTURE'
    assert report['accounting']['costs']['body']==len(chunk)
    assert gzip.decompress(Path(report['native']['gzip']['path']).read_bytes())==body
    assert report['native']['raw_bytes']==len(body)


def test_complete_decoded_entity_survives_later_cleanup_failure_without_source_pass(tmp_path):
    body=monthly_csv();chunk=f'{len(body):x}\r\n'.encode()+body+b'\r\n0\r\n\r\n'
    raw=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n'+chunk
    class FailSecondClose(FakeConnection):
        def __init__(self,raw): super().__init__(raw);self.calls=0
        def close(self):
            self.calls+=1;self.closed=True
            if self.calls>1: raise OSError('PRIVATE_LATE_CLEANUP')
    j=q.core.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30)
    r=q.run_capture(j,'Bearer PRIVATE_AUTHORIZATION',connection_factory=lambda *a,**k:FailSecondClose(raw),
        known_secrets=('KNOWN_PRIVATE_SECRET',),output=tmp_path);report=r.report()
    assert report['status']=='HOLD' and report['core_outcome']['cleanup_failed'] is True
    assert report['native']['complete'] is True and report['native']['representation']=='decoded_http_entity'
    assert gzip.decompress(Path(report['native']['gzip']['path']).read_bytes())==body
    assert report['partial_native_withheld_reason'] is None and report['derived'] is None


@pytest.mark.parametrize('secret_split',[False,True])
def test_partial_chunked_wire_is_withheld_until_framing_aware_privacy_is_qualified(tmp_path,secret_split):
    if secret_split:
        chunk=b'5\r\nKNOWN\r\nf\r\n_PRIVATE_SECRET\r\n0\r\n\r\n'
        assert b'KNOWN_PRIVATE_SECRET' not in chunk
    else:
        chunk=b'3\r\nabc\r\n0\r\n\r\n'
    raw=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n'+chunk
    r,j=run(tmp_path,b'ignored',raw=raw,callback_failure='request_settled');report=r.report()
    assert report['status']=='HOLD' and report['native'] is report['derived'] is None
    assert report['error_category']=='PARTIAL_CHUNKED_NATIVE_WITHHELD'
    assert report['partial_native_withheld_reason']=='PARTIAL_CHUNKED_PRIVACY_SCREENING_UNQUALIFIED'
    assert not (tmp_path/'native.response.gz').exists() and report['safe_headers'] is not None
    assert report['accounting']['status']=='HOLD_AMBIGUOUS'
    assert report['accounting']['costs']['body']==65536
    assert report['retention']['native_bytes']==0 and report['retention']['files']==2
    assert 'KNOWN_PRIVATE_SECRET' not in json.dumps(report)


@pytest.mark.parametrize('failure',['wire_charge','request_settled'])
def test_public_body_observed_before_failed_callback_is_preserved_as_unparsed_wire_prefix(tmp_path,failure):
    body=monthly_csv();r,j=run(tmp_path,body,callback_failure=failure);report=r.report()
    assert report['status']=='HOLD' and report['core_outcome']['completed'] is False
    native=report['native'];saved=gzip.decompress(Path(native['gzip']['path']).read_bytes())
    assert saved and body.startswith(saved)
    assert native['representation']=='http_body_wire_prefix' and native['complete'] is False
    assert report['derived'] is None and report['accounting']['status']=='HOLD_AMBIGUOUS'
    assert native['raw_sha256']==hashlib.sha256(saved).hexdigest()
    assert 'PRIVATE_CALLBACK_DETAIL' not in json.dumps(report)


def test_truncated_response_retains_exact_observed_prefix_and_full_spent_exposure(tmp_path):
    body=monthly_csv()[:1000];raw=wire(body).replace(b'Content-Length: 1000',b'Content-Length: 2000')
    r,j=run(tmp_path,body,raw=raw);report=r.report()
    assert report['status']=='HOLD' and report['native']['complete'] is False
    assert gzip.decompress(Path(report['native']['gzip']['path']).read_bytes())==body
    assert report['accounting']['costs']['body']==65536
    assert report['accounting']['costs']['uncertain_body']==65536-len(body)


@pytest.mark.parametrize('payload,valid',[(b'{"access_token":"PRIVATE_VALID_TOKEN"}',True),(b'{"missing":"PRIVATE_INVALID_PAYLOAD"}',False)])
def test_authentication_body_and_all_headers_remain_memory_only(tmp_path,payload,valid):
    r,j=run(tmp_path,payload,role='earthdata_auth',headers=b'ETag: PRIVATE_HEADER\r\n')
    report=r.report();assert report['private_authentication_validated'] is valid
    assert report['status']==('PASS_PRIVATE_ACCOUNTING' if valid else 'HOLD')
    assert report['native'] is report['safe_headers'] is report['derived'] is None
    assert report['retention']['native_bytes']==report['retention']['header_bytes']==0
    assert report['retention']['files']==1 and list(tmp_path.iterdir())==[j.path]
    assert r.outcome.body==payload
    assert not any(x in json.dumps(report) for x in ['PRIVATE_VALID_TOKEN','PRIVATE_INVALID_PAYLOAD','PRIVATE_HEADER','PRIVATE_AUTHORIZATION'])


def test_private_accounting_does_not_claim_unrelated_public_artifacts(tmp_path):
    (tmp_path/'native.response.gz').write_bytes(b'unrelated-preserved-object')
    r,j=run(tmp_path,b'{"access_token":"PRIVATE_VALID_TOKEN"}',role='earthdata_auth')
    report=r.report()
    assert report['retention']['files']==1
    assert report['retention']['native_bytes']==report['retention']['header_bytes']==0
    assert (tmp_path/'native.response.gz').read_bytes()==b'unrelated-preserved-object'


def test_known_secret_reflection_in_public_body_refuses_native_write_without_erasing_cost(tmp_path):
    r,j=run(tmp_path,b'KNOWN_PRIVATE_SECRET')
    report=r.report();assert report['status']=='HOLD' and report['native'] is None
    assert report['accounting']['costs']['body']==len(b'KNOWN_PRIVATE_SECRET')
    assert list(tmp_path.iterdir())==[j.path] and 'KNOWN_PRIVATE_SECRET' not in json.dumps(report)


def test_known_secret_in_public_header_keeps_safe_body_but_never_writes_that_header(tmp_path):
    body=monthly_csv();r,j=run(tmp_path,body,headers=b'ETag: KNOWN_PRIVATE_SECRET\r\nSet-Cookie: OMIT_ME\r\n')
    report=r.report();assert report['status']=='HOLD' and report['safe_headers'] is None
    assert gzip.decompress(Path(report['native']['gzip']['path']).read_bytes())==body
    assert report['derived'] is None and not (tmp_path/'public.headers.json').exists()


def test_inherited_redacted_token_echo_cannot_be_published_as_original_etag(tmp_path):
    body=monthly_csv();r,j=run(tmp_path,body,headers=b'ETag: PRIVATE_AUTHORIZATION\r\n')
    report=r.report()
    assert report['status']=='HOLD' and report['safe_headers'] is None and report['derived'] is None
    assert gzip.decompress(Path(report['native']['gzip']['path']).read_bytes())==body
    assert not (tmp_path/'public.headers.json').exists()


@pytest.mark.parametrize('secrets',[(),('x',)*33,('x'*8193,),('x'*8192,)*9])
def test_explicit_secret_contract_is_nonempty_and_bounded_before_transport(tmp_path,secrets):
    j=q.core.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30)
    with pytest.raises(ValueError):
        q.run_capture(j,'Bearer fixture',connection_factory=lambda *a,**k:pytest.fail('Unreviewed guard'),
            known_secrets=secrets,output=tmp_path)
    assert not j.path.exists()


def test_oversized_journal_is_refused_before_any_content_read(tmp_path,monkeypatch):
    path=tmp_path/'oversized.jsonl';path.write_bytes(b'x'*8193)
    def forbidden(*args,**kwargs): pytest.fail('Oversized journal content must not be read')
    monkeypatch.setattr(q.os,'read',forbidden)
    with pytest.raises(ValueError): q.read_journal(path)


def test_safe_headers_are_explicit_subset_not_raw_header_retention(tmp_path):
    r,j=run(tmp_path,headers=b'ETag: safe-tag\r\nSet-Cookie: PRIVATE_COOKIE\r\nWWW-Authenticate: PRIVATE_CHALLENGE\r\n')
    report=r.report();head=json.loads(Path(report['safe_headers']['path']).read_bytes())
    assert head['headers']['etag']=='safe-tag'
    assert set(head['headers'])=={'etag','content-length'}
    assert not any(x in json.dumps(report)+json.dumps(head) for x in ['PRIVATE_COOKIE','PRIVATE_CHALLENGE'])


def test_framed_http_failure_is_retained_but_never_derived_or_source_success(tmp_path):
    r,j=run(tmp_path,b'provider failure',status=b'500 Server Error')
    report=r.report();assert report['status']=='HOLD' and report['native']['complete'] is True
    assert report['native']['http_status']==500 and report['derived'] is None
    assert gzip.decompress(Path(report['native']['gzip']['path']).read_bytes())==b'provider failure'


@pytest.mark.parametrize('garbage',['NONBLANK_GARBAGE','too,many,columns','"unclosed'])
def test_every_nonblank_csv_row_is_strict_before_existing_parser(tmp_path,garbage):
    body=monthly_csv(garbage=garbage)
    with pytest.raises((ValueError,csv.Error)): q.strict_month(body,expected())
    r,j=run(tmp_path,body);report=r.report()
    assert report['status']=='HOLD' and report['derived'] is None
    assert gzip.decompress(Path(report['native']['gzip']['path']).read_bytes())==body


def test_gzip_expansion_requires_repricing_without_raw_fallback(tmp_path):
    body=random.Random(2026).randbytes(65536)
    assert len(gzip.compress(body,mtime=0))>65536
    r,j=run(tmp_path,body);report=r.report()
    assert report['status']=='HOLD' and report['native'] is None
    assert not (tmp_path/'native.response.gz').exists()
    assert list(tmp_path.iterdir())==[j.path] and report['accounting']['costs']['body']==65536


def test_existing_native_evidence_prevents_any_repeat_transport(tmp_path):
    (tmp_path/'native.response.gz').write_bytes(b'preserved')
    j=q.core.AttemptJournal(tmp_path/'attempt.jsonl',expected(),deadline=time.monotonic()+30)
    with pytest.raises(ValueError,match='repeated request'):
        q.run_capture(j,'Bearer fixture',connection_factory=lambda *a,**k:pytest.fail('Repeated acquisition'),
            known_secrets=('PRIVATE',),output=tmp_path)
    assert not j.path.exists() and (tmp_path/'native.response.gz').read_bytes()==b'preserved'


def test_failed_artifact_publication_is_counted_without_claiming_valid_descriptor(tmp_path,monkeypatch):
    original=q.save_new
    def fail(path,raw,cap):
        if path.name=='native.response.gz':
            path.write_bytes(raw[:11]);raise OSError('PRIVATE_DISK_ERROR')
        return original(path,raw,cap)
    monkeypatch.setattr(q,'save_new',fail)
    r,j=run(tmp_path);report=r.report()
    assert report['status']=='HOLD' and report['native'] is None
    assert report['retention']['native_bytes']==11 and report['retention']['files']==2
    assert 'PRIVATE_DISK_ERROR' not in json.dumps(report)


def test_original_core_and_transport_globals_unchanged_by_capture(tmp_path):
    before=(q.core.frozen.wire.WireReader,q.core.frozen.request_once.__code__,q.core.exercise_attempt.__code__)
    run(tmp_path)
    assert before==(q.core.frozen.wire.WireReader,q.core.frozen.request_once.__code__,q.core.exercise_attempt.__code__)
