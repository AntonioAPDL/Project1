#!/usr/bin/env python3
"""Supplementary independent metadata readback directly from retained month CSVs."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
import gzip
import io
import json

import audit_nldas_giovanni_pilot as evidence
import shared_release_resources as resources

ROOT=resources.ROOT/'history/giovanni_month_r01'
require=evidence.require


def header(raw):
    result={}
    for cells in csv.reader(io.StringIO(raw.decode('utf-8-sig'))):
        if not cells:continue
        require(len(cells)==2,'Two-column native service metadata required')
        key=cells[0].strip()
        try:datetime.fromisoformat(key.replace('Z','+00:00'))
        except ValueError:pass
        else:break
        require(key and key not in result,'Duplicate native metadata key')
        result[key]=cells[1].strip()
    return result


def qualify(raw,name):
    actual=header(raw);rain=name=='precipitation'
    expected=dict(prod_name='NLDAS_FORA0125_H.2.0' if rain else 'NLDAS_NOAH0125_H.2.0',
        doi='10.5067/THUF4J1RLSYG' if rain else '10.5067/T4OW83T8EXDO',
        param_short_name='Rainf' if rain else 'SoilM_0_10cm',unit='kg m-2',undef='-9999',
        begin_time='2021-01-01 01:00:00' if rain else '2021-01-01 06:00:00',end_time='2021-02-01 00:00:00',
        **{'Timestamp (UTC)':'Data'})
    require(all(actual.get(k)==v for k,v in expected.items()),'Native source/quantity/UTC range metadata differs')
    require(all(Decimal(actual[k])==v for k,v in dict(lat=Decimal('37.0625'),lon=Decimal('-122.0625'),
        lat_resolution=Decimal('.125'),lon_resolution=Decimal('.125')).items()),'Native point/resolution differs')
    return actual


def verify():
    receipt=evidence.identity(ROOT/'receipt.json');r=json.loads(evidence.checked(receipt));checks=[]
    require(r['status']=='PILOT_CAPTURED_REQUIRES_SOURCE_METADATA_REVIEW','Completed month profile required')
    for record in r['records']:
        raw=gzip.decompress(evidence.checked(record['native_gzip']));actual=qualify(raw,record['name'])
        reported=next(a['metadata'] for a in r['comparisons'] if a['variable']==record['name'])
        require(actual==reported,'Producer metadata does not reproduce native CSV header')
        checks.append(dict(variable=record['name'],native=record['native_gzip'],metadata=actual))
    require({x['variable'] for x in checks}=={'precipitation','soil'},'Both native headers required')
    return dict(kind='independent_nldas_month_native_metadata_v1',status='PASS',source=evidence.identity(__file__),
        parent_receipt=receipt,checks=checks,raw_metadata_independently_reparsed=True,
        source_adopted=False,historical_publication_proven=False,network_requests=0,model_fits_started=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write',action='store_true');args=parser.parse_args()
    report=verify()
    if args.write:
        with resources.packet_lock():resources.save(ROOT/'native_metadata.independent_replay.json',report,packet='history')
    print(json.dumps(dict(status=report['status'],native_headers_checked=len(report['checks']),network_requests=0)))
