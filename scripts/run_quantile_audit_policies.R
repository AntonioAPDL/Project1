#!/usr/bin/env Rscript
# CLI: Rscript --vanilla scripts/run_quantile_audit_policies.R \
#   --root WORKTREE --runtime AUDIT_RUNTIME --output NEW_EXTERNAL_DIRECTORY
# Requires jsonlite, yaml and sha256sum. Only selected function definitions and
# pure configuration AST are evaluated. No top-level driver is sourced, no
# environment variable is set, and no fitted object or native code is loaded.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 6L || !identical(args[c(1L, 3L, 5L)], c("--root", "--runtime", "--output"))) {
  stop("Usage: --root WORKTREE --runtime AUDIT_RUNTIME --output NEW_EXTERNAL_DIRECTORY")
}
root <- normalizePath(args[[2L]], mustWork = TRUE)
runtime <- normalizePath(args[[4L]], mustWork = TRUE)
output <- normalizePath(args[[6L]], mustWork = FALSE)
if (identical(root, output) || startsWith(output, paste0(root, "/"))) stop("Output must be external to the source worktree")
if (file.exists(file.path(output, "policy_contracts.json")) ||
    (dir.exists(output) && length(list.files(output, all.files = TRUE, no.. = TRUE)))) stop("Use a fresh empty output directory")
if (!requireNamespace("jsonlite", quietly = TRUE) || !requireNamespace("yaml", quietly = TRUE)) stop("jsonlite and yaml are required")
if (!nzchar(Sys.which("sha256sum"))) stop("sha256sum is required")
dir.create(output, recursive = TRUE, showWarnings = FALSE)
dir.create(file.path(output, "specimens"), showWarnings = FALSE)
dir.create(file.path(output, "environments"), showWarnings = FALSE)

sha <- function(path) {
  line <- system2(Sys.which("sha256sum"), shQuote(normalizePath(path, mustWork = TRUE)), stdout = TRUE)
  if (length(line) != 1L || !grepl("^[a-f0-9]{64} ", line)) stop("Hash failure: ", path)
  substr(line, 1L, 64L)
}
canonical <- function(x) {
  if (is.list(x)) {
    if (!is.null(names(x))) x <- x[order(names(x))]
    x <- lapply(x, canonical)
  }
  x
}
json <- function(x) as.character(jsonlite::toJSON(canonical(x), auto_unbox = TRUE, null = "null", na = "null", digits = 17))
hash_keys <- character(); hash_values <- character()
signature <- function(x) {
  value <- json(x)
  found <- match(value, hash_keys)
  if (is.na(found)) {
    path <- tempfile("policy_signature_", tmpdir = output)
    writeLines(value, path, useBytes = TRUE)
    hash_keys <<- c(hash_keys, value); hash_values <<- c(hash_values, sha(path))
    found <- length(hash_keys)
    unlink(path)
  }
  hash_values[[found]]
}
write_json <- function(value, path) jsonlite::write_json(value, path, auto_unbox = TRUE, pretty = TRUE, null = "null", na = "null", digits = 17)
text <- function(x) paste(deparse(x, width.cutoff = 500L), collapse = "\n")
assignment <- function(x, name = NULL) is.call(x) && length(x) == 3L &&
  is.symbol(x[[1L]]) && as.character(x[[1L]]) %in% c("<-", "=") && is.symbol(x[[2L]]) &&
  (is.null(name) || as.character(x[[2L]]) %in% name)
walk <- function(x, visit, scope = character()) {
  visit(x, scope)
  if (!(is.call(x) || is.expression(x) || is.pairlist(x))) return(invisible(NULL))
  if (assignment(x) && is.call(x[[3L]]) && identical(x[[3L]][[1L]], as.name("function"))) {
    walk(x[[3L]][[3L]], visit, c(scope, as.character(x[[2L]])))
    return(invisible(NULL))
  }
  for (i in seq_along(x)) {
    if (identical(x[[i]], quote(expr = ))) next
    walk(x[[i]], visit, scope)
  }
  invisible(NULL)
}
find <- function(parsed, predicate, scope = character()) {
  found <- list()
  walk(parsed, function(x, at) if (identical(at, scope) && predicate(x)) found[[length(found) + 1L]] <<- x)
  found
}
one <- function(xs, label) {
  if (length(xs) != 1L) stop(label, ": expected one expression, got ", length(xs))
  xs[[1L]]
}
definition <- function(parsed, name, scope = character()) one(find(parsed, function(x)
  assignment(x, name) && is.call(x[[3L]]) && identical(x[[3L]][[1L]], as.name("function")), scope), name)
