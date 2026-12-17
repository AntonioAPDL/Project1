#!/usr/bin/env Rscript
args<-commandArgs(TRUE);stopifnot(length(args)==3L)
repo<-normalizePath(args[1]);root<-normalizePath(args[2]);out<-args[3]
stopifnot(!file.exists(out))
source(file.path(repo,"R/calibration/real_diagnostic.R"))
source(file.path(repo,"R/calibration/quantile_restart.R"))
variants<-c("AL-U-T1","exAL-U-T1","AL-M-T0","exAL-M-T0","AL-M-T1","exAL-M-T1")
rows<-lapply(variants,function(v) {
  path<-file.path(root,v,"receipt.json");r<-qd_read(path)
  stopifnot(r$status=="PASS_EXACT_SYNTHETIC_RESTART",r$variant==v,r$p==.05,
    identical(r$production_restart_authorized,FALSE),identical(r$real_data_fit,FALSE),
    identical(r$historical_posterior_draws_saved,FALSE),identical(r$static_inputs_saved,FALSE))
  for(k in c("state_exact","factors_exact","guards_and_counters_exact","monitor_exact",
    "R_and_native_rng_exact","predictive_draws_and_rng_exact","exact_old_four_sweep_forecast_parity"))stopifnot(isTRUE(r[[k]]))
  invisible(lapply(r$identity$code,qd_checked));qd_checked(r$identity$input);qd_checked(r$identity$policy)
  checkpoint<-qd_checked(r$checkpoint);raw<-readRDS(checkpoint)
  cp<-qrc_read(checkpoint,unserialize(raw$payload_raw)$identity)
  stopifnot(cp$state$iter==4L,cp$monitor$rows==4L,r$storage$bytes<=16*1024^2,
    identical(as.character(unlist(r$mutable_keys)),cp$mutable_keys))
  list(variant=v,receipt=qd_ref(path),checkpoint=r$checkpoint,
    compressed_bytes=r$storage$bytes,serialized_bytes=r$storage$uncompressed_serialized_bytes,
    persistent_bindings=r$matched_persistent_bindings)
})
jsonlite::write_json(list(status="PASS_ALL_SIX_SYNTHETIC_RESTARTS",qualified_fixtures=6L,
  rows=rows,total_checkpoint_bytes=sum(vapply(rows,`[[`,0,"compressed_bytes")),
  same_process_reconstruction_only=TRUE,production_restart_authorized=FALSE,
  code=qd_ref(file.path(repo,"R/calibration/quantile_restart.R"))),out,
  auto_unbox=TRUE,pretty=TRUE,digits=NA)
