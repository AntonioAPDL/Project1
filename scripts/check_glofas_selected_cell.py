#!/usr/bin/env python3
"""Affected independent readback using the existing xarray/cfgrib extractor."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import zipfile
import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0,str(Path(__file__).resolve().parent))
import forecats_extract_glofas_batch as original
from prepare_glofas_selected_cell import ref,checked,need


def indices(ds):
    i=int(np.argmin(abs(ds.latitude.values-37.05)))
    j=int(np.argmin(abs((ds.longitude.values+180)%360-180+122.15)))
    need(abs(float(ds.latitude[i])-37.05)<1e-8 and
         abs((float(ds.longitude[j])+180)%360-180+122.15)<1e-8,
         'Independent fixed-coordinate assertion failed')
    return i,j


def main():
    p=argparse.ArgumentParser();p.add_argument('--report',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    need(not a.output.exists(),'Fresh independent receipt required')
    report=json.loads(a.report.read_text());records=[]
    checked(report['decision']);checked(report['base_release']);checked(report['code'])
    for record in report['history']+report['forecasts']:
        checked(record['output']);checked(record['source'])
        for native in record['native_sources']:
            checked(native)
    for record in (report['forecasts'][0],report['forecasts'][-1]):
        path=Path(record['native_sources'][0]['path'])
        with original.open_cf_pf(path,'cf') as ds:
            i,j=indices(ds)
        frame=original.extract_issue_long(path,i,j,'dis24',1,'cf','pf')
        selected=pd.read_csv(record['output']['path'])
        actual=frame.pivot(index='target_date',columns='member',values='discharge_cms').loc[selected.iloc[:,0]]
        expected=selected.iloc[:,1:].to_numpy()
        need(actual.shape==(28,51) and np.array_equal(actual.to_numpy(),expected),
             'Independent forecast readback differs')
        records.append(dict(role='forecast',origin=record['origin'],checked_values=expected.size,
                            maximum_error=float(np.max(abs(actual.to_numpy()-expected)))))
    for record in report['history']:
        native=next(r for r in record['native_sources'] if '/year=1993/month=01/' in r['path'])
        with zipfile.ZipFile(native['path']) as archive, tempfile.TemporaryDirectory(dir=a.output.parent) as temporary:
            names=[n for n in archive.namelist() if n.endswith(('.grib','.grib2'))]
            path=Path(temporary)/'native.grib';path.write_bytes(archive.read(names[0]))
            with xr.open_dataset(path,engine='cfgrib',backend_kwargs={'indexpath':''}) as ds:
                i,j=indices(ds);values=np.atleast_1d(ds.dis24.isel(latitude=i,longitude=j).values)
                dates=pd.to_datetime(np.atleast_1d(ds.time.values)).strftime('%Y-%m-%d')
            selected=pd.read_csv(record['output']['path']).set_index('date').loc[dates,'value'].to_numpy()
            need(np.array_equal(values,selected),'Independent historical readback differs')
        records.append(dict(role='history',source=record['source'],checked_values=len(values),maximum_error=0))
    result=dict(kind='glofas_selected_cell_independent_readback_v1',status='PASS',report=ref(a.report),
                code=ref(__file__),inherited_extractor=ref(original.__file__),records=records,
                decoder_scope='Separate xarray/cfgrib extraction/indexing; both interfaces ultimately use ecCodes.',
                all_output_and_native_identities_checked=True,model_fits_started=0,network_requests=0)
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('PASS independent readback',sum(r['checked_values'] for r in records),'values')


if __name__=='__main__':
    main()
