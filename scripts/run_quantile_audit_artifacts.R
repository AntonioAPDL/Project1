#!/usr/bin/env Rscript
args <- commandArgs(TRUE);stopifnot(length(args)==2L)
inventory <- read.csv(args[[1]],stringsAsFactors=FALSE);out <- args[[2]]
dir.create(out,recursive=TRUE,showWarnings=FALSE);stopifnot(requireNamespace("jsonlite",quietly=TRUE))
records <- vector("list",nrow(inventory));rows <- list()
for(i in seq_len(nrow(inventory))) {
  r <- inventory[i,];p <- r$path
  info <- tryCatch({
    if(file.info(p)$size>64*1024^2) stop("Larger than metadata-inspection limit")
    z <- readRDS(p); d <- dim(z)
    list(status="read",class=class(z),dim=d,names=if(is.list(z))head(names(z),40)else NULL,
         constituent_cube_candidate=is.numeric(z)&&length(d)==3L&&d[1]==7L,
         quantile_names=if(length(d)==3L)dimnames(z)[[1L]]else NULL)
  },error=function(e)list(status="inconclusive",message=conditionMessage(e)))
  records[[i]] <- c(as.list(r),info)
  if(i%%25L==0L)cat("Inspected",i,"retained objects\n")
}
models <- unique(paste(inventory$model,inventory$cutoff,sep="/"))
for(key in models) {
  ids <- which(paste(inventory$model,inventory$cutoff,sep="/")==key)
  cubes <- Filter(function(x)isTRUE(x$constituent_cube_candidate),records[ids])
  rows[[length(rows)+1L]] <- list(id=paste0("artifact_capability/",key),status="pass",scope="retained-object inspection, no inference replay",
    detail=list(read_count=sum(vapply(records[ids],function(x)x$status=="read",TRUE)),
                constituent_cube_candidates=lapply(cubes,function(x)list(path=x$path,dim=x$dim,quantile_names=x$quantile_names)),
                fitted_factor_continuation="not established by predictive draws",
                resynthesis=if(length(cubes))"candidate seven-constituent cube; check source order/dates before score use"else"not established"))
}
jsonlite::write_json(list(rows=rows,objects=records),file.path(out,"evidence.json"),pretty=TRUE,auto_unbox=TRUE,null="null",na="null")
