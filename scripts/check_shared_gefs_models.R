# Real GEFS weather with explicitly synthetic hydrological observations/products.
# Uses existing nine input/matrix constructors. No source acceptance or fitting.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 4L)
repo <- normalizePath(args[1L], mustWork = TRUE); catalog_path <- normalizePath(args[2L], mustWork = TRUE)
wanted <- args[3L]; output <- args[4L]
stopifnot(!file.exists(output), dir.exists(dirname(output)), file.info(catalog_path)$size <= 16*1024^2,
  digest::digest(file = catalog_path, algo = "sha256") == wanted)
for (f in c("shared_inputs_v2.R", "shared_product_forecasts_v2.R", "shared_model_inputs.R",
  "qualified_origin_inputs.R", "qualified_origin_inputs_v2.R")) source(file.path(repo,"R/calibration",f))
for (f in c("shared_consumer_fixture.R", "no_fit_origin_fixture.R")) source(file.path(repo,"R/model_audit",f))
source(file.path(repo,"R/calibration/shared_gaussian_consumer.R"))
catalog <- jsonlite::fromJSON(catalog_path, simplifyVector = FALSE)
stopifnot(catalog$kind == "shared_gefs_weather_catalog_v1", length(catalog$origins) == 51L,
  identical(catalog$source_adopted,FALSE), identical(catalog$fitting_authorized,FALSE))
