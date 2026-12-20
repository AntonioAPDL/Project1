#!/usr/bin/env Rscript
args <- commandArgs(TRUE); stopifnot(length(args)==2L,
  digest::digest(file=file.path(args[1],"plan.json"),algo="sha256")==args[2])
runtime <- normalizePath(args[1],mustWork=TRUE)
plan <- jsonlite::read_json(file.path(runtime,"plan.json"),simplifyVector=FALSE)
repo <- plan$repo
for (file in c("compact_outputs.R","verification_scores.R","selection.R",
                "conditional_verification.R","gaussian_screen_scores.R"))
  source(file.path(repo,"R/calibration",file))
p <- plan$protocol
p$wet_months <- unlist(p$wet_months);p$tie_preference <- unlist(p$tie_preference)
stopifnot(plan$kind %in% c("bounded_gaussian_screen_scoring_plan_v1","bounded_covariate_screen_scoring_plan_v1",
    "bounded_gaussian_completion_scoring_plan_v1","bounded_parsimonious_scoring_plan_v1"),
  !plan$new_fits_authorized,!plan$assessment_scoring_authorized,
  !plan$forecast_regeneration_authorized,p$support=="saved_clip_zero_no_change")
cco_check_refs(c(plan$code,list(plan$approval,plan$closeout_report,plan$registry,
  plan$source_release,plan$gauge)),"scoring plan")
index <- readRDS(plan$registry$path)
origins <- unlist(plan$origins)
expected_cases <- if(is.null(plan$expected_cases))18L else plan$expected_cases
parsimonious <- identical(plan$kind,"bounded_parsimonious_scoring_plan_v1")
completion <- identical(plan$kind,"bounded_gaussian_completion_scoring_plan_v1") || parsimonious
if(completion) {
  release <- jsonlite::read_json(cco_check_refs(list(plan$source_release),"source release")[[1]]$path,simplifyVector=FALSE)
  eligible <- sort(vapply(Filter(function(x)isTRUE(x$primary_input_eligible) &&
    identical(x$planned_role,"calibration"),release$origins),`[[`,"","origin"))
  stopifnot(length(eligible)==21L,identical(origins,eligible),expected_cases %in% (if(parsimonious)63L else c(21L,42L)))
  if(parsimonious) {
    a<-jsonlite::read_json(cco_check_refs(list(plan$approval),"PI approval")[[1]]$path,simplifyVector=FALSE)
    proposal<-jsonlite::read_json(cco_check_refs(list(plan$execution_proposal),"PI proposal")[[1]]$path,simplifyVector=FALSE)
    stopifnot(a$kind%in%c("owner_parsimonious_followup_approval_v1","owner_parsimonious_recovery_approval_v1"),
      isTRUE(a$saved_calibration_scoring_authorized),a$maximum_saved_forecasts==63L,
      identical(a$batch_proposal,plan$execution_proposal),identical(plan$protocol,proposal$protocol),
      setequal(index$candidate,c("N-M-T1-P0-L97","N-M-T1-PAI-L99","N-M-T1-PI-L99")),
      !anyDuplicated(paste(index$candidate,index$origin)))
  }
}
stopifnot((completion || expected_cases %in% c(18L,72L)),nrow(index)==expected_cases,setequal(index$origin,origins),
  all(index$state %in% c("READBACK_PASSED_UNSCORED","REUSED_PASSED_UNSCORED")))
index$complexity_rank <- match(index$candidate,p$tie_preference)-1L
stopifnot(!anyNA(index$complexity_rank)) # A declared tie order, not a complexity claim.
observations <- jsonlite::read_json(file.path(runtime,"observations.json"),simplifyVector=FALSE)
output <- file.path(runtime,"results");stopifnot(!file.exists(output));dir.create(output)
records <- details <- aligned_intervals <- halves <- list()
before <- vapply(index$record_dir,function(d)cco_sha256(file.path(d,"forecast.rds")),"")
conditions <- do.call(rbind,lapply(origins,function(o)calibration_calendar_conditions(
  o,as.character(as.Date(o)+1:28),p$wet_months,"issue_month_Nov_Apr_v1")))
