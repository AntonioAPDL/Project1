#!/usr/bin/env python3
"""Offline qualification of a complete synchronous HTTP200 OGC job result.

The executed producer's conservative HOLD is immutable. A Location header on
this complete200 response is same-origin job metadata, never followed. This
narrow consumer validates that distinction before reusing pure geometry code.
Its separate replay function does not call any producer geometry assessment.
"""
import argparse
from datetime import datetime,timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID

import qualify_indexed_gauge_basin as producer
import replay_indexed_gauge_basin as capture_replay
import shared_release_resources as resources


def metadata(headers,status,raw):
    producer.atlas.require(status==200 and headers.get('Preference-Applied')=='wait'
        and not headers.get('Retry-After'), 'Complete synchronous200 wait response required')
    location=headers.get('Location')
    producer.atlas.require(type(location) is str, 'Native synchronous job Location required')
    url=urlparse(location);prefix='/nldi/pygeoapi/jobs/'
    producer.atlas.require(url.scheme=='https' and url.netloc=='api.water.usgs.gov'
        and url.path.startswith(prefix) and not url.query and not url.fragment,
        'Only exact same-origin job metadata allowed; no follow')
    value=url.path[len(prefix):]
    producer.atlas.require(str(UUID(value))==value, 'One canonical native job UUID required')
    producer.atlas.require(headers.get('Content-Type','').split(';')[0].strip() in
        ('application/json','application/geo+json') and headers.get('Content-Length')==str(len(raw)),
        'Complete declared JSON body required')
    payload=json.loads(raw)
    producer.atlas.require(payload.get('type')=='FeatureCollection' and isinstance(payload.get('features'),list),
        'Complete native FeatureCollection required')
    roles=[row.get('id') for row in payload['features']]
    producer.atlas.require(len(roles)==len(set(roles)) and {'catchment','drainageBasin'}<=set(roles)
        and set(roles)<={'catchment','splitCatchment','drainageBasin'}, 'Complete semantic full-basin result required')
    return dict(native_status=200,location=location,preference_applied='wait',
        disposition='SAME_ORIGIN_SYNCHRONOUS_JOB_METADATA_NOT_A_REDIRECT',
        redirects_followed=0,job_requests_sent=0,additional_network_requests=0)


def qualify(receipt_path):
    base=capture_replay.replay(receipt_path)
    r=json.loads(Path(receipt_path).read_bytes());p=json.loads(producer.checked(r['plan']).read_bytes())
    producer.atlas.require(r['status']=='HOLD' and r['error']['message']==
        'Unsuccessful, redirected or limited response retained; no retry', 'Only retained Location-HOLD scope allowed')
    raw=gzip.decompress(producer.checked(r['native_response']).read_bytes())
    interpretation=metadata(r['response_headers'],r['response_status'],raw)
    # Remove only the separately validated job metadata before invoking the
    # frozen pure geometry assessment; never change retained native headers.
    geometry_headers={k:v for k,v in r['response_headers'].items() if k!='Location'}
    assessment=producer.assess(raw,200,geometry_headers,
        json.loads(producer.checked(p['unsplit_context']).read_bytes()),
        json.loads(producer.checked(p['retained_atlas']).read_bytes()))
    return dict(kind='retained_synchronous_indexed_basin_qualification_v1',
        status='CURRENT_FULL_BASIN_CAPTURE_QUALIFIED_PRODUCT_EDITION_AND_GRID_GATES_HELD',
        recorded_utc=datetime.now(timezone.utc).isoformat(),original_receipt=producer.identity(receipt_path),
        original_status_preserved='HOLD',original_native_response=r['native_response'],
        original_ledger=r['accounting']['ledger'],capture_replay_status=base['status'],
        consumer_sources=[producer.identity(x) for x in (__file__,producer.__file__,capture_replay.__file__)],
        synchronous_job_metadata=interpretation,assessment=assessment,
        costs=r['costs'],composite_december10_exposure=r['composite_december10_exposure'],
        additional_network_requests=0,**producer.FLAGS)


