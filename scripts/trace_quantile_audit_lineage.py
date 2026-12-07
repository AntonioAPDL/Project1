#!/usr/bin/env python3
"""Read-only historical R-source/configuration links for the quantile audit.

No fitted object is deserialized and no historical source is executed. Declared
commits, dirty flags, textual source patterns and per-q config patches remain
separate from claims about actual historical function/native origins.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROBS = (.05, .20, .35, .50, .65, .80, .95)


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


def file_record(path):
    path = Path(path)
    if not path.is_file():
        return {"path": str(path), "exists": False}
    data = path.read_bytes()
    return {"path": str(path), "exists": True, "bytes": len(data), "sha256": sha_bytes(data)}


def small_yaml(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        return None
    return yaml.safe_load(path.read_text())


def deep_merge(base, patch):
    out = dict(base)
    for key, value in patch.items():
        if isinstance(out.get(key), dict) and isinstance(value, dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def policy_at(fit, prob):
    policy = dict(fit.get("gamma_sigma", {}))
    overrides = policy.pop("quantile_overrides", {}) or {}
    pct = round(prob * 100)
    keys = list(dict.fromkeys((f"q={pct:02d}", f"q{pct}", f"{prob:.2f}",
                              f"{prob:.2f}".rstrip("0").rstrip("."), str(prob), str(pct))))
    for key in keys:
        if isinstance(overrides.get(key), dict):
            return {"matched_key": key, "patch": overrides[key],
                    "declared_merged_policy": deep_merge(policy, overrides[key])}
    return {"matched_key": None, "patch": None, "declared_merged_policy": policy}


def source_patterns(text):
    active = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    return {
        "drop_T_forecast_slices": active.count("(T+1):(T+k_forecast)"),
        "U_mixed_state_objective": "y[,]^2-2*y[,]*cur.theta.out$exps[,]+new.theta.out$exps2[,]" in active,
        "unweighted_M_T_size": bool(re.search(r"T_size\s*<-\s*c\(TT,\s*\(TT\s*\+\s*ranges\)\)", active)),
        "M_2_to_J_forecast_loops": len(re.findall(r"for\s*\(j\s+in\s+2:J\)", active)),
        "obsolete_sts_entropy_fields": active.count("new.sts.out$E.tot.entrop"),
        "obsolete_gamsig_entropy_fields": active.count("new.gamsig.out$E.sig.gam.entrop"),
        "V_sigma_call_arguments": active.count("cur.gamsig.out$V.sigma"),
        "native_exal_seed_setter_call": bool(re.search(r"(?m)^\s*set_sampling_exal_seed\(", active)),
        "native_truncnorm_seed_setter_call": bool(re.search(r"(?m)^\s*set_sampling_truncnorm_seed\(", active)),
        "absolute_sourceCpp_paths": re.findall(r"Rcpp::sourceCpp\(['\"](/[^'\"]+)['\"]\)", active),
    }


def lineage_links(value, prefix=""):
    out = []
    if isinstance(value, dict):
        for key, child in value.items():
            name = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(child, (str, int, float, bool)) and any(token in str(key).lower()
                    for token in ("source_run", "source_config", "selected_config", "campaign_lineage", "replacement", "reused_external")):
                out.append({"key": name, "value": child})
            if isinstance(child, (dict, list)):
                out.extend(lineage_links(child, name))
    elif isinstance(value, list):
        for i, child in enumerate(value):
            if isinstance(child, (dict, list)):
                out.extend(lineage_links(child, f"{prefix}[{i}]"))
    return out


def trace(runtime):
    register = runtime / "inventory/model_register.csv"
    effective_path = runtime / "inventory/effective_configs.json"
    models = list(csv.DictReader(register.open()))
    effective = json.loads(effective_path.read_text())
    snapshots = {}
    output = []
    for model in models:
        run = Path(model["artifact_run_root"])
        manifest_path = run / "run_manifest.yaml"
        manifest = small_yaml(manifest_path) or {}
        config = small_yaml(model["config"]) or {}
        git = manifest.get("git", {})
        commit = git.get("commit")
        identity = (commit, model["current_source"])
        if identity not in snapshots:
            cp = subprocess.run(["git", "show", f"{commit}:{model['current_source']}"],
                                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            snapshots[identity] = {
                "declared_commit": commit, "path": model["current_source"], "available": cp.returncode == 0,
                "blob_sha256": sha_bytes(cp.stdout) if cp.returncode == 0 else None,
                "textual_patterns_not_execution": source_patterns(cp.stdout.decode()) if cp.returncode == 0 else None,
                "lookup_error": cp.stderr.decode().strip() if cp.returncode else None,
            }
        fitkey = "exdqlm_univar" if model["route"] == "U" else "exdqlm_multivar"
        fit = config.get("fit", {}).get(fitkey, {})
        probabilities = config.get("fit", {}).get("quantiles", [])
        if tuple(map(float, probabilities)) != PROBS:
            raise ValueError(f"Unexpected authority grid in {model['config']}")
        slots = []
        for prob in PROBS:
            q = round(100 * prob)
            q_token = f"q={q:02d}"
            # Files and paths are evidence of this run's declared outputs, not
            # proof that a copied/overlaid factor originated in this run.
            artifacts = [a for a in manifest.get("artifacts", []) if q_token in a.get("path", "")]
            fitlogs = sorted((run / "fit").glob(f"**/{q_token}/logs/*.log")) if (run / "fit").exists() else []
            rdata_links = [a for a in artifacts if a.get("path", "").lower().endswith((".rdata", ".rda", ".rds"))]
            slots.append({
                "slot_id": f"{model['model']}/{model['cutoff']}/q{q:02d}", "probability": prob,
                "declared_inference_root": str(run), "declared_manifest_commit": commit,
                "manifest_dirty": git.get("dirty"), "configuration_policy": policy_at(fit, prob),
                "declared_artifact_count": len(artifacts), "declared_fit_object_links": rdata_links,
                "small_fit_logs": [file_record(p) for p in fitlogs if p.stat().st_size < 2*1024*1024],
                "constituent_origin_status": "declared_run_link_only_no_independent_per_quantile_factor_provenance",
            })
        family_status = manifest.get("families", {}).get(fitkey, {})
        output.append({**model, "manifest": file_record(manifest_path), "manifest_git": git,
                       "stage_fit": manifest.get("stages", {}).get("fit"),
                       "stage_post": manifest.get("stages", {}).get("post"), "manifest_family": family_status,
                       "configuration_links": lineage_links(config), "slots": slots,
                       "effective_config_inventory_sha256": effective.get(model["run_id"], {}).get("config_sha256"),
                       "historical_source_status": "declared_commit_has_unrecorded_dirty_changes" if git.get("dirty")
                            else "declared_clean_R_commit_native_and_package_resolution_unproven"})
    return {"schema_version": 1, "kind": "read_only_quantile_historical_lineage",
            "inputs": [file_record(register), file_record(effective_path)],
            "summary": {"model_origin_rows": len(output), "probability_slots": sum(len(r["slots"]) for r in output),
                        "declared_dirty_model_rows": sum(bool(r["manifest_git"].get("dirty")) for r in output),
                        "source_snapshots": len(snapshots),
                        "declared_commits": dict(collections.Counter(str(r["manifest_git"].get("commit")) for r in output))},
            "source_snapshots": list(snapshots.values()), "models": output,
            "limits": ["No source, fitted object or package is executed or deserialized.",
                       "Git clean/dirty is a declared historical manifest value; committed R patterns are not runtime proof.",
                       "The Python policy merge is a trace of declared YAML only, not certification of actual R consumers.",
                       "Absolute native paths, missing historical loaded-package records, per-q copies and dirty changes require further evidence.",
                       "A run name containing partial/q50repair does not itself establish a partial constituent replacement."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    runtime = args.runtime.resolve()
    output = args.output or runtime / "inventory/historical_lineage.json"
    if output.exists():
        parser.error("Refusing to replace existing historical lineage evidence")
    result = trace(runtime)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], sort_keys=True))
    print(output)


if __name__ == "__main__":
    main()
