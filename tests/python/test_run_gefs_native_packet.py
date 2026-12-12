import hashlib
import io
import json
from pathlib import Path
import sys
import time
from copy import deepcopy

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import run_gefs_native_packet as n


def row():
    key = 'gefs.20200924/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f054'
    url = 'https://noaa-gefs-pds.s3.amazonaws.com/'+key
    return dict(field_id='a'*64, url=url,
        parent=dict(size=10000, etag='"'+'b'*32+'"', last_modified='Thu, 24 Sep 2020 08:30:00 GMT'),
        task=dict(role='provider_mean', lead_hours=54, weather_issue_date='2020-09-24',
                  cycle_hour_utc=0, source_key=key, url=url),
        range=dict(start=100, end=119, short_name='APCP'), cache=None)


def headers(item=None):
    x = item or row()
    return {'Content-Length': '20', 'Content-Range': 'bytes 100-119/10000',
            'ETag': x['parent']['etag'], 'Last-Modified': x['parent']['last_modified']}


@pytest.mark.parametrize('change', [
    lambda r:r.update(url='https://example.com/a'),
    lambda r:r['task'].update(role='member'),
    lambda r:r['task'].update(lead_hours=True),
    lambda r:r['task'].update(cycle_hour_utc=12),
    lambda r:r['range'].update(start=True),
    lambda r:r['range'].update(end=10000),
    lambda r:r['range'].update(short_name='TMP'),
    lambda r:r['parent'].update(size=True),
])
def test_refuses_unlisted_task_or_range(change):
    x = row(); change(x)
    with pytest.raises(ValueError): n.validate_field(x)


def test_exact_response_and_equivalent_timestamp():
    x = row(); h = headers()
    assert n.validate_response(x,206,h) == 20
    x['parent']['last_modified'] = '2020-09-24T08:30:00+00:00'
    assert n.validate_response(x,206,{k.lower():v for k,v in h.items()}) == 20


@pytest.mark.parametrize('key,value', [('Content-Length','21'), ('Content-Range','bytes 100-119/9999'),
    ('ETag','"different"'), ('Last-Modified','Thu, 24 Sep 2020 09:30:00 GMT'), ('Content-Encoding','gzip'),
    ('Transfer-Encoding','chunked')])
def test_bad_response_refused(key,value):
    h = headers(); h[key] = value
    with pytest.raises(ValueError): n.validate_response(row(),206,h)


@pytest.mark.parametrize('status',[200,301,403,412,416,500,503])
def test_wrong_status_refused(status):
    with pytest.raises(ValueError): n.validate_response(row(),status,headers())


def ledger(tmp_path, **caps):
    return n.Ledger(tmp_path/'ledger.jsonl',
        dict(requests=1, body_bytes=20, header_bytes=n.HEADER_UNKNOWN, **caps), ['a'*64])


def test_intent_durable_before_io_and_no_repeats(tmp_path):
    l = ledger(tmp_path)
    assert l.begin(row()) == 20
    values = [json.loads(x) for x in l.path.read_text().splitlines()]
    assert values[0]['event'] == 'request' and values[0]['reserved_body_bytes'] == 20
    with pytest.raises(ValueError,match='repeated'): l.begin(row())
    assert l.summary()['unsettled_requests'] == 1
    l.close()
    with pytest.raises(ValueError,match='spent'): ledger(tmp_path)


@pytest.mark.parametrize('key,value',[('requests',0),('body_bytes',19),('header_bytes',n.HEADER_UNKNOWN-1)])
def test_budget_refusal_before_request(tmp_path,key,value):
    caps = dict(requests=1,body_bytes=20,header_bytes=n.HEADER_UNKNOWN); caps[key]=value
    l = n.Ledger(tmp_path/'ledger.jsonl',caps,['a'*64])
    with pytest.raises(ValueError,match='budget'): l.begin(row())
    assert l.path.read_bytes() == b''
    l.close()


class Response:
    def __init__(self,raw=b'x'*20,status=206):
        self.url=row()['url']; self.headers=headers(); self.status_code=status
        self.raw=Raw(self); self.data=io.BytesIO(raw); self.closed=False
    def read(self,length,decode_content=False): return self.data.read(length)
    def close(self): self.closed=True


