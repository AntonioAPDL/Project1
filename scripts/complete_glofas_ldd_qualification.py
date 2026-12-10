#!/usr/bin/env python3
"""Explicit two-request LDD follow-on; preserve old pagination HOLD and costs."""
import ast
from copy import deepcopy
from datetime import datetime,timezone
import fcntl
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import sys
import time

COMMON=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01')
PRIOR=COMMON/'source_qualification_20261210_r01/glofas_coherent_r01'
OUTPUT=COMMON.parent/'terminal_reconciliation_20261210_r01/glofas_ldd_r01'
NATIVE=PRIOR/'sources/qualify_glofas_coherent_response.py'
NATIVE_SHA='ad1a112a55d57695d2f99cfa2d887fb18bd1430785822407fc4be0b32dff4882'
PRIOR_RECEIPT_SHA='1dc632f79c12499084728039c3f20214ab357c63dd92c71f70b0a225b6328913'
NEW_METADATA='https://confluence.ecmwf.int/rest/api/content/242067380/child/attachment?filename=ldd_glofas.nc&expand=version&limit=2'
LIMITS=dict(total_attempts=6,body_wire_bytes=32*1024**2,header_bytes=80*1024,
    retained_bytes=128*1024,workers=1,execution_seconds=300,cleanup_seconds=15,metadata_bytes=8192)
PEAK_RSS_LIMIT=256*1024**2
FLAGS=dict(source_adopted=False,source_eligibility=False,model_fits_started=0,article_changed=False,
    reference_results_modified=False,historical_edition_certified=False,historical_publication_certified=False)


def require(ok,msg):
    if not ok:raise ValueError(msg)


def peak_rss_bytes():return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024


def check_peak():
    value=peak_rss_bytes();require(value<=PEAK_RSS_LIMIT,'Observed worker peak RSS exceeds256MiB');return value


