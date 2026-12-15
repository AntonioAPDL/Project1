#!/usr/bin/env Rscript
# Actual compact forecasts with deliberately incomplete synthetic verification.
args <- commandArgs(TRUE); stopifnot(length(args) == 3L)
repo <- normalizePath(args[1L], mustWork = TRUE)
runtime <- normalizePath(args[2L], mustWork = TRUE)
out <- normalizePath(args[3L], mustWork = FALSE)
stopifnot(!file.exists(out)); dir.create(out, recursive = TRUE)
sources <- file.path(out, "sources"); dir.create(sources)
for (path in c("R/calibration/verification_scores.R", "scripts/check_precalibration_verification.R")) {
  target <- file.path(sources, basename(path))
  stopifnot(file.copy(file.path(repo, path), target, overwrite = FALSE))
}
source(file.path(runtime, "source/R/calibration/compact_outputs.R"))
source(file.path(sources, "verification_scores.R"))
f <- readRDS(file.path(runtime, "fixtures/N-U-T1/fixture.rds"))
observations <- data.frame(target_date = f$fixture$view$calendar$forecast_dates,
  observed_raw = f$fixture$truth_raw, eligible = TRUE, exclusion_reason = "",
  stringsAsFactors = FALSE)
observations$observed_raw[c(3L,12L)] <- NA_real_
observations$eligible[c(3L,12L)] <- FALSE
observations$exclusion_reason[c(3L,12L)] <- c("synthetic_missing", "synthetic_quality_exclusion")
verification <- file.path(out, "synthetic_verification.rds"); saveRDS(observations, verification)
refs <- list(cco_file_ref(verification)); rows <- list()
state <- jsonlite::read_json(file.path(runtime, "state.json"), simplifyVector = TRUE)
variants <- names(jsonlite::read_json(state$assembly$path)$variants)
stopifnot(length(variants) == 9L)
present <- exists(".Random.seed", .GlobalEnv, inherits = FALSE)
rng <- if (present) get(".Random.seed", .GlobalEnv) else NULL
for (variant in variants) {
  forecast <- file.path(state$assembly_directory, variant)
  hashes <- vapply(c("forecast.rds", "manifest.json"), function(p) cco_sha256(file.path(forecast,p)), "")
  for (horizon in c(8L,28L)) {
    target <- file.path(out, paste0(variant, "_h", horizon))
    x <- calibration_export_verification(forecast, observations, refs, target, seq_len(horizon))
    stopifnot(identical(x, calibration_read_verification(target, forecast)),
      x$eligible_case_count == if (horizon == 8L) 7L else 26L,
      x$requested_case_count == horizon,
      !x$forecast_leads_removed, !x$excluded_cases_imputed)
    record <- cco_read(forecast)$record
    max_scaled_error <- 0
    for (scale in c("raw", "log1p")) {
      matrix <- if (scale == "raw") record$forecast_matrix else log1p(record$forecast_matrix)
      yy <- if (scale == "raw") observations$observed_raw else log1p(observations$observed_raw)
      for (lead in x$scores$per_target$target_index) {
        values <- matrix[,lead]; y <- yy[lead]
        reference <- mean(abs(values-y))-.5*mean(abs(outer(values,values,"-")))
        actual <- x$scores$per_target[[paste0("crps_ecdf_",scale)]][x$scores$per_target$target_index == lead]
        max_scaled_error <- max(max_scaled_error, abs(actual-reference)/max(1,abs(reference)))
      }
    }
    stopifnot(max_scaled_error < 1e-12)
    rows[[paste(variant,horizon,sep="_")]] <- list(status="PASS_MASKED_REPLAY", variant=variant,
      horizon=horizon, eligible=x$eligible_case_count, denominator=x$requested_case_count,
      case_sha256=x$verification_case_sha256, max_scaled_crps_error=max_scaled_error,
      files=lapply(list.files(target,full.names=TRUE),cco_file_ref))
  }
  stopifnot(identical(hashes, vapply(c("forecast.rds", "manifest.json"),
    function(p) cco_sha256(file.path(forecast,p)), "")))
}
for (horizon in c(8L,28L)) {
  group <- Filter(function(x) x$horizon == horizon, rows)
  stopifnot(length(unique(vapply(group,function(x)x$case_sha256,""))) == 1L)
}
stopifnot(identical(present,exists(".Random.seed",.GlobalEnv,inherits=FALSE)),
  identical(rng,if(present)get(".Random.seed",.GlobalEnv)else NULL))
jsonlite::write_json(list(status="PASS_ALL_NINE_MASKED_VERIFICATION", variants=9L,
  scored_horizon_records=18L, rows=rows, source_refs=lapply(list.files(sources,full.names=TRUE),cco_file_ref),
  verification=cco_file_ref(verification), forecast_files_unchanged=TRUE,
  rng_unchanged=TRUE, fits_launched=0L, selection_performed=FALSE),
  file.path(out,"assessment.json"),pretty=TRUE,auto_unbox=TRUE,digits=NA)
