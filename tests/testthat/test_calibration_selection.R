selection_repo <- normalizePath(testthat::test_path("..", ".."))
source(file.path(selection_repo, "R/calibration/compact_outputs.R"))
source(file.path(selection_repo, "R/calibration/selection.R"))

selection_fixture <- function(root, role = "calibration", failed = FALSE, mismatched_truth = FALSE,
    profiles = FALSE, seasonal_values = FALSE, mismatch = NULL) {
  input <- file.path(selection_repo, "tests/testthat/test_calibration_selection.R")
  rows <- list(); k <- 0L
  for (id in c("simple", "complex")) for (origin in c("2021-01-23", "2021-03-24")) {
    k <- k + 1L
    # January is wet, July is dry under the explicit test calendar.
    if(profiles && origin=="2021-03-24")origin <- "2021-07-24"
    run_id <- paste(id,origin,sep="-");path <- file.path(root,run_id)
    config <- list(fixture=TRUE)
    if(profiles) {
      config$calibration_structure <- list(recipe="ppt_soil",lambda=.97)
      config$uncertainty_profile <- list(id=id,discount=if(id=="simple") .9999 else .999)
      if(id=="complex" && !is.null(mismatch)) {
        if(mismatch=="structure")config$calibration_structure$lambda <- .99
        if(mismatch=="other_control")config$undeclared_difference <- TRUE
        if(mismatch=="varying_profile" && origin=="2021-07-24")config$uncertainty_profile$discount <- .98
      }
    }
    meta <- list(run_id = run_id, origin = origin, role = role, variant = "N-M-T1",
      decision_time = paste0(origin, "T12:00:00Z"), source_revision = "fixture",
      effective_config = config, seed = list(forecast = 1L),
      status = if (failed && k == 1L) "iteration_capped" else "converged",
      diagnostics_qualified = TRUE, iterations = 2L,
      representation_kind = "monte_carlo_marginals",
      source_refs = list(cco_file_ref(input)), input_refs = list(cco_file_ref(input)))
    prediction <- if(id=="simple")1.1 else 1
    if(seasonal_values) prediction <- 1+
      if((id=="simple" && origin=="2021-01-23") || (id=="complex" && origin=="2021-07-24"))0 else .5
    cco_export(matrix(prediction, 2, 28),
      as.character(as.Date(origin) + 1:28), meta, path,
      observed_raw = rep(if (id == "simple" && mismatched_truth) 1.1 else 1, 28),
      verification_refs = list(cco_file_ref(input)))
    rows[[k]] <- data.frame(candidate = id, origin = origin, variant = "N-M-T1",
      run_id = run_id, record_dir = path, complexity_rank = if (id == "simple") 1L else 2L)
  }
  do.call(rbind, rows)
}

source(file.path(selection_repo,"R/calibration/verification_scores.R"))
selection_sidecars <- function(index, missing=c(3L,12L)) {
  for(i in seq_len(nrow(index))) {
    dates<-as.character(as.Date(index$origin[i])+1:28)
    obs<-data.frame(target_date=dates,observed_raw=rep(1,28),eligible=TRUE,exclusion_reason="")
    obs$eligible[missing]<-FALSE;obs$observed_raw[missing]<-NA_real_
    obs$exclusion_reason[missing]<-"fixture_missing"
    path<-paste0(index$record_dir[i],"-verification")
    calibration_export_verification(index$record_dir[i],obs,
      list(cco_file_ref(file.path(selection_repo,"tests/testthat/test_calibration_selection.R"))),path)
    index$verification_dir[i]<-path
  }
  index
}


testthat::test_that("lead groups receive explicit equal total weight", {
  scores <- data.frame(target_index = 1:28, wis_raw = c(rep(2, 8), rep(5, 20)))
  testthat::expect_equal(unname(calibration_objective(scores)), c(2, 5, 3.5))
  testthat::expect_equal(calibration_objective(scores, .25)[[3]], 4.25)
  testthat::expect_error(calibration_objective(scores[-1, ]), "28-target")
})

