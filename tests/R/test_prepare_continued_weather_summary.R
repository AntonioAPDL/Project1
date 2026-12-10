source(testthat::test_path("..", "..", "scripts/prepare_continued_weather_summary.R"))
# Reuse only fixture definitions; do not rerun the previous converter's tests.
cws_fixture_owner <- new.env(parent = globalenv())
for (x in parse(testthat::test_path("test_prepare_mean_weather_summary.R"))) {
  if (is.call(x) && identical(x[[1L]], quote(testthat::test_that))) next
  eval(x, cws_fixture_owner)
}
sys.source(testthat::test_path("..", "..", "scripts/prepare_mean_weather_summary.R"), envir = cws_fixture_owner)
cws_fixture <- function() {
  x <- cws_fixture_owner$mws_fixture(); e <- cws_fixture_owner
  put <- function(v, name) e$mws_fixture_put(v, file.path(x$root, name))
  ancestor_manifest <- e$mws_read(x$manifest)
  ancestor_manifest$limits <- list(source_body_bytes = 8*1024^3, index_body_bytes = 2*1024^3,
    maximum_total_attempts = 68634L, maximum_attempts_per_request = 2L, workers = 1L)
  ancestor_manifest_id <- put(ancestor_manifest, "ancestor_manifest.json")
  ledger <- file.path(x$root, "closed_failed_ledger.jsonl"); writeLines("closed synthetic ancestor", ledger)
  ledger <- e$mws_identity(ledger)
  ancestor_receipt <- c(list(kind = "gefs_future_mean_campaign_receipt", status = "failed",
    manifest = ancestor_manifest_id, ledger = ledger), e$mws_fixture_cache()$flags)
  ancestor_receipt <- put(ancestor_receipt, "ancestor_receipt.json")
  source <- file.path(x$root, "continue_gefs_mean_future.py"); writeLines("# synthetic continuation producer", source)
  source <- e$mws_identity(source)
  manifest <- ancestor_manifest; manifest$kind <- "gefs_future_mean_continuation_campaign"
  manifest$ancestor_manifest <- ancestor_manifest_id; manifest$ancestor_receipt <- ancestor_receipt
  manifest$inherited_ledger <- ledger; manifest$sources <- list(list(original = source, frozen = source))
  manifest_id <- put(manifest, "continued_manifest.json")
  completion <- e$mws_read(x$completion); completion$manifest <- manifest_id
  completion$producer_source <- source; completion$recovery_ancestor <- ancestor_receipt
  x$manifest <- manifest_id$path; x$completion <- put(completion, "continued_completion.json")$path
  x
}
cws_run <- function(x) prepare_continued_weather_summary(x$completion, x$manifest, x$output, x$repo)
cws_rewrite <- function(x, key, edit) {
  v <- cws_fixture_owner$mws_read(x[[key]]); v <- edit(v)
  cws_fixture_owner$mws_fixture_put(v, x[[key]])
  if (key == "manifest") {
    completion <- cws_fixture_owner$mws_read(x$completion)
    completion$manifest <- cws_fixture_owner$mws_identity(x$manifest)
    cws_fixture_owner$mws_fixture_put(completion, x$completion)
  }
  x
}