stage_path <- file.path(root, "R/unified/stages/stage_fit.R")
stage <- parse(stage_path, keep.source = FALSE)
config_path <- file.path(root, "R/unified/config.R")
config_ast <- parse(config_path, keep.source = FALSE)
helpers <- new.env(parent = baseenv())
helper_ast <- list(definition(config_ast, "unified_get"))
for (name in c("unified_deep_merge_list", "unified_quantile_override_keys", "unified_resolve_gamma_sigma_policy")) {
  helper_ast[[length(helper_ast) + 1L]] <- definition(stage, name)
}
for (expr in helper_ast) eval(expr, helpers)
helpers$qlogis <- stats::qlogis
writeLines(vapply(helper_ast, text, character(1)), file.path(output, "specimens/resolver_functions.R.txt"))

allowed <- c("<-", "=", "if", "{", "(", "!", "&&", "||", "&", "|", "<", ">", "<=", ">=", "==", "!=", "+", "-", "*", "/", "^", "%in%", "[", "[[", "$",
  "c", "list", "character", "as.character", "as.integer", "as.numeric", "isTRUE", "identical", "is.finite", "is.null", "is.na", "length", "nzchar", "tolower", "toupper", "trimws", "suppressWarnings", "log", "qlogis", "min", "max", "stop", "message", "sprintf", "unified_get", "Sys.getenv", "return", "disc_w_normalize_state_refresh_schedule",
  "disc_env_flag", "disc_env_opt_flag", "disc_env_choice", "disc_env_nonneg_int", "disc_env_opt_nonneg_int", "disc_env_pos_num", "disc_env_opt_pos_num", "disc_env_num", "disc_env_prob", "disc_env_opt_prob", "read_env_num", "read_env_int")
pure <- function(expr) {
  bad <- character()
  walk(expr, function(x, scope) if (is.call(x)) {
    if (!is.symbol(x[[1L]]) || !(as.character(x[[1L]]) %in% allowed)) bad <<- c(bad, text(x[[1L]]))
  })
  if (length(bad)) stop("Configuration expression contains unsupported calls: ", paste(unique(bad), collapse = ","))
  expr
}
export_ast <- list(); preamble <- list()
for (route in c("U", "drop", "keep")) {
  worker <- if (route == "U") "run_one_univar_quantile" else "run_one_quantile"
  scope <- c("unified_stage_fit", worker)
  prefix <- if (route == "U") "UNIV_GAMSIG_" else "DISC_GAMSIG_"
  env_assign <- one(find(stage, function(x) assignment(x, "env_overrides") && is.call(x[[3L]]) && identical(x[[3L]][[1L]], as.name("c")) && grepl(prefix, text(x[[3L]]), fixed = TRUE), scope), paste(route, "env_overrides"))
  parts <- as.list(env_assign[[3L]])[-1L]
  nms <- names(parts); if (is.null(nms)) nms <- rep("", length(parts))
  take <- vapply(seq_along(parts), function(i) if (nzchar(nms[[i]])) startsWith(nms[[i]], prefix) else grepl(prefix, text(parts[[i]]), fixed = TRUE), logical(1))
  if (!any(take)) stop("No policy exports selected for ", route)
  export_ast[[route]] <- pure(as.call(c(list(as.name("c")), parts[take])))
  preamble[[route]] <- list()
  if (route != "U") {
    body <- as.list(definition(stage, worker, "unified_stage_fit")[[3L]][[3L]])[-1L]
    names_needed <- c("gamsig_freeze_iters", "gamsig_min_update_iters", "gamsig_min_total_iters", "gamsig_max_iter", "transfer_compare_fast_enabled")
    take_pre <- vapply(body, function(x) assignment(x, names_needed) ||
      (is.call(x) && identical(x[[1L]], as.name("if")) && identical(x[[2L]], as.name("transfer_compare_fast_enabled"))), logical(1))
    preamble[[route]] <- lapply(body[take_pre], pure)
    if (length(preamble[[route]]) != 6L) stop("Unexpected M policy preamble")
  }
  writeLines(c(vapply(preamble[[route]], text, character(1)), text(export_ast[[route]])), file.path(output, "specimens", paste0(route, "_stage_exports.R.txt")))
}

