#!/usr/bin/env python3
"""One explicit same-entity diagnostic recapture; preserve coordinate evidence."""
from datetime import datetime,timezone
import argparse
import fcntl
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import time

ROOT=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/terminal_reconciliation_20261210_r01')
PREVIOUS=ROOT/'glofas_ldd_r01'
OUTPUT=ROOT/'glofas_coordinate_r01'
FROZEN=ROOT/'sources/complete_glofas_ldd_qualification.py'
FROZEN_SHA='d2993defba8b39185b2ccd4a1088c8515be5c5976bc4b69d484621f84274594d'
ENTITY_SHA='4a25b6c43e7e95708a80c13605585e7d5414c7c8773cd70e6be14a88e9a4725f'
ENTITY_BYTES=5451169
LIMITS=dict(total_attempts=7,body_wire_bytes=32*1024**2,header_bytes=80*1024,
    retained_bytes=128*1024,workers=1,execution_seconds=300,cleanup_seconds=15,
    observed_peak_RSS_bytes=256*1024**2,new_requests=1)
FLAGS=dict(source_adopted=False,source_eligibility=False,model_fits_started=0,
    article_changed=False,reference_results_modified=False,historical_edition_certified=False,
    historical_publication_certified=False,old_authorities_modified=False)


def require(ok,message):
    if not ok:raise ValueError(message)


def identity(path):
    p=Path(path);require(p.is_file() and not p.is_symlink() and p.stat().st_size<=1024**2,'Bound compact regular evidence required')
    b=p.read_bytes();return dict(path=str(p.resolve()),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())


def checked(ref):require(identity(ref['path'])==ref,'Bound diagnostic evidence changed');return Path(ref['path'])
def read(path):return json.loads(Path(path).read_bytes())
require(identity(FROZEN)['sha256']==FROZEN_SHA,'Actual earlier decoder source changed')
s=importlib.util.spec_from_file_location('_actual_ldd_packet',FROZEN);old=importlib.util.module_from_spec(s);s.loader.exec_module(old)


def sources():return [identity(__file__),*old.source_bindings()]


def parent():
    require(identity(PREVIOUS/'receipt.json')['sha256']=='78db6348a6c10c3a550e516700f684a70d0c4a3df875fc9f2a7bfdaaf1f2ed03','Exact actual diagnostic-loss receipt required')
    r=read(PREVIOUS/'receipt.json');p=old.parent();account=old.reconcile(PREVIOUS/'requests.jsonl',p)
    require(r['status']=='HOLD' and r['error']['message']=='Full HDF5 coordinate vector is not regular/monotone','Exact coordinate-validation parent HOLD required')
    require(r['entity_SHA256']==ENTITY_SHA and r['entity_bytes']==ENTITY_BYTES,'Exact captured entity identity required')
    require(r['accounting']==account and not account['unsettled'] and not account['incomplete_tail'],'Parent accounting not settled')
    require(r['costs']==dict(attempts=6,body=27099395,header=5270,uncertain_body=0,uncertain_header=0),'Six cumulative inherited costs differ')
    for ref in r['sources']:checked(ref)
    requests=[json.loads(v) for v in (PREVIOUS/'requests.jsonl').read_text().splitlines() if json.loads(v)['event']=='request']
    require(len(requests)==2 and requests[0]['request']==5 and requests[1]['request']==6 and requests[-1]['url']==r['attachment']['url'],'Exact prior two-request scope differs')
    return dict(receipt=identity(PREVIOUS/'receipt.json'),ledger=identity(PREVIOUS/'requests.jsonl'),costs=r['costs'],
        url=r['attachment']['url'],attachment=r['attachment'],entity_SHA256=ENTITY_SHA,
        metadata=identity(checked(r['metadata'])),uparea=p['uparea_native_proof'],
        explicit_repeated_url=True,previous_decoder_source=identity(FROZEN))