def identity(path):
    p=Path(path);require(p.is_file() and not p.is_symlink() and p.stat().st_size<=1024**2,'Bound small regular file required')
    raw=p.read_bytes();return dict(path=str(p.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(ref):
    require(identity(ref['path'])==ref,'Source/evidence changed');return Path(ref['path'])


def read(path):return json.loads(Path(path).read_bytes())


def load_native():
    require(identity(NATIVE)['sha256']==NATIVE_SHA,'Qualified coherent decoder/transport changed')
    spec=importlib.util.spec_from_file_location('_ldd_bound_coherent',NATIVE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


native=load_native()


def selection(payload,previous):
    require(previous.get('start')==0 and previous.get('limit')==1 and previous.get('size')==1 and len(previous['results'])==1,'Old fixed metadata scope differs')
    require(previous['results'][0]['id']=='304227214' and previous['results'][0]['extensions']['fileSize']==5451169,'Old LDD attachment ID/size differs')
    old=deepcopy(previous);old.get('_links',{}).pop('next',None)
    old_selector=native.old.attachment(old,native.old.FILES[1])
    require(payload.get('start')==0 and payload.get('limit')==2 and payload.get('size')==1 and len(payload['results'])==1,'New limit2 response is not a unique complete attachment page')
    current=native.old.attachment(payload,native.old.FILES[1])
    require(current==old_selector and payload['results'][0]['extensions']['fileSize']==5451169,'LDD version/identity/length changed')
    return current


def parent():
    receipt=PRIOR/'receipt.json';require(identity(receipt)['sha256']==PRIOR_RECEIPT_SHA,'Exact previous pagination HOLD required')
    r=read(receipt);old=native.parent();accounting=native.reconcile(PRIOR/'requests.jsonl',old['costs'])
    require(r['status']=='HOLD' and r['error']['message']=='Attachment metadata pagination unsupported in fixed packet' and r['accounting']==accounting and r['costs']==accounting['costs'],'Prior result/accounting differs')
    require(r['costs']==dict(attempts=4,body=21646195,header=3516,uncertain_body=0,uncertain_header=0),'Prior cumulative costs differ')
    require(not accounting['unsettled'] and not accounting['incomplete_tail'],'Prior requests unsettled')
    for ref in r['sources']:checked(ref)
    rows=[json.loads(v) for v in (PRIOR/'requests.jsonl').read_text().splitlines()]
    requests=[v for v in rows if v['event']=='request'];keys=old['prior_keys']+[[v['method'],v['url']] for v in requests]
    require(len(keys)==4 and len(set(map(tuple,keys)))==4 and all(url!=NEW_METADATA for method,url in keys),'Old exact request ancestry differs')
    require([v['request'] for v in requests]==[3,4] and requests[-1]['url']==native.old.metadata_url(native.old.FILES[1]),'Prior LDD metadata request differs')
    metadata=identity(PRIOR/'ldd.metadata.response');previous=read(metadata['path'])
    oldpage=deepcopy(previous);oldpage.get('_links',{}).pop('next',None)
    native.old.attachment(oldpage,native.old.FILES[1])
    require(len(r['products'])==1 and r['products'][0]['status']=='NATIVE_FIXED_CELL_AND_REGION_VERIFIED' and r['products'][0]['native']['fixed_scalar']==98720064.0,'Preserved upstream-area proof differs')
    return dict(receipt=identity(receipt),ledger=identity(PRIOR/'requests.jsonl'),metadata=metadata,
        costs=r['costs'],prior_keys=keys,uparea_native_proof=r['products'][0]['native'],uparea_entity_SHA256=r['products'][0]['entity_SHA256'])


def source_bindings():return [identity(__file__),*native.sources()]


def decoder_environment():
    """Explicit new HDF5 policy; the old qualified packet is never altered."""
    import h5py,netCDF4,numpy,scipy
    return dict(executable=str(Path(sys.executable).resolve()),python=sys.version,
        h5py=h5py.__version__,h5py_hdf5=h5py.version.hdf5_version,
        netCDF4=netCDF4.__version__,netcdf_c=netCDF4.__netcdf4libversion__,
        netcdf_hdf5=netCDF4.__hdf5libversion__,numpy=numpy.__version__,scipy=scipy.__version__,
        interfaces='h5py and netCDF4; distinct interfaces may share underlying HDF5 code',
        module_sources=[identity(m.__file__) for m in (h5py,netCDF4,numpy,scipy)])


def plan():
    p=parent()
    return dict(kind='glofas_ldd_completion_plan_v1',limits=LIMITS,sources=source_bindings(),parent=p,
        metadata_url=NEW_METADATA,metadata_limit_revision='limit1_to_limit2_explicit_uniqueness_diagnostic_no_pagination_following',
        output=str(OUTPUT),spatial=native.spatial_definition(),request_order=['new_limit2_LDD_metadata_GET','exact_same_version_LDD_whole_GET'],
        supported_containers=['CDF1','CDF2','netCDF4_HDF5'],decoder_environment=decoder_environment(),
        new_worker_peak_RSS_limit_bytes=PEAK_RSS_LIMIT,
        no_uparea_redownload=True,no_candidate_cell_search=True,**FLAGS)


def decode_hdf5(raw,root,label):
    """Decode only coordinates and the fixed 9x9 region, through two interfaces.

    HDF5 compression makes decoded values unsuitable as native byte offsets.
    The retained JSON is expressly decoded evidence; the whole entity hash and
    its 64-byte signature are the original compressed-container evidence.
    """
    import h5py,netCDF4,numpy as np
    require(raw.startswith(b'\x89HDF\r\n\x1a\n'),'Qualified HDF5 signature required')
    require(len(raw)<=5451169,'Bounded LDD entity required')
    def attr(value):
        if isinstance(value,bytes):return value.decode('ascii')
        if isinstance(value,np.ndarray):return [attr(v) for v in value.tolist()]
        if isinstance(value,np.generic):return attr(value.item())
        return value
    def attrs(v):return {k:attr(v.attrs[k]) for k in v.attrs}
    def scalar_attr(a,key,default):
        value=a.get(key,default)
        if isinstance(value,list):require(len(value)==1,'Scalar attribute required');value=value[0]
        return value
    def storage(v):
        require(not v.is_virtual and v.external is None and all(v.id.get_create_plist().get_filter(i)[0] in (1,2,3) for i in range(v.id.get_create_plist().get_nfilters())),'External, virtual or plugin HDF5 storage unsupported')
        require(v.chunks is None or math.prod(v.chunks)*v.dtype.itemsize<=8*1024**2,'HDF5 compressed chunk exceeds8MiB decoder bound')
    coordinates={};vectors={};indices={};decoded={}
    with h5py.File(native.MemoryViewFile(raw),'r') as first:
        require(not any(isinstance(first.get(k,getlink=True),h5py.ExternalLink) for k in first),'External HDF5 links unsupported')
        for axis,target,names,count in [('latitude',37.05,('latitude','lat'),1500),('longitude',-122.05,('longitude','lon'),3600)]:
            found=[name for name in names if name in first];require(len(found)==1,'Unique HDF5 coordinate vector required')
            name=found[0];require(isinstance(first.get(name,getlink=True),h5py.HardLink),'Indirect coordinate links unsupported');v=first[name];a=attrs(v)
            require(isinstance(v,h5py.Dataset) and v.shape==(count,) and v.dtype.kind=='f' and v.dtype.itemsize in (4,8),'HDF5 coordinate dimensions/type differ')
            storage(v)
            require(scalar_attr(a,'scale_factor',1)==1 and scalar_attr(a,'add_offset',0)==0,'Packed HDF5 coordinates unsupported')
            require(a.get('units') in (('degrees_north','degree_north') if axis=='latitude' else ('degrees_east','degree_east')),'HDF5 coordinate units differ')
            values=v[:];require(np.isfinite(values).all(),'Missing HDF5 coordinate')
            kind=5 if v.dtype.itemsize==4 else 6;step=.1 if values[1]>values[0] else -.1
            for i,val in enumerate(values):
                val=float(val);expected=float(values[0])+i*step
                tolerance=native.old.coordinate_precision(float(values[0]),kind)+native.old.coordinate_precision(val,kind)+2*math.ulp(i*step)+2*math.ulp(expected)
                require(abs(val-expected)<=tolerance and (i==0 or (val-float(values[i-1]))*step>0),'Full HDF5 coordinate vector is not regular/monotone')
            target=target if axis=='latitude' or values[0]<0 else target%360
            position=(target-float(values[0]))/step;index=round(position)
            require(abs(position-index)*.1<=native.old.coordinate_precision(float(values[0]),kind)+4*math.ulp(target) and 4<=index<count-4,'Frozen HDF5 cell unsupported')
            require(abs(float(values[index])-target)<=native.old.coordinate_precision(float(values[index]),kind),'Frozen HDF5 coordinate differs')
            chosen=sorted({0,1,count-1,index,*range(index-4,index+5)})
            coordinates[axis]=dict(name=name,dimension=name,index=index,value=float(values[index]),step=step,
                vector_SHA256=hashlib.sha256(values.tobytes()).hexdigest(),native_type=kind,native_dtype=v.dtype.str,
                count=count,first=float(values[0]),last=float(values[-1]),all_values_regular=True,
                evidence_encoding='decoded_native_dtype_vector_hash_not_file_offsets',decoded_cuts=[[i,float(values[i])] for i in chosen])
            vectors[axis]=values
        require('ldd' in first and isinstance(first.get('ldd',getlink=True),h5py.HardLink),'Indirect or absent LDD links unsupported')
        field=first['ldd'];require(isinstance(field,h5py.Dataset),'Unique root LDD dataset required');a=attrs(field)
        require(field.ndim==2 and field.dtype.kind in ('i','u') and field.dtype.itemsize in (1,2,4),'HDF5 LDD native integer type required')
        storage(field)
        require(a.get('units') in ('-','1') and scalar_attr(a,'scale_factor',1)==1 and scalar_attr(a,'add_offset',0)==0 and str(a.get('_Unsigned','false')).lower()=='false','HDF5 LDD units/packing differ')
        axes=[]
        for dimension in field.dims:
            scales=list(dimension.values());require(len(scales)==1,'One explicit coordinate scale per LDD dimension required');axes.append(scales[0].name.lstrip('/'))
        require(set(axes)=={c['name'] for c in coordinates.values()} and len(set(axes))==2,'HDF5 LDD dimension scales differ')
        require(field.shape==tuple(len(vectors[next(axis for axis,c in coordinates.items() if c['name']==name)]) for name in axes),'HDF5 LDD shape differs')
        fills=[]
        for key in ('_FillValue','missing_value'):
            value=a.get(key,[]);values=value if isinstance(value,list) else [value]
            for value in values:
                require(isinstance(value,(int,float)) and math.isfinite(value) and value==int(value) and not 1<=value<=9,'Ambiguous HDF5 missing-value code');fills.append(int(value))
        ys=sorted(range(coordinates['latitude']['index']-4,coordinates['latitude']['index']+5),key=lambda i:float(vectors['latitude'][i]),reverse=True)
        xs=sorted(range(coordinates['longitude']['index']-4,coordinates['longitude']['index']+5),key=lambda i:float(vectors['longitude'][i]))
        region=[];raw_region=[]
        for y in ys:
            row=[];native_row=[]
            for x in xs:
                index=tuple(y if name==coordinates['latitude']['name'] else x for name in axes)
                value=int(field[index]);native_row.append(value)
                if value in fills:value=None
                else:require(1<=value<=9,'Malformed regional HDF5 LDD code')
                row.append(value)
            region.append(row);raw_region.append(native_row)
        require(region[4][4] is not None,'Frozen HDF5 LDD scalar is missing')
        # NetCDF-C reinterprets dimensions and numeric storage independently of
        # h5py; no global LDD array is read through either interface.
        with netCDF4.Dataset('ldd_memory',mode='r',memory=raw) as second:
            second.set_auto_maskandscale(False)
            for axis,c in coordinates.items():
                v=second.variables[c['name']];v.set_auto_maskandscale(False)
                require(v.dimensions==(c['name'],) and v.shape==(c['count'],) and np.array_equal(v[:],vectors[axis]),'Independent HDF5 coordinate decode differs')
            v=second.variables['ldd'];v.set_auto_maskandscale(False)
            require(v.dimensions==tuple(axes) and v.shape==field.shape and v.dtype==field.dtype,'Independent HDF5 LDD dimensions/type differ')
            def scientific(values):return {k:value if isinstance(value,list) else [value] for k,value in values.items()}
            keys=('units','scale_factor','add_offset','_Unsigned','_FillValue','missing_value')
            require(scientific({k:attr(v.getncattr(k)) for k in keys if k in v.ncattrs()})==scientific({k:a[k] for k in keys if k in a}),'Independent HDF5 scientific attributes differ')
            for iy,y in enumerate(ys):
                for ix,x in enumerate(xs):
                    index=tuple(y if name==coordinates['latitude']['name'] else x for name in axes)
                    require(int(v[index])==raw_region[iy][ix],'Independent HDF5 regional value differs')
        dtype=field.dtype.str
    decoded=dict(evidence_encoding='decoded_values_not_compressed_byte_offsets',coordinate_support=coordinates,
        source_field_dtype=dtype,source_dimensions=axes,source_missing_values=fills,decoded_region_native_values=raw_region)
    proof=native.write(root,label+'.decoded_subset.json',(json.dumps(decoded,sort_keys=True,separators=(',',':'))+'\n').encode())
    header=native.write(root,label+'.hdf5_signature.bin',raw[:64])
    return dict(container='netCDF4_HDF5',native_header=header,decoded_subset=proof,coordinate_support=coordinates,
        fixed_scalar=region[4][4],region_values=region,region_order='north_to_south_rows_west_to_east_columns',
        region_latitudes=[float(vectors['latitude'][i]) for i in ys],
        region_longitudes=[(float(vectors['longitude'][i])+180)%360-180 for i in xs],
        independent_decoder='netCDF4.Dataset(memory=raw) compared with h5py file-object reader',independent_values_checked=81,
        source_field_dtype=dtype,whole_native_body_retained=False,compressed_native_offsets_claimed=False)


def decode_ldd(raw,root,label):
    check_peak()
    result=decode_hdf5(raw,root,label) if raw.startswith(b'\x89HDF\r\n\x1a\n') else native.decode(raw,native.old.FILES[1],root,label)
    result['observed_worker_peak_RSS_bytes']=check_peak();return result


def metadata_transport():
    """One audited selector-guard substitution in a private qualified function."""
    source=checked(dict(path=str(NATIVE.resolve()),bytes=NATIVE.stat().st_size,sha256=NATIVE_SHA))
    tree=ast.parse(source.read_text());node=deepcopy(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='request_once'))
    class Replace(ast.NodeTransformer):
        hits=0
        def visit_Call(self,node):
            if ast.dump(node,include_attributes=False)==ast.dump(ast.parse('old.metadata_url(old.FILES[1])',mode='eval').body,include_attributes=False):
                self.hits+=1;return ast.copy_location(ast.Name(id='NEW_METADATA',ctx=ast.Load()),node)
            return self.generic_visit(node)
    replace=Replace();node=replace.visit(node);require(replace.hits==1,'Qualified metadata guard adaptation is not singular')
    namespace=dict(native.__dict__,NEW_METADATA=NEW_METADATA)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(source)+':limit2_guard','exec'),namespace)
    return namespace['request_once']


