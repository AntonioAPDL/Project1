#!/usr/bin/env python3
"""Explicit January profile of the frozen secure pilot; original globals/bytes stay intact."""
import argparse
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import json
from pathlib import Path
import types
from urllib.parse import urlencode

import qualify_nldas_giovanni_pilot as frozen
import shared_release_resources as resources

KIND='nldas_giovanni_January2021_interface_month_v1'
ROOT=resources.ROOT/'history/giovanni_month_r01'
REFERENCE=frozen.REFERENCE
SPATIAL=resources.ROOT/'history/nldas_fixed_regional_rule.r01.json'
LIMITS=frozen.LIMITS.copy()
require=resources.require


def tasks():
    rows=[dict(frozen.tasks()[0])]
    for name,identifier,start in [('precipitation','NLDAS_FORA0125_H_2_0_Rainf','2021-01-01T01:00:00'),
                                  ('soil','NLDAS_NOAH0125_H_2_0_SoilM_0_10cm','2021-01-01T06:00:00')]:
        rows.append(dict(name=name,method='GET',url=frozen.SERVICE+'?'+urlencode(dict(data=identifier,
            location='[37.0625,-122.0625]',time=start+'/2021-02-01T00:00:00')),max_body_bytes=64*1024,private_response=False))
    return rows


def references():
    old=json.loads(REFERENCE.read_text());refs=[]
    for r in old['records']:
        if r['target_day'] not in ('2021-01-01','2021-01-02'):continue
        ref=resources.identity(r['subset_file'])
        require(ref['bytes']==r['body_identity']['bytes'] and ref['sha256']==r['body_identity']['sha256'],
                'Retained month overlap reference changed')
        refs.append(dict(product=r['product'],field=r['field'],endpoint_utc=r['endpoint_utc'],
            target_day=r['target_day'],native_subset=ref,native_numeric_record=r['numeric']))
    require(len(refs)==56 and sum(r['product']=='FORA' for r in refs)==48,'Exact56 retained overlap endpoints required')
    return refs


def sources():
    return frozen.sources()+[resources.identity(__file__),resources.identity(Path(__file__).with_name('audit_nldas_giovanni_month.py'))]


def plan():
    proof=json.loads(SPATIAL.read_text())
    require(proof['same_regional_rule'] is True and proof['status']=='SAMPLED_FIXED_REGIONAL_RULE_CONFORMS' and
            proof['selected_node']['global_row']==96 and proof['selected_node']['global_column']==23,
            'Bound sampled fixed regional rule conformance required')
    return dict(kind=KIND,limits=LIMITS,tasks=tasks(),source_bindings=sources(),
        reference_receipt=resources.identity(REFERENCE),native_references=references(),
        spatial_proof=resources.identity(SPATIAL),point=[37.0625,-122.0625],diagnostic_month='2021-01',
        expected_hourly_rows=dict(precipitation=744,soil=739),expected_soil_daily_endpoints=124,
        estimated_scientific_body_bytes_per_response=32000,estimate_basis='744 timestamps at about40bytes plus1500metadata bytes;64KiBhardcapunchanged',
        profile_binding='Isolated function globals bind frozen privacy transport/worker to this explicit plan; original module globals unchanged',
        source_adopted=False,spatial_definition_changed=False,historical_publication_proven=False,
        full_history_acquisition_authorized=False,fitting_authorized=False,article_changed=False)


def compare(raw,name,refs):
    metadata,values=frozen.parse_csv(raw)
    first=datetime(2021,1,1,1 if name=='precipitation' else 6,tzinfo=timezone.utc)
    count=744 if name=='precipitation' else 739
    expected=[(first+timedelta(hours=h)).isoformat() for h in range(count)]
    require(list(values)==expected,'Complete exact January UTC hourly calendar required')
    product='NLDAS_FORA0125_H.2.0' if name=='precipitation' else 'NLDAS_NOAH0125_H.2.0'
    field='Rainf' if name=='precipitation' else 'SoilM_0_10cm'
    require(metadata.get('prod_name')==product and metadata.get('param_short_name')==field and
        metadata.get('unit')=='kg m-2' and metadata.get('undef')=='-9999' and
        Decimal(metadata['lat'])==Decimal('37.0625') and Decimal(metadata['lon'])==Decimal('-122.0625') and
        Decimal(metadata['lat_resolution'])==Decimal('.125') and Decimal(metadata['lon_resolution'])==Decimal('.125'),
        'Exact source/quantity/units/point/resolution/missing convention required')
    require(all(v>=0 and (name=='precipitation' or v<=100) for v in values.values()),
            'No missing or physically invalid January values permitted')
    comparisons=[]
    for day in ('2021-01-01','2021-01-02'):
        comparisons.extend(frozen.compare(raw,name,[r for r in refs if r['target_day']==day])['comparison'])
    exact=all(r['exactly_equal'] for r in comparisons)
    compatible=all(r['consistent_with_round_to_nearest_last_decimal'] for r in comparisons)
    status='EXACT_NUMERIC_INTERFACE_MATCH' if exact else 'CONSISTENT_WITH_ROUNDING_CONDITIONAL' if compatible else 'NUMERIC_INTERFACE_DIFFERENCE_REQUIRES_REVIEW'
    daily=[]
    for day in range(1,32):
        start=datetime(2021,1,day,tzinfo=timezone.utc)
        hours=range(1,25) if name=='precipitation' else (6,12,18,24)
        selected=[values[(start+timedelta(hours=h)).isoformat()] for h in hours]
        total=sum(selected,Decimal(0))/(Decimal(1) if name=='precipitation' else Decimal(400))
        daily.append(dict(date=start.date().isoformat(),physical_value=str(total),
                          units='mm' if name=='precipitation' else 'volumetric_fraction',native_endpoints=len(selected)))
    return dict(variable=name,status=status,metadata=metadata,service_rows=len(values),required_endpoints=len(comparisons),
        comparison=comparisons,maximum_absolute_difference=str(max(Decimal(r['absolute_difference']) for r in comparisons)),
        exact_hourly_calendar_qualified=True,all31_daily_partitions_checked=True,daily=daily,
        rounding_interpretation='Conditional on round-to-nearest literal reported decimal; source rounding implementation unproven',
        source_adopted=False,historical_publication_proven=False)


def profile():
    """Bind an explicit derivative without mutating the admitted day module."""
    env=dict(vars(frozen));env.update(ROOT=ROOT,KIND=KIND,LIMITS=LIMITS,tasks=tasks,plan=plan,sources=sources,compare=compare)
    def clone(function):
        return types.FunctionType(function.__code__,env,function.__name__,function.__defaults__,function.__closure__)
    env['save_raw']=clone(frozen.save_raw)
    return clone(frozen.execute),clone(frozen.request_once)


def execute(plan_path,authority_path,**kwargs):
    worker,transport=profile()
    return worker(plan_path,authority_path,transport=kwargs.pop('transport',transport),**kwargs)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--plan',type=Path);parser.add_argument('--authority',type=Path)
    args=parser.parse_args()
    try:
        if args.plan is None:print(json.dumps(plan(),indent=2,sort_keys=True))
        else:
            require(args.authority is not None,'Exact admitted month authority required')
            r=execute(args.plan,args.authority)
            print(json.dumps({k:r[k] for k in ('status','attempts','costs','model_fits_started')}))
    except Exception as error:
        print(json.dumps(dict(status='PREFLIGHT_OR_FINALIZATION_REFUSED',error_category=type(error).__name__)))
        raise SystemExit(2) from None
