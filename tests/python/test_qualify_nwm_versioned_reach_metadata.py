"""Offline bounded metadata tests; actual sockets are forbidden."""
import copy
from datetime import datetime,timedelta,timezone
import importlib.util
import http.client
import io
import json
from pathlib import Path
import socket
import time
import pytest
P=Path(__file__).resolve().parents[2]/'scripts/qualify_nwm_versioned_reach_metadata.py'
s=importlib.util.spec_from_file_location('nwm_metadata',P);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda*a,**k:pytest.fail('Unexpected actual network'))

class Sock:
    def __init__(self,wire):self.wire=wire
    def makefile(self,mode,buffering=0):
        assert buffering==0
        return io.BytesIO(self.wire)
    def settimeout(self,value):assert 0<value<=30

class Connection:
    wire=b'';calls=[]
    def __init__(self,*a,**k):pass
    def request(self,*a,**k):self.calls.append((a,k))
    def getresponse(self):
        response=self.response_class(Sock(self.wire));response.begin();return response
    def close(self):pass

def budget():
    events=[]
    b=dict(tasks=m.tasks(),urls=set(),attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0,
           deadline=time.monotonic()+30,event=lambda kind,**kw:events.append(dict(event=kind,**kw)))
    return b,events

def run(wire,task=None):
    task=task or m.tasks()[0];b,e=budget();Connection.wire=wire;Connection.calls=[]
    value=m.request_once(task,b,Connection)
    return value,b,e


def test_exact_metadata_plan_has_no_archive_or_array_request():
    p=m.make_plan();assert len(p['tasks'])==4 and p['limits']==m.LIMITS
    assert [r['origin']for r in p['applicability_pilots']]==['2021-01-23','2021-04-08','2021-04-23','2022-12-25']
    assert sum(t['body_cap']for t in p['tasks'])==160*1024<=m.LIMITS['body_bytes']
    assert all(not x['url'].endswith(('.nc','.tar.gz'))for x in p['tasks'])
    assert all(v is False or v==0 for v in [p['source_adopted'],p['model_fits_started'],p['archive_downloaded']])


def test_qualified_wire_copy_has_private_caps_without_changing_original():
    task=m.tasks()[1];Wire=m.private_wire(task)
    b,_=budget();r=Wire(io.BytesIO(b'x'*(task['body_cap']+1)),b);r.header=False
    assert len(r.read())==16384
    with pytest.raises(ValueError):r.read(1)
    original=m.load(m.WIRE,'_test_original_qualified_wire')
    assert original.LIMITS['response_body_wire_bytes']==1024**2


def test_content_length_capture_raw_headers_and_framing_costs():
    wire=b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 4\r\nETag: abc\r\n\r\ndata'
    value,b,e=run(wire)
    assert value['capture_status']=='METADATA_BODY_CAPTURED'
    assert b['last_capture']['body']==b'data' and b['body']==4
    assert b['last_capture']['header']==wire[:-4]
    assert b['uncertain_body']==b['uncertain_header']==0
    assert e[0]['event']=='request' and e[-1]['event']=='request_settled'
    assert Connection.calls[0][1]['headers']['Accept-Encoding']=='identity'


def test_chunked_body_counts_native_framing_not_just_payload():
    wire=b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nTransfer-Encoding: chunked\r\n\r\n4\r\ndata\r\n0\r\n\r\n'
    _,b,_=run(wire)
    assert b['body']==14 and b['last_capture']['body']==b'data'


@pytest.mark.parametrize('status,extra',[(404,b''),(503,b'Retry-After: 30\r\n'),(302,b'Location: https://example.org/\r\n')])
def test_http_service_hold_is_recorded_no_redirect_or_retry(status,extra):
    v,b,e=run(b'HTTP/1.1 '+str(status).encode()+b' Service\r\n'+extra+b'Content-Length: 10000000\r\n\r\n')
    assert v['capture_status']=='HOLD_HTTP_STATUS_OR_SERVICE_HEADER'
    assert b['attempts']==len(Connection.calls)==1
    assert b['body']==b['uncertain_body']==65536
    assert e[-1]['complete']is False


@pytest.mark.parametrize('headers,body',[
    (b'Content-Type: text/html\r\nContent-Length: 70000\r\n',b''),
    (b'Content-Type: text/html\r\nContent-Length: 4\r\nContent-Length: 6\r\n',b'data'),
    (b'Content-Type: text/html\r\nTransfer-Encoding: chunked\r\nContent-Length: 4\r\n',b'data'),
    (b'Content-Type: text/html\r\nContent-Encoding: gzip\r\nContent-Length: 4\r\n',b'data'),
    (b'Content-Type: application/octet-stream\r\nContent-Length: 4\r\n',b'data'),
    (b'Content-Type: text/html\r\nContent-Length: 10\r\n',b'data')])
def test_unsafe_framing_container_and_truncation_stop_with_conservative_charge(headers,body):
    b,e=budget();Connection.calls=[];Connection.wire=b'HTTP/1.1 200 OK\r\n'+headers+b'\r\n'+body
    with pytest.raises((ValueError,http.client.IncompleteRead)):
        m.request_once(m.tasks()[0],b,Connection)
    assert len(Connection.calls)==1 and b['body']==65536
    assert e[-1]['event']=='request_settled'