class Raw:
    def __init__(self,response):self.response=response;self.headers=self
    def getlist(self,name):return [self.response.headers[name]] if name in self.response.headers else []
    def read(self,length,decode_content=False):return self.response.read(length,decode_content)


class Session:
    def __init__(self,response): self.response=response;self.calls=[];self.cookies={}
    def get(self,url,**kwargs): self.calls.append((url,kwargs));return self.response


def test_fetch_exact_if_match_and_native_range(tmp_path):
    l=ledger(tmp_path); response=Response(); session=Session(response); calls=[]
    raw, evidence=n.fetch(row(),l,session,lambda **k:calls.append(k),time.monotonic()+60)
    assert raw==b'x'*20 and response.closed
    request=session.calls[0][1]
    assert request['headers']['If-Match']==row()['parent']['etag']
    assert request['headers']['Range']=='bytes=100-119' and request['allow_redirects'] is False
    assert l.summary()['completed']==1 and l.summary()['body_reserved_or_consumed_bytes']==20
    assert calls==[dict(incoming=20,full=False)]
    l.close()


def test_no_body_access_on_bad_headers(tmp_path):
    l=ledger(tmp_path); response=Response();response.headers['ETag']='bad'
    with pytest.raises(ValueError):n.fetch(row(),l,Session(response),lambda **k:None,time.monotonic()+60)
    assert response.data.tell()==0 and response.closed and l.summary()['unsettled_requests']==1
    l.close()


def test_partial_body_is_preserved_as_full_conservative_charge(tmp_path):
    l=ledger(tmp_path);response=Response(raw=b'abc')
    with pytest.raises(ValueError,match='Truncated'):
        n.fetch(row(),l,Session(response),lambda **k:None,time.monotonic()+60)
    assert l.summary()['body_reserved_or_consumed_bytes']==20
    assert l.summary()['completed']==0 and response.closed
    l.close()


def test_source_identity_rejects_mutation_and_symlink(tmp_path):
    p=tmp_path/'source.py';p.write_text('old');ref=n.identity(p)
    p.write_text('new')
    with pytest.raises(ValueError):n.checked(ref)
    q=tmp_path/'alias';q.symlink_to(p)
    with pytest.raises(ValueError):n.identity(q)


def test_json_duplicate_and_nonfinite_refused(tmp_path):
    p=tmp_path/'x.json'
    for value in ['{"x":1,"x":2}','{"x":NaN}']:
        p.write_text(value)
        with pytest.raises(ValueError):n.read(p)


def test_independent_arithmetic_detects_scalar_error():
    records=[]
    for variable in ('APCP','SOILW'):
        for role,value in [('control',.31),('provider_perturbed_mean',.62)]:
            records.extend(dict(target_date='2020-09-26',variable=variable,role=role,value=value)
                           for _ in range(4))
    from fractions import Fraction
    p=float((120*Fraction(.62)+4*Fraction(.31))/31)
    s=float((120*Fraction(.62)+4*Fraction(.31))/124)
    days=[dict(target_date='2020-09-26',ppt_mm=p,soil_m3_m3=s)]
    assert n.independent_daily(records,days)['status']=='PASS'
    days[0]['ppt_mm'] += .01
    with pytest.raises(ValueError,match='arithmetic'):n.independent_daily(records,days)


