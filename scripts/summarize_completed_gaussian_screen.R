#!/usr/bin/env Rscript
# Descriptive readout only: saved Gaussian forecasts, with no outcomes or refits.
# Usage: Rscript --vanilla scripts/summarize_completed_gaussian_screen.R CLOSEOUT OUT
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2L, requireNamespace("jsonlite", quietly = TRUE))
closeout <- normalizePath(args[1], mustWork = TRUE)
out <- args[2]
stopifnot(!dir.exists(out))
ref <- function(path) {
  path <- normalizePath(path, mustWork = TRUE)
  hash <- strsplit(system2("sha256sum", shQuote(path), stdout = TRUE), " +")[[1]][1]
  stopifnot(grepl("^[0-9a-f]{64}$", hash))
  list(path = path, bytes = unname(file.info(path)$size), sha256 = hash)
}
check_ref <- function(x) {
  actual <- ref(x$path)
  stopifnot(actual$path == x$path, actual$bytes == x$bytes,
            actual$sha256 == x$sha256)
}
report_path <- file.path(closeout, "results/report.json")
report <- jsonlite::read_json(report_path, simplifyVector = FALSE)
stopifnot(report$status == "READY_FOR_PROTOCOL_AGREEMENT_UNSCORED",
          report$qualified_cases == 18L, length(report$cases) == 18L,
          !report$verification_outcomes_read, !report$selection_performed)
registry_path <- file.path(closeout, "results/case_registry.csv")
registry <- read.csv(registry_path, stringsAsFactors = FALSE)
stopifnot(nrow(registry) == 18L, !anyDuplicated(registry$case_id),
          all(registry$numerically_qualified), sum(registry$reused) == 1L)
