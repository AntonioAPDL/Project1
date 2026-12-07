#!/usr/bin/env Rscript
# Read-only diagnostic of saved first/inverse GIG moments and stored summaries.
# No current production code, fit, native build, or model replay is executed.
av <- commandArgs(TRUE); cfg <- list(); fit_dirs <- character(); i <- 1L
while (i <= length(av)) {
  if (!startsWith(av[i], "--") || i == length(av)) stop("Expected --key value")
  key <- gsub("-", "_", substring(av[i], 3L), fixed=TRUE)
  if (key == "fit_dir") fit_dirs <- c(fit_dirs, av[i+1L]) else cfg[[key]] <- av[i+1L]
  i <- i+2L
}
for (p in c("jsonlite", "digest")) if (!requireNamespace(p, quietly=TRUE)) stop("Missing package ",p)
if (!length(fit_dirs) || is.null(cfg$output_dir)) stop("Supply --output-dir and one or more --fit-dir")
out <- normalizePath(cfg$output_dir, mustWork=FALSE)
if (file.exists(out) || dir.exists(out)) stop("Output directory must be new")
dir.create(out, recursive=TRUE); out <- normalizePath(out)
rows <- list(); sha <- function(p) digest::digest(file=p,algo="sha256")
record <- function(id,status,scope,metric=NULL,reference_error=NULL,detail=NULL) {
  z <- list(id=id,status=status,scope=scope,metric=metric,reference_error=reference_error,detail=detail)
  rows[[length(rows)+1L]] <<- z
  cat(jsonlite::toJSON(z,auto_unbox=TRUE,digits=16,null="null",na="null"),"\n",
    file=file.path(out,"gig_retained_evidence.jsonl"),append=TRUE)
}
numeric_matrix <- function(z,label) {
  if (is.data.frame(z)) {
    if (!all(vapply(z,is.numeric,FALSE))) stop(label," contains a nonnumeric column")
    z <- as.matrix(z)
  }
  if (!is.numeric(z) || !is.matrix(z)) stop(label," must be a numeric matrix")
  z
}
reference <- function(x) {
  f <- function(t) exp(-t)/(2*x+t)
  fine <- stats::integrate(f,0,Inf,rel.tol=1e-12,abs.tol=1e-15,subdivisions=1000L)
  coarse <- stats::integrate(f,0,Inf,rel.tol=1e-10,abs.tol=1e-15,subdivisions=1000L)
  c(D=fine$value,integrator_estimate=fine$abs.error,refinement=abs(fine$value-coarse$value))
}
analyze_fit <- function(fitdir) {
  fitdir <- normalizePath(fitdir,mustWork=TRUE); case <- basename(fitdir)
  rp <- file.path(fitdir,"loop_exit.rds"); mp <- file.path(fitdir,"adapter_manifest.json")
  stopifnot(file.exists(rp),file.exists(mp))
  cap <- readRDS(rp); man <- jsonlite::read_json(mp,simplifyVector=TRUE)
  val <- function(n) if(!is.null(cap[[n]]))cap[[n]] else cap$local_scope[[n]]
  h <- val("new.uts.out"); f <- val("new.uts.out_f")
  m <- numeric_matrix(h$E.uts,"historical E.uts")
  iv <- numeric_matrix(h$E.inv.uts,"historical E.inv.uts")
  if (!identical(dim(m),dim(iv))) stop("Historical moment axes differ")
  hlog <- numeric_matrix(h$E.log.uts,"historical E.log.uts")
  hent <- numeric_matrix(h$tot.entrop,"historical entropy")
  if (nrow(hlog)!=nrow(m)||ncol(hlog)!=1L||!identical(dim(hlog),dim(hent))) stop("Historical stored-summary axes differ")
  blocks <- lapply(seq_len(nrow(m)),function(j) list(label=paste0("history/source",j),
    mean=m[j,],inverse=iv[j,],stored_log=hlog[j,1],stored_entropy=hent[j,1]))
  if (!is.null(f)) {
    if (length(f$E.uts)!=length(f$E.inv.uts)||length(f$E.uts)!=length(f$E.log.uts)||
        length(f$E.uts)!=length(f$tot.entrop)) stop("Forecast source counts differ")
    for (j in seq_along(f$E.uts)) {
      fm <- numeric_matrix(f$E.uts[[j]],"forecast E.uts")
      fi <- numeric_matrix(f$E.inv.uts[[j]],"forecast E.inv.uts")
      fl <- numeric_matrix(f$E.log.uts[[j]],"forecast E.log.uts")
      fh <- numeric_matrix(f$tot.entrop[[j]],"forecast entropy")
      if (!identical(dim(fm),dim(fi))||nrow(fl)!=1L||ncol(fl)!=ncol(fm)||!identical(dim(fl),dim(fh))) stop("Forecast moment/summary axes differ")
      for (k in seq_len(ncol(fm))) blocks[[length(blocks)+1L]] <- list(
        label=paste0("forecast/source",j+1L,"/member",k),mean=fm[,k],inverse=fi[,k],
        stored_log=fl[1,k],stored_entropy=fh[1,k])
    }
  }
  totals <- list(n=0L,excluded=0L,above350=0L,above709=0L,max_x=0,
    Elog_error=0,entropy_error=0,objective_error=0,complete=TRUE)
  for (b in blocks) {
    mm <- as.numeric(b$mean); vv <- as.numeric(b$inverse); prod <- mm*vv
    # Floor values do not identify a genuine half-order GIG law. Also reject
    # badly conditioned subtraction in E[V]E[1/V]-1 rather than invent x.
    x <- 1/(prod-1); chi <- x/vv; psi <- x*vv
    condition <- 64*.Machine$double.eps*abs(prod)/(prod-1)
    near_floor <- function(z) is.finite(z)&abs(z-1e-6)<=1e-12
    valid <- is.finite(mm)&is.finite(vv)&mm>1e-10&vv>1e-10&is.finite(prod)&
      prod>1&is.finite(x)&x>1e-6&is.finite(chi)&chi>0&is.finite(psi)&psi>0&
      is.finite(condition)&condition<1e-8&!near_floor(chi)&!near_floor(psi)
    valid[is.na(valid)] <- FALSE
    complete <- all(valid)&&all(is.finite(c(b$stored_log,b$stored_entropy)))
    totals$n <- totals$n+length(mm); totals$excluded <- totals$excluded+sum(!valid)
    totals$above350 <- totals$above350+sum(x[valid]>350)
    totals$above709 <- totals$above709+sum(x[valid]>709)
    if(any(valid))totals$max_x <- max(totals$max_x,max(x[valid]))
    if (!complete) {
      totals$complete <- FALSE
      record(paste(case,b$label,sep="/"),"inconclusive","Retained half-order GIG moments",
        list(n=length(mm),excluded=sum(!valid),stored_Elog=b$stored_log,stored_entropy=b$stored_entropy),
        detail="Aggregate comparison requires every coordinate to have positive coherent unfloored moments, no reconstructed parameter at its clamp value, and stable moment inversion")
      next
    }
    rr <- vapply(x,reference,c(D=0,integrator_estimate=0,refinement=0))
    ref_log <- sum(-log(vv)+rr["D",])
    ref_entropy <- sum(.5*(1+log(2*pi)-2*log(vv)-log(x)+rr["D",]))
    de <- b$stored_log-ref_log; dh <- b$stored_entropy-ref_entropy
    dc <- dh-.5*de
    totals$Elog_error <- totals$Elog_error+de
    totals$entropy_error <- totals$entropy_error+dh
    totals$objective_error <- totals$objective_error+dc
    record(paste(case,b$label,sep="/"),"measured","Stored GIG summaries versus independent retained-moment reconstruction",
      list(n=length(mm),excluded=0L,x_range=range(x),count_x_above350=sum(x>350),count_x_above709=sum(x>709),
        stored=list(Elog=b$stored_log,entropy=b$stored_entropy,objective_contribution=b$stored_entropy-.5*b$stored_log),
        reference=list(Elog=ref_log,entropy=ref_entropy,objective_contribution=ref_entropy-.5*ref_log),
        stored_minus_reference=list(Elog=de,entropy=dh,objective_contribution=dc)),
      list(sum_D_integrator_estimates=sum(rr["integrator_estimate",]),sum_D_refinements=sum(rr["refinement",]),
        max_moment_inversion_roundoff_condition_indicator=max(condition)),
      "x=1/(E[V]E[1/V]-1), eta=1/E[1/V]; D comes from integral exp(-t)/(2x+t), with no E1 or current-source call. Threshold counts are diagnostic, not measured API-underflow counts. The combined contribution is H-0.5 Elog.")
  }
  record(paste0(case,"/aggregate"),if(totals$complete)"measured"else"inconclusive",
    "Actual saved latent-summary contribution on the retained factor; no refit",
    totals,detail=list(capture=rp,capture_sha256=sha(rp),captured_source=man$original,
      captured_source_sha256=man$original_sha256,iterations=val("iter"),
      limitations="The first/inverse moments identify an effective half-order GIG law only under the stated unfloored-coordinate checks. Numerical conditioning indicators and integrate estimates are not rigorous uniform error bounds. This comparison does not recompute an entire ELBO, establish convergence, or validate a full posterior."))
}
for (fitdir in fit_dirs) tryCatch(analyze_fit(fitdir),error=function(e)
  record(paste0(basename(fitdir),"/execution"),"inconclusive","Retained-capture diagnostic",detail=conditionMessage(e)))
counts <- as.list(table(vapply(rows,`[[`,"","status")))
jsonlite::write_json(list(configuration=cfg,fit_dirs=fit_dirs,rows=rows,status_counts=counts),
  file.path(out,"gig_retained_summary.json"),auto_unbox=TRUE,pretty=TRUE,digits=16,null="null",na="null")
cat(jsonlite::toJSON(counts,auto_unbox=TRUE),"\n")
