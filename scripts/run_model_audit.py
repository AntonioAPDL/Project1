#!/usr/bin/env python3
"""Serial, bounded model audit with immutable input/source manifests.

No output is written to an article directory or an existing fit campaign.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
import signal
from pathlib import Path
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def command(argv, output, timeout, extra_env=None):
    output.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    # Remove inherited research settings; the declared configuration is complete.
    for k in list(env):
        if k.startswith(("NDLM_", "UNIFIED_", "MODEL_AUDIT_")):
            del env[k]
    env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "VECLIB_MAXIMUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                "TMPDIR": str(output.parent / "tmp")})
    Path(env["TMPDIR"]).mkdir(exist_ok=True)
    if extra_env:
        env.update(extra_env)
    started = time.monotonic()
    started_utc = dt.datetime.now(dt.timezone.utc).isoformat()
    status = "failed"
    returncode = None
    resources = output.with_suffix(".resources.txt")
    executed = (["/usr/bin/time", "-v", "-o", str(resources)] + argv
                if Path("/usr/bin/time").is_file() else argv)
    with output.open("w") as log:
        proc = subprocess.Popen(executed, cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            proc.wait(timeout=timeout)
            returncode = proc.returncode
            status = "passed" if returncode == 0 else "failed"
        except subprocess.TimeoutExpired:
            status = "time_limit_incomplete"
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    peak_kib = None
    if resources.exists():
        for line in resources.read_text().splitlines():
            if "Maximum resident set size (kbytes):" in line:
                peak_kib = int(line.rsplit(":", 1)[1].strip())
    return {"command": argv, "executed_command": executed, "cwd": str(REPO), "status": status,
            "started_utc": started_utc, "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "returncode": returncode, "elapsed_seconds": time.monotonic() - started,
            "peak_resident_kib": peak_kib, "resources": str(resources),
            "log": str(output), "log_sha256": digest(output)}


def article_snapshot(cfg):
    root = Path(cfg["source_article"])
    names = ["wileyNJD-APA.tex", "appendices.tex", "wileyNJD-APA.pdf",
             "artifacts/he2_publication_freeze/he2_bayesian_publication_manifest.csv"]
    return {name: digest(root / name) for name in names if (root / name).is_file()}


def inventory(cfg, out):
    paths = set()
    for pattern in ["R/unified/families/ndlm_main/*", "R/unified/families/ndlm_univar/*",
                    "R/model_audit/*", "tests/testthat/test_model_audit*.R", "docs/model_audit/*",
                    "config/model_audit/*", "scripts/run_model_audit*", "R/environmetrics/02_helpers_core.R",
                    "R/environmetrics/40_figures*.R", "R/unified/stages/stage_fit.R",
                    "OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W*.r"]:
        paths.update(p for p in REPO.glob(pattern) if p.is_file())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    write_json(out / "source_manifest.json", {"commit": commit,
        "working_tree_status": subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True),
        "files": {str(p.relative_to(REPO)): digest(p) for p in sorted(paths)},
        "article": article_snapshot(cfg)})
    models = []
    for likelihood in ["N", "AL", "exAL"]:
        for structure in ["U-T1", "M-T0", "M-T1"]:
            if likelihood == "N":
                code = "R/unified/families/ndlm_univar/03_filter_forecast_fit.R" if structure == "U-T1" else "R/unified/families/ndlm_main/08_vb_cavi_exact.R"
                theory = "docs/model_audit/gaussian_theory.tex"
            else:
                code = "OptimalModelSLexAL.r" if structure == "U-T1" else ("DISC_Optimal_Synth_Ranges_W.r" if structure == "M-T0" else "DISC_Optimal_Synth_Ranges_W_transfer_forecast.r")
                theory = "/data/muscat_data/jaguir26/" + ("univ-exDQLM---Ensemble/main.tex" if structure == "U-T1" else "exDQLM---Ensemble/main.tex")
            models.append({"model": f"{likelihood}-{structure}", "code": code, "theory": theory,
                           "inference": "conjugate" if likelihood == "N" and structure == "U-T1" else "variational"})
    write_json(out / "model_register.json", models)


def implementation_digest():
    paths = []
    for pattern in ["R/unified/families/ndlm*/*", "R/model_audit/*.R",
                    "R/environmetrics/02_helpers_core.R", "R/environmetrics/40_figures*.R",
                    "R/unified/stages/stage_fit.R", "tests/testthat/test_model_audit*.R",
                    "OptimalModelSLexAL.r", "DISC_Optimal_Synth_Ranges_W*.r",
                    "scripts/run_model_audit*", "config/model_audit/*.json"]:
        paths.extend(p for p in REPO.glob(pattern) if p.is_file())
    data = {str(p.relative_to(REPO)): digest(p) for p in sorted(set(paths))}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def rows(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f))


def save_csv(path, records, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(records)


def prepare_inputs(cfg, out):
    """Restrict dates before numerical use, rebuild lags strictly inside subset."""
    bundle = Path(cfg["source_input_bundle"])
    publication = rows(Path(cfg["source_article"]) / "artifacts/he2_publication_freeze/he2_bayesian_publication_manifest.csv")
    terminal_bundle = bundle / "stable_inputs/site=11160500" / f'cutoff_date={cfg["terminal_origin"]}' / "run_id=20260510_publication_shared_r01"
    lower, upper = cfg["observation_start"], cfg["observation_end"]
    all_obs = {r["Date"]: r for r in rows(terminal_bundle / "retros.csv") if lower <= r["Date"] <= upper}
    summaries = []
    for origin, name in [(cfg["scored_origin"], "inputs"), (cfg["terminal_origin"], "terminal_inputs")]:
        cutoff_key = origin.replace("-", "")
        source_row = next(r for r in publication if r["cutoff"] == cutoff_key and r["family"] == "ndlm_main_keep")
        source_features = Path(source_row["artifact_run_root"]) / "inputs/shared/covariates/covariate_features.csv"
        final_date = origin if name == "terminal_inputs" else (dt.date.fromisoformat(origin) + dt.timedelta(days=cfg["forecast_horizon"])).isoformat()
        assert final_date <= upper
        features = [r for r in rows(source_features) if lower <= r["date"] <= final_date]
        base = {r["date"]: {k: float(r[k]) for k in ["PPT", "SOIL", "PCA"]} for r in features}
        derived = []
        for date in sorted(base):
            lag_dates = [(dt.date.fromisoformat(date) - dt.timedelta(days=k)).isoformat() for k in (1, 2, 3)]
            if any(d not in base for d in lag_dates):
                continue
            z = base[date]
            r = {"date": date, **z, "PPT_sq": z["PPT"] ** 2,
                 "SOIL_sq": z["SOIL"] ** 2, "PPT_x_SOIL": z["PPT"] * z["SOIL"]}
            for col in ["PPT", "SOIL"]:
                for k, d in enumerate(lag_dates, 1):
                    r[f"{col}_lag{k}"] = base[d][col]
            if not all(math.isfinite(v) for k, v in r.items() if k != "date"):
                raise ValueError(f"Nonfinite subset feature on {date}")
            derived.append(r)
        fit_dates = [r["date"] for r in derived if r["date"] <= origin]
        obs = [all_obs[d] for d in fit_dates]
        if not obs or any(not math.isfinite(float(r["USGS"])) for r in obs):
            raise ValueError("Missing gauge dates require an explicit time-grid decision")
        expected = (dt.date.fromisoformat(origin) - dt.date.fromisoformat(fit_dates[0])).days + 1
        assert len(obs) == expected and fit_dates[-1] == origin
        target = out / name
        save_csv(target / "retros.csv", obs, ["Date", "USGS", "GloFAS", "NWS3.0"])
        save_csv(target / "covariate_features.csv", derived, list(derived[0]))
        if name == "inputs":
            source = bundle / "stable_inputs/site=11160500" / f"cutoff_date={origin}" / "run_id=20260510_publication_shared_r01"
            for filename in ["nws_forecast.csv", "glofas_forecast.csv"]:
                forecast = [r for r in rows(source / filename) if origin < r["target_date"] <= final_date]
                assert forecast
                save_csv(target / filename, forecast, list(forecast[0]))
            verification = [all_obs[(dt.date.fromisoformat(origin) + dt.timedelta(days=k)).isoformat()]
                            for k in range(1, cfg["forecast_horizon"] + 1)]
            save_csv(target / "verification.csv", verification, ["Date", "USGS", "GloFAS", "NWS3.0"])
        summary = {"origin": origin, "path": str(target), "fit_start": fit_dates[0], "fit_end": origin,
                   "fit_rows": len(obs), "lag_warmup_days": 3, "verification_end": final_date,
                   "cold_start": True, "source_features_sha256": digest(source_features),
                   "files": {p.name: digest(p) for p in target.glob("*.csv")}}
        write_json(target / "manifest.json", summary)
        summaries.append(summary)
    write_json(out / "subset_manifest.json", summaries)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", type=Path, default=REPO / "config/model_audit/gaussian_20261205.json")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--phase", choices=["inventory", "tests", "synthetic", "real", "all"], default="all")
    args = ap.parse_args()
    cfg = json.loads(args.config.read_text())
    if not ("2010-01-01" <= cfg["observation_start"] <= cfg["scored_origin"] < cfg["observation_end"] <= "2022-12-25"):
        ap.error("Observation dates violate the authorized 2010..2022-12-25 audit subset")
    if cfg["terminal_origin"] != cfg["observation_end"]:
        ap.error("Terminal origin must equal the observation endpoint")
    if not (0 < cfg["discount_reference"] < 1 and 0 < cfg["discount_alternative"] < 1
            and 1 <= cfg["minimum_iterations"] <= cfg["max_iterations"]):
        ap.error("Invalid discounts or iteration limits")
    out = args.output.resolve()
    if out == REPO or Path(cfg["source_article"]) == out or Path(cfg["source_article"]) in out.parents:
        ap.error("Output must be a dedicated audit directory outside the article")
    if any((out / name).exists() for name in ["run_manifest.yaml", "resolved_config.yaml", "control", "runs"]):
        ap.error("Output resembles an existing fit campaign; choose a new audit directory")
    out.mkdir(parents=True, exist_ok=True)
    article_before = article_snapshot(cfg)
    inventory(cfg, out)
    write_json(out / "effective_config.json", cfg)
    manifest_path = out / "experiment_manifest.json"
    results = json.loads(manifest_path.read_text()) if manifest_path.exists() else []

    def run(label, argv, env=None):
        print(f"RUN {label}", flush=True)
        started_implementation = implementation_digest()
        attempt = 1 + sum(r.get("case") == label for r in results)
        result = command(argv, out / label / f"command.attempt_{attempt}.log", cfg["per_command_timeout_seconds"], env)
        result["case"] = label
        result["phase"] = args.phase
        result["implementation_sha256"] = started_implementation
        result["implementation_unchanged_at_completion"] = implementation_digest() == started_implementation
        if not result["implementation_unchanged_at_completion"]:
            result["status"] = "source_changed_incomplete"
        results.append(result)
        write_json(out / "experiment_manifest.json", results)
        print(f'{result["status"]} {label} ({result["elapsed_seconds"]:.1f}s)', flush=True)
        return result["status"] == "passed"

    if args.phase in ("tests", "all"):
        tested_implementation = implementation_digest()
        files = ["test_model_audit_gaussian_core.R", "test_model_audit_prediction.R",
                 "test_model_audit_export.R", "test_model_audit_quantile.R",
                 "test_ndlm_univar_wh_recursions.R", "test_ndlm_kalman_backend.R",
                 "test_ndlm_fitloop_contract.R", "test_ndlm_ragged_horizon_builder.R",
                 "test_ndlm_postcorrection_reaudit.R", "test_ndlm_save_state.R",
                 "test_ndlm_horizon_contract.R", "test_post_crps_tables.R"]
        for f in files:
            expression = ('x<-testthat::test_file(' + json.dumps("tests/testthat/" + f) +
                ',reporter="summary",stop_on_failure=TRUE);z<-as.data.frame(x);'
                'cc<-colSums(z[,c("failed","error","warning","skipped","passed")]);'
                'cat("AUDIT_COUNTS ",paste(names(cc),cc,sep="=",collapse=" "),"\\n",sep="");'
                'if(any(cc[c("failed","error","warning","skipped")]>0))'
                'stop("Audit requires all checks without failures, errors, warnings or skips")')
            if not run("tests/" + Path(f).stem, ["Rscript", "--vanilla", "-e", expression]):
                raise RuntimeError(f"Independent test gate failed: {f}; see experiment manifest")
        if not run("theory/compile", ["pdflatex", "-interaction=nonstopmode", "-halt-on-error",
                   f"-output-directory={out / 'theory/compile'}", "docs/model_audit/gaussian_theory.tex"]):
            raise RuntimeError("Standalone theory document did not compile")
        if implementation_digest() != tested_implementation:
            raise RuntimeError("Sources changed while tests ran; rerun the deterministic stage")
        write_json(out / "deterministic_gate.json", {"status": "passed", "config_sha256": digest(args.config),
                                                   "implementation_sha256": implementation_digest()})
    if args.phase in ("synthetic", "real") and not (out / "deterministic_gate.json").exists():
        ap.error("Run --phase tests with this output directory first")
    if args.phase in ("synthetic", "real"):
        gate = json.loads((out / "deterministic_gate.json").read_text())
        if gate.get("implementation_sha256") != implementation_digest() or gate.get("config_sha256") != digest(args.config):
            ap.error("Sources/configuration changed after tests; rerun the deterministic stage")
    if args.phase in ("synthetic", "all"):
        if not run("approximation/gaussian_scalar", ["Rscript", "--vanilla", "scripts/run_model_audit_approximation.R",
                   str(out / "approximation/gaussian_scalar/reference.json")]):
            raise RuntimeError("Independent Gaussian approximation benchmark failed")
        for rep in range(1, cfg["simulation_repetitions"] + 1):
            for model in ["N-U-T1", "N-M-T0", "N-M-T1"]:
                label = f"synthetic/rep_{rep}/{model}"
                if not run(label, ["Rscript", "--vanilla", "scripts/run_model_audit_study.R", str(args.config),
                                   "synthetic", str(out / label), model], {"MODEL_AUDIT_REPETITION": str(rep)}):
                    raise RuntimeError("Synthetic gate failed; dependent experiments not started")
        # One change at a time on the same generated data. Never choose a winner.
        for case, env in [("discount_alternative", {"MODEL_AUDIT_DISCOUNT_ALTERNATIVE": "1"}),
                          ("history_length_prior", {"MODEL_AUDIT_NATIVE_PRIOR": "1"})]:
            label = "sensitivity/" + case
            if not run(label, ["Rscript", "--vanilla", "scripts/run_model_audit_study.R", str(args.config),
                               "synthetic", str(out / label), "N-M-T1"], {"MODEL_AUDIT_REPETITION": "1", **env}):
                raise RuntimeError("Sensitivity experiment failed")
        cases = []
        for p in sorted((out / "synthetic").glob("rep_*/*/case_summary.json")):
            case = json.loads(p.read_text())
            consistency = case.get("state_factor_consistency") or {}
            residuals = [v for k, v in consistency.items() if k.endswith("max_relative") and isinstance(v, (int, float))]
            case["numerical_gate_passed"] = (case.get("converged") is True and
                all(math.isfinite(v) and v <= cfg["maximum_update_relative_residual"] for v in residuals))
            cases.append({k: case[k] for k in ["model", "converged", "iterations", "numerical_gate_passed"]})
        gate_passed = len(cases) == 3 * cfg["simulation_repetitions"] and all(c["numerical_gate_passed"] for c in cases)
        write_json(out / "synthetic_gate.json", {"status": "passed_exploratory" if gate_passed else "needs_numerical_diagnosis",
            "replications": cfg["simulation_repetitions"], "cases": cases,
            "implementation_sha256": implementation_digest(), "config_sha256": digest(args.config),
            "interpretation": "Numerical completion on these cases; not a calibration or approximation-equivalence guarantee"})
        if not gate_passed:
            raise RuntimeError("Synthetic numerical gate requires diagnosis; real-data fits not started")
    if args.phase in ("real", "all"):
        if not (out / "synthetic_gate.json").exists():
            ap.error("Complete synthetic stage before real data")
        gate = json.loads((out / "synthetic_gate.json").read_text())
        if (gate.get("status") != "passed_exploratory" or gate.get("implementation_sha256") != implementation_digest()
                or gate.get("config_sha256") != digest(args.config)):
            ap.error("Real-data stage requires matching successful synthetic numerical evidence")
        prepare_inputs(cfg, out)
        for model in ["N-U-T1", "N-M-T0", "N-M-T1"]:
            label = "real_" + model
            if not run(label, ["Rscript", "--vanilla", "scripts/run_model_audit_study.R", str(args.config),
                               "real", str(out / label), model]):
                raise RuntimeError("Bounded real-data case incomplete; inspect retained diagnostics")
        label = "terminal_filter"
        if not run(label, ["Rscript", "--vanilla", "scripts/run_model_audit_study.R", str(args.config),
                          "terminal", str(out / label), "N-U-T1"]):
            raise RuntimeError("Terminal historical filtering incomplete")
    if article_snapshot(cfg) != article_before:
        raise RuntimeError("Article preservation check failed")
    write_json(out / "article_preservation.json", {"unchanged": True, "files": article_before})
    # Capture final source content, including all authorized corrections.
    inventory(cfg, out)
    print(f"Audit phase {args.phase} finished; manifest: {out / 'experiment_manifest.json'}")


if __name__ == "__main__":
    main()
