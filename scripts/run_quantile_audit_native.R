#!/usr/bin/env Rscript
# One structural route per R process. Central orchestration owns all budgets.
args <- commandArgs(trailingOnly=TRUE)
if(length(args)!=2L || !args[[1]] %in% c("U","drop","keep"))
  stop("Usage: Rscript --vanilla scripts/run_quantile_audit_native.R <U|drop|keep> <new-output-dir>")
route<-args[[1]]
script_arg<-grep("^--file=",commandArgs(FALSE),value=TRUE)
if(length(script_arg)!=1L)stop("Cannot resolve script source path")
repo<-dirname(dirname(normalizePath(sub("^--file=","",script_arg))))
out<-normalizePath(args[[2]],mustWork=FALSE)
if(out==repo || startsWith(paste0(out,"/"),paste0(repo,"/")))
  stop("Numerical evidence must be outside the source worktree")
if(file.exists(file.path(out,"evidence.json")) || file.exists(file.path(out,"native_payload.rds")))
  stop("Output already contains an attempt; use a fresh attempt directory")
dir.create(out,recursive=TRUE,showWarnings=FALSE)
for(p in c("jsonlite","digest","Rcpp","RcppArmadillo","RcppEigen"))
  if(!requireNamespace(p,quietly=TRUE))stop(sprintf("Mandatory dependency unavailable: %s",p))
source(file.path(repo,"R/model_audit/quantile_native_v3.R"),local=FALSE)
Sys.setenv(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
           VECLIB_MAXIMUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
warnings_seen<-character()
evidence<-tryCatch(withCallingHandlers(qnative_run(repo,out,route),warning=function(w){
  warnings_seen<<-c(warnings_seen,conditionMessage(w))
}),error=function(e){
  partial<-file.path(out,"evidence.partial.json")
  prior<-if(file.exists(partial))jsonlite::read_json(partial,simplifyVector=FALSE) else list()
  c(prior,list(qnative_evidence(paste0("native/",route,"/execution"),
    "inconclusive","Actual native suite could not complete",
    NULL,list(error=conditionMessage(e),call=paste(deparse(conditionCall(e)),collapse=" ")),NULL)))
})
if(length(warnings_seen))evidence[[length(evidence)+1L]]<-qnative_evidence(
  paste0("native/",route,"/warnings"),"inconclusive","Unclassified execution warnings",
  list(count=length(warnings_seen)),unique(warnings_seen),NULL)
jsonlite::write_json(evidence,file.path(out,"evidence.json"),auto_unbox=TRUE,
  pretty=TRUE,null="null",digits=16)
cat(sprintf("Native %s evidence: %s\n",route,file.path(out,"evidence.json")))
# Exit0 means the evidence receipt was emitted, including fail/inconclusive rows.
# The central coverage ledger decides which downstream conclusions are permitted.
