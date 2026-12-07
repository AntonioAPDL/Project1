#!/usr/bin/env Rscript
args <- commandArgs(TRUE);stopifnot(length(args)>=1L)
out <- args[[1]];dir.create(out,recursive=TRUE,showWarnings=FALSE)
mode <- if(length(args)>1L) args[[2]] else "baseline"
stopifnot(requireNamespace("jsonlite",quietly=TRUE),requireNamespace("exdqlm",quietly=TRUE))
rows <- list()
record <- function(id,status,scope,metric=NULL,detail="") {
  rows[[length(rows)+1L]] <<- list(id=id,status=status,scope=scope,metric=metric,detail=detail,reference_error=0)
  jsonlite::write_json(list(rows=rows),file.path(out,"evidence.json"),pretty=TRUE,auto_unbox=TRUE,null="null",na="null")
}
entry <- if("exdqlm_synthesize_from_draws" %in% getNamespaceExports("exdqlm")) "exdqlm_synthesize_from_draws" else "quantileSynthesis"
fun <- getExportedValue("exdqlm",entry)
writeLines(deparse(fun,width.cutoff=500),file.path(out,"installed_synthesis_function.R"))
meta <- list(package_path=find.package("exdqlm"),version=as.character(packageVersion("exdqlm")),
             resolved_name=entry,body_sha256=digest::digest(body(fun),algo="sha256"))
jsonlite::write_json(meta,file.path(out,"namespace_identity.json"),pretty=TRUE,auto_unbox=TRUE)
if(mode=="corrected") {
  source("R/environmetrics/utils_data.R")
  source("R/environmetrics/02_helpers_core.R")
  fun <- post_exdqlm_resolve_synthesis_function()
}
p <- c(.05,.20,.35,.50,.65,.80,.95)
for(M in c(199L,1001L,1000L)) {
  cube <- lapply(p,function(x)rbind(rep(2,41),rep(4,41)))
  a <- fun(cube,p,grid_M=M,n_samp=8192L,seed=1101,T_expected=2L)
  err <- max(abs(a$draws-c(2,4)))
  record(paste0("synthesis.constant.grid",M),if(err<1e-12)"pass" else "fail",
         paste("installed construction",mode),list(max_absolute_error=err,minimum=min(a$draws)),
         "Identical positive point masses must remain the same point masses, with or without exact interior grid knots")
}
base <- stats::qnorm((1:81)/82)
draws <- lapply(seq_along(p),function(i)rbind(base+3*(1-p[i]),base+.3+3*(1-p[i])))
a <- fun(draws,p,grid_M=199L,n_samp=1024L,seed=472,T_expected=2L)
b <- fun(draws,p,grid_M=199L,n_samp=1024L,seed=472,T_expected=2L)
record("synthesis.seed_replay",if(identical(a$draws,b$draws))"pass" else "fail","fixed installed function/seed replay")
record("synthesis.crossed_anchors",if(all(apply(a$quantiles,1,function(x)all(diff(x)>=-1e-12))))"pass" else "fail",
       "PAVA anchors only; rearranged law need not preserve them exactly")
record("synthesis.orientation",if(identical(dim(a$draws),c(2L,1024L)) && all(is.finite(a$draws)))"pass" else "fail","time-by-draw installed output")
tmp <- file.path(out,"synthetic_saved_draws.rds");saveRDS(list(draws=draws,p=p,seed=472),tmp)
z <- readRDS(tmp);c0 <- fun(z$draws,z$p,grid_M=199L,n_samp=1024L,seed=z$seed,T_expected=2L)
record("synthesis.saved_object_replay",if(identical(a$draws,c0$draws))"pass" else "fail","independent saved-object fixture; seven objects, no seven-fit claim")
for(m in c(3L,11L,127L)) {
  x <- sort(sin(seq_len(m)*.713)+seq_len(m)/20);y <- .67
  rho <- function(u,p)u*(p-(u<0))
  P <- sum(abs(outer(x,x,"-")))/2
  empirical <- mean(abs(x-y))-P/m^2
  article <- 2/m*sum(rho(y-x,seq_len(m)/(m+1)))
  expected <- P/(m^2*(m+1))
  record(paste0("score.grid_empirical_identity.m",m),if(abs(article-empirical-expected)<1e-12)"pass" else "fail",
         "deterministic normalization identity",list(difference=article-empirical,expected=expected))
}
if(mode=="corrected") {
  cube <- array(0,c(7L,81L,2L));for(i in 1:7)cube[i,,] <- t(draws[[i]])
  a <- post_exdqlm_synthesize_from_sample_cube(cube,p,n_samp=256,seed=127,grid_M=199L)
  record("production.wrapper",if(identical(dim(a$draws),c(256L,2L)) && all(is.finite(a$draws)))"pass" else "fail",
         "actual repository wrapper after correction")
}
cat("prediction evidence:",length(rows),"rows\n")
