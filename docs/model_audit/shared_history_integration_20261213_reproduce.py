#!/usr/bin/env python3
"""Independent readback of shared catalogs, exact schedules and no-fit reports.

Imports no new producer, acquisition adapter or model code. Named inputs only;
no network, credentials, subprocess, native-message decoding or file writes.
"""
import base64
import csv
from datetime import date,datetime,timedelta,timezone
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time
import xml.etree.ElementTree as ET

resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,)*2)
resource.setrlimit(resource.RLIMIT_CPU,(120,150))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,)*2)
resource.setrlimit(resource.RLIMIT_NOFILE,(128,)*2)
sys.dont_write_bytecode=True
def guard(event,args):
    if event.startswith(('socket.','subprocess.','os.system','os.exec','os.posix_spawn')):raise RuntimeError('READ_ONLY_INTEGRATION_REFUSED')
    if event=='open':
        if isinstance(args[0],(str,bytes)) and '.netrc' in os.fsdecode(args[0]):raise RuntimeError('PRIVATE_READ_REFUSED')
        if isinstance(args[1],str) and any(x in args[1] for x in 'wax+'):raise RuntimeError('WRITE_REFUSED')
        if isinstance(args[2],int) and args[2]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):raise RuntimeError('WRITE_REFUSED')
sys.addaudithook(guard)
START=time.monotonic();ROOT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/shared_history_integration_20261213_r01')
READ=0;REFS={}
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()
def raw(path,ref=None):
    global READ
    p=Path(path).absolute();s=p.lstat()
    assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=16*1024**2
    assert READ+s.st_size<=512*1024**2
    b=p.read_bytes();READ+=len(b);z=p.stat()
    attrs=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    assert attrs(s)==attrs(z) and len(b)==s.st_size
    actual=dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
    assert ref is None or ref==actual
    assert str(p) not in REFS or REFS[str(p)]==actual
    REFS[str(p)]=actual;return b,actual
