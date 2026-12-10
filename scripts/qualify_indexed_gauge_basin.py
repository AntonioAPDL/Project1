#!/usr/bin/env python3
"""One finite indexed-point split POST, followed by retained-only interpretation.

This captures current USGS geometry. It cannot certify a historical production
grid, adopt a product cell, change article results or authorize fitting.
"""
import argparse
from datetime import datetime, timezone, timedelta
import gzip
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlparse

import audit_retained_river_correspondence as atlas
import qualify_gauge_hydrolocation as previous
import qualify_usgs_modern_overlap as wire
import shared_release_resources as resources

ROOT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_shared_release_20261210_r01')
OLD = atlas.RUNTIME/'physical_input_readiness_20261210_r01'
URL = 'https://api.water.usgs.gov/nldi/pygeoapi/processes/nldi-splitcatchment/execution?f=json'
KIND = 'one_indexed_gauge_split_post_v1'
POINT = [-122.07206598651383, 37.04449687040729]
INPUTS = [dict(id=k, type='text/plain', value=v) for k,v in (
    ('lat', str(POINT[1])), ('lon', str(POINT[0])),
    ('upstream', 'true'), ('simplified', 'false'))]
REQUEST = json.dumps(dict(inputs=INPUTS), separators=(',', ':'), allow_nan=False).encode()
LIMITS = dict(attempts=1, body_wire_bytes=1024**2, header_bytes=16*1024,
              retained_bytes=512*1024, workers=1, execution_seconds=120)
MAX_LEDGER, MAX_GZIP, MAX_RECEIPT = 32*1024, 416*1024, 48*1024
FLAGS = dict(model_fits_started=0, article_changed=False,
    reference_results_modified=False, source_adopted=False,
    historical_edition_certified=False, historical_publication_certified=False,
    production_weights_authorized=False, full_history_acquisition_authorized=False,
    calibration_authorized=False, fitting_authorized=False)
ANCHORS = {
    'atlas/audit.json': 'd8482b0198dad32587be4554670196e239e29017c6330113bac7222062c32231',
}


def identity(path, maximum=1024**2):
    p=Path(path)
    atlas.require(p.is_file() and not p.is_symlink() and p.stat().st_size <= maximum,
                  'Bound regular evidence required')
    raw=p.read_bytes()
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(ref, maximum=1024**2):
    atlas.require(identity(ref['path'], maximum) == ref, 'Retained evidence identity changed')
    return Path(ref['path'])


def save_bytes(path, raw):
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(path)


def sources():
    return [identity(p) for p in (__file__, atlas.__file__, previous.__file__,
        previous.basin.__file__, resources.__file__, wire.__file__,
        wire.previous.__file__, wire.gauge.__file__, wire.quality.__file__)]


def prior():
    # Validate the complete existing December 10 subtotal without resetting it.
    receipt_path=OLD/'geography/hydrolocation_r01/receipt.json'
    ref=identity(receipt_path)
    receipt=json.loads(checked(ref).read_bytes())
    atlas.require(receipt['status']=='CURRENT_HYDROLOCATION_CAPTURED_ALL_SOURCE_GATES_HELD'
        and receipt['assessment']['indexed_lon_lat']==POINT
        and receipt['assessment']['comid']==17682474
        and receipt['assessment']['reachcode']=='18060015000026', 'Indexed anchor changed')
    costs=previous.replay_ledger(checked(receipt['accounting']['ledger']))['costs']
    atlas.require(costs==receipt['costs']==dict(attempts=1, body=726, header=882,
        uncertain_body=0, uncertain_header=0), 'Hydrolocation exposure changed')
    old=previous.prior()
    composite={k:old['costs'][k]+costs[k] for k in costs}
    atlas.require(composite==receipt['composite_december10_exposure'], 'Old composite changed')
    raw=gzip.decompress(checked(receipt['native_response']).read_bytes())
    atlas.require(hashlib.sha256(raw).hexdigest()==receipt['native_body_sha256'], 'Indexed native response changed')
    station=atlas.read(atlas.RUNTIME/'cfs_fixed_soil_20261208_r01/geography_sources/site.response')
    native=previous.assess(raw,200,{},station)
    atlas.require(native['indexed_lon_lat']==POINT, 'Indexed native coordinates changed')
    return dict(receipt=ref, ledger=receipt['accounting']['ledger'], costs=composite,
        prior_campaigns_retained_separately=True,
        scope='Existing December10 subtotal; earlier campaigns remain separate and unchanged')


