#!/usr/bin/env Rscript
arguments <- commandArgs(trailingOnly = TRUE)
if (length(arguments) == 1L && arguments == "--help") {
  cat("Rscript scripts/plot_calibration_compact.R --record COMPACT_DIRECTORY --output NEW.pdf|NEW.png [--observations EXPLICIT.rds]\n",
      "Optional observations: data.frame(target_date, observed_raw), exactly aligned. No verification discovery.\n", sep = "")
  quit(status = 0L)
}
if (!length(arguments) || length(arguments) %% 2L ||
    anyDuplicated(arguments[seq(1L, length(arguments), 2L)])) stop("Invalid plotting arguments", call. = FALSE)
keys <- arguments[seq(1L, length(arguments), 2L)]
if (!all(c("--record", "--output") %in% keys) ||
    any(!keys %in% c("--record", "--output", "--observations")))
  stop("Require --record and --output; optional --observations", call. = FALSE)
value <- function(key) if (key %in% keys) arguments[match(key, arguments) + 1L] else NULL
script <- normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[1L]), mustWork = TRUE)
repo <- dirname(dirname(script))
source(file.path(repo, "R/calibration/compact_outputs.R"), local = TRUE)
source(file.path(repo, "R/calibration/compact_plots.R"), local = TRUE)
observations <- if (is.null(value("--observations"))) NULL else readRDS(value("--observations"))
result <- cco_plot_forecast(value("--record"), value("--output"), observations)
cat(jsonlite::toJSON(result[c("path", "sha256", "bytes", "format")], auto_unbox = TRUE), "\n", sep = "")
