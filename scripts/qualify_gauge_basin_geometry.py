#!/usr/bin/env python3
"""One explicitly authorized gauge-basin request; preserve before interpretation."""
import argparse
from datetime import datetime,timezone
import gzip
import hashlib
import http.client
import json
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlparse

import audit_retained_river_correspondence as atlas
import physical_input_resources as resources
import qualify_usgs_modern_overlap as wire

URL='https://api.water.usgs.gov/nldi/linked-data/nwissite/USGS-11160500/basin?f=json&simplified=false&splitCatchment=true'
KIND='one_gauge_split_basin_geometry_v1'
LIMITS=dict(attempts=1,body_wire_bytes=1024**2,header_bytes=16*1024,retained_bytes=512*1024,workers=1,execution_seconds=120)
FLAGS=dict(model_fits_started=0,article_changed=False,reference_results_modified=False,source_adopted=False,
           historical_edition_certified=False,historical_publication_certified=False,gauge_specific_boundary_qualified=False)


def sources():
    return [atlas.identity(p) for p in (__file__,atlas.__file__,resources.__file__,wire.__file__,
        wire.previous.__file__,wire.gauge.__file__,wire.quality.__file__)]


def plan():
    basin=atlas.identity(atlas.RUNTIME/'cfs_upstream_20261208_r01/basin_evidence.r03.json')
    atlas.require(basin['sha256']==atlas.ANCHORS['cfs_upstream_20261208_r01/basin_evidence.r03.json'],'Exact retained unsplit baseline required')
    return dict(kind=KIND,url=URL,method='GET',limits=LIMITS,source_bindings=sources(),
        output=str(resources.ROOT/'geography'),unsplit_context=basin,
        failed_prior_split_requests_retained=True,
        purpose='Separately authorized current geometry diagnostic after retained unsplit and failed split responses; no original allowance reset',
        redirects=False,retries=False,pagination=False,**FLAGS)


def request_once(budget,connection_factory=None):
    """Exact-host adapter using the already qualified finite wire reader."""
    atlas.require(budget['attempts']==0 and time.monotonic()<budget['deadline'],'Single attempt or finite clock exhausted')
    parsed=urlparse(URL)
    atlas.require(parsed.scheme=='https' and parsed.netloc=='api.water.usgs.gov' and parsed.path=='/nldi/linked-data/nwissite/USGS-11160500/basin','Exact gauge basin host/path required')
    budget['attempts']=1
    budget['event']('request',method='GET',url=URL,body_wire_reservation=LIMITS['body_wire_bytes'],header_reservation=LIMITS['header_bytes'])
    connection=response=reader=None;clean=header_complete=False
    try:
        def response_class(sock,**kwargs):
            class UnbufferedSocket:
                def makefile(self,mode):return sock.makefile(mode,buffering=0)
            obj=http.client.HTTPResponse(UnbufferedSocket(),**kwargs);original=obj.begin
            def begin():
                nonlocal reader,header_complete
                reader=wire.WireReader(obj.fp,budget,LIMITS['body_wire_bytes'],sock);obj.fp=reader
                try:
                    result=original();header_complete=True;return result
                finally:reader.header=False
            obj.begin=begin;return obj
        connection=(connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(30,max(.001,budget['deadline']-time.monotonic())),context=ssl.create_default_context())
        connection.response_class=response_class
        if callable(getattr(connection,'connect',None)):
            connection.connect()
        atlas.require(time.monotonic()<budget['deadline'],'Execution clock exhausted after connect; no GET sent')
        connection.request('GET',parsed.path+'?'+parsed.query,headers={'Accept':'application/geo+json, application/json','Accept-Encoding':'identity','Connection':'close','User-Agent':'Project1-finite-gauge-basin-diagnostic/1.0'})
        response=connection.getresponse();headers=dict(response.headers)
        budget['event']('response_headers',url=URL,status=response.status,headers=headers)
        atlas.require(response.headers.get('Content-Encoding') in (None,'','identity'),'Encoded response refused')
        atlas.require(all(len(response.headers.get_all(k,[]))<=1 for k in ('Content-Length','Transfer-Encoding','Content-Encoding','Location')),'Ambiguous framing headers')
        transfer,declared=response.headers.get('Transfer-Encoding'),response.headers.get('Content-Length')
        atlas.require(transfer in (None,'chunked') and not(transfer and declared),'Ambiguous or unsupported framing')
        atlas.require(declared is None or declared.isdecimal() and 0<=int(declared)<=LIMITS['body_wire_bytes'],'Declared response exceeds cap')
        body=bytearray()
        while True:
            atlas.require(time.monotonic()<budget['deadline'],'Finite execution clock exhausted')
            raw=response.read(16384)
            if not raw:break
            body.extend(raw)
        atlas.require(declared is None or int(declared)==len(body),'Truncated declared body')
        clean=True
        return bytes(body),headers,response.status
    finally:
        if not clean:
            rest=max(0,LIMITS['body_wire_bytes']-budget['body']);budget['body']+=rest;budget['uncertain_body']+=rest
            if rest:budget['event']('wire_charge',part='body',observed_bytes=0,uncertain_bytes=rest)
        if not header_complete:
            rest=max(0,LIMITS['header_bytes']-budget['header']);budget['header']+=rest;budget['uncertain_header']+=rest
            if rest:budget['event']('wire_charge',part='header',observed_bytes=0,uncertain_bytes=rest)
        budget['event']('request_settled',url=URL,cumulative_body_wire_bytes=budget['body'],cumulative_header_bytes=budget['header'],uncertain_body_bytes=budget['uncertain_body'],uncertain_header_bytes=budget['uncertain_header'])
        if response:response.close()
        if connection:connection.close()


