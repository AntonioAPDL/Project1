#!/usr/bin/env python3
"""Export one shared daily table, origin row index and nonexpiring batch specifications."""
import argparse
import csv
import hashlib
import io
import os
from pathlib import Path
import shutil

import prepared_history_batches as batches
import shared_gefs_weather as weather


def write(path,raw):
    weather.need(len(raw)<=2*1024**2,'Compact export exceeded2MiB')
    with path.open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())


def export(catalog_ref,preparation_path,root):
    e=weather.Evidence();catalog=e.checked(catalog_ref)
    weather.need(catalog['unique_daily_records']==len(catalog['records'])==2199
        and len(catalog['origins'])==51,'Complete shared catalog required')
    for origin in catalog['origins']:weather.origin_view(catalog,origin)
    for ref in [catalog['producer_source']]:e.raw(ref['path'],ref)
    p,prep_ref=e.document(Path(preparation_path).resolve());schedule=batches.schedules(p)
    root=Path(root).absolute()
    weather.need(not root.exists() and root.parent.resolve()==root.parent,'Fresh canonical export root required')
    weather.need(shutil.disk_usage(root.parent).free>=70*1024**3+320*1024**2+2*1024**2,
        'Existing data reserve must remain')
    root.mkdir(mode=0o700)
    output=io.StringIO(newline='');writer=csv.DictWriter(output,fieldnames=('record_index',)+weather.COLS,lineterminator='\n')
    writer.writeheader()
    for i,record in enumerate(catalog['records']):writer.writerow(dict(record_index=i,**record['core']))
    write(root/'gefs.daily.csv',output.getvalue().encode());_,daily_ref=e.raw(root/'gefs.daily.csv')
    index=dict(kind='shared_gefs_origin_index_v1',catalog=catalog_ref,daily_table=daily_ref,row_index_base=0,
        origins=catalog['origins'],views=catalog['views'],**weather.FLAGS)
    write(root/'gefs.origin_index.json',weather.canonical(index))
    planned=dict(kind='prepared_history_batch_schedule_v1',preparation=prep_ref,batches=schedule,
        expires_utc=None,creates_live_authority=False,**batches.FLAGS)
    write(root/'history.batch_schedule.json',weather.canonical(planned))
    refs={name:e.raw(root/name)[1] for name in ('gefs.daily.csv','gefs.origin_index.json','history.batch_schedule.json')}
    result=dict(kind='shared_history_exports_v1',status='PASS_TECHNICAL_PREPARATION_EXPORTS',catalog=catalog_ref,
        outputs=refs,producer_sources=[e.raw(Path(m.__file__).resolve())[1] for m in (weather,batches)],
        producer=e.raw(Path(__file__).resolve())[1],nldas_candidate_batches=len(schedule['nldas']),
        gauge_candidate_batches=len(schedule['gauge']),retained_native_objects_copied=0,**weather.FLAGS)
    write(root/'receipt.json',weather.canonical(result))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',type=Path,required=True);parser.add_argument('--catalog-sha256',required=True)
    parser.add_argument('--preparation',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();e=weather.Evidence();_,ref=e.raw(args.catalog.absolute())
    weather.need(ref['sha256']==args.catalog_sha256,'Catalog binding changed')
    result=export(ref,args.preparation,args.output)
    print(result['status'])


if __name__=='__main__':main()
