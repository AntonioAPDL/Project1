#!/usr/bin/env Rscript
args <- commandArgs(TRUE)
stopifnot(length(args) == 1L)
out <- args[[1]]; dir.create(out, recursive=TRUE, showWarnings=FALSE)
stopifnot(requireNamespace("jsonlite", quietly=TRUE))
packages <- c("jsonlite","Rcpp","RcppArmadillo","RcppEigen","BH","truncnorm",
              "expint","crch","nimble","numDeriv","exdqlm","yaml","Matrix","testthat")
rows <- lapply(packages, function(pkg) {
  msg <- character()
  ok <- tryCatch(withCallingHandlers(requireNamespace(pkg, quietly=TRUE),
                 warning=function(w) {msg <<- c(msg,conditionMessage(w)); invokeRestart("muffleWarning")}),
                 error=function(e) {msg <<- c(msg,conditionMessage(e)); FALSE})
  list(id=paste0("dependency.",pkg), status=if(ok) "pass" else "inconclusive",
       scope="invocation dependency inventory, not a numerical model check",
       detail=if(ok) list(version=as.character(utils::packageVersion(pkg)),
                         path=find.package(pkg), warnings=msg) else list(messages=msg))
})
meta <- list(R=R.version.string, executable=file.path(R.home("bin"),"Rscript"),
             library_paths=.libPaths(), session=capture.output(sessionInfo()),
             environment=as.list(Sys.getenv(c("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                                              "LD_LIBRARY_PATH","R_LIBS_USER","R_MAKEVARS_USER","TZ","LC_ALL"))),
             rng_kind=RNGkind(), rows=rows)
jsonlite::write_json(meta,file.path(out,"evidence.json"),pretty=TRUE,auto_unbox=TRUE,null="null")
cat(R.version.string,"; available packages:",sum(vapply(rows,function(x)x$status=="pass",TRUE)),"/",length(rows),"\n")