def plan():
    return dict(kind='glofas_coordinate_diagnostic_plan_v1',parent=parent(),limits=LIMITS,sources=sources(),output=str(OUTPUT),
        decoder_environment=old.decoder_environment(),purpose='Evidence-first recapture of same known entity after coordinate-validation diagnostic loss',
        no_metadata_or_HEAD=True,no_automatic_retry=True,full_native_file_retained=False,
        coordinate_contract='pre_v4_centidegree_grid_binary32_exact_quantization_or_binary64_construction_bound_v1',**FLAGS)


def attr(value):
    import numpy as np
    if isinstance(value,bytes):return value.decode('ascii')
    if isinstance(value,np.ndarray):return attr(value.item()) if value.ndim==0 else [attr(v) for v in value.tolist()]
    if isinstance(value,np.generic):return attr(value.item())
    if isinstance(value,float) and not math.isfinite(value):
        return dict(nonfinite_numeric=repr(value),ieee754_float64_hex=np.asarray(value,dtype='>f8').tobytes().hex())
    return value


def attributes(v):
    keys=('units','scale_factor','add_offset','_Unsigned','_FillValue','missing_value','long_name','standard_name')
    values={}
    for key in keys:
        if key not in v.attrs:continue
        value=v.attrs[key]
        try:
            decoded=attr(value);encoded=json.dumps(decoded,allow_nan=False).encode()
            values[key]=decoded if len(encoded)<=2048 else dict(unsupported_large_attribute=True,encoded_bytes=len(encoded),encoded_SHA256=hashlib.sha256(encoded).hexdigest())
        except Exception as error:values[key]=dict(unsupported_attribute=True,type=type(value).__name__,reason=str(error)[:160])
    return values


def scalar(a,key,default):
    value=a.get(key,default)
    if isinstance(value,list):require(len(value)==1,'Scalar scientific attribute required');return value[0]
    return value


def storage(v):
    require(not v.is_virtual and v.external is None,'External or virtual storage unsupported')
    require(all(v.id.get_create_plist().get_filter(i)[0] in (1,2,3) for i in range(v.id.get_create_plist().get_nfilters())),'Unqualified HDF5 compression filter')
    require(v.chunks is None or math.prod(v.chunks)*v.dtype.itemsize<=8*1024**2,'Compressed chunk exceeds8MiB')


def probe_indices(values,axis):
    """Predeclared logical indices, explicitly unqualified before grid QC."""
    require(len(values)>2 and math.isfinite(float(values[0])) and math.isfinite(float(values[1])),'Probe orientation unavailable')
    direction=1 if values[1]>values[0] else -1
    origins=([-5995] if direction==1 else [8995]) if axis=='latitude' else ([-17995,5] if direction==1 else [17995,35995])
    origin=min(origins,key=lambda k:abs(float(values[0])-k/100))
    target=3705 if axis=='latitude' else (-12205 if origin in (-17995,17995) else 23795)
    index=(target-origin)//(direction*10);require(4<=index<len(values)-4,'Probe logical index unavailable')
    return sorted(range(index-4,index+5),key=lambda i:origin+direction*10*i,reverse=axis=='latitude')


