#!/usr/bin/env python3
"""Offline upstream candidate geometry and sampled native-SOILW comparison.

Midpoint footprints are a geometric approximation. Their LAEA overlap weights
describe a weighted summary of native point values, not model-cell means or a
basin observation. Sampled bitmaps do not establish a static land/soil mask.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path

import cfs_fixed_spatial as fixed
import cfs_native_weather as native

MAX_CANDIDATES = 64
MAX_QUERY_POINTS = 512
MAX_SCAN_CELLS = 4096
AREA_RELATIVE_TOLERANCE = 1e-8
AREA_ABSOLUTE_TOLERANCE_M2 = 1e-3
DAYS = {'d093001': '1993-01-01', 'd094001': '2020-09-30'}


def require(ok, reason):
    if not ok: raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(value): return hashlib.sha256(canonical(value)).hexdigest()


def _geometry_payload(payload):
    require(isinstance(payload, dict), 'Basin payload must be an explicit geometry object')
    source = payload.get('geometry', payload)
    if source.get('type') == 'FeatureCollection':
        require(len(source.get('features', [])) == 1, 'Select one explicit basin feature')
        source = source['features'][0]
    if source.get('type') == 'Feature': source = source.get('geometry', {})
    require(source.get('type') in ('Polygon', 'MultiPolygon'), 'Basin must be Polygon or MultiPolygon')
    return source


def _geography(payload):
    from shapely.geometry import shape
    from shapely.ops import transform
    from pyproj import CRS, Transformer, Geod
    require(payload.get('crs','EPSG:4326') == 'EPSG:4326', 'Only explicit WGS84 geometry is supported')
    raw = _geometry_payload(payload); basin = shape(raw)
    require(not basin.is_empty and basin.is_valid, 'Invalid or empty basin; geometry repair is not authorized')
    require(not basin.has_z, 'Expected two-dimensional WGS84 longitude/latitude geometry')
    west, south, east, north = basin.bounds
    require(all(math.isfinite(v) for v in basin.bounds) and -180 <= west < east <= 180
            and -90 <= south < north <= 90 and east-west <= 5 and north-south <= 5,
            'Unsupported nonlocal/antimeridian basin geometry')
    projection_text = '+proj=laea +lat_0='+str(native.SITE[0])+' +lon_0='+str(native.SITE[1])+' +datum=WGS84 +units=m +no_defs'
    projection = CRS.from_proj4(projection_text)
    forward = Transformer.from_crs('EPSG:4326', projection, always_xy=True)
    inverse = Transformer.from_crs(projection, 'EPSG:4326', always_xy=True)
    planar = transform(forward.transform, basin)
    require(planar.is_valid and math.isfinite(planar.area) and planar.area > 0, 'Invalid projected basin area')
    centre_lon, centre_lat = inverse.transform(planar.centroid.x, planar.centroid.y)
    # Independent ellipsoidal area is context, not a replacement denominator.
    geod = Geod(ellps='WGS84')
    polygons = [basin] if basin.geom_type == 'Polygon' else list(basin.geoms)
    geod_area = 0.
    for polygon in polygons:
        xs, ys = polygon.exterior.xy; outer, _ = geod.polygon_area_perimeter(xs, ys)
        holes = 0.
        for ring in polygon.interiors:
            xs, ys = ring.xy; area, _ = geod.polygon_area_perimeter(xs, ys); holes += abs(area)
        geod_area += abs(outer)-holes
    return raw, basin, planar, forward, (centre_lat, centre_lon), projection_text, geod_area


def _node(dataset, row, column, centroid):
    node = fixed._node(dataset, row, column)
    return {**node, 'distance_to_gauge_km': node['distance_km'],
            'distance_to_centroid_km': native._distance(node['latitude'], node['longitude'], centroid)}


def nearest_centroid_node(dataset, centroid):
    grid = fixed.grid_for(dataset); step = 360/grid['nx']; position=(centroid[1]%360)/step
    columns = {math.floor(position)%grid['nx'], math.ceil(position)%grid['nx']}
    nodes = [_node(dataset, row, column, centroid)
             for row in range(grid['ny']) for column in columns]
    return min(nodes, key=lambda node:(node['distance_to_centroid_km'],node['global_row'],node['global_column']))


def midpoint_bounds(dataset, row, column):
    grid = fixed.grid_for(dataset); lats = fixed.original.gaussian_latitudes(grid['ny'])
    require(type(row) is int and type(column) is int and 0 <= row < grid['ny'] and 0 <= column < grid['nx'],
            'Invalid Gaussian node identifier')
    north = 90. if row == 0 else (lats[row-1]+lats[row])/2
    south = -90. if row == grid['ny']-1 else (lats[row]+lats[row+1])/2
    lon = ((column*360/grid['nx']+180)%360)-180; half = 180/grid['nx']
    return {'west':lon-half,'east':lon+half,'south':south,'north':north}


def enumerate_candidates(basin_payload, dataset):
    """Complete positive-area midpoint partition plus a centroid-anchor ring."""
    from shapely.geometry import Polygon, Point
    from shapely.ops import transform, unary_union
    require(dataset in DAYS, 'Unsupported CFS grid cohort')
    raw, geographic, basin, forward, centroid, projection, geod_area = _geography(basin_payload)
    grid = fixed.grid_for(dataset); west,south,east,north = geographic.bounds
    row_hits = [r for r in range(grid['ny']) if midpoint_bounds(dataset,r,0)['north'] >= south
                and midpoint_bounds(dataset,r,0)['south'] <= north]
    require(row_hits, 'Basin lies outside the native latitude support')
    rows = range(max(0,min(row_hits)-1),min(grid['ny'],max(row_hits)+2))
    step = 360/grid['nx']; columns = range(math.floor((west-step/2)/step)-1,
                                          math.ceil((east+step/2)/step)+2)
    require(len(rows)*len(columns) <= MAX_SCAN_CELLS, 'Prospective geometric scan exceeds its finite bound')
    tolerance = max(AREA_ABSOLUTE_TOLERANCE_M2,basin.area*AREA_RELATIVE_TOLERANCE)
    candidates, overlaps = {}, []
    scan_rows,scan_cols = list(rows),list(columns)
    def record(row, unwrapped_column):
        column=unwrapped_column%grid['nx']; key=(row,column)
        node=_node(dataset,row,column,centroid); bounds=midpoint_bounds(dataset,row,column)
        footprint=transform(forward.transform,Polygon([(bounds['west'],bounds['south']),
            (bounds['east'],bounds['south']),(bounds['east'],bounds['north']),(bounds['west'],bounds['north'])]))
        require(footprint.is_valid and footprint.area>0,'Invalid approximate midpoint footprint')
        overlap=basin.intersection(footprint); area=overlap.area
        require(math.isfinite(area) and area>=0,'Invalid footprint overlap area')
        row_record={**node,'midpoint_footprint_bounds':bounds,
            'approximate_footprint_area_m2':footprint.area,'overlap_area_m2':area,
            'basin_area_fraction':area/basin.area,'footprint_overlap_fraction':area/footprint.area,
            'point_inside_basin':geographic.covers(Point(node['longitude'],node['latitude'])),
            'positive_area_overlap':area>0,'centroid_anchor_ring':False}
        return key,row_record,overlap
    for row in scan_rows:
        for column in scan_cols:
            key,node,overlap=record(row,column)
            if node['positive_area_overlap']:
                require(row not in (scan_rows[0],scan_rows[-1]) and column not in (scan_cols[0],scan_cols[-1]),
                        'Basin reaches the finite scan boundary; a new explicit domain is required')
                candidates[key]=node;overlaps.append(overlap)
    require(overlaps,'No positive-area native midpoint overlap')
    union=unary_union(overlaps); summed=math.fsum(poly.area for poly in overlaps)
    gap=basin.symmetric_difference(union).area; double_count=abs(summed-union.area)
    require(gap <= tolerance and double_count <= tolerance,
            'Approximate midpoint footprints do not form a complete additive basin partition')
    anchor=nearest_centroid_node(dataset,centroid)
    for dr in (-1,0,1):
        for dc in (-1,0,1):
            row=anchor['global_row']+dr;column=(anchor['global_column']+dc)%grid['nx']
            if not 0 <= row < grid['ny']:continue
            key=(row,column)
            if key not in candidates:
                _,node,_=record(row,column);candidates[key]=node
            candidates[key]['centroid_anchor_ring']=True
    require(1 <= len(candidates) <= MAX_CANDIDATES,'Candidate domain exceeds 64 native cells')
    ranked=sorted(candidates.values(),key=lambda node:(node['distance_to_centroid_km'],node['global_row'],node['global_column']))
    for index,node in enumerate(ranked):node['geometric_rank']=index+1
    pad=.001
    bbox={'slat':min(n['latitude'] for n in ranked)-pad,'nlat':max(n['latitude'] for n in ranked)+pad,
          'wlon':min(n['longitude'] for n in ranked)-pad,'elon':max(n['longitude'] for n in ranked)+pad}
    query_rows=[lat for lat in fixed.original.gaussian_latitudes(grid['ny']) if bbox['slat']<=lat<=bbox['nlat']]
    query_cols=[j for j in range(grid['nx']) if bbox['wlon']<=((j*step+180)%360)-180<=bbox['elon']]
    require(len(query_rows)*len(query_cols)<=MAX_QUERY_POINTS,'Soil query bbox exceeds 512 native points')
    start=datetime.fromisoformat(DAYS[dataset]).replace(tzinfo=timezone.utc)
    return {'kind':'cfs_upstream_native_candidate_plan','schema_version':1,'dataset':dataset,'grid':grid,
        'prospective_domain':'complete_catchment_midpoint_partition_plus_centroid_one_ring',
        'original_25km_radius_used':False,'reference_point':list(native.SITE),
        'basin_centroid':{'latitude':centroid[0],'longitude':centroid[1],
                          'method':'area_centroid_of_WGS84_basin_projected_to_gauge_centered_LAEA'},
        'geometry_sha256':digest(raw),'basin_definition':basin_payload.get('basin_definition',
            basin_payload.get('definition','unspecified_geometry_context_only')),
        'exact_split_upstream':basin_payload.get('exact_split_upstream',
            basin_payload.get('exact_gauge_specific_boundary')) is True,
        'boundary_sensitivity_required':basin_payload.get('boundary_sensitivity_required',True),
        'production_weights_authorized':False,'basin_payload_sha256':digest(basin_payload),
        'boundary_scope':'exact_split_upstream_geometry' if basin_payload.get('exact_split_upstream',
            basin_payload.get('exact_gauge_specific_boundary')) is True else 'contextual_screening_only',
        'basin_evidence':basin_payload.get('evidence',[{'source_url':basin_payload.get('source_url'),
            'raw_body':basin_payload.get('raw_body')}]),'basin_LAEA_area_m2':basin.area,
        'independent_Geod_area_m2_context':geod_area,'LAEA_projection':projection,
        'area_method':'GEOS_LAEA_intersections_with_projected_straight_sided_Gaussian_midpoint_quadrilaterals',
        'area_interpretation':'approximate_point_summary_weights_not_native_model_cell_areas_or_means',
        'partition_check':{'complete':True,'summed_overlap_area_m2':summed,'union_area_m2':union.area,
            'symmetric_difference_area_m2':gap,'double_count_area_m2':double_count,'tolerance_m2':tolerance},
        'candidates':ranked,'centroid_nearest_node':anchor,
        'soil_query_bbox':{key:format(value,'.6f') for key,value in bbox.items()},
        'soil_query_rectangular_point_count':len(query_rows)*len(query_cols),
        'probe_valid_UTC':[start.isoformat(),(start+timedelta(hours=6)).isoformat()],
        'ranking_rule':'positive_overlap_then_bitmap_support_then_centroid_distance_global_row_column',
        'soil_values_used_for_ranking':False,'static_soil_mask_qualified':False,
        'source_adopted':False,'model_fits_started':0,'network_requests':0}


def build_candidate_campaign(basin_payload):
    plans=[enumerate_candidates(basin_payload,dataset) for dataset in DAYS]
    centroid=plans[0]['basin_centroid'];point=(centroid['latitude'],centroid['longitude'])
    lat_candidates={math.floor(point[0]*2)/2,math.ceil(point[0]*2)/2}
    lon_candidates={math.floor(point[1]*2)/2,math.ceil(point[1]*2)/2}
    gefs=min(({'latitude':lat,'longitude':lon,'distance_to_centroid_km':native._distance(lat,lon,point)}
               for lat in lat_candidates for lon in lon_candidates),
              key=lambda node:(node['distance_to_centroid_km'],node['latitude'],node['longitude']))
    return {'kind':'cfs_upstream_two_cohort_geometry_proposal','plans':plans,
        'GEFS_centroid_nearest_geometric_check':gefs,'existing_GEFS_37N_122W_still_nearest':
            (gefs['latitude'],gefs['longitude'])==(37.,-122.),
        'current_GEFS_or_PPT_changed':False,'candidate_requests_executed':0,'source_adopted':False,
        'scope':'upstream_SOIL_numeric_candidate_proposal_only','network_requests':0,'model_fits_started':0}


def validate_plan(plan):
    """Check frozen-plan semantics without claiming original-basin recovery."""
    require(isinstance(plan,dict) and plan.get('kind')=='cfs_upstream_native_candidate_plan'
            and plan.get('dataset') in DAYS,'Unrecognized frozen candidate plan')
    dataset=plan['dataset'];require(plan.get('grid')==fixed.grid_for(dataset),'Candidate native grid changed')
    require(plan.get('source_adopted') is False and plan.get('production_weights_authorized') is False
        and plan.get('soil_values_used_for_ranking') is False and plan.get('original_25km_radius_used') is False,
        'Candidate plan cannot authorize adoption or outcome-based ranking')
    centroid=plan['basin_centroid'];centre=(centroid['latitude'],centroid['longitude'])
    require(all(type(v) in (int,float) and math.isfinite(v) for v in centre),'Invalid basin centroid')
    nodes=plan.get('candidates',[]);require(1<=len(nodes)<=MAX_CANDIDATES,'Invalid candidate count')
    ids=set()
    for node in nodes:
        key=(node['global_row'],node['global_column']);require(key not in ids,'Duplicate candidate global node');ids.add(key)
        expected=_node(dataset,*key,centre)
        require(all(math.isclose(node[k],expected[k],rel_tol=0,abs_tol=1e-9)
            for k in ('latitude','longitude','distance_to_centroid_km','distance_to_gauge_km')),
            'Candidate coordinates or frozen geometric ranking changed')
        area=node['overlap_area_m2'];weight=node['basin_area_fraction']
        require(type(area) in (int,float) and math.isfinite(area) and area>=0
            and type(weight) in (int,float) and math.isfinite(weight) and 0<=weight<=1
            and node['positive_area_overlap'] is (area>0)
            and math.isclose(weight,area/plan['basin_LAEA_area_m2'],rel_tol=1e-12,abs_tol=1e-14),
            'Invalid fixed partition weights')
    require(math.isclose(math.fsum(node['basin_area_fraction'] for node in nodes),1.,rel_tol=0,abs_tol=AREA_RELATIVE_TOLERANCE)
        and plan.get('partition_check',{}).get('complete') is True,'Incomplete fixed basin partition')
    start=datetime.fromisoformat(DAYS[dataset]).replace(tzinfo=timezone.utc)
    require(plan.get('probe_valid_UTC')==[start.isoformat(),(start+timedelta(hours=6)).isoformat()],
            'Preregistered sample dates changed')
    return plan


def _body(record):
    path=Path(record['path']);require(type(record.get('bytes')) is int and 20<=record['bytes']<=4*1024**2
        and path.stat().st_size==record['bytes'],'Bounded retained native body required')
    raw=path.read_bytes();require(hashlib.sha256(raw).hexdigest()==record['sha256'],'Retained native body changed')
    return raw


def classify_soil_samples(plan, retained_file_records):
    """Read bitmap evidence and values; selection never depends on values."""
    validate_plan(plan)
    dataset=plan['dataset'];sources=[];samples=[];total=0;seen=set()
    expected_times=set(plan['probe_valid_UTC'])
    for record in retained_file_records:
        evidence=record.get('body',record);raw=_body(evidence);total+=len(raw)
        require(total<=8*1024**2,'Sample source bodies exceed 8MiB');sources.append(evidence)
        for message in fixed.inspector.split_messages(raw):
            snapshot=fixed._snapshot(message,dataset,values=True);h=snapshot['headers']
            require((h.get('discipline'),h.get('parameterCategory'),h.get('parameterNumber'))==(2,0,192),
                    'Sample is not native volumetric SOILW')
            top,bottom=native._depth(h)
            require(math.isclose(top,0,abs_tol=1e-12) and math.isclose(bottom,.1,abs_tol=1e-12)
                and native._normalized_units(h.get('units')) in {'m3m-3','fraction','proportion','~','numeric','1'},
                'Sample soil depth or units differ')
            time=native.native_time(h)
            require(time['operator']=='instantaneous' and time['time_role']=='forecast'
                and time['start_utc']==time['end_utc'] and time['end_utc'] in expected_times
                and native._stamp(time['end_utc'])-native._stamp(time['reference_utc'])==timedelta(hours=6),
                'Sample differs from the declared valid00/06 six-hour soil products')
            require(time['end_utc'] not in seen,'Duplicate sampled valid time');seen.add(time['end_utc'])
            values={}
            for i,node in enumerate(snapshot['global_ids']):
                bitmap=snapshot['bitmap'][i];value=None if bitmap==0 else snapshot['values'][i]
                values[node]={'bitmap':bitmap,'value':value,'value_valid':value is not None
                    and math.isfinite(value) and 0<=value<=1}
            samples.append({'message_sha256':snapshot['message_sha256'],'valid_utc':time['end_utc'],
                'native_time':time,'headers':h,'global_values':values})
    require(seen==expected_times and len(samples)==2,'Exactly the two preregistered soil bitmap samples are required')
    samples.sort(key=lambda row:row['valid_utc']);rows=[]
    for node in plan['candidates']:
        key=(node['global_row'],node['global_column'])
        rows.append({'global_row':key[0],'global_column':key[1], 'samples':[
            {'message_sha256':sample['message_sha256'],'valid_utc':sample['valid_utc'],
             **sample['global_values'].get(key,{'bitmap':None,'value':None,'value_valid':False})}
            for sample in samples]})
    return {'kind':'cfs_upstream_sampled_soil_bitmap_classification','plan_sha256':digest(plan),
        'dataset':dataset,'source_files':sources,'sample_message_sha256':[s['message_sha256'] for s in samples],
        'sample_native_time':[s['native_time'] for s in samples], 'candidates':rows,
        'eligibility_basis':'two_retained_native_bitmaps_not_a_static_land_mask',
        'soil_values_used_for_ranking':False,'source_adopted':False,'network_requests':0}


def rank(plan, mask_data):
    validate_plan(plan)
    require(mask_data.get('kind')=='cfs_upstream_sampled_soil_bitmap_classification'
        and mask_data.get('plan_sha256')==digest(plan) and mask_data.get('dataset')==plan['dataset'],
        'Classification differs from the frozen geometry plan')
    samples=mask_data.get('sample_message_sha256',[])
    require(len(samples)==len(set(samples))==2,'Two distinct sampled native messages required')
    raw={ (row['global_row'],row['global_column']):row for row in mask_data['candidates'] }
    require(len(raw)==len(mask_data['candidates']) and set(raw)=={
        (node['global_row'],node['global_column']) for node in plan['candidates']},'Incomplete/duplicate candidate bitmap domain')
    ranked=[]
    for node in plan['candidates']:
        row=raw[(node['global_row'],node['global_column'])];observed=row.get('samples',[])
        require(len(observed)==2 and [v.get('message_sha256') for v in observed]==samples,
                'Candidate sample identities differ')
        require(all(v.get('bitmap') is None or type(v['bitmap']) is int and v['bitmap'] in (0,1)
                    for v in observed),'Invalid native bitmap value')
        for value in observed:
            observed_value=value.get('value')
            valid=(value.get('bitmap')==1 and type(observed_value) in (int,float)
                   and math.isfinite(observed_value) and 0<=observed_value<=1)
            require(value.get('value_valid') is valid,'Candidate physical-value diagnostic changed')
        support='UNKNOWN' if any(v.get('bitmap') is None for v in observed) else (
            'SUPPORTED' if all(v['bitmap']==1 for v in observed) else 'MASKED')
        ranked.append({**node,'sampled_soil_support':support,'samples':observed})
    ranked.sort(key=lambda node:(node['distance_to_centroid_km'],node['global_row'],node['global_column']))
    partition=[node for node in ranked if node['positive_area_overlap']]
    unknown=any(node['sampled_soil_support']=='UNKNOWN' for node in partition)
    eligible=[node for node in partition if node['sampled_soil_support']=='SUPPORTED']
    selected=None if unknown or not eligible else eligible[0]
    all_supported=bool(partition) and all(node['sampled_soil_support']=='SUPPORTED' for node in partition)
    all_values=all(v.get('value_valid') is True for node in partition for v in node['samples'])
    missing_weight=math.fsum(node['basin_area_fraction'] for node in partition if node['sampled_soil_support']!='SUPPORTED')
    proxies=[]
    if all_supported and all_values:
        for i,message_hash in enumerate(samples):
            value=math.fsum(node['basin_area_fraction']*node['samples'][i]['value'] for node in partition)
            with localcontext() as context:
                context.prec=50
                independent=float(sum((Decimal(str(node['basin_area_fraction']))*
                    Decimal(str(node['samples'][i]['value'])) for node in partition),Decimal(0)))
            require(math.isclose(value,independent,rel_tol=1e-12,abs_tol=1e-12),'Independent weighted-point arithmetic differs')
            proxies.append({'message_sha256':message_hash,'weighted_point_proxy_m3_m3':value})
    return {'kind':'cfs_upstream_sampled_spatial_comparison','dataset':plan['dataset'],
        'plan_sha256':digest(plan),'ranking_frozen_before_soil_values':True,'ranked_candidates':ranked,
        'status':'BLOCKED_INCOMPLETE_MASK_DOMAIN' if unknown else 'NO_SUPPORTED_OVERLAP_NODE' if selected is None
            else 'POINT_SELECTED_FOR_REVIEW',
        'selected_point':selected,'selected_point_values_qualified':selected is not None
            and all(v.get('value_valid') is True for v in selected['samples']),
        'basin_summary_support_eligible':all_supported,'basin_summary_numeric_eligible':all_supported and all_values,
        'missing_basin_weight_fraction':missing_weight,'weights_renormalized':False,
        'basin_weighted_point_diagnostics':proxies,
        'summary_interpretation':'approximate_midpoint_LAEA_weighted_native_points_not_model_cell_or_basin_means',
        'static_soil_mask_qualified':False,'source_adopted':False,'network_requests':0,'model_fits_started':0}


def build_spatial_result(plans, classifications):
    require(len(plans)==len(classifications)==2 and {p['dataset'] for p in plans}==set(DAYS)
            and {m['dataset'] for m in classifications}==set(DAYS),'Two distinct cohort plans/classifications required')
    by_dataset={item['dataset']:item for item in classifications}
    reports=[rank(plan,by_dataset[plan['dataset']]) for plan in plans]
    return {'kind':'cfs_upstream_two_cohort_SOIL_comparison','reports':reports,
        'all_points_selected_for_review':all(row['selected_point'] is not None for row in reports),
        'PPT_and_GEFS_changed':False,'source_adopted':False,'model_fits_started':0,'network_requests':0}
