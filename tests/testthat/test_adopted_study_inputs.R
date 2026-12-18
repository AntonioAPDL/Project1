scope_repo <- normalizePath(testthat::test_path("..",".."))
source(file.path(scope_repo,"R/calibration/adopted_study_inputs.R"))

scope_fixture <- function() {
  rows <- lapply(c("2021-01-23","2022-03-04"),function(d)list(origin=d,
    primary_input_eligible=d=="2021-01-23",input_scope_accepted=d=="2021-01-23",
    planned_role=if(d=="2021-01-23")"calibration"else"assessment",season="wet"))
  release <- list(kind="adopted_study_input_scope_v1",source_adopted=TRUE,
    production_fit_ready=FALSE,calibration_agreed=FALSE,numeric_priors_selected=FALSE,
    fitting_authorized=FALSE,full_history_fitting_authorized=FALSE,origins=rows,
    summary=list(input_scope_accepted_origins=1L,catalogue_origins=2L),
    source_dispositions=list("fixture assumption"))
  calls <- new.env();calls$views <- 0L;calls$maps <- 0L
  prep <- list(origins=vapply(rows,`[[`,"","origin"),fitting_authorized=FALSE,
    view=function(origin,...) {
      calls$views <- calls$views+1L
      list(view=list(origin=origin,values=1:3),products=list(origin=origin))
    },map=function(input,variant,direct_settings) {
      calls$maps <- calls$maps+1L
      list(binding=list(origin=input$view$origin,production_fitting_authorized=FALSE),
        y=input$view$values,calibration=list(binding=list()),legacy_frame=list())
    })
  list(release=release,prep=prep,calls=calls,ref=list(sha256="fixture"))
}

testthat::test_that("adopted scope excludes dates before numerical reads", {
  f <- scope_fixture();x <- study_input_scope_wrap(f$prep,f$release,f$ref)
  testthat::expect_identical(x$origins,"2021-01-23")
  testthat::expect_length(x$catalogue,2L)
  testthat::expect_error(x$view("2022-03-04"),"excluded")
  testthat::expect_error(x$view("2023-01-01"),"Unknown")
  testthat::expect_identical(f$calls$views,0L)
  testthat::expect_false(x$fitting_authorized)
})

testthat::test_that("mapped context is consistent without changing values", {
  f <- scope_fixture();x <- study_input_scope_wrap(f$prep,f$release,f$ref)
  v <- x$view("2021-01-23");m <- x$map(v,"N-M-T1",list())
  testthat::expect_identical(m$y,1:3)
  testthat::expect_identical(m$binding,m$calibration$binding)
  testthat::expect_identical(m$binding,m$legacy_frame$shared_input_binding)
  testthat::expect_true(m$binding$adopted_study_input_context$source_scope_adopted)
  testthat::expect_false(m$binding$production_fitting_authorized)
  changed <- v;changed$adopted_study_input_context$release$sha256 <- "changed"
  testthat::expect_error(x$map(changed,"N-M-T1",list()),"context")
  changed <- v;changed$view$origin <- "2022-03-04"
  testthat::expect_error(x$map(changed,"N-M-T1",list()),"excluded")
  testthat::expect_identical(f$calls$maps,1L)
})

testthat::test_that("source acceptance cannot promote fitting permission", {
  f <- scope_fixture()
  for(k in c("fitting_authorized","production_fit_ready","calibration_agreed")) {
    r <- f$release;r[[k]] <- TRUE
    testthat::expect_error(study_input_scope_wrap(f$prep,r,f$ref),"read-only")
  }
})
