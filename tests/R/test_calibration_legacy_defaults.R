# Compare parsed code after removing only the opt-in input branches. No source
# expression is evaluated and no data, network or model fitter is touched.
baseline <- "b18b445"
root <- normalizePath(getwd())
models <- c("DISC_Optimal_Synth_Ranges_W.r",
            "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r", "OptimalModelSLexAL.r")
is_input_switch <- function(x) is.call(x) && identical(x[[1L]], as.name("if")) &&
  grepl('CALIBRATION_INPUT_SPEC', paste(deparse(x[[2L]]), collapse = ""), fixed = TRUE)
for (file in models) {
  original <- parse(text = system2("git", c("show", paste0(baseline, ":", file)), stdout = TRUE))
  current <- parse(file.path(root, file))
  n_switch <- 0L
  restore <- function(x) {
    if (!is.call(x)) return(x)
    parts <- as.list(x)
    if (identical(parts[[1L]], as.name("{"))) {
      flattened <- list(parts[[1L]])
      for (expr in parts[-1L]) {
        if (is_input_switch(expr)) {
          if (length(expr) == 4L) {
            stopifnot(identical(expr[[4L]][[1L]], as.name("{")))
            flattened <- c(flattened, as.list(expr[[4L]])[-1L]); n_switch <<- n_switch + 1L
          } else stopifnot(length(expr) == 3L) # opt-in prior override: no legacy expression
        } else flattened <- c(flattened, list(expr))
      }
      parts <- flattened
    }
    as.call(lapply(parts, restore))
  }
  restored <- as.expression(lapply(as.list(current), restore))
  stopifnot(n_switch == 1L, identical(restored, original))
  cat("PASS unchanged default input and theory expressions:", file, "\n")
}

family_files <- c("ndlm_main", "ndlm_univar")
remove_gaussian_switch <- function(x) {
  if (!is.call(x)) return(x)
  parts <- as.list(x)
  if (identical(parts[[1L]], as.name("{"))) {
    parts <- parts[c(TRUE, !vapply(parts[-1L], is_input_switch, logical(1)))]
  }
  as.call(lapply(parts, remove_gaussian_switch))
}
for (family in family_files) {
  file <- paste0("R/unified/families/", family, "/01_inputs.R")
  original <- parse(text = system2("git", c("show", paste0(baseline, ":", file)), stdout = TRUE))
  current <- parse(file.path(root, file))
  # A local calibration_spec assignment immediately precedes the opt-in if.
  remove_local_assignment <- function(x) {
    if (!is.call(x)) return(x)
    p <- as.list(x)
    if (identical(p[[1]], as.name("{"))) p <- p[c(TRUE, !vapply(p[-1], function(e)
      is.call(e) && identical(e[[1]], as.name("<-")) && identical(e[[2]], as.name("calibration_spec")), logical(1)))]
    as.call(lapply(p, remove_local_assignment))
  }
  # These switches test the local variable rather than repeating its env key.
  is_input_switch_old <- is_input_switch
  is_input_switch <- function(x) is.call(x) && identical(x[[1]], as.name("if")) &&
    identical(x[[2]], quote(nzchar(calibration_spec)))
  restored <- as.expression(lapply(as.list(current), function(x)
    remove_local_assignment(remove_gaussian_switch(x))))
  is_input_switch <- is_input_switch_old
  stopifnot(identical(restored, original))
  cat("PASS unchanged default Gaussian loader expressions:", family, "\n")
}
cat("5 parsed-source equivalence checks passed; zero model fits.\n")