case_rows <- lead_rows <- vector("list", 18L)
inputs <- list(ref(report_path), ref(registry_path))
for (i in seq_len(nrow(registry))) {
  row <- registry[i, ]
  evidence <- report$cases[[match(row$case_id,
                                 vapply(report$cases, `[[`, "", "case_id"))]]
  check_ref(evidence$forecast)
  # The reused case's closeout intentionally references its previous readback
  # instead of duplicating all replay references. Bind that existing replay here.
  replay_ref <- evidence$outputs$replay
  if (is.null(replay_ref)) {
    stopifnot(row$reused)
    replay_ref <- ref(file.path(dirname(dirname(evidence$forecast$path)),
                                "forecast_replay.rds"))
  } else check_ref(replay_ref)
  inputs <- c(inputs, list(evidence$forecast, replay_ref))
  x <- readRDS(evidence$forecast$path)
  replay <- readRDS(replay_ref$path)
  stopifnot(is.null(x$verification), is.null(x$scores), x$scale == "raw_cms",
            x$metadata$origin == row$origin, x$metadata$variant == row$variant,
            identical(dim(x$forecast_matrix), c(2000L, 28L)),
            all(is.finite(x$forecast_matrix)), all(x$forecast_matrix >= 0),
            sum(x$forecast_matrix == 0) == row$clipped_values)
  # Reuse the stored, already checked quantiles; do not redraw forecasts.
  probs <- x$quantile_definition$probabilities
  stopifnot(identical(as.numeric(probs), c(.05, .2, .35, .5, .65, .8, .95)))
  q <- x$final_quantiles_log1p
  qraw <- x$final_quantiles_raw
  zero <- colMeans(x$forecast_matrix == 0)
  theta <- replay$new_theta
  means <- state_sd <- numeric(28L)
  for (h in seq_len(28L)) {
    segment <- if (h <= 8L) 1L else 2L
    index <- if (h <= 8L) h else h - 8L
    loading <- theta$forecast_gauge_loading[[h]]
    means[h] <- sum(loading * theta$sm_ens[[segment]][, index])
    state_sd[h] <- sqrt(as.numeric(crossprod(
      loading, theta$sC_ens[[segment]][, , index] %*% loading)))
  }
  stopifnot(all(is.finite(means)), all(is.finite(state_sd)))
  progress_path <- file.path(dirname(dirname(row$record_dir)), "native_progress.log")
  lines <- grep("[gamsig_progress]", readLines(progress_path, warn = FALSE),
                fixed = TRUE, value = TRUE)
  logs <- lapply(lines, function(line) {
    fields <- strsplit(line, " +")[[1]]
    fields <- fields[grepl("=", fields, fixed = TRUE)]
    setNames(sub("^[^=]+=", "", fields), sub("=.*$", "", fields))
  })
  number <- function(key) suppressWarnings(as.numeric(vapply(logs, `[[`, "", key)))
  stable <- number("crit_elbo") <= 1e-6 & number("max_param_rel_change") <= 2.5e-4
  stable[is.na(stable)] <- FALSE
  earliest <- which(vapply(seq_along(stable), function(j) all(stable[j:length(stable)]), TRUE))[1]
  stopifnot(length(logs) == 50L, number("iter")[50] == 50L, is.finite(earliest))
  inputs <- c(inputs, list(ref(progress_path)))
  lead_rows[[i]] <- data.frame(case_id = row$case_id, origin = row$origin,
    lambda = row$lambda, lead = seq_len(28L), target_date = x$target_dates,
    zero_fraction = zero, state_location_log1p = means,
    state_sd_log1p = state_sd, q05_log1p = q[1, ], median_log1p = q[4, ],
    q95_log1p = q[7, ], width90_log1p = q[7, ] - q[1, ])
  case_rows[[i]] <- data.frame(case_id = row$case_id, origin = row$origin,
    lambda = row$lambda, zero_fraction = mean(zero),
    zero_fraction_leads_1_8 = mean(zero[1:8]),
    zero_fraction_leads_9_28 = mean(zero[9:28]),
    minimum_lead_zero_fraction = min(zero), maximum_lead_zero_fraction = max(zero),
    zero_median_leads = sum(qraw[4, ] == 0),
    negative_state_location_leads = sum(means < 0),
    minimum_state_location_log1p = min(means), maximum_state_location_log1p = max(means),
    mean_width90_log1p = mean(q[7, ] - q[1, ]),
    iterations = row$iterations, wall_minutes = row$wall_seconds / 60,
    maximum_RSS_GiB = row$maximum_RSS_KiB / 1024^2,
    earliest_logged_stable_iteration = number("iter")[earliest],
    logged_covariance_cap_count = sum(number("cov_cap_clipped")),
    logged_covariance_floor_count = sum(number("cov_floor_clipped")),
    logged_covariance_projection_count = sum(number("cov_projected")))
}
cases <- do.call(rbind, case_rows)
leads <- do.call(rbind, lead_rows)
dir.create(out, recursive = TRUE)
write.csv(cases, file.path(out, "case_descriptions.csv"), row.names = FALSE)
write.csv(leads, file.path(out, "lead_descriptions.csv"), row.names = FALSE)
result <- list(kind = "completed_gaussian_screen_descriptions_v1",
  scope = "Unscored saved-output descriptions; state SD excludes observation variance",
  inputs = inputs, script = ref(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))),
  cases = nrow(cases), lead_rows = nrow(leads), new_fits_started = 0L,
  forecast_regenerations = 0L, verification_outcomes_read = FALSE,
  selection_performed = FALSE, posterior_accuracy_assessed = FALSE,
  files = lapply(file.path(out, c("case_descriptions.csv", "lead_descriptions.csv")), ref))
jsonlite::write_json(result, file.path(out, "report.json"), auto_unbox = TRUE,
                     pretty = TRUE, digits = NA)
print(cases[, c("origin", "lambda", "zero_fraction", "zero_median_leads",
                "negative_state_location_leads", "mean_width90_log1p")], row.names = FALSE)