def assess(raw,status,headers,context):
    """Geometry consistency is assessed separately from an asserted split method."""
    from shapely.geometry import Point,shape
    from shapely.ops import transform
    atlas.require(status==200 and not headers.get('Location') and not headers.get('Retry-After'),'Unsuccessful/redirect/rate-limit response retained; no retry')
    data=json.loads(raw)
    atlas.require(data.get('type')=='FeatureCollection' and len(data.get('features',[]))==1,'One basin FeatureCollection required')
    atlas.require(not any(link.get('rel')=='next' for link in data.get('links',[])),'Pagination requires a separate decision')
    feature=data['features'][0]
    atlas.require(feature.get('type')=='Feature' and isinstance(feature.get('properties'),dict),'GeoJSON feature required')
    atlas.require(data.get('crs') in (None,{'type':'name','properties':{'name':'urn:ogc:def:crs:OGC:1.3:CRS84'}}),'Unsupported GeoJSON CRS')
    payload=dict(crs='EPSG:4326',gauge_id='USGS-11160500',definition='requested_unsimplified_split_basin_current_api',geometry=feature['geometry'])
    geom,metric,project,summary=atlas.geometry_summary(payload)
    old=shape(context['geometry']);oldmetric=transform(project.transform,old)
    gauge=transform(project.transform,Point(context['gauge_coordinates_lon_lat']))
    difference=metric.symmetric_difference(oldmetric).area/1e6
    return dict(status='CURRENT_POLYGON_CAPTURED_SPLIT_METHOD_AND_OUTLET_REQUIRE_INDEPENDENT_CONFIRMATION',
        geometry=summary,properties=feature['properties'],requested_parameters=dict(simplified=False,splitCatchment=True),
        url_parameter_is_not_proof_of_response_method=True,
        symmetric_difference_with_unsplit_km2=difference,identical_to_unsplit_geometry=geom.equals(old),
        added_outside_unsplit_km2=metric.difference(oldmetric).area/1e6,removed_from_unsplit_km2=oldmetric.difference(metric).area/1e6,
        gauge_distance_to_boundary_m=metric.boundary.distance(gauge),gauge_covered=metric.covers(gauge),
        retention_role='Current independent provider response; not original historical edition or an automatically qualified outlet basin',
        **FLAGS)


