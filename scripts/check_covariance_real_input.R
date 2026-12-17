#!/usr/bin/env Rscript
# Read-only cross-check of the exact diagnostic inputs; never opens outcomes.
a<-commandArgs(TRUE);stopifnot(length(a)==3L)
repo<-normalizePath(a[1]);runtime<-normalizePath(a[2]);out<-a[3]
source(file.path(repo,"R/calibration/real_diagnostic.R"));qd_load(repo)
c<-qd_read(file.path(runtime,"campaign.json"));qd_validate_campaign(c)
qd_need(qd_covariance_campaign(c),"Require covariance diagnostic campaign")
x<-readRDS(file.path(runtime,"input.rds"))
old<-completed_input_diagnostic(qd_checked(c$input_release),repo)$view(c$origin,
  diagnostic_start=c$history_start)
qd_need(identical(x$view$calendar,old$view$calendar) &&
  identical(x$view$features,old$view$features),"Diagnostic feature/calendar drift")
for(name in c("gauge","nwm"))for(kind in c("raw_cms","log1p_cms","observed")) {
  lhs<-x$view$observations[[kind]];rhs<-old$view$observations[[kind]]
  qd_need(!is.null(lhs) && identical(lhs[,name],rhs[,name]),paste("Changed",name,kind))
}
qd_need(identical(x$view$observations$observed,old$view$observations$observed),"Observation masks changed")
qd_need(identical(x$products$products$nwm,old$products$products$nwm),"NWM forecast changed")
scope<-x$glofas_spatial_preparation
h<-read.csv(qd_checked(scope$history))
expected<-h$value[match(x$view$calendar$state_dates,h$date)]
qd_need(identical(as.numeric(x$view$observations$raw_cms[,"glofas"]),as.numeric(expected)),
  "Selected GloFAS history mismatch")
f<-read.csv(qd_checked(scope$forecast),check.names=FALSE)
member_columns<-setdiff(names(f),"target_date")
qd_need(isTRUE(all.equal(unname(as.matrix(f[,member_columns])),
  unname(x$products$products$glofas$physical_members_cms),tolerance=0)),"Selected GloFAS forecast mismatch")
qd_need(length(expected)==4041L && sum(!is.finite(expected))==0L &&
  identical(unlist(scope$selected_cell),c(37.05,-122.15)),"Unexpected spatial/calendar scope")
for(job in c$jobs) {
  v<-job$variant;fixture<-file.path(runtime,"inputs",v)
  context<-qd_driver_context(file.path(fixture,"driver_manifest.json"),fixture,
    if(v=="AL-M-T0")"drop"else"keep",if(v=="AL-M-T0")"al"else"exal",job$probability)
  frame<-readRDS(context$files[["shared_quantile_input.rds"]]$path)
  qd_need(identical(frame$legacy_frame$shared_input_binding,context$input_binding),"Frame binding differs")
  qd_need(identical(context$input_binding$glofas_spatial_preparation,scope),"Missing spatial binding")
}
qd_need(!file.exists(out),"Preserve existing input check")
jsonlite::write_json(list(status="PASS",history_rows=4041,origin=c$origin,
  history_start=c$history_start,gauge_nwm_weather_features_unchanged=TRUE,
  selected_glofas_history_exact=TRUE,selected_glofas_cell=scope$selected_cell,
  variant_frames_checked=2,prepared_input=qd_ref(file.path(runtime,"input.rds")),
  campaign=qd_ref(file.path(runtime,"campaign.json")),code=qd_ref(file.path(repo,
    "scripts/check_covariance_real_input.R")),verification_outcomes_read=FALSE,
  calibration_agreed=FALSE,production_fitting_qualified=FALSE),out,
  auto_unbox=TRUE,pretty=TRUE,digits=NA)
