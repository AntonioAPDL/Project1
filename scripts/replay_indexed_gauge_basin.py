#!/usr/bin/env python3
"""Independent native/ledger/geometry replay; no producer assessment or HTTP."""
import argparse
from datetime import datetime
import gzip
import hashlib
import json
import math
from pathlib import Path

URL='https://api.water.usgs.gov/nldi/pygeoapi/processes/nldi-splitcatchment/execution?f=json'
POINT=[-122.07206598651383,37.04449687040729]
INPUTS=[dict(id=k,type='text/plain',value=v) for k,v in (
    ('lat','37.04449687040729'),('lon','-122.07206598651383'),('upstream','true'),('simplified','false'))]
REQUEST=json.dumps(dict(inputs=INPUTS),separators=(',',':'),allow_nan=False).encode()


def require(ok,message):
    if not ok:raise ValueError(message)


def identity(path):
    p=Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=1024**2,'Bound regular input required')
    raw=p.read_bytes()
    return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read_ref(ref):
    require(identity(ref['path'])==ref,'Independent input identity mismatch')
    return Path(ref['path']).read_bytes()


def reconstruct_ledger(path):
    raw=Path(path).read_bytes()
    require(len(raw)<=32*1024 and raw.endswith(b'\n'),'Bound complete ledger required')
    totals=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
    active=False;headers=None;status=None
    for line in raw.splitlines():
        row=json.loads(line);event=row['event']
        if event=='request':
            require(not active and totals['attempts']==0 and row['method']=='POST' and row['url']==URL,
                    'Independent exact one-POST scope differs')
            require(row['request_body_sha256']==hashlib.sha256(REQUEST).hexdigest()
                and row['request_body_bytes']==len(REQUEST)
                and row['body_wire_reservation']==1024**2 and row['header_reservation']==16384,
                'Independent body or reservation differs')
            totals['attempts']+=1;active=True
        elif event=='wire_charge':
            require(active and row['part'] in ('header','body'),'Unowned charge')
            a,b=row['observed_bytes'],row['uncertain_bytes']
            require(type(a) is int and type(b) is int and min(a,b)>=0,'Invalid integer charge')
            part=row['part'];totals[part]+=a+b;totals['uncertain_'+part]+=b
            require(totals[part]<=(16384 if part=='header' else 1024**2),'Charge cap differs')
        elif event=='response_headers':
            require(active and headers is None and row['url']==URL,'Repeated or unowned headers')
            headers=row['headers'];status=row['status']
        elif event=='request_settled':
            require(active and row['url']==URL,'Unowned settlement')
            require([row[k] for k in ('cumulative_body_wire_bytes','cumulative_header_bytes',
                'uncertain_body_bytes','uncertain_header_bytes')]==[totals[k] for k in
                ('body','header','uncertain_body','uncertain_header')],'Independent settlement mismatch')
            active=False
        else:raise ValueError('Unknown native ledger event')
    require(not active and totals['attempts']==1,'Unsettled or missing request')
    return totals,status,headers


def close(a,b):
    # Floating arithmetic replay tolerance, not a physical area/distance criterion.
    return abs(a-b)<=32*max(math.ulp(a),math.ulp(b))


