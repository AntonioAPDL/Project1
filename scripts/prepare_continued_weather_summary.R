#!/usr/bin/env Rscript
# Explicit continuation lineage, retaining the qualified numerical reader engine.
# No HTTP, historical data, product values, response data, or model fits.

cws_require <- function(ok, reason) if (!isTRUE(ok)) stop(reason, call. = FALSE)
cws_base <- function(repo_root) {
  path <- file.path(repo_root, "scripts/prepare_mean_weather_summary.R")
  cws_require(identical(digest::digest(file = path, algo = "sha256"),
    "60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb"),
    "Qualified original converter bytes changed; adapter review required")
  e <- new.env(parent = baseenv()); sys.source(path, envir = e)
  list(owner = e, identity = e$mws_identity(path))
}
cws_lineage <- function(completion_path, manifest_path, repo_root) {
  base <- cws_base(repo_root); e <- base$owner
  id <- e$mws_identity; check <- e$mws_checked; read <- e$mws_read
  completion_id <- id(completion_path); manifest_id <- id(manifest_path)
  completion <- read(completion_path); manifest <- read(manifest_path)
  cws_require(identical(manifest$kind, "gefs_future_mean_continuation_campaign") &&
    identical(completion$kind, "gefs_future_mean_origin_candidate") &&
    identical(completion$status, "complete") && e$mws_same_identity(completion$manifest, manifest_id),
    "Complete bound continuation producer required")
  e$mws_false(manifest); e$mws_false(completion)
  refs <- c("ancestor_manifest", "ancestor_receipt", "inherited_ledger")
  for (key in refs) check(manifest[[key]])
  ancestor_manifest <- read(manifest$ancestor_manifest$path)
  ancestor_receipt <- read(manifest$ancestor_receipt$path)
  cws_require(identical(ancestor_manifest$kind, "gefs_future_mean_candidate_campaign") &&
    identical(ancestor_receipt$kind, "gefs_future_mean_campaign_receipt") &&
    identical(ancestor_receipt$status, "failed") &&
    e$mws_same_identity(ancestor_receipt$manifest, manifest$ancestor_manifest) &&
    e$mws_same_identity(ancestor_receipt$ledger, manifest$inherited_ledger) &&
    e$mws_same_identity(completion$recovery_ancestor, manifest$ancestor_receipt),
    "Exact closed failed ancestor and inherited ledger required")
  e$mws_false(ancestor_manifest); e$mws_false(ancestor_receipt)
  cws_require(e$mws_same_identity(manifest$catalogue, ancestor_manifest$catalogue) &&
    identical(manifest$tasks, ancestor_manifest$tasks) &&
    all(vapply(c("source_body_bytes", "index_body_bytes", "maximum_total_attempts",
      "maximum_attempts_per_request", "workers"), function(key)
        !is.null(manifest$limits[[key]]) && identical(manifest$limits[[key]], ancestor_manifest$limits[[key]]), TRUE)),
    "Continuation cannot change scientific calendar, catalogue or lifetime limits")
  check(completion$producer_source)
  cws_require(basename(completion$producer_source$path) == "continue_gefs_mean_future.py" &&
    any(vapply(manifest$sources, function(pair) e$mws_same_identity(pair$frozen, completion$producer_source), TRUE)),
    "Unsupported continuation producer or missing frozen source binding")
  for (pair in ancestor_manifest$sources) { check(pair$original); check(pair$frozen) }
  list(base = base, manifest = manifest, completion = completion,
    evidence = list(kind = "gefs_mean_continuation_failed_ancestor_lineage", ancestor_manifest = manifest$ancestor_manifest,
      ancestor_receipt = manifest$ancestor_receipt, inherited_ledger = manifest$inherited_ledger,
      recovery_ancestor = completion$recovery_ancestor, numerical_validator_engine = base$identity,
      ancestor_status = "failed", network_requests = 0L, model_fits_started = 0L))
}