def independent_replay(qualification_path):
    from pyproj import CRS,Geod,Transformer
    from shapely.geometry import shape,Point,box
    from shapely.ops import transform
    q=json.loads(Path(qualification_path).read_bytes())
    for ref in q['consumer_sources']:capture_replay.read_ref(ref)
    r=json.loads(capture_replay.read_ref(q['original_receipt']))
    p=json.loads(capture_replay.read_ref(r['plan']))
    base=capture_replay.replay(q['original_receipt']['path'])
    raw=gzip.decompress(capture_replay.read_ref(r['native_response']))
    # Deliberately independent transport interpretation, not metadata() above.
    headers=r['response_headers'];location=urlparse(headers['Location'])
    name=location.path.removeprefix('/nldi/pygeoapi/jobs/')
    capture_replay.require(r['response_status']==200 and headers.get('Preference-Applied')=='wait'
        and headers.get('Content-Length')==str(len(raw))
        and not headers.get('Retry-After') and location.scheme=='https'
        and location.netloc=='api.water.usgs.gov' and not location.query and not location.fragment
        and location.path=='/nldi/pygeoapi/jobs/'+str(UUID(name)), 'Independent synchronous metadata differs')
    capture_replay.require(q['synchronous_job_metadata']['location']==headers['Location']
        and q['synchronous_job_metadata']['redirects_followed']==0
        and q['synchronous_job_metadata']['job_requests_sent']==0
        and q['original_status_preserved']==r['status']=='HOLD', 'Native HOLD or no-follow interpretation changed')
    native=json.loads(raw);roles=[f.get('id') for f in native['features']]
    capture_replay.require(native['type']=='FeatureCollection' and len(roles)==len(set(roles))
        and {'catchment','drainageBasin'}<=set(roles)
        and set(roles)<={'catchment','splitCatchment','drainageBasin'}, 'Independent role schema differs')
    capture_replay.require(native.get('crs') in (None,{'type':'name','properties':{'name':'urn:ogc:def:crs:OGC:1.3:CRS84'}})
        and not any(x.get('rel')=='next' for x in native.get('links',[])), 'Independent CRS/pagination differs')
    features={f['id']:f for f in native['features']}
    capture_replay.require(str(features['catchment']['properties']['catchmentID'])=='17682474',
        'Independent local catchment differs')
    geometries={key:shape(value['geometry']) for key,value in features.items()}
    capture_replay.require(all(g.is_valid and not g.is_empty and not g.has_z and
        g.geom_type in ('Polygon','MultiPolygon') and -123<g.bounds[0]<g.bounds[2]<-121
        and 36<g.bounds[1]<g.bounds[3]<38 for g in geometries.values()), 'Independent native geometry differs')
    project=Transformer.from_crs('EPSG:4326',CRS.from_proj4(
        '+proj=laea +lat_0=37.04449687040729 +lon_0=-122.07206598651383 +datum=WGS84 +units=m'),always_xy=True)
    metric={key:transform(project.transform,g) for key,g in geometries.items()}
    geod=Geod(ellps='WGS84');report=q['assessment'];close=capture_replay.close
    for key,g in geometries.items():
        polygons=list(g.geoms) if g.geom_type=='MultiPolygon' else [g]
        area=0.0
        for polygon in polygons:
            x,y=polygon.exterior.xy;part=abs(geod.polygon_area_perimeter(x,y)[0])
            for ring in polygon.interiors:
                x,y=ring.xy;part-=abs(geod.polygon_area_perimeter(x,y)[0])
            area+=part
        expected=report['geometry'][key]
        capture_replay.require(expected['parts']==len(polygons)
            and expected['holes']==sum(len(poly.interiors) for poly in polygons)
            and close(expected['projected_area_km2'],metric[key].area/1e6)
            and close(expected['geodesic_area_km2'],area/1e6), 'Independent native areas differ')
    d,c=metric['drainageBasin'],metric['catchment'];point=transform(project.transform,Point(capture_replay.POINT))
    capture_replay.require(close(d.difference(c).area/1e6,report['upstream_outside_local_km2'])
        and d.difference(c).area>0 and report['indexed_point_covered']==d.covers(point)
        and close(report['indexed_point_distance_to_polygon_m'],d.distance(point))
        and close(report['indexed_point_distance_to_boundary_m'],d.boundary.distance(point)),
        'Independent point association or outside-local support differs')
    context=json.loads(capture_replay.read_ref(p['unsplit_context']))
    u=transform(project.transform,shape(context['geometry']))
    capture_replay.require(close(report['full_minus_unsplit_context_km2'],d.difference(u).area/1e6)
        and close(report['unsplit_context_minus_full_km2'],u.difference(d).area/1e6),
        'Independent directional old-context difference differs')
    if 'splitCatchment' in metric:
        s=metric['splitCatchment'];composed=u.difference(c).union(s)
        actual=dict(split_outside_local_m2=s.difference(c).area,split_outside_full_m2=s.difference(d).area,
            full_minus_composed_m2=d.difference(composed).area,composed_minus_full_m2=composed.difference(d).area)
        capture_replay.require(all(close(v,report['decomposition'][k]) for k,v in actual.items()),
            'Independent optional split decomposition differs')
    else:
        capture_replay.require(report['decomposition']['status']=='NOT_EVALUABLE_OPTIONAL_LOCAL_SPLIT_ABSENT',
            'Absent optional local split incorrectly interpreted')
    retained=json.loads(capture_replay.read_ref(p['retained_atlas']))
    cells=report['retained_atlas_comparison']
    capture_replay.require(len(retained['candidates'])==len(cells)==81,'Independent81cell count differs')
    for source,output in zip(retained['candidates'],cells):
        lon,lat=source['longitude'],source['latitude']
        footprint=transform(project.transform,box(lon-.05,lat-.05,lon+.05,lat+.05))
        capture_replay.require([source['row'],source['column']]==[output['row'],output['column']]
            and output['selected'] is False and output['native_upstream_area_km2']==source['upstream_area_km2']
            and output['native_ldd']==source['ldd']
            and close(output['basin_intersection_km2'],d.intersection(footprint).area/1e6)
            and close(output['footprint_minus_basin_km2'],footprint.difference(d).area/1e6)
            and close(output['basin_minus_footprint_km2'],d.difference(footprint).area/1e6),
            'Independent retained grid overlay differs')
    capture_replay.require(q['costs']==base['costs']==r['costs']
        and q['composite_december10_exposure']==r['composite_december10_exposure']
        and q['additional_network_requests']==0 and report['selected_product_cell'] is None
        and report['gauge_specific_boundary_qualified'] is False
        and all(q[k] is False for k in ('source_adopted','historical_edition_certified',
            'historical_publication_certified','production_weights_authorized','fitting_authorized')),
        'Independent cost, physical scope or scientific authority differs')
    return dict(kind='independent_retained_synchronous_basin_replay_v1',status='PASS',
        qualification=producer.identity(qualification_path),original_receipt=q['original_receipt'],
        semantic_roles=roles,atlas_cells=81,basin_area_km2=report['geometry']['drainageBasin']['geodesic_area_km2'],
        indexed_point_covered=d.covers(point),indexed_point_boundary_distance_m=d.boundary.distance(point),
        native_original_hold_preserved=True,costs=q['costs'],network_requests=0,
        source_adopted=False,production_grid_certified=False,model_fits_started=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('qualify');p.add_argument('--receipt',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    r=sub.add_parser('replay');r.add_argument('--qualification',type=Path,required=True);r.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=qualify(args.receipt) if args.mode=='qualify' else independent_replay(args.qualification)
    resources.save(args.output,result,packet='geography' if 'geography' in args.output.parts else 'control')
    print(json.dumps(dict(status=result['status'],network_requests=0),sort_keys=True))


if __name__=='__main__':main()
