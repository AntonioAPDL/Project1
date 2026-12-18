width_repo <- normalizePath(testthat::test_path("..",".."))
source(file.path(width_repo,"R/model_audit/quantile_math_v3.R"))
source(file.path(width_repo,"R/calibration/prior_review.R"))
source(file.path(width_repo,"R/calibration/residual_width_menu.R"))

testthat::test_that("family-specific priors have the proposed median reference width", {
  for(f in c("N","AL","exAL"))for(route in c("U","M"))for(p in c(.05,.5,.95)) {
    a <- rwm_parameters(.5,f,p,route)
    median <- a$scale/stats::qgamma(.5,a$shape)
    width <- if(f=="N")diff(stats::qnorm(c(.25,.75)))*sqrt(median)else
      cpr_al_iqr(p)*median
    testthat::expect_equal(width,.5,tolerance=1e-12)
    if(f=="N" && route=="U")testthat::expect_equal(a$n0*a$S0/2,a$scale)
    testthat::expect_false(a$selected)
  }
})

testthat::test_that("exAL numerical widths use the actual quantile likelihood", {
  for(p in c(.05,.5,.95)) {
    testthat::expect_equal(rwm_exal_quantile(.75,p,0)-rwm_exal_quantile(.25,p,0),cpr_al_iqr(p))
    g <- rwm_gamma_quantile(.5,p)
    for(prob in c(.25,.75)) {
      q <- rwm_exal_quantile(prob,p,g)
      testthat::expect_equal(qm3_exal_cdf(q,p,g)$value,prob,tolerance=1e-7)
    }
  }
  # Reflection switches p0 to 1-p0 and changes the skewness sign.
  q <- rwm_exal_quantile(.75,.2,.2)
  testthat::expect_equal(rwm_exal_quantile(.25,.8,-.2),-q,tolerance=1e-6)
  testthat::expect_error(rwm_exal_quantile(.5,.5,100))
  testthat::expect_error(rwm_parameters(0,"N"))
})
