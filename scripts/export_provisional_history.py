"""Compact shared candidate inputs; never an accepted scientific model release."""
from datetime import date,datetime,timedelta
import csv
import hashlib
import io
import json
import math
from pathlib import Path

import audit_provisional_history as audit
import gefs_history_overlay as overlay

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
OVERLAY=Path('/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/gefs_exception_recovery_r01/candidate_overlay.r02.json')


def export(root, preparation, *, additional_closeouts=(), output_root=None):
    root=Path(root);weather={};gauge={};refs=[];boundaries={};conflicts=[]
    output_root=Path(output_root) if output_root is not None else root
    def insert(target,row):
        day=row['date']
        audit.need(day not in target or target[day]==row)
        target[day]=row
    # Retained boundaries are reused by reference under the new candidate-only
    # permission; their original false scientific-reuse flags remain unchanged.
    proposal=json.loads(audit.checked(preparation['nldas']['proposal']))
    fields=proposal['conditional_reuse']['fields']
    for i in (0,332):
        row=audit.monthly.inventory.monthly_chunks()[i];variables={}
        for f in [f for f in fields if f['month_index']==i]:
            native=f['native'];raw=audit.unpack(native['gzip'],65536)
            audit.need(len(raw)==native['raw_bytes'] and hashlib.sha256(raw).hexdigest()==native['raw_sha256'])
            meta,values,daily,blanks=audit.monthly.native_reader.read_native(raw,f['variable'],
                date.fromisoformat(row[1]),date.fromisoformat(row[2]))
            variables[f['variable']]=daily;refs.append(native['gzip'])
        for p,s in zip(variables['precipitation'],variables['soil']):
            audit.need(p['date']==s['date'])
            insert(weather,dict(date=p['date'],ppt_mm=p['physical_value'],soil_m3_m3=s['physical_value'],
                log1p_ppt_mm=math.log1p(float(p['physical_value'])),
                log1p_soil_m3_m3=math.log1p(float(s['physical_value']))))
    for f in preparation['gauge']['retained_objects']:
        archive=f['native_archive'];raw=audit.unpack(archive['gzip'],f['task']['max_body_bytes'])
        audit.need(len(raw)==archive['uncompressed_bytes'] and
            hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'])
        for r in audit.physical_gauge(raw,f['task']):
            # The native export does not manufacture a training quality policy.
            insert(gauge,r)
        refs.append(archive['gzip'])
    records=[json.loads(p.read_bytes()) for p in sorted(root.glob('*.closeout.json'))]
    records.extend(json.loads(audit.checked(ref)) for ref in additional_closeouts)
    for r in records:
        if r['status']!='CANDIDATE_BATCH_REPLAYED':continue
        for x in r['daily']:
            value=dict(x)
            if r['component']=='gauge':value.pop('approved_no_other_flag_candidate_complete',None)
            insert(weather if r['component']=='nldas' else gauge,value)
        refs.extend(r['native_references'])
        for stamp,b in r.get('boundaries',{}).items():
            normalize=lambda x:(x.get('value'),x.get('approval_status'),x.get('qualifier') or [])
            if stamp in boundaries and normalize(b)!=normalize(boundaries[stamp]):
                conflicts.append(stamp)
            boundaries[stamp]=b
    catalog,gefs_refs=overlay.prepare_preview(OVERLAY)
    for r in catalog['records']:
        if not any(x['role']=='history' for x in r['lineage']):continue
        c=r['core'];insert(weather,dict(date=c['target_date'],ppt_mm=str(c['ppt_mm']),
            soil_m3_m3=str(c['soil_m3_m3']),log1p_ppt_mm=c['log1p_ppt_mm'],
            log1p_soil_m3_m3=c['log1p_soil_m3_m3']))
    def table(name,values):
        rows=[values[k] for k in sorted(values)];out=io.StringIO(newline='')
        w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        p=output_root/name;raw=out.getvalue().encode()
        with p.open('xb') as f:f.write(raw)
        return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    stamp=str(datetime.now().timestamp()).replace('.','')
    outputs=dict(weather=table('weather.candidates.'+stamp+'.csv',weather),
                 gauge=table('gauge.candidates.'+stamp+'.csv',gauge))
    origins={}
    for origin in catalog['origins']:
        t=date.fromisoformat(origin);last=t-timedelta(days=1)
        required=[(date(1993,1,1)+timedelta(days=k)).isoformat() for k in range((last-date(1993,1,1)).days+1)]
        origins[origin]=dict(history_start='1993-01-01',weather_history_end=origin,
            gauge_training_last_target=last.isoformat(),weather_missing_days=sum(x not in weather for x in required+[origin]),
            gauge_missing_query_days=sum(x not in gauge for x in required),
            gauge_numerically_incomplete_days=sum(x in gauge and not gauge[x]['numerically_complete'] for x in required),
            weather_forecast_reference=dict(base_catalog=gefs_refs['base_catalog'],origin=origin),
            pending_hydrological_source_profiles=['nwm_history','nwm_future','glofas_history','glofas_future'],
            full_model_bundle_accepted=False)
    return dict(kind='shared_provisional_weather_gauge_catalog_v1',outputs=outputs,origin_views=origins,
        weather_days=len(weather),gauge_query_days=len(gauge),
        gauge_numerically_complete_days=sum(x['numerically_complete'] for x in gauge.values()),
        adjacent_captured_gauge_boundary_conflicts=sorted(set(conflicts)),native_references=refs,
        gefs_held_overlay=gefs_refs,source_adopted=False,training_use_permitted=False,
        historical_availability_established=False,fitting_authorized=False,model_fits_started=0,
        quality_policy_for_training_adopted=False,all_model_bundles_accepted=False)
