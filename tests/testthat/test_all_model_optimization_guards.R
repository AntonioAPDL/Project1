source(testthat::test_path("..", "..", "R", "model_audit", "all_model_optimization_guards.R"))

amo_test_fixture <- function(n = 48L) {
  root <- tempfile("amo_scope_"); dir.create(root)
  repo <- file.path(root, "source"); dir.create(repo)
  fixture <- file.path(root, "fixture"); dir.create(fixture)
  start <- as.Date("2010-01-01"); ds <- start + seq_len(n + 12L) - 1L
  t <- seq_len(n) - 1L; f <- seq_len(12L) - 1L; z <- seq_len(n + 12L) - 1L
  flow <- function(t) 1.8 + .13 * sin(t / 6) + .04 * cos(t / 3) + .002 * t
  cov <- function(t) cbind(2 + .25 * sin(t / 5), .4 + .05 * cos(t / 7), .2 * sin(t / 9) + t * .002)
  write <- function(name, x) utils::write.csv(x, file.path(fixture, name), row.names = FALSE, quote = FALSE)
  write("retros.csv", data.frame(Date = ds[seq_len(n)], USGS = flow(t), GloFAS = flow(t) + .08 + .02 * sin(t), NWS3.0 = flow(t) - .04 + .03 * cos(t), check.names = FALSE))
  write("usgs.csv", data.frame(Date = ds[seq_len(n)], discharge_cms = expm1(flow(t))))
  write("glofas.csv", data.frame(target_date = ds[n + seq_len(12L)], member1 = flow(n + f) + .07 + .01 * f, member2 = flow(n + f) - .03 + .005 * f, member3 = flow(n + f) + .02))
  write("nws.csv", data.frame(target_date = ds[n + seq_len(8L)], member1 = flow(n + 0:7) + .04, member2 = flow(n + 0:7) - .06))
  cv <- cov(z)
  features <- data.frame(date = ds, PPT = cv[, 1], SOIL = cv[, 2], PCA = cv[, 3])
  for (j in 1:3) features[[paste0("PPT_lag", j)]] <- cov(z - j)[, 1]
  for (j in 1:3) features[[paste0("SOIL_lag", j)]] <- cov(z - j)[, 2]
  features$PPT_sq <- cv[, 1]^2; features$SOIL_sq <- cv[, 2]^2; features$PPT_x_SOIL <- cv[, 1] * cv[, 2]
  write("features.csv", features)
  for (name in c("ppt.csv", "soil.csv", "pca.csv", "eli.csv", "oni.csv")) {
    dates <- ds
    if (name == "eli.csv") { parts <- as.POSIXlt(ds); parts$year <- parts$year + 170L; dates <- as.Date(parts) }
    col <- if (name %in% c("pca.csv", "eli.csv", "oni.csv")) "time" else "Date"
    j <- switch(name, "ppt.csv" = 1L, "soil.csv" = 2L, 3L)
    x <- data.frame(dates, value = cv[, j]); names(x)[1L] <- col; write(name, x)
  }
  parameters <- c("site_code=11160500", sprintf("start_forecast='%s'", ds[n] + 1L), "percentiles=c(.15,.85)", "KK=12", "k_syy=100", "harmonics=c(1,2,1/6.8333333)", "v_vs=100", "sig.init=1", "gam.init=0", "tol=.0015", "n.IS=64", "n.samp=64", "k_step_ahead=12", "dqlm.ind=FALSE", "fix.sigma=FALSE", "fix.gamma=FALSE")
  writeLines(parameters, file.path(fixture, "parameters.txt"))
  paths <- list.files(fixture, full.names = TRUE); names(paths) <- basename(paths)
  spec <- list(kind = "deterministic_synthetic", seed = 20261206L, history_rows = n, origin = as.character(ds[n]),
    forecast_horizons = c(12L, 8L), members = c(3L, 2L), scale = "log1p_cms", files = as.list(vapply(paths, digest::digest, "", file = TRUE, algo = "sha256")))
  manifest <- file.path(fixture, "fixture_manifest.json")
  jsonlite::write_json(spec, manifest, auto_unbox = TRUE)
  list(root = root, repo = repo, paths = paths, spec = spec, manifest = manifest, n = n, start = start, cutoff = ds[n])
}

amo_test_call <- function(f, model = "N-U-T1", ...) {
  required <- if (startsWith(model, "N-")) c("retros.csv", "nws.csv", "glofas.csv", "features.csv") else names(f$paths)
  args <- list(manifest_path = f$manifest, consumed_paths = f$paths[required], history_rows = f$n,
    history_start = f$start, cutoff_date = f$cutoff, output_dir = file.path(f$root, "new", "output"), model = model, repo_root = f$repo)
  extras <- list(...); args[names(extras)] <- extras
  do.call(amo_guard_inputs, args)
}

amo_test_rehash <- function(f, name) {
  f$spec$files[[name]] <- digest::digest(file = f$paths[[name]], algo = "sha256")
  jsonlite::write_json(f$spec, f$manifest, auto_unbox = TRUE)
  f
}

