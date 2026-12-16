#!/usr/bin/env Rscript
# Reuse immutable synthetic verification evidence; never fit another model.
args <- commandArgs(TRUE)
stopifnot(length(args)==3L)
repo <- normalizePath(args[1]); prior <- normalizePath(args[2]); output <- args[3]
setwd(repo)
source(file.path(repo,"R/calibration/real_diagnostic.R")); qd_load(repo)
# Replay with the exact reader recorded by the older evidence. Its source path
# is itself part of that immutable record, even when the current code is equal.
source(file.path(prior,"masked_verification/sources/verification_scores.R"))
source(file.path(repo,"R/calibration/conditional_verification.R"))
stopifnot(!file.exists(output)); dir.create(output,recursive=TRUE)
results <- refs <- list()
for (horizon in c(8L,28L)) {
  records <- lapply(calibration_models(),function(variant) {
    sidecar <- file.path(prior,"masked_verification",paste0(variant,"_h",horizon))
    compact <- file.path(prior,"compact_r02",variant)
    refs[[length(refs)+1L]] <<- qd_ref(file.path(sidecar,"verification.rds"))
    calibration_read_verification(sidecar,compact)
  })
  origin <- records[[1L]]$origin
  tags <- calibration_calendar_conditions(origin,as.character(as.Date(origin)+1:28),
    c(11,12,1,2,3,4),"provisional_fixture_Nov_Apr_not_adopted")
  for (basis in c("issue_season","target_season")) {
    report <- calibration_conditional_report(records,tags,"fixture",3L,basis)
    for (r in records) for (leads in list(1:8,9:28)) {
      index <- r$scores$per_target$target_index %in% leads
      row <- subset(report$summary,variant==r$variant & season=="wet" &
        lead_group==if(min(leads)==1L)"1_8"else"9_28")
      stopifnot(nrow(row)==1L)
      if (any(index)) stopifnot(isTRUE(all.equal(row$mean_origin_WIS,
        mean(r$scores$per_target$wis_raw[index]),tolerance=0))) else
        stopifnot(is.na(row$mean_origin_WIS),row$eligible_cases==0L)
    }
    stopifnot(!report$selection_performed,!report$independence_assumed)
    id <- paste0("h",horizon,"_",basis)
    saveRDS(report,file.path(output,paste0(id,".rds")),compress="gzip")
    utils::write.csv(report$summary,file.path(output,paste0(id,".csv")),row.names=FALSE)
    results[[id]] <- list(variants=9L,requested_cases=nrow(report$requested_cases),
      eligible_cases=nrow(report$eligible_scores),selection_performed=FALSE)
  }
}
jsonlite::write_json(list(status="PASS_CONDITIONAL_REPORTING_REPLAY",reports=results,
  input_refs=refs,source_refs=lapply(c("R/calibration/conditional_verification.R",
    "scripts/qualify_conditional_reporting.R"),qd_ref),
  season_definition_adopted=FALSE,minimum_origins_adopted=FALSE,
  new_model_fits=0L,calibration_agreed=FALSE),file.path(output,"receipt.json"),
  auto_unbox=TRUE,pretty=TRUE,digits=NA)
