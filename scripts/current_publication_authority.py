#!/usr/bin/env python3
"""Verified current HE2 authority, separate from historical frozen reports.

An inactive pointer preserves historical behaviour. An invalid active pointer
raises; it never silently restores superseded Gaussian rows. Small proof files,
configurations and predictive caches are hashed on ordinary reads. Deep checks
also hash retained full fits and their independent archive copies.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG_REL = Path("config/he2_current_authority.json")
CUTOFFS = ("20210123", "20211112", "20211221", "20220511", "20221225")
GAUSSIAN = ("ndlm_univar_keep", "ndlm_main_drop", "ndlm_main_keep")
FAMILIES = GAUSSIAN + ("dqlm_univar_al", "dqlm_multivar_al_drop", "dqlm_multivar_al_keep", "exdqlm_univar", "exdqlm_multivar_drop", "exdqlm_multivar_keep")
LINEAGE = "gaussian_correctness_refit_20261205:corrected_implementation_retained_fits"
REQUIRED_COMMON_CHECKS = {"stage_data_prep_shared", "stage_fit", "stage_post", "stage_validate", "stage_report", "cold_start", "history_bounds", "history_daily_unique", "completed_or_converged", "fitted_history_length", "forecast_horizon", "forecast_transfer_mode", "explicit_scale", "finite_state_means", "positive_observation_variance", "full_gauge_loadings", "finite_positive_semidefinite_covariances", "gaussian_score_export", "forecast_monte_carlo_count", "score_scale", "actual_forecast_draws", "forecast_verification_dates"}


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def read_json(path: Path | str) -> dict:
    return json.loads(Path(path).read_text())


def read_rows(path: Path | str) -> list[dict[str, str]]:
    with Path(path).open(newline="") as stream:
        return list(csv.DictReader(stream))


@lru_cache(maxsize=1024)
def _digest_version(path: str, version: tuple) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    require(_file_version(Path(path)) == version, f"File changed during verification: {path}")
    return h.hexdigest()


def _file_version(path: Path) -> tuple:
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def sha256(path: Path | str) -> str:
    path = Path(path).resolve()
    return _digest_version(str(path), _file_version(path))


def proof_record(path: Path | str) -> dict:
    path = Path(path).resolve()
    return {"path": str(path), "sha256": sha256(path)}


def verified_json(record: dict) -> dict:
    path = Path(record["path"])
    require(sha256(path) == record["sha256"], f"Authority proof hash changed: {path}")
    return read_json(path)


def indexed(rows: list[dict], key: str) -> dict[str, dict]:
    out = {str(row[key]): row for row in rows}
    require(len(out) == len(rows), f"Duplicated authority records: {key}")
    return out


def _pairs(rows: list[dict]) -> dict[tuple[str, str], dict]:
    out = {(str(r["cutoff"]), r["family"]): r for r in rows}
    require(len(out) == len(rows), "Duplicate publication cutoff/family cells")
    return out


@dataclass
class CurrentAuthority:
    rows: list[dict[str, str]]
    config: dict[str, Any]
    manifest_path: Path
    campaign_root: Path
    checks: dict[str, Any]


def verify_authority(config: dict, *, deep: bool = False) -> CurrentAuthority:
    require(config.get("schema_version") == 1 and config.get("kind") == "gaussian_correctness_refit", "Unsupported current-authority schema/kind")
    require(config.get("active") is True, "Current Gaussian authority is not active")
    proofs = config["proofs"]
    campaign = verified_json(proofs["campaign"])
    frozen = verified_json(proofs["source_freeze"])
    gate = verified_json(proofs["input_equivalence"])
    mc = verified_json(proofs["monte_carlo"])
    mc_status = verified_json(proofs["monte_carlo_status"])
    portable = verified_json(proofs["portable_status"])
    archive = verified_json(proofs["fit_archive"])
    status = verified_json(proofs["campaign_status"])
    article_pointer = verified_json(proofs["article_pointer"])
    article_sources = verified_json(proofs["article_sources"])
    article_bundle = verified_json(proofs["article_bundle"])
    campaign_root = Path(config["campaign_root"]).resolve()
    manifest_path = Path(config["publication_manifest"]).resolve()
    require(sha256(manifest_path) == config["manifest_sha256"], "Active publication manifest hash changed")
    require(article_pointer.get("kind") == "gaussian_correctness_refit" and article_pointer.get("manifest_sha256") == proofs["article_bundle"]["sha256"], "Article bundle pointer and workflow authority disagree")
    require(article_bundle.get("files", {}).get("publication_manifest.csv") == config["manifest_sha256"] and article_bundle.get("files", {}).get("source_manifest.json") == proofs["article_sources"]["sha256"], "Article bundle inventory does not bind the active CSV/source manifest")
    offline = config["article_offline_check"]
    require(offline.get("returncode") == 0 and sha256(offline["script_path"]) == offline["script_sha256"], "Article offline verification receipt is missing or stale")
    if deep:
        run_offline_check(Path(config["article_root"]))
    require(status.get("state") == "complete", "All fifteen Gaussian fits must finish before authority activation")
    require(mc_status.get("state") == "complete" and mc.get("completed") is True, "Monte Carlo checks are incomplete")
    require(portable.get("state") == "complete" and portable.get("exported_verified") == 15 and portable.get("all_exact_regeneration_without_full_fit") is True, "Portable forecast checks are incomplete")
    require(frozen.get("campaign_sha256") == proofs["campaign"]["sha256"], "Source freeze belongs to another campaign")
    require(gate.get("passed") is True and gate.get("manifest_sha256") == campaign["publication_manifest_sha256"], "Constructor equivalence gate belongs to another authority")
    require(set(gate.get("cutoffs", {})) == set(CUTOFFS), "Constructor equivalence does not cover all five cutoffs")
    for cutoff, item in gate["cutoffs"].items():
        require(set(item.get("comparisons", {})) == set(GAUSSIAN), f"Constructor equivalence is incomplete: {cutoff}")
    require(archive.get("source_fits_deleted") is False, "The retained-fit archive must preserve original fits")
    require(Path(archive["campaign_root"]).resolve() == campaign_root, "Fit archive belongs to another campaign")
    cases = campaign["cases"]
    require(len(cases) == 15 and set(_pairs(cases)) == {(c, f) for c in CUTOFFS for f in GAUSSIAN}, "Expected exactly fifteen Gaussian campaign cells")
    case_map = indexed(cases, "run_id")
    article_source_cases = indexed(article_sources["sources"], "run_id")
    require(set(article_source_cases) == set(case_map) and article_sources.get("preserved_non_gaussian_rows") is True and article_sources.get("source_predictions_unchanged") is True, "Article source audit is incomplete")
    require(set(status["cases"]) == set(case_map) and all(r.get("status") == "accepted" for r in status["cases"].values()), "Not every Gaussian case was accepted")
    require(set(mc.get("cases", {})) == set(case_map), "Actual-cache Monte Carlo evidence must cover every Gaussian case")
    portable_cases = indexed(portable["cases"], "run_id")
    require(set(portable_cases) == set(case_map) and set(archive.get("fits", {})) == set(case_map), "Archive or portable distributions omit Gaussian cases")
    prior_manifest = campaign_root / "control/previous_publication_manifest.csv"
    require(sha256(prior_manifest) == campaign["publication_manifest_sha256"], "Previous frozen publication authority changed")
    prior_rows = _pairs(read_rows(prior_manifest))
    current_rows = read_rows(manifest_path)
    current = _pairs(current_rows)
    expected = {(c, f) for c in CUTOFFS for f in FAMILIES}
    require(len(current_rows) == 45 and set(current) == expected and set(prior_rows) == expected, "Current and previous publication manifests must contain the same 45 cells")
    require(sum(key[1] not in GAUSSIAN for key in current) == 30, "Exactly thirty quantile rows must remain preserved")
    for key, old in prior_rows.items():
        if key[1] not in GAUSSIAN:
            require(all(current[key].get(k, "") == v for k, v in old.items()), f"A preserved quantile field changed: {key}")
    evidence = {}
    for rid, case in case_map.items():
        row = current[(case["cutoff"], case["family"])]
        require(row["run_id"] == rid and Path(row["run_root"]).resolve() == Path(case["run_root"]).resolve(), f"Gaussian publication row points to a superseded run: {rid}")
        require(row.get("replaced_source_run_id") == case["previous_run_id"] and bool(row.get("replacement_reason")), f"Gaussian replacement lineage is incomplete: {rid}")
        require(sha256(case["config_path"]) == case["config_sha256"], f"Frozen Gaussian configuration changed: {rid}")
        for input_record in case.get("source_input_records", []):
            copied_input = Path(case["run_root"]) / "inputs/shared" / input_record["relative"]
            require(sha256(copied_input) == input_record["sha256"], f"Retained Gaussian input changed: {copied_input}")
        acceptance_path = campaign_root / "control/acceptance" / f"{rid}.json"
        accepted = read_json(acceptance_path)
        state = status["cases"][rid]
        require(sha256(acceptance_path) == state["acceptance"]["acceptance_sha256"], f"Acceptance proof changed: {rid}")
        require(accepted.get("passed") is True and accepted.get("numerical_complete") is True and accepted.get("input_equivalence_verified") is True, f"Gaussian acceptance failed: {rid}")
        require(accepted.get("checks") and all(accepted["checks"].values()), f"A Gaussian acceptance check failed: {rid}")
        require(REQUIRED_COMMON_CHECKS <= set(accepted["checks"]), f"Required Gaussian acceptance checks are missing: {rid}")
        require(accepted.get("expected_T") == case["expected_T"] and accepted.get("effective_start") == "1987-05-29" and accepted.get("effective_end") == case["expected_end"], f"Gaussian historical bounds differ from the frozen case: {rid}")
        require(accepted.get("convergence", {}).get("converged") == "true", f"Gaussian fit did not complete numerically: {rid}")
        if case["family"] != "ndlm_univar_keep":
            residuals = accepted.get("factor_update_residual")
            values = list(residuals.values()) if isinstance(residuals, dict) else residuals
            require(isinstance(values, list) and len(values) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) and 0 <= v <= 0.001 for v in values), f"Gaussian factor residual evidence is invalid: {rid}")
        metadata_path = campaign_root / "control/predictions" / f"{rid}.json"
        metadata = read_json(metadata_path)
        require(metadata.get("status") == "passed" and metadata.get("run_id") == rid and metadata.get("config_sha256") == case["config_sha256"], f"Prediction metadata belongs to another fit: {rid}")
        require(metadata.get("source_commit") == frozen["source"]["commit"], f"Prediction source commit mismatch: {rid}")
        expected_method = "integrated_student_t" if case["family"] == "ndlm_univar_keep" else "gaussian_variational_scale_mixture"
        require(metadata.get("predictive_method") == expected_method and metadata.get("family") == case["family"] and metadata.get("cutoff") == case["cutoff"], f"Gaussian predictive method or case identity differs: {rid}")
        require(metadata.get("internal_scale") == "log1p_cms" and metadata.get("draws") == 4096 and metadata.get("horizon_days") == 28 and metadata.get("sample_dependence") == "marginal_per_lead", f"Prediction scale, sample count or dependence is invalid: {rid}")
        origin = datetime.strptime(case["cutoff"], "%Y%m%d").date()
        dates = [(origin + timedelta(days=i)).isoformat() for i in range(1, 29)]
        require(metadata.get("target_dates") == dates, f"Predictive target dates differ from the cutoff: {rid}")
        require(sha256(metadata["prediction_path"]) == metadata["prediction_sha256"], f"Gaussian predictive cache changed: {rid}")
        mc_case = mc["cases"][rid]
        require(mc_case.get("exact_regeneration_identical") is True and mc_case.get("actual_primary_change_at_most_one_percent") is True and mc_case.get("actual_cache_sha256") == metadata["prediction_sha256"] and mc_case.get("fit_sha256") == accepted["fit_sha256"], f"Actual-cache Monte Carlo gate failed: {rid}")
        pc = portable_cases[rid]
        require(sha256(pc["metadata_path"]) == pc["metadata_sha256"] and sha256(pc["portable_path"]) == pc["portable_sha256"], f"Portable forecast proof changed: {rid}")
        pm = read_json(pc["metadata_path"])
        require(pm.get("verification_status") == "passed" and pm.get("exact_production_cache_regeneration_identical") is True and pm.get("full_fit_loaded_for_regeneration") is False and pm.get("source_fit_sha256") == accepted["fit_sha256"], f"Portable forecast verification failed: {rid}")
        fit = archive["fits"][rid]
        require(fit.get("original_retained") is True and fit.get("sha256") == accepted["fit_sha256"] and fit.get("bytes") == accepted["fit_bytes"], f"Retained fit archive identity failed: {rid}")
        require(Path(fit["source"]).resolve() == Path(accepted["fit_path"]).resolve(), f"Retained fit archive source differs: {rid}")
        for path in (fit["source"], fit["archived_copy"]):
            require(Path(path).is_file() and Path(path).stat().st_size == fit["bytes"], f"Retained full fit missing or truncated: {path}")
            if deep:
                require(sha256(path) == fit["sha256"], f"Retained full fit hash failed: {path}")
        score = accepted["score_summary"][0]
        source = article_source_cases[rid]
        require(source.get("run_id") == rid and source.get("family") == case["family"] and source.get("cutoff") == case["cutoff"], f"Article source identity differs: {rid}")
        require(source.get("source_config_sha256") == case["config_sha256"] and source.get("source_commit") == frozen["source"]["commit"], f"Article pinned source configuration differs: {rid}")
        require(source.get("config_sha256") == sha256(row["resolved_config_path"]), f"Article resolved configuration differs: {rid}")
        require(source.get("prediction_sha256") == metadata["prediction_sha256"] and source.get("expected_draws") == 4096, f"Article predictive source differs: {rid}")
        require(sha256(row["score_source"]) == source.get("score_sha256") and Path(row["score_source"]).resolve() == Path(source["score_path"]).resolve(), f"Gaussian per-time score export changed: {rid}")
        require(source.get("acceptance_sha256") == sha256(acceptance_path) and source.get("prediction_metadata_sha256") == sha256(metadata_path), f"Article Gaussian acceptance metadata differs: {rid}")
        require(source.get("portable_sha256") == pc["portable_sha256"] and source.get("portable_metadata_sha256") == pc["metadata_sha256"], f"Article portable forecast source differs: {rid}")
        require(abs(float(row["crps_exact"]) - float(score["mean_crps"])) <= 1e-12, f"Gaussian publication score differs from accepted export: {rid}")
        require(str(row["horizon_days"]) == "28" and str(row["n_valid"]) == "28", f"Incomplete Gaussian publication score: {rid}")
        require("cleanup is complete" not in row.get("publication_note", "").lower(), f"Gaussian publication note falsely states fit cleanup: {rid}")
        # The new lineage is generated here consistently; historical quantile
        # fields are never rewritten, including their original lineage.
        row["campaign_lineage"] = LINEAGE
        row["publication_note"] = "Corrected Gaussian implementation; full-history fitting and predictive checks passed. Full fitted objects remain retained with a verified archive copy."
        row["retained_fit_archive"] = fit["archived_copy"]
        row["retained_fit_archive_manifest"] = proofs["fit_archive"]["path"]
        row["prediction_metadata_path"] = str(metadata_path)
        row["prediction_path"] = metadata["prediction_path"]
        row["prediction_sha256"] = metadata["prediction_sha256"]
        evidence[rid] = {"acceptance_path": str(acceptance_path), "fit_sha256": fit["sha256"], "prediction_sha256": metadata["prediction_sha256"], "archived_copy": fit["archived_copy"]}
    current_rows.sort(key=lambda r: (CUTOFFS.index(r["cutoff"]), FAMILIES.index(r["family"])))
    return CurrentAuthority(current_rows, config, manifest_path, campaign_root,
                            {"passed": True, "gaussian_rows": 15, "preserved_quantile_rows": 30, "deep_fit_hashes_checked": deep, "cases": evidence})


def config_path(workflow_root: Path | None = None) -> Path:
    override = os.environ.get("HE2_CURRENT_AUTHORITY_CONFIG")
    return Path(override).resolve() if override else (workflow_root or ROOT) / CONFIG_REL


def load_current_authority(workflow_root: Path | None = None, *, deep: bool = False, pointer_path: Path | None = None) -> CurrentAuthority | None:
    pointer = pointer_path or config_path(workflow_root)
    if not pointer.exists():
        require(pointer_path is None and not os.environ.get("HE2_CURRENT_AUTHORITY_CONFIG"), f"Explicit current-authority pointer does not exist: {pointer}")
        return None
    config = read_json(pointer)
    require(config.get("schema_version") == 1 and isinstance(config.get("active"), bool), "Malformed current-authority pointer")
    if config["active"] is False:
        return None
    return verify_authority(config, deep=deep)


def load_manifest_rows(path: Path | None = None, *, workflow_root: Path | None = None) -> list[dict[str, str]]:
    root = workflow_root or ROOT
    default = root / "reports/he2_publication_manifest/he2_bayesian_publication_manifest.csv"
    if path is None or Path(path).resolve() == default.resolve():
        active = load_current_authority(root)
        if active is not None:
            return active.rows
    return read_rows(path or default)


def activation_config(article_root: Path, campaign_root: Path, archive_manifest: Path) -> dict:
    article_root = article_root.resolve()
    campaign_root = campaign_root.resolve()
    article_pointer = article_root / "config/publication_authority.json"
    pointer = read_json(article_pointer)
    manifest = article_root / pointer["publication_manifest"]
    control = campaign_root / "control"
    paths = {"campaign": control / "campaign.json", "source_freeze": control / "source_freeze.json",
             "campaign_status": control / "status.json", "input_equivalence": control / "input_equivalence.json",
             "monte_carlo": control / "mc/all_accepted.actual_cache.json", "monte_carlo_status": control / "mc/followup_status.json",
             "portable_status": control / "portable_forecasts/status.json", "fit_archive": archive_manifest,
             "article_pointer": article_pointer, "article_sources": article_root / "artifacts/gaussian_refit_revision/source_manifest.json",
             "article_bundle": article_root / pointer["bundle"] / "manifest.json"}
    offline = run_offline_check(article_root)
    return {"schema_version": 1, "active": True, "kind": "gaussian_correctness_refit",
            "activated_at": datetime.now(timezone.utc).isoformat(), "article_root": str(article_root),
            "campaign_root": str(campaign_root), "publication_manifest": str(manifest.resolve()),
            "manifest_sha256": sha256(manifest), "article_offline_check": offline,
            "proofs": {k: proof_record(v) for k, v in paths.items()}}


def run_offline_check(article_root: Path) -> dict:
    script = article_root / "scripts/promote_gaussian_refits.py"
    command = [sys.executable, str(script), "--article-root", str(article_root), "--check"]
    result = subprocess.run(command, cwd=article_root, capture_output=True, text=True, timeout=600,
                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    require(result.returncode == 0, "Article offline --check failed: " + (result.stderr or result.stdout)[-2000:])
    return {"command": command, "script_path": str(script), "script_sha256": sha256(script), "returncode": 0,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "stdout_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
            "stderr_sha256": hashlib.sha256(result.stderr.encode()).hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activate", action="store_true", help="Validate complete evidence before writing an explicit active pointer")
    parser.add_argument("--article-root", type=Path)
    parser.add_argument("--campaign-root", type=Path)
    parser.add_argument("--archive-manifest", type=Path)
    parser.add_argument("--config", type=Path, default=ROOT / CONFIG_REL)
    parser.add_argument("--deep", action="store_true")
    args = parser.parse_args()
    if args.activate:
        require(all((args.article_root, args.campaign_root, args.archive_manifest)), "Activation requires article, campaign and archive paths")
        cfg = activation_config(args.article_root, args.campaign_root, args.archive_manifest)
        verified = verify_authority(cfg, deep=True)
        args.config.parent.mkdir(parents=True, exist_ok=True)
        args.config.write_text(json.dumps(cfg, indent=2) + "\n")
    else:
        verified = load_current_authority(deep=args.deep, pointer_path=args.config)
    print(json.dumps({"active": verified is not None, "checks": verified.checks if verified else None}, indent=2))


if __name__ == "__main__":
    main()