def save_bytes(path,data):
    with Path(path).open('xb') as handle:handle.write(data);handle.flush();os.fsync(handle.fileno())
    return dict(path=str(Path(path).resolve()),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def replay_ledger(path):
    """Independently reconstruct durable exposure; never infer settlement from RAM."""
    raw=Path(path).read_bytes()
    atlas.require(len(raw)<=64*1024 and (not raw or raw.endswith(b'\n')),'Incomplete or oversized durable ledger')
    costs=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
    active=False;seen_headers=False
    for line in raw.splitlines():
        row=json.loads(line);event=row['event']
        if event=='request':
            atlas.require(not active and costs['attempts']==0 and row['method']=='GET' and row['url']==URL and
                row['body_wire_reservation']==LIMITS['body_wire_bytes'] and row['header_reservation']==LIMITS['header_bytes'],'Unqualified or repeated durable request')
            costs['attempts']=1;active=True
        elif event=='wire_charge':
            atlas.require(active and row['part'] in ('header','body'),'Unowned wire charge')
            a,b=row['observed_bytes'],row['uncertain_bytes'];part=row['part']
            atlas.require(type(a) is int and type(b) is int and min(a,b)>=0,'Invalid durable wire amounts')
            costs[part]+=a+b;costs['uncertain_'+part]+=b
            atlas.require(costs[part]<=LIMITS['header_bytes' if part=='header' else 'body_wire_bytes'],'Durable wire cap exceeded')
        elif event=='response_headers':
            atlas.require(active and not seen_headers and row['url']==URL,'Unowned or repeated response headers')
            seen_headers=True
        elif event=='request_settled':
            atlas.require(active and row['url']==URL and row['cumulative_body_wire_bytes']==costs['body'] and
                row['cumulative_header_bytes']==costs['header'] and row['uncertain_body_bytes']==costs['uncertain_body'] and
                row['uncertain_header_bytes']==costs['uncertain_header'],'Durable settlement differs from charges')
            active=False
        else:raise ValueError('Unknown durable ledger event')
    atlas.require(not active,'Durable request remains open; full reservations retained')
    return dict(status='SETTLED',costs=costs,ledger=atlas.identity(path))


def execute(plan_path,authorization_path,transport=request_once):
    p,a=atlas.read(plan_path),atlas.read(authorization_path)
    atlas.require(p==plan(),'Exact source-bound plan changed')
    atlas.require(a.get('kind')==KIND and a.get('root_review_approved') is True and a.get('plan')==atlas.identity(plan_path)
        and a.get('source_bindings')==sources() and a.get('limits')==LIMITS and a.get('output')==p['output'],'Exact root approval required')
    expiry=datetime.fromisoformat(a['expires_utc']);atlas.require(expiry.tzinfo and datetime.now(timezone.utc)<expiry,'Basin authorization expired')
    root=Path(p['output']);require_root=resources.ROOT/'geography'
    atlas.require(root==require_root and not root.exists(),'Exclusive original geography packet required; no retry')
    with resources.packet_lock():
        resources.guard(LIMITS['retained_bytes'],packet='geography');root.mkdir()
        save_bytes(root/'authorization_used.json',atlas.encoded(dict(plan=atlas.identity(plan_path),authorization=atlas.identity(authorization_path))))
        save_bytes(root/'requests.jsonl',b'')
        def event(event,**fields):
            with (root/'requests.jsonl').open('ab') as handle:
                handle.write(atlas.encoded(dict(event=event,at_utc=datetime.now(timezone.utc).isoformat(),**fields)));handle.flush();os.fsync(handle.fileno())
        budget=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0,event=event,
            deadline=time.monotonic()+min(120,max(0,(expiry-datetime.now(timezone.utc)).total_seconds())))
        result=dict(kind=KIND,plan=atlas.identity(plan_path),authorization=atlas.identity(authorization_path),status='HOLD',limits=LIMITS,
            started_utc=datetime.now(timezone.utc).isoformat(),full_native_response_retained=False,**FLAGS)
        try:
            raw,headers,status=transport(budget)
            result.update(response_status=status,response_headers=headers,native_body_bytes=len(raw),native_body_sha256=hashlib.sha256(raw).hexdigest())
            packed=gzip.compress(raw,mtime=0)
            if len(packed)>448*1024:
                result['diagnostic_prefix']=save_bytes(root/'response.prefix.bin',raw[:4096])
                raise ValueError('Full response gzip exceeds448KiB evidence allowance; body hash and bounded prefix retained, no scientific interpretation')
            # Save the complete native response BEFORE JSON, status or geometric interpretation.
            result.update(native_response=save_bytes(root/'response.json.gz',packed),full_native_response_retained=True)
            result['assessment']=assess(raw,status,headers,atlas.read(atlas.checked(p['unsplit_context'])))
            result['status']='CURRENT_GEOMETRY_DIAGNOSTIC_CAPTURED_PHYSICAL_QUALIFICATION_HELD'
        except Exception as error:
            result['error']=dict(type=type(error).__name__,message=str(error)[:600])
        result.update(finished_utc=datetime.now(timezone.utc).isoformat(),costs={key:budget[key] for key in ('attempts','body','header','uncertain_body','uncertain_header')})
        try:
            result['accounting']=replay_ledger(root/'requests.jsonl')
            atlas.require(result['accounting']['costs']==result['costs'],'Memory counters differ from independent durable ledger')
            atlas.require(not result['full_native_response_retained'] or result['costs']['attempts']==1,'Native response lacks a durable request')
        except Exception as error:
            result.update(status='HOLD',accounting_error=str(error)[:400],unsettled_cap_exposure=dict(attempts=1,body=LIMITS['body_wire_bytes'],header=LIMITS['header_bytes']))
        resources.guard(32*1024,packet='geography')
        save_bytes(root/'receipt.json',atlas.encoded(result))
        resources.guard(packet='geography')
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('plan');p.add_argument('--output',type=Path,required=True)
    e=sub.add_parser('execute');e.add_argument('--plan',type=Path,required=True);e.add_argument('--authorization',type=Path,required=True)
    args=parser.parse_args()
    if args.mode=='plan':
        resources.save(args.output,plan());print(json.dumps(atlas.identity(args.output),sort_keys=True))
    else:
        result=execute(args.plan,args.authorization);print(json.dumps(dict(status=result['status'],costs=result['costs'],error=result.get('error')),sort_keys=True))


if __name__=='__main__':main()