testthat::test_that("all nine variants admit only exact48/128-row recipe inputs without writes", {
  testthat::expect_length(unique(amo_models()), 9L)
  for (n in c(48L, 128L)) {
    f <- amo_test_fixture(n); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
    before <- list.files(f$root, recursive = TRUE)
    for (model in amo_models()) {
      got <- amo_test_call(f, model)
      testthat::expect_identical(got$status, "pass")
      testthat::expect_identical(got$history_rows, n)
      testthat::expect_false(got$full_data_execution_permitted)
    }
    testthat::expect_identical(list.files(f$root, recursive = TRUE), before)
  }
})

testthat::test_that("scope guards work without attached non-base packages", {
  f <- amo_test_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  isolated <- new.env(parent = baseenv())
  sys.source(testthat::test_path("..", "..", "R", "model_audit", "all_model_optimization_guards.R"), isolated)
  for (model in isolated$amo_models()) {
    required <- if(startsWith(model,"N-")) c("retros.csv","nws.csv","glofas.csv","features.csv") else names(f$paths)
    value <- isolated$amo_guard_inputs(f$manifest,f$paths[required],f$n,f$start,f$cutoff,
      file.path(f$root,"isolated_output"),model,repo_root=f$repo)
    testthat::expect_identical(value$status,"pass")
  }
})

testthat::test_that("every model refuses warm external full-history and nonoffline scopes before launch", {
  f <- amo_test_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  for (model in amo_models()) {
    testthat::expect_error(amo_test_call(f, model, warm_start = TRUE), "AMO_SCOPE")
    testthat::expect_error(amo_test_call(f, model, offline = FALSE), "AMO_SCOPE")
    testthat::expect_error(amo_test_call(f, model, scope = "full_history"), "AMO_SCOPE")
    testthat::expect_error(amo_test_call(f, model, history_rows = 12995L), "AMO_SCOPE")
  }
  testthat::expect_error(amo_test_call(f, model = "unknown"), "Unregistered")
})

testthat::test_that("a self-labelled manifest cannot authorize real altered values or assignments", {
  f <- amo_test_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  x <- utils::read.csv(f$paths[["retros.csv"]], check.names = FALSE); x$USGS[1L] <- 17
  utils::write.csv(x, f$paths[["retros.csv"]], row.names = FALSE)
  f <- amo_test_rehash(f, "retros.csv")
  testthat::expect_error(amo_test_call(f), "deterministic recipe")
  g <- amo_test_fixture(); on.exit(unlink(g$root, recursive = TRUE), add = TRUE)
  cat("\nreadRDS('unrelated_fit.rds')\n", file = g$paths[["parameters.txt"]], append = TRUE)
  g <- amo_test_rehash(g, "parameters.txt")
  testthat::expect_error(amo_test_call(g, "AL-M-T0"), "Parameter assignments")
})

testthat::test_that("actual file paths complete consumption and raw hashes are mandatory", {
  f <- amo_test_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  paths <- f$paths[c("retros.csv", "nws.csv", "glofas.csv", "features.csv")]
  other <- file.path(f$root, "identical_retros.csv"); file.copy(paths[["retros.csv"]], other)
  paths[["retros.csv"]] <- other
  testthat::expect_error(amo_test_call(f, consumed_paths = paths), "Actual consumed path")
  testthat::expect_error(amo_test_call(f, consumed_paths = paths[-1L]), "complete actual")
  cat("\n", file = f$paths[["soil.csv"]], append = TRUE)
  testthat::expect_error(amo_test_call(f), "Fixture bytes changed")
})

testthat::test_that("date counts origin layout and integer declarations are independently checked", {
  f <- amo_test_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  testthat::expect_error(amo_test_call(f, history_rows = 48.5), "integer")
  testthat::expect_error(amo_test_call(f, history_start = f$start + 1L), "inconsistent")
  testthat::expect_error(amo_test_call(f, cutoff_date = f$cutoff - 1L), "origin")
  f$spec$forecast_horizons <- c(12.5, 8)
  jsonlite::write_json(f$spec, f$manifest, auto_unbox = TRUE)
  testthat::expect_error(amo_test_call(f), "Unknown synthetic recipe")
})

testthat::test_that("source fixture article reference existing and symlink outputs are refused", {
  f <- amo_test_fixture(); on.exit(unlink(f$root, recursive = TRUE), add = TRUE)
  article <- file.path(f$root, "article"); dir.create(article)
  reference <- file.path(f$root, "reference"); dir.create(reference)
  dir.create(file.path(f$repo, "config"))
  manifest <- file.path(f$root, "authority.csv")
  utils::write.csv(data.frame(artifact_run_root = file.path(reference, "runs", "case")), manifest, row.names = FALSE)
  jsonlite::write_json(list(article_root = article, publication_manifest = manifest), file.path(f$repo, "config", "he2_current_authority.json"), auto_unbox = TRUE)
  for (root in c(f$repo, dirname(f$manifest), article, reference))
    testthat::expect_error(amo_test_call(f, output_dir = file.path(root, "new", "output")), "protected")
  existing <- file.path(f$root, "existing"); dir.create(existing)
  testthat::expect_error(amo_test_call(f, output_dir = existing), "new path")
  link <- file.path(f$root, "source_link")
  if (file.symlink(f$repo, link)) testthat::expect_error(amo_test_call(f, output_dir = file.path(link, "new", "output")), "protected")
})
