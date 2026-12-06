#!/usr/bin/env Rscript
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L) stop("Usage: run_model_audit_approximation.R <output.json>")
source("R/model_audit/study.R")
source("R/model_audit/approximation.R")
x <- model_audit_scalar_vb_reference()
stopifnot(isTRUE(x$vb$converged), abs(x$normalization_check - 1) < 1e-8, abs(x$tail_mass_check) < 1e-8,
          all(is.finite(unlist(x$exact))), all(is.finite(unlist(x$vb))))
dir.create(dirname(args[[1]]), recursive = TRUE, showWarnings = FALSE)
jsonlite::write_json(x, args[[1]], pretty = TRUE, auto_unbox = TRUE, digits = 12)
cat("Independent scalar posterior quadrature and production VB updates completed\n")
