#!/usr/bin/env Rscript
# Independent algebra on retained tiny-run outputs; never fits or refreshes them.
args <- commandArgs(TRUE);stopifnot(length(args)==2L)
runtime <- normalizePath(args[1L]);out <- args[2L]
if(file.exists(out))stop("Use a new output directory")
dir.create(out,recursive=TRUE)
rows <- list();input_files <- list()
read_input <- function(path,reader=readRDS) {
  path<-normalizePath(path);before<-digest::digest(file=path,algo="sha256")
  value<-reader(path)
  if(!identical(before,digest::digest(file=path,algo="sha256")))stop("Captured input changed while being read")
  input_files[[path]]<<-before
  value
}
record <- function(id,ok,detail,metric=NULL) {
  rows[[length(rows)+1L]] <<- list(id=id,status=if(isTRUE(ok))"pass"else"fail",detail=detail,metric=metric)
  jsonlite::write_json(list(rows=rows,input_files=input_files),file.path(out,"evidence.json"),pretty=TRUE,auto_unbox=TRUE,digits=16)
}
scaled <- function(x,y) max(abs(as.numeric(x)-as.numeric(y))/(1+abs(as.numeric(y))))
for(p in c(.5,.05,.95))for(route in c("U","drop","keep"))for(family in c("al","exal")) {
  id <- sprintf("%s_%s_p%02d",route,family,round(p*100))
  path <- file.path(runtime,"integration",paste0(id,"_qualified"))
  if(!dir.exists(path))path <- file.path(runtime,"integration",id)
  cap <- read_input(file.path(path,"after_sampling.rds"))
  initial <- read_input(file.path(path,"initialization.rds"))
  loop <- read_input(file.path(path,"loop_exit.rds"))
  manifest <- read_input(file.path(path,"adapter_manifest.json"),function(p)jsonlite::read_json(p,simplifyVector=TRUE))
  record(paste0(id,"/source_identity"),identical(manifest$original_sha256,digest::digest(file=manifest$original,algo="sha256")),
    "The captured native driver matches the current selected source bytes")
  g <- cap$new.gamsig.out;facts <- g$factors;sc <- cap$local_scope
  n <- as.integer(if(route=="U")cap$TT else cap$TT_sub)
  expected <- if(route=="U")rep(n,length(facts))else c(n,n+sc$ranges*sc$num_mem)
  attained <- vapply(facts,function(f)f$payload$statistics$N,0)
  priors <- identical(vapply(initial$new.gamsig.out$factors,function(f)f$payload$prior_id,""),
    vapply(facts,function(f)f$payload$prior_id,""))
  record(paste0(id,"/counts_and_fixed_priors"),identical(as.numeric(attained),as.numeric(expected))&&priors&&
      all(vapply(initial$new.gamsig.out$factors,function(f)f$update_count==0L,FALSE))&&
      all(vapply(facts,function(f)f$update_count>=1L,FALSE)),
    "Independent source/member counts include each lead/member once; initialization is excluded from updates and fixed priors persist",
    list(expected_count=expected,attained_count=attained,unchanged_priors=priors))
  eig <- vapply(seq_along(facts),function(j) {
    # E[(1,A,sigma*k)(1,A,sigma*k)'/(sigma*B)] is necessarily PSD.
    a<-g$E.invb.inv.sigma[j];b<-g$E.a.invb.inv.sigma[j];c<-g$E.a2.invb.inv.sigma[j]
    d<-g$E.c.invb.absgam[j];e<-g$E.c.a.invb.absgam[j];f<-g$E.c2.invb.absgam2.sigma[j]
    G<-matrix(c(a,b,d,b,c,e,d,e,f),3L,3L)
    min(eigen(G,symmetric=TRUE,only.values=TRUE)$values)/max(1e-12,max(abs(G)))
  },0)
  record(paste0(id,"/coherent_coupled_moments"),all(is.finite(eig))&&min(eig)>=-1e-10&&
      all(g$E.sigma*g$E.inv.sigma>=1-1e-10),
    "Necessary coupled-moment coherence is checked directly from actual consumed coefficients",
    list(min_scaled_gram_eigenvalue=min(eig),scale_inverse_products=as.numeric(g$E.sigma*g$E.inv.sigma)))
  st<-cap$new.theta.out;FF<-cap$FF
  means<-seconds<-matrix(0,nrow(g$E.sigma),n)
  minimum_cov<-Inf
  for(t in seq_len(n)) {
    C<-st$sC[,,t];h<-matrix(FF[,,t],nrow=dim(FF)[1L])
    mu<-as.numeric(t(h)%*%st$sm[,t]);means[,t]<-mu
    seconds[,t]<-mu^2+diag(t(h)%*%C%*%h)
    minimum_cov<-min(minimum_cov,min(eigen((C+t(C))/2,symmetric=TRUE,only.values=TRUE)$values)/max(1e-12,max(abs(C))))
  }
  error<-max(scaled(means,st$exps[,seq_len(n),drop=FALSE]),scaled(seconds,st$exps2[,seq_len(n),drop=FALSE]))
  record(paste0(id,"/state_projection"),is.finite(error)&&error<1e-10&&minimum_cov>=-1e-8,
    "Independent loading projections reproduce the native state first/raw-second moments; historical marginal covariances are PSD",
    list(max_scaled_projection_error=error,min_scaled_covariance_eigenvalue=minimum_cov))
  loopids<-vapply(loop$new.gamsig.out$factors,function(f)f$commit_id,"")
  record(paste0(id,"/sampling_phase"),identical(g$sampled_commit_ids,loopids)&&
      identical(g$factors,loop$new.gamsig.out$factors)&&
      all(vapply(g$support_adjustments,function(a)length(a$requested)==2L&&length(a$adjustment)==2L,FALSE)),
    "Sampled factors equal the loop-exit factors, with requested/actual support adjustments retained")
}
inputs_unchanged<-all(vapply(names(input_files),function(p)
  identical(input_files[[p]],digest::digest(file=p,algo="sha256")),FALSE))
jsonlite::write_json(list(rows=rows,input_files=input_files,inputs_unchanged=inputs_unchanged),
  file.path(out,"evidence.json"),pretty=TRUE,auto_unbox=TRUE,digits=16)
if(!inputs_unchanged)stop("Captured inputs changed during the independent checks")
if(any(vapply(rows,function(r)r$status!="pass",FALSE)))quit(status=1L)