testthat::test_that("continuation validates actual failed ancestor and unchanged native numerical engine", {
  x <- cws_fixture(); result <- cws_run(x)
  testthat::expect_identical(result$status, "prepared_unqualified")
  testthat::expect_identical(basename(result$producer_source$path), "continue_gefs_mean_future.py")
  testthat::expect_identical(basename(result$converter$path), "prepare_continued_weather_summary.R")
  testthat::expect_identical(result$continuation_lineage$ancestor_status, "failed")
  testthat::expect_false(result$validator_adapter$numerical_expressions_changed)
  testthat::expect_length(result$validator_adapter$changed_literal_counts, 4L)
  testthat::expect_true(all(unlist(result$validator_adapter$changed_literal_counts) == 1))
  testthat::expect_identical(basename(result$continuation_lineage$numerical_validator_engine$path), "prepare_mean_weather_summary.R")
  summary <- readRDS(file.path(x$output, "weather_summary.rds"))
  testthat::expect_identical(nrow(summary$days), 28L)
  testthat::expect_identical(nrow(summary$provenance$native_fields), 448L)
  testthat::expect_identical(summary$precision$rule_sha256, result$producer_source$sha256)
  lineage <- jsonlite::read_json(result$lineage$path, simplifyVector = FALSE)
  testthat::expect_identical(lineage$continuation_lineage$ancestor_status, "failed")
  testthat::expect_identical(lineage$converter$sha256, result$converter$sha256)
  testthat::expect_false(result$source_adopted); testthat::expect_false(result$fitting_authorized)
  testthat::expect_identical(result$network_requests, 0L)
})

testthat::test_that("unsupported producers and missing recovery ancestry are refused", {
  x <- cws_fixture(); x <- cws_rewrite(x, "completion", function(v) { v$recovery_ancestor <- NULL; v })
  testthat::expect_error(cws_run(x), "closed failed ancestor")
  testthat::expect_false(dir.exists(x$output))
  x <- cws_fixture(); x <- cws_rewrite(x, "completion", function(v) {
    v$producer_source <- cws_fixture_owner$mws_read(v$manifest$path)$ancestor_manifest
    v
  })
  testthat::expect_error(cws_run(x), "Unsupported continuation producer")
  testthat::expect_false(dir.exists(x$output))
})

testthat::test_that("ancestor bytes, inherited ledger and unchanged contract are mandatory", {
  x <- cws_fixture(); m <- cws_fixture_owner$mws_read(x$manifest)
  cat("altered", file = m$inherited_ledger$path, append = TRUE)
  testthat::expect_error(cws_run(x), "identity changed")
  for (field in c("tasks", "limits", "catalogue")) {
    x <- cws_fixture(); x <- cws_rewrite(x, "manifest", function(v) { v[[field]] <- NULL; v })
    testthat::expect_error(cws_run(x), "cannot change")
    testthat::expect_false(dir.exists(x$output))
  }
})

testthat::test_that("adapter fails closed if original supported lineage predicates change", {
  e <- cws_base(normalizePath(testthat::test_path("..", "..")))$owner
  body(e$prepare_mean_weather_summary) <- quote({ NULL })
  testthat::expect_error(cws_adapter(e, list()), "predicates changed")
})

testthat::test_that("continued producer retains all native and arithmetic refusal checks", {
  x <- cws_fixture(); completion <- cws_fixture_owner$mws_read(x$completion)
  raw <- cws_fixture_owner$mws_read(completion$native_provenance$path)
  raw$records[[1L]]$fields[[1L]]$decoded$surface$bottom_m <- 1
  completion$native_provenance <- cws_fixture_owner$mws_fixture_put(raw, file.path(x$root, "wrong_native.json"))
  cws_fixture_owner$mws_fixture_put(completion, x$completion)
  testthat::expect_error(cws_run(x), "Soil depth")
  testthat::expect_false(dir.exists(x$output))
})

testthat::test_that("unrelated numerical engine change refuses even when all four lineage literals remain", {
  repo <- tempfile("changed-validator-repo-"); dir.create(repo); dir.create(file.path(repo, "scripts"))
  source <- normalizePath(testthat::test_path("..", "..", "scripts/prepare_mean_weather_summary.R"))
  changed <- file.path(repo, "scripts/prepare_mean_weather_summary.R")
  file.copy(source, changed)
  text <- readLines(changed, warn = FALSE)
  testthat::expect_true(any(grepl("30\\*mean\\+control", text)))
  text <- sub("30\\*mean\\+control", "29*mean+control", text)
  writeLines(text, changed)
  testthat::expect_error(cws_base(repo), "Qualified original converter bytes changed")
})