def authority_files(tmp_path, monkeypatch, stage='pilot', expires='2099-01-01T00:00:00+00:00'):
    """Local authority-domain fixture; the separately tested selector is an oracle.

    Repeated dummy field geometry deliberately isolates authorization, rather
    than purporting to qualify a second meteorological metadata experiment.
    """
    import qualify_gefs_native_daily as decoder
    fields = []
    for index in range(1920):
        item = deepcopy(row()); item['field_id'] = hashlib.sha256(str(index).encode()).hexdigest()
        fields.append(item)
    pilot_ids = [item['field_id'] for item in fields[:64]]
    monkeypatch.setattr(decoder, 'select_pilot', lambda _: list(pilot_ids))
    manifest_path = tmp_path/'manifest.json'
    manifest_path.write_text(json.dumps(dict(status='PASS_OFFLINE_NATIVE_PARTITION',
        cache_reuse_qualified=True,
        native_ancestry_exact_scope=dict(missing_fields_with_ancestral_attempts=0), fields=fields)))
    profile_path = tmp_path/'profile.json'; profile_path.write_text('{}')
    source_path = tmp_path/'support.py'; source_path.write_text('# frozen fixture\n')
    value = dict(kind='gefs_finite_native_authority_v1', root_review_approved=True,
        root=str(tmp_path), stage=stage, expires_utc=expires, sources=[n.identity(n.__file__),n.identity(source_path)],
        manifest=n.identity(manifest_path), resource_profile=n.identity(profile_path),
        field_ids=list(pilot_ids) if stage=='pilot' else [item['field_id'] for item in fields[64:]], **n.FLAGS)
    if stage=='remaining':
        acceptance_path = tmp_path/'pilot.acceptance.json'
        acceptance_path.write_text(json.dumps(dict(status='PASS_TECHNICAL_NATIVE_PILOT',
            manifest=value['manifest'], field_ids=pilot_ids)))
        value['pilot_acceptance'] = n.identity(acceptance_path)
    path = tmp_path/(stage+'.authority.json'); path.write_text(json.dumps(value))
    return path, value


@pytest.mark.parametrize('stage,count', [('pilot',64),('remaining',1856)])
def test_exact_fixed_pilot_and_complete_complement_authority(tmp_path,monkeypatch,stage,count):
    path,_=authority_files(tmp_path,monkeypatch,stage)
    authority, fields, profile=n.authority(path)
    assert len(fields)==count and authority['stage']==stage and profile=={}


@pytest.mark.parametrize('stage,mutation', [('pilot','missing'),('pilot','reordered'),
    ('pilot','extra'),('remaining','missing'),('remaining','pilot_overlap')])
def test_authority_refuses_incomplete_reordered_pilot_or_wrong_complement(tmp_path,monkeypatch,stage,mutation):
    path,value=authority_files(tmp_path,monkeypatch,stage)
    if mutation=='missing':value['field_ids'].pop()
    elif mutation=='reordered':value['field_ids'].reverse()
    elif mutation=='extra':value['field_ids'].append(hashlib.sha256(b'64').hexdigest())
    else:value['field_ids'][0]=hashlib.sha256(b'0').hexdigest()
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):n.authority(path)


@pytest.mark.parametrize('flag',list(n.FLAGS))
def test_authority_cannot_change_no_adoption_no_fit_or_preservation_flags(tmp_path,monkeypatch,flag):
    path,value=authority_files(tmp_path,monkeypatch)
    value[flag]=1 if flag=='model_fits_started' else not n.FLAGS[flag]
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):n.authority(path)


def test_expired_authority_is_offline_auditable_but_cannot_launch(tmp_path,monkeypatch):
    path,_=authority_files(tmp_path,monkeypatch,expires='2000-01-01T00:00:00+00:00')
    with pytest.raises(ValueError,match='expired'):n.authority(path)
    value,fields,_=n.authority(path,check_clock=False)
    assert len(fields)==64 and value['stage']=='pilot'
    # Removing only the admission clock never removes source preservation.
    (tmp_path/'support.py').write_text('# changed\n')
    with pytest.raises(ValueError,match='changed'):n.authority(path,check_clock=False)


