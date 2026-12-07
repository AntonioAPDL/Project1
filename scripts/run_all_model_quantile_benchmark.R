#!/usr/bin/env Rscript
# Guarded native synthetic route; optional compact captures change no mathematics.
main <- function() {
args<-commandArgs(TRUE);stopifnot(length(args)==7L)
source_root<-normalizePath(args[1]);out<-args[2];fixture<-normalizePath(args[3])
route<-args[4];family<-args[5];mode<-args[6];p0<-as.numeric(args[7])
stopifnot(route %in% c('U','drop','keep'),family %in% c('al','exal'),mode %in% c('capture','profile','timing'),p0 %in% c(.05,.2,.35,.5,.65,.8,.95))
self<-sub('^--file=','',grep('^--file=',commandArgs(FALSE),value=TRUE));control_root<-dirname(dirname(normalizePath(self)))
source(file.path(control_root,'R/model_audit/all_model_optimization_guards.R'))
source(file.path(control_root,'R/model_audit/all_model_gaussian_benchmark.R'))
native_identity<-agb_build_identity(file.path(source_root,'sampling_exal.cpp'))
Sys.setenv(MODEL_AUDIT_NATIVE_BUILD_KEY=agb_hash(native_identity))
spec<-jsonlite::read_json(file.path(fixture,'fixture_manifest.json'),simplifyVector=TRUE)
files<-setNames(file.path(fixture,names(spec$files)),names(spec$files))
model<-paste(if(family=='al')'AL'else'exAL',switch(route,U='U-T1',drop='M-T0',keep='M-T1'),sep='-')
guard<-amo_guard_inputs(file.path(fixture,'fixture_manifest.json'),files,spec$history_rows,
 '2010-01-01',spec$origin,out,model,protected_roots=c(control_root,source_root),repo_root=source_root)
Sys.setenv(MODEL_AUDIT_CAPTURE_MODE=if(mode=='capture')'full'else'compact')
old<-getwd();on.exit(setwd(old));setwd(source_root)
env<-new.env(parent=globalenv())
adapter_args<-c(route,family,'sample',fixture,out,as.character(p0),'short','structured_ig')
env$commandArgs<-function(trailingOnly=FALSE)if(trailingOnly)adapter_args else base::commandArgs(FALSE)
if(mode=='profile') {
 prof_temp<-tempfile('quantile_Rprof_',tmpdir=tempdir());Rprof(prof_temp,interval=.01)
 on.exit(Rprof(NULL),add=TRUE)
}
t0<-proc.time();base::source(file.path(control_root,'scripts/run_quantile_audit_integration.R'),local=env)
if(mode=='profile'){Rprof(NULL);file.copy(prof_temp,file.path(out,'fit_Rprof.out'))}
elapsed<-proc.time()-t0
jsonlite::write_json(guard,file.path(out,'scope_guard.json'),auto_unbox=TRUE,pretty=TRUE)
libs<-lapply(getLoadedDLLs(),function(d)list(name=d[['name']],path=d[['path']],sha256=if(file.exists(d[['path']]))agb_file_hash(d[['path']])else NA_character_))
native_names<-c('sampling_exal.cpp','sampling_truncnorm.cpp',switch(route,U='kalman.cpp',drop='DISC_kalman_synth.cpp',keep='DISC_kalman_synth_transfer_forecast.cpp'))
native_sources<-setNames(vapply(file.path(source_root,native_names),agb_file_hash,''),native_names)
cache_root<-normalizePath(file.path(dirname(out),'native_cache'),mustWork=TRUE)
owned<-Filter(function(x)startsWith(x$path,paste0(cache_root,'/')),libs)
stopifnot(length(owned)==3L)
for(nm in native_names) {
 prefix<-paste0(cache_root,'/',nm,'_',native_sources[[nm]],'_',Sys.getenv('MODEL_AUDIT_NATIVE_BUILD_KEY'),'/')
 stopifnot(sum(vapply(owned,function(x)startsWith(x$path,prefix)&&!is.na(x$sha256),FALSE))==1L)
}
jsonlite::write_json(list(schema_version=1L,kind='bounded_quantile_driver_benchmark',source_root=source_root,
 mode=mode,model=model,p0=p0,history_rows=spec$history_rows,sweeps=4L,draws=64L,
 elapsed_seconds=unname(elapsed[['elapsed']]),cpu_seconds=unname(sum(elapsed[c('user.self','sys.self')])),
 loaded_libraries=libs,native_sources=native_sources,owned_native_libraries=owned,
 build_identity=native_identity,capture_mode=Sys.getenv('MODEL_AUDIT_CAPTURE_MODE')),
 file.path(out,'timings.json'),pretty=TRUE,auto_unbox=TRUE)
evidence<-jsonlite::read_json(file.path(out,'evidence.json'),simplifyVector=FALSE)
stopifnot(length(evidence$rows)==7L,all(vapply(evidence$rows,function(r)identical(r$status,'pass'),FALSE)),length(evidence$warnings)==0L)
}
main()
