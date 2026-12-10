#!/usr/bin/env python3
"""Offline source-grid conformance to the existing fixed regional cell rule."""
from collections import Counter
import argparse
import json
import math
from pathlib import Path

import shared_release_resources as resources

SITE=(37.0443931,-122.072464)
GRID=dict(rows=224,columns=464,latitude0=25.0625,longitude0=-124.9375,step=.125)
RADIUS_KM=25.0
OLD_RULE=resources.BASE/'cfs_fixed_soil_20261208_r01/spatial_recipe.json'
DMR=resources.BASE/'nldas_authenticated_metadata_20261207_r02/receipt.json'
POINT=resources.BASE/'nldas_point_subset_20261207_r03/receipt.json'
DAILY=resources.BASE/'nldas_daily_comparison_20261207_r01/receipt.json'
README=resources.BASE/'source_readiness_next_stage_20261207_r02/nldas_readme.txt'
POLICY=resources.BASE/'physical_input_readiness_20261210_r01/provider/effective_policy_view.json'
OUTPUT=resources.ROOT/'history/nldas_fixed_regional_rule.r01.json'
require=resources.require


def distance(lat,lon,site=SITE):
    a,b,x,y=map(math.radians,(lat,lon,*site))
    hav=math.sin((a-x)/2)**2+math.cos(a)*math.cos(x)*math.sin((b-y)/2)**2
    return 2*6371.0088*math.asin(min(1,math.sqrt(hav)))


def grid_nodes(grid=GRID,site=SITE,radius=RADIUS_KM):
    require(grid==GRID and site==SITE and radius==RADIUS_KM,'Fixed native grid/site/radius required')
    candidates=[]
    for row in range(grid['rows']):
        latitude=grid['latitude0']+row*grid['step']
        for column in range(grid['columns']):
            longitude=grid['longitude0']+column*grid['step'];d=distance(latitude,longitude,site)
            if d<=radius:candidates.append(dict(global_row=row,global_column=column,latitude=latitude,
                                                longitude=longitude,distance_km=d))
    require(bool(candidates),'No native candidates')
    return sorted(candidates,key=lambda r:(r['distance_km'],r['global_row'],r['global_column']))


def native_support(ref,field):
    import netCDF4
    import numpy as np
    require(field in ('Rainf','SoilM_0_10cm'),'Declared hourly field required')
    path=Path(ref['path']);require(resources.identity(path)==ref,'Retained native NLDAS subset changed')
    with netCDF4.Dataset('fixed_regional_native',memory=path.read_bytes()) as ds:
        require(ds[field].shape==(1,3,3) and float(ds['lat'][1])==37.0625 and
                float(ds['lon'][1])==-122.0625,'Native selected point differs')
        require(ds[field].units=='kg m-2','Confirmed native water units required')
        value=ds[field][0,1,1]
        require(not np.ma.is_masked(value) and math.isfinite(float(value)) and float(value)>=0,
                'Geometric-nearest cell lacks sampled physical support; do not switch cells')
        if field=='SoilM_0_10cm':require(float(value)<=100,'Sampled layer water exceeds pure-water layer bound')
        return dict(field=field,supported=True,cell=[37.0625,-122.0625],native_subset=ref)


def build():
    old_ref=resources.identity(OLD_RULE);old=json.loads(OLD_RULE.read_text())
    require(old['reference_point']==list(SITE) and old['radius_km']==RADIUS_KM,
            'Preserved prior rule must use same gauge and25km domain')
    old_selections=[c['selections'] for c in old['cohorts'].values()]
    require(all(s['precipitation']['policy']=='original_geometric_nearest_preserved' and
                s['soil']['policy']=='nearest_soil_supported_in_frozen_25km_radius' for s in old_selections),
            'Different previous spatial policy')
    nodes=grid_nodes();selected=nodes[0]
    require((selected['global_row'],selected['global_column'])==(96,23),'Selected cell must be derived, not injected')
    metadata=json.loads(DMR.read_text())
    for row in metadata['sources']:
        dimensions={d['name']:d['size'] for d in row['metadata']['dimensions']}
        require(dimensions['lat']==224 and dimensions['lon']==464,'Retained native grid dimensions differ')
    records=[]
    for receipt_path in (POINT,DAILY):
        receipt=json.loads(receipt_path.read_text())
        for record in receipt['records']:
            field=record.get('selected_variable',record.get('field'))
            if field not in ('Rainf','SoilM_0_10cm'):continue
            ref=resources.identity(record['subset_file'])
            require(ref['bytes']==record['body_identity']['bytes'] and ref['sha256']==record['body_identity']['sha256'],
                    'Native sampled subset/receipt identity differs')
            records.append(native_support(ref,field))
    require(sum(r['field']=='SoilM_0_10cm' for r in records)==18,'Expected retained soil samples changed')
    return dict(kind='nldas_fixed_regional_rule_conformance_v1',status='SAMPLED_FIXED_REGIONAL_RULE_CONFORMS',
        source=resources.identity(__file__),prior_rule=old_ref,metadata_receipt=resources.identity(DMR),
        provider_grid_documentation=resources.identity(README),scoped_equivalence_policy=resources.identity(POLICY),
        native_source_receipts=[resources.identity(POINT),resources.identity(DAILY)],
        grid=GRID,reference_point=list(SITE),radius_km=25,full_grid_nodes_enumerated=224*464,
        candidates_in_radius=len(nodes),selected_node=selected,next_nearest_node=nodes[1],
        precipitation_policy='geometric_nearest_native_cell',soil_policy='nearest_sample_supported_native_cell_within25km',
        same_regional_rule=True,exact_cells_across_different_grids_required=False,
        selection_uses_soil_magnitude=False,selection_uses_discharge_or_forecast_performance=False,
        sampled_fields_checked=dict(Counter(r['field'] for r in records)),sampled_native_support=records,
        full_history_support_qualified=False,native_static_land_class_inferred=False,
        basin_mean_claimed=False,format_equivalence='PROVIDER_SUPPORTED_WITHIN_SCOPED_POLICY',
        historical_numerical_cohort_identity='UNKNOWN',historical_publication_by_cutoff='UNKNOWN',
        source_adopted=False,input_release_accepted=False,network_requests=0,model_fits_started=0,article_changed=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write',action='store_true');args=parser.parse_args()
    result=build()
    if args.write:
        with resources.packet_lock():resources.save(OUTPUT,result,packet='history')
    print(json.dumps({k:result[k] for k in ('status','candidates_in_radius','selected_node','sampled_fields_checked')}))
