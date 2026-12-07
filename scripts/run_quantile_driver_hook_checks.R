#!/usr/bin/env Rscript
args <- commandArgs(TRUE); stopifnot(length(args)==3L)
fixture <- normalizePath(args[1L]); saved_scope <- normalizePath(args[2L]); out <- args[3L]
if(file.exists(out)) stop("Use a fresh output directory")
dir.create(out,recursive=TRUE)
source(file.path("R","model_audit","quantile_driver_hooks.R"))
rows <- list()
record <- function(id,ok,detail) {
  rows[[length(rows)+1L]] <<- list(id=id,status=if(isTRUE(ok))"pass"else"fail",detail=detail)
  jsonlite::write_json(list(rows=rows),file.path(out,"evidence.json"),auto_unbox=TRUE,pretty=TRUE)
}
rejects <- function(expr) inherits(try(force(expr),silent=TRUE),"try-error")
Sys.setenv(QUANTILE_SCALE_FACTOR_MODE="structured_ig",QUANTILE_FACTOR_SCOPE="synthetic",
  QUANTILE_SYNTHETIC_MANIFEST=file.path(fixture,"fixture_manifest.json"),UNIV_USE_PREV="FALSE")
paths <- c(UNIV_PARAMETERS_TXT="parameters.txt",UNIV_USGS_DAILY_CSV="usgs.csv",UNIV_RETROS_CSV="retros.csv",
  UNIV_COV1_ELI_CSV="eli.csv",UNIV_COV2_ONI_CSV="oni.csv",UNIV_NWS_FORECAST_CSV="nws.csv",
  UNIV_GLOFAS_FORECAST_CSV="glofas.csv",UNIV_PPT_CSV="ppt.csv",UNIV_SOIL_CSV="soil.csv",
  UNIV_PCA_CSV="pca.csv",UNIFIED_COVARIATE_FEATURES_CSV="features.csv")
do.call(Sys.setenv,as.list(setNames(file.path(fixture,paths),names(paths))))
.audit_cpp <- function(...) stop("No compilation is part of hook contract checks")
record("verified_input_guard",!rejects(qph_guard(48L,"U")),"Exact synthetic input paths and hashes are accepted")
record("full_history_refused",rejects(qph_guard(12995L,"U")),"Full-history replacement cannot enter the preparation route")
Sys.setenv(UNIV_RETROS_CSV=file.path(fixture,"features.csv"))
record("different_actual_input_refused",rejects(qph_guard(48L,"U")),"A valid unrelated synthetic manifest cannot authorize different consumed inputs")
Sys.setenv(UNIV_RETROS_CSV=file.path(fixture,"retros.csv"),UNIV_USE_PREV="TRUE")
record("warm_start_refused",rejects(qph_guard(48L,"U")),"Synthetic qualification cannot import an earlier fit")
Sys.setenv(UNIV_USE_PREV="FALSE",QUANTILE_FACTOR_SCOPE="full_history")
record("full_execution_scope_refused",rejects(qph_guard(48L,"U")),"There is no full-history execution scope or approval bypass")
Sys.setenv(QUANTILE_FACTOR_SCOPE="synthetic")
cap <- readRDS(saved_scope); bundle <- cap$new.gamsig.out
record("actual_complete_bundle",!rejects(qph_assert_bundle(bundle)),"Actual captured driver factor matches all stored moment fields")
for(field in c("E.log.sig.b","V.sigma","E.prior.sig.gam","E.c.a.invb.absgam")) {
  bad <- bundle;bad[[field]][1L,1L] <- bad[[field]][1L,1L]+.01
  record(paste0("overwrite_",field),rejects(qph_assert_bundle(bad)),"A consumed moment cannot drift from its complete factor")
}
if(any(vapply(rows,function(r)r$status=="fail",FALSE)))quit(status=1L)
