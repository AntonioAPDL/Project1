#!/usr/bin/env Rscript
# Infrastructure only: actual synthetic Gaussian routes; central supervisor owns
# execution, time/RSS limits and the cumulative optimization budget.
argv <- commandArgs(trailingOnly = TRUE)
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1L) stop("Run this adapter with Rscript --vanilla.", call. = FALSE)
bootstrap_root <- dirname(dirname(normalizePath(sub("^--file=", "", script_arg), mustWork = TRUE)))
source(file.path(bootstrap_root, "R", "model_audit", "all_model_gaussian_benchmark.R"))
options(warn = 1)
status <- tryCatch({
  spec <- agb_parse_args(argv)
  agb_run(spec, bootstrap_root)
  0L
}, error = function(e) {
  message("Gaussian benchmark refused/failed: ", conditionMessage(e))
  1L
})
quit(save = "no", status = status)
