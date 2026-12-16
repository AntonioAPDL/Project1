#!/usr/bin/env Rscript
args <- commandArgs(TRUE)
stopifnot(length(args)==3L)
repo <- normalizePath(args[1]); runtime <- normalizePath(args[2]); setwd(repo)
source(file.path(repo,"R/calibration/real_diagnostic.R")); qd_load(repo)
source(file.path(repo,"R/calibration/real_diagnostic_report.R"))
qd_build_report(repo,runtime,args[3])