for(i in seq_len(nrow(index))) {
  row <- index[i, ]
  record <- cco_read(row$record_dir,expected_role="calibration",expected_origin=row$origin,
                      expected_run_id=row$run_id)$record
  stopifnot(is.null(record$scores),is.null(record$verification),
    record$metadata$forecast_adapter$support_policy=="clip_zero",
    identical(dim(record$forecast_matrix),c(2000L,28L)))
  observed <- observations[[row$origin]];cco_check_refs(list(observed),"observations")
  obs <- gss_read_observations(observed$path)
  path <- file.path(output,"verification",paste(row$candidate,row$origin,sep="-"))
  refs <- list(observed,plan$gauge,plan$source_release,cco_file_ref(file.path(runtime,"plan.json")))
  sidecar <- calibration_export_verification(row$record_dir,obs,refs,path)
  index$verification_dir[i] <- path
  records[[i]] <- sidecar
  ids <- sidecar$cases$lead[sidecar$cases$eligible]
  stopifnot(any(ids<=8L),any(ids>=9L))
  d <- sidecar$scores$per_target
  d$candidate <- row$candidate;d$origin <- row$origin
  d$observed_raw <- obs$observed_raw[ids]
  d$observed_log1p <- log1p(d$observed_raw)
  d$zero_fraction <- colMeans(record$forecast_matrix[,ids,drop=FALSE]==0)
  d$median_raw <- record$final_quantiles_raw[4,ids]
  d$median_log1p <- record$final_quantiles_log1p[4,ids]
  d$issue_season <- if(as.integer(format(as.Date(row$origin),"%m")) %in% p$wet_months)"wet"else"dry"
  d$lead_group <- ifelse(ids<=8L,"1_8","9_28")
  details[[i]] <- d
  for(scale in c("raw","log1p")) {
    q <- record[[paste0("final_quantiles_",scale)]][,ids,drop=FALSE]
    yy <- if(scale=="raw")d$observed_raw else d$observed_log1p
    tab <- gss_intervals(q,yy)
    # Independent interval-form WIS identity, including its normalization.
    interval_wis <- vapply(seq_along(ids),function(j) {
      a <- tab[tab$target_index==j, ]
      (.5*abs(yy[j]-q[4,j])+sum((1-a$level)/2*a$interval_score))/3.5
    },0.0)
    stopifnot(isTRUE(all.equal(interval_wis,d[[paste0("wis_",scale)]],tolerance=1e-12)))
    tab$target_index <- ids[tab$target_index];tab$target_date <- record$target_dates[tab$target_index]
    tab$candidate <- row$candidate;tab$origin <- row$origin;tab$scale <- scale
    aligned_intervals[[length(aligned_intervals)+1L]] <- tab
  }
  # Fixed partitions of existing draws only, not a Monte Carlo confidence interval.
  for(part in 1:2) {
    sel <- if(part==1L)1:1000 else 1001:2000
    q <- cco_quantiles(record$forecast_matrix[sel,ids,drop=FALSE])
    obj <- calibration_objective(data.frame(target_index=ids,wis_raw=cco_wis(q,d$observed_raw)),
                                  p$short_weight,ids)
    halves[[length(halves)+1L]] <- data.frame(candidate=row$candidate,origin=row$origin,
      partition=part,objective=unname(obj['objective']))
  }
  # Only the presentation key changes; the immutable record and sidecar keep N-M-T1.
  records[[i]]$variant <- row$candidate
}
ranking <- calibration_rank_records(index,origins,'converged',p$practical_relative_gain,
  p$numerical_tolerance_absolute,p$short_weight,relative_reference=p$reference)
summary <- ranking$relative_comparison$summary
paired <- gss_paired(ranking$per_origin,p$reference)
loo <- gss_leave_one_out(ranking$per_origin,summary,p)
half_table <- do.call(rbind,halves)
half_choices <- do.call(rbind,lapply(1:2,function(part) {
  s <- summary
  s$objective <- vapply(s$candidate,function(id)
    mean(half_table$objective[half_table$candidate==id & half_table$partition==part]),0.0)
  choice <- gss_policy_choice(s,p)
  data.frame(partition=part,winner=choice$winner)
}))
conditional <- calibration_conditional_report(records,conditions,"calibration",3L)
nominees <- unique(c(p$reference,ranking$winner))
stopifnot(length(nominees)<=p$maximum_nominees,
  identical(before,vapply(index$record_dir,function(d)cco_sha256(file.path(d,"forecast.rds")),"")))
tables <- list(candidate_summary=summary,paired_origin_scores=paired,
  per_target_scores=do.call(rbind,details),wis_intervals=do.call(rbind,aligned_intervals),
  conditional_WIS=conditional$summary,conditional_quantiles=conditional$quantiles,
  companion_intervals_80_90_95=conditional$intervals,
  leave_one_origin_out=loo,draw_partition_scores=half_table,draw_partition_choices=half_choices)
for(name in names(tables))write.csv(tables[[name]],file.path(output,paste0(name,".csv")),row.names=FALSE)
saveRDS(index,file.path(output,"scoring_index.rds"),compress="gzip",version=2)
jsonlite::write_json(list(kind="completed_gaussian_screen_scores_v1",cases_scored=nrow(index),
  origins=origins,protocol=cco_file_ref(file.path(runtime,"plan.json")),
  primary_winner=ranking$winner,provisional_nominees=nominees,
  nomination_is_final_study_selection=FALSE,
  leave_one_origin_out_winners=loo$winner,draw_partition_winners=half_choices$winner,
  sensitivity_flag=any(loo$winner!=ranking$winner)||any(half_choices$winner!=ranking$winner),
  requested_origin_target_pairs=length(origins)*28L,
  eligible_origin_target_pairs=sum(do.call(rbind,details)$candidate==p$reference),
  distinct_eligible_targets=length(unique(do.call(rbind,details)$target_date)),
  future_assessment_outcomes_used=FALSE,new_fits_started=0L,forecast_regenerations=0L,
  support_policy_changed=FALSE,forecast_files_unchanged=TRUE,article_changed=FALSE,
  files=lapply(Filter(function(path)!dir.exists(path),list.files(output,full.names=TRUE)),cco_file_ref),
  interpretation=if(completion)"21-origin calibration of adaptively nominated specifications; not final assessment; sensitivity summaries are not uncertainty intervals" else
    "Six-origin calibration nomination only; sensitivity summaries are not uncertainty intervals"),
  file.path(output,"report.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA)
print(summary);print(loo);print(half_choices)