def capture(raw,root):
    """Persist original signature, layout and both decoded vectors BEFORE QC."""
    import h5py,netCDF4,numpy as np
    signature=old.native.write(root,'ldd.signature.bin',raw[:64])
    require(raw.startswith(b'\x89HDF\r\n\x1a\n'),'Expected same HDF5 entity')
    vectors={};layout=dict(signature=signature,evidence_encoding='decoded_coordinate_bytes_not_compressed_file_offsets',coordinates={},field=None)
    with h5py.File(old.native.MemoryViewFile(raw),'r') as f:
        require(len(f)<=32,'Unexpected root-object count')
        layout['root_links']={name:type(f.get(name,getlink=True)).__name__ for name in f}
        require(all(kind=='HardLink' for kind in layout['root_links'].values()),'Indirect root links unsupported')
        require(all(isinstance(f[name],h5py.Dataset) for name in f),'Nested groups unsupported in fixed diagnostic profile')
        for axis,names in [('latitude',('latitude','lat')),('longitude',('longitude','lon'))]:
            found=[name for name in names if name in f];require(len(found)==1,'Unique diagnostic coordinate required')
            name=found[0];require(isinstance(f.get(name,getlink=True),h5py.HardLink),'Indirect coordinate link unsupported')
            v=f[name];layout['coordinates'][axis]=dict(name=name,shape=list(v.shape),dtype=v.dtype.str)
        require('ldd' in f and isinstance(f.get('ldd',getlink=True),h5py.HardLink),'Direct LDD dataset required')
        v=f['ldd'];layout['field']=dict(shape=list(v.shape),dtype=v.dtype.str,chunks=v.chunks,
            filters=[v.id.get_create_plist().get_filter(i)[0] for i in range(v.id.get_create_plist().get_nfilters())])
        # This metadata survives even when shape/type/storage is unsupported.
        old.native.save(root,'ldd.layout.json',layout)
        for axis,count in [('latitude',1500),('longitude',3600)]:
            c=layout['coordinates'][axis];v=f[c['name']]
            require(v.shape==(count,) and v.dtype.kind=='f' and v.dtype.itemsize in (4,8),'Coordinate capture exceeds qualified shape/type')
            storage(v);values=v[:];vectors[axis]=values
            c['decoded_vector']=old.native.write(root,axis+'.decoded_vector.bin',values.tobytes())
            c['decoded_count']=len(values)
        old.native.save(root,'ldd.coordinate_capture.json',layout)
        # A logical probe is evidence, never accepted geographic support. It
        # survives even a later unit, encoding or LDD-code validation failure.
        v=f['ldd'];storage(v);axes=[]
        require(v.ndim==2 and v.dtype.kind in ('i','u') and v.dtype.itemsize in (1,2,4),'Bounded integer raw LDD probe required')
        for dim in v.dims:
            scales=list(dim.values());require(len(scales)==1,'One raw-probe scale per axis required');axes.append(scales[0].name.lstrip('/'))
        cs=layout['coordinates'];require(set(axes)=={c['name'] for c in cs.values()},'Raw-probe axes differ')
        require(v.shape==tuple(len(vectors[next(a for a,c in cs.items() if c['name']==name)]) for name in axes),'Raw-probe shape differs')
        ys=probe_indices(vectors['latitude'],'latitude');xs=probe_indices(vectors['longitude'],'longitude')
        raw_region=[[int(v[tuple(y if name==cs['latitude']['name'] else x for name in axes)]) for x in xs] for y in ys]
        probe=dict(original_integer_values=raw_region,axes=axes,dtype=v.dtype.str,row_indices=ys,column_indices=xs,
            coordinate_contract_not_yet_evaluated=True,geographic_support_qualified=False,missing_and_code_interpretation_applied=False)
        old.native.save(root,'ldd.raw_region.json',probe)
        # Scientific metadata cannot prevent the preceding value capture.
        for c in cs.values():c['attributes']=attributes(f[c['name']])
        layout['field']['attributes']=attributes(v)
        old.native.save(root,'ldd.scientific_attributes.json',layout)
    # Verify decoded values independently even if the later grid contract HOLDs.
    comparison={}
    with netCDF4.Dataset('captured_coordinate_oracle',mode='r',memory=raw) as second:
        second.set_auto_maskandscale(False)
        for axis,c in layout['coordinates'].items():
            v=second.variables[c['name']];v.set_auto_maskandscale(False);decoded=v[:]
            comparison[axis]=dict(dimensions=list(v.dimensions),dtype=v.dtype.str,shape=list(v.shape),
                decoded_SHA256=hashlib.sha256(decoded.tobytes()).hexdigest(),
                same_values=bool(v.dimensions==(c['name'],) and np.array_equal(decoded,vectors[axis])))
        v=second.variables['ldd'];v.set_auto_maskandscale(False)
        comparison['ldd']=dict(dimensions=list(v.dimensions),dtype=v.dtype.str,
            same_values=bool(v.dimensions==tuple(axes) and v.dtype.str==layout['field']['dtype'] and all(int(v[tuple(y if name==cs['latitude']['name'] else x for name in axes)])==raw_region[iy][ix] for iy,y in enumerate(ys) for ix,x in enumerate(xs))))
    old.native.save(root,'ldd.coordinate_oracle.json',comparison)
    require(all(v['same_values'] for v in comparison.values()),'Independent captured-coordinate decode differs')
    return vectors,layout


