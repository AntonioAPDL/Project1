source(testthat::test_path("..", "..", "R", "calibration", "compact_outputs.R"))
source(testthat::test_path("..", "..", "R", "calibration", "compact_plots.R"))

plot_fixture <- function(scored = FALSE) {
  root <- tempfile("compact_plot_fixture_"); dir.create(root)
  source <- file.path(root, "source.txt"); input <- file.path(root, "input.txt")
  writeLines("synthetic source", source); writeLines("synthetic input", input)
  targets <- c("2022-12-31", "2023-01-01", "2023-01-02")
  truth <- data.frame(target_date = targets, observed_raw = c(2, 5, 4))
  truth_path <- file.path(root, "observations.rds"); saveRDS(truth, truth_path)
  meta <- list(run_id = "plot_fixture", origin = "2022-12-30", role = "fixture",
    variant = "exAL-M-T1", decision_time = "2022-12-30T23:10:00Z",
    source_revision = "explicit_synthetic_plot_fixture", effective_config = list(lambda = .97),
    seed = list(value = 111L), status = "complete", iterations = 1L,
    representation_kind = "monte_carlo_marginals", source_refs = list(cco_file_ref(source)),
    input_refs = list(cco_file_ref(input)))
  matrix <- matrix(c(0:6, 2:8, 1:7), 7L, 3L)
  path <- file.path(root, "record")
  cco_export(matrix, targets, meta, path,
    observed_raw = if (scored) truth$observed_raw else NULL,
    verification_refs = if (scored) list(cco_file_ref(truth_path)) else list())
  list(root = root, path = path, matrix = matrix, truth = truth, truth_path = truth_path,
       meta = meta, targets = targets)
}

testthat::test_that("plot data use final raw quantiles and never discover observations", {
  f <- plot_fixture(scored = TRUE); on.exit(unlink(f$root, recursive = TRUE))
  unlink(f$truth_path)
  # A normal scored-reader still requires truth identity, while forecast
  # plotting can proceed without opening that external verification file.
  testthat::expect_error(cco_read(f$path), "Missing referenced file")
  out <- cco_plot_data(f$path)
  testthat::expect_identical(out$observation_source, "none_requested")
  testthat::expect_false("observed_raw" %in% names(out$data))
  testthat::expect_false(out$external_verification_read)
  testthat::expect_identical(out$data$target_date, f$targets)
  testthat::expect_equal(out$data$lower90, c(.3, 2.3, 1.3))
  testthat::expect_equal(out$data$lower60, c(1.2, 3.2, 2.2))
  testthat::expect_equal(out$data$median, c(3, 5, 4))
  explicit <- cco_plot_data(f$path, f$truth)
  testthat::expect_identical(explicit$data$observed_raw, f$truth$observed_raw)
  testthat::expect_identical(explicit$decision_time, f$meta$decision_time)
  testthat::expect_error(cco_plot_data(f$path, f$truth[3:1, ]), "exactly aligned")
  wrong <- f$truth; wrong$observed_raw[1L] <- NA_real_
  testthat::expect_error(cco_plot_data(f$path, wrong), "exactly aligned")
})

testthat::test_that("all nine variants share the same plot format", {
  f <- plot_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  variants <- as.vector(outer(c("N", "AL", "exAL"), c("U-T1", "M-T0", "M-T1"), paste, sep = "-"))
  for (variant in variants) {
    meta <- f$meta; meta$variant <- variant; meta$run_id <- paste0("plot_", variant)
    path <- file.path(f$root, variant)
    cco_export(f$matrix, f$targets, meta, path)
    data <- cco_plot_data(path)
    testthat::expect_identical(data$style, cco_plot_style())
    testthat::expect_identical(names(data$data), c("target_date", "lower90", "lower60", "median", "upper60", "upper90"))
    testthat::expect_true(nchar(cco_plot_label(variant)) > 8L)
  }
})

testthat::test_that("requested PDF is valid and export alone generated no figures", {
  f <- plot_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  testthat::expect_identical(sort(list.files(f$path)), c("forecast.rds", "manifest.json"))
  record_hash <- cco_sha256(file.path(f$path, "forecast.rds"))
  pdf <- file.path(f$root, "forecast.pdf")
  out <- cco_plot_forecast(f$path, pdf, f$truth)
  connection <- file(pdf, "rb"); header <- readChar(connection, 5L, useBytes = TRUE); close(connection)
  testthat::expect_identical(header, "%PDF-")
  testthat::expect_true(out$bytes > 1000)
  testthat::expect_identical(cco_sha256(file.path(f$path, "forecast.rds")), record_hash)
  testthat::expect_error(cco_plot_forecast(f$path, pdf), "fresh figure")
  testthat::expect_error(cco_plot_forecast(f$path, file.path(f$path, "bad.pdf")), "immutable compact")
  testthat::expect_error(cco_plot_forecast(f$path, file.path(f$root, "missing", "bad.pdf")), "parent directory")
  testthat::expect_identical(sort(list.files(f$path)), c("forecast.rds", "manifest.json"))
})

testthat::test_that("requested PNG and explicit CLI need no historical workspace", {
  testthat::skip_if_not(capabilities("png"))
  f <- plot_fixture(); on.exit(unlink(f$root, recursive = TRUE))
  png <- file.path(f$root, "forecast.png")
  result <- cco_plot_forecast(f$path, png)
  connection <- file(png, "rb"); header <- readBin(connection, "raw", 8L); close(connection)
  testthat::expect_identical(header, as.raw(c(137, 80, 78, 71, 13, 10, 26, 10)))
  testthat::expect_identical(result$plot_data$observation_source, "none_requested")
  script <- normalizePath(testthat::test_path("..", "..", "scripts", "plot_calibration_compact.R"))
  cli <- suppressWarnings(system2(file.path(R.home("bin"), "Rscript"),
    c(shQuote(script), "--record", shQuote(f$path), "--output", shQuote(file.path(f$root, "cli.pdf")),
      "--observations", shQuote(f$truth_path)), stdout = TRUE, stderr = TRUE))
  testthat::expect_null(attr(cli, "status"))
  testthat::expect_true(file.exists(file.path(f$root, "cli.pdf")))
})