scripts <- c(U = "OptimalModelSLexAL.r", drop = "DISC_Optimal_Synth_Ranges_W.r", keep = "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")
legacy <- lapply(file.path(root, scripts), parse, keep.source = FALSE); names(legacy) <- names(scripts)
consumers <- lapply(legacy, function(ast) {
  found <- character()
  walk(ast, function(x, scope) if (is.character(x)) found <<- c(found, x[grepl("^(UNIV|DISC)_GAMSIG_[A-Z0-9_]+$", x)]))
  sort(unique(found))
})
normalization_contracts <- list()
normalize_legacy <- function(route, exports) {
  if (is.null(normalization_contracts[[route]])) {
    ast <- legacy[[route]]
    reader_ast <- list(); defaults <- list(); selected <- list()
    if (route == "U") {
      for (name in c("read_env_num", "read_env_int")) reader_ast[[length(reader_ast) + 1L]] <- definition(ast, name)
      for (name in c("tol1", "tol2", "max_iter")) defaults[[length(defaults) + 1L]] <- one(find(ast, function(x)
        assignment(x, name) && is.numeric(x[[3L]]) && length(x[[3L]]) == 1L, "objective_deltas"), paste("U default", name))
      selected <- find(ast, function(x) assignment(x, c("tol1", "tol2", "max_iter", "min_total_iters")) && grepl("read_env", text(x), fixed = TRUE), "objective_deltas")
      if (length(selected) != 4L) stop("Expected four U stopping-policy reads")
    } else {
      for (expr in as.list(ast)) if (assignment(expr) && startsWith(as.character(expr[[2L]]), "disc_env_") && is.call(expr[[3L]]) && identical(expr[[3L]][[1L]], as.name("function"))) reader_ast[[length(reader_ast) + 1L]] <- expr
      if (length(reader_ast) != 10L) stop("Unexpected legacy M reader definitions")
      if (route == "keep") reader_ast[[length(reader_ast) + 1L]] <- definition(parse(file.path(root, "R/disc_w/08_gamsig_schedule.R"), keep.source = FALSE), "disc_w_normalize_state_refresh_schedule")
      for (expr in as.list(ast)) {
        if (assignment(expr) && startsWith(as.character(expr[[2L]]), "DISC_GAMSIG_")) selected[[length(selected) + 1L]] <- expr
        else if (is.call(expr) && identical(expr[[1L]], as.name("if"))) {
          targets <- character()
          walk(expr, function(x, scope) if (assignment(x)) targets <<- c(targets, as.character(x[[2L]])))
          if (length(targets) && all(startsWith(targets, "DISC_GAMSIG_"))) selected[[length(selected) + 1L]] <- expr
        }
      }
      if (length(selected) < 40L) stop("Incomplete legacy M policy normalization")
    }
    for (expr in reader_ast) pure(expr[[3L]][[3L]])
    defaults <- lapply(defaults, pure); selected <- lapply(selected, pure)
    normalization_contracts[[route]] <<- list(readers = reader_ast, defaults = defaults, settings = selected)
    writeLines(vapply(c(reader_ast, defaults, selected), text, character(1)), file.path(output, "specimens", paste0(route, "_legacy_settings.R.txt")))
  }
  contract <- normalization_contracts[[route]]
  env <- new.env(parent = baseenv()); env$qlogis <- stats::qlogis
  # Exact legacy readers close over this environment; no process env mutation.
  env$Sys.getenv <- function(x, unset = "", names = NA) {
    values <- vapply(x, function(key) if (key %in% base::names(exports)) exports[[key]] else unset, character(1))
    if (isTRUE(names)) base::names(values) <- x
    values
  }
  for (expr in c(contract$readers, contract$defaults, contract$settings)) eval(expr, env)
  keys <- if (route == "U") c("tol1", "tol2", "max_iter", "min_total_iters") else sort(ls(env, pattern = "^DISC_GAMSIG_"))
  mget(keys, env, inherits = FALSE)
}