def test_preheader_disconnect_charges_both_full_reservations():
    b,e=budget();Connection.wire=b''
    with pytest.raises(Exception):m.request_once(m.tasks()[0],b,Connection)
    assert b['body']==65536 and b['header']==16384 and b['uncertain_header']==16384
    assert e[-1]['complete']is False


def test_read_exception_does_not_double_charge_full_body():
    class Broken:
        def read(self,n):raise OSError('partial bytes unavailable')
    b,_=budget();Wire=m.private_wire(m.tasks()[0]);r=Wire(Broken(),b);r.header=False
    with pytest.raises(OSError):r.read(8)
    assert b['body']==b['uncertain_body']==65536


@pytest.mark.parametrize('change',['url','retry','deadline','body','header','attempts'])
def test_preflight_refuses_changed_request_or_exhausted_budget_before_socket(change):
    b,_=budget();task=copy.deepcopy(m.tasks()[0])
    if change=='url':task['url']='https://www.nohrsc.noaa.gov/other.nc'
    elif change=='retry':b['urls'].add(task['url'])
    elif change=='deadline':b['deadline']=0
    elif change=='body':b['body']=m.LIMITS['body_bytes']
    elif change=='header':b['header']=m.LIMITS['header_bytes']
    elif change=='attempts':b['attempts']=4
    with pytest.raises(ValueError):m.request_once(task,b)


def test_catalogue_links_are_recorded_not_followed_and_never_certified():
    raw=b'<html><a href="NWM_parameter_files_v2.1.tar.gz">v2.1</a><a href="https://evil.example/x.nc">x</a><a href="old/">old</a></html>'
    r=m.analyze(m.tasks()[0],raw)
    assert len(r['candidate_locations'])==2
    assert all(not x['requested'] and x['production_applicability']=='UNKNOWN'for x in r['candidate_locations'])
    assert r['native_dimensions_or_chunk_layout']=='NOT_INSPECTED'


def test_readme_does_not_bind_unsuffixed_tar_to_historical_production_edition():
    r=m.analyze(m.tasks()[1],b'Applies to NWM v2.0, starting 2019-06-19. RouteLink_NHDPLUS.nc.gz USGS file contents may differ between versions')
    assert r['RouteLink_gauge_mapping_advertised'] and r['readme_warns_version_contents_differ']
    assert r['production_applicability']=='UNKNOWN'


def test_alpha_update_is_not_promoted_to_production():
    r=m.analyze(m.tasks()[2],b'{"version":"NWM v2.1 alpha"}')
    assert r['development_marker_present'] and r['exact_numerical_edition']=='UNKNOWN'
    assert r['update_metadata_is_current_not_historical_release_evidence']


@pytest.mark.parametrize('raw',[b'\x1f\x8bdata',b'CDFdata',b'\x89HDFdata',b'PK\x03\x04data'])
def test_native_containers_are_forbidden_in_metadata_interpretation(raw):
    with pytest.raises(ValueError):m.analyze(m.tasks()[0],raw)


def test_ledger_carries_interrupted_request_at_full_reserved_exposure(tmp_path):
    task=m.tasks()[0];path=tmp_path/'ledger.jsonl'
    path.write_text(json.dumps(dict(event='request',request_id=1,method='GET',url=task['url'],body_reservation=65536,header_reservation=16384))+'\n')
    r=m.reconcile_ledger(path)
    assert r['unsettled_request_conservatively_charged']and r['body']==65536 and r['header']==16384


def test_ledger_replay_rejects_duplicate_url_and_false_costs(tmp_path):
    task=m.tasks()[0];start=dict(event='request',request_id=1,method='GET',url=task['url'],body_reservation=65536,header_reservation=16384)
    done=dict(event='request_settled',request_id=1,url=task['url'],body_charged=4,header_charged=30,cumulative_body=4,cumulative_header=30)
    path=tmp_path/'ledger';path.write_text('\n'.join(map(json.dumps,[start,done,start]))+'\n')
    with pytest.raises(ValueError):m.reconcile_ledger(path)
    done['cumulative_body']=5;path.write_text('\n'.join(map(json.dumps,[start,done]))+'\n')
    with pytest.raises(ValueError):m.reconcile_ledger(path)


def fixture_authority(tmp_path,monkeypatch):
    stage=tmp_path/'stage';stage.mkdir();out=stage/'nwm_r01'
    monkeypatch.setattr(m,'STAGE',stage);monkeypatch.setattr(m,'OUTPUT',out)
    scope={'initial_packet_retention_bytes':{'nwm':m.LIMITS['retained_bytes']},'terminal_reservation_bytes':m.TERMINAL_RESERVATION,'full_data_fitting_authorized':False}
    m.save(stage/'scope.r01.json',scope)
    plan=stage/'plan.json';m.save(plan,m.make_plan())
    auth=stage/'auth.json';m.save(auth,dict(kind='nwm_versioned_metadata_discovery_authorization_v1',root_review_approved=True,network_token='fixture-no-network',plan=m.identity(plan),sources=m.sources(),limits=m.LIMITS,output=str(out),external_timeout_seconds=180,external_cleanup_seconds=15,expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()))
    return plan,auth,out


