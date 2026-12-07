# Extract only pure projection helpers; do not execute the plotting program.
direct_figure_env <- new.env(parent=globalenv())
repo_figure <- normalizePath(testthat::test_path("..",".."))
sys.source(file.path(repo_figure,"R/unified/covariate_state_spec.R"),direct_figure_env)
sys.source(file.path(repo_figure,"R/environmetrics/02_helpers_core.R"),direct_figure_env)
figure_ast <- parse(file.path(repo_figure,"R/environmetrics/40_figures.R"))
figure_helpers <- c("post_figure_base_loading","post_figure_history_loading","post_figure_restore_history_FF","post_figure_direct_sample_layout","post_figure_discrepancy_segment","ndlm_discrepancy_pair","post_figure_legacy_state_array","post_figure_named_coefficients","post_figure_component_title")
for(expr in figure_ast) if(is.call(expr) && identical(expr[[1]],as.name("<-")) && is.symbol(expr[[2]]) && as.character(expr[[2]])%in%figure_helpers) eval(expr,direct_figure_env)
direct_figure_env$align_to_len <- function(x,n,context) { stopifnot(length(x)==n); x }

direct_figure_fixture <- function() {
  p <- 7L; base <- c(1,1,0,1,0,1,0)
  spec <- direct_figure_env$covariate_state_spec(p,c("rain","soil"),c("rain","soil"),c("glofas","nws"))
  names <- c("beta:rain","beta:soil",paste0("theta:",1:7),paste0("delta:glofas:",1:7),paste0("delta:nws:",1:7),"zeta","psi:rain","psi:soil")
  H <- matrix(0,3,length(names)); H[,1:2] <- cbind(1:3,4:6)
  H[,match(paste0("theta:",1:7),names)] <- matrix(base,3,7,byrow=TRUE)
  H[,match("zeta",names)] <- 1
  list(theta=list(direct_regression_metadata=list(specification_id="direct_transfer_v1",semantic_spec=spec,native_state_names=names,gauge_loadings_history=H,forecast_state_names=list(names,names))),base=base,H=H,names=names)
}

test_that("complete history reconstruction retains shared direct and source discrepancy loadings", {
  x <- direct_figure_fixture()
  F <- direct_figure_env$post_figure_restore_history_FF(x$theta,array(0,c(1,1,1)))
  expect_identical(dim(F),c(26L,3L,3L))
  for(t in 1:3) {
    expect_equal(F[,1,t],x$H[t,])
    expect_equal(F[1:2,2,t],x$H[t,1:2])
    expect_equal(F[10:16,2,t],x$base)
    expect_equal(F[17:23,3,t],x$base)
  }
  expect_equal(direct_figure_env$post_figure_base_loading(F,x$theta),x$base)
  legacy <- array(1,c(7,1,2))
  expect_identical(direct_figure_env$post_figure_restore_history_FF(list(),legacy),legacy)
})

test_that("sample axis qualification is explicit even when sample and time dimensions match", {
  a <- array(seq_len(2*3*3),c(2,3,3))
  first <- direct_figure_env$post_figure_direct_sample_layout(a,1L,2L,3L)
  last <- direct_figure_env$post_figure_direct_sample_layout(a,2L,2L,3L)
  expect_identical(first,a)
  expect_identical(last,a)
  expect_identical(first,last)
  expect_error(direct_figure_env$post_figure_direct_sample_layout(a,1L,2L,4L),"time axis")
})

test_that("historical objects use their own complete loading rather than a shared order", {
  x <- direct_figure_fixture()
  qh <- direct_figure_env$post_figure_history_loading(x$theta,2L,rep(99,26))
  expect_equal(qh,x$H[2,])
  gh <- x$H[,rev(seq_len(ncol(x$H))),drop=FALSE]
  g <- list(covariate_state=list(specification_id="direct_transfer_v1"),history_gauge_loading=gh)
  expect_equal(direct_figure_env$post_figure_history_loading(g,2L,rep(99,26)),gh[2,])
  expect_equal(direct_figure_env$post_figure_history_loading(list(),1L,1:7),1:7)
})

test_that("named component curves exclude direct and transfer coordinates", {
  x <- direct_figure_fixture()
  x$theta$sm_ens <- list(matrix(1000,26,2),matrix(1000,26,1))
  x$theta$sm_ens[[1]][10:16,] <- 2
  x$theta$sm_ens[[2]][10:16,] <- 3
  expect_equal(direct_figure_env$post_figure_discrepancy_segment(x$theta,1L,x$base),rep(8,2))
  expect_equal(direct_figure_env$post_figure_discrepancy_segment(x$theta,2L,x$base),12)
  hist <- direct_figure_env$covariate_state_spec(7L,c("rain","soil"),c("rain","soil"),c("glofas","nws"))
  tail <- direct_figure_env$covariate_state_spec(7L,c("rain","soil"),c("rain","soil"),"glofas")
  first <- matrix(1000,hist$state_dim,2); first[hist$idx_delta$glofas,] <- 2
  last <- matrix(1000,tail$state_dim,1); last[tail$idx_delta$glofas,] <- 3
  theta <- list(covariate_state=list(history=hist,forecast_state_names=list(hist$state_names,hist$state_names,tail$state_names)),sm_ens=list(first,last))
  expect_equal(direct_figure_env$ndlm_discrepancy_pair(theta,x$base,3L),c(8,8,12))
})


test_that("legacy component displays and new coefficient summaries use named rows", {
  x <- direct_figure_fixture()
  A <- array(seq_len(26*3*4),c(26,3,4))
  old <- direct_figure_env$post_figure_legacy_state_array(x$theta,A)
  expect_identical(old,A[3:26,,,drop=FALSE])
  summary <- direct_figure_env$post_figure_named_coefficients(list(`50`=x$theta),list(`50`=list(samp_theta=A)),2L)
  expect_equal(summary$Component,c(1L,2L,25L,26L))
  expect_equal(summary$Covariate,c("rain","soil","rain","soil"))
  expect_equal(summary$Mechanism,c("direct","direct","transfer","transfer"))
  expect_equal(summary$Mean,vapply(c(1L,2L,25L,26L),function(i)mean(A[i,2,]),numeric(1)))
  expect_true(all(summary$Units=="coefficient per unit of supplied feature; no back-transformation"))
  expect_identical(direct_figure_env$post_figure_component_title(23L,"PPT",x$theta),"Transfer coefficient: rain")
  expect_identical(direct_figure_env$post_figure_component_title(24L,"PPT",x$theta),"Transfer coefficient: soil")
})