testthat::test_that("relative improvement uses a fixed reference and absolute numerical resolution", {
  s <- data.frame(candidate=c("base","small","gain"),eligible=TRUE,
    objective=c(100,99,97),complexity_rank=c(0,1,2))
  a <- calibration_relative_choice(s,"base",.02,.01)
  testthat::expect_identical(a$winner,"gain")
  testthat::expect_equal(a$summary$relative_gain,c(0,.01,.03))
  testthat::expect_identical(calibration_relative_choice(s,"base",.04,0)$winner,"base")
  testthat::expect_identical(calibration_relative_choice(s,"base",.02,4)$winner,"base")
  s$eligible[1] <- FALSE
  testthat::expect_null(calibration_relative_choice(s,"base",.02,0)$winner)
  s$eligible[1] <- TRUE;s$objective[1] <- 0
  testthat::expect_identical(calibration_relative_choice(s,"base",.02,0)$winner,"base")
  testthat::expect_true(all(is.na(calibration_relative_choice(s,"base",.02,0)$summary$relative_gain)))
  testthat::expect_error(calibration_relative_choice(s,"base",2,0),"relative gain")
  testthat::expect_error(calibration_relative_choice(s,"missing",.02,0),"reference")
  index <- selection_fixture(withr::local_tempdir())
  out <- calibration_rank_records(index,c("2021-01-23","2021-03-24"),"converged",
    .02,0,relative_reference="simple")
  testthat::expect_identical(out$winner,"complex")
  testthat::expect_identical(out$policy$tolerance_mode,"relative_to_declared_reference")
})

seasonal_rule_fixture <- function()data.frame(rule=c("pooled_A","pooled_B","wet_A_dry_B","wet_B_dry_A"),
  wet_candidate=c("simple","complex","simple","complex"),
  dry_candidate=c("simple","complex","complex","simple"),complexity_rank=c(0,0,1,1))

testthat::test_that("seasonal assignments reuse cached matched forecasts and explicit masks", {
  index <- selection_sidecars(selection_fixture(withr::local_tempdir(),profiles=TRUE,seasonal_values=TRUE))
  out <- calibration_rank_seasonal_rules(index,c("2021-01-23","2021-07-24"),"converged",
    seasonal_rule_fixture(),"pooled_A",.02,0,c(11,12,1,2,3,4))
  testthat::expect_identical(out$winner,"wet_A_dry_B")
  testthat::expect_equal(out$extra_fits,0)
  testthat::expect_false(out$assessment_read)
  testthat::expect_equal(nrow(out$assignments),8)
  testthat::expect_identical(out$assignments$candidate[out$assignments$rule=="wet_A_dry_B"],
    c("simple","complex"))
  testthat::expect_equal(out$summary$objective[out$summary$candidate=="wet_A_dry_B"],0,tolerance=1e-14)
  testthat::expect_true(out$base_comparison$policy$explicit_masked_sidecars)
})

testthat::test_that("seasonal eligibility rejects physical or undeclared control changes", {
  call <- function(index)calibration_rank_seasonal_rules(index,c("2021-01-23","2021-07-24"),
    "converged",seasonal_rule_fixture(),"pooled_A",.02,0,c(11,12,1,2,3,4))
  for(kind in c("structure","other_control","varying_profile")) {
    index <- selection_fixture(withr::local_tempdir(),profiles=TRUE,mismatch=kind)
    testthat::expect_error(call(index),"common physical|Only the uncertainty|fixed across origins")
  }
  index <- selection_fixture(withr::local_tempdir(),profiles=TRUE,role="assessment")
  testthat::expect_error(call(index),"role")
  index <- selection_fixture(withr::local_tempdir(),profiles=TRUE)
  out <- call(index)
  testthat::expect_identical(out$winner,"pooled_B")
  testthat::expect_identical(out$seasonal$reference,"pooled_B")
  testthat::expect_error(calibration_rank_seasonal_rules(index,c("2021-01-23","2021-07-24"),
    "converged",seasonal_rule_fixture(),"wet_A_dry_B",.02,0,c(11,12,1,2,3,4)),"pooled reference")
})

