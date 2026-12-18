#!/usr/bin/env python3
"""Bounded NLDAS precipitation carry-in candidate; no fitting or source adoption."""
import argparse
import base64
import csv
from datetime import date, timedelta
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import types
from urllib.parse import urlencode

import qualify_nldas_giovanni_pilot as frozen
from qualify_nldas_boundary_profiles import Boundary
from qualify_precalibration import checked, need, read, ref, write, timestamp

REPO = Path(__file__).resolve().parents[1]


def tasks():
    return [dict(frozen.tasks()[0]),dict(name='precipitation',method='GET',
        url=frozen.SERVICE+'?'+urlencode(dict(data='NLDAS_FORA0125_H_2_0_Rainf',
        location='[37.0625,-122.0625]',time='1992-12-29T01:00:00/1993-01-04T00:00:00')),
        max_body_bytes=65536,private_response=False)]


def decode(raw):
    # Reuse the established native metadata, UTC endpoint and physical-unit checks.
    profile = object.__new__(Boundary)
    profile.start=date(1992,12,29);profile.end=date(1993,1,3);profile.days=6
    clean=b'\n'.join(x for x in raw.splitlines() if x.strip())+b'\n'
    result = Boundary.compare(profile,clean,'precipitation')
    need(len(result['daily'])==6 and result['service_rows']==144,'CARRY_IN_CALENDAR')
    return result


def make_plan():
    source=read(REPO/'config/current_study_input_release.json')['release']
    release=read(checked(source)['path'])
    base=release['bindings']['base_numerical_release']
    weather=read(checked(base)['path'])['weather'];checked(weather)
    return dict(kind='bounded_three_day_precipitation_carry_in_v1',created_utc=timestamp(),
        source_release=source,base_release=base,weather=weather,tasks=tasks(),
        carry_in_dates=['1992-12-29','1992-12-30','1992-12-31'],
        overlap_dates=['1993-01-01','1993-01-02','1993-01-03'],
        code=[ref(Path(__file__)),ref(Path(frozen.__file__)),
              ref(REPO/'scripts/qualify_nldas_boundary_profiles.py')],
        max_requests=2,max_response_body_bytes=81920,max_retained_bytes=262144,
        execution_seconds=300,retries=0,disk_reserve_GiB=20,
        source_adopted=False,fitting_authorized=False,
        source_scope_note='Three pre-1993 feature-initialization days; original prefix policy unchanged. Candidate requires explicit inclusion in the next fitting approval.')


def run(output):
    p=read(output/'plan.json')
    for r in p['code']+[p['weather'],p['source_release'],p['base_release']]:checked(r)
    need(p['tasks']==tasks(),'CARRY_IN_REQUEST_SCOPE')
    need(shutil.disk_usage(output).free>=20*1024**3,'DISK_RESERVE')
    report=dict(kind=p['kind'],status='COLLECTING',started_utc=timestamp(),
        plan=ref(output/'plan.json'),source_adopted=False,fitting_authorized=False,
        model_fits_started=0,credentials_retained=False,authentication_body_retained=False)
    write(output/'status.json',report)
    user=password=token=encoded=None
    try:
        user,password=frozen.credential_pair()
        env=dict(vars(frozen));env['tasks']=tasks
        transport=types.FunctionType(frozen.request_once.__code__,env,
            frozen.request_once.__name__,frozen.request_once.__defaults__,frozen.request_once.__closure__)
        def event(kind,**fields):
            path=output/'requests.jsonl'
            need(not path.exists() or path.stat().st_size<65536,'REQUEST_LOG_LIMIT')
            with path.open('a') as f:f.write(json.dumps(dict(event=kind,**fields))+'\n')
        budget=dict(deadline=time.monotonic()+300,attempted=set(),event=event)
        encoded=base64.b64encode((user+':'+password).encode()).decode()
        status,_,raw=transport(tasks()[0],budget,'Basic '+encoded)
        need(status==200,'EARTHDATA_AUTHENTICATION')
        token=frozen.token_from(raw);del raw
        status,headers,raw=transport(tasks()[1],budget,'Bearer '+token)
        need(status==200,'PRECIPITATION_SOURCE_RESPONSE')
        raw=frozen.safe_public_body(raw,(user,password,token,encoded))
        (output/'native_precipitation.csv.gz').write_bytes(gzip.compress(raw,mtime=0))
        result=decode(raw)
        overlap={x['date']:float(x['physical_value']) for x in result['daily'][3:]}
        expected={}
        with Path(p['weather']['path']).open() as f:
            for row in csv.DictReader(f):
                if row['date'] in overlap:expected[row['date']]=float(row['ppt_mm'])
                if len(expected)==3:break
        need(set(expected)==set(overlap),'OVERLAP_CALENDAR')
        error=max(abs(expected[k]-overlap[k]) for k in expected)
        need(error<=1e-10,'EXISTING_PREFIX_OVERLAP_DISAGREES')
        target=output/'carry_in.csv'
        with target.open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['date','ppt_mm'],lineterminator='\n');w.writeheader()
            for row in result['daily'][:3]:
                w.writerow(dict(date=row['date'],ppt_mm=row['physical_value']))
        report.update(status='CARRY_IN_CANDIDATE_COMPLETE',finished_utc=timestamp(),
            native=ref(output/'native_precipitation.csv.gz'),daily=ref(target),metadata=result['metadata'],
            hourly_rows=144,overlap_maximum_absolute_error=error,carry_in_days=3,
            original_prefix_values_changed=False,edition_assumption='documented retrospective archive',
            historical_publication_proven=False,headers=headers)
        need(sum(x.stat().st_size for x in output.iterdir() if x.is_file())<262144,'RETENTION_LIMIT')
    except Exception as exc:
        report.update(status='CARRY_IN_PREPARATION_HOLD',error_category=type(exc).__name__)
    finally:
        user=password=token=encoded=None
        write(output/'status.json',report)
        write(output/'receipt.json',report,exclusive=True)


def launch(output):
    need(not output.exists(),'PRESERVE_CARRY_IN_ATTEMPT')
    p=make_plan();output.mkdir()
    write(output/'plan.json',p,exclusive=True)
    with (output/'controller.log').open('x') as log:
        child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'run',
            '--output',str(output)],cwd=REPO,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    write(output/'launch.json',dict(pid=child.pid,started_utc=timestamp()),exclusive=True)
    return dict(runtime=str(output),pid=child.pid,model_fits_started=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['launch','run','status'])
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve()
    result=launch(output) if args.action=='launch' else run(output) if args.action=='run' else read(output/'status.json')
    if result is not None:print(json.dumps(result,indent=2))