def plan():
    a=identity(OLD/'atlas/audit.json')
    atlas.require(a['sha256']==ANCHORS['atlas/audit.json'], 'Retained atlas changed')
    context=identity(atlas.RUNTIME/'cfs_upstream_20261208_r01/basin_evidence.r03.json')
    atlas.require(context['sha256']==atlas.ANCHORS['cfs_upstream_20261208_r01/basin_evidence.r03.json'],
                  'Unsplit geometry anchor changed')
    schema=identity(atlas.RUNTIME/'cfs_upstream_20261208_r01/process_schema/split_process_schema.response')
    atlas.require(schema['sha256']==previous.SCHEMA_SHA, 'Retained process schema changed')
    return dict(kind=KIND, method='POST', url=URL, request_body_utf8=REQUEST.decode(),
        request_body_sha256=hashlib.sha256(REQUEST).hexdigest(), request_body_bytes=len(REQUEST),
        limits=LIMITS, source_bindings=sources(), indexed_lon_lat=POINT,
        comid=17682474, reachcode='18060015000026', prior=prior(),
        retained_atlas=a, unsplit_context=context, process_schema=schema,
        output=str(ROOT/'geography/indexed_split_r01'),
        redirects=False, retries=False, asynchronous_followup=False,
        response_roles='catchment and drainageBasin required; splitCatchment optional by native schema',
        **FLAGS)


def make_authority(plan_path, expires_utc=None):
    p=json.loads(Path(plan_path).read_bytes())
    atlas.require(p==plan(), 'Reviewed indexed plan changed')
    return dict(kind=KIND, root_review_approved=True, plan=identity(plan_path),
        source_bindings=sources(), limits=LIMITS, output=p['output'],
        created_utc=datetime.now(timezone.utc).isoformat(),
        expires_utc=expires_utc or (datetime.now(timezone.utc)+timedelta(hours=1)).isoformat(),
        owner_instruction='Implement preparation, launch and monitor; authority for important preparation decisions',
        **FLAGS)


