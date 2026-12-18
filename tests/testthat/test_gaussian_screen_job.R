screen_repo <- normalizePath(testthat::test_path("..",".."))
source(file.path(screen_repo,"R/calibration/first_gaussian_job.R"))
source(file.path(screen_repo,"R/calibration/gaussian_screen_job.R"))
source(file.path(screen_repo,"R/calibration/shared_gaussian_consumer.R"))

screen_fixture <- function(root) {
  a <- fg_read(file.path(screen_repo,"config/gaussian_screen_approval_20261217.json"))
  s <- fg_read(fg_checked(a$proposal));template <- fg_read(fg_checked(s$inherited_template))
  rows <- Filter(function(x)identical(x$action,"proposed_new_fit"),s$jobs)
  inputs <- list(fg_ref(file.path(screen_repo,"tests/testthat/test_gaussian_screen_job.R")))
  code <- list(fg_ref(file.path(screen_repo,"R/calibration/gaussian_screen_job.R")))
  cases <- lapply(rows,function(row) {
    path <- file.path(root,paste0(row$case_id,".json"))
    fg_json(gs_expected_case(template,row),path)
    list(case_id=row$case_id,proposal=fg_ref(path),input_refs=inputs,
      fit_claim=file.path(root,row$case_id))
  })
  batch <- list(approval=fg_ref(file.path(screen_repo,"config/gaussian_screen_approval_20261217.json")),
    screen_proposal=a$proposal,cases=cases,code=code)
  batch_path <- file.path(root,"batch.json");fg_json(batch,batch_path)
  manifests <- lapply(cases,function(row) {
    m <- list(kind="approved_gaussian_screen_case_manifest_v1",
      case_id=row$case_id,batch_manifest=fg_ref(batch_path),approval=batch$approval,
      proposal=row$proposal,input_refs=row$input_refs,fit_claim=row$fit_claim,code=code)
    path <- file.path(root,paste0(row$case_id,"-manifest.json"))
    fg_json(m,path);fg_read(path)
  })
  list(manifests=manifests,template=template,rows=rows)
}

testthat::test_that("all 17 exact case scopes validate without loading real arrays or fitting", {
  fixture <- screen_fixture(withr::local_tempdir())
  for(i in seq_along(fixture$manifests)) {
    result <- gs_validate_case(fixture$manifests[[i]])
    testthat::expect_identical(result$proposal$origin,fixture$rows[[i]]$origin)
    testthat::expect_identical(result$proposal$effective_constants$lambda,fixture$rows[[i]]$lambda)
    testthat::expect_true(result$authorization$bounded_screen_fitting_authorized)
    testthat::expect_false(result$authorization$broader_calibration_authorized)
  }
  testthat::expect_equal(length(fixture$manifests),17L)
  changed <- fixture$manifests[[1]];changed$case_id <- "N-M-T1-P0-L97-2021-01-23"
  testthat::expect_error(gs_validate_case(changed),"not one approved new fit")
  changed <- fixture$manifests[[1]];changed$input_refs <- list()
  testthat::expect_error(gs_validate_case(changed),"sources, code or duplicate")
  # Rebind altered bytes honestly; full inheritance must still reject them.
  changed <- fixture$manifests[[1]];p <- fg_read(changed$proposal$path)
  p$effective_constants$min_total_iters <- 20L;fg_json(p,changed$proposal$path)
  testthat::expect_error(gs_validate_case(changed),"Changed first-job dependency")
})

testthat::test_that("all three lambda values reach native constants with structured scientific metadata", {
  fixture <- screen_fixture(withr::local_tempdir())
  owner <- shared_gaussian_owner(screen_repo)
  for(lambda in c(.95,.97,.99)) {
    row <- fixture$rows[[which(vapply(fixture$rows,function(r)r$lambda==lambda,TRUE))[1]]]
    p <- gs_expected_case(fixture$template,row)
    constants <- fg_constants(owner,p,screen_repo)
    config <- gs_configuration(constants,p)
    testthat::expect_equal(constants$lambda,lambda)
    testthat::expect_equal(constants$min_total_iters,50)
    testthat::expect_equal(constants$forecast_iw_epsilon0,365)
    testthat::expect_true(is.list(config$uncertainty_profile))
    testthat::expect_null(config$authorization)
    testthat::expect_null(config$uncertainty_profile$lambda)
    testthat::expect_equal(config$calibration_structure$lambda,lambda)
    testthat::expect_identical(config$calibration_structure$direct_feature_names,c("PPT","SOIL"))
  }
})