testthat::test_that("paired ranking uses declared tolerances and complexity order", {
  index <- selection_fixture(withr::local_tempdir())
  origins <- c("2021-01-23", "2021-03-24")
  a <- calibration_rank_records(index, origins, "converged", .2, .01)
  b <- calibration_rank_records(index, origins, "converged", 0, 0)
  testthat::expect_identical(a$winner, "simple")
  testthat::expect_identical(b$winner, "complex")
  testthat::expect_false(a$assessment_read)
  testthat::expect_error(calibration_rank_records(index[-1, ], origins, "converged", 0, 0), "same declared")
  testthat::expect_error(calibration_rank_records(rbind(index, index[1, ]), origins,
    "converged", 0, 0), "Duplicate")
})

testthat::test_that("failed origins cannot be silently dropped and assessment cannot select", {
  index <- selection_fixture(withr::local_tempdir(), failed = TRUE)
  origins <- c("2021-01-23", "2021-03-24")
  out <- calibration_rank_records(index, origins, "converged", 1, 0)
  testthat::expect_identical(out$winner, "complex")
  testthat::expect_false(out$summary$eligible[out$summary$candidate == "simple"])
  testthat::expect_true(is.na(out$summary$objective[out$summary$candidate == "simple"]))
  bad <- selection_fixture(withr::local_tempdir(), role = "assessment")
  testthat::expect_error(calibration_rank_records(bad, origins, "converged", 0, 0), "role")
  testthat::expect_error(calibration_rank_records(index, origins, "iteration_capped", 0, 0), "capped")
  bad_truth <- selection_fixture(withr::local_tempdir(), mismatched_truth = TRUE)
  testthat::expect_error(calibration_rank_records(bad_truth, origins, "converged", 0, 0),
    "identical verification")
})

testthat::test_that("masked sidecars retain paired cases and original lead groups", {
  scores<-data.frame(target_index=c(1L,8L,9L,28L),wis_raw=c(2,4,8,12))
  testthat::expect_equal(unname(calibration_objective(scores,.5,c(1,8,9,28))),c(3,10,6.5))
  testthat::expect_error(calibration_objective(scores,.5,c(1,8,9,27)),"exact explicit")
  testthat::expect_error(calibration_objective(scores[1:2,],.5,c(1,8)),"Both lead groups")
  index<-selection_sidecars(selection_fixture(withr::local_tempdir()))
  out<-calibration_rank_records(index,c("2021-01-23","2021-03-24"),"converged",0,0)
  testthat::expect_identical(out$winner,"complex")
  testthat::expect_true(out$policy$explicit_masked_sidecars)
  testthat::expect_false(out$assessment_read)
  # Bind a different mask to the SAME immutable forecast. Both sidecars
  # are valid individually; paired candidate selection must still refuse it.
  obs<-data.frame(target_date=as.character(as.Date(index$origin[3])+1:28),
    observed_raw=rep(1,28),eligible=TRUE,exclusion_reason="")
  obs$eligible[c(4,12)]<-FALSE;obs$observed_raw[c(4,12)]<-NA_real_
  obs$exclusion_reason[c(4,12)]<-"fixture_missing"
  different<-paste0(index$record_dir[3],"-different-mask")
  calibration_export_verification(index$record_dir[3],obs,
    list(cco_file_ref(file.path(selection_repo,"tests/testthat/test_calibration_selection.R"))),different)
  index$verification_dir[3]<-different
  testthat::expect_error(calibration_rank_records(index,c("2021-01-23","2021-03-24"),
    "converged",0,0),"identical verification cases")
})
