#!/usr/bin/env Rscript
# Freeze baseline-only comparison membership before candidate execution/changes.
# Reads retained tiny outputs; never fits, profiles, installs, or changes a source.
# --manifest JSON --output NEW
# Manifest: {schema_version:1,cases:[{id,kind,baseline_root,baselineOUT,
#                                  candidate_mode,capture_scope}],metadata:{...}}
amocc_main <- function(args = commandArgs(TRUE)) {
  if (length(args) != 4L) stop("Require --manifest JSON --output NEW")
  names0 <- sub("^--", "", args[c(1L, 3L)])
  if (!setequal(names0, c("manifest", "output")) || anyDuplicated(names0)) stop("Unknown contract CLI fields")
  args <- as.list(setNames(args[c(2L, 4L)], names0))
  self <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  bootstrap <- dirname(dirname(normalizePath(self)))
  source(file.path(bootstrap, "scripts", "check_all_model_optimization_outputs.R"), local = environment())
  guards <- new.env(parent = baseenv())
  sys.source(file.path(bootstrap, "R/model_audit/all_model_optimization_guards.R"), guards)
  manifest_path <- normalizePath(args$manifest, mustWork = TRUE)
  manifest_hash <- amoc_hash(manifest_path)
  manifest <- amoc_read_json(manifest_path)
  if (!identical(as.integer(manifest$schema_version), 1L) ||
      any(!names(manifest) %in% c("schema_version", "cases", "metadata")) ||
      !is.list(manifest$cases) || !length(manifest$cases)) stop("Require a nonempty closed schema1 comparison manifest")
  fields <- c("id", "kind", "baseline_root", "baselineOUT", "candidate_mode", "capture_scope")
  for (case in manifest$cases) if (!is.list(case) || !setequal(names(case), fields) ||
      any(!vapply(case, function(x) is.character(x) && length(x) == 1L && !is.na(x) && nzchar(x), FALSE))) stop("Malformed comparison case")
  case_ids <- vapply(manifest$cases, `[[`, "", "id")
  if (anyDuplicated(case_ids)) stop("Comparison case IDs must be unique")
  protected <- unlist(lapply(manifest$cases, function(x) c(x$baseline_root, x$baselineOUT)), use.names = FALSE)
  out <- guards$amo_guard_output(args$output, bootstrap, protected)$output_dir
  dir.create(out, recursive = TRUE)
  rows <- list(); contracts <- list(); baseline_files <- list()
  track <- function(path) {
    hash <- amoc_hash(path)
    if (!is.null(baseline_files[[path]]) && !identical(hash, baseline_files[[path]])) stop("A baseline input changed during contract generation")
    baseline_files[[path]] <<- hash
  }
  for (case in manifest$cases) {
    tryCatch({
      root <- normalizePath(case$baseline_root, mustWork = TRUE)
      baseline <- normalizePath(case$baselineOUT, mustWork = TRUE)
      provenance <- if (case$kind == "gaussian") {
        receipt <- amoc_read_json(file.path(baseline, "receipt.json"), track)
        valid <- amoc_source_check(root, receipt$source_sha256, track)
        list(valid = valid, scientific_source_sha256 = receipt$source_sha256)
      } else if (case$kind == "quantile") amoc_quantile_provenance(baseline, root, track) else stop("Unknown comparison kind")
      if (!isTRUE(provenance$valid)) stop("Baseline scientific source identity is not valid")
      ids <- amoc_expected_ids(baseline, case$kind, case$candidate_mode, case$capture_scope)
      files <- attr(ids, "baseline_files")
      for (path in names(files)) {
        track(path)
        if (!identical(baseline_files[[path]], files[[path]])) stop("Baseline bytes changed during membership generation")
      }
      # Include source/producer identities in each independently retained case.
      science_paths <- file.path(root, names(provenance$scientific_source_sha256))
      if (case$kind == "quantile") science_paths <- c(science_paths, provenance$supervisor_receipt)
      case_paths <- unique(c(names(files), science_paths))
      attributes(ids) <- NULL
      contracts[[case$id]] <- list(kind = case$kind, baseline_root = root, baselineOUT = baseline,
        candidate_mode = case$candidate_mode, capture_scope = case$capture_scope,
        required_case_ids = as.list(ids), baseline_files = baseline_files[case_paths],
        scientific_source_sha256 = provenance$scientific_source_sha256)
      rows[[length(rows) + 1L]] <- amoc_row(case$id, TRUE,
        "Required comparison membership comes from this immutable baseline and caller-declared scope, before candidate inspection",
        list(required_case_count = length(ids), baseline_file_count = length(case_paths)))
    }, error = function(error) rows[[length(rows) + 1L]] <<- amoc_row(case$id, FALSE, conditionMessage(error)))
  }
  preserved <- identical(amoc_hash(manifest_path), manifest_hash) &&
    all(vapply(names(baseline_files), function(path) identical(amoc_hash(path), baseline_files[[path]]), FALSE))
  contracts_doc <- list(schema_version = 1L, kind = "baseline_only_optimization_comparison_contracts",
    manifest = manifest_path, manifest_sha256 = manifest_hash, contracts = contracts,
    baseline_inputs_unchanged = preserved)
  jsonlite::write_json(contracts_doc, file.path(out, "contracts.json"), pretty = TRUE, auto_unbox = TRUE, null = "null", digits = 17)
  evidence <- list(schema_version = 1L, kind = "baseline_only_comparison_contract_release", rows = rows,
    metadata = list(manifest_sha256 = manifest_hash, required_case_ids = as.list(case_ids),
      baseline_inputs_unchanged = preserved, full_data_execution_permitted = FALSE,
      candidate_artifacts_read = FALSE, generator_sha256 = amoc_hash(self),
      comparator_sha256 = amoc_hash(file.path(bootstrap, "scripts", "check_all_model_optimization_outputs.R"))))
  evidence_path <- file.path(out, "evidence.json")
  jsonlite::write_json(evidence, evidence_path, pretty = TRUE, auto_unbox = TRUE, null = "null", digits = 17)
  required_path <- file.path(out, "required_case_ids.json")
  jsonlite::write_json(as.list(case_ids), required_path, auto_unbox = FALSE)
  if (!preserved || any(!vapply(rows, function(row) identical(row$status, "pass"), FALSE))) quit(save = "no", status = 1L)
  code <- paste("import sys;sys.path.insert(0,sys.argv[1]);",
    "from all_model_optimization_evidence import load_evidence,validate_evidence;",
    "validate_evidence(load_evidence(sys.argv[2]),load_evidence(sys.argv[3]))")
  status <- system2(Sys.which("python3"), vapply(c("-c", code, file.path(bootstrap, "scripts"), evidence_path, required_path), shQuote, ""),
    stdout = file.path(out, "closed_schema_stdout.log"), stderr = file.path(out, "closed_schema_stderr.log"))
  if (!identical(as.integer(status), 0L)) stop("Baseline release closed-schema gate failed")
}

if (sys.nframe() == 0L) amocc_main()