def wire_transport(task,b):
    raw={'html':b'<html><a href="old/">old</a></html>','text':b'NWM RouteLink_NHDPLUS.nc.gz USGS','json':b'{"version":"2.1"}'}[task['expected_format']]
    media={'html':b'text/html','text':b'text/plain','json':b'application/json'}[task['expected_format']]
    Connection.wire=b'HTTP/1.1 200 OK\r\nContent-Type: '+media+b'\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
    return m.request_once(task,b,Connection)


def test_full_fake_packet_is_guarded_bound_exclusive_and_remains_held(tmp_path,monkeypatch):
    plan,auth,out=fixture_authority(tmp_path,monkeypatch);guards=[]
    r=m.execute(plan,auth,lambda incoming:guards.append(incoming),wire_transport)
    assert r['costs']['attempts']==4 and len(r['requests'])==4
    assert r['source_adopted']is False and r['model_fits_started']==0
    assert r['native_container_dimensions_indices_chunks']=='UNKNOWN_NOT_RETRIEVED'
    assert len(guards)>=5 and all(x<=m.LIMITS['retained_bytes']for x in guards)
    assert m.retained(out)<=m.LIMITS['retained_bytes']
    with pytest.raises(ValueError,match='restart'):m.execute(plan,auth,lambda **k:None,wire_transport)


def test_guard_failure_stops_without_http_and_keeps_receipt(tmp_path,monkeypatch):
    plan,auth,out=fixture_authority(tmp_path,monkeypatch)
    def deny(incoming):raise ValueError('Shared resource boundary')
    with pytest.raises(ValueError,match='resource'):m.execute(plan,auth,deny,lambda*a:pytest.fail('HTTPbeforeguard'))
    assert not(out/'network.used.json').exists()


@pytest.mark.parametrize('change',['token','expiry','limits','source','supervision'])
def test_authorization_refusal_precedes_any_socket(tmp_path,monkeypatch,change):
    plan,auth,_=fixture_authority(tmp_path,monkeypatch);a=m.read(auth)
    if change=='token':a['network_token']=''
    elif change=='expiry':a['expires_utc']='2000-01-01T00:00:00Z'
    elif change=='limits':a['limits']=dict(m.LIMITS,requests=5)
    elif change=='source':a['sources']=[]
    else:a['external_timeout_seconds']=999
    auth.write_bytes(m.encoded(a))
    with pytest.raises(ValueError):m.execute(plan,auth,lambda **k:None,lambda*a:pytest.fail('InvalidHTTP'))


def test_oversize_preparse_header_is_bounded_and_fully_settled():
    b,e=budget();Connection.wire=b'HTTP/1.1 200 OK\r\nX-Long: '+b'a'*20000+b'\r\n\r\n'
    with pytest.raises(ValueError):m.request_once(m.tasks()[0],b,Connection)
    assert b['header']==16384 and b['body']==65536
    assert e[-1]['event']=='request_settled'


def test_actual_resource_guard_uses_inherited_auditor_for_large_bound_manifest(tmp_path,monkeypatch):
    import hashlib
    from types import SimpleNamespace
    common=tmp_path/'common';common.mkdir()
    monkeypatch.setattr(m,'COMMON',common)
    auditor=common/'frozen_auditor.py';auditor.write_text('# fixture audit source\n')
    monkeypatch.setattr(m,'AUDITOR',auditor);monkeypatch.setattr(m,'AUDITOR_SHA',m.identity(auditor)['sha256'])
    manifest=common/'large_manifest.json';manifest.write_text(json.dumps({'padding':'x'*(2*1024**2)}))
    def large_ref(path):
        raw=path.read_bytes();return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    consumer=common/'consumer.json';consumer.write_text('{}')
    parent=common/'terminal_audit_authorization.r01.json'
    parent.write_text(json.dumps({'manifest':large_ref(manifest),'consumer_authorization':large_ref(consumer)}))
    seen=[]
    def auditor_check(ref):
        seen.append(ref['path']);assert large_ref(Path(ref['path']))==ref;return Path(ref['path'])
    def resource(profile,manifest,consumer,*,incoming):
        assert len(manifest['padding'])>1024**2
        assert incoming==m.TERMINAL_RESERVATION+123
        assert profile['maximum_output_bytes']==384*1024
        return {'qualified':True}
    fake=SimpleNamespace(checked=auditor_check,read=m.read,resource_report=resource)
    monkeypatch.setattr(m,'load',lambda *args:fake)
    result=m.resource_guard({'resources':{'auditor':m.identity(auditor),'terminal_authorization':m.identity(parent)}},incoming=123)
    assert result=={'qualified':True}and str(manifest)in seen
    with pytest.raises(ValueError):m.identity(manifest)  # New metadata cap stays intact.
