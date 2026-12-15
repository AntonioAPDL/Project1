#!/usr/bin/env python3
"""Independent compact acceptance analysis of saved inputs; no requests or fits."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import csv
import hashlib
import json
from pathlib import Path

import prepare_input_acceptance as release
import gauge_observation_release as observation


def native_quality_details(review):
    c=observation.collection
    complete=c.read(c.ROOT/'completion.json')
    prep=c.runtime.document(c.read(c.ROOT/'permission.json')['preparation'])
    days=review['additional_quality_exclusions']; needed=set()
    for d in days:
        for k in (-1,0,1):needed.add(str(date.fromisoformat(d)+timedelta(days=k)))
    points={};references=[]
    for task,archive in observation.objects(prep,complete):
        if not any(task['start_day']<=d<=task['end_exclusive'] for d in needed):continue
        raw=observation.audit.unpack(archive['gzip'],task['max_body_bytes'])
        observation.audit.need(hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'])
        references.append(archive['gzip'])
        for f in json.loads(raw)['features']:
            p=f['properties'];stamp=datetime.fromisoformat(p['time'].replace('Z','+00:00'))
            if str(stamp.date()) not in needed:continue
            observation.audit.need(p['monitoring_location_id']=='USGS-11160500' and
                p['time_series_id']=='81fdf73e98614040959b5c3b2dcc7423' and p['unit_of_measure']=='ft^3/s')
            value=Decimal(p['value'])*Decimal('0.0283168466')
            signature=json.dumps(dict(approval_status=p.get('approval_status'),qualifier=p.get('qualifier')),sort_keys=True)
            pair=(value,signature)
            observation.audit.need(stamp not in points or points[stamp]==pair)
            points[stamp]=pair
    result=[]
    for d in days:
        calc=observation.numeric.integrate(points,d)
        observation.audit.need(calc['candidate_complete'] and
            any(not observation.quality_good(s) for s in calc['native_quality_signatures']))
        result.append(dict(date=d,numerically_complete=True,
            used_native_quality_signatures=calc['native_quality_signatures'],
            exclusion_basis='Frozen conservative Approved-and-unflagged policy; REVISED alone is not a finding of poor physical quality.'))
    return dict(dates=result,native_archives=references)


def audit():
    result=release.verify();root=release.ROOT
    obj=release.c.read(root/'release.json');obs=json.loads(release.checked(obj['observation_review']))
    details=native_quality_details(obs)
    cases=release.rows(obj['verification_cases']);gauge=release.rows(obj['gauge'])
    grouped=defaultdict(lambda:dict(total=0,usable=0,eight_day_total=0,eight_day_usable=0))
    for r in cases:
        g=grouped[r['role']];g['total']+=1;g['usable']+=r['observed']=='TRUE'
        if int(r['lead'])<=8:g['eight_day_total']+=1;g['eight_day_usable']+=r['observed']=='TRUE'
    mapping=release.c.read(root/'model_mapping.json')
    release.c.runtime.need(mapping['status']=='PASS_INPUT_MAPPING_ONLY' and mapping['origins']==51 and
        mapping['mapped_configurations']==918 and len(mapping['rows'])==102 and mapping['model_fits_started']==0,
        'Complete actual input-mapping receipt required')
    for reference in mapping['code']+[mapping['input_release']]:release.checked(reference)
    combos={(r['origin'],r['recipe']) for r in mapping['rows']}
    release.c.runtime.need(len(combos)==102 and all(r['all_nine_mapping_checks_passed'] is True and
        r['source_acceptance'] is False and len(r['variants'])==9 for r in mapping['rows']), 'Incomplete mapping evidence')
    protected=release.c.read(release.REPO/'docs/model_audit/gefs_native_closeout_health_20261213.json')['review_context']['preserved_user_files']
    for reference in protected:release.checked(reference)
    versions=Counter(v['hydrological_sources']['nwm']['declared_operational_version'] for v in obj['origins'].values())
    for v in obj['origins'].values():
        for h in v['hydrological_sources'].values():
            release.c.runtime.need(h['declared_operational_version']==h['expected_operational_version'] and
                h['scientific_acceptance'] is False,'Chronology or source acceptance differs')
    return dict(kind='completed_input_acceptance_analysis_v1',created_utc=release.c.now(),
        status='PASS_NUMERICAL_AND_INTERFACE_PREPARATION_SOURCE_DECISIONS_HELD',
        readback=result,observation_review=obj['observation_review'],quality_exclusions=details,
        cases_by_role=dict(grouped),unusable_verification_cases=[r for r in cases if r['observed']=='FALSE'],
        nwm_declared_version_origin_counts=dict(versions),weather_transition=obj['weather_transition'],
        model_mapping=release.ref(root/'model_mapping.json'),protected_user_files_verified=protected,
        article_head_preserved='b4a0b1f073dfb8658160ca4d98b8d29644b5c701',
        next_dependency='Owner NWM reach choice; independent historical edition/publication and physical source qualification still held',
        producer=release.ref(Path(__file__).resolve()),**release.FLAGS)


def plot():
    """Static scientific audit figure; physical quantities transformed last."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import math
    obj=release.c.read(release.ROOT/'release.json');weather=release.rows(obj['weather'])
    selected=[r for r in weather if r['date']>='2019-01-01']
    fig,axes=plt.subplots(2,1,figsize=(11,5.8),sharex=True,constrained_layout=True)
    for ax,column,label in zip(axes,['ppt_mm','soil_m3_m3'],['log(1 + precipitation [mm/day])','log(1 + soil water [m³/m³])']):
        for prefix,color,legend in [(True,'#28678d','NLDAS'),(False,'#c66b22','GEFS history')]:
            rows=[r for r in selected if (r['date']<'2020-09-26')==prefix]
            ax.plot([date.fromisoformat(r['date']) for r in rows],[math.log1p(float(r[column])) for r in rows],
                color=color,label=legend,linewidth=.65)
        ax.axvline(date(2020,9,26),color='black',linewidth=.7,linestyle='--')
        ax.set_ylabel(label);ax.grid(alpha=.2)
    axes[0].legend(loc='upper right');axes[0].set_title('Prepared weather history: fixed source definitions and unadjusted join')
    axes[1].set_xlabel('UTC target date; source join September 26, 2020')
    path=release.ROOT/'weather_transition.pdf'
    release.c.runtime.need(not path.exists(),'Preserve prior audit figure')
    fig.savefig(path,metadata={'CreationDate':None,'ModDate':None});plt.close(fig)
    return release.ref(path)


if __name__=='__main__':
    report=audit();report['weather_figure']=plot()
    reference=release.c.save(release.ROOT/'acceptance.analysis.json',report)
    print(json.dumps(dict(report=reference,readback=report['readback']),sort_keys=True))