def request_once(budget, connection_factory=None):
    atlas.require(budget['attempts']==0 and time.monotonic()<budget['deadline'],
                  'Single attempt or finite clock exhausted')
    parsed=urlparse(URL)
    atlas.require(parsed.scheme=='https' and parsed.netloc=='api.water.usgs.gov'
        and parsed.path=='/nldi/pygeoapi/processes/nldi-splitcatchment/execution'
        and parsed.query=='f=json', 'Exact endpoint required')
    budget['attempts']=1
    budget['event']('request', method='POST', url=URL,
        request_body_sha256=hashlib.sha256(REQUEST).hexdigest(), request_body_bytes=len(REQUEST),
        body_wire_reservation=LIMITS['body_wire_bytes'], header_reservation=LIMITS['header_bytes'])
    connection=response=reader=None
    clean=header_complete=False
    try:
        def response_class(sock, **kwargs):
            class UnbufferedSocket:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(UnbufferedSocket(),**kwargs)
            original=obj.begin
            def begin():
                nonlocal reader,header_complete
                reader=wire.WireReader(obj.fp,budget,LIMITS['body_wire_bytes'],sock)
                obj.fp=reader
                try:
                    result=original();header_complete=True;return result
                finally:reader.header=False
            obj.begin=begin
            return obj
        connection=(connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(30,max(.001,budget['deadline']-time.monotonic())),
            context=ssl.create_default_context())
        connection.response_class=response_class
        if callable(getattr(connection,'connect',None)):connection.connect()
        atlas.require(time.monotonic()<budget['deadline'], 'Execution clock exhausted after connect; no POST sent')
        connection.request('POST',parsed.path+'?'+parsed.query,body=REQUEST,headers={
            'Content-Type':'application/json', 'Accept':'application/geo+json, application/json',
            'Accept-Encoding':'identity','Connection':'close',
            'User-Agent':'Project1-finite-indexed-gauge-basin/1.0'})
        response=connection.getresponse();headers=dict(response.headers)
        budget['event']('response_headers',url=URL,status=response.status,headers=headers)
        atlas.require(response.headers.get('Content-Encoding') in (None,'','identity'), 'Encoded response refused')
        atlas.require(all(len(response.headers.get_all(k,[]))<=1 for k in
            ('Content-Length','Transfer-Encoding','Content-Encoding','Location')), 'Ambiguous framing headers')
        transfer,declared=response.headers.get('Transfer-Encoding'),response.headers.get('Content-Length')
        atlas.require(transfer in (None,'chunked') and not(transfer and declared), 'Ambiguous or unsupported framing')
        atlas.require(declared is None or declared.isdecimal() and 0<=int(declared)<=LIMITS['body_wire_bytes'], 'Declared response exceeds cap')
        body=bytearray()
        while True:
            atlas.require(time.monotonic()<budget['deadline'], 'Finite execution clock exhausted')
            raw=response.read(16384)
            if not raw:break
            body.extend(raw)
        atlas.require(declared is None or int(declared)==len(body), 'Truncated declared body')
        clean=True
        return bytes(body),headers,response.status
    finally:
        try:
            if not clean:
                rest=max(0,LIMITS['body_wire_bytes']-budget['body'])
                budget['body']+=rest;budget['uncertain_body']+=rest
                if rest:budget['event']('wire_charge',part='body',observed_bytes=0,uncertain_bytes=rest)
            if not header_complete:
                rest=max(0,LIMITS['header_bytes']-budget['header'])
                budget['header']+=rest;budget['uncertain_header']+=rest
                if rest:budget['event']('wire_charge',part='header',observed_bytes=0,uncertain_bytes=rest)
            budget['event']('request_settled',url=URL,cumulative_body_wire_bytes=budget['body'],
                cumulative_header_bytes=budget['header'],uncertain_body_bytes=budget['uncertain_body'],
                uncertain_header_bytes=budget['uncertain_header'])
        finally:
            if response:response.close()
            if connection:connection.close()


def replay_ledger(path):
    raw=Path(path).read_bytes()
    atlas.require(len(raw)<=MAX_LEDGER and (not raw or raw.endswith(b'\n')), 'Incomplete or oversized durable ledger')
    costs=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
    active=seen_headers=False
    for line in raw.splitlines():
        row=json.loads(line);event=row['event']
        if event=='request':
            atlas.require(not active and costs['attempts']==0 and row['method']=='POST' and row['url']==URL
                and row['request_body_sha256']==hashlib.sha256(REQUEST).hexdigest()
                and row['request_body_bytes']==len(REQUEST)
                and row['body_wire_reservation']==LIMITS['body_wire_bytes']
                and row['header_reservation']==LIMITS['header_bytes'], 'Unqualified or repeated request')
            active=True;costs['attempts']=1
        elif event=='wire_charge':
            atlas.require(active and row['part'] in ('body','header'), 'Unowned wire charge')
            a,b,part=row['observed_bytes'],row['uncertain_bytes'],row['part']
            atlas.require(type(a) is int and type(b) is int and min(a,b)>=0, 'Invalid wire amount')
            costs[part]+=a+b;costs['uncertain_'+part]+=b
            atlas.require(costs[part]<=LIMITS['header_bytes' if part=='header' else 'body_wire_bytes'], 'Wire cap exceeded')
        elif event=='response_headers':
            atlas.require(active and not seen_headers and row['url']==URL, 'Unowned response headers')
            seen_headers=True
        elif event=='request_settled':
            atlas.require(active and row['url']==URL and
                all(row[external]==costs[internal] for external,internal in (
                    ('cumulative_body_wire_bytes','body'),('cumulative_header_bytes','header'),
                    ('uncertain_body_bytes','uncertain_body'),('uncertain_header_bytes','uncertain_header'))),
                'Durable settlement differs')
            active=False
        else:raise ValueError('Unknown durable ledger event')
    atlas.require(not active, 'Durable request remains open')
    return dict(status='SETTLED',costs=costs,ledger=identity(path))


