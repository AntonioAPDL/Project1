#!/usr/bin/env python3
"""Read existing weather RDS once; reconcile hash-reference comparison only."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/terminal_reconciliation_20261210_r01')
ORIGINAL=BASE/'sources/qualify_current_weather_reader.py'
ORIGINAL_SHA='49367c794c383e0d173cbc56caf9acbaf373f46675883534430e1f6896d659e9'
KIND='current_weather_existing_rds_reconciliation_v1'
AUTH_KIND='current_weather_existing_rds_reconciliation_authorization_v1'
ANCESTRY=('completion','manifest','producer_source','daily_means','native_provenance','catalogue')
CAP=256*1024
FINAL=datetime(2026,12,11,20,tzinfo=timezone.utc)
FALSE_FLAGS=('source_adopted','source_editions_qualified','historical_availability_qualified','fitting_authorized',
 'all_nine_model_consumers_qualified','common_input_release_accepted','model_mapping_executed',
 'converter_rerun','native_decoding_repeated','original_hold_replaced')


def require(ok,message):
    if not ok:raise ValueError(message)


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result


def original():
    require(ORIGINAL.is_file()and not ORIGINAL.is_symlink()and hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()==ORIGINAL_SHA,
        'Exact preserved failed reader source required before import')
    module=load(ORIGINAL,'_readback_original_reader')
    require(module.identity(ORIGINAL)['sha256']==ORIGINAL_SHA,'Exact preserved failed reader source required')
    return module


def reference_equal(a,b):
    """Exact named SHA identity; numeric storage type/order is immaterial."""
    for ref in(a,b):
        require(isinstance(ref,dict)and set(ref)=={'path','bytes','sha256'},'Exact three-field hash reference required')
        require(type(ref['path'])is str and Path(ref['path']).is_absolute()and type(ref['sha256'])is str and
            len(ref['sha256'])==64 and all(c in '0123456789abcdef'for c in ref['sha256']),'Malformed path/hash')
        number=ref['bytes'];require(type(number)in(int,float)and math.isfinite(number)and 0<=number<2**53 and number==int(number),'Exact finite integral bytecount required')
    require(a==b,'Changed producer ancestry reference')
    return True


def retained_evidence(p,helper):
    old=helper.read(helper.checked(p['original_plan']));failure=helper.read(helper.checked(p['original_failure']))
    require(failure.get('kind')=='current_weather_reader_diagnostic_v1'and failure.get('status')=='HOLD'and
        failure.get('plan')==p['original_plan']and failure.get('reason',{}).get('message')==
        'Actual current-reader R child failed; retain bounded evidence','Exact preserved failed original reader required')
    helper.checked(p['original_authorization']);require(failure['authorization']==p['original_authorization'],'Original failure authority differs')
    auth=helper.read(p['original_authorization']['path'])
    require(auth['executor']==p['original_executor']and auth['plan']==p['original_plan'],'Original executor/plan authority differs')
    require(helper.checked(p['original_log']).read_text()=='Error: Producer ancestry changed completion\nExecution halted\n','Exact observed ancestry failure required')
    require(p['origin']==old['origin']=='2021-01-23'and p['repository']==old['repository']and p['code']==old['code']and
        p['retained']==old['retained']and p['rscript']==old['rscript'],'Original current code/input/R environment changed')
    require(p['original_executor']==old['executor']and p['original_executor']['sha256']==ORIGINAL_SHA,'Original reader source differs')
    require(helper.code_closure(p['repository'])==p['code'],'Unchanged27-file current code closure required')
    for ref in list(p['code'].values())+list(p['retained'].values())+list(p['generated'].values())+[p['rscript'],p['executor'],p['original_executor']]:helper.checked(ref)
    new=helper.read(p['generated']['validation_receipt']['path']);prior=helper.read(p['retained']['validation_receipt']['path'])
    for key in ANCESTRY:
        reference_equal(new[key],prior[key]);helper.checked(new[key])
    expected=Path(old['output'])/'converted'
    for key,name in [('validation_receipt','validation_receipt.json'),('weather_summary','weather_summary.rds'),('fixed_point','fixed_point.json'),('lineage','lineage.json')]:
        require(p['generated'][key]['path']==str(expected/name),'Existing conversion output path differs')
        if key!='validation_receipt':require(new[key]==p['generated'][key],'Existing generated artifact differs from preparation receipt')
    require(new['validator']==p['code']['R/calibration/shared_inputs_v2.R']and new['status']=='prepared_unqualified'and
        new['daily_rows']==28 and new['native_field_references']==448 and new['native_decoding_repeated']is False and
        new['conditional_bounds_are_forecast_uncertainty']is False and new['history_or_response_columns_read']is False and
        new['network_requests']==new['model_fits_started']==0,'Existing preparation authority/shape changed')
    for key in ('source_adopted','source_editions_qualified','historical_availability_qualified','fitting_authorized'):
        require(new[key]is False,'Existing preparation source policy changed')
    return old


def make_plan(original_plan_path,output):
    h=original();old=h.read(original_plan_path);root=Path(old['output'])
    require(Path(output).is_absolute()and not Path(output).exists(),'Fresh absolute readback output required')
    failure=h.read(root/'receipt.json');validation=h.read(root/'converted/validation_receipt.json')
    p=dict(kind=KIND,schema_version=1,origin=old['origin'],repository=old['repository'],output=str(output),
        executor=h.identity(Path(__file__).resolve()),original_executor=old['executor'],original_plan=h.identity(original_plan_path),
        original_failure=h.identity(root/'receipt.json'),original_authorization=failure['authorization'],
        original_log=h.identity(root/'r.stderr.log'),code=old['code'],retained=old['retained'],rscript=old['rscript'],
        generated=dict(validation_receipt=h.identity(root/'converted/validation_receipt.json'),
            **{k:validation[k]for k in('weather_summary','fixed_point','lineage')}),
        limits=dict(retained_bytes=CAP,seconds=180,log_bytes=4096,workers=1,r_children=1),
        reconciliation='named_hash_reference_fields_exact_numeric_value_only_no_typed_data_relaxation',
        network_requests=0,model_fits_started=0,**{k:False for k in FALSE_FLAGS})
    retained_evidence(p,h);return p


R_READBACK=r'''
args <- commandArgs(trailingOnly=TRUE)
p <- jsonlite::read_json(args[[1L]],simplifyVector=FALSE)
need <- function(ok,text) if (!isTRUE(ok)) stop(text,call.=FALSE)
id <- function(path) list(path=normalizePath(path,mustWork=TRUE),bytes=unname(file.info(path)$size),sha256=digest::digest(file=path,algo="sha256"))
valid_ref <- function(a) is.list(a) && length(a)==3L && !anyDuplicated(names(a)) && setequal(names(a),c("path","bytes","sha256")) &&
  is.character(a$path) && length(a$path)==1L && !is.na(a$path) && startsWith(a$path,"/") &&
  typeof(a$bytes) %in% c("integer","double") && length(a$bytes)==1L && is.finite(a$bytes) && a$bytes>=0 && a$bytes<2^53 && a$bytes==floor(a$bytes) &&
  is.character(a$sha256) && length(a$sha256)==1L && !is.na(a$sha256) && grepl("^[0-9a-f]{64}$",a$sha256)
same_ref <- function(a,b) valid_ref(a) && valid_ref(b) && identical(a$path,b$path) && isTRUE(a$bytes==b$bytes) && identical(a$sha256,b$sha256)
check <- function(ref) need(same_ref(id(ref$path),ref),"Bound readback input changed")
all_refs <- c(p$code,p$retained,p$generated,list(p$executor,p$rscript,p$original_executor,p$original_plan,p$original_failure,p$original_authorization,p$original_log))
for (ref in all_refs) check(ref)
expected <- jsonlite::read_json(p$retained$r_environment$path,simplifyVector=FALSE)
actual <- list(R_version=R.version.string,packages=list(digest=as.character(utils::packageVersion("digest")),jsonlite=as.character(utils::packageVersion("jsonlite"))))
need(identical(actual$R_version,expected$R_version) && identical(actual$packages,expected$packages),"Actual R/package environment differs")
block <- function(...) stop("Offline existing-RDS readback forbids network",call.=FALSE)
for (pair in list(c("base","url"),c("base","socketConnection"),c("utils","download.file"))) {
 ns <- asNamespace(pair[[1L]]); name <- pair[[2L]]
 if (exists(name,envir=ns,inherits=FALSE)) {unlockBinding(name,ns);assign(name,block,envir=ns);lockBinding(name,ns)}
}
receipt <- jsonlite::read_json(p$generated$validation_receipt$path,simplifyVector=FALSE)
old_receipt <- jsonlite::read_json(p$retained$validation_receipt$path,simplifyVector=FALSE)
new <- readRDS(p$generated$weather_summary$path); old <- readRDS(p$retained$weather_summary$path)
need(identical(new$days,old$days) && identical(new$provenance,old$provenance) && identical(new,old),"Typed existing-RDS readback differs")
need(nrow(new$days)==28L && ncol(new$days)==17L && nrow(new$provenance$native_fields)==448L,"Readback shape differs")
need(identical(new$days$target_date,as.character(as.Date(p$origin)+1:28)),"Readback target dates differ")
need(length(unique(new$provenance$native_fields$message_sha256))==448L,"Native field identities duplicate")
columns <- c("precip_mm","soil_m3_m3","precip_numerical_bound_mm","soil_numerical_bound_m3_m3")
need(all(vapply(new$days[columns],function(x)is.numeric(x)&&length(x)==28L&&all(is.finite(x))&&all(x>=0),TRUE)),"Physical values/bounds differ")
owner <- new.env(parent=baseenv())
sys.source(file.path(p$repository,"R/calibration/shared_inputs_v2.R"),envir=owner)
validated <- owner$shared_inputs_mean_weather_v3(new,p$origin)
need(identical(validated$summary,new$days) && identical(validated$representation$provenance,new$provenance),"Current reader typed validation differs")
fixed_new <- jsonlite::read_json(p$generated$fixed_point$path,simplifyVector=FALSE)
fixed_old <- jsonlite::read_json(p$retained$fixed_point$path,simplifyVector=FALSE)
need(identical(fixed_new,fixed_old) && identical(p$generated$fixed_point$sha256,p$retained$fixed_point$sha256),"Fixed point differs")
for (key in c("completion","manifest","producer_source","daily_means","native_provenance","catalogue"))
 need(same_ref(receipt[[key]],old_receipt[[key]]),paste("Named producer ancestry differs",key))
need(same_ref(receipt$validator,p$code[["R/calibration/shared_inputs_v2.R"]]),"Current validator identity differs")
need(identical(receipt$status,"prepared_unqualified") && identical(receipt$source_adopted,FALSE) &&
 identical(receipt$fitting_authorized,FALSE) && identical(receipt$source_editions_qualified,FALSE) &&
 identical(receipt$historical_availability_qualified,FALSE) && receipt$network_requests==0 && receipt$model_fits_started==0 &&
 identical(receipt$history_or_response_columns_read,FALSE),"Source authority differs")
probe <- id(receipt$completion$path)
diagnosis <- list(reference_list_identical=identical(probe,old_receipt$completion),
 fresh_identity_bytes_type=typeof(probe$bytes),json_reference_bytes_type=typeof(old_receipt$completion$bytes),
 exact_named_reference_equal=same_ref(probe,old_receipt$completion),
 interpretation="R integer/double storage and named-field ordering are excluded only from hash-reference identity; typed data remain identical")
for (ref in all_refs) check(ref)
result <- list(kind="current_weather_existing_rds_readback_v1",status="PASS_EXISTING_RDS_READBACK_ONLY",origin=p$origin,
 actual_r_environment=actual,daily_rows=28L,daily_columns=17L,physical_mean_values=56L,conditional_numerical_bound_values=56L,
 native_field_rows=448L,exact_typed_object_equal=TRUE,exact_daily_columns_equal=TRUE,exact_native_provenance_equal=TRUE,
 exact_fixed_point_equal=TRUE,producer_ancestry_equal=TRUE,current_reader_revalidated=TRUE,current_validator=receipt$validator,
 diagnosis=diagnosis,conversion_receipt=p$generated$validation_receipt,source_adopted=FALSE,source_editions_qualified=FALSE,
 historical_availability_qualified=FALSE,fitting_authorized=FALSE,model_mapping_executed=FALSE,
 all_nine_model_consumers_qualified=FALSE,common_input_release_accepted=FALSE,converter_rerun=FALSE,
 native_decoding_repeated=FALSE,original_hold_replaced=FALSE,network_requests=0L,model_fits_started=0L)
jsonlite::write_json(result,file.path(p$output,"readback.json"),auto_unbox=TRUE,pretty=TRUE,digits=17,null="null")
'''


def validate_readback(p,value,h):
    require(value.get('kind')=='current_weather_existing_rds_readback_v1'and
        value.get('status')=='PASS_EXISTING_RDS_READBACK_ONLY'and value.get('origin')==p['origin'],'Actual existing-RDS readback required')
    for key,n in dict(daily_rows=28,daily_columns=17,physical_mean_values=56,conditional_numerical_bound_values=56,
        native_field_rows=448,network_requests=0,model_fits_started=0).items():
        require(type(value.get(key))is int and value[key]==n,'Exact readback count required: '+key)
    for key in('exact_typed_object_equal','exact_daily_columns_equal','exact_native_provenance_equal','exact_fixed_point_equal','producer_ancestry_equal','current_reader_revalidated'):
        require(value.get(key)is True,'Typed readback check failed: '+key)
    require(all(value.get(key)is False for key in FALSE_FLAGS),'Readback authority widened')
    require(value['current_validator']==p['code']['R/calibration/shared_inputs_v2.R']and
        value['conversion_receipt']==p['generated']['validation_receipt'],'Current reader/retained conversion changed')
    expected=h.read(h.checked(p['retained']['r_environment']))
    require(value['actual_r_environment']=={k:expected[k]for k in('R_version','packages')},'Actual R environment differs')
    require(value.get('diagnosis',{}).get('exact_named_reference_equal')is True,'Named reference diagnostic missing')


def execute(plan_path,authorization_path,guard,*,runner=None):
    h=original();p=h.read(plan_path);a=h.read(authorization_path);pref=h.identity(plan_path)
    require(p.get('kind')==KIND and p.get('schema_version')==1 and p['executor']==h.identity(Path(__file__).resolve()),'Exact new readback source required')
    require(a.get('kind')==AUTH_KIND and a.get('root_review_approved')is True and a.get('plan')==pref and
        a.get('executor')==p['executor']and a.get('maximum_retained_bytes')==CAP and a.get('maximum_r_children')==1 and
        a.get('network_requests')==a.get('model_fits_started')==0,'Explicit one-child no-converter authority required')
    require(p['limits']==dict(retained_bytes=CAP,seconds=180,log_bytes=4096,workers=1,r_children=1)and
        all(p.get(k)is False for k in FALSE_FLAGS),'Fixed bounded readback scope required')
    expiry=h.stamp(a['expires_utc']);require(expiry<=FINAL,'Finite inherited overall deadline required')
    out=Path(p['output']);marker=out.parent/(out.name+'.used.json')
    require(out.is_absolute()and out.parent.is_dir()and not out.exists()and not marker.exists(),'Exclusive one-shot readback output required')
    bridge=load(h.checked(a['bridge_source']),'_existing_readback_bridge')
    def verify():
        require(h.stamp()<expiry,'Readback authority expired')
        h.checked(pref);h.checked(a['executor']);retained_evidence(p,h)
        bridge.validate_certificate(a['bridge_certificate']);bridge.validate_supervisor_handoff(a['supervisor_handoff'])
        h.terminal_pass(a['terminal_completion'],p['origin'],p['retained']['completion'])
    def size():
        return sum(x.stat().st_size for x in out.rglob('*')if x.is_file())if out.exists()else 0
    def capacity():
        used=size()+(marker.stat().st_size if marker.exists()else 0);require(used<=CAP,'Readback retention cap exceeded');guard(incoming=CAP-used)
    def check():
        require(h.stamp()<expiry,'Readback authority expired');capacity();require(h.stamp()<expiry,'Readback authority expired after guard')
    verify();check();h.put(marker,dict(plan=pref,authorization=h.identity(authorization_path),r_children_allowed=1));out.mkdir()
    result=dict(kind=KIND,status='HOLD',plan=pref,authorization=h.identity(authorization_path),original_failure=p['original_failure'],
        original_log=p['original_log'],existing_conversion_receipt=p['generated']['validation_receipt'],network_requests=0,model_fits_started=0,
        scope='One existing-RDS current-reader readback; original converter HOLD preserved',**{k:False for k in FALSE_FLAGS})
    try:
        verify();check();require(h.stamp()<expiry,'Readback authority expired before R launch')
        if runner is None:
            h.R_READBACK=R_READBACK
            h.run_r(plan_path,p,check)
        else:runner(plan_path,p,check)
        verify();comparison=h.identity(out/'readback.json');validate_readback(p,h.read(h.checked(comparison)),h);check()
        result.update(status='PASS_EXISTING_RDS_READBACK_ONLY',comparison=comparison,actual_r_children=1)
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError)as error:
        result['reason']=dict(type=type(error).__name__,message=str(error)[:512])
    require(size()+marker.stat().st_size+16384<=CAP,'Readback closure margin exceeded');guard(incoming=16384)
    if h.stamp()>=expiry:result.update(status='HOLD',reason=dict(type='Hold',message='Readback authority expired; local closure only'))
    result['finished_utc']=h.stamp().isoformat();receipt=h.put(out/'receipt.json',result);capacity()
    return dict(status=result['status'],receipt=receipt)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--authorization',type=Path,required=True);args=parser.parse_args()
    h=original();a=h.read(args.authorization);helper=load(h.checked(a['guard_helper']),'_existing_readback_root_guard')
    print(json.dumps(execute(args.plan,args.authorization,helper.resource_guard)))
