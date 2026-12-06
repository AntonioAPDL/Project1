#!/usr/bin/env python3
"""Summarize existing model-audit evidence without executing any model or test.

Writes execution_summary.json and execution_summary.md to --output. Missing,
failed, superseded and unfinished evidence remains explicit. Only the latest
recorded attempt per case contributes to aggregate results.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess

REPO = Path(__file__).resolve().parents[1]
MODELS = ("N-U-T1", "N-M-T0", "N-M-T1")
EXPECTED_TEST_CASES = tuple("tests/" + name for name in (
    "test_model_audit_gaussian_core", "test_model_audit_prediction", "test_model_audit_export",
    "test_model_audit_quantile", "test_ndlm_univar_wh_recursions", "test_ndlm_kalman_backend",
    "test_ndlm_fitloop_contract", "test_ndlm_ragged_horizon_builder", "test_ndlm_postcorrection_reaudit",
    "test_ndlm_save_state", "test_ndlm_horizon_contract", "test_post_crps_tables"))
METRICS = ("crps", "coverage95", "width95", "median_mae")
THEORY = (
    "/data/muscat_data/jaguir26/univ-exDQLM---Ensemble/main.tex",
    "/data/muscat_data/jaguir26/exDQLM---Ensemble/main.tex",
    "/data/muscat_data/jaguir26/DQLM-and-BQR---Theory/main.tex",
    "/data/muscat_data/jaguir26/NDLM---Ensemble/docs/derivations/main.tex",
)
CORRECTIONS = (
    ("Univariate seasonal observation loading", "Observe the first coordinate of every harmonic pair in history and forecasts", "N-U-T1", "prediction_findings.md"),
    ("Forecast-member loadings", "Repeat the complete loading per member", "N-M-T0/T1", "core_findings.md"),
    ("Non-diagonal state sampling", "Use the correct Cholesky orientation", "Three Gaussian variants", "prediction_findings.md"),
    ("Gaussian forecast distribution and units", "Preserve integrated Student-t forecasts and explicit log1p units", "Three Gaussian variants", "prediction_findings.md"),
    ("Observation innovations and projection", "Separate random innovations; retain full gauge loading and cross-covariances", "Gaussian reconstruction", "prediction_findings.md"),
    ("Covariance export and one-lead extraction", "Invalidate inconsistent caches and preserve array dimensions", "Gaussian exports", "prediction_findings.md"),
    ("Variance moments and returned factors", "Use the IG mean identity; refresh states under returned variance factors", "N-M-T0/T1", "core_findings.md"),
    ("Objective and historical diagnostics", "Identify the partial objective and correct conditioning labels", "N-M-T0/T1", "core_findings.md"),
    ("Latent moments and entropy", "Exact half-order GIG moments and positive-truncated-normal entropy", "AL/exAL univariate and multivariate T0 routes", "quantile_audit.md"),
    ("Optional future-covariate padding", "Repeat complete final covariate rows when a path needs padding", "Legacy multivariate T1 truncated-path branch", "quantile_audit.md"),
    ("Transformed entropy bookkeeping", "Correct Jacobian sign and returned entropy-field names", "Univariate exAL route", "quantile_audit.md"),
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def load_json(path, warnings, default=None):
    path = Path(path)
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        warnings.append(f"Unreadable or currently incomplete JSON: {path}: {exc}")
        return default


def read_scores(path, warnings):
    if not path.is_file():
        return []
    try:
        with path.open(newline="") as handle:
            records = list(csv.DictReader(handle))
        for row in records:
            for key in (*METRICS, "horizon", "n", "seconds"):
                if key in row:
                    row[key] = finite(row[key])
            if "converged" in row:
                row["converged"] = row["converged"].lower() == "true"
        return records
    except (OSError, ValueError) as exc:
        warnings.append(f"Unreadable scores: {path}: {exc}")
        return []


def git_info(path):
    root = path.parent
    while root != root.parent and not (root / ".git").exists():
        root = root.parent
    if not (root / ".git").exists():
        return {"git_root": None, "head": None, "status": "not_located"}
    result = {"git_root": str(root)}
    for key, args in (("head", ["rev-parse", "HEAD"]), ("status", ["status", "--porcelain"])):
        try:
            proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                                  text=True, timeout=15, check=False)
            result[key] = proc.stdout.strip() if proc.returncode == 0 else None
            if proc.returncode:
                result[key + "_error"] = proc.stderr.strip()
        except (OSError, subprocess.TimeoutExpired) as exc:
            result[key] = None
            result[key + "_error"] = str(exc)
    return result


def relative_residuals(summary):
    consistency = summary.get("state_factor_consistency") or {}
    return {key: finite(value) for key, value in consistency.items()
            if key.endswith("max_relative")}


def attempt_record(raw, index, warnings):
    result = dict(raw)
    result["manifest_index"] = index
    log = Path(raw.get("log", ""))
    result["log_exists"] = log.is_file()
    result["test_counts"] = None
    if log.is_file():
        try:
            text = log.read_text(errors="replace")
            matches = re.findall(r"AUDIT_COUNTS\s+([^\n]+)", text)
            if matches:
                counts = dict(re.findall(r"\b(failed|error|warning|skipped|passed)=(\d+)\b", matches[-1]))
                if counts:
                    result["test_counts"] = {key: int(value) for key, value in counts.items()}
            result["actual_log_sha256"] = sha(log)
            result["log_hash_matches"] = (result["actual_log_sha256"] == raw.get("log_sha256"))
        except OSError as exc:
            warnings.append(f"Cannot read attempt log {log}: {exc}")
    if result.get("peak_resident_kib") is None and raw.get("resources"):
        resource = Path(raw["resources"])
        if resource.is_file():
            match = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", resource.read_text(errors="replace"))
            if match:
                result["peak_resident_kib"] = int(match.group(1))
    return result


def collect_case(root, case, attempt, gate, warnings):
    path = root / case
    summary = load_json(path / "case_summary.json", warnings, {}) or {}
    # Exclude long historical arrays from the compact report; they remain in the source file.
    summary = {key: value for key, value in summary.items() if key != "fit_diagnostics"}
    fingerprint_matches = (attempt.get("implementation_sha256") == gate.get("implementation_sha256")) if gate.get("implementation_sha256") else None
    eligible = attempt.get("status") == "passed" and fingerprint_matches is True and attempt.get("log_hash_matches") is True
    residuals = relative_residuals(summary)
    return {"case": case, "command_status": attempt.get("status"), "summary": summary,
            "scores": read_scores(path / "scores.csv", warnings),
            "evidence_eligible": eligible, "implementation_matches_test_gate": fingerprint_matches,
            "update_relative_residuals": residuals,
            "maximum_update_relative_residual": max((v for v in residuals.values() if v is not None), default=None),
            "command_elapsed_seconds": finite(attempt.get("elapsed_seconds")),
            "peak_resident_kib": attempt.get("peak_resident_kib"),
            "log": attempt.get("log"), "summary_path": str(path / "case_summary.json"),
            "summary_sha256": sha(path / "case_summary.json") if (path / "case_summary.json").is_file() else None,
            "scores_sha256": sha(path / "scores.csv") if (path / "scores.csv").is_file() else None,
            "artifacts_may_predate_latest_attempt": attempt.get("status") != "passed"}


def aggregate(cases):
    groups = {}
    for case in cases:
        if not case["evidence_eligible"]:
            continue
        for score in case["scores"]:
            key = (score.get("model"), score.get("horizon"))
            groups.setdefault(key, []).append((case, score))
    rows = []
    for (model, horizon), records in sorted(groups.items()):
        row = {"model": model, "horizon": horizon, "repetitions": len(records),
               "converged_repetitions": sum(c["summary"].get("converged") is True for c, _ in records)}
        for metric in METRICS:
            values = [s[metric] for _, s in records if finite(s.get(metric)) is not None]
            row[metric] = {"n": len(values), "mean": statistics.mean(values) if values else None,
                           "sd_between_series": statistics.stdev(values) if len(values) > 1 else None}
        times = [c["command_elapsed_seconds"] for c, _ in records if c["command_elapsed_seconds"] is not None]
        rss = [c["peak_resident_kib"] for c, _ in records if c["peak_resident_kib"] is not None]
        row["mean_command_seconds"] = statistics.mean(times) if times else None
        row["maximum_resident_kib"] = max(rss) if rss else None
        row["maximum_update_relative_residual"] = max((c["maximum_update_relative_residual"] for c, _ in records
            if c["maximum_update_relative_residual"] is not None), default=None)
        rows.append(row)
    return rows


def numerical_status(case, threshold):
    summary = case["summary"]
    if case["command_status"] != "passed":
        return case["command_status"] or "unrecorded"
    if not case["evidence_eligible"]:
        return "source_not_verified"
    if not summary:
        return "summary_missing"
    if summary.get("converged") is not True:
        return "not_converged"
    residuals = case["update_relative_residuals"]
    if any(v is None or (threshold is not None and v > threshold) for v in residuals.values()):
        return "update_residual_requires_diagnosis"
    if summary.get("model", "").startswith("N-M") and not residuals:
        return "update_residual_not_recorded"
    return "closed_form_completed" if summary.get("model", "").startswith("N-U") else "numerical_gate_satisfied"




def current_implementation_fingerprint(warnings):
    # Import definitions under a non-main name, with bytecode writes disabled.
    # Only the runner's read-only file-digest function is called.
    import importlib.util
    import sys
    path = REPO / "scripts/run_model_audit.py"
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("model_audit_report_fingerprint", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.implementation_digest()
    except (OSError, ValueError, AttributeError, ImportError) as exc:
        warnings.append(f"Current implementation fingerprint unavailable: {exc}")
        return None
    finally:
        sys.dont_write_bytecode = previous


def git_blob_sha(commit, relative_path):
    if not commit:
        return None
    try:
        proc = subprocess.run(["git", "show", f"{commit}:{relative_path}"], cwd=REPO,
                              capture_output=True, timeout=15, check=False)
        return hashlib.sha256(proc.stdout).hexdigest() if proc.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def recorded_clean_path(source, relative_path):
    status = source.get("working_tree_status")
    if not isinstance(status, str):
        return False
    paths = [line[3:].split(" -> ")[-1].strip('"') for line in status.splitlines() if len(line) > 3]
    return relative_path not in paths


def compare_preliminary(root, preliminary, data, warnings):
    """One declared N-U-T1 code change, never an overall before/after audit claim."""
    old_config = load_json(preliminary / "effective_config.json", warnings, {}) or {}
    old_source = load_json(preliminary / "source_manifest.json", warnings, {}) or {}
    new_source = load_json(root / "source_manifest.json", warnings, {}) or {}
    old_inputs = load_json(preliminary / "inputs/manifest.json", warnings, {}) or {}
    new_inputs = load_json(root / "inputs/manifest.json", warnings, {}) or {}
    old_summary = load_json(preliminary / "real_N-U-T1/case_summary.json", warnings, {}) or {}
    new_summary = load_json(root / "real_N-U-T1/case_summary.json", warnings, {}) or {}
    old_scores = read_scores(preliminary / "real_N-U-T1/scores.csv", warnings)
    new_scores = read_scores(root / "real_N-U-T1/scores.csv", warnings)
    old_manifest = load_json(preliminary / "experiment_manifest.json", warnings, []) or []
    new_manifest = load_json(root / "experiment_manifest.json", warnings, []) or []
    def latest_nu(records):
        matching = [(i, item) for i, item in enumerate(records) if item.get("case") == "real_N-U-T1"]
        return attempt_record(matching[-1][1], matching[-1][0], warnings) if matching else None
    old_attempt, new_attempt = latest_nu(old_manifest), latest_nu(new_manifest)
    old_gate = load_json(preliminary / "deterministic_gate.json", warnings, {}) or {}
    new_gate = data["deterministic_gate"]
    def attempt_valid(attempt, gate):
        return bool(attempt and gate.get("implementation_sha256") and attempt.get("status") == "passed"
                    and attempt.get("log_hash_matches") is True
                    and attempt.get("implementation_sha256") == gate.get("implementation_sha256"))
    input_hashes = old_inputs.get("files") or {}
    actual_input_hashes = {}
    for label, directory, manifest in (("preliminary", preliminary, old_inputs), ("final", root, new_inputs)):
        actual_input_hashes[label] = {name: sha(directory / "inputs" / name)
            if (directory / "inputs" / name).is_file() else None for name in manifest.get("files", {})}
    rel = "R/unified/families/ndlm_univar/03_filter_forecast_fit.R"
    current_path = REPO / rel
    actual_new_sha = sha(current_path) if current_path.is_file() else None
    reconstructed_sha = None
    replacement_counts = {}
    if current_path.is_file():
        content = current_path.read_bytes()
        changes = (
            (b"  # Local level plus the first coordinate of each seasonal rotation.\n", b""),
            (b"  # Omitting coordinates 2/4/6 makes all six harmonic states unobservable.\n", b""),
            (b"F_hist[, c(1L, 2L, 4L, 6L)] <- 1", b"F_hist[, 1] <- 1"),
            (b"F_future[, c(1L, 2L, 4L, 6L)] <- 1", b"F_future[, 1] <- 1"),
        )
        for before, after in changes:
            replacement_counts[before.decode().strip()] = content.count(before)
            content = content.replace(before, after)
        reconstructed_sha = hashlib.sha256(content).hexdigest()
    reconstruction = {"file": rel, "current_sha256": actual_new_sha,
        "final_recorded_sha256": new_source.get("files", {}).get(rel),
        "preliminary_recorded_sha256": old_source.get("files", {}).get(rel),
        "reconstructed_preliminary_sha256": reconstructed_sha, "replacement_counts": replacement_counts}
    reconstruction["verified"] = bool(actual_new_sha and
        actual_new_sha == reconstruction["final_recorded_sha256"] and
        reconstructed_sha == reconstruction["preliminary_recorded_sha256"] and
        replacement_counts and all(n == 1 for n in replacement_counts.values()))
    dependencies = sorted((set(old_source.get("files", {})) | set(new_source.get("files", {}))) &
        {p for p in set(old_source.get("files", {})) | set(new_source.get("files", {}))
         if p.startswith("R/unified/families/ndlm_univar/") and p != rel})
    dependencies += ["R/model_audit/study.R", "scripts/run_model_audit_study.R",
                     "R/environmetrics/02_helpers_core.R", "R/unified/families/shared_input_helpers.R"]
    dependency_checks = []
    for name in dependencies:
        old_hash = old_source.get("files", {}).get(name)
        new_hash = new_source.get("files", {}).get(name)
        current_hash = sha(REPO / name) if (REPO / name).is_file() else None
        record = {"file": name, "preliminary_sha256": old_hash, "final_sha256": new_hash,
                  "current_sha256": current_hash}
        if old_hash is not None and new_hash is not None:
            record.update(method="recorded_file_sha256", verified=old_hash == new_hash == current_hash)
        else:
            # A tracked file absent from both modified-path lists can be recovered
            # from recorded commit objects without inventing an old file hash.
            old_blob = git_blob_sha(old_source.get("commit"), name)
            new_blob = git_blob_sha(new_source.get("commit"), name)
            head_blob = git_blob_sha("HEAD", name)
            record.update(method="recorded_git_commit_and_clean_path_reconstruction",
                preliminary_commit_blob_sha256=old_blob, final_commit_blob_sha256=new_blob,
                current_head_blob_sha256=head_blob,
                preliminary_recorded_path_clean=recorded_clean_path(old_source, name),
                final_recorded_path_clean=recorded_clean_path(new_source, name))
            record["verified"] = bool(current_hash and old_blob == new_blob == head_blob == current_hash
                and record["preliminary_recorded_path_clean"] and record["final_recorded_path_clean"]
                and (old_hash is None or old_hash == current_hash) and (new_hash is None or new_hash == current_hash))
        dependency_checks.append(record)
    identity_fields = ("model", "origin", "horizon", "n", "score_definition", "scale", "predictive_method")
    comparisons = []
    scores_comparable = True
    for horizon in (8, 28):
        before = next((r for r in old_scores if r.get("horizon") == horizon), None)
        after = next((r for r in new_scores if r.get("horizon") == horizon), None)
        same = bool(before and after and all(before.get(k) == after.get(k) for k in identity_fields)
                    and before.get("model") == "N-U-T1" and before.get("scale") == "log1p_cms")
        scores_comparable = scores_comparable and same
        if before and after:
            comparisons.append({"horizon": horizon, "identity_matches": same,
                "preliminary": before, "final": after,
                "final_minus_preliminary": {m: after[m] - before[m] for m in METRICS
                    if finite(after.get(m)) is not None and finite(before.get(m)) is not None}})
    checks = {
        "effective_configurations_identical": bool(old_config and old_config == data["configuration"]),
        "recorded_input_csv_hash_maps_identical": bool(input_hashes and input_hashes == new_inputs.get("files")),
        "actual_input_csv_files_match_recorded_hashes": bool(input_hashes and actual_input_hashes["preliminary"] == input_hashes
            and actual_input_hashes["final"] == new_inputs.get("files")),
        "history_dates_and_row_count_identical": bool(old_summary.get("historical_rows") and
            old_summary.get("historical_rows") == new_summary.get("historical_rows") and
            old_summary.get("date_range") and old_summary.get("date_range") == new_summary.get("date_range")),
        "same_integrated_student_t_prediction": old_summary.get("predictive_method") == new_summary.get("predictive_method") == "integrated_student_t",
        "both_closed_form_fits_completed": old_summary.get("converged") is True and new_summary.get("converged") is True,
        "preliminary_command_log_and_source_verified": attempt_valid(old_attempt, old_gate),
        "final_command_log_and_source_verified": attempt_valid(new_attempt, new_gate),
        "nu_source_diff_is_only_seasonal_loading": reconstruction["verified"],
        "other_recorded_or_reconstructed_dependencies_identical": all(r["verified"] for r in dependency_checks),
        "score_metadata_comparable_at_both_horizons": scores_comparable,
    }
    interruption_path = preliminary / "interruption_decision.json"
    return {"preliminary_root": str(preliminary), "final_root": str(root),
        "eligible_controlled_comparison": all(checks.values()), "identity_checks": checks,
        "nu_source_reconstruction": reconstruction, "dependency_checks": dependency_checks,
        "input_csv_hashes": input_hashes, "actual_input_csv_hashes": actual_input_hashes,
        "history": {"preliminary": {k: old_summary.get(k) for k in ("historical_rows", "date_range", "predictive_method")},
                    "final": {k: new_summary.get(k) for k in ("historical_rows", "date_range", "predictive_method")}},
        "comparisons": comparisons,
        "interruption_decision": load_json(interruption_path, warnings, None),
        "interruption_decision_sha256": sha(interruption_path) if interruption_path.is_file() else None,
        "interpretation": "The preliminary run already includes earlier prediction and covariance corrections. Under the listed identity checks, this compares only restored N-U-T1 seasonal observation loadings at one bounded subset origin; it does not estimate the overall impact on historical publication results or select parameters."}


def collect(root, output, preliminary=None):
    warnings = []
    manifest = load_json(root / "experiment_manifest.json", warnings, []) or []
    attempts = [attempt_record(item, index, warnings) for index, item in enumerate(manifest)]
    latest = {}
    for item in attempts:
        if item.get("case"):
            latest[item["case"]] = item
    gate = load_json(root / "deterministic_gate.json", warnings, {}) or {}
    cfg = load_json(root / "effective_config.json", warnings, {}) or {}
    source = load_json(root / "source_manifest.json", warnings, {}) or {}
    environment_path = root / "installed_environment.json"
    installed_environment = {"path": str(environment_path),
        "sha256": sha(environment_path) if environment_path.is_file() else None,
        "snapshot": load_json(environment_path, warnings, None)}
    synthetic_gate = load_json(root / "synthetic_gate.json", warnings, {}) or {}
    tests = [item for name, item in sorted(latest.items()) if name.startswith("tests/")]
    counts = {name: 0 for name in ("failed", "error", "warning", "skipped", "passed")}
    for item in tests:
        eligible = item.get("status") == "passed" and item.get("implementation_sha256") == gate.get("implementation_sha256") and item.get("log_hash_matches") is True
        item["evidence_eligible"] = eligible
        if eligible and item["test_counts"]:
            for name in counts:
                counts[name] += item["test_counts"].get(name, 0)
    cases = [collect_case(root, name, item, gate, warnings) for name, item in sorted(latest.items())
             if name.startswith(("synthetic/", "sensitivity/", "real_"))]
    threshold = finite(cfg.get("maximum_update_relative_residual"))
    for case in cases:
        case["numerical_status"] = numerical_status(case, threshold)
    baseline = [c for c in cases if c["case"].startswith("synthetic/")]
    sensitivity = [c for c in cases if c["case"].startswith("sensitivity/")]
    real = [c for c in cases if c["case"].startswith("real_")]
    sensitivity_rows = []
    for case in sensitivity:
        for score in case["scores"] if case["evidence_eligible"] else []:
            reference = next((s for c in baseline if c["case"] == "synthetic/rep_1/N-M-T1" and c["evidence_eligible"]
                              for s in c["scores"] if s.get("horizon") == score.get("horizon")), None)
            sensitivity_rows.append({"case": case["case"], "score": score,
                "numerical_status": case["numerical_status"],
                "difference_from_first_baseline_series": {m: score[m] - reference[m]
                    for m in METRICS if reference is not None and finite(score.get(m)) is not None and finite(reference.get(m)) is not None}})
    approximation = load_json(root / "approximation/gaussian_scalar/reference.json", warnings, None)
    approx_attempt = latest.get("approximation/gaussian_scalar")
    approximation_evidence = {"result": approximation, "latest_attempt": approx_attempt,
        "result_sha256": sha(root / "approximation/gaussian_scalar/reference.json") if (root / "approximation/gaussian_scalar/reference.json").is_file() else None,
        "evidence_eligible": bool(approx_attempt and approx_attempt.get("status") == "passed" and approx_attempt.get("log_hash_matches") is True
           and approx_attempt.get("implementation_sha256") == gate.get("implementation_sha256"))}
    if approximation and approximation.get("exact") and approximation.get("vb"):
        exact_var = finite(approximation["exact"].get("theta_variance"))
        vb_var = finite(approximation["vb"].get("theta_variance"))
        approximation_evidence["theta_variance_relative_difference"] = ((vb_var - exact_var) / exact_var
            if exact_var and vb_var is not None else None)
    terminal_attempt = latest.get("terminal_filter")
    terminal = {"latest_attempt": terminal_attempt,
                "evidence_eligible": bool(terminal_attempt and terminal_attempt.get("status") == "passed"
                    and terminal_attempt.get("implementation_sha256") == gate.get("implementation_sha256")
                    and terminal_attempt.get("log_hash_matches") is True),
                "summary_sha256": sha(root / "terminal_filter/terminal_summary.json") if (root / "terminal_filter/terminal_summary.json").is_file() else None,
                "summary": load_json(root / "terminal_filter/terminal_summary.json", warnings, None)}
    terminal["historical_filter_completed"] = bool(terminal["evidence_eligible"] and
        (terminal.get("summary") or {}).get("status") == "historical_filter_completed")
    if terminal_attempt:
        terminal["implementation_matches_test_gate"] = terminal_attempt.get("implementation_sha256") == gate.get("implementation_sha256")
    article = load_json(root / "article_preservation.json", warnings, {}) or {}
    article_current = {}
    article_root = Path(cfg["source_article"]) if cfg.get("source_article") else None
    if article_root:
        for name in (source.get("article") or article.get("files") or {}):
            path = article_root / name
            article_current[name] = sha(path) if path.is_file() else None
    article_verified = bool(article.get("unchanged") is True and article.get("files")
        and article_current == article["files"] and (not source.get("article") or source["article"] == article["files"]))
    theory = []
    for text in THEORY:
        path = Path(text)
        record = {"path": text, "exists": path.is_file(), "sha256": sha(path) if path.is_file() else None}
        record.update(git_info(path))
        theory.append(record)
    logged = {Path(a["log"]).resolve() for a in attempts if a.get("log")}
    unrecorded_logs = [str(p) for p in sorted(root.rglob("command*.log")) if p.resolve() not in logged]
    failed = [a for a in attempts if a.get("status") != "passed"]
    for item in failed:
        item["superseded"] = latest.get(item.get("case")) is not item
        item["latest_case_status"] = latest.get(item.get("case"), {}).get("status")
    source_config_paths = sorted({str((Path(arg) if Path(arg).is_absolute() else Path(a.get("cwd", str(REPO))) / arg).resolve())
        for a in attempts for arg in a.get("command", []) if arg.endswith(".json") and "config" in arg})
    config_fingerprints = {p: sha(p) if Path(p).is_file() else None for p in source_config_paths}
    current_config_matches = bool(config_fingerprints and gate.get("config_sha256") and
        all(value == gate["config_sha256"] and load_json(path, warnings) == cfg
            for path, value in config_fingerprints.items()))
    current_implementation = current_implementation_fingerprint(warnings)
    current_implementation_matches = bool(current_implementation and gate.get("implementation_sha256") and
                                           current_implementation == gate["implementation_sha256"])
    expected = 3 * int(cfg.get("simulation_repetitions", 0))
    numerical_issues = [c["case"] for c in cases if c["numerical_status"] not in ("closed_form_completed", "numerical_gate_satisfied")]
    completed_baseline = sum(c["evidence_eligible"] and bool(c["scores"]) for c in baseline)
    real_complete = len(real) == len(MODELS) and all(c["numerical_status"] in ("closed_form_completed", "numerical_gate_satisfied") for c in real)
    planned = [f"synthetic/rep_{rep}/{model}" for rep in range(1, int(cfg.get("simulation_repetitions", 0)) + 1) for model in MODELS]
    planned += list(EXPECTED_TEST_CASES)
    planned += ["sensitivity/discount_alternative", "sensitivity/history_length_prior",
                *("real_" + model for model in MODELS), "terminal_filter", "approximation/gaussian_scalar", "theory/compile"]
    missing_cases = [name for name in planned if name not in latest]
    eligible_test_cases = {t["case"] for t in tests if t["evidence_eligible"] and t["test_counts"] is not None}
    complete_test_evidence = all(name in eligible_test_cases for name in EXPECTED_TEST_CASES) and not any(
        counts[name] for name in ("failed", "error", "warning", "skipped"))
    matching_stage_fingerprints = bool(gate.get("config_sha256") and gate.get("implementation_sha256") and
        synthetic_gate.get("config_sha256") == gate.get("config_sha256") and
        synthetic_gate.get("implementation_sha256") == gate.get("implementation_sha256"))
    approximation_converged = bool(approximation_evidence["evidence_eligible"] and
                                  (approximation or {}).get("vb", {}).get("converged") is True)
    refit_ready = bool(gate.get("status") == "passed" and complete_test_evidence and
        current_implementation_matches and current_config_matches and
        synthetic_gate.get("status") == "passed_exploratory" and matching_stage_fingerprints and
        expected > 0 and completed_baseline == expected and real_complete and not numerical_issues and
        terminal["historical_filter_completed"] and approximation_converged and
        not missing_cases and not unrecorded_logs and article_verified)
    readiness_requirements = {
        "deterministic_gate_passed": gate.get("status") == "passed",
        "current_numerical_implementation_matches_test_gate": current_implementation_matches,
        "current_configuration_matches_test_gate": current_config_matches,
        "all_expected_test_files_have_matching_counts": complete_test_evidence,
        "synthetic_gate_passed_exploratory": synthetic_gate.get("status") == "passed_exploratory",
        "matching_stage_config_and_implementation": matching_stage_fingerprints,
        "all_planned_baseline_cases_completed": expected > 0 and completed_baseline == expected,
        "real_cases_numerically_complete": real_complete,
        "no_unresolved_numerical_cases": not numerical_issues,
        "eligible_terminal_filter_completed": terminal["historical_filter_completed"],
        "eligible_scalar_approximation_converged": approximation_converged,
        "no_missing_planned_cases": not missing_cases,
        "no_unrecorded_command_logs": not unrecorded_logs,
        "article_verified_unchanged": article_verified,
    }
    report = {
        "schema_version": 1, "input_root": str(root), "report_output": str(output),
        "report_generator": {"path": str(Path(__file__).resolve()), "sha256": sha(Path(__file__))},
        "scope": "Current-source bounded audit; publication results are unchanged and no historical score impact is inferred",
        "configuration": cfg, "configuration_fingerprints": config_fingerprints,
        "deterministic_gate": gate, "synthetic_gate": synthetic_gate,
        "installed_environment": installed_environment,
        "source_provenance": {"git_commit": source.get("commit"), "working_tree_status": source.get("working_tree_status"),
                              "files": source.get("files", {}), "external_theory": theory,
                              "current_implementation_sha256": current_implementation,
                              "current_implementation_matches_test_gate": current_implementation_matches,
                              "current_configuration_matches_test_gate": current_config_matches},
        "protections": {"article_verified_unchanged_now": article_verified,
            "recorded_article_preservation": article, "source_manifest_article": source.get("article"),
            "current_article_sha256": article_current,
            "runtime_outside_article": bool(article_root and root != article_root and article_root not in root.parents),
            "report_outside_article": bool(article_root and output != article_root and article_root not in output.parents),
            "interpretation": "Hashes establish the listed files only; no unrecorded action is inferred"},
        "execution": {"recorded_attempts": len(attempts), "distinct_cases": len(latest),
            "latest_status_counts": {status: sum(a.get("status") == status for a in latest.values())
                                     for status in sorted({str(a.get("status")) for a in latest.values()})},
            "failed_or_incomplete_attempts": failed, "unrecorded_command_logs": unrecorded_logs,
            "latest_cases": list(latest.values()), "missing_planned_cases": missing_cases,
            "total_recorded_command_seconds": sum(finite(a.get("elapsed_seconds")) or 0 for a in attempts),
            "maximum_recorded_resident_kib": max((a["peak_resident_kib"] for a in attempts if a.get("peak_resident_kib") is not None), default=None)},
        "tests": {"latest_cases": tests, "counts_on_tested_implementation": counts,
            "expected_cases": list(EXPECTED_TEST_CASES),
            "missing_matching_counted_cases": [name for name in EXPECTED_TEST_CASES if name not in eligible_test_cases],
            "cases_with_counts": sum(t["evidence_eligible"] and t["test_counts"] is not None for t in tests),
            "interpretation": "Latest matching attempts only; assertions are not independent simulation repetitions"},
        "synthetic": {"expected_baseline_cases": expected, "completed_current_baseline_cases": completed_baseline,
            "baseline_cases": baseline, "baseline_aggregates": aggregate(baseline),
            "interpretation": "Five planned paired series are exploratory; no precise calibration or universal performance guarantee"},
        "sensitivity": {"cases": sensitivity, "comparisons": sensitivity_rows,
            "interpretation": "Separate one-factor experiments on baseline series one, excluded from baseline averages; no parameter winner selected"},
        "real": {"cases": real, "numerically_complete": real_complete,
                 "subset_manifest": load_json(root / "subset_manifest.json", warnings, None)},
        "terminal": terminal, "approximation": approximation_evidence,
        "documented_corrections": [{"finding": a, "correction": b, "scope": c, "document": d} for a, b, c, d in CORRECTIONS],
        "decision": {"ready_to_specify_expensive_refits": refit_ready,
            "readiness_requirements": readiness_requirements,
            "unresolved_numerical_cases": numerical_issues,
            "publication_refits_executed": False,
            "required_actions": [
                "Refit N-U-T1 after restoring the historical and forecast seasonal observation loadings; the old posterior contains no seasonal learning and cannot be repaired by rescoring.",
                "Rerun affected multivariate Gaussian fits before replacing results because forecast-member likelihood loadings changed.",
                "Regenerate affected Gaussian predictive distributions and rescore; reuse retained sufficient posterior information only where mathematically adequate, otherwise refit.",
                "Run targeted univariate and multivariate-T0 AL/exAL fit comparisons after latent-moment/objective corrections, then replace affected production fits.",
                "For legacy AL/exAL-M-T1, check whether future-covariate padding was used; its correction requires replacement fits only for affected inputs. Its already-canonical latent formulas alone do not justify replacement.",
                "Resolve any failed/incomplete numerical cases before launching the publication replacement campaign."]},
        "read_warnings": warnings,
    }
    report["preliminary_seasonal_comparison"] = compare_preliminary(root, preliminary, report, warnings) if preliminary else None
    return report


def fmt(value, digits=5):
    if value is None:
        return "not recorded"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        return f"{value:.{digits}g}"
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(headings, rows):
    if not rows:
        return "No matching completed evidence recorded.\n"
    return "| " + " | ".join(headings) + " |\n| " + " | ".join("---" for _ in headings) + " |\n" + "\n".join("| " + " | ".join(fmt(v) for v in row) + " |" for row in rows) + "\n"


def render(data):
    cfg = data["configuration"]; tests = data["tests"]; execution = data["execution"]
    counts = tests["counts_on_tested_implementation"]
    sections = ["# Model audit: execution evidence\n",
        f"Source: `{data['input_root']}`. This report reads existing artifacts only; it does not execute fits or tests. "
        "Publication files and reported results are preserved. Missing results remain missing, and a successful process is distinguished from a converged fit.\n",
        f"Latest recorded test evidence on the tested implementation: **{counts['passed']} passing assertions**, "
        f"{counts['failed']} failed, {counts['error']} errors, {counts['warning']} warnings and {counts['skipped']} skips, "
        f"from {tests['cases_with_counts']} files with recorded counts. "
        f"Deterministic gate: **{data['deterministic_gate'].get('status', 'not recorded')}**.\n",
        f"{execution['recorded_attempts']} attempts cover {execution['distinct_cases']} distinct cases. "
        f"{len(execution['failed_or_incomplete_attempts'])} failed/incomplete attempts are retained, including superseded attempts. "
        f"{len(execution['unrecorded_command_logs'])} command logs lack a completed manifest entry. "
        f"Total recorded wall time across attempts: {fmt(execution['total_recorded_command_seconds'])} seconds; "
        f"maximum recorded resident memory: {fmt((execution['maximum_recorded_resident_kib'] / 1024) if execution['maximum_recorded_resident_kib'] is not None else None)} MiB.\n",
        "## Corrections established by local references\n",
        table(["Finding", "Correction", "Affected route"], [(a["finding"], f"[{a['correction']}]({a['document']})", a["scope"]) for a in data["documented_corrections"]]),
        "The [mathematical map](theory_and_code_map.md), [Gaussian derivation](gaussian_theory.tex), "
        "[core findings](core_findings.md), [prediction findings](prediction_findings.md) and "
        "[quantile findings](quantile_audit.md) state the tested identities and their limitations.\n",
        "## Approximation comparison\n"]
    approx = data["approximation"]; result = approx["result"]
    if result:
        sections.append(f"Current tested-source evidence eligible: **{fmt(approx['evidence_eligible'])}**. "
                        f"Reference: `{result.get('reference')}`. {result.get('interpretation', '')}.\n")
        sections.append(table(["Quantity", "Integrated posterior", "VB", "VB minus reference"], [
            (key, result.get("exact", {}).get(key), result.get("vb", {}).get(key),
             (result.get("vb", {}).get(key) - result.get("exact", {}).get(key))
             if finite(result.get("vb", {}).get(key)) is not None and finite(result.get("exact", {}).get(key)) is not None else None)
            for key in ("theta_mean", "theta_variance", "observation_variance")]))
        sections.append(table(["Predictive quantile", "Integrated posterior", "VB"], list(zip(
            ("0.025", "0.5", "0.975"), result.get("exact", {}).get("predictive_quantiles", []), result.get("vb", {}).get("predictive_quantiles", [])))))
        sections.append(f"VB convergence: {fmt(result.get('vb', {}).get('converged'))}; update residual: "
            f"{fmt(result.get('vb', {}).get('update_relative_residual'))}; state-variance relative difference: "
            f"{fmt(approx.get('theta_variance_relative_difference'))}. Normalization ratio: {fmt(result.get('normalization_check'))}.\n")
    else:
        sections.append("No approximation result is recorded yet.\n")
    sections += ["## Controlled synthetic experiments\n",
        f"{data['synthetic']['completed_current_baseline_cases']} of {data['synthetic']['expected_baseline_cases']} planned baseline cases "
        f"have matching completed evidence. Planned repetitions: {cfg.get('simulation_repetitions', 'not recorded')}; "
        f"history length: {cfg.get('simulation_length', 'not recorded')}. Discounts are controlled settings, not guarantees.\n",
        "The table averages paired series equally; SD is between simulated series. Sensitivity cases are excluded. "
        "N-U-T1 uses conjugate filtering; its completion flag is distinct from a VB stopping result. "
        "Five series cannot establish precise coverage, universal predictive adequacy or superiority.\n"]
    rows = []
    for row in data["synthetic"]["baseline_aggregates"]:
        metric = row["crps"]
        rows.append((row["model"], row["horizon"], row["repetitions"], row["converged_repetitions"],
                     f"{fmt(metric['mean'])} ({fmt(metric['sd_between_series'])})", row["coverage95"]["mean"],
                     row["width95"]["mean"], row["median_mae"]["mean"], row["maximum_update_relative_residual"]))
    sections.append(table(["Model", "Days", "Series", "Converged", "CRPS mean (SD)", "95% coverage", "95% width", "Median MAE", "Max update residual"], rows))
    sections.append("## Separate sensitivity experiments\n")
    sections.append(table(["Case", "Days", "CRPS", "CRPS change from series one", "Coverage", "Numerical status"], [
        (r["case"], r["score"].get("horizon"), r["score"].get("crps"), r["difference_from_first_baseline_series"].get("crps"),
         r["score"].get("coverage95"), r["numerical_status"]) for r in data["sensitivity"]["comparisons"]]))
    sections.append("These predeclared experiments use the same first synthetic series and do not select a best setting.\n")
    sections.append("## Bounded real-data diagnosis and terminal reference\n")
    sections.append(f"Authorized observations: {cfg.get('observation_start', 'not recorded')} through {cfg.get('observation_end', 'not recorded')}. "
                    f"Scored origin: {cfg.get('scored_origin', 'not recorded')}; terminal reference: {cfg.get('terminal_origin', 'not recorded')}. "
                    "Fitting is cold-started; lag construction remains inside this boundary. Scores use empirical predictive-distribution CRPS on log1p discharge.\n")
    sections.append(table(["Model", "Days", "Status", "Iterations", "CRPS", "Coverage", "Width", "Median MAE"], [
        (c["summary"].get("model", c["case"]), s.get("horizon"), c["numerical_status"], c["summary"].get("iterations"),
         s.get("crps"), s.get("coverage95"), s.get("width95"), s.get("median_mae"))
        for c in data["real"]["cases"] for s in c["scores"] if c["evidence_eligible"]]))
    sections.append(table(["Input origin", "Effective start", "End", "Rows", "Verification end", "Cold start"], [
        (s.get("origin"), s.get("fit_start"), s.get("fit_end"), s.get("fit_rows"), s.get("verification_end"), s.get("cold_start"))
        for s in data["real"]["subset_manifest"] or []]))
    terminal = data["terminal"]
    terminal_status = "completed on tested implementation" if terminal["historical_filter_completed"] else "completion not established on tested implementation"
    sections.append(f"Terminal reference: **{terminal_status}**. Recorded command status: "
                    f"{(terminal.get('latest_attempt') or {}).get('status', 'not recorded')}; eligible matching command/log: "
                    f"{fmt(terminal['evidence_eligible'])}. "
                    f"Raw retained terminal summary: `{json.dumps(terminal.get('summary'), sort_keys=True)}`.\n")
    controlled = data.get("preliminary_seasonal_comparison")
    if controlled:
        sections.append("## Controlled univariate seasonal-loading comparison\n")
        sections.append(f"Identity checks establish an eligible comparison: **{fmt(controlled['eligible_controlled_comparison'])}**. "
                        f"Preliminary source: `{controlled['preliminary_root']}`. {controlled['interpretation']}\n")
        sections.append(table(["Days", "CRPS before", "CRPS after", "CRPS change", "Width before", "Width after", "Median MAE before", "Median MAE after"], [
            (r["horizon"], r["preliminary"].get("crps"), r["final"].get("crps"), r["final_minus_preliminary"].get("crps"),
             r["preliminary"].get("width95"), r["final"].get("width95"), r["preliminary"].get("median_mae"), r["final"].get("median_mae"))
            for r in controlled["comparisons"]]))
        changes = [r["final_minus_preliminary"].get("crps") for r in controlled["comparisons"]]
        if controlled["eligible_controlled_comparison"] and changes and all(v is not None and v > 0 for v in changes):
            sections.append("At this origin, restored seasonal loading has slightly higher empirical CRPS at both horizons. "
                            "This correction restores the stated model; this single forecast does not establish a performance improvement.\n")
        elif not controlled["eligible_controlled_comparison"]:
            sections.append("Controlled interpretation is not established; raw score differences are retained for inspection only.\n")
        sections.append(table(["Identity check", "Established"], list(controlled["identity_checks"].items())))
        sections.append(f"Reconstructed preliminary NU source SHA256: `{controlled['nu_source_reconstruction']['reconstructed_preliminary_sha256']}`. "
                        f"Preliminary interruption-decision SHA256: `{controlled['interruption_decision_sha256']}`. "
                        "Exact dependency hashes and the interruption decision are retained in the JSON report.\n")
    sections.append("## Numerical status and computational cost\n")
    sections.append(table(["Case", "Command", "Numerical status", "Iterations", "Max residual", "Wall seconds", "Peak MiB"], [
        (c["case"], c["command_status"], c["numerical_status"], c["summary"].get("iterations"),
         c["maximum_update_relative_residual"], c["command_elapsed_seconds"],
         c["peak_resident_kib"] / 1024 if c["peak_resident_kib"] is not None else None)
        for c in [*data["synthetic"]["baseline_cases"], *data["sensitivity"]["cases"], *data["real"]["cases"]]]))
    sections.append("RSS is process maximum resident memory when recorded; wall time includes startup/compilation. "
                    "The recorded multivariate objective is a partial proxy, not a complete ELBO.\n")
    sections.append("## Failed, incomplete and superseded attempts\n")
    sections.append(table(["Case", "Recorded status", "Superseded", "Latest case status", "Log"], [
        (a.get("case"), a.get("status"), a["superseded"], a["latest_case_status"], f"[log]({a.get('log', '')})")
        for a in execution["failed_or_incomplete_attempts"]]) if execution["failed_or_incomplete_attempts"] else
        "No failed, incomplete or superseded attempts are recorded in this final output directory. "
        "The preserved preliminary runs and their interruption decisions are described in the [audit overview](README.md).\n")
    if execution["missing_planned_cases"]:
        sections.append("Planned cases without a recorded completed attempt: " + ", ".join(f"`{p}`" for p in execution["missing_planned_cases"]) + ".\n")
    if execution["unrecorded_command_logs"]:
        sections.append("Logs without a completed manifest entry may represent running or interrupted commands; neither interpretation is assumed:\n\n" +
                        "\n".join(f"- `{p}`" for p in execution["unrecorded_command_logs"]) + "\n")
    sections.append("## Provenance and protections\n")
    sections.append(f"Source commit: `{data['source_provenance'].get('git_commit')}`. "
        f"Tested implementation SHA256: `{data['deterministic_gate'].get('implementation_sha256')}`. "
        f"Tested configuration SHA256: `{data['deterministic_gate'].get('config_sha256')}`. "
        f"Current numerical implementation SHA256: `{data['source_provenance'].get('current_implementation_sha256')}`. "
        "Historical evidence remains attached to its recorded fingerprint if current code changes; current readiness then becomes false. "
        "Exact source-file, configuration, input, command and log fingerprints are retained in the JSON report and runtime manifests.\n")
    sections.append(table(["Protection", "Established"], [(k, data["protections"][k]) for k in
        ("article_verified_unchanged_now", "runtime_outside_article", "report_outside_article")]))
    sections.append(table(["Article file", "Current SHA256"], sorted(data["protections"]["current_article_sha256"].items())))
    sections.append(table(["External theory source", "Present", "SHA256", "Git HEAD", "Working tree"], [
        (f"[source]({r['path']})", r["exists"], r["sha256"], r.get("head"), r.get("status")) for r in data["source_provenance"]["external_theory"]]))
    installed = data["installed_environment"]
    snapshot = installed.get("snapshot")
    sections.append("## Installed R package snapshot\n")
    if snapshot:
        sections.append(f"Capture: {snapshot.get('captured_utc', 'not recorded')}; label: `{snapshot.get('capture_label')}`. "
                        f"R: {snapshot.get('R_version')}; platform: `{snapshot.get('R_platform')}`. "
                        f"Snapshot SHA256: `{installed['sha256']}`.\n")
        sections.append(table(["Package", "Present", "Version", "Resolved path"], [
            (p.get("package"), p.get("present"), p.get("version"), p.get("path")) for p in snapshot.get("packages", [])]))
        sections.append("DESCRIPTION and available package R database file hashes and UTC modification times are retained in the metadata JSON. "
                        "This snapshot was captured after tests. Per-case `loaded_environment.json` files separately identify namespaces loaded in those Gaussian studies; "
                        "a current installed-package snapshot does not reconstruct historical function origins or retroactively prove the namespaces loaded in earlier test processes.\n")
    else:
        sections.append("No installed-package snapshot is recorded yet. Per-case loaded environments remain separate evidence.\n")
    sections += ["## Remaining limits and refit decision\n",
        "The local references establish selected identities and measure limited approximation errors. They do not certify the complete dynamic posterior, "
        "complete legacy implementation equivalence, full-grid predictive calibration, MCMC agreement, or validity of joint trajectories. "
        "Parameter intervals and predictive intervals remain separate targets. No numerical impact on historical article scores is claimed.\n",
        f"Ready to specify the expensive replacement campaign under recorded gates: **{fmt(data['decision']['ready_to_specify_expensive_refits'])}**. "
        "No production publication-refit campaign was executed by this audit.\n",
        "\n".join(f"{i}. {action}" for i, action in enumerate(data["decision"]["required_actions"], 1)) + "\n"]
    sections.append(table(["Readiness requirement", "Established"], list(data["decision"]["readiness_requirements"].items())))
    if data["decision"]["unresolved_numerical_cases"]:
        sections.append("Unresolved numerical cases: " + ", ".join(f"`{c}`" for c in data["decision"]["unresolved_numerical_cases"]) + ".\n")
    if data["read_warnings"]:
        sections.append("Read warnings (rerun this summarizer after artifacts finish writing):\n\n" + "\n".join(f"- {w}" for w in data["read_warnings"]) + "\n")
    sections.append("Regenerate this report without fitting or testing:\n\n```sh\n"
        f"python3 scripts/summarize_model_audit.py --input {data['input_root']} --output {data['report_output']}" +
        (f" --preliminary {data['preliminary_seasonal_comparison']['preliminary_root']}" if data.get("preliminary_seasonal_comparison") else "") + "\n```\n")
    return "\n".join(sections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Existing audit runtime directory")
    parser.add_argument("--output", type=Path, required=True, help="Directory for the two compact execution reports")
    parser.add_argument("--preliminary", type=Path, help="Optional preserved pre-seasonal-correction audit for a controlled N-U comparison")
    args = parser.parse_args()
    root = args.input.resolve()
    output = args.output.resolve()
    if not root.is_dir():
        parser.error("--input must be an existing audit directory")
    cfg = load_json(root / "effective_config.json", []) or {}
    article = Path(cfg["source_article"]).resolve() if cfg.get("source_article") else None
    if article and (output == article or article in output.parents):
        parser.error("Reports must not be written inside the article")
    preliminary = args.preliminary.resolve() if args.preliminary else None
    if preliminary and (not preliminary.is_dir() or preliminary == root):
        parser.error("--preliminary must name a different existing audit directory")
    data = collect(root, output, preliminary)
    output.mkdir(parents=True, exist_ok=True)
    (output / "execution_summary.json").write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    (output / "execution_summary.md").write_text(render(data))
    print(f"Read-only evidence summary written to {output}")


if __name__ == "__main__":
    main()