def assess_axis(values,dtype,axis,attrs):
    """Compare every value with an a priori integer-centidegree grid.

    Binary32 promotion is accepted only for EXACT independently rounded
    nominal-grid values. Binary64 allows an explicitly propagated first-step
    rounding bound, including ordinary arange(start,stop,step) construction.
    """
    import numpy as np
    report=dict(axis=axis,status='HOLD',dtype=str(dtype),contract='centidegree_nominal_grid_v1')
    try:
        require(len(values)==(1500 if axis=='latitude' else 3600) and np.isfinite(values).all(),'Finite complete coordinate vector required')
        require(scalar(attrs,'scale_factor',1)==1 and scalar(attrs,'add_offset',0)==0,'Packed coordinates unsupported')
        require(attrs.get('units') in (('degrees_north','degree_north') if axis=='latitude' else ('degrees_east','degree_east')),'Coordinate units differ')
        for key in ('_FillValue','missing_value'):
            raw_fill=attrs.get(key,[])
            for fill in raw_fill if isinstance(raw_fill,list) else [raw_fill]:
                if isinstance(fill,dict):
                    require(set(fill)=={'nonfinite_numeric','ieee754_float64_hex'} and fill['nonfinite_numeric']=='nan' and len(bytes.fromhex(fill['ieee754_float64_hex']))==8 and math.isnan(float(np.frombuffer(bytes.fromhex(fill['ieee754_float64_hex']),dtype='>f8')[0])),'Malformed coordinate missing-value metadata')
                else:
                    require(isinstance(fill,(int,float)) and not isinstance(fill,bool) and math.isfinite(fill),'Malformed coordinate missing-value metadata')
                    require(not np.any(values==fill),'Declared missing coordinate value is present')
        direction=1 if values[1]>values[0] else -1
        require(np.all(np.diff(values.astype('f8'))*direction>0),'Coordinate vector not strictly monotone')
        origins=([-5995] if direction==1 else [8995]) if axis=='latitude' else ([-17995,5] if direction==1 else [17995,35995])
        origin=min(origins,key=lambda c:abs(float(values[0])-c/100))
        keys=origin+direction*10*np.arange(len(values),dtype='i8');nominal=keys.astype('f8')/100
        actual=values.astype('f8');binary32=np.array_equal(actual,nominal.astype('f4').astype('f8'))
        if binary32:
            encoding='exact_nominal_binary32_quantization'
            tolerances=np.array([old.native.old.coordinate_precision(float(v),5) for v in actual])
        else:
            require(np.dtype(dtype).itemsize==8,'Binary32 grid is not independently rounded nominal coordinates')
            encoding='binary64_endpoint_step_rounding_bound';candidates=[]
            for anchor,neighbor in [(0,1),(len(actual)-1,len(actual)-2)]:
                anchor_bound=2*math.ulp(float(actual[anchor]))+2*math.ulp(float(nominal[anchor]))
                if abs(actual[anchor]-nominal[anchor])>anchor_bound:continue
                step_error=2*math.ulp(float(actual[anchor]))+2*math.ulp(float(actual[neighbor]))+4*math.ulp(.1)
                bounds=np.array([2*math.ulp(float(v))+2*math.ulp(float(n))+anchor_bound+abs(i-anchor)*step_error+4*math.ulp(abs(i-anchor)*.1) for i,(v,n) in enumerate(zip(actual,nominal))])
                candidates.append((int(np.count_nonzero(abs(actual-nominal)>bounds)),anchor,bounds))
            require(candidates,'No nominal binary64 construction endpoint within native rounding')
            unused,anchor,tolerances=min(candidates,key=lambda v:(v[0],float(v[2].max())))
            report['construction_anchor_index']=anchor
        errors=abs(actual-nominal);bad=np.flatnonzero(errors>tolerances)
        report.update(encoding=encoding,nominal_origin_centidegrees=origin,direction=direction,max_absolute_error_degrees=float(errors.max()),
            maximum_derived_tolerance_degrees=float(tolerances.max()),bad_count=len(bad),
            failure_examples=[dict(index=int(i),actual=float(actual[i]),nominal=float(nominal[i]),error=float(errors[i]),bound=float(tolerances[i])) for i in bad[:3]])
        require(not len(bad),'Coordinate values exceed nominal-grid rounding bounds')
        target=3705 if axis=='latitude' else (-12205 if origin in (-17995,17995) else 23795)
        index=(target-origin)//(direction*10)
        require(4<=index<len(values)-4 and keys[index]==target,'Frozen nominal index not supported')
        order=sorted(range(index-4,index+5),key=lambda i:int(keys[i]),reverse=axis=='latitude')
        signed=lambda k:int((k+18000)%36000-18000) if axis=='longitude' else int(k)
        report.update(status='PASS',fixed_index=int(index),fixed_actual=float(actual[index]),fixed_nominal=target/100,
            fixed_error_degrees=float(errors[index]),fixed_error_bound_degrees=float(tolerances[index]),region_indices=order,
            region_canonical_centidegrees=[signed(keys[i]) for i in order],region_actual=[float(actual[i]) for i in order])
    except Exception as error:report['reason']=str(error)
    return report


