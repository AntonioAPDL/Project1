root_direct_post <- normalizePath(testthat::test_path("..", ".."))
source(file.path(root_direct_post,"R/model_audit/quantile_reference.R"))
source(file.path(root_direct_post,"R/unified/covariate_state_spec.R"))

direct_post_fixture <- function(keep=TRUE) {
  native<-c("beta:ppt","theta:1","theta:2","delta:glofas:1","delta:glofas:2",
    "delta:nwm:1","delta:nwm:2","zeta","psi:ppt")
  names_f<-list(if(keep)native else native[1:7],if(keep)native[-c(6L,7L)] else native[1:5])
  sm<-matrix(seq_along(native)/3,length(native),3L)
  C<-diag(.5,length(native));C[1L,2L]<-C[2L,1L]<-.1;C[1L,8L]<-C[8L,1L]<-.2
  smf<-lapply(names_f,function(nm)matrix(match(nm,native)/3,length(nm),if(length(nm)==length(names_f[[1L]]))2L else 1L))
  Cf<-lapply(seq_along(names_f),function(i){idx<-match(names_f[[i]],native);array(C[idx,idx],c(length(idx),length(idx),ncol(smf[[i]])))})
  hs<-lapply(seq_along(names_f),function(i){nm<-names_f[[i]];h<-matrix(0,ncol(smf[[i]]),length(nm));h[,1L]<-if(i==1L)c(.2,.8)else-.4;h[,2:3]<-matrix(c(1,.5),nrow(h),2L,byrow=TRUE);if(keep)h[,match("zeta",nm)]<-1;h})
  h_hist<-matrix(0,3L,length(native));h_hist[,1L]<-c(.1,.3,.5);h_hist[,2:3]<-matrix(c(1,.5),3L,2L,byrow=TRUE);h_hist[,8L]<-1
  spec<-covariate_state_spec(2L,"ppt","ppt",c("glofas","nwm"))
  meta<-list(specification_id="direct_transfer_v1",semantic_spec=spec,native_state_names=native,
    forecast_state_names=names_f,gauge_loadings_history=h_hist,gauge_loadings_forecast=hs,
    transfer_forecast_active=keep)
  obj<-list(sm=sm,sC=array(C,c(length(native),length(native),3L)),sm_ens=smf,sC_ens=Cf,covariate_state=meta,specification_id="direct_transfer_v1")
  samples<-lapply(smf,function(m)list(samp_theta=array(rep(m,4L),c(nrow(m),ncol(m),4L))))
  list(obj=obj,samples=samples)
}

direct_post_env <- function() {
  e<-new.env(parent=baseenv())
  model_audit_extract_functions(file.path(root_direct_post,"R/environmetrics/02_helpers_core.R"),
    c("post_covariate_state_loading","post_complete_location_moments"),e)
  model_audit_extract_functions(file.path(root_direct_post,"R/environmetrics/40_figures_multivar_only.R"),
    c("safe_get","infer_theta_segment_layout","multivar_direct_state_metadata",
      "multivar_direct_forecast_samples","multivar_direct_forecast_interval","multivar_direct_named_component_summary",
      "extract_multivar_q50_forecast_samples","compute_multivar_q50_state_interval",
      "infer_transfer_layout_q50","authoritative_support_project_theta"),e)
  model_audit_extract_functions(file.path(root_direct_post,"R/environmetrics/40_figures_smoke_fast.R"),
    c("smoke_project_state_gaussian","smoke_build_usgs_projection_weights"),e)
  e
}

testthat::test_that("multivariate forecast plots use full saved daily h in T0 and T1", {
  for(keep in c(FALSE,TRUE)) {
    z<-direct_post_fixture(keep);e<-direct_post_env()
    assign("new.theta.out_50_exAL_synth_DISC",z$obj,e)
    assign("samp.theta_ens_50_exAL_synth_DISC",z$samples,e)
    draws<-e$extract_multivar_q50_forecast_samples(3L)
    intervals<-e$compute_multivar_q50_state_interval(3L)
    expected<-unlist(lapply(seq_along(z$obj$sm_ens),function(s){
      h<-z$obj$covariate_state$gauge_loadings_forecast[[s]]
      rowSums(h*t(z$obj$sm_ens[[s]]))
    }))
    testthat::expect_equal(draws[,1L],expected)
    testthat::expect_equal(intervals$mean,expected)
    cursor<-0L
    for(s in seq_along(z$obj$sm_ens))for(lead in seq_len(ncol(z$obj$sm_ens[[s]]))) {
      cursor<-cursor+1L;h<-z$obj$covariate_state$gauge_loadings_forecast[[s]][lead,]
      variance<-drop(t(h)%*%z$obj$sC_ens[[s]][,,lead]%*%h)
      testthat::expect_equal(intervals$upper[cursor]-intervals$mean[cursor],1.96*sqrt(variance))
      # No ambient p, J, transfer mode, FF_list or FF matrix is provided.
      projected<-e$smoke_project_state_gaussian(z$obj$sm_ens[[s]][,lead],
        z$obj$sC_ens[[s]][,,lead],NULL,s,theta_obj=z$obj,lead=lead,global_index=cursor)
      testthat::expect_equal(projected[["mean"]],expected[cursor])
      testthat::expect_equal(projected[["sd"]]^2,variance)
    }
    testthat::expect_false(any(c("p","J","FF","FF_list","ppx")%in%ls(e)))
  }
})

