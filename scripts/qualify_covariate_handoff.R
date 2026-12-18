#!/usr/bin/env Rscript
a<-commandArgs(TRUE);stopifnot(length(a)==3L)
repo<-normalizePath(a[1],mustWork=TRUE);carry<-normalizePath(a[2],mustWork=TRUE);out<-a[3]
stopifnot(!file.exists(out));dir.create(out,recursive=TRUE)
source(file.path(repo,'R/calibration/covariate_study_inputs.R'))
owner<-covariate_study_inputs(file.path(repo,'config/current_study_input_release.json'),carry,repo)
batch<-jsonlite::read_json(file.path(repo,'config/current_gaussian_screen_execution.json'),simplifyVector=FALSE)
frozen<-jsonlite::read_json(batch$manifest$path,simplifyVector=FALSE)$repo
old<-new.env(parent=globalenv());sys.source(file.path(frozen,'R/calibration/adopted_study_inputs.R'),envir=old)
baseline<-old$adopted_study_inputs(file.path(frozen,'config/current_study_input_release.json'),frozen)
origins<-c('2021-01-23','2021-03-24','2021-05-23','2021-07-22','2021-09-20','2021-11-19')
recipes<-c('ppt_soil','ppt_soil_antecedent','ppt_soil_interaction','ppt_soil_antecedent_interaction')
rows<-list();summaries<-list();parity<-list()
for(origin in origins) {
  base<-baseline$view(origin)
  for(recipe in recipes) {
    x<-owner$view(origin,recipe);v<-x$view;f<-v$features
    stopifnot(identical(v$observations,base$view$observations),
      identical(v$physical$history,base$view$physical$history),
      identical(v$physical$forecast_weather_means,base$view$physical$forecast_weather_means),
      !is.null(x$products$products),!is.null(base$products$products),
      identical(x$products$products,base$products$products),
      identical(x$products$physical_array_identity_sha256,base$products$physical_array_identity_sha256))
    if(recipe=='ppt_soil') {
      stopifnot(identical(f,base$view$features))
      parity[[origin]]<-TRUE
    }
    expected<-c('PPT','SOIL',if(grepl('antecedent',recipe))'PPT_antecedent3',
       if(grepl('interaction',recipe))'PPT_x_SOIL')
    stopifnot(identical(colnames(f$X_history),expected),all(is.finite(f$X_history)),
      all(is.finite(f$X_future)),max(abs(colMeans(f$X_history)))<1e-10)
    hist<-v$physical$history;future<-v$physical$forecast_weather_means
    if(grepl('interaction',recipe))stopifnot(isTRUE(all.equal(
      unname(f$raw_history[,'PPT_x_SOIL']),log1p(hist$ppt_mm)*hist$soil_m3_m3,tolerance=1e-13)))
    if(grepl('antecedent',recipe)) {
      all<-c(hist$ppt_mm,future$ppt_mm);n<-nrow(hist)
      expected_future<-vapply(1:28,function(h)log1p(mean(all[(n+h)-(1:3)])),0.0)
      stopifnot(isTRUE(all.equal(unname(f$raw_future[,'PPT_antecedent3']),expected_future,tolerance=1e-13)))
    }
    direct<-list(enabled=TRUE,feature_names=expected,prior_variance=.7,discount=1-1e-8)
    for(variant in names(v$routes)) {
      m<-owner$map(x,variant,direct)
      stopifnot(identical(m$X,f$X_history),identical(m$X_future,f$X_future),
        identical(m$X_direct_hist,f$X_history),identical(m$X_direct_future,f$X_future),
        identical(m$binding,m$calibration$binding),identical(m$binding,m$legacy_frame$shared_input_binding),
        identical(m$binding$production_fitting_authorized,FALSE))
      rows[[length(rows)+1L]]<-data.frame(origin=origin,recipe=recipe,variant=variant,
        feature_count=length(expected),history_rows=nrow(f$X_history),
        feature_identity=m$binding$feature_identity_sha256)
    }
    cor<-stats::cor(f$X_history);diag(cor)<-0
    summaries[[length(summaries)+1L]]<-data.frame(origin=origin,recipe=recipe,
      maximum_absolute_correlation=max(abs(cor)),design_condition_number=kappa(cbind(1,f$X_history)))
  }
}
stopifnot(length(rows)==216L,all(unlist(parity)))
write.csv(do.call(rbind,rows),file.path(out,'mapping_checks.csv'),row.names=FALSE)
write.csv(do.call(rbind,summaries),file.path(out,'feature_summaries.csv'),row.names=FALSE)
ref<-function(p)list(path=normalizePath(p),bytes=unname(file.info(p)$size),sha256=digest::digest(file=p,algo='sha256'))
files<-c('R/calibration/covariate_study_inputs.R','R/calibration/input_contract.R',
 'R/calibration/feature_preflight.R','R/calibration/retrospective_input_preparation.R',
 'R/calibration/shared_model_inputs.R','scripts/qualify_covariate_handoff.R')
jsonlite::write_json(list(kind='covariate_structure_handoff_v1',status='PASS_INPUT_MAPPING_ONLY',
  origins=origins,recipes=recipes,mappings=216L,P0_feature_parity=parity,
  carry_in=ref(carry),code=lapply(file.path(repo,files),ref),
  files=lapply(list.files(out,full.names=TRUE),ref),model_fits_started=0L,
  posterior_accuracy_assessed=FALSE,source_scope_extension_adopted=FALSE,
  full_history_fitting_authorized=FALSE,article_changed=FALSE),
  file.path(out,'report.json'),auto_unbox=TRUE,pretty=TRUE,digits=NA)
cat('PASS: 216 mappings, unchanged P0 designs, exact physical input parity; zero fits\n')