def decode_field(raw,root,vectors,layout,assessments):
    import h5py,netCDF4,numpy as np
    cs=layout['coordinates'];ys=assessments['latitude']['region_indices'];xs=assessments['longitude']['region_indices']
    with h5py.File(old.native.MemoryViewFile(raw),'r') as f:
        v=f['ldd'];a=attributes(v);storage(v)
        require(v.ndim==2 and v.dtype.kind in ('i','u') and v.dtype.itemsize in (1,2,4),'Native integer LDD required')
        axes=[]
        for dim in v.dims:
            scales=list(dim.values());require(len(scales)==1,'One explicit scale per LDD axis required');axes.append(scales[0].name.lstrip('/'))
        require(len(axes)==2 and set(axes)=={c['name'] for c in cs.values()},'LDD coordinate dimensions differ')
        expected=tuple(len(vectors[next(axis for axis,c in cs.items() if c['name']==name)]) for name in axes)
        require(v.shape==expected,'LDD native shape differs')
        unqualified=read(root/'ldd.raw_region.json')
        require(unqualified['row_indices']==ys and unqualified['column_indices']==xs and unqualified['axes']==axes,'Qualified field indices differ from retained logical probe')
        require(a.get('units') in ('-','1') and scalar(a,'scale_factor',1)==1 and scalar(a,'add_offset',0)==0 and str(a.get('_Unsigned','false')).lower()=='false','LDD units/packing differ')
        fills=[]
        for key in ('_FillValue','missing_value'):
            value=a.get(key,[])
            for val in value if isinstance(value,list) else [value]:
                require(isinstance(val,(int,float)) and math.isfinite(val) and val==int(val) and not 1<=val<=9,'Ambiguous LDD missing code');fills.append(int(val))
        region=[];original=[]
        for y in ys:
            row=[];original_row=[]
            for x in xs:
                index=tuple(y if name==cs['latitude']['name'] else x for name in axes);value=int(v[index]);original_row.append(value)
                if value in fills:value=None
                else:require(1<=value<=9,'Malformed regional LDD code')
                row.append(value)
            region.append(row);original.append(original_row)
        require(region[4][4] is not None,'Frozen LDD cell is missing')
        with netCDF4.Dataset('coordinate_diagnostic',mode='r',memory=raw) as independent:
            independent.set_auto_maskandscale(False)
            for axis,c in cs.items():
                q=independent.variables[c['name']];q.set_auto_maskandscale(False)
                require(q.dimensions==(c['name'],) and np.array_equal(q[:],vectors[axis]),'Independent coordinate decode differs')
            q=independent.variables['ldd'];q.set_auto_maskandscale(False)
            require(q.dimensions==tuple(axes) and q.shape==v.shape and q.dtype==v.dtype,'Independent field dimension/type differs')
            keys=('units','scale_factor','add_offset','_Unsigned','_FillValue','missing_value')
            norm=lambda d:{k:val if isinstance(val,list) else [val] for k,val in d.items()}
            require(norm({k:attr(q.getncattr(k)) for k in keys if k in q.ncattrs()})==norm({k:a[k] for k in keys if k in a}),'Independent scientific attributes differ')
            for iy,y in enumerate(ys):
                for ix,x in enumerate(xs):
                    require(int(q[tuple(y if name==cs['latitude']['name'] else x for name in axes)])==original[iy][ix],'Independent LDD scalar differs')
    proof=dict(region_values=region,original_integer_values=original,region_order='north_to_south_rows_west_to_east_columns',
        fixed_scalar=region[4][4],independent_values_checked=81,decoded_values_not_compressed_byte_offsets=True)
    old.native.save(root,'ldd.decoded_region.json',proof);return proof


