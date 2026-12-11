#!/usr/bin/env Rscript
# A new composite input-view consumer; frozen numerical functions are unchanged.
args <- commandArgs(trailingOnly = TRUE)
need <- function(ok, message) if (!isTRUE(ok)) stop(message, call. = FALSE)
need(length(args) == 1L, "Require one bound composite conversion profile")
id <- function(path) list(path = normalizePath(path, mustWork = TRUE),
  bytes = unname(file.info(path)$size), sha256 = digest::digest(file = path, algo = "sha256"))
same <- function(a,b) identical(a$path,b$path) && isTRUE(a$bytes == b$bytes) && identical(a$sha256,b$sha256)
check <- function(ref) need(same(id(ref$path),ref), "Composite consumer identity changed")
p <- jsonlite::read_json(args[[1L]], simplifyVector = FALSE)
need(identical(p$kind,"gefs_composite_typed_conversion_profile_v1") && identical(p$origin,"2022-12-25") &&
  identical(p$source_adopted,FALSE) && identical(p$fitting_authorized,FALSE) && p$model_fits_started == 0 &&
  p$network_requests == 0 && identical(p$native_decoding_repeated,FALSE), "Exact unadopted offline composite profile required")
refs <- c(p$code,list(p$input_view,p$manifest),p$lineage[c("proof_ref","verification_ref","run_ref","authorization",
  "inventory_ref","original_manifest","original_receipt","old_ledger","supplemental_ledger")])
for (ref in refs) check(ref)
invoked <- sub("^--file=","",grep("^--file=",commandArgs(),value=TRUE))
need(length(invoked) == 1L && same(id(invoked),p$code$r_adapter), "Executed composite R adapter differs")
expected <- jsonlite::read_json(p$code$r_environment$path,simplifyVector=FALSE)
actual <- list(R_version=R.version.string,packages=as.list(vapply(names(expected$packages),
  function(name) as.character(utils::packageVersion(name)),"")))
need(identical(actual$R_version,expected$R_version) && identical(actual$packages,expected$packages), "Qualified R/package environment changed")
view <- jsonlite::read_json(p$input_view$path,simplifyVector=FALSE)
need(identical(view$kind,"gefs_composite_mean_weather_input_view_v1") &&
  same(view$composite_proof,p$lineage$proof_ref), "Derived composite view must bind its real proof")
check(view$native_provenance);check(view$daily_means);check(view$producer_source)
e <- new.env(parent=baseenv());sys.source(p$code$numerical_engine$path,envir=e)
oracle <- e$vws_oracle(p$repository)
parity <- e$vws_assert_numerical_parity(oracle)
numeric <- e$vws_numeric_engine;context <- new.env(parent=oracle)
context$vws_qualification_identity <- id(args[[1L]])
context$vws_verified_lineage <- p$lineage
context$vws_oracle_identity <- p$code$numerical_oracle
context$vws_numerical_parity <- parity
environment(numeric) <- context
converted <- numeric(p$input_view$path,p$manifest$path,file.path(p$output,"typed"),p$repository)
summary <- readRDS(converted$weather_summary$path)
owner <- new.env(parent=baseenv());sys.source(p$code$typed_validator$path,envir=owner)
validated <- owner$shared_inputs_mean_weather_v3(summary,as.Date(p$origin))
daily <- utils::read.csv(view$daily_means$path,check.names=FALSE)
need(identical(summary$days,validated$summary) && identical(summary$provenance,validated$representation$provenance),
  "Actual typed reader changed persisted summary")
for (pair in list(c("precip_mm","ppt_mm"),c("soil_m3_m3","soil_m3_m3"),
    c("precip_numerical_bound_mm","ppt_conditional_bound_mm"),c("soil_numerical_bound_m3_m3","soil_conditional_bound_m3_m3")))
  need(identical(summary$days[[pair[1L]]],daily[[pair[2L]]]),"Actual mean/bound readback differs")
need(nrow(summary$days)==28L && ncol(summary$days)==17L && nrow(summary$provenance$native_fields)==448L,
  "Actual final-origin typed support differs")
for (ref in refs) check(ref)
result <- list(kind="gefs_composite_typed_weather_actual_readback_v1",status="PASS",origin=p$origin,
  profile=id(args[[1L]]),adapter=p$code$r_adapter,numerical_engine=p$code$numerical_engine,
  numerical_oracle=p$code$numerical_oracle,numerical_expression_parity=parity,
  actual_r_environment=actual,composite_lineage=p$lineage,typed_receipt=id(file.path(p$output,"typed","validation_receipt.json")),
  weather_summary=converted$weather_summary,physical_means_checked=56L,conditional_bounds_checked=56L,
  daily_rows=28L,daily_columns=17L,native_field_references=448L,derived_view_kind=view$kind,
  source_adopted=FALSE,source_editions_qualified=FALSE,historical_availability_qualified=FALSE,
  fitting_authorized=FALSE,model_fits_started=0L,network_requests=0L,native_decoding_repeated=FALSE,
  common_input_release_accepted=FALSE)
jsonlite::write_json(result,file.path(p$output,"readback.json"),auto_unbox=TRUE,pretty=TRUE,digits=17)
cat("PASS; composite final origin; 28 rows; 448 native references; zero fits/requests\n")
