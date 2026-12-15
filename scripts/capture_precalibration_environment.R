#!/usr/bin/env Rscript
# Record the installed numerical environment; no model or network request.
args <- commandArgs(TRUE); stopifnot(length(args) == 1L, !file.exists(args[1L]))
packages <- c("exdqlm", "Rcpp", "RcppArmadillo", "RcppEigen", "GIGrvg", "dlm",
  "Matrix", "mvtnorm", "truncnorm", "statmod", "numDeriv", "digest", "jsonlite")
versions <- list()
for (name in packages) {
  path <- find.package(name, quiet = TRUE)
  if (!length(path)) {versions[[name]] <- list(installed = FALSE); next}
  files <- list.files(path, pattern = "DESCRIPTION$|\\.(so|rdb|rdx)$", recursive = TRUE, full.names = TRUE)
  versions[[name]] <- list(version = as.character(utils::packageVersion(name)),
    path = path, installed_numerical_files = lapply(files, function(file)
      list(path = file, bytes = unname(file.info(file)$size), sha256 = digest::digest(file = file, algo = "sha256"))))
}
jsonlite::write_json(list(kind = "precalibration_installed_environment_v1",
  observed_utc = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC"),
  R = unclass(R.version), package_libraries = .libPaths(), packages = versions,
  session_info = capture.output(utils::sessionInfo()), rng_kind = as.list(RNGkind()),
  compiler = system2(file.path(R.home("bin"), "R"), c("CMD", "config", "CXX17"), stdout = TRUE),
  scope = "Observed during qualification; no packages were installed or changed by this task"),
  args[1L], pretty = TRUE, auto_unbox = TRUE, digits = NA)
