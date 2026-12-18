#!/usr/bin/env python3
"""Interpret the retained carry-in response offline; never retry its requests."""
import argparse
import csv
import gzip
from pathlib import Path
from prepare_covariate_carry_in import decode
from qualify_precalibration import checked, need, read, ref, write, timestamp


def parse(raw):
    # Native service CSV includes a blank metadata/data separator. Preserve the
    # original body and omit only empty rows for the established strict decoder.
    return decode(b'\n'.join(x for x in raw.splitlines() if x.strip())+b'\n')


def finish(source,output):
    need(not output.exists(),'PRESERVE_CARRY_IN_CLOSEOUT')
    receipt=read(source/'receipt.json');plan=read(checked(receipt['plan'])['path'])
    for x in plan['code']+[plan['weather'],plan['source_release']]:checked(x)
    # Both original requests must have completed, with no hidden retry.
    events=[__import__('json').loads(x) for x in (source/'requests.jsonl').read_text().splitlines()]
    settled=[x for x in events if x['event']=='request_settled']
    responses=[x for x in events if x['event']=='response_headers']
    need(len(settled)==2 and all(x['clean'] for x in settled) and
         len(responses)==2 and all(x['status']==200 for x in responses),'INCOMPLETE_NATIVE_REQUESTS')
    native=ref(source/'native_precipitation.csv.gz')
    result=parse(gzip.decompress(Path(native['path']).read_bytes()))
    expected={}
    with Path(plan['weather']['path']).open() as f:
        for x in csv.DictReader(f):
            if x['date'] in plan['overlap_dates']:expected[x['date']]=float(x['ppt_mm'])
            if len(expected)==3:break
    actual={x['date']:float(x['physical_value']) for x in result['daily'][3:]}
    need(set(expected)==set(actual),'OVERLAP_CALENDAR')
    error=max(abs(actual[k]-expected[k]) for k in actual)
    need(error<=1e-10,'PREFIX_OVERLAP_DISAGREES')
    output.mkdir()
    path=output/'carry_in.csv'
    with path.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['date','ppt_mm'],lineterminator='\n');w.writeheader()
        for x in result['daily'][:3]:w.writerow(dict(date=x['date'],ppt_mm=x['physical_value']))
    final=dict(kind='offline_covariate_carry_in_closeout_v1',status='CARRY_IN_CANDIDATE_COMPLETE',
        finished_utc=timestamp(),plan=receipt['plan'],original_receipt=ref(source/'receipt.json'),
        code=ref(Path(__file__)),native=native,daily=ref(path),carry_in_days=3,hourly_rows=144,
        metadata=result['metadata'],overlap_maximum_absolute_error=error,
        source_adopted=False,fitting_authorized=False,new_network_requests=0,model_fits_started=0,
        original_prefix_values_changed=False,historical_publication_proven=False)
    write(output/'receipt.json',final,exclusive=True)
    return final


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print(__import__('json').dumps(finish(a.source.resolve(),a.output.resolve()),indent=2))