rows <- list(); slots <- list()
add <- function(id, ok, detail, metrics = list(), status = NULL) {
  rows[[length(rows) + 1L]] <<- list(id = id, status = if (is.null(status)) if (isTRUE(ok)) "pass" else "fail" else status,
    scope = "actual policy resolution/export/legacy-reader configuration only", detail = detail, metrics = metrics)
}
# Independently specified alias order for the seven authority probabilities.
probs <- c(.05, .20, .35, .50, .65, .80, .95)
aliases <- list(c("q=05", "q5", "0.05", "5"), c("q=20", "q20", "0.20", "0.2", "20"),
  c("q=35", "q35", "0.35", "35"), c("q=50", "q50", "0.50", "0.5", "50"),
  c("q=65", "q65", "0.65", "65"), c("q=80", "q80", "0.80", "0.8", "80"), c("q=95", "q95", "0.95", "95"))
alias_actual <- lapply(probs, helpers$unified_quantile_override_keys)
add("POLICY_ALIAS_ORDER", identical(alias_actual, aliases), "Authority-grid aliases match independently enumerated precedence", list(actual = alias_actual, expected = aliases))
base <- list(a = list(keep = 1, change = 2), b = 3)
patch <- list(a = list(change = 9, added = 4))
expected <- list(a = list(keep = 1, change = 9, added = 4), b = 3)
actual <- helpers$unified_deep_merge_list(base, patch)
add("POLICY_DEEP_MERGE", identical(actual, expected), "Nested patch preserves siblings and changes only requested fields", list(actual = actual, expected = expected))
fixture_policy <- list(max_iter = 100L, convergence = list(elbo_tol = .01, sigma_exp_tol = .02), quantile_overrides = list(
  "q=50" = list(max_iter = 7L, convergence = list(elbo_tol = .003)), q50 = list(max_iter = 8L), "0.50" = list(max_iter = 9L)))
fixture_cfg <- list(fit = list(exdqlm_multivar = list(gamma_sigma = fixture_policy)))
fixture_actual <- helpers$unified_resolve_gamma_sigma_policy(fixture_cfg, "exdqlm_multivar", .5)
fixture_expected <- list(max_iter = 7L, convergence = list(elbo_tol = .003, sigma_exp_tol = .02))
add("POLICY_FIRST_ALIAS_PRECEDENCE", identical(canonical(fixture_actual), canonical(fixture_expected)), "First matching alias wins and its nested patch preserves a sibling", list(actual = fixture_actual, expected = fixture_expected))
fixture_cfg$fit$exdqlm_multivar$gamma_sigma$quantile_overrides[["q=50"]] <- NULL
next_actual <- helpers$unified_resolve_gamma_sigma_policy(fixture_cfg, "exdqlm_multivar", .5)
next_expected <- list(max_iter = 8L, convergence = list(elbo_tol = .01, sigma_exp_tol = .02))
add("POLICY_SECOND_ALIAS_PRECEDENCE", identical(canonical(next_actual), canonical(next_expected)), "Removing the first alias selects the next alias without applying later patches", list(actual = next_actual, expected = next_expected))
export_fixture <- function(policy) {
  ctx <- new.env(parent = helpers); ctx$gamsig_policy <- policy; ctx$q_label <- "50"
  for (expr in preamble$keep) eval(expr, ctx)
  eval(export_ast$keep, ctx)
}
fast_fixture <- list(warmup_freeze_iters = 40L, min_update_iters = 50L, min_total_iters = 60L, max_iter = 100L,
  transfer_compare_fast = list(enabled = TRUE, warmup_freeze_iters = 1L, min_update_iters = 2L, min_total_iters = 3L, max_iter = 4L))
fast_export <- export_fixture(fast_fixture)
fast_keys <- c("DISC_GAMSIG_FREEZE_ITERS", "DISC_GAMSIG_MIN_UPDATE_ITERS", "DISC_GAMSIG_MIN_TOTAL_ITERS", "DISC_GAMSIG_MAX_ITER")
add("POLICY_M_FAST_EXPORT_PRECEDENCE", identical(unname(fast_export[fast_keys]), c("1", "2", "3", "4")), "Actual transfer_compare_fast preamble overrides four base exports", list(actual = as.list(fast_export[fast_keys]), expected = c("1", "2", "3", "4")))
optional_key <- "DISC_GAMSIG_STATE_NORM_RATIO_REF_FLOOR"
optional_export <- export_fixture(list(stabilization = list(state_norm_ratio_ref_floor = 2)))
add("POLICY_OPTIONAL_EXPORT", !(optional_key %in% names(fast_export)) && identical(optional_export[[optional_key]], "2"), "Conditional optional export is absent without a value and preserves a supplied value", list(absent_without_value = !(optional_key %in% names(fast_export)), supplied_value = optional_export[[optional_key]]))