@pytest.mark.parametrize('mutation',['cache_unqualified','old_attempt','duplicate_id','unapproved','wrong_manifest'])
def test_authority_requires_independent_qualified_manifest_and_matching_pilot(tmp_path,monkeypatch,mutation):
    path,value=authority_files(tmp_path,monkeypatch,stage='remaining')
    if mutation=='unapproved':value['root_review_approved']=False
    elif mutation=='wrong_manifest':
        prior=json.loads((tmp_path/'pilot.acceptance.json').read_text()); prior['manifest']['sha256']='0'*64
        (tmp_path/'pilot.acceptance.json').write_text(json.dumps(prior))
        value['pilot_acceptance']=n.identity(tmp_path/'pilot.acceptance.json')
    else:
        manifest=json.loads((tmp_path/'manifest.json').read_text())
        if mutation=='cache_unqualified':manifest['cache_reuse_qualified']=False
        elif mutation=='old_attempt':manifest['native_ancestry_exact_scope']['missing_fields_with_ancestral_attempts']=1
        else:manifest['fields'][-1]['field_id']=manifest['fields'][0]['field_id']
        (tmp_path/'manifest.json').write_text(json.dumps(manifest));value['manifest']=n.identity(tmp_path/'manifest.json')
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):n.authority(path)


def current_environment():
    import requests
    eccodes=pytest.importorskip('eccodes')
    return dict(python=sys.version, eccodes_python=eccodes.__version__,
                eccodes_api=eccodes.codes_get_api_version(), requests=requests.__version__)


@pytest.mark.parametrize('changed',['python','eccodes_python','eccodes_api','requests'])
def test_worker_refuses_decoder_environment_change_before_any_stage_io(tmp_path,monkeypatch,changed):
    environment=current_environment();environment[changed]='different'
    value=dict(root=str(tmp_path),stage='pilot',environment=environment)
    monkeypatch.setattr(n,'authority',lambda _: (value,[],{}))
    with pytest.raises(ValueError,match='environment changed'):n.stage_worker('unused')
    assert list(tmp_path.iterdir())==[]


def test_worker_waits_for_launch_handshake_before_reading_it(tmp_path,monkeypatch):
    value=dict(root=str(tmp_path),stage='pilot',environment=current_environment())
    monkeypatch.setattr(n,'authority',lambda _: (value,[],{}))
    waited=[]
    def delayed_parent_write(duration):
        waited.append(duration)
        (tmp_path/'pilot.launch.json').write_text('{"worker":{"start_ticks":1}}')
    monkeypatch.setattr(n.time,'sleep',delayed_parent_write)
    # Stop immediately after the successful handshake, before alarms or I/O.
    monkeypatch.setattr(n,'process',lambda _:dict(start_ticks=2))
    with pytest.raises(ValueError):n.stage_worker('unused')
    assert waited==[.05]


def test_missing_launch_handshake_has_finite_timeout_and_no_network(tmp_path,monkeypatch):
    value=dict(root=str(tmp_path),stage='pilot',environment=current_environment())
    monkeypatch.setattr(n,'authority',lambda _: (value,[],{}))
    clock=iter([100.,111.])
    monkeypatch.setattr(n.time,'monotonic',lambda:next(clock))
    with pytest.raises(ValueError,match='handshake timeout'):n.stage_worker('unused')
    assert list(tmp_path.iterdir())==[]


@pytest.mark.parametrize('worker',[True,False])
def test_actual_child_can_raise_soft_limits_within_inherited_wrapper_hard_limits(worker):
    """A disposable child verifies the failure mode from the earlier campaign."""
    import subprocess
    code='''
import json,resource,sys
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,2*1024**3))
resource.setrlimit(resource.RLIMIT_CPU,(120,1860))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,32*1024**2))
sys.path.insert(0,sys.argv[1])
import run_gefs_native_packet as n
n.limits(sys.argv[2]=='worker')
print(json.dumps({name:resource.getrlimit(getattr(resource,name)) for name in
 ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_FSIZE','RLIMIT_NOFILE')}))
'''
    output=subprocess.run([sys.executable,'-B','-c',code,str(Path(n.__file__).parent),
                           'worker' if worker else 'watcher'],capture_output=True,text=True,timeout=10,check=True)
    limits=json.loads(output.stdout)
    assert limits['RLIMIT_AS']==([2*1024**3]*2 if worker else [512*1024**2]*2)
    assert limits['RLIMIT_CPU']==([1800,1860] if worker else [120,150])
    assert limits['RLIMIT_FSIZE']==([32*1024**2]*2 if worker else [1024**2]*2)
    assert limits['RLIMIT_NOFILE']==[128,128]
