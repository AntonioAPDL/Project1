#!/usr/bin/env Rscript
# Read-only algebraic diagnostic; never imports or modifies fitted results.
args<-commandArgs(TRUE);stopifnot(length(args)==2L)
repo<-normalizePath(args[1]);out<-args[2];stopifnot(!dir.exists(out));dir.create(out,recursive=TRUE)
source(file.path(repo,"R/calibration/real_diagnostic.R"))
d<-2L;Tn<-3L;N<-d*(Tn+1L)
G<-matrix(c(.9,0,.2,.95),d,d);W<-matrix(c(.08,.02,.02,.04),d,d)
C0<-diag(c(.4,.6));V<-diag(c(.1,.2));W_inv<-solve(W)
Q<-matrix(0,N,N);b<-numeric(N);ix<-function(t)d*t+seq_len(d)
Q[ix(0),ix(0)]<-solve(C0)
y<-matrix(c(.3,.1,.5,-.2,.7,.4),d,Tn)
for(t in seq_len(Tn)) {
  now<-ix(t);prev<-ix(t-1L)
  Q[now,now]<-Q[now,now]+W_inv+solve(V)
  Q[prev,prev]<-Q[prev,prev]+t(G)%*%W_inv%*%G
  Q[prev,now]<-Q[prev,now]-t(G)%*%W_inv
  Q[now,prev]<-Q[now,prev]-W_inv%*%G
  b[now]<-solve(V,y[,t])
}
C<-solve(Q);m<-as.numeric(C%*%b);t<-2L
Ct<-C[ix(t),ix(t)];Cm<-C[ix(t-1L),ix(t-1L)];lag<-C[ix(t),ix(t-1L)]
delta<-m[ix(t)]-as.numeric(G%*%m[ix(t-1L)])
exact<-Ct+G%*%Cm%*%t(G)-lag%*%t(G)-G%*%t(lag)+tcrossprod(delta)
P<-G%*%Cm%*%t(G)
legacy_raw<-P+Ct-2*P%*%solve(P+W,Ct)+tcrossprod(delta)
legacy_sym<-(legacy_raw+t(legacy_raw))/2
epsilon<-365;nu_mean<-d+1+epsilon;nu_posterior<-nu_mean+1
prior_mean<-W
updated_mean<-(epsilon*prior_mean+exact)/(epsilon+1)
conjugate_scale<-epsilon*prior_mean+exact
stopifnot(max(abs(updated_mean-conjugate_scale/(nu_posterior-d-1)))<1e-14)
gap<-norm(exact-legacy_sym,"F")
stopifnot(gap>1e-6,all(eigen(exact,symmetric=TRUE)$values>0),nu_mean/epsilon>1)
jsonlite::write_json(list(kind="read_only_covariance_objective_algebra_v1",dense_joint_reference=TRUE,
  scatter=list(exact=exact,legacy_local_closure_symmetrized=legacy_sym,Frobenius_difference=gap,
    relative_difference=gap/norm(exact,"F"),interpretation="Local smoothed marginals do not determine the exact lag covariance"),
  inverse_wishart=list(d=d,epsilon=epsilon,helper_nu=nu_mean,
    helper_precision_multiplier=nu_mean/epsilon,plugin_precision_multiplier=1,
    prior_to_posterior_nu=nu_posterior,posterior_precision_denominator=epsilon+1,
    interpretation="A mean, concentration and conditioning convention must be specified together"),
  code=lapply(c("DISC_kalman_synth.cpp","DISC_kalman_synth_transfer_forecast.cpp",
    "DISC_Optimal_Synth_Ranges_W.r","DISC_Optimal_Synth_Ranges_W_transfer_forecast.r"),
    function(p)qd_ref(file.path(repo,p))),
  diagnostic_source=qd_ref(file.path(repo,"scripts/review_quantile_covariance_objective.R")),
  fitted_results_read=FALSE,inference_changed=FALSE,posterior_accuracy_assessed=FALSE),
  file.path(out,"review.json"),auto_unbox=TRUE,pretty=TRUE,digits=NA)