def physical(p,assessments,decoded):
    region_keys={}
    for axis in ('latitude','longitude'):
        previous=p['uparea']['region_'+axis+'s'];kind=p['uparea']['coordinate_support'][axis]['native_type']
        keys=[round(v*100) for v in previous]
        require(all(abs(v-k/100)<=old.native.old.coordinate_precision(v,kind)+2*math.ulp(k/100) for v,k in zip(previous,keys)),'Prior area support is not canonical grid')
        require(keys==assessments[axis]['region_canonical_centidegrees'],'Area/LDD nominal region indices differ');region_keys[axis]=keys
    r=old.physical_summary(dict(uparea_native_proof=p['uparea']))
    r.update(shared_nominal_grid_support_verified=True,bitwise_native_grid_equality=all(p['uparea']['region_'+axis+'s']==assessments[axis]['region_actual'] for axis in assessments),
        comparison_basis='Same canonical nominal cell indices with separately explicit encoding-rounding bounds',
        canonical_region_centidegrees=region_keys,routing=old.native.old.contributors(decoded['region_values'],(4,4)))
    return r


class Budget(old.Budget):
    def before(self,task):
        require(time.monotonic()<self.deadline,'Finite diagnostic deadline');old.check_peak()
        require(task==dict(kind='whole',method='GET',url=self.parent_url,filename=old.native.old.FILES[1],version=1,expected_size=ENTITY_BYTES,body_cap=ENTITY_BYTES),'Only explicitly authorized same-entity recapture allowed')
        require(self.c['attempts']==6 and self.c['body']+ENTITY_BYTES<=LIMITS['body_wire_bytes'] and self.c['header']+16384<=LIMITS['header_bytes'],'Cumulative diagnostic allowance exhausted')
        self.guard(incoming=max(0,LIMITS['retained_bytes']-old.native.retained(self.root)));old.check_peak()
        self.event('request',request=7,method='GET',url=self.parent_url,body_reservation=ENTITY_BYTES,header_reservation=16384,
            policy=old.native.POLICY,purpose='explicit_same_entity_coordinate_diagnostic_recapture')
        self.c['attempts']=7;self.current=7