def geometry_summary(geom, project):
    from pyproj import Geod
    from shapely.geometry.polygon import orient
    from shapely.ops import transform
    metric=transform(project.transform,geom)
    polygons=list(geom.geoms) if geom.geom_type=='MultiPolygon' else [geom]
    return dict(geometry_type=geom.geom_type, valid=geom.is_valid, parts=len(polygons),
        holes=sum(len(p.interiors) for p in polygons), bounds=list(geom.bounds),
        projected_area_km2=metric.area/1e6,
        geodesic_area_km2=sum(abs(Geod(ellps='WGS84').geometry_area_perimeter(
            orient(polygon,sign=1.0))[0]) for polygon in polygons)/1e6)


def assess(raw,status,headers,context,retained_atlas):
    from pyproj import CRS,Transformer
    from shapely.geometry import Point,shape,box
    from shapely.ops import transform
    import pyproj
    import shapely
    atlas.require(status==200 and not headers.get('Location') and not headers.get('Retry-After'),
                  'Unsuccessful, redirected or limited response retained; no retry')
    data=json.loads(raw)
    atlas.require(data.get('type')=='FeatureCollection' and isinstance(data.get('features'),list),
                  'GeoJSON FeatureCollection required')
    atlas.require(data.get('crs') in (None,{'type':'name','properties':{'name':'urn:ogc:def:crs:OGC:1.3:CRS84'}}),
                  'Unsupported GeoJSON CRS')
    atlas.require(not any(x.get('rel')=='next' for x in data.get('links',[])), 'Pagination refused')
    features=data['features'];roles=[f.get('id') for f in features]
    atlas.require(len(roles)==len(set(roles)) and set(roles)<= {'catchment','splitCatchment','drainageBasin'},
                  'Unique known semantic roles required')
    atlas.require({'catchment','drainageBasin'}<=set(roles),
                  'Full drainageBasin and local catchment required; local split alone is insufficient')
    native={f['id']:f for f in features}
    atlas.require(all(f.get('type')=='Feature' and isinstance(f.get('properties'),dict) for f in features),
                  'GeoJSON features with native properties required')
    comid=native['catchment']['properties'].get('catchmentID')
    atlas.require(type(comid) is int and comid==17682474 or type(comid) is str and comid=='17682474',
                  'Returned local catchment must match registered COMID')
    geometries={k:shape(f['geometry']) for k,f in native.items()}
    for geom in geometries.values():
        atlas.require(geom.geom_type in ('Polygon','MultiPolygon') and not geom.is_empty and geom.is_valid
            and not geom.has_z and all(math.isfinite(x) for x in geom.bounds), 'Finite valid two-dimensional polygon required; no repair')
        atlas.require(-123<geom.bounds[0]<geom.bounds[2]<-121 and 36<geom.bounds[1]<geom.bounds[3]<38,
                      'Coordinates outside fixed gauge region or coordinate order reversed')
    project=Transformer.from_crs('EPSG:4326',CRS.from_proj4(
        '+proj=laea +lat_0=37.04449687040729 +lon_0=-122.07206598651383 +datum=WGS84 +units=m'),always_xy=True)
    metric={k:transform(project.transform,v) for k,v in geometries.items()}
    c,d=metric['catchment'],metric['drainageBasin']
    upstream=d.difference(c).area
    atlas.require(upstream>0, 'Full upstream support outside local catchment required')
    gauge=Point(POINT);gauge_metric=transform(project.transform,gauge)
    u=transform(project.transform,shape(context['geometry']))
    decomposition=dict(status='NOT_EVALUABLE_OPTIONAL_LOCAL_SPLIT_ABSENT',
        same_numerical_edition_demonstrated=False,exact_identity_asserted=False)
    if 'splitCatchment' in metric:
        s=metric['splitCatchment'];composed=u.difference(c).union(s)
        decomposition.update(status='DIAGNOSTIC_DIFFERENT_CAPTURE_EDITION_UNPROVEN',
            split_outside_local_m2=s.difference(c).area, split_outside_full_m2=s.difference(d).area,
            full_minus_composed_m2=d.difference(composed).area,
            composed_minus_full_m2=composed.difference(d).area)
    cells=[]
    atlas.require(len(retained_atlas['candidates'])==81 and
        retained_atlas['status']=='OFFLINE_ATLAS_VERIFIED_PHYSICAL_CORRESPONDENCE_HELD', 'Retained81cell atlas required')
    for cell in retained_atlas['candidates']:
        lon,lat=cell['longitude'],cell['latitude']
        footprint=transform(project.transform,box(lon-.05,lat-.05,lon+.05,lat+.05))
        cells.append(dict(row=cell['row'],column=cell['column'],latitude=lat,longitude=lon,
            native_upstream_area_km2=cell['upstream_area_km2'],native_ldd=cell['ldd'],
            upstream_status=cell['routing']['upstream_status'] if cell['routing'] else 'NATIVE_MISSING',
            gauge_reach_anchor_in_footprint=cell['intersects_gauge_reach_anchor'],
            basin_intersection_km2=d.intersection(footprint).area/1e6,
            footprint_minus_basin_km2=footprint.difference(d).area/1e6,
            basin_minus_footprint_km2=d.difference(footprint).area/1e6,
            selected=False))
    return dict(status='CURRENT_FULL_UPSTREAM_POLYGON_CAPTURED_OUTLET_AND_PRODUCT_CORRESPONDENCE_REQUIRE_REVIEW',
        returned_roles=roles, optional_split_returned='splitCatchment' in native,
        local_catchmentID=comid, indexed_lon_lat=POINT,
        geometry={k:geometry_summary(v,project) for k,v in geometries.items()},
        upstream_outside_local_km2=upstream/1e6,
        full_minus_unsplit_context_km2=d.difference(u).area/1e6,
        unsplit_context_minus_full_km2=u.difference(d).area/1e6,
        indexed_point_covered=d.covers(gauge_metric),
        indexed_point_distance_to_polygon_m=d.distance(gauge_metric),
        indexed_point_distance_to_boundary_m=d.boundary.distance(gauge_metric),
        decomposition=decomposition,
        precision=dict(encoding='GeoJSON JSON numbers decoded to binary64',
            provider_quantization_or_same_edition_tolerance_declared=False,
            arbitrary_area_or_distance_acceptance_threshold_used=False,
            geometry_repaired=False),
        retained_atlas_comparison=cells, selected_product_cell=None,
        native_missing_values_not_classified_as_ocean=True,
        current_geometry_not_historical_production_mapping=True,
        gauge_specific_boundary_qualified=False,
        environment=dict(pyproj=pyproj.__version__,shapely=shapely.__version__),**FLAGS)