class Budget(native.Budget):
    def before(self,task):
        check_peak()
        require(time.monotonic()<self.deadline,'Finite packet deadline')
        key=(task['method'],task['url']);require(key not in self.keys,'Previously attempted exact request; no retry')
        require(self.c['attempts']<6 and self.c['body']+task['body_cap']<=32*1024**2 and self.c['header']+16384<=80*1024,'Cumulative revised allowance exhausted')
        self.guard(incoming=max(0,128*1024-native.retained(self.root)))
        check_peak()
        number=self.c['attempts']+1
        self.event('request',request=number,method=task['method'],url=task['url'],body_reservation=task['body_cap'],header_reservation=16384,policy=native.POLICY)
        self.c['attempts']=number;self.current=number;self.keys.add(key)


def reconcile(path,p):
    costs=dict(p['costs']);keys=set(map(tuple,p['prior_keys']));active=None;tail=False
    raw=Path(path).read_bytes() if Path(path).exists() else b'';require(len(raw)<=16384,'Bounded packet ledger')
    if raw and not raw.endswith(b'\n'):tail=True
    lines=raw.splitlines();lines=lines[:-1] if tail else lines
    for line in lines:
        row=json.loads(line)
        if row['event']=='request':
            key=(row['method'],row['url'])
            require(active is None and key not in keys and row['request']==costs['attempts']+1 and row['method']=='GET' and row['policy']==native.POLICY and type(row['body_reservation']) is int and 0<row['body_reservation']<=32*1024**2 and row['header_reservation']==16384,'Invalid/duplicate durable request')
            keys.add(key);active=row;costs['attempts']+=1
        elif row['event']=='response_headers':require(active is not None and row['request']==active['request'],'Unowned response headers')
        elif row['event']=='request_settled':
            require(active is not None and row['request']==active['request'],'Unowned settlement');new=row['cumulative']
            require(set(new)==set(costs) and all(type(v) is int and v>=0 for v in new.values()) and new['attempts']==costs['attempts'] and type(row['clean']) is bool,'Invalid cumulative costs')
            for part in ('body','header'):
                delta=new[part]-costs[part];uncertain=new['uncertain_'+part]-costs['uncertain_'+part]
                require(0<=uncertain<=delta<=active[part+'_reservation'],'Costs outside reservation')
            require(row['clean'] or new['body']-costs['body']==active['body_reservation'],'Unclean body not fully reserved');costs=dict(new);active=None
        else:raise ValueError('Unknown durable event')
    if active:
        for part in ('body','header'):costs[part]+=active[part+'_reservation'];costs['uncertain_'+part]+=active[part+'_reservation']
    require(costs['attempts']<=6 and costs['body']<=32*1024**2 and costs['header']<=80*1024,'Reconciled cumulative cap exceeded')
    return dict(costs=costs,unsettled=active is not None,incomplete_tail=tail)


