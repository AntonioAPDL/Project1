#!/usr/bin/env Rscript
args<-commandArgs(TRUE);stopifnot(length(args)%in%c(1L,2L))
Sys.setenv(QUANTILE_OPTIMIZATION_SOURCE_ROOT=normalizePath(getwd(),mustWork=TRUE))
out<-args[1];stage<-if(length(args)==2L)args[2]else'infrastructure'
stopifnot(!file.exists(out),stage%in%c('infrastructure','scientific','final'))
files<-c('test_all_model_optimization_guards.R','test_all_model_gaussian_benchmark_contract.R','test_quantile_optimization_components.R',
 'test_all_model_optimization_output_comparison.R','test_quantile_optimization_equivalence.R','test_gaussian_g1_component_contract.R',
 'test_quantile_quadrature_representation.R','test_quantile_validated_terms.R')
if(stage%in%c('scientific','final'))files<-c(files,'test_model_audit_gaussian_core.R','test_ndlm_univar_wh_recursions.R',
 'test_ndlm_forecast_sampling_controls.R','test_post_quantile_synthesis_rearrangement.R','test_post_quantile_subset_contract.R',
 'test_univar_featurecov_design_contract.R','test_covariate_feature_engineering.R','test_exdqlm_multivar_structure_contract.R',
 'test_ndlm_hist_forward_retention.R')
dir.create(out,recursive=TRUE);rows<-list()
for(file in files) {
 result<-tryCatch(testthat::test_file(file.path('tests/testthat',file),reporter='silent',stop_on_failure=FALSE,stop_on_warning=FALSE),error=identity)
 if(inherits(result,'error'))rows[[length(rows)+1L]]<-list(id=file,status='inconclusive',scope=stage,detail=conditionMessage(result))else {
  d<-as.data.frame(result)
  for(i in seq_len(nrow(d)))rows[[length(rows)+1L]]<-list(id=paste(file,d$test[i],sep='/'),
   status=if(d$failed[i]>0L||d$error[i])'fail'else if(d$skipped[i])'not_run'else'pass',scope=stage,
   metrics=as.list(d[i,intersect(c('nb','failed','skipped','error','warning','passed'),names(d)),drop=FALSE]),
   detail=paste(capture.output(print(d$result[[i]])),collapse='\n'))
 }
 jsonlite::write_json(list(schema_version=1L,kind='all_model_optimization_regressions',rows=rows),file.path(out,'evidence.json'),pretty=TRUE,auto_unbox=TRUE,null='null')
}
if(!length(rows)||any(vapply(rows,function(r)r$status!='pass',FALSE)))quit(status=1L)