def document(path,ref=None):
    b,r=raw(path,ref)
    def pairs(items):
        v={}
        for k,x in items:assert k not in v;v[k]=x
        return v
    def finite(x):
        n=float(x);assert math.isfinite(n);return n
    return json.loads(b,object_pairs_hook=pairs,parse_float=finite,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Nonfinite JSON'))),r
def checked(ref):return document(ref['path'],ref)[0]
def days(a,b):return [(date.fromisoformat(a)+timedelta(days=k)).isoformat() for k in range((date.fromisoformat(b)-date.fromisoformat(a)).days)]

catalog,catalog_ref=document(ROOT/'gefs.catalog.final.json')
assert catalog['unique_daily_records']==len(catalog['records'])==2199
assert len(catalog['origins'])==len(catalog['views'])==51 and catalog['history_dates']==821
assert catalog['unique_native_fields']==35184 and catalog['overlapping_daily_records']==50
for key in ('source_adopted','input_release_promoted','historical_publication_proven','fitting_authorized','article_changed'):assert catalog[key] is False
for ref in catalog['input_references']:raw(ref['path'],ref)
raw(catalog['producer_source']['path'],catalog['producer_source'])
fields={};keys=set();overlap=0
for x in catalog['records']:
    c=x['core'];key=(c['weather_issue_date'],c['target_date']);assert key not in keys;keys.add(key)
    assert c['record_id']==digest(list(key))
    assert c['day_start_lead_hours']==24*(date.fromisoformat(key[1])-date.fromisoformat(key[0])).days>=48
    for name in ('ppt_mm','soil_m3_m3','log1p_ppt_mm','log1p_soil_m3_m3','ppt_numerical_bound_mm','soil_numerical_bound_m3_m3'):
        assert type(c[name]) in (int,float) and math.isfinite(c[name]) and c[name]>=0
    assert c['soil_m3_m3']<=1 and c['log1p_ppt_mm']==math.log1p(c['ppt_mm'])
    assert c['log1p_soil_m3_m3']==math.log1p(c['soil_m3_m3'])
    assert len(x['source_fields'])==len({f['field_id'] for f in x['source_fields']})==16
    assert c['source_fields_sha256']==digest(sorted(x['source_fields'],key=lambda z:z['field_id']))
    for ref in x['source_fields']:
        k=ref['field_id'];assert k not in fields or fields[k]==ref;fields[k]=ref
    if len(x['lineage'])==2:
        assert {z['role'] for z in x['lineage']}=={'history','forecast'};overlap+=1
assert len(fields)==35184 and overlap==50
for origin,v in catalog['views'].items():
    h=[catalog['records'][i]['core'] for i in v['history_rows']]
    f=[catalog['records'][i]['core'] for i in v['forecast_rows']]
    assert [x['target_date'] for x in h]==days('2020-09-26',(date.fromisoformat(origin)+timedelta(days=1)).isoformat())
    assert [x['target_date'] for x in f]==[(date.fromisoformat(origin)+timedelta(days=k)).isoformat() for k in range(1,29)]
    assert all(x['weather_issue_date']==(date.fromisoformat(origin)-timedelta(days=1)).isoformat() for x in f)
    assert all(x['weather_issue_date']==(date.fromisoformat(x['target_date'])-timedelta(days=2)).isoformat() for x in h)
    assert v['gauge_training_last_target']==(date.fromisoformat(origin)-timedelta(days=1)).isoformat()
exports,exports_ref=document(ROOT/'exports_final/receipt.json')
assert exports['catalog']==catalog_ref and exports['source_adopted'] is False
for ref in list(exports['outputs'].values())+exports['producer_sources']+[exports['producer']]:raw(ref['path'],ref)
index=checked(exports['outputs']['gefs.origin_index.json'])
assert index['views']==catalog['views'] and index['row_index_base']==0 and index['catalog']==catalog_ref
table=list(csv.DictReader(io.StringIO(raw(exports['outputs']['gefs.daily.csv']['path'])[0].decode())))
assert len(table)==2199
for i,(r,x) in enumerate(zip(table,catalog['records'])):
    assert int(r.pop('record_index'))==i and set(r)==set(x['core'])
    for k,v in x['core'].items():
        assert (float(r[k])==v if type(v) in (int,float) else r[k]==v)

schedule=checked(exports['outputs']['history.batch_schedule.json']);prep=checked(schedule['preparation'])
assert schedule['creates_live_authority'] is False and schedule['expires_utc'] is None
assert prep['acquisition_authorized'] is False and prep['training_use_permitted'] is False
assert len(schedule['batches']['nldas'])==166 and len(schedule['batches']['gauge'])==168
proposal=checked(prep['nldas']['proposal'])
for name,units,expected in [('nldas',list(range(1,332)),proposal['conditional_residual']['requests']),
                           ('gauge',list(range(335)),prep['gauge']['requests'])]:
    batches=schedule['batches'][name]
    assert [i for b in batches for i in b['selection']]==units
    assert [r for b in batches for r in b['requests']]==expected
    for b in batches:
        assert 1<=len(b['selection'])<=2 and b['request_count']==len(b['requests'])
        assert b['preparation_sha256']==digest(prep) and b['requests_sha256']==digest(b['requests'])
        assert b['automatic_retries']==0 and b['automatic_pagination'] is False
        assert b['source_adopted'] is False and b['fitting_authorized'] is False

models,model_ref=document(ROOT/'model-checks.r02.json');old_catalog=checked(models['catalog'])
assert all(old_catalog[k]==catalog[k] for k in ('records','views','origins'))
assert models['status']=='PASS' and models['origins_passed']==51
assert models['input_mappings']==models['matrix_constructor_checks']==459
assert models['rng_unchanged'] is True and models['scientific_origins_accepted']==models['model_fits_started']==0
for origin,v in models['results'].items():
    assert origin in catalog['views'] and v['historical_states']==48 and v['input_mappings']==9
    assert v['matrix_constructor_checks']==9 and v['real_weather'] is True
    assert v['synthetic_gauge_and_products'] is True and v['real_origin_accepted'] is False
    assert v['direct_state_dims']==[2]*9
    # Existing route order: N/AL/exAL within U-T1, M-T0, M-T1.
    assert v['transfer_future_active']==[True]*3+[False]*3+[True]*3
for ref in models['constructor_sources']:raw(ref['path'],ref)
owned,owned_ref=document(ROOT/'owned-nldas.qualified.json')
assert owned['status']=='PASS' and owned['positive']['cleanup_proven'] is True
assert owned['positive']['child']['exit_code']==0 and owned['child_summary']['fictional_HTTP_attempts']==6
assert owned['independent_parent_replay']['status']=='PASS' and owned['independent_parent_replay']['attempts']==6
assert owned['held_source_canary']['spawned'] is False and owned['held_source_canary']['request_identity'] is None
assert owned['real_network_requests']==0 and owned['real_credentials_read'] is False
for ref in owned['sources']:raw(ref['path'],ref)
for artifact in owned['artifacts']:
    b=base64.b64decode(artifact['raw_base64'],validate=True)
    assert len(b)==artifact['bytes'] and hashlib.sha256(b).hexdigest()==artifact['sha256']
    assert all(s not in b for s in (b'FICTITIOUS_MONTHLY_PASSWORD',b'Basic ',b'Bearer '))
    if artifact['relative_path'].endswith('.gz'):
        decoded=gzip.GzipFile(fileobj=io.BytesIO(b)).read(65537);assert len(decoded)<=65536
tests_raw,tests_ref=raw(ROOT/'integration-tests.final.xml');tests=ET.fromstring(tests_raw)
assert sum(int(s.attrib.get('tests',0)) for s in tests)==45
assert all(int(s.attrib.get('failures',0))==int(s.attrib.get('errors',0))==0 for s in tests)
result=dict(kind='shared_history_integration_independent_qualification_v1',status='PASS_PREPARATION_QUALIFICATION',
    catalog=catalog_ref,exports=exports_ref,model_checks=model_ref,owned_offline_checks=owned_ref,python_checks=tests_ref,
    reader=raw(Path(__file__).resolve())[1],days_in_recent_history=821,forecast_origin_target_pairs=1428,
    shared_daily_records=2199,exact_daily_overlaps=50,unique_native_fields_referenced=35184,
    native_messages_freshly_redecoded_here=0,prior_native_acceptance_reused=True,
    nldas_residual_requests=993,nldas_candidate_batches=166,gauge_residual_requests=335,gauge_candidate_batches=168,
    new_python_tests=45,mixed_fixture_input_mappings=459,mixed_fixture_matrix_checks=459,
    shared_model_input_data_identity=digest({k:catalog[k] for k in ('records','views','origins')}),
    scientific_origins_accepted=0,source_adopted=False,model_fits_started=0,fitting_authorized=False,
    network_requests=0,credentials_read=False,native_objects_copied=0,
    distinct_bound_files_checked=len(REFS),metadata_bytes_read=READ,
    finished_utc=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.monotonic()-START)
sys.stdout.buffer.write(canonical(result))