def replay(receipt_path):
    from pyproj import CRS,Geod,Transformer
    from shapely.geometry import Point,shape,box
    from shapely.ops import transform
    receipt=json.loads(Path(receipt_path).read_bytes())
    p=json.loads(read_ref(receipt['plan']));a=json.loads(read_ref(receipt['authorization']))
    require(a['plan']==receipt['plan'] and a['source_bindings']==p['source_bindings'], 'Authority/plan binding differs')
    for ref in p['source_bindings']:read_ref(ref)
    require(p['url']==URL and p['method']=='POST' and p['indexed_lon_lat']==POINT
        and p['request_body_utf8'].encode()==REQUEST and p['request_body_sha256']==hashlib.sha256(REQUEST).hexdigest(),
        'Independent selector differs')
    require(datetime.fromisoformat(receipt['started_utc'])<datetime.fromisoformat(a['expires_utc']),
        'Request started outside authority')
    read_ref(receipt['accounting']['ledger'])
    costs,status,headers=reconstruct_ledger(receipt['accounting']['ledger']['path'])
    require(costs==receipt['costs']==receipt['accounting']['costs'],'Independent counters differ')
    require(receipt['composite_december10_exposure']=={k:p['prior']['costs'][k]+costs[k] for k in costs},
        'Independent old-plus-new subtotal differs')
    require(all(receipt[k] is False for k in ('source_adopted','historical_edition_certified',
        'historical_publication_certified','production_weights_authorized','fitting_authorized'))
        and receipt['model_fits_started']==0,'Scientific authority escalated')
    require(receipt['full_native_response_retained'],'Complete native response required for native replay')
    packed=read_ref(receipt['native_response']);raw=gzip.decompress(packed)
    require(len(raw)<=1024**2 and len(raw)==receipt['native_body_bytes']
        and hashlib.sha256(raw).hexdigest()==receipt['native_body_sha256'],'Native hash/size differs')
    require(status==receipt['response_status'],'Native response status differs')
    result=dict(kind='independent_indexed_basin_replay_v1',status='PASS',
        native_receipt=identity(receipt_path),costs=costs,
        native_response_sha256=hashlib.sha256(raw).hexdigest(),network_requests=0,
        model_fits_started=0,source_adopted=False,gauge_specific_boundary_qualified=False)
    if receipt['status']=='HOLD':
        require('assessment' not in receipt,'HOLD unexpectedly contains complete scientific assessment')
        result.update(scientific_scope='CAPTURE_AND_COST_REPLAY_ONLY_SCIENTIFIC_RESULT_HELD',
            held_reason=receipt.get('error'))
        try:
            payload=json.loads(raw)
            result['native_feature_roles']=[f.get('id') for f in payload.get('features',[])]
        except (ValueError,AttributeError,TypeError):
            result['native_feature_roles']=None
        return result
    require(status==200 and not headers.get('Location') and not headers.get('Retry-After'),
        'Invalid scientific HTTP scope')
    payload=json.loads(raw);rows=payload['features'];roles=[f.get('id') for f in rows]
    require(payload['type']=='FeatureCollection' and len(roles)==len(set(roles))
        and {'catchment','drainageBasin'}<=set(roles)
        and set(roles)<={'catchment','splitCatchment','drainageBasin'},'Independent semantic roles differ')
    require(payload.get('crs') in (None,{'type':'name','properties':{'name':'urn:ogc:def:crs:OGC:1.3:CRS84'}})
        and not any(link.get('rel')=='next' for link in payload.get('links',[])), 'Independent CRS/pagination differs')
    features={f['id']:f for f in rows}
    require(str(features['catchment']['properties']['catchmentID'])=='17682474','Independent local COMID differs')
    geoms={k:shape(v['geometry']) for k,v in features.items()}
    require(all(g.is_valid and not g.is_empty and not g.has_z and g.geom_type in ('Polygon','MultiPolygon')
        for g in geoms.values()),'Independent geometry validity differs')
    require(all(-123<g.bounds[0]<g.bounds[2]<-121 and 36<g.bounds[1]<g.bounds[3]<38
        for g in geoms.values()), 'Independent coordinate region/order differs')
    transform_to=Transformer.from_crs('EPSG:4326',CRS.from_proj4(
        '+proj=laea +lat_0=37.04449687040729 +lon_0=-122.07206598651383 +datum=WGS84 +units=m'),always_xy=True)
    metric={k:transform(transform_to.transform,g) for k,g in geoms.items()}
    reported=receipt['assessment'];geod=Geod(ellps='WGS84')
    independent={}
    for role,g in geoms.items():
        polygons=list(g.geoms) if g.geom_type=='MultiPolygon' else [g]
        area=0.0
        for polygon in polygons:
            x,y=polygon.exterior.xy;value=abs(geod.polygon_area_perimeter(x,y)[0])
            for ring in polygon.interiors:
                x,y=ring.xy;value-=abs(geod.polygon_area_perimeter(x,y)[0])
            area+=value
        actual=dict(parts=len(polygons),holes=sum(len(poly.interiors) for poly in polygons),
            projected_area_km2=metric[role].area/1e6,geodesic_area_km2=area/1e6)
        expected=reported['geometry'][role]
        require(actual['parts']==expected['parts'] and actual['holes']==expected['holes']
            and close(actual['projected_area_km2'],expected['projected_area_km2'])
            and close(actual['geodesic_area_km2'],expected['geodesic_area_km2']), 'Independent area/parts replay differs')
        independent[role]=actual
    d,c=metric['drainageBasin'],metric['catchment'];point=transform(transform_to.transform,Point(POINT))
    require(d.difference(c).area>0 and close(d.difference(c).area/1e6,reported['upstream_outside_local_km2']),
        'Independent outside-local support differs')
    require(d.covers(point)==reported['indexed_point_covered']
        and close(d.distance(point),reported['indexed_point_distance_to_polygon_m'])
        and close(d.boundary.distance(point),reported['indexed_point_distance_to_boundary_m']),
        'Independent point association differs')
    context=json.loads(read_ref(p['unsplit_context']))
    u=transform(transform_to.transform,shape(context['geometry']))
    require(close(d.difference(u).area/1e6,reported['full_minus_unsplit_context_km2'])
        and close(u.difference(d).area/1e6,reported['unsplit_context_minus_full_km2']),
        'Independent unsplit directional differences differ')
    retained=json.loads(read_ref(p['retained_atlas']))
    require(len(retained['candidates'])==len(reported['retained_atlas_comparison'])==81, 'Independent atlas count differs')
    for source,output in zip(retained['candidates'],reported['retained_atlas_comparison']):
        require([source['row'],source['column']]==[output['row'],output['column']] and output['selected'] is False,
            'Independent retained cell identity/selection differs')
        lon,lat=source['longitude'],source['latitude']
        footprint=transform(transform_to.transform,box(lon-.05,lat-.05,lon+.05,lat+.05))
        require(close(d.intersection(footprint).area/1e6,output['basin_intersection_km2'])
            and close(footprint.difference(d).area/1e6,output['footprint_minus_basin_km2'])
            and close(d.difference(footprint).area/1e6,output['basin_minus_footprint_km2']),
            'Independent81cell overlay differs')
    if 'splitCatchment' not in geoms:
        require(reported['decomposition']['status']=='NOT_EVALUABLE_OPTIONAL_LOCAL_SPLIT_ABSENT',
            'Optional local split incorrectly required')
    else:
        split=metric['splitCatchment'];composed=u.difference(c).union(split)
        actual=dict(split_outside_local_m2=split.difference(c).area,
            split_outside_full_m2=split.difference(d).area,
            full_minus_composed_m2=d.difference(composed).area,
            composed_minus_full_m2=composed.difference(d).area)
        require(all(close(value,reported['decomposition'][key]) for key,value in actual.items()),
            'Independent optional split decomposition differs')
    require(reported['decomposition']['exact_identity_asserted'] is False
        and reported['selected_product_cell'] is None,'Unproved edition or cell selected')
    result.update(scientific_scope='CURRENT_GEOMETRY_AND_81_RETAINED_CELLS_REPLAYED_PRODUCT_SOURCE_GATES_HELD',
        semantic_roles=roles,geometry=independent,indexed_point_covered=d.covers(point),atlas_cells=81)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=replay(args.receipt)
    raw=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(raw)<=32*1024,'Compact replay output exceeded')
    with args.output.open('xb') as stream:stream.write(raw)
    print(json.dumps(dict(status=result['status'],scope=result['scientific_scope']),sort_keys=True))


if __name__=='__main__':main()