def physical_summary(p,ldd=None):
    area=p['uparea_native_proof']['fixed_scalar']/10**6;gauge=106*2.589988110336
    if ldd is not None:
        for axis in ('latitude','longitude'):
            key='region_'+axis+'s';a=p['uparea_native_proof'][key];b=ldd[key]
            ta=p['uparea_native_proof']['coordinate_support'][axis]['native_type'];tb=ldd['coordinate_support'][axis]['native_type']
            require(len(a)==len(b)==9 and all(abs(x-y)<=native.old.coordinate_precision(x,ta)+native.old.coordinate_precision(y,tb) for x,y in zip(a,b)),'Upstream-area and LDD fixed regions do not share native grid support')
    return dict(fixed_cell=[37.05,-122.05],native_upstream_area_km2=area,gauge_area_context_km2=gauge,
        upstream_to_gauge_context_ratio=area/gauge,
        gauge_context_basis='Previously retained USGS web metadata rounded106squaremiles; historical edition/availability not established',
        routing=None if ldd is None else native.old.contributors(ldd['region_values'],(4,4)),
        shared_native_grid_support_verified=ldd is not None,
        interpretation='Native area differs from gauge context; resolve routed support before catchment correspondence, no arbitrary area cutoff or neighboring-cell selection',**FLAGS)


