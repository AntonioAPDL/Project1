#!/usr/bin/env python3
"""Prepare approval-pending quantile replacement records; never execute fits.

Only new external evidence directories are written.  This module deliberately
contains no model runner, package installer, authority writer, or approval bypass.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile

import yaml

import current_publication_authority as authority

ROOT = Path(__file__).resolve().parents[1]
PROBABILITIES = (.05, .20, .35, .50, .65, .80, .95)
FAMILY_MODELS = {
    "dqlm_univar_al": ("AL-U-T1", "U"),
    "dqlm_multivar_al_drop": ("AL-M-T0", "drop"),
    "dqlm_multivar_al_keep": ("AL-M-T1", "keep"),
    "exdqlm_univar": ("exAL-U-T1", "U"),
    "exdqlm_multivar_drop": ("exAL-M-T0", "drop"),
    "exdqlm_multivar_keep": ("exAL-M-T1", "keep"),
}
CRAN_FILES = (
    "DESCRIPTION", "NAMESPACE", "R/exal.R", "src/exAL.cpp",
    "R/exal_sigmagam_structured.R", "R/exal_inference_config.R",
    "R/exdqlmLDVB.R", "R/exdqlmTransferLDVB.R", "R/quantileSynthesis.R",
    "R/utils.R",
)
CHOICE_NAMES = (
    "scale_skewness_method", "AL_scale_factor", "lambda_transfer_persistence",
    "state_discounts", "forecast_discount_multipliers", "prior_c_multiplier",
    "epsilon_anchor_weight", "features", "feature_scaling", "climate_covariate",
    "prior_scale_skewness", "initialization", "transfer_timing", "forecast_evolution_covariance",
)
INPUT_FILES = {"retros/retros.csv", "forecasts/nws_forecast.csv", "forecasts/glofas_forecast.csv",
               "covariates/covariate_features.csv", "covariates/cov_01_PPT.csv",
               "covariates/cov_02_SOIL.csv", "covariates/cov_03_PCA.csv"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(Path(path).read_text())


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def file_record(path):
    p = Path(path).resolve()
    require(p.is_file(), f"Required evidence file missing: {p}")
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": sha256(p)}


def dump(path, value):
    # 'x' prevents accidental replacement, including a partially completed bundle.
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def inside(path, parent):
    p, q = Path(path).resolve(), Path(parent).resolve()
    return p == q or q in p.parents


def new_output(path, protected_roots):
    out = Path(path).resolve()
    require(not out.exists(), f"Output must be a new directory: {out}")
    for root in protected_roots:
        require(not inside(out, root), f"Output is inside protected root: {root}")
    return out


def validate_config(config):
    require(config.get("schema_version") == 1, "Unsupported preparation schema")
    require(config.get("mode") == "preparation_only", "Only preparation_only is supported")
    require(config.get("execution_permitted") is False, "Full-data execution is prohibited")
    require(config.get("approval_policy") == "explicit_user_approval_for_each_full_data_run",
            "Each full-data replacement run requires explicit user approval")
    require(config.get("authority_replacement_permitted") is False, "Authority replacement is prohibited")
    require(tuple(config.get("cutoffs", ())) == authority.CUTOFFS, "Require all five existing origins")
    require(tuple(config.get("probabilities", ())) == PROBABILITIES, "Require the seven article probabilities")
    require(tuple(config.get("families", ())) == tuple(FAMILY_MODELS), "Require all six quantile families")
    require(config.get("history_start") == "1987-05-29", "Full-history planning must start 1987-05-29")
    require(config.get("forecast_horizon_days") == 28, "Require the existing 28-day forecast horizon")
    choices = config.get("choices", {})
    require(set(choices) == set(CHOICE_NAMES), "Incomplete or unknown pending choice fields")
    require(choices["scale_skewness_method"].get("candidate_execution_scope") == "synthetic_opt_in_only",
            "structured_ig is opt-in for verified synthetic inputs only; full-data preparation never executes it")
    for key, choice in choices.items():
        require(choice.get("status") == "pending_user_discussion", f"Choice must remain pending: {key}")
        value = choice.get("value")
        if value is not None and choice.get("allowed_values"):
            require(value in choice["allowed_values"], f"Unsupported proposed value: {key}")
    for key in ("lambda_transfer_persistence", "prior_c_multiplier"):
        value = choices[key].get("value")
        if value is not None:
            require(isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value),
                    f"Require finite numeric proposed {key}")
            require(0 <= value <= 1 if key.startswith("lambda") else value > 0, f"Invalid proposed {key}")
    for key in ("state_discounts", "forecast_discount_multipliers"):
        value = choices[key].get("value")
        if value is not None:
            require(isinstance(value, dict) and value, f"Require a named proposed block: {key}")
            require(all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
                        and x > 0 and (x <= 1 if key == "state_discounts" else True)
                        for x in value.values()), f"Invalid proposed {key}")
    epsilon = choices["epsilon_anchor_weight"].get("value")
    if epsilon is not None:
        require(epsilon == "history_length" or
                (isinstance(epsilon, (int, float)) and not isinstance(epsilon, bool)
                 and math.isfinite(epsilon) and epsilon > 0), "epsilon must be positive or history_length")
    for rel in config.get("source_paths", []):
        p = PurePosixPath(rel)
        require(not p.is_absolute() and ".." not in p.parts, "Source paths must be repository-relative")
    study = config.get("development_validation")
    if study is not None:
        require(study.get("execution_permitted") is False and
                study.get("status") == "pending_specification_discussion" and
                study.get("each_full_history_confirmation_requires_explicit_user_approval") is True,
                "Validation planning cannot authorize a study or full-history confirmation")
    return config


def inspect_history(path, start, end, expected_rows):
    """Read dates/schema only; values are neither transformed nor used to fit."""
    expected_start, expected_end = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    expected_n = (expected_end - expected_start).days + 1
    require(expected_n == expected_rows, "Declared historical count differs from daily window")
    count = 0
    with Path(path).open(newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"Date", "USGS", "GloFAS", "NWS3.0"}
        require(required <= set(reader.fieldnames or ()), f"Historical response schema differs: {path}")
        for count, row in enumerate(reader, 1):
            expected = expected_start + dt.timedelta(days=count - 1)
            require(row["Date"][:10] == expected.isoformat(), f"Non-daily/mismatched history date at row {count}: {path}")
    require(count == expected_rows, f"Historical row count differs: {path}")
    return {"start": start, "end": end, "rows": count, "daily_unique": True,
            "columns": reader.fieldnames, "scope": "date_and_schema_scan_no_fit"}


def freeze_inputs(active, config):
    gate_path = active.config["proofs"]["input_equivalence"]["path"]
    gate = read_json(gate_path)
    require(gate.get("passed") is True and gate.get("numerical_tolerance", 1e-12) <= 1e-12,
            "Existing constructor-equivalence evidence is missing/too coarse")
    require(set(gate.get("cutoffs", {})) == set(config["cutoffs"]), "Input gate omits origins")
    files, histories, origins = {}, {}, {}
    for cutoff in config["cutoffs"]:
        item = gate["cutoffs"][cutoff]
        end = dt.datetime.strptime(cutoff, "%Y%m%d").date()
        n = (end - dt.date.fromisoformat(config["history_start"])).days + 1
        require((item["start"], item["end"], item["historical_rows"]) ==
                (config["history_start"], end.isoformat(), n), f"Input history differs: {cutoff}")
        require(item["forecast_start"] == (end + dt.timedelta(days=1)).isoformat() and
                item["forecast_end"] == (end + dt.timedelta(days=28)).isoformat(), f"Forecast dates differ: {cutoff}")
        require(set(item.get("source_inputs", {})) == set(authority.FAMILIES), f"Input inventory omits families: {cutoff}")
        for family, values in item["comparisons"].items():
            require(family in authority.GAUSSIAN and set(values) ==
                    {"response_max_abs_difference", "X_max_abs_difference", "X_future_max_abs_difference"} and
                    all(isinstance(v, (int, float)) and math.isfinite(v) and 0 <= v <= 1e-12 for v in values.values()),
                    f"Unresolved constructor-equivalence values: {cutoff}/{family}")
        refs = []
        for family, source in item["source_inputs"].items():
            shared = Path(source["shared_root"]).resolve()
            require(set(source["sha256"]) == INPUT_FILES, f"Incomplete shared-input inventory: {cutoff}/{family}")
            for relative, expected_hash in source["sha256"].items():
                rel = PurePosixPath(relative)
                require(not rel.is_absolute() and ".." not in rel.parts, "Unsafe shared-input relative path")
                path = (shared / relative).resolve()
                require(inside(path, shared), "Shared input escaped its declared root")
                if str(path) not in files:
                    record = file_record(path)
                    require(record["sha256"] == expected_hash, f"Frozen shared input changed: {path}")
                    files[str(path)] = record
                require(files[str(path)]["sha256"] == expected_hash, "Conflicting declared input hashes")
            retro = shared / "retros/retros.csv"
            if str(retro) not in histories:
                histories[str(retro)] = inspect_history(retro, config["history_start"], end.isoformat(), n)
            delta = source.get("response_max_abs_difference")
            require(isinstance(delta, (int, float)) and math.isfinite(delta) and 0 <= delta <= 1e-12,
                    f"Source response equivalence unresolved: {cutoff}/{family}")
            refs.append({"family": family, "run_id": source["run_id"], "shared_root": str(shared),
                         "response_max_abs_difference": delta})
        origins[cutoff] = {"start": config["history_start"], "end": end.isoformat(), "historical_rows": n,
                           "forecast_start": item["forecast_start"], "forecast_end": item["forecast_end"],
                           "feature_names": item["feature_names"], "sources": refs,
                           "constructor_comparisons": item["comparisons"]}
    return {"status": "verified_existing_inputs", "constructor_receipt": file_record(gate_path),
            "scope": "Recheck hashes, schemas and dates; retain existing actual-constructor numeric equivalence; no R execution",
            "origins": origins, "files": list(files.values()), "historical_date_scans": histories}


def planned_slots(rows, choices):
    lookup = {(r["cutoff"], r["family"]): r for r in rows}
    require(len(lookup) == len(rows) == 45 and set(lookup) ==
            {(c, f) for c in authority.CUTOFFS for f in authority.FAMILIES},
            "Current authority requires exactly 45 unique expected cells")
    slots = []
    for cutoff in authority.CUTOFFS:
        for family, (model, route) in FAMILY_MODELS.items():
            row = lookup[(cutoff, family)]
            for p in PROBABILITIES:
                slots.append({"slot_id": f"{model}/{cutoff}/q{round(100*p):02d}", "cutoff": cutoff,
                              "family": family, "model": model, "route": route, "probability": p,
                              "historical_run_id": row["run_id"], "historical_run_root": row["run_root"],
                              "historical_score_source": row["score_source"],
                              "status": "approval_pending_plan_only", "execution_permitted": False,
                              "explicit_approval_required_for_this_run": True, "approval_id": None,
                              "run_command": None, "proposed_choices": choices})
    require(len(slots) == len({s["slot_id"] for s in slots}) == 210, "Expected 210 distinct pending slots")
    return slots


def source_snapshot(repo, config):
    records = [file_record(repo / rel) for rel in config["source_paths"]]
    # Git is used only for identity, with no mutating subcommand.
    cp = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=normal", "--",
                             *config["source_paths"]], capture_output=True, text=True, check=False)
    return {"commit": cp.stdout.strip() if cp.returncode == 0 else None, "files": records,
            "selected_source_dirty": bool(status.stdout.strip()) if status.returncode == 0 else None,
            "selected_source_status": status.stdout.splitlines() if status.returncode == 0 else [],
            "scope": "Actual selected file bytes; commit alone does not assert a clean source tree"}


def dependency_snapshot(path):
    dep = read_json(path)
    selected = {}
    for name in ("dependency.exdqlm", "dependency.expint", "dependency.Rcpp", "dependency.truncnorm"):
        value = dep.get(name)
        require(isinstance(value, dict) and isinstance(value.get("sha256"), dict), f"Missing package identity: {name}")
        records = []
        for p, expected in value["sha256"].items():
            record = file_record(p)
            require(record["sha256"] == expected, f"Installed dependency drift: {p}")
            records.append(record)
        selected[name] = {"version": value["version"], "path": value["path"], "files": records}
    return {"receipt": file_record(path), "packages": selected, "scope": "Selected installed package bytes; no loading/installing"}


def selected_model_config(path, family):
    require(Path(path).stat().st_size <= 2 * 1024 * 1024, "Resolved configuration exceeds bounded reader limit")
    value = yaml.safe_load(Path(path).read_text()) or {}
    fitkey = "exdqlm_univar" if FAMILY_MODELS[family][1] == "U" else "exdqlm_multivar"
    # Explicit allowlist; unrelated environment/authentication settings are never dumped.
    return {"fit": {k: value.get("fit", {}).get(fitkey, {}).get(k) for k in ("legacy", "gamma_sigma")},
            "model": {k: value.get("models", {}).get(fitkey, {}).get(k)
                      for k in ("state_evolution", "prior", "seasonality", "structure", "transfer_function")}}


def prepare(repo, config_path, output, pointer_path=None):
    repo, config_path = Path(repo).resolve(), Path(config_path).resolve()
    config = validate_config(read_json(config_path))
    pointer = Path(pointer_path).resolve() if pointer_path else repo / config["authority_pointer"]
    active = authority.load_current_authority(repo, deep=False, pointer_path=pointer)
    require(active is not None, "An active verified current authority is required")
    protected_roots = [repo, active.config["article_root"]]
    protected_roots += [r["run_root"] for r in active.rows]
    out = new_output(output, protected_roots)
    inputs = freeze_inputs(active, config)
    dependencies = dependency_snapshot(config["dependency_identity_receipt"])
    for value in dependencies["packages"].values():
        require(not inside(out, value["path"]), "Output is inside an installed package")
    sources = source_snapshot(repo, config)
    slots = planned_slots(active.rows, config["choices"])
    protected = {str(p): file_record(p) for p in (pointer, active.manifest_path, config_path)}
    for proof in active.config["proofs"].values():
        protected[proof["path"]] = file_record(proof["path"])
    configs = []
    for row in active.rows:
        for key in ("score_source", "resolved_config_path"):
            p = row.get(key)
            if p:
                protected[p] = file_record(p)
        if row["family"] in FAMILY_MODELS:
            p = row["resolved_config_path"]
            configs.append({"cutoff": row["cutoff"], "family": row["family"],
                            "configuration": file_record(p), "selected_model_fields": selected_model_config(p, row["family"])})
    archive = read_json(active.config["proofs"]["fit_archive"]["path"])
    retained = [{"run_id": rid, "source": x["source"], "archived_copy": x["archived_copy"],
                 "recorded_sha256": x["sha256"], "recorded_bytes": x["bytes"],
                 "scope": "Existing hash-verified Gaussian archive proof; no redundant full-fit read"}
                for rid, x in archive["fits"].items()]
    # Sources/packages/inputs are themselves protected from drift by verify.
    for record in sources["files"] + inputs["files"] + [dependencies["receipt"]]:
        protected[record["path"]] = record
    for value in dependencies["packages"].values():
        for record in value["files"]:
            protected[record["path"]] = record
    review_path = Path(config["cran_review_directory"]) / "source_review.json"
    review = file_record(review_path) if review_path.is_file() else {"path": str(review_path), "status": "pending_source_review"}
    if review_path.is_file():
        review_data = read_json(review_path)
        require(review_data.get("version") == config["cran"]["version"] and
                review_data.get("tarball", {}).get("sha256") == config["cran"]["sha256"], "CRAN review identity differs")
        protected[review["path"]] = review
    out.mkdir(parents=True, exist_ok=False)
    dump(out / "input_metadata.json", inputs)
    dump(out / "source_identity.json", sources)
    dump(out / "package_identity.json", dependencies)
    dump(out / "historical_model_settings.json", configs)
    dump(out / "protected_files.json", list(protected.values()))
    dump(out / "retained_gaussian_fit_metadata.json", retained)
    dump(out / "pending_slots.json", slots)
    with (out / "pending_slots.csv").open("x", newline="") as stream:
        fields = ("slot_id", "model", "family", "route", "cutoff", "probability", "historical_run_id",
                  "status", "execution_permitted", "explicit_approval_required_for_this_run", "approval_id", "run_command")
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader(); writer.writerows(slots)
    dump(out / "pending_choices.json", config["choices"])
    dump(out / "validation_protocol.json", config.get("development_validation", {
        "status": "pending_specification_discussion", "execution_permitted": False}))
    report = {"schema_version": 1, "kind": "quantile_replacement_preparation", "status": "approval_pending_plan_only",
              "execution_permitted": False, "authority_replacement_permitted": False,
              "approval_policy": config["approval_policy"], "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "authority_pointer": file_record(pointer), "authority_manifest": file_record(active.manifest_path),
              "source_commit": sources["commit"], "slot_count": len(slots), "existing_authority_rows": len(active.rows),
              "gaussian_rows_retained": 15, "quantile_rows_retained": 30, "cran_review": review,
              "scientific_decisions_pending": list(config["choices"]),
              "scope": "No R, fit, sampling, package installation, deletion, promotion or authority replacement is executed",
              "files": {p.name: sha256(p) for p in sorted(out.iterdir()) if p.is_file()}}
    dump(out / "preparation_manifest.json", report)
    verify(out)
    return report


def verify(bundle):
    bundle = Path(bundle).resolve()
    manifest = read_json(bundle / "preparation_manifest.json")
    require(manifest.get("execution_permitted") is False and manifest.get("authority_replacement_permitted") is False,
            "Preparation cannot grant execution/replacement permission")
    expected = set(manifest["files"]) | {"preparation_manifest.json"}
    require({p.name for p in bundle.iterdir()} == expected, "Preparation inventory changed")
    for relative, expected_hash in manifest["files"].items():
        p = bundle / relative
        require(p.is_file() and sha256(p) == expected_hash, f"Prepared evidence changed: {relative}")
    protected = read_json(bundle / "protected_files.json")
    for record in protected:
        p = Path(record["path"])
        require(p.is_file() and p.stat().st_size == record["bytes"] and sha256(p) == record["sha256"],
                f"Protected evidence drift: {p}")
    slots = read_json(bundle / "pending_slots.json")
    require(len(slots) == len({s["slot_id"] for s in slots}) == 210 and
            {(s["cutoff"], s["family"], s["probability"]) for s in slots} ==
            {(c, f, p) for c in authority.CUTOFFS for f in FAMILY_MODELS for p in PROBABILITIES} and
            all(s.get("status") == "approval_pending_plan_only" and s.get("execution_permitted") is False and
            s.get("approval_id") is None and s.get("run_command") is None and
            s.get("explicit_approval_required_for_this_run") is True for s in slots),
            "Every full-data run must remain separately approval pending")
    return {"status": "verified_preparation_only", "slots": len(slots), "protected_files": len(protected),
            "execution_permitted": False}


def cran_source_findings(texts):
    """Static contract/risk observations, never claims of numerical validation."""
    cpp = texts["src/exAL.cpp"]
    structured = texts["R/exal_sigmagam_structured.R"]
    dynamic = texts["R/exdqlmLDVB.R"]
    checks = {
        "exports_distribution_API": all(f"export({name})" in texts["NAMESPACE"]
                                        for name in ("dexal", "pexal", "qexal", "rexal", "get_gamma_bounds")),
        "stable_gamma_bound_log_normal_CDF": "R::pnorm5(-x, 0.0, 1.0, 1, 1)" in cpp,
        "structured_default_present": 'factorization = "structured"' in texts["R/exal_inference_config.R"],
        "structured_return_consumed_by_dynamic_driver": "return(structured)" in dynamic and
            "new.gamsig.out <- update_gamma_sigma(" in dynamic and "gs$E.prior.sig.gam + gs$entrop" in dynamic,
        "structured_draw_selector_present": '.exal_sigmagam_structured_sample(' in dynamic,
    }
    qblock = cpp[cpp.index("double qexal("):]
    patterns = {
        "qexal_log_probability_validation_order": qblock.index("if (prob <= 0 || prob >= 1)") < qblock.index("std::exp(prob)"),
        "qexal_fixed_five_scale_bracket": "double L = mu - 5 * sigma, U = mu + 5 * sigma" in cpp,
        "ordinary_density_then_log": "log_ ? std::log(density) : density" in cpp,
        "CDF_upper_tail_subtraction": "cdf_value = 1.0 - cdf_value" in cpp,
        "small_positive_psi_IG_switch": "if (psi <= eps)" in structured,
        "Bessel_floor_and_order_finite_differences": "pmax(besselK(" in structured and "(logK(k + h) - logK(k - h)) / (2 * h)" in structured,
        "invalid_grid_nodes_removed_and_renormalized": "eta_grid <- eta_grid[finite]" in structured and "eta_grid <- eta_grid[valid_mom]" in structured,
        "synthesis_exact_interior_knots_excluded": "grid_u > taus[i] & grid_u < taus[i + 1L]" in texts["R/quantileSynthesis.R"],
    }
    require(all(checks.values()), "Pinned source API/driver observations differ; review manually")
    require(all(patterns.values()), "Pinned source risk patterns differ; review manually")
    return {"scope": "source_only_no_numeric_execution", "confirmed_source_contracts": checks,
            "source_risk_patterns_present": patterns,
            "comparison_with_local_candidate": {
                "shared": "Original-v structured q(gamma)q(sigma|gamma), coupled coefficients and conditional GIG",
                "CRAN_has_more_integration": "Dynamic/static consumer and nodal-gamma/conditional-GIG draw paths exist",
                "local_numeric_controls_not_found_in_CRAN_helper": ["strict psi==0 IG limit", "large-order centered GIG fallback",
                    "separate tilted numerator tail integration", "independent logmass crosscheck", "split native gamma refinement gate",
                    "aggregate Gram PSD admission", "explicit separate integration/prior support fields"],
                "model_scope": "CRAN dynamic response is univariate; transfer covariates do not implement this project's ragged multisource/member model",
                "decision": "Reference/adopt selected helpers only after mapping and bounded checks; no automatic inference replacement"}}


def review_cran(config_path, tarball, output, repo=ROOT):
    config = validate_config(read_json(config_path))
    tarball = Path(tarball).resolve()
    pin = config["cran"]
    require(sha256(tarball) == pin["sha256"], "CRAN tarball does not match the reviewed pin")
    protected_roots = [repo]
    pointer = Path(repo) / config["authority_pointer"]
    if pointer.is_file():
        active_pointer = read_json(pointer)
        protected_roots += [active_pointer[k] for k in ("article_root", "campaign_root") if active_pointer.get(k)]
    dep_path = Path(config["dependency_identity_receipt"])
    if dep_path.is_file():
        protected_roots += [x["path"] for x in read_json(dep_path).values() if isinstance(x, dict) and x.get("path")]
    out = new_output(output, protected_roots)
    texts, raw = {}, {}
    with tarfile.open(tarball, "r:gz") as archive:
        members = archive.getmembers()
        require(len(members) < 1000 and sum(m.size for m in members) < 20 * 1024 * 1024, "Unbounded CRAN archive")
        for member in members:
            p = PurePosixPath(member.name)
            require(not p.is_absolute() and ".." not in p.parts and not member.issym() and not member.islnk(), "Unsafe source archive")
        for relative in CRAN_FILES:
            member = archive.getmember("exdqlm/" + relative)
            require(member.isfile() and member.size < 2 * 1024 * 1024, "Unexpected CRAN source member")
            raw[relative] = archive.extractfile(member).read()
            texts[relative] = raw[relative].decode()
    require(f"Version: {pin['version']}\n" in texts["DESCRIPTION"] and
            f"Date/Publication: {pin['publication_utc']}\n" in texts["DESCRIPTION"], "CRAN DESCRIPTION identity differs")
    findings = cran_source_findings(texts)
    out.mkdir(parents=True, exist_ok=False)
    copied = out / tarball.name
    shutil.copyfile(tarball, copied)
    files = []
    for relative, data in raw.items():
        target = out / "source" / "exdqlm" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        files.append(file_record(target))
    report = {"schema_version": 1, "kind": "CRAN_source_only_comparison", "version": pin["version"],
              "publication_utc": pin["publication_utc"], "official_source_url": pin["url"],
              "tarball": file_record(copied), "source_files": files, "findings": findings,
              "global_installation_performed": False, "numeric_execution_performed": False}
    dump(out / "source_review.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("prepare", help="Freeze metadata and write 210 approval-pending plans only")
    prep.add_argument("--repo-root", type=Path, default=ROOT)
    prep.add_argument("--config", type=Path, default=ROOT / "config/quantile_replacement_preparation.json")
    prep.add_argument("--output-dir", type=Path, required=True)
    prep.add_argument("--authority-pointer", type=Path)
    check = commands.add_parser("verify", help="Read-only integrity check of an existing preparation")
    check.add_argument("--bundle", type=Path, required=True)
    cran = commands.add_parser("review-cran", help="Archive/review pinned CRAN source; no installation/execution")
    cran.add_argument("--config", type=Path, default=ROOT / "config/quantile_replacement_preparation.json")
    cran.add_argument("--tarball", type=Path, required=True)
    cran.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.action == "prepare":
        result = prepare(args.repo_root, args.config, args.output_dir, args.authority_pointer)
    elif args.action == "verify":
        result = verify(args.bundle)
    else:
        result = review_cran(args.config, args.tarball, args.output_dir)
    print(json.dumps({k: result[k] for k in ("status", "slot_count", "slots", "version", "execution_permitted") if k in result}, sort_keys=True))


if __name__ == "__main__":
    main()
