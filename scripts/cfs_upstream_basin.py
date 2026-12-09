#!/usr/bin/env python3
"""Finite official gauge-specific basin recovery and immutable offline evidence.

The two NLDI split URLs may each be attempted once after their retained failed
attempt, following at least ten quiet minutes. No automatic retry is made. An
unsplit polygon remains context and cannot authorize production basin weights.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
from urllib.error import HTTPError
from urllib.request import Request, build_opener

import qualify_cfs_soil_geography as geography

MAX_REQUESTS = 8
MAX_BYTES = 4 * 1024**2
MINIMUM_FREE_BYTES = 20 * 1024**3
QUIET_SECONDS = 600
TASKS = (
    dict(geography.SOURCES[-1], id='split_full_final', max_bytes=2*1024**2),
    dict(geography.SIMPLIFIED_SPLIT_BASIN, id='split_simplified_final', max_bytes=1024**2),
    {'id':'split_process_docs', 'url':'https://api.water.usgs.gov/docs/nldi-pygeoapi/splitcatchment/',
     'max_bytes':65536},
)
PROCESS_SCHEMA = {'id':'split_process_schema',
    'url':'https://api.water.usgs.gov/nldi/pygeoapi/processes/nldi-splitcatchment?f=json',
    'max_bytes':65536}
PROCESS_EXECUTION = {'id':'split_process_execution',
    'url':'https://api.water.usgs.gov/nldi/pygeoapi/processes/nldi-splitcatchment/execution?f=json',
    'method':'POST','control':{'inputs':{'lat':geography.SITE[0],'lon':geography.SITE[1],
        'upstream':True,'simplified':False}},
    'max_bytes':1024**2}
CLIENT_DOCUMENTATION = {'id':'official_process_documentation',
    'url':'https://api.water.usgs.gov/docs/nldi-pygeoapi/','max_bytes':65536}
OFFICIAL_BLOG = {'id':'official_source_blog',
    'url':'https://waterdata.usgs.gov/blog/nldi-processes/','max_bytes':131072}
ARRAY_EXECUTION = {'id':'split_array_execution',
    'url':PROCESS_EXECUTION['url'],'method':'POST','max_bytes':1024**2,
    'control':{'inputs':[{'id':key,'type':'text/plain','value':value} for key,value in (
        ('lat',str(geography.SITE[0])),('lon',str(geography.SITE[1])),
        ('upstream','true'),('simplified','false'))]}}
ARRAY_PRIMARY_SOURCE = 'https://doi-usgs.github.io/hydrogeofetch/reference/get_split_catchment.html'


def now():
    return datetime.now(timezone.utc)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, indent=2)+'\n').encode()


def identity(path):
    path=Path(path).resolve(); raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def verify(item):
    require(identity(item['path']) == item, 'evidence_identity_changed')


def immutable(path, value):
    path=Path(path); raw=canonical(value)
    with path.open('xb') as stream:
        stream.write(raw)


def state_write(path, value):
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_bytes(canonical(value));temp.replace(path)


def prior_chain(path):
    """Validate the old capture without altering it; retain every URL attempt."""
    record=geography.verify_capture_receipt(path)
    rows=[]
    if record.get('parent_capture'):
        rows.extend(prior_chain(record['parent_capture']['path'])['records'])
    rows.extend(record['records'])
    require(len(rows)==record['requests'], 'prior_history_count_mismatch')
    return {'receipt':identity(path),'requests':record['requests'],
        'observed_bytes':record['observed_bytes'],'charged_bytes':record['charged_bytes'],
        'records':rows}


def initial_manifest(prior, *, at=None):
    at=at or now()
    require(at.tzinfo is not None, 'timezone_required')
    for task in TASKS[:2]:
        earlier=[r for r in prior['records'] if r['url']==task['url']]
        require(len(earlier)==1 and earlier[0]['http_status']==502
            and earlier[0]['status']=='failed', 'exactly_one_retained_split_failure_required')
        body=json.loads(Path(earlier[0]['body']['path']).read_bytes())
        require(body.get('status')==502 and body.get('upstream_status')==400
            and 'NoneType' in body.get('detail',''), 'prior_split_failure_not_understood')
        from email.utils import parsedate_to_datetime
        when=parsedate_to_datetime(earlier[0]['headers']['Date'])
        require((at-when).total_seconds()>=QUIET_SECONDS, 'split_quiet_interval_not_elapsed')
    return {'kind':'finite_USGS_upstream_recovery_manifest','prior':prior['receipt'],
        'new_limits':{'requests':MAX_REQUESTS,'body_bytes':MAX_BYTES,'workers':1,
            'automatic_retries':0,'quiet_seconds':QUIET_SECONDS},'tasks':list(TASKS),
        'source_adopted':False,'production_weights_authorized':False}


def prepare_array_amendment(runtime, previous):
    """Bind the final distinct documented representation; no request is made."""
    runtime=Path(runtime).resolve();old,_=read_capture(previous)
    require(Path(previous).resolve()==runtime/'official_blog/receipt.json'
        and old['new_requests']==7 and old['records'][-1]['http_status']==403
        and old['records'][-1]['url']==OFFICIAL_BLOG['url'],'exact_seven_request_parent_required')
    require(not any(r['http_status'] in (401,403,429) for r in old['all_records']
        if r['url'].startswith('https://api.water.usgs.gov/')),'USGS_API_host_closed')
    value={'kind':'USGS_split_array_prospective_amendment','version':3,
        'parent':identity(previous),'registered_primary_source':ARRAY_PRIMARY_SOURCE,
        'primary_evidence_origin':'Parent supplied primary USGS hydrogeofetch documentation, lines106–130; no additional retrieval by this collector',
        'documented_representation':'inputs array, each item {id,type:text/plain,value:string}',
        'task':ARRAY_EXECUTION,'maximum_new_requests':1,'automatic_retries':0,
        'same_physical_inputs_as_failed_mapping':True,
        'coordinate_association':'Official retained USGS site coordinates; no independent snapping claim',
        'source_adopted':False,'production_weights_authorized':False}
    path=runtime/'array_prospective_amendment.r03.json';immutable(path,value)
    return path


def capture(runtime, prior_path, *, wire=None, at=None, phase='basin_recovery', previous=None):
    runtime=Path(runtime).resolve()
    require(any(x.endswith('_runtime') for x in runtime.parts), 'runtime_outside_git_required')
    runtime.mkdir(parents=True,exist_ok=True)
    require(phase in ('basin_recovery','process_schema','process_execution','client_documentation','official_blog','array_execution'),
            'unsupported_recovery_phase')
    folder=runtime/phase
    require(not folder.exists(), 'capture_namespace_already_used')
    prior=prior_chain(prior_path)
    previous_identity=None;baseline={'requests':0,'observed_bytes':0,'charged_bytes':0}
    if phase=='basin_recovery':
        require(previous is None,'unexpected_previous_capture');manifest=initial_manifest(prior,at=at)
    else:
        require(previous is not None and Path(previous).resolve().parent.parent==runtime,'same_runtime_parent_required')
        previous_identity=identity(previous);old,_=read_capture(previous)
        if phase=='array_execution':
            amendment=runtime/'array_prospective_amendment.r03.json'
            require(amendment.is_file(),'explicit_array_amendment_required')
            evidence=json.loads(amendment.read_bytes())
            require(evidence.get('parent')==previous_identity and evidence.get('task')==ARRAY_EXECUTION
                and evidence.get('registered_primary_source')==ARRAY_PRIMARY_SOURCE
                and old['new_requests']==7 and old['records'][-1]['http_status']==403
                and old['records'][-1]['url']==OFFICIAL_BLOG['url'], 'array_amendment_scope_mismatch')
            require(not any(r['http_status'] in (401,403,429) for r in old['all_records']
                if r['url'].startswith('https://api.water.usgs.gov/')),'USGS_API_host_closed')
        else:
            require(old['stop_reason'] is None,'prior_host_stop_preserved')
        require(old['prior']==prior['receipt'],'prior_capture_changed')
        require((phase=='process_schema' and Path(previous).parent.name=='basin_recovery')
            or (phase=='process_execution' and Path(previous).parent.name=='process_schema')
            or (phase=='client_documentation' and Path(previous).parent.name=='process_execution')
            or (phase=='official_blog' and Path(previous).parent.name=='client_documentation')
            or (phase=='array_execution' and Path(previous).parent.name=='official_blog'),
            'followup_order_invalid')
        baseline={key:old['new_'+key] for key in baseline}
        if phase=='process_execution':
            schema_row=old['records'][0]
            require(schema_row['status']=='complete','qualified_process_schema_required')
            schema=json.loads(Path(schema_row['body']['path']).read_bytes())
            require(schema.get('id')=='nldi-splitcatchment' and {'lat','lon','upstream'}<=set(schema.get('inputs',{})),
                    'documented_process_inputs_required')
            required={k for k,v in schema['inputs'].items() if v.get('minOccurs',0)>0}
            require(required<=set(PROCESS_EXECUTION['control']['inputs']), 'required_process_input_missing')
        manifest={'kind':'finite_USGS_upstream_recovery_followup_manifest','prior':prior['receipt'],
            'previous_capture':previous_identity,'phase':phase,
            'new_limits':{'requests':MAX_REQUESTS,'body_bytes':MAX_BYTES,'workers':1,'automatic_retries':0},
            'tasks':[PROCESS_SCHEMA if phase=='process_schema' else CLIENT_DOCUMENTATION
                     if phase=='client_documentation' else OFFICIAL_BLOG if phase=='official_blog'
                     else ARRAY_EXECUTION if phase=='array_execution' else PROCESS_EXECUTION],
            'source_adopted':False,'production_weights_authorized':False}
        if phase=='array_execution':manifest['prospective_amendment']=identity(amendment)
    require(shutil.disk_usage(runtime).free>=MINIMUM_FREE_BYTES+MAX_BYTES,'free_space_reserve')
    folder.mkdir();immutable(folder/'manifest.json',manifest)
    frozen=[]
    for source in (__file__, geography.__file__, geography.geometry.__file__):
        dest=folder/Path(source).name;shutil.copyfile(source,dest)
        frozen.append({'source':identity(source),'frozen':identity(dest)})
    immutable(folder/'sources.json',frozen)
    state={'kind':'finite_USGS_upstream_recovery_capture','started_at_utc':(at or now()).isoformat(),
        'manifest':identity(folder/'manifest.json'),'sources':identity(folder/'sources.json'),
        'prior':prior['receipt'],'prior_counts':{k:prior[k] for k in ('requests','observed_bytes','charged_bytes')},
        'previous_capture':previous_identity,'phase':phase,
        'new_requests':baseline['requests'],'new_observed_bytes':baseline['observed_bytes'],
        'new_charged_bytes':baseline['charged_bytes'],'records':[],
        'stop_reason':None,'credential_reads':0,'weather_downloads':0,
        'source_adopted':False,'production_weights_authorized':False}
    wire=wire or build_opener(geography.NoRedirect()).open
    for task in manifest['tasks']:
        require(state['new_requests']<MAX_REQUESTS and state['new_charged_bytes']+task['max_bytes']<=MAX_BYTES,
                'new_recovery_allowance_exhausted')
        require(shutil.disk_usage(runtime).free>=MINIMUM_FREE_BYTES+task['max_bytes'],'free_space_reserve')
        row=dict(task,status='inflight',started_at_utc=now().isoformat(),reserved_bytes=task['max_bytes'])
        state['new_requests']+=1;state['records'].append(row);state_write(folder/'state.json',state)
        chunks=[];observed=0;uncertain=True;status=None;headers={};error=None;cancelled=False
        try:
            try:
                data=canonical(task['control']) if task.get('method')=='POST' else None
                headers={'Accept-Encoding':'identity','User-Agent':'UCSC-upstream-basin-qualification/1.0'}
                if data is not None:
                    headers['Content-Type']='application/json'
                    row['request_body_bytes']=len(data);row['request_body_sha256']=hashlib.sha256(data).hexdigest()
                response=wire(Request(task['url'],data=data,headers=headers,method=task.get('method','GET')),timeout=30)
            except HTTPError as caught:
                response=caught
            uncertain=False
            with response:
                status=response.status
                headers={k:response.headers.get(k) for k in ('Content-Length','Content-Type','Content-Encoding',
                    'Date','Location','Retry-After','ETag','Last-Modified')}
                require(headers['Content-Encoding'] in (None,'','identity'),'encoded_response_refused')
                require(status not in (301,302,303,307,308,401,403,429),'redirect_or_host_stop')
                declared=headers['Content-Length'];require(declared is None or str(declared).isdecimal(),'invalid_length')
                limit=task['max_bytes'] if status==200 else min(task['max_bytes'],32768)
                require(declared is None or int(declared)<=limit,'declared_body_exceeds_cap')
                goal=limit if declared is None else int(declared)
                while observed<goal:
                    uncertain=True;chunk=response.read(min(65536,goal-observed))
                    if not chunk:
                        uncertain=False;break
                    require(isinstance(chunk,bytes) and len(chunk)<=goal-observed,'reader_bound_refused')
                    chunks.append(chunk);observed+=len(chunk);uncertain=False
                require((declared is None and observed<limit) or (declared is not None and observed==int(declared)),
                        'truncated_or_cap_limited_response')
                require(status==200,'HTTP_response_unavailable')
        except BaseException as caught:
            cancelled=isinstance(caught,(KeyboardInterrupt,SystemExit))
            error=type(caught).__name__+(':'+str(caught) if isinstance(caught,ValueError) else ':bounded_request_failed')
        body=folder/(task['id']+'.response');body.write_bytes(b''.join(chunks))
        charge=task['max_bytes'] if uncertain else observed
        row.update(status='complete' if error is None else 'failed',http_status=status,headers=headers,error=error,
            observed_bytes=observed,charged_bytes=charge,body=identity(body),finished_at_utc=now().isoformat())
        state['new_observed_bytes']+=observed;state['new_charged_bytes']+=charge
        state_write(folder/'state.json',state)
        if cancelled or status in (301,302,303,307,308,401,403,429):
            state['stop_reason']='interrupted_or_host_closed';break
    state['cumulative_requests']=prior['requests']+state['new_requests']
    state['cumulative_observed_bytes']=prior['observed_bytes']+state['new_observed_bytes']
    state['cumulative_charged_bytes']=prior['charged_bytes']+state['new_charged_bytes']
    state['finished_at_utc']=now().isoformat()
    for item in frozen:
        verify(item['source']);verify(item['frozen'])
    state_write(folder/'state.json',state);immutable(folder/'receipt.json',state)
    return folder/'receipt.json'


def read_capture(path):
    record=json.loads(Path(path).read_bytes())
    require(record.get('kind')=='finite_USGS_upstream_recovery_capture','capture_kind_mismatch')
    verify(record['manifest']);manifest=json.loads(Path(record['manifest']['path']).read_bytes())
    verify(record['sources']);frozen=json.loads(Path(record['sources']['path']).read_bytes())
    for item in frozen:
        verify(item['frozen'])
    verify(record['prior']);prior=prior_chain(record['prior']['path'])
    phase=record.get('phase','basin_recovery')
    tasks=list(TASKS) if phase=='basin_recovery' else [PROCESS_SCHEMA] if phase=='process_schema' else [CLIENT_DOCUMENTATION] \
        if phase=='client_documentation' else [OFFICIAL_BLOG] if phase=='official_blog' else [ARRAY_EXECUTION] \
        if phase=='array_execution' else [PROCESS_EXECUTION]
    require(phase in ('basin_recovery','process_schema','process_execution','client_documentation','official_blog','array_execution')
        and manifest['prior']==record['prior'] and manifest['tasks']==tasks,'capture_scope_changed')
    earlier=[];baseline={'requests':0,'observed_bytes':0,'charged_bytes':0}
    if record.get('previous_capture'):
        verify(record['previous_capture']);parent,_=read_capture(record['previous_capture']['path'])
        require(parent['prior']==record['prior'],'followup_parent_changed')
        if phase=='array_execution':
            verify(manifest['prospective_amendment'])
            amendment=json.loads(Path(manifest['prospective_amendment']['path']).read_bytes())
            require(amendment.get('parent')==record['previous_capture'] and amendment.get('task')==ARRAY_EXECUTION
                and amendment.get('registered_primary_source')==ARRAY_PRIMARY_SOURCE
                and parent['new_requests']==7 and parent['records'][-1]['http_status']==403
                and parent['records'][-1]['url']==OFFICIAL_BLOG['url'], 'array_amendment_changed')
            require(not any(r['http_status'] in (401,403,429) for r in parent['all_records']
                if r['url'].startswith('https://api.water.usgs.gov/')),'USGS_API_host_closed')
        else:
            require(parent['stop_reason'] is None,'followup_parent_changed')
        require(manifest['previous_capture']==record['previous_capture'],'followup_binding_changed')
        baseline={k:parent['new_'+k] for k in baseline};earlier=parent['all_records']
    require(record['prior_counts']=={k:prior[k] for k in ('requests','observed_bytes','charged_bytes')},'prior_count_reset')
    require(baseline['requests']+len(record['records'])==record['new_requests']<=MAX_REQUESTS,'new_request_count_mismatch')
    for i,row in enumerate(record['records']):
        require(all(row[k]==tasks[i][k] for k in tasks[i]),'task_changed')
        verify(row['body'])
        require(type(row['observed_bytes']) is int and type(row['charged_bytes']) is int
            and row['body']['bytes']==row['observed_bytes'] and 0<=row['observed_bytes']<=row['charged_bytes']<=row['max_bytes'],
            'body_accounting_mismatch')
    for key in ('observed_bytes','charged_bytes'):
        require(record['new_'+key]==baseline[key]+sum(r[key] for r in record['records'])
            and record['cumulative_'+key]==prior[key]+record['new_'+key],'cumulative_accounting_mismatch')
    require(record['new_charged_bytes']<=MAX_BYTES and record['cumulative_requests']==prior['requests']+record['new_requests'],
        'recovery_allowance_exceeded')
    return dict(record,all_records=earlier+record['records']),prior


def basin_report(capture_path):
    """Return a complete reusable polygon with strict exact/unsplit distinction."""
    from shapely.geometry import Point,shape
    record,prior=read_capture(capture_path)
    site_row=next(r for r in prior['records'] if r['id']=='site' and r['status']=='complete')
    site=json.loads(Path(site_row['body']['path']).read_bytes())
    coordinates=site['features'][0]['geometry']['coordinates']
    require(site['features'][0].get('properties',{}).get('identifier')==geography.SITE_ID,
            'gauge_identity_changed')
    require(coordinates==[geography.SITE[1],geography.SITE[0]],'gauge_coordinates_changed')
    exact=[r for r in record['all_records'] if r['id'] in ('split_full_final','split_simplified_final') and r['status']=='complete']
    context=[r for r in prior['records'] if 'splitCatchment=false' in r['url'] and r['status']=='complete']
    selected=exact[0] if exact else context[-1] if context else None
    require(selected is not None,'no_complete_polygon_available')
    payload=json.loads(Path(selected['body']['path']).read_bytes())
    require(payload.get('type')=='FeatureCollection' and len(payload.get('features',[]))==1,'one_basin_feature_required')
    feature=payload['features'][0];basin=shape(feature['geometry'])
    require(basin.geom_type in ('Polygon','MultiPolygon') and basin.is_valid and not basin.is_empty,'invalid_polygon')
    require(basin.covers(Point(coordinates)),'gauge_outside_returned_basin')
    is_exact=selected in exact
    result={'kind':'official_USGS_upstream_basin_evidence','gauge_id':geography.SITE_ID,
        'gauge_coordinates_lon_lat':coordinates,'crs':'EPSG:4326','geometry':feature['geometry'],
        'geometry_sha256':hashlib.sha256(canonical(feature['geometry'])).hexdigest(),
        'source_url':selected['url'],'raw_body':selected['body'],'capture':identity(capture_path),
        'site':site_row['body'],'feature_properties':feature.get('properties',{}),
        'definition':'exact_gauge_split_upstream' if is_exact else 'unsplit_context_whole_local_catchment_included',
        'exact_gauge_specific_boundary':is_exact,'simplified':selected['id']=='split_simplified_final',
        'area_km2':geography.area_km2(basin),'production_weights_authorized':False,
        'boundary_sensitivity_required':not is_exact,'source_adopted':False,
        'native_land_status':'UNKNOWN','new_requests':record['new_requests'],
        'new_observed_bytes':record['new_observed_bytes'],'new_charged_bytes':record['new_charged_bytes'],
        'cumulative_requests':record['cumulative_requests'],
        'cumulative_observed_bytes':record['cumulative_observed_bytes'],
        'cumulative_charged_bytes':record['cumulative_charged_bytes'],
        'attempts':[{'url':r['url'],'method':r.get('method','GET'),'status':r['http_status'],
            'body':r['body'],'request_body_sha256':r.get('request_body_sha256')}
            for r in record['all_records']],
        'limitation':None if is_exact else 'Both exact split definitions remain unavailable; unsplit geometry is screening context only.'}
    partial=[r for r in record['all_records'] if r['id']=='split_array_execution' and r['status']=='complete']
    if partial:
        array_payload=json.loads(Path(partial[0]['body']['path']).read_bytes())
        features=array_payload.get('features',[])
        require(array_payload.get('type')=='FeatureCollection' and len(features)==2
            and {f.get('id') for f in features}=={'catchment','splitCatchment'},
            'partial_array_response_schema_changed')
        require(all(shape(f['geometry']).geom_type in ('Polygon','MultiPolygon')
            and shape(f['geometry']).is_valid and not shape(f['geometry']).is_empty for f in features),
            'invalid_partial_array_geometry')
        result.update(local_split_geometry_recovered=True,full_drainage_basin_returned=False,
            coordinate_association='Official retained USGS11160500 site coordinates; not independently flow-snapped',
            primary_array_documentation=ARRAY_PRIMARY_SOURCE,
            standalone_response_role='Partial local catchment and local split geometry only; unchanged unsplit context retained',
            exact_full_boundary_qualified=False)
    return result


def analyze_local_split(capture_path):
    """Inspect successful local geometry without inventing a full basin result."""
    from shapely.geometry import Point,shape,mapping
    record,prior=read_capture(capture_path)
    row=next(r for r in record['all_records'] if r['id']=='split_array_execution')
    require(row['status']=='complete' and row['http_status']==200,'successful_array_transport_required')
    payload=json.loads(Path(row['body']['path']).read_bytes())
    require(payload.get('type')=='FeatureCollection','GeoJSON_feature_collection_required')
    features=payload.get('features',[])
    require(len(features)==2 and {f.get('id') for f in features}=={'catchment','splitCatchment'},
            'this_analysis_requires_actual_partial_two_feature_response')
    feature={f['id']:f for f in features}
    local=shape(feature['catchment']['geometry']);split=shape(feature['splitCatchment']['geometry'])
    require(all(x.geom_type in ('Polygon','MultiPolygon') and x.is_valid and not x.is_empty for x in (local,split)),
            'invalid_local_geometry')
    context=basin_report(capture_path);basin=shape(context['geometry'])
    site=json.loads(Path(context['site']['path']).read_bytes())['features'][0]
    expected=site['properties']['comid'];returned=feature['catchment'].get('properties',{}).get('catchmentID')
    require(str(returned)==str(expected),'local_catchment_does_not_match_registered_gauge_COMID')
    point=Point(context['gauge_coordinates_lon_lat'])
    composed=basin.difference(local).union(split)
    count=len(composed.geoms) if composed.geom_type=='MultiPolygon' else 1
    return {'kind':'USGS_partial_split_geometry_diagnostic','capture':identity(capture_path),
        'raw_body':row['body'],'primary_array_documentation':ARRAY_PRIMARY_SOURCE,
        'process_schema':next(r['body'] for r in record['all_records'] if r['id']=='split_process_schema'),
        'gauge_id':geography.SITE_ID,'request_coordinates_lon_lat':context['gauge_coordinates_lon_lat'],
        'independent_flow_snapping_established':False,'catchmentID':str(returned),
        'registered_gauge_COMID_matches':True,'returned_feature_ids':[f['id'] for f in features],
        'local_geometries':{k:f['geometry'] for k,f in feature.items()},
        'local_catchment_km2':geography.area_km2(local),'local_split_km2':geography.area_km2(split),
        'gauge_inside_local_catchment':bool(local.covers(point)),
        'gauge_inside_local_split':bool(split.covers(point)),
        'split_outside_local_catchment_m2':1e6*geography.area_km2(split.difference(local)),
        'split_outside_unsplit_basin_m2':1e6*geography.area_km2(split.difference(basin)),
        'local_catchment_outside_unsplit_basin_m2':1e6*geography.area_km2(local.difference(basin)),
        'diagnostic_composition':{'operation':'unsplit_context.difference(local_catchment).union(local_split)',
            'geometry':mapping(composed),'valid':bool(composed.is_valid),'geometry_type':composed.geom_type,
            'components':count,'area_km2':geography.area_km2(composed),
            'symmetric_difference_from_context_km2':geography.area_km2(basin.symmetric_difference(composed)),
            'qualified_as_exact_full_boundary':False},
        'full_drainage_basin_feature_returned':False,'exact_full_boundary_qualified':False,
        'production_weights_authorized':False,'source_adopted':False,
        'point_association_warning':'Correct flowline association is required for a gauge-specific full drainage basin. '
            'The request used the retained gauge coordinate pair without independent flow snapping.',
        'schema_warning':'The retained process schema states that splitCatchment may describe local drainage '
            'when the point is off the NHD flowline; local output alone does not prove the full upstream basin.',
        'conclusion':'Retain the unchanged unsplit context for bounded spatial screening; do not adopt the '
            'disconnected diagnostic composition as an exact gauge-specific full boundary.'}


def map_context(report, destination):
    """Plot retained geometry only; no basemap request or representativeness gate."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from shapely.geometry import shape
    basin=shape(report['geometry'])
    fig,ax=plt.subplots(figsize=(8,7))
    polygons=[basin] if basin.geom_type=='Polygon' else list(basin.geoms)
    for i,polygon in enumerate(polygons):
        ax.fill(*polygon.exterior.xy,facecolor='#c5dce8',edgecolor='#285a73',
                label='USGS unsplit context boundary' if i==0 else None)
        for ring in polygon.interiors:
            ax.fill(*ring.xy,color='white')
    lon,lat=report['gauge_coordinates_lon_lat']
    ax.scatter(lon,lat,marker='*',s=145,color='black',label='USGS11160500',zorder=4)
    ax.set(xlabel='Longitude (degrees east)',ylabel='Latitude (degrees north)',
        title='Available San Lorenzo River basin context')
    import math
    ax.set_aspect(1/math.cos(math.radians(lat)));ax.grid(alpha=.25);ax.legend()
    fig.text(.1,.025,'Whole local catchment included; the exact gauge-specific split is unavailable.\n'
        'Context screening only; production basin weights remain blocked.',fontsize=9)
    fig.tight_layout(rect=(0,.07,1,1));fig.savefig(destination,dpi=160);plt.close(fig)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',required=True)
    p.add_argument('--prior');p.add_argument('--capture',action='store_true');p.add_argument('--receipt')
    a=p.parse_args(argv)
    path=capture(a.runtime,a.prior) if a.capture else Path(a.receipt)
    result=basin_report(path);out=Path(a.runtime)/'basin_evidence.json';immutable(out,result)
    print(json.dumps({'report':identity(out),'exact_gauge_specific_boundary':result['exact_gauge_specific_boundary']}))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