def reconcile(path,p):
    costs=dict(p['costs']);active=None;tail=False
    raw=Path(path).read_bytes() if Path(path).exists() else b'';require(len(raw)<=8192,'Bounded diagnostic ledger')
    if raw and not raw.endswith(b'\n'):tail=True
    for line in raw.splitlines()[:-1] if tail else raw.splitlines():
        row=json.loads(line)
        if row['event']=='request':
            require(active is None and costs['attempts']==6 and row['request']==7 and row['method']=='GET' and row['url']==p['url'] and row['body_reservation']==ENTITY_BYTES and row['header_reservation']==16384 and row['policy']==old.native.POLICY and row['purpose']=='explicit_same_entity_coordinate_diagnostic_recapture','Unqualified diagnostic request')
            active=row;costs['attempts']=7
        elif row['event']=='response_headers':require(active is not None and row['request']==7,'Unowned diagnostic headers')
        elif row['event']=='request_settled':
            require(active is not None and row['request']==7 and type(row['clean']) is bool,'Unowned diagnostic settlement');new=row['cumulative']
            require(set(new)==set(costs) and all(type(v)is int and v>=0 for v in new.values()) and new['attempts']==7,'Invalid diagnostic costs')
            for key in ('body','header'):
                delta=new[key]-costs[key];uncertainty=new['uncertain_'+key]-costs['uncertain_'+key]
                require(0<=uncertainty<=delta<=active[key+'_reservation'],'Costs outside diagnostic reservation')
            require(row['clean'] or new['body']-costs['body']==ENTITY_BYTES,'Unclean body not fully reserved');costs=new;active=None
        else:raise ValueError('Unknown diagnostic ledger event')
    if active:
        for key in ('body','header'):costs[key]+=active[key+'_reservation'];costs['uncertain_'+key]+=active[key+'_reservation']
    require(costs['attempts']<=7 and costs['body']<=LIMITS['body_wire_bytes'] and costs['header']<=LIMITS['header_bytes'],'Cumulative diagnostic exposure exceeded')
    return dict(costs=costs,unsettled=active is not None,incomplete_tail=tail)