cws_adapter <- function(engine, lineage) {
  # Only these four literal predicates change. All receipt/native/physical,
  # arithmetic, reader and calendar checks remain the original R expressions.
  replacements <- c("scripts/prepare_mean_weather_summary.R" = "scripts/prepare_continued_weather_summary.R",
    "prepare_mean_weather_summary.R" = "prepare_continued_weather_summary.R",
    "gefs_future_mean_candidate_campaign" = "gefs_future_mean_continuation_campaign",
    "collect_gefs_mean_future.py" = "continue_gefs_mean_future.py")
  counts <- setNames(integer(length(replacements)), names(replacements))
  walk <- function(x) {
    if (is.character(x)) for (key in names(replacements)) {
      hit <- !is.na(x) & x == key; counts[[key]] <<- counts[[key]] + sum(hit); x[hit] <- replacements[[key]]
    }
    if (is.call(x) || is.pairlist(x)) for (i in seq_along(x)) x[[i]] <- walk(x[[i]])
    x
  }
  f <- engine$prepare_mean_weather_summary; b <- walk(body(f))
  cws_require(identical(unname(counts), rep(1L, 4L)), "Original validator lineage predicates changed; adapter review required")
  expressions <- as.list(b)
  is_receipt <- vapply(expressions, function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
    identical(x[[2L]], as.name("receipt")), TRUE)
  is_lineage <- vapply(expressions, function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
    identical(x[[2L]], as.name("lineage")), TRUE)
  cws_require(sum(is_receipt) == 1L && sum(is_lineage) == 1L, "Original receipt expressions changed; adapter review required")
  insertion <- quote({ receipt$continuation_lineage <- cws_evidence; receipt$validator_adapter <- cws_adapter_evidence })
  pos <- which(is_receipt); expressions <- append(expressions, list(insertion), after = pos)
  # Preserve all original lineage keys and add both explicitly new identities.
  pos <- which(vapply(expressions, function(x) is.call(x) && identical(x[[1L]], as.name("<-")) &&
    identical(x[[2L]], as.name("lineage")), TRUE))
  expressions[[pos]] <- substitute(lineage <- receipt[c(KEYS, "continuation_lineage", "validator_adapter")],
    list(KEYS = expressions[[pos]][[3L]][[3L]]))
  body(f) <- as.call(expressions)
  local <- new.env(parent = engine)
  local$cws_evidence <- lineage
  local$cws_adapter_evidence <- list(kind = "exact_four_literal_lineage_adapter_v1",
    adapted_function_sha256 = digest::digest(body(f), algo = "sha256", serializeVersion = 2L),
    changed_literal_counts = as.list(counts), numerical_expressions_changed = FALSE)
  environment(f) <- local
  f
}

prepare_continued_weather_summary <- function(completion_path, manifest_path, output_dir, repo_root) {
  chain <- cws_lineage(completion_path, manifest_path, repo_root)
  f <- cws_adapter(chain$base$owner, chain$evidence)
  result <- f(completion_path, manifest_path, output_dir, repo_root)
  # Recheck the immutable ancestor after all native/reader validation.
  for (key in c("ancestor_manifest", "ancestor_receipt", "inherited_ledger", "numerical_validator_engine"))
    chain$base$owner$mws_checked(chain$evidence[[key]])
  result
}
cws_main <- function(args = commandArgs(trailingOnly = TRUE)) {
  cws_require(length(args) == 8L && identical(args[c(1,3,5,7)],
    c("--completion", "--manifest", "--output-dir", "--repo-root")),
    "Usage: --completion FILE --manifest FILE --output-dir NEW --repo-root REPOSITORY")
  x <- prepare_continued_weather_summary(args[2], args[4], args[6], args[8])
  cat(x$status, "; continuation lineage verified; daily rows: 28; native references: 448; fits: 0\n")
  invisible(x)
}
if (sys.nframe() == 0L) cws_main()