spec <- shared_mean_weather_v3_specification()
before <- if (exists(".Random.seed",.GlobalEnv)) get(".Random.seed",.GlobalEnv) else NULL
started <- proc.time(); results <- list(); constructor_sources <- NULL
for (origin in unlist(catalog$origins, use.names = FALSE)) {
  result <- tryCatch({
    origin_date <- as.Date(origin); indices <- catalog$views[[origin]]
    h <- lapply(tail(unlist(indices$history_rows),48L)+1L,function(i) catalog$records[[i]]$core)
    future <- lapply(unlist(indices$forecast_rows)+1L,function(i) catalog$records[[i]])
    stopifnot(length(h)==48L,length(future)==28L)
    f <- shared_model_fixture(48L,missing=TRUE)
    f$history$date <- vapply(h,`[[`,"","target_date")
    stopifnot(identical(f$history$date,as.character(seq(origin_date-47L,origin_date,by="day"))))
    f$history$ppt_mm <- vapply(h,`[[`,0,"ppt_mm")
    f$history$soil_m3_m3 <- vapply(h,`[[`,0,"soil_m3_m3")
    f$nwm_members$target_date <- as.character(origin_date+1:8)
    f$glofas_members$target_date <- as.character(origin_date+1:28)
    target <- vapply(future,function(x)x$core$target_date,"")
    stopifnot(identical(target,as.character(origin_date+1:28)))
    rows <- data.frame(study_origin=origin,weather_issue_date=as.character(origin_date-1L),weather_cycle_hour_utc=0L,
      target_date=target,forecast_day=1:28,precip_mm=vapply(future,function(x)x$core$ppt_mm,0),
      soil_m3_m3=vapply(future,function(x)x$core$soil_m3_m3,0),interval_start_utc=paste0(target,"T00:00:00Z"),
      interval_end_utc=paste0(as.character(origin_date+2:29),"T00:00:00Z"),native_precip_intervals=4L,
      native_soil_samples=4L,first_native_endpoint_hours=24L*(2:29)+6L,last_native_endpoint_hours=24L*(3:30),
      soil_daily_statistic="six_hour_right_endpoint_mean",time_contract=spec$time_contract,
      precip_numerical_bound_mm=vapply(future,function(x)x$core$ppt_numerical_bound_mm,0),
      soil_numerical_bound_m3_m3=vapply(future,function(x)x$core$soil_numerical_bound_m3_m3,0),stringsAsFactors=FALSE)
    native <- do.call(rbind,lapply(future,function(x)do.call(rbind,lapply(x$native_fields,
      function(z)as.data.frame(z,stringsAsFactors=FALSE)))))
    summary <- list(kind=spec$kind,schema_version=spec$schema_version,definition=spec$definition,
      precision=list(kind=spec$precision_kind,bound_reference=spec$bound_reference,
        rule_sha256=qoi_identity(file.path(repo,"scripts/gefs_mean_control_math.py"))$sha256,
        assumptions="Inherited conditional packing/float32 numerical bounds; no forecast uncertainty or source adoption"),
      provenance=list(source_inventory_sha256=wanted,native_qualification_sha256=catalog$final$sha256,
        fixed_point_sha256=digest::digest("37N,122W;fixed-qualified-GEFS-point",algo="sha256"),
        native_fields=native[,spec$native_columns]),days=rows[,spec$daily_columns])
    view <- shared_inputs_prepare_mean_v3(f$history,summary,origin,recipe="ppt_soil",
      history_start=f$history$date[1L],synthetic_fixture=TRUE)
    bundle <- list(view=view,products=shared_inputs_attach_products_v2(view,f$nwm_members,f$glofas_members),
      direct_settings=list(enabled=TRUE,feature_names=c("PPT","SOIL"),prior_variance=.7,discount=.9999),
      fixture_controls_selected_for_study=FALSE)
    mapping <- qoi_v2_map_nine(bundle,repo)
    matrices <- qoi_matrix_checks(bundle,repo)
    constructor_sources <- matrices$source_identities
    stopifnot(length(mapping$rows)==9L,length(matrices$rows)==9L,
      all(vapply(mapping$rows,function(x)x$status=="PASS_INPUT_MAPPING_V2",TRUE)),
      all(vapply(matrices$rows,function(x)x$status=="PASS_PURE_MATRIX_CONSTRUCTORS",TRUE)))
    list(origin=origin,status="PASS_REAL_WEATHER_MIXED_FIXTURE",historical_states=48L,
      input_mappings=9L,matrix_constructor_checks=9L,
      feature_identity_sha256=view$features$feature_identity_sha256,
      weather_identity_sha256=view$weather_representation_identity_sha256,
      constant_historical_ppt=length(unique(f$history$ppt_mm))==1L,
      transfer_future_active=vapply(matrices$rows,function(x)x$transfer_future_active,TRUE),
      direct_state_dims=vapply(matrices$rows,function(x)x$direct_dim,0L),
      real_weather=TRUE,synthetic_gauge_and_products=TRUE,real_origin_accepted=FALSE)
  },error=function(e)list(origin=origin,status="HOLD",error=conditionMessage(e)))
  results[[origin]] <- result
}
after <- if (exists(".Random.seed",.GlobalEnv)) get(".Random.seed",.GlobalEnv) else NULL
stopifnot(identical(before,after),digest::digest(file=catalog_path,algo="sha256")==wanted)
ok <- sum(vapply(results,function(x)x$status=="PASS_REAL_WEATHER_MIXED_FIXTURE",TRUE))
result <- list(kind="shared_gefs_nine_model_mixed_fixture_qualification_v1",
  status=if(ok==51L)"PASS" else "HOLD",origins_checked=51L,origins_passed=ok,
  input_mappings=9L*ok,matrix_constructor_checks=9L*ok,results=results,
  catalog=qoi_identity(catalog_path),constructor_sources=constructor_sources,
  fixture_direct_and_prior_controls_selected_for_study=FALSE,rng_unchanged=TRUE,
  scientific_origins_accepted=0L,real_origin_model_mappings=0L,network_requests=0L,
  source_adopted=FALSE,model_fits_started=0L,fitting_authorized=FALSE,
  elapsed_seconds=unname((proc.time()-started)["elapsed"]))
raw <- jsonlite::toJSON(result,auto_unbox=TRUE,pretty=TRUE,digits=17,null="null")
stopifnot(nchar(raw,type="bytes")<=256*1024)
con <- file(output,"wx");writeLines(raw,con);close(con)
cat(result$status,"; origins",ok,"/51; zero fits\n")
if(ok!=51L)quit(status=2L)
