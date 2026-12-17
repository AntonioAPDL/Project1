#!/usr/bin/env Rscript
args<-commandArgs(TRUE);stopifnot(length(args)==1L)
root<-normalizePath(args[1]);c<-jsonlite::read_json(file.path(root,"campaign.json"))
source(file.path(root,"source/R/calibration/real_diagnostic.R"))
records<-list()
for(id in names(c$prior_evidence)) for(n in c(150L,200L,300L)) {
  refs<-c$prior_evidence[[id]]
  old<-refs[[match(sprintf("prediction_%04d.rds",n),vapply(refs,function(x)basename(x$path),""))]]
  a<-readRDS(qd_checked(old));p<-file.path(root,"drivers",id,sprintf("prediction_%04d.rds",n))
  b<-readRDS(p)
  stopifnot(identical(a,b))
  records[[length(records)+1L]]<-list(id=id,iteration=n,exact=TRUE,old=old,current=qd_ref(p))
}
jsonlite::write_json(list(status="PASS_EXACT_CHECKPOINT_PREDICTIONS",records=records,
  verification_read=FALSE),file.path(root,"prediction_parity.json"),auto_unbox=TRUE,pretty=TRUE)