testthat::test_that("historical location bands retain beta and all posterior cross terms", {
  z<-direct_post_fixture();e<-direct_post_env()
  out<-e$authoritative_support_project_theta(z$obj)
  for(t in seq_len(3L)) {
    h<-z$obj$covariate_state$gauge_loadings_history[t,]
    testthat::expect_equal(out$mu_usgs[t],sum(h*z$obj$sm[,t]))
    testthat::expect_equal(out$sd_usgs[t]^2,drop(t(h)%*%z$obj$sC[,,t]%*%h))
  }
})

testthat::test_that("legacy component-coordinate diagnostics decline the new state order", {
  e<-direct_post_env();z<-direct_post_fixture()
  testthat::expect_warning(layout<-e$infer_transfer_layout_q50(z$obj,2L),"DIRECT_COMPONENT_PLOT_UNQUALIFIED")
  testthat::expect_false(layout$valid)
  testthat::expect_identical(layout$reason,"direct_regression_component_decomposition_unqualified")
  z$obj$covariate_state$gauge_loadings_forecast<-NULL
  testthat::expect_error(e$multivar_direct_forecast_interval(z$obj,3L),"lacks its saved complete")
})

testthat::test_that("U smoke location summaries use the saved joint state law", {
  e<-new.env(parent=baseenv())
  model_audit_extract_functions(file.path(root_direct_post,"R/environmetrics/40_figures_smoke_fast.R"),
    c("safe_obj_list","quantile_prob_label","fetch_univar_active_q_probs_smoke",
      "smoke_direct_univar_location_summary","build_univar_location_forecast_summary"),e)
  e$q_s_active<-c(.25,.5,.75)
  spec<-covariate_state_spec(2L,"ppt","ppt");d<-spec$state_dim
  F<-array(0,c(d,1L,2L));F[1L,1L,]<-1;F[3L,1L,]<-c(.2,.8);F[4L,1L,]<-1
  G<-array(rep(diag(d),2L),c(d,d,2L));G[4L,4L,]<-.9;G[4L,5L,]<-c(.1,.5)
  meta<-list(specification_id="direct_transfer_v1",state_spec=spec,
    FF_future=F,GG_future=G,discount_matrix=diag(.02,d),forecast_rule="historical_discount")
  C<-diag(.3,d);C[1L,3L]<-C[3L,1L]<-.12
  for(tag in c("25","50","75")) {
    sm<-matrix(seq_len(d)/5,d,3L)
    obj<-list(sm=sm,sC=array(C,c(d,d,3L)),covariate_state=meta)
    assign(sprintf("new.theta.out_%s_exAL_synth_DISC_uni",tag),obj,e)
    assign(sprintf("samp.theta_%s_exAL_synth_DISC_uni",tag),array(rep(sm,8L),c(d,3L,8L)),e)
  }
  old<-Sys.getenv("CALIBRATION_CODE_ROOT",unset=NA_character_)
  on.exit(if(is.na(old))Sys.unsetenv("CALIBRATION_CODE_ROOT")else Sys.setenv(CALIBRATION_CODE_ROOT=old),add=TRUE)
  Sys.setenv(CALIBRATION_CODE_ROOT=root_direct_post)
  out<-e$build_univar_location_forecast_summary()
  source(file.path(root_direct_post,"R/unified/univar_quantile_direct.R"),local=TRUE)
  expected<-univar_quantile_direct_forecast_moments(meta,obj$sm[,3L],C)
  testthat::expect_equal(out$loc_q50[2L,],expected$location)
  testthat::expect_equal(out$loc_q50[3L,]-out$loc_q50[2L,],stats::qnorm(.975)*sqrt(expected$location_variance))
  testthat::expect_identical(dim(out$q50_samples),c(8L,2L))
  testthat::expect_identical(out$forecast_rule,"historical_discount")
  testthat::expect_false(any(c("FF","GG","X_f","p","ppx","ranges","initial_delta")%in%ls(e)))
})


testthat::test_that("named contribution intervals preserve combined covariance and source identities", {
  for(keep in c(FALSE,TRUE)) {
    z<-direct_post_fixture(keep);e<-direct_post_env()
    for(phase in c("history","forecast")) {
      rows<-e$multivar_direct_named_component_summary(z$obj,phase,index=1L,
        segment=if(phase=="forecast")1L else NULL,local_index=1L)
      get_row<-function(name)rows[rows$component==name,,drop=FALSE]
      testthat::expect_equal(get_row("gauge")$mean,
        get_row("base")$mean+get_row("direct")$mean+get_row("transfer")$mean)
      testthat::expect_equal(get_row("source:glofas")$mean,
        get_row("gauge")$mean+get_row("discrepancy:glofas")$mean)
      h<-if(phase=="history")z$obj$covariate_state$gauge_loadings_history[1L,] else z$obj$covariate_state$gauge_loadings_forecast[[1L]][1L,]
      C<-if(phase=="history")z$obj$sC[,,1L] else z$obj$sC_ens[[1L]][,,1L]
      testthat::expect_equal(get_row("gauge")$variance,drop(t(h)%*%C%*%h))
      if(phase=="history" || keep) {
        testthat::expect_true(get_row("total_covariate")$variance >
          get_row("direct")$variance+get_row("transfer")$variance)
      } else testthat::expect_false(get_row("transfer")$active)
      testthat::expect_identical(unique(rows$interval_kind),"approximate_state_location_interval")
    }
    tail_rows<-e$multivar_direct_named_component_summary(z$obj,"forecast",3L,segment=2L,local_index=1L)
    testthat::expect_false(any(grepl("nwm",tail_rows$component)))
    testthat::expect_true(any(tail_rows$component=="direct"))
  }
})