register_path <- file.path(runtime, "inventory/model_register.csv")
models <- read.csv(register_path, stringsAsFactors = FALSE, check.names = FALSE)
if (nrow(models) != 30L) stop("Expected thirty authority model-origin rows")
for (i in seq_len(nrow(models))) {
  model <- models[i, ]; cfg <- yaml::read_yaml(model$config)
  config_sha <- sha(model$config)
  if (!identical(config_sha, model$config_sha256)) stop("Authority configuration changed since inventory: ", model$config)
  if (!identical(as.numeric(unlist(cfg$fit$quantiles)), probs)) stop("Unexpected authority probability grid")
  route <- model$route; key <- if (route == "U") "exdqlm_univar" else "exdqlm_multivar"
  raw <- helpers$unified_get(cfg, c("fit", key, "gamma_sigma"), default = list())
  if (!is.list(raw)) raw <- list()
  for (z in seq_along(probs)) {
    q <- probs[[z]]; slot_id <- sprintf("%s/%s/q%02d", model$model, model$cutoff, round(q * 100))
    tryCatch({
      resolved <- helpers$unified_resolve_gamma_sigma_policy(cfg, key, q)
      reference <- raw; overrides <- reference$quantile_overrides; reference$quantile_overrides <- NULL
      matched <- NULL
      if (is.list(overrides)) for (alias in aliases[[z]]) if (is.list(overrides[[alias]])) {
        matched <- alias; reference <- utils::modifyList(reference, overrides[[alias]], keep.null = FALSE); break
      }
      resolver_equal <- isTRUE(all.equal(canonical(resolved), canonical(reference), check.attributes = TRUE))
      ctx <- new.env(parent = helpers); ctx$cfg <- cfg; ctx$q <- q; ctx$q_label <- sprintf("%02d", round(q * 100))
      ctx$gamsig_policy <- resolved; ctx$univar_gamsig_policy <- resolved
      for (expr in preamble[[route]]) eval(expr, ctx)
      env <- eval(export_ast[[route]], ctx)
      if (!is.character(env) || anyNA(env) || any(!nzchar(names(env))) || anyDuplicated(names(env))) stop("Invalid evaluated export vector")
      normalized <- normalize_legacy(route, env)
      unsupported <- setdiff(names(env), consumers[[route]])
      shadowed <- if (route == "U" && "UNIV_GAMSIG_CONVERGENCE_TOL" %in% names(env) && nzchar(env[["UNIV_GAMSIG_CONVERGENCE_TOL"]])) "UNIV_GAMSIG_ELBO_REL_TOL" else character()
      slot <- list(slot_id = slot_id, model = model$model, cutoff = model$cutoff, probability = q, route = route,
        config_path = model$config, config_sha256 = config_sha, run_id = model$run_id, artifact_run_root = model$artifact_run_root,
        matched_override_key = matched, override_path = if (is.null(matched)) NULL else paste("fit", key, "gamma_sigma.quantile_overrides", matched, sep = "."),
        resolver_reference_equal = resolver_equal, resolved_policy = resolved, resolved_policy_sha256 = signature(resolved),
        stage_export_status = "verified_selected_actual_AST", exported_environment = as.list(env), exported_environment_sha256 = signature(as.list(env)),
        normalized_legacy_settings = normalized, active_signature_sha256 = signature(normalized),
        active_signature_scope = "actual legacy environment-reader settings; iteration/likelihood guard activation is not inferred",
        exported_without_direct_consumer = unsupported, exported_shadowed_by_precedence = shadowed)
      slots[[length(slots) + 1L]] <- slot
      add(paste0("POLICY_SLOT:", slot_id), resolver_equal, "Actual resolver agrees with independently selected alias and utils::modifyList; selected export AST and legacy settings evaluated", list(active_signature_sha256 = slot$active_signature_sha256, exported_keys = length(env), unsupported_keys = unsupported, shadowed_keys = shadowed))
    }, error = function(e) {
      slots[[length(slots) + 1L]] <<- list(slot_id = slot_id, model = model$model, cutoff = model$cutoff, probability = q, route = route,
        config_path = model$config, stage_export_status = "unverified", error = conditionMessage(e))
      add(paste0("POLICY_SLOT:", slot_id), FALSE, "Actual policy/export contract could not be verified", list(error = conditionMessage(e)), "error")
    })
  }
}
if (length(slots) != 210L) stop("Incomplete probability-slot register")
unsupported_register <- lapply(names(scripts), function(route) {
  relevant <- Filter(function(x) identical(x$route, route), slots)
  list(route = route, exported_without_direct_consumer = sort(unique(unlist(lapply(relevant, `[[`, "exported_without_direct_consumer")))),
    shadowed_by_export_precedence = sort(unique(unlist(lapply(relevant, `[[`, "exported_shadowed_by_precedence")))))
})
add("POLICY_UNSUPPORTED_EXPORT_REGISTER", FALSE, "Direct-consumer absence and U stopping-tolerance shadowing are retained separately from requested configuration",
  list(routes = unsupported_register), "unsupported_controls")