def execute(plan_path,authorization_path,guard,transport=None):
    p=read(plan_path);a=read(authorization_path);require(p==plan(),'Frozen follow-on plan differs')
    require(a.get('kind')=='glofas_ldd_completion_authorization_v1' and a.get('root_review_approved') is True and a.get('plan')==identity(plan_path) and a.get('sources')==source_bindings() and a.get('limits')==LIMITS and a.get('output')==str(OUTPUT),'Exact source-bound follow-on authority required')
    expiry=datetime.fromisoformat(a['expires_utc'].replace('Z','+00:00'));require(expiry.tzinfo and datetime.now(timezone.utc)<expiry,'Expired follow-on authority')
    require(OUTPUT.is_dir() and OUTPUT.resolve()==OUTPUT,'Prepared exact output root required')
    transport=transport or metadata_transport()
    # Root serializes its new packets externally. Holding the old lock would
    # invalidate the bridge's independent proof that the old capture settled.
    packet_lock=OUTPUT/'packet.lock';require(not packet_lock.is_symlink(),'New packet lock must not be a symlink')
    with packet_lock.open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(not (OUTPUT/'network.used.json').exists() and not (OUTPUT/'requests.jsonl').exists(),'No automatic restart')
        guard(incoming=max(0,128*1024-native.retained(OUTPUT)))
        native.save(OUTPUT,'network.used.json',dict(plan=identity(plan_path),authorization=identity(authorization_path),started_utc=datetime.now(timezone.utc).isoformat()))
        b=Budget(OUTPUT,guard,time.monotonic()+min(300,(expiry-datetime.now(timezone.utc)).total_seconds()),p['parent'])
        result=dict(kind='glofas_ldd_completion_receipt_v1',status='HOLD',error=None,plan=identity(plan_path),authorization=identity(authorization_path),sources=source_bindings(),parent_receipt=p['parent']['receipt'],native_full_file_saved=False,**FLAGS)
        try:
            raw,headers,sha=transport(dict(kind='metadata',method='GET',url=NEW_METADATA,body_cap=8192),b)
            result['metadata']=native.write(OUTPUT,'ldd.limit2.metadata.response',raw);selector=selection(json.loads(raw),read(checked(p['parent']['metadata'])))
            result['attachment']=selector
            raw,headers,sha=transport(dict(kind='whole',method='GET',url=selector['url'],filename=native.old.FILES[1],version=selector['attachment_version'],expected_size=5451169,body_cap=5451169),b)
            require(len(raw)==5451169 and hashlib.sha256(raw).hexdigest()==sha,'LDD entity length/hash differs')
            result.update(entity_bytes=len(raw),entity_SHA256=sha)
            try:result['native']=decode_ldd(raw,OUTPUT,'ldd')
            except Exception:result['unsupported_prefix']=native.write(OUTPUT,'ldd.unsupported_prefix.bin',raw[:64]);raise
            result['physical']=physical_summary(p['parent'],result['native']);result['status']='NATIVE_FIXED_REGION_VERIFIED_PHYSICAL_CORRESPONDENCE_REQUIRES_REVIEW'
        except Exception as error:result['error']=dict(type=type(error).__name__,message=str(error)[:300])
        if 'physical' not in result:result['physical']=physical_summary(p['parent'])
        result['accounting']=reconcile(OUTPUT/'requests.jsonl',p['parent']);result['costs']=result['accounting']['costs']
        if result['accounting']['unsettled'] or result['accounting']['incomplete_tail']:result['status']='HOLD'
        else:require(result['costs']==b.c,'Durable cumulative costs differ')
        result['finished_utc']=datetime.now(timezone.utc).isoformat()
        try:guard(incoming=max(0,128*1024-native.retained(OUTPUT)))
        except Exception as error:result.update(status='HOLD_RESOURCE_BOUNDARY',resource_error=str(error)[:240])
        result['observed_worker_peak_RSS_bytes']=peak_rss_bytes()
        if result['observed_worker_peak_RSS_bytes']>PEAK_RSS_LIMIT:result.update(status='HOLD_PEAK_RSS',peak_RSS_error='Observed worker peak exceeds256MiB; no source adoption')
        encoded=(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode();require(len(encoded)<=16384,'Receipt exceeds reserved16KiB')
        native.write(OUTPUT,'receipt.json',encoded,reserve=0);return result
