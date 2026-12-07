# Qualify the unchanged default input/data-loading expressions. The optional
# direct-state extension intentionally changes model construction and native
# calls, so whole-driver AST equality is no longer the appropriate assertion.
# No source expression is evaluated: this touches no data, network or fitter.
# Numeric disabled-model equivalence is checked independently in the Gaussian
# and quantile/native direct-extension fixtures.
baseline <- "b18b445"
root <- normalizePath(getwd())
models <- c("DISC_Optimal_Synth_Ranges_W.r",
            "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r", "OptimalModelSLexAL.r")
is_input_switch <- function(x) is.call(x) && identical(x[[1L]], as.name("if")) &&
  grepl('CALIBRATION_INPUT_SPEC', paste(deparse(x[[2L]]), collapse = ""), fixed = TRUE)
find_default_input_branches <- function(x) {
  if (!is.call(x) && !is.expression(x)) return(list())
  if (is_input_switch(x) && length(x) == 4L) {
    stopifnot(identical(x[[4L]][[1L]], as.name("{")))
    return(list(as.list(x[[4L]])[-1L]))
  }
  unlist(lapply(as.list(x), find_default_input_branches), recursive = FALSE)
}
count_exact_contiguous_blocks <- function(x, expected) {
  if (!is.call(x) && !is.expression(x)) return(0L)
  parts <- as.list(x)
  count <- 0L
  if (is.call(x) && identical(parts[[1L]], as.name("{"))) {
    statements <- parts[-1L]
    if (length(statements) >= length(expected)) for (i in seq_len(length(statements) - length(expected) + 1L)) {
      if (identical(statements[i + seq_along(expected) - 1L], expected)) count <- count + 1L
    }
  }
  count + sum(vapply(parts, count_exact_contiguous_blocks, integer(1), expected = expected))
}
for (file in models) {
  original <- parse(text = system2("git", c("show", paste0(baseline, ":", file)), stdout = TRUE))
  current <- parse(file.path(root, file))
  branches <- find_default_input_branches(current)
  # The single else branch must retain every original input statement, in order,
  # as one exact contiguous section of the archived driver. No wildcard stripping
  # of assignments, source calls, constructor arguments or guards is permitted.
  stopifnot(length(branches) == 1L, length(branches[[1L]]) >= 20L)
  stopifnot(count_exact_contiguous_blocks(original, branches[[1L]]) == 1L)
  cat("PASS exact unchanged default input section:", file,
      sprintf("(%d expressions)\n", length(branches[[1L]])))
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
cat("5 parsed-source input-equivalence checks passed; zero model fits.\n")