environment_index <- list()
for (model_name in unique(models$model)) {
  candidates <- Filter(function(x) identical(x$model, model_name) && identical(x$probability, .5), slots)
  preferred <- Filter(function(x) identical(as.character(x$cutoff), "20221225"), candidates)
  selected <- if (length(preferred) == 1L) preferred[[1L]] else candidates[[length(candidates)]]
  path <- file.path(output, "environments", paste0(model_name, "_q50.json"))
  verified <- identical(selected$stage_export_status, "verified_selected_actual_AST")
  if (verified) write_json(selected$exported_environment, path)
  environment_index[[model_name]] <- list(model = model_name, origin_slot_id = selected$slot_id,
    status = if (verified) "verified_selected_actual_AST" else "unverified_no_environment_written",
    path = if (verified) path else NULL, sha256 = if (verified) sha(path) else NULL,
    active_signature_sha256 = selected$active_signature_sha256, unsupported_keys = selected$exported_without_direct_consumer,
    scope = "Exact stage_fit GAMSIG subset only; seed, structure, paths, likelihood and bounded replay overrides are supplied separately")
}
add("POLICY_MEDIAN_ENVIRONMENTS", length(environment_index) == 6L && all(vapply(environment_index, function(x) identical(x$status, "verified_selected_actual_AST"), logical(1))),
    "Six median environments use the 20221225 authority origin when present", list(environments = environment_index))
write_json(list(schema_version = 1L, slots = slots, median_environments = environment_index), file.path(output, "policy_register.json"))
flat <- lapply(slots, function(x) data.frame(slot_id = x$slot_id, model = x$model, cutoff = x$cutoff, probability = x$probability,
  route = x$route, config_path = x$config_path, status = x$stage_export_status,
  matched_override_key = if (is.null(x$matched_override_key)) "" else x$matched_override_key,
  active_signature_sha256 = if (is.null(x$active_signature_sha256)) "" else x$active_signature_sha256,
  unsupported_exports = paste(x$exported_without_direct_consumer, collapse = ";"),
  shadowed_exports = paste(x$exported_shadowed_by_precedence, collapse = ";"), stringsAsFactors = FALSE))
write.csv(do.call(rbind, flat), file.path(output, "policy_register.csv"), row.names = FALSE)
files <- c("R/unified/config.R", "R/unified/stages/stage_fit.R", "R/disc_w/08_gamsig_schedule.R", unname(scripts), "scripts/run_quantile_audit_policies.R")
write_json(list(schema_version = 1L, audit_type = "actual_quantile_policy_contracts", rows = rows,
  source_manifest = lapply(files, function(p) list(path = p, sha256 = sha(file.path(root, p)))),
  inventory = list(path = register_path, sha256 = sha(register_path), model_rows = nrow(models), probability_slots = length(slots)),
  median_environments = environment_index,
  interpretation = "Configuration resolution/export/normalization evidence only. No full driver, fit, native compilation, publication observations, fitted object, or process-environment mutation."), file.path(output, "policy_contracts.json"))
if (any(vapply(rows, function(x) x$status %in% c("fail", "error"), logical(1)))) quit(status = 1L)
