#!/usr/bin/env python3
"""Prepare and supervise the correction-only Gaussian publication refits.

No original fit, input, article or publication authority is overwritten. The
prepare/freeze/launch separation makes the precise code and inputs reviewable
before any costly command starts. Runtime state is append-only where practical.
"""
from __future__ import annotations

import argparse
import copy
import csv
import fcntl
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config/gaussian_correctness_refit_20261205.json"
MODEL_KEY = {"ndlm_univar_keep": "ndlm_univar", "ndlm_main_drop": "ndlm_main", "ndlm_main_keep": "ndlm_main"}


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def source_snapshot():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    paths = sorted(p for p in tracked if p and
                   (p.startswith(("R/", "scripts/")) or p in ("config/gaussian_correctness_refit_20261205.json", "config/post_publication_figures.yaml")))
    records = {p: digest(ROOT / p) for p in paths if (ROOT / p).is_file()}
    return {"commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
            "files": records,
            "sha256": hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()}


def file_records(root):
    return [{"path": str(p), "relative": str(p.relative_to(root)), "sha256": digest(p), "bytes": p.stat().st_size}
            for p in sorted(root.rglob("*")) if p.is_file()]


def csv_dates(path):
    with Path(path).open(newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        date_col = next((s for s in fields if s.lower() in ("date", "time", "datetime")), fields[0] if fields else "")
        dates = [row[date_col][:10] for row in reader]
    if not dates or dates != sorted(set(dates)):
        raise ValueError(f"Empty, duplicated or unsorted dates: {path}")
    return dates


def statistical_spec(config, family):
    key = MODEL_KEY[family]
    model = config["models"][key]
    return {"family": family, "implementation_mode": model.get("implementation_mode"),
            "forecast_transfer_mode": model.get("forecast_transfer_mode"),
            "state_evolution": model.get("state_evolution"), "prior": model.get("prior"),
            "seasonality": model.get("seasonality"), "stabilization": model.get("stabilization"),
            "forecast_horizon_cap": model.get("horizon_cap", 1080)}


def build_config(source, row, settings, shared):
    cfg = copy.deepcopy(source)
    family = row["family"]
    key = MODEL_KEY[family]
    run_id = f"gaussian_correctness_{row['cutoff']}_{family}_20261205_r01"
    cfg["run"] = {**cfg.get("run", {}), "run_id": run_id,
                  "run_root": str(Path(settings["artifact_root"]) / "runs"),
                  "overwrite": False, "auto_suffix_on_collision": False, "dry_run": False,
                  "git_require_clean": True, "repro_mode": "strict",
                  "threads": {"omp": 1, "openblas": 1, "mkl": 1, "veclib": 1, "numexpr": 1, "mc_cores": 1},
                  "io": {"enabled": True, "min_free_gb": settings["disk_reserve_gib"], "min_free_inodes_pct": 2}}
    for name in ("resolved_run_root", "resolved_config_path"):
        cfg["run"].pop(name, None)
    cfg["stages"] = {"forecats": False, "data_prep_shared": True, "fit": True,
                     "post": True, "validate": True, "report": True}
    cfg["models"].update({"run_exdqlm_multivar": False, "run_exdqlm_univar": False,
                          "run_ndlm_main": key == "ndlm_main", "run_ndlm_univar": key == "ndlm_univar"})
    cfg["models"][key]["posterior_draws"] = settings["historical_draws"][key]
    cfg["models"][key]["kalman_backend"] = "cpp"
    cfg["dates"]["data_start"] = settings["data_start"]
    fit_input = cfg["inputs"]["fit"]
    covariates = []
    for name in ("PPT", "SOIL", "PCA"):
        matches = list((shared / "covariates").glob(f"cov_*_{name}.csv"))
        if len(matches) != 1:
            raise ValueError(f"Expected one {name} covariate under {shared}")
        covariates.append({"name": name, "path": str(matches[0])})
    fit_input.update({"parameters_path": str(shared / "parameters/parameters.txt"),
                      "retros_path": str(shared / "retros/retros.csv"), "retros_storage_scale": "log1p_cms",
                      "nws_forecast_path": str(shared / "forecasts/nws_forecast.csv"), "nws_storage_scale": "raw_cms",
                      "glofas_forecast_path": str(shared / "forecasts/glofas_forecast.csv"), "glofas_storage_scale": "raw_cms",
                      "usgs_mode": "cache", "usgs_cache_path": str(Path(settings["artifact_root"]) / "control/inputs/usgs_daily_full.csv"),
                      "covariates": covariates})
    cfg["inputs"]["shared"] = {"prefer_forecats_snapshot": False, "exact_source_snapshot_root": str(shared)}
    cfg["inputs"].setdefault("post", {}).update({"use_fit_outputs_from_run": True, "source_run_id": None})
    cfg["fit"]["parallel"] = {"mode": "global_models", "workers": 1}
    cfg["fit"]["warm_start"] = {"enabled": False, "source_run_id": None, "mode": "resume"}
    if key == "ndlm_main":
        policy = cfg["fit"].setdefault(key, {}).setdefault("gamma_sigma", {})
        policy["min_total_iters"] = settings["minimum_multivariate_iterations"]
        policy["max_iter"] = max(int(policy.get("max_iter", 100)), settings["maximum_multivariate_iterations"])
    cfg["post"].update({"figures": True, "export_tables": True, "smoke_fast": True,
                        "allow_legacy_root_fallback": False, "ndlm_forecast_draws": settings["forecast_draws"],
                        "ndlm_forecast_resample": True, "ndlm_forecast_seed": int(cfg["run"].get("seed", 777))})
    cfg["post"].setdefault("publication_figures", {})["style_config_path"] = str(ROOT / "config/post_publication_figures.yaml")
    cfg["validation"] = {"profile": "production_proof", "canonical_run_id": "__SELF__", "compare": {"mode": "none"}}
    cfg["scale_contract"].update({"canonical_storage_scale": "raw_cms", "legacy_fit_input_scale": "log1p_cms",
                                   "legacy_post_input_scale": "log1p_cms", "analysis_scale_fit_internal": "log1p_cms",
                                   "analysis_scale_post_internal": "log1p_cms", "transform_policy": "log1p_only"})
    for name in list(cfg):
        if name.startswith("debug"):
            del cfg[name]
    cfg["gaussian_correctness_refit"] = {"source_run_id": row["run_id"], "source_config": row["resolved_config_path"],
                                        "source_shared_inputs": str(shared), "manuscript_label": row["manuscript_label"],
                                        "campaign_id": settings["campaign_id"], "publication_promotion": False}
    return cfg


def prepare(settings, refresh=False):
    root = Path(settings["artifact_root"])
    control = root / "control"
    if (control / "campaign.json").exists():
        if not refresh or (control / "source_freeze.json").exists() or (root / "runs").exists():
            raise ValueError("Campaign already prepared; refresh is allowed only before source freeze and any runs.")
        archive = control / "prepared_revisions" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive.mkdir(parents=True)
        for name in ("campaign.json", "status.json", "configs", "previous_configs", "previous_publication_manifest.csv"):
            path = control / name
            if path.exists():
                shutil.move(str(path), str(archive / name))
    authority = Path(settings["publication_manifest"])
    rows = list(csv.DictReader(authority.open()))
    if len(rows) != 45:
        raise ValueError(f"Expected 45 authority rows, found {len(rows)}")
    selected = [r for r in rows if r["family"] in settings["families"]]
    expected = {(str(c), f) for c in settings["cutoffs"] for f in settings["families"]}
    if len(selected) != 15 or {(r["cutoff"], r["family"]) for r in selected} != expected:
        raise ValueError("Authority does not contain exactly the expected fifteen Gaussian cells")
    control.mkdir(parents=True, exist_ok=True)
    shutil.copy2(authority, control / "previous_publication_manifest.csv")
    truth_source = Path(settings["verification_source"])
    truth_reference = Path(settings["verification_reference"])
    truth_dir = control / "inputs"
    truth_dir.mkdir(exist_ok=True)
    truth_copy = truth_dir / "usgs_daily_full.csv"
    shutil.copy2(truth_source, truth_copy)
    native = {r["date"]: float(r["discharge_cms"]) for r in csv.DictReader(truth_copy.open())}
    reference = {r["date"]: r for r in csv.DictReader(truth_reference.open())}
    truth_cases = {}
    for cutoff in settings["cutoffs"]:
        origin = datetime.strptime(cutoff, "%Y%m%d").date()
        dates = [(origin + timedelta(days=i)).isoformat() for i in range(1, 29)]
        if not all(d in native and d in reference for d in dates):
            raise ValueError(f"Verification reference/source do not cover {cutoff} plus 28 days")
        raw_difference = max(abs(native[d] - float(reference[d]["discharge_cms"])) for d in dates)
        log_difference = max(abs(math.log1p(native[d]) - float(reference[d]["Y"])) for d in dates)
        if max(raw_difference, log_difference) > 1e-12:
            raise ValueError(f"Verification truth differs from article reference: {cutoff}")
        truth_cases[cutoff] = {"rows": 28, "start": dates[0], "end": dates[-1], "raw_max_abs_difference": raw_difference, "log1p_max_abs_difference": log_difference}
    verification = {"passed": True, "cutoffs": truth_cases, "source_path": str(truth_source), "source_sha256": digest(truth_source),
                    "reference_path": str(truth_reference), "reference_sha256": digest(truth_reference), "copied_path": str(truth_copy), "copied_sha256": digest(truth_copy)}
    write_json(control / "verification_truth.json", verification)
    cases = []
    for row in selected:
        source_path = Path(row["resolved_config_path"])
        source_cfg = yaml.safe_load(source_path.read_text())
        shared = Path(row.get("artifact_run_root") or row["run_root"]) / "inputs/shared"
        history_dates = csv_dates(shared / "retros/retros.csv")
        cutoff_date = datetime.strptime(row["cutoff"], "%Y%m%d").date().isoformat()
        if history_dates[0] != settings["data_start"] or history_dates[-1] != cutoff_date:
            raise ValueError(f"Historical bounds mismatch for {row['family']} / {row['cutoff']}")
        required = ["parameters/parameters.txt", "retros/retros.csv", "forecasts/nws_forecast.csv",
                    "forecasts/glofas_forecast.csv", "covariates/covariate_features.csv", "usgs/usgs_daily.csv"]
        if not all((shared / p).is_file() for p in required):
            raise ValueError(f"Required source inputs missing under {shared}")
        cfg = build_config(source_cfg, row, settings, shared)
        if statistical_spec(source_cfg, row["family"]) != statistical_spec(cfg, row["family"]):
            raise ValueError("Correction-only statistical specification was changed")
        run_id = cfg["run"]["run_id"]
        configs = control / "configs"
        configs.mkdir(exist_ok=True)
        path = configs / f"{run_id}.yaml"
        path.write_text(yaml.safe_dump(cfg, sort_keys=False))
        source_copy = control / "previous_configs" / f"{run_id}.yaml"
        source_copy.parent.mkdir(exist_ok=True)
        shutil.copy2(source_path, source_copy)
        source_summary = Path(row["artifact_run_root"]) / "fit" / MODEL_KEY[row["family"]] / "logs" / ("ndlm_univar_theory_summary.log" if row["family"] == "ndlm_univar_keep" else "ndlm_theory_summary.log")
        if source_summary.is_file():
            shutil.copy2(source_summary, source_copy.with_suffix(".summary.log"))
        cases.append({"run_id": run_id, "cutoff": row["cutoff"], "family": row["family"],
                      "model_key": MODEL_KEY[row["family"]], "manuscript_label": row["manuscript_label"],
                      "config_path": str(path), "config_sha256": digest(path),
                      "previous_run_id": row["run_id"], "previous_run_root": row["artifact_run_root"],
                      "previous_config_path": str(source_path), "previous_config_sha256": digest(source_path),
                      "source_shared_root": str(shared), "source_input_records": file_records(shared),
                      "expected_T": len(history_dates), "expected_start": history_dates[0], "expected_end": history_dates[-1],
                      "specification": statistical_spec(source_cfg, row["family"]),
                      "run_root": str(root / "runs" / run_id), "status": "prepared"})
    campaign = {"schema_version": 1, "prepared_at": utc(), "repo_root": str(ROOT), "settings": settings,
                "publication_manifest": str(authority), "publication_manifest_sha256": digest(authority),
                "verification_truth": verification,
                "cases": cases, "state": "prepared_not_launched"}
    write_json(control / "campaign.json", campaign)
    write_json(control / "status.json", {"state": "prepared_not_launched", "updated_at": utc(), "cases": {c["run_id"]: {"status": "prepared"} for c in cases}})
    print(f"Prepared {len(cases)} configs; no fits launched. {control / 'campaign.json'}")


def verify_inputs(campaign):
    if digest(campaign["publication_manifest"]) != campaign["publication_manifest_sha256"]:
        raise ValueError("Article publication authority changed after preparation")
    truth = campaign["verification_truth"]
    for stem in ("source", "reference", "copied"):
        if digest(truth[f"{stem}_path"]) != truth[f"{stem}_sha256"]:
            raise ValueError(f"Frozen verification truth changed: {truth[f'{stem}_path']}")
    for case in campaign["cases"]:
        if digest(case["config_path"]) != case["config_sha256"]:
            raise ValueError(f"Generated config changed: {case['run_id']}")
        if digest(case["previous_config_path"]) != case["previous_config_sha256"]:
            raise ValueError(f"Previous source config changed: {case['run_id']}")
        for record in case["source_input_records"]:
            if digest(record["path"]) != record["sha256"]:
                raise ValueError(f"Source input changed: {record['path']}")


def freeze(campaign, control, input_gate):
    verify_inputs(campaign)
    gate = Path(input_gate) if input_gate else control / "input_equivalence.json"
    if not gate.is_file() or json.loads(gate.read_text()).get("passed") is not True:
        raise ValueError(f"A passing independent input-equivalence gate is required: {gate}")
    evidence = json.loads(gate.read_text())
    if evidence.get("manifest_sha256") != campaign["publication_manifest_sha256"]:
        raise ValueError("Input gate was not calculated from this publication authority")
    if set(evidence.get("cutoffs", {})) != set(campaign["settings"]["cutoffs"]):
        raise ValueError("Input gate does not cover all five cutoffs")
    for cutoff, item in evidence["cutoffs"].items():
        if set(item.get("comparisons", {})) != set(campaign["settings"]["families"]):
            raise ValueError(f"Input gate does not cover all three Gaussian variants: {cutoff}")
    config_gate_path = control / "config_preflight.json"
    config_gate = json.loads(config_gate_path.read_text())
    if config_gate.get("passed") is not True or config_gate.get("campaign_sha256") != digest(control / "campaign.json"):
        raise ValueError("Run the current campaign's configuration and verification-truth preflight before freezing")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT).decode().strip()
    if dirty:
        raise ValueError("Commit the final source corrections before freezing the campaign")
    sources = source_snapshot()
    required = ["scripts/gaussian_refit_campaign.py", "scripts/check_gaussian_refit_run.R"]
    if not all(p in sources["files"] for p in required):
        raise ValueError("Campaign supervisor and numerical checker must be tracked in the source freeze")
    payload = {"frozen_at": utc(), "campaign_sha256": digest(control / "campaign.json"), "source": sources,
               "input_equivalence_gate": str(gate), "input_equivalence_sha256": digest(gate),
               "config_preflight_path": str(config_gate_path), "config_preflight_sha256": digest(config_gate_path)}
    write_json(control / "source_freeze.json", payload)
    print(f"Frozen commit {sources['commit']}; no fits launched.")