def execute(plan_path,authorization_path,transport=request_once):
    p=json.loads(Path(plan_path).read_bytes());a=json.loads(Path(authorization_path).read_bytes())
    atlas.require(p==plan(), 'Exact reviewed indexed plan changed')
    atlas.require(a.get('kind')==KIND and a.get('root_review_approved') is True
        and a.get('plan')==identity(plan_path) and a.get('source_bindings')==sources()
        and a.get('limits')==LIMITS and a.get('output')==p['output']
        and all(a.get(k)==v for k,v in FLAGS.items()), 'Exact indexed POST approval required')
    expiry=datetime.fromisoformat(a['expires_utc'])
    atlas.require(expiry.tzinfo and datetime.now(timezone.utc)<expiry, 'Indexed POST authority expired')
    out=Path(p['output'])
    atlas.require(out==ROOT/'geography/indexed_split_r01' and not out.exists(), 'Exclusive one-attempt output required')
    with resources.packet_lock():
        resources.guard(LIMITS['retained_bytes'],packet='geography')
        out.mkdir(parents=True)
        save_bytes(out/'authorization_used.json',atlas.encoded(dict(plan=identity(plan_path),authorization=identity(authorization_path))))
        save_bytes(out/'requests.jsonl',b'')
        def event(event,**fields):
            raw=atlas.encoded(dict(event=event,at_utc=datetime.now(timezone.utc).isoformat(),**fields))
            atlas.require((out/'requests.jsonl').stat().st_size+len(raw)<=MAX_LEDGER, 'Durable ledger limit reached')
            with (out/'requests.jsonl').open('ab') as stream:
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
        budget=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0,event=event,
            deadline=time.monotonic()+min(120,max(0,(expiry-datetime.now(timezone.utc)).total_seconds())))
        r=dict(kind=KIND,status='HOLD',plan=identity(plan_path),authorization=identity(authorization_path),
            prior=p['prior'],limits=LIMITS,full_native_response_retained=False,
            started_utc=datetime.now(timezone.utc).isoformat(),**FLAGS)
        try:
            raw,headers,status=transport(budget)
            r.update(response_status=status,response_headers=headers,native_body_bytes=len(raw),
                native_body_sha256=hashlib.sha256(raw).hexdigest())
            packed=gzip.compress(raw,mtime=0)
            if len(packed)>MAX_GZIP:
                r['diagnostic_prefix']=save_bytes(out/'response.prefix.bin',raw[:4096])
                raise ValueError('Complete native gzip exceeds416KiB; no scientific interpretation')
            r.update(native_response=save_bytes(out/'response.json.gz',packed),full_native_response_retained=True)
            r['assessment']=assess(raw,status,headers,json.loads(checked(p['unsplit_context']).read_bytes()),
                json.loads(checked(p['retained_atlas']).read_bytes()))
            r['status']='CURRENT_FULL_BASIN_AND_RETAINED_ATLAS_DIAGNOSTIC_CAPTURED_SOURCE_GATES_HELD'
        except Exception as error:
            r['error']=dict(type=type(error).__name__,message=str(error)[:600])
        r.update(finished_utc=datetime.now(timezone.utc).isoformat(),costs={k:budget[k] for k in
            ('attempts','body','header','uncertain_body','uncertain_header')})
        try:
            r['accounting']=replay_ledger(out/'requests.jsonl')
            atlas.require(r['accounting']['costs']==r['costs'] and r['costs']['attempts']==1,
                          'Durable charges differ or no durable request')
            new=r['costs']
        except Exception as error:
            r.update(status='HOLD',accounting_error=str(error)[:400])
            new=dict(attempts=1,body=LIMITS['body_wire_bytes'],header=LIMITS['header_bytes'],
                uncertain_body=LIMITS['body_wire_bytes'],uncertain_header=LIMITS['header_bytes'])
            r['unsettled_cap_exposure']=new
        r['composite_december10_exposure']={k:p['prior']['costs'][k]+new[k] for k in new}
        encoded=atlas.encoded(r)
        atlas.require(len(encoded)<=MAX_RECEIPT, 'Bound final receipt exceeded')
        retained=sum(q.stat().st_size for q in out.iterdir() if q.is_file())
        atlas.require(retained+len(encoded)<=LIMITS['retained_bytes'], 'Packet retained cap exceeded')
        resources.guard(len(encoded),packet='geography')
        save_bytes(out/'receipt.json',encoded)
        resources.guard(packet='geography')
        return r


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('plan');p.add_argument('--output',type=Path,required=True)
    a=sub.add_parser('authority');a.add_argument('--plan',type=Path,required=True);a.add_argument('--output',type=Path,required=True)
    e=sub.add_parser('execute');e.add_argument('--plan',type=Path,required=True);e.add_argument('--authorization',type=Path,required=True)
    args=parser.parse_args()
    if args.mode=='plan':
        resources.save(args.output,plan());print(json.dumps(identity(args.output),sort_keys=True))
    elif args.mode=='authority':
        resources.save(args.output,make_authority(args.plan));print(json.dumps(identity(args.output),sort_keys=True))
    else:
        r=execute(args.plan,args.authorization)
        print(json.dumps(dict(status=r['status'],costs=r['costs'],error=r.get('error')),sort_keys=True))


if __name__=='__main__':main()