def execute(plan_path,authorization_path,guard,transport=None):
    p=read(plan_path);a=read(authorization_path);require(p==plan(),'Frozen coordinate diagnostic plan differs')
    require(a.get('kind')=='glofas_coordinate_diagnostic_authorization_v1' and a.get('root_review_approved')is True and a.get('plan')==identity(plan_path) and a.get('sources')==sources() and a.get('limits')==LIMITS and a.get('output')==str(OUTPUT),'Exact new diagnostic authority required')
    expiry=datetime.fromisoformat(a['expires_utc'].replace('Z','+00:00'));require(expiry.tzinfo and datetime.now(timezone.utc)<expiry,'Diagnostic authority expired')
    require(OUTPUT.is_dir() and OUTPUT.resolve()==OUTPUT,'Exact prepared diagnostic root required')
    lockpath=OUTPUT/'packet.lock';require(not lockpath.is_symlink(),'Diagnostic lock cannot be symlink')
    with lockpath.open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(not (OUTPUT/'network.used.json').exists() and not (OUTPUT/'requests.jsonl').exists(),'Diagnostic recapture is single-use')
        guard(incoming=max(0,LIMITS['retained_bytes']-old.native.retained(OUTPUT)))
        old.native.save(OUTPUT,'network.used.json',dict(plan=identity(plan_path),authorization=identity(authorization_path)))
        b=Budget(OUTPUT,guard,time.monotonic()+min(300,(expiry-datetime.now(timezone.utc)).total_seconds()),dict(costs=p['parent']['costs'],prior_keys=[]));b.parent_url=p['parent']['url']
        result=dict(kind='glofas_coordinate_diagnostic_receipt_v1',status='HOLD',error=None,plan=identity(plan_path),authorization=identity(authorization_path),sources=sources(),parent_receipt=p['parent']['receipt'],**FLAGS)
        try:
            task=dict(kind='whole',method='GET',url=p['parent']['url'],filename=old.native.old.FILES[1],version=1,expected_size=ENTITY_BYTES,body_cap=ENTITY_BYTES)
            raw,headers,sha=(transport or old.native.request_once)(task,b)
            result.update(entity_bytes=len(raw),entity_SHA256=sha)
            require(len(raw)==ENTITY_BYTES and sha==hashlib.sha256(raw).hexdigest()==ENTITY_SHA,'Diagnostic recapture is not exact previous entity')
            old.check_peak();vectors,layout=capture(raw,OUTPUT);result['capture']=identity(OUTPUT/'ldd.coordinate_capture.json')
            assessments={axis:assess_axis(vectors[axis],vectors[axis].dtype,axis,layout['coordinates'][axis]['attributes']) for axis in vectors}
            result['coordinate_assessments']=old.native.save(OUTPUT,'coordinate.assessments.json',assessments)
            require(all(v['status']=='PASS' for v in assessments.values()),'Coordinate contract HOLD; complete captured vectors retained')
            decoded=decode_field(raw,OUTPUT,vectors,layout,assessments);old.check_peak()
            result['native_region']=identity(OUTPUT/'ldd.decoded_region.json');result['physical']=physical(p['parent'],assessments,decoded)
            result['status']='NOMINAL_GRID_AND_NATIVE_REGION_VERIFIED_PHYSICAL_CORRESPONDENCE_REQUIRES_REVIEW'
        except Exception as error:result['error']=dict(type=type(error).__name__,message=str(error)[:300])
        result['accounting']=reconcile(OUTPUT/'requests.jsonl',p['parent']);result['costs']=result['accounting']['costs']
        if result['accounting']['unsettled'] or result['accounting']['incomplete_tail']:result['status']='HOLD'
        else:require(result['costs']==b.c,'Diagnostic durable costs differ')
        result['full_native_file_saved']=False;result['finished_utc']=datetime.now(timezone.utc).isoformat()
        try:guard(incoming=max(0,LIMITS['retained_bytes']-old.native.retained(OUTPUT)))
        except Exception as error:result.update(status='HOLD_RESOURCE_BOUNDARY',resource_error=str(error)[:240])
        result['observed_worker_peak_RSS_bytes']=old.peak_rss_bytes()
        if result['observed_worker_peak_RSS_bytes']>LIMITS['observed_peak_RSS_bytes']:result['status']='HOLD_PEAK_RSS'
        result['retained_evidence']=[identity(OUTPUT/name) for name in ('ldd.signature.bin','ldd.layout.json','latitude.decoded_vector.bin','longitude.decoded_vector.bin','ldd.coordinate_capture.json','ldd.scientific_attributes.json','ldd.raw_region.json','ldd.coordinate_oracle.json','coordinate.assessments.json','ldd.decoded_region.json') if (OUTPUT/name).exists()]
        encoded=(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode();require(len(encoded)<=16384,'Bounded diagnostic receipt')
        old.native.write(OUTPUT,'receipt.json',encoded,reserve=0);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--authorization',type=Path,required=True)
    parser.add_argument('--execute',action='store_true',required=True)
    args=parser.parse_args();a=read(args.authorization)
    require(a.get('kind')=='glofas_coordinate_diagnostic_authorization_v1' and a.get('root_review_approved')is True,'Root-reviewed diagnostic authority required before loading guard')
    helper=checked(a['guard_helper']);spec=importlib.util.spec_from_file_location('_coordinate_root_guard',helper)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    result=execute(args.plan,args.authorization,module.resource_guard)
    print(json.dumps(dict(status=result['status'],source_adopted=False,model_fits_started=0)))


if __name__=='__main__':main()