def verify_freeze(campaign, control):
    frozen = json.loads((control / "source_freeze.json").read_text())
    if digest(control / "campaign.json") != frozen["campaign_sha256"]:
        raise ValueError("Campaign plan changed after source freeze")
    if source_snapshot() != frozen["source"]:
        raise ValueError("Source code/commit changed after freeze; new fits are stopped")
    gate = Path(frozen["input_equivalence_gate"])
    if digest(gate) != frozen["input_equivalence_sha256"]:
        raise ValueError("Input equivalence evidence changed after freeze")
    if digest(frozen["config_preflight_path"]) != frozen["config_preflight_sha256"]:
        raise ValueError("Configuration/truth-resolution evidence changed after freeze")
    verify_inputs(campaign)


def resources(settings):
    avail = 0
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            avail = int(line.split()[1]) * 1024 / 2**30
    disk = shutil.disk_usage(settings["artifact_root"]).free / 2**30
    return {"available_memory_gib": avail, "disk_free_gib": disk,
            "can_launch": avail >= settings["memory_reserve_gib"] + settings["memory_per_fit_gib"] and disk >= settings["disk_reserve_gib"]}


def child_env(tmp):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NDLM_", "UNIFIED_", "DISC_", "UNIV_", "MODEL_AUDIT_"))}
    env.update({"CLEANUP_RDATA_AFTER_POST": "0", "CLEANUP_RDATA_ON_FAILURE": "0", "PYTHONDONTWRITEBYTECODE": "1",
                "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                "VECLIB_MAXIMUM_THREADS": "1", "TMPDIR": str(tmp)})
    local = "/data/muscat_data/jaguir26/libs/lib64:/data/muscat_data/jaguir26/libs/boost/lib:/lib64"
    env["LD_LIBRARY_PATH"] = local + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    return env


def event(control, kind, **values):
    with (control / "events.jsonl").open("a") as handle:
        handle.write(json.dumps({"time": utc(), "event": kind, **values}, allow_nan=False) + "\n")


def validate_case(case, settings, control):
    out = control / "acceptance" / f"{case['run_id']}.json"
    out.parent.mkdir(exist_ok=True)
    cmd = ["Rscript", "--vanilla", str(ROOT / "scripts/check_gaussian_refit_run.R"), case["run_root"],
           case["family"], str(case["expected_T"]), case["expected_start"], case["expected_end"], str(settings["maximum_factor_residual"]), str(out)]
    log = control / "logs" / f"{case['run_id']}.acceptance.log"
    with log.open("a") as handle:
        proc = subprocess.run(cmd, cwd=ROOT, env=child_env(control / "tmp" / case["run_id"]), stdout=handle, stderr=subprocess.STDOUT, timeout=300)
    if proc.returncode != 0 or not out.is_file():
        return {"passed": False, "error": "Numerical acceptance checker failed", "log": str(log)}
    result = json.loads(out.read_text())
    for source in case["source_input_records"]:
        copied = Path(case["run_root"]) / "inputs/shared" / source["relative"]
        if not copied.is_file() or digest(copied) != source["sha256"]:
            result.update({"passed": False, "input_hash_error": str(copied)})
    result["input_equivalence_verified"] = "input_hash_error" not in result
    result["status"] = "passed" if result.get("passed") is True else "failed"
    if result.get("passed") is True:
        frozen = json.loads((control / "source_freeze.json").read_text())
        metadata = result["prediction_metadata"]
        metadata.update({"status": "passed", "source_commit": frozen["source"]["commit"], "config_sha256": case["config_sha256"]})
        prediction_metadata_path = control / "predictions" / f"{case['run_id']}.json"
        write_json(prediction_metadata_path, metadata)
        result["prediction_metadata_path"] = str(prediction_metadata_path)
    write_json(out, result)
    result["acceptance_path"] = str(out)
    result["acceptance_sha256"] = digest(out)
    return result


def write_publication_candidates(campaign, control, status):
    rows = []
    for case in campaign["cases"]:
        record = status["cases"][case["run_id"]]
        if record.get("status") != "accepted":
            continue
        acceptance = record["acceptance"]
        prediction = acceptance["prediction_metadata"]
        rows.append({"cutoff": case["cutoff"], "family": case["family"], "manuscript_label": case["manuscript_label"],
                     "run_id": case["run_id"], "run_root": case["run_root"], "status": "passed",
                     "resolved_config_path": str(Path(case["run_root"]) / "resolved_config.yaml"),
                     "prediction_path": prediction["prediction_path"], "prediction_sha256": prediction["prediction_sha256"],
                     "prediction_metadata_path": acceptance["prediction_metadata_path"],
                     "acceptance_path": acceptance["acceptance_path"], "config_sha256": case["config_sha256"],
                     "source_commit": prediction["source_commit"], "previous_run_id": case["previous_run_id"],
                     "input_bundle_id": "20260510_publication_shared_r01", "publication_promoted": "false"})
    path = control.parent / "publication_manifest.csv"
    columns = ["cutoff", "family", "manuscript_label", "run_id", "run_root", "status", "resolved_config_path",
               "prediction_path", "prediction_sha256", "prediction_metadata_path", "acceptance_path", "config_sha256",
               "source_commit", "previous_run_id", "input_bundle_id", "publication_promoted"]
    temp = path.with_suffix(".csv.tmp")
    with temp.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def stop_owned(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


def run(campaign, control, phase):
    settings = campaign["settings"]
    lock = (control / "supervisor.lock").open("a+")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    verify_freeze(campaign, control)
    status = json.loads((control / "status.json").read_text())
    for record in status["cases"].values():
        if record.get("status") != "accepted":
            continue
        evidence = record["acceptance"]
        for path, expected_hash in [(evidence["acceptance_path"], evidence["acceptance_sha256"]),
                                    (evidence["fit_path"], evidence["fit_sha256"]),
                                    (evidence["prediction_metadata"]["prediction_path"], evidence["prediction_metadata"]["prediction_sha256"])]:
            if digest(path) != expected_hash:
                raise ValueError(f"Retained accepted evidence changed: {path}")
    pilot = [c for c in campaign["cases"] if c["cutoff"] == settings["pilot_cutoff"]]
    selected = pilot if phase == "run-pilot" else [c for c in campaign["cases"] if c["cutoff"] != settings["pilot_cutoff"]]
    if phase == "run-remaining" and not all(status["cases"][c["run_id"]].get("status") == "accepted" for c in pilot):
        raise ValueError("All three pilot fits must pass acceptance before the remaining twelve")
    selected = [c for c in selected if status["cases"][c["run_id"]].get("status") != "accepted"]
    for case in selected:
        if Path(case["run_root"]).exists():
            raise ValueError(f"Existing incomplete run is preserved; inspect before creating a new attempt: {case['run_root']}")
    max_live = 1 if phase == "run-pilot" else int(settings["maximum_concurrent"])
    live = {}
    pending = list(selected)
    failed = False
    (control / "logs").mkdir(exist_ok=True)
    (control / "tmp").mkdir(exist_ok=True)
    (control / "supervisor.pid").write_text(str(os.getpid()) + "\n")
    status.update({"state": "running", "phase": phase, "supervisor_pid": os.getpid()})
    event(control, "supervisor_start", phase=phase, maximum_concurrent=max_live)
    try:
        while pending or live:
            verify_freeze(campaign, control)
            res = resources(settings)
            while pending and len(live) < max_live and res["can_launch"] and not failed:
                case = pending.pop(0)
                rid = case["run_id"]
                tmp = control / "tmp" / rid
                tmp.mkdir()
                log_path = control / "logs" / f"{rid}.pipeline.log"
                resource_path = control / "logs" / f"{rid}.resources.txt"
                cmd = ["/usr/bin/time", "-v", "-o", str(resource_path), "Rscript", "--vanilla", str(ROOT / "scripts/unified_run.R"), "--config", case["config_path"]]
                handle = log_path.open("a")
                proc = subprocess.Popen(cmd, cwd=ROOT, env=child_env(tmp), stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
                live[rid] = {"proc": proc, "case": case, "handle": handle, "started": time.monotonic()}
                status["cases"][rid] = {"status": "running", "started_at": utc(), "pid": proc.pid, "log": str(log_path), "command": cmd}
                event(control, "case_start", run_id=rid, pid=proc.pid, command=cmd, **res)
                # Reserve launch memory while the newly spawned process grows.
                res["available_memory_gib"] -= settings["memory_per_fit_gib"]
                res["can_launch"] = res["available_memory_gib"] >= settings["memory_reserve_gib"] + settings["memory_per_fit_gib"] and res["disk_free_gib"] >= settings["disk_reserve_gib"]
            for rid, item in list(live.items()):
                proc = item["proc"]
                elapsed = time.monotonic() - item["started"]
                if proc.poll() is None and elapsed > settings["command_timeout_seconds"]:
                    stop_owned(proc)
                    status["cases"][rid]["timeout"] = True
                if proc.poll() is None:
                    continue
                item["handle"].close()
                record = status["cases"][rid]
                record.update({"returncode": proc.returncode, "finished_at": utc(), "wall_seconds": elapsed})
                acceptance = validate_case(item["case"], settings, control) if proc.returncode == 0 else {"passed": False, "error": "Pipeline failed or timed out"}
                record["acceptance"] = acceptance
                record["status"] = "accepted" if acceptance.get("passed") is True else "failed"
                record["config_sha256"] = item["case"]["config_sha256"]
                failed = failed or record["status"] == "failed"
                event(control, "case_finish", run_id=rid, status=record["status"], returncode=proc.returncode, wall_seconds=elapsed)
                del live[rid]
            status.update({"updated_at": utc(), "resources": resources(settings), "pending": len(pending), "running": len(live)})
            write_json(control / "status.json", status)
            write_publication_candidates(campaign, control, status)
            if failed and not live:
                break
            if pending or live:
                time.sleep(settings["poll_seconds"])
    except BaseException as exc:
        event(control, "supervisor_interrupted", error=str(exc))
        for rid, item in live.items():
            stop_owned(item["proc"])
            item["handle"].close()
            status["cases"][rid].update({"status": "interrupted_retained", "finished_at": utc()})
        status["state"] = "interrupted_retained"
        status["updated_at"] = utc()
        write_json(control / "status.json", status)
        raise
    n_accepted = sum(v.get("status") == "accepted" for v in status["cases"].values())
    status.update({"state": "needs_review" if failed else "complete" if n_accepted == 15 else "pilot_accepted", "updated_at": utc(), "accepted": n_accepted})
    write_json(control / "status.json", status)
    event(control, "supervisor_finish", state=status["state"], accepted=n_accepted)
    print(json.dumps({"state": status["state"], "accepted": n_accepted, "status": str(control / 'status.json')}))
    if failed:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "freeze", "run-pilot", "run-remaining", "run-all", "status"])
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--input-gate", type=Path)
    parser.add_argument("--refresh-prepared", action="store_true", help="Archive and regenerate only an unfrozen, unlaunched preparation")
    args = parser.parse_args()
    settings = json.loads(args.config.read_text())
    control = Path(settings["artifact_root"]) / "control"
    if args.command == "prepare":
        prepare(settings, refresh=args.refresh_prepared)
        return
    campaign = json.loads((control / "campaign.json").read_text())
    if campaign["settings"] != settings:
        raise ValueError("Campaign settings differ from the prepared plan")
    if args.command == "freeze":
        freeze(campaign, control, args.input_gate)
    elif args.command == "status":
        print((control / "status.json").read_text())
    elif args.command == "run-all":
        run(campaign, control, "run-pilot")
        run(campaign, control, "run-remaining")
    else:
        run(campaign, control, args.command)


if __name__ == "__main__":
    def interrupted(signum, frame):
        raise KeyboardInterrupt(f"Supervisor received signal {signum}")
    signal.signal(signal.SIGTERM, interrupted)
    main()
