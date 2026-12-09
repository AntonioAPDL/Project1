#!/usr/bin/env python3
"""Replay the finite synthetic model-consumer closeout; never launch work.

This verifies retained evidence, not source eligibility or posterior accuracy.
Earlier failed/superseded reports are preserved and explicitly not selected as
passing evidence. The live GEFS observation is a dated snapshot only.
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import shutil
import subprocess
import xml.etree.ElementTree as ET


VARIANTS = {f"{family}-{structure}" for family in ("N", "AL", "exAL")
            for structure in ("U-T1", "M-T0", "M-T1")}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(pathlib.Path(path).read_text())


def identity(path):
    path = pathlib.Path(path).resolve(strict=True)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return {"path": str(path), "bytes": path.stat().st_size,
            "sha256": digest.hexdigest()}


def check_ref(ref):
    actual = identity(ref["path"])
    require(actual["sha256"] == ref["sha256"], f"Changed evidence: {ref['path']}")
    if "bytes" in ref:
        require(actual["bytes"] == ref["bytes"], f"Changed length: {ref['path']}")
    return actual


def check_xml(path):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    require(cases and not any(list(root.iter(tag)) for tag in ("failure", "error", "skipped")),
            f"Nonpassing selected tests: {path}")
    return {"identity": identity(path), "expectations_or_python_cases": len(cases),
            "distinct_test_blocks": len({(x.get("classname"), x.get("name")) for x in cases})}


def check_quantile_stage(runtime, repo, stage, attempt, fits):
    base = runtime / "quantile"
    path = base / f"{stage}_evidence.{attempt}.json"
    report = read(path)
    rows = report["rows"]
    ids = [x["id"] for x in rows]
    require(len(ids) == len(set(ids)), f"Duplicate quantile evidence IDs: {stage}")
    require(report["stage"] == stage and report["real_data_fits"] == 0
            and report["source_adopted"] is False and report["convergence_claim"] is False,
            f"Unexpected quantile scope: {stage}")
    require(rows[-1]["id"] == "stage_complete" and all(x["status"] == "pass" for x in rows),
            f"Incomplete quantile stage: {stage}")
    fit_rows = [x for x in rows if isinstance(x.get("metric"), dict)
                and x["metric"].get("iterations") == 4]
    require(len(fit_rows) == fits, f"Unexpected actual fit count: {stage}")
    frozen = base / f"{stage}_source_freeze.{attempt}"
    source_map = next(x["metric"] for x in rows if x["id"] == "execution_source_identity")
    require(isinstance(source_map, dict) and source_map, "Missing executed source mapping")
    frozen_identity = frozen / "identity.json"
    if stage == "components":
        # This earlier native component capture binds its source map directly
        # in the stage report. Its individually hashed copies were preserved
        # before later orchestration edits; no contemporaneous identity.json
        # was written. Do not manufacture one retrospectively.
        frozen_ref = {"kind": "source_map_bound_in_stage_report"}
    else:
        require(read(frozen_identity)["source_hashes"] == source_map,
                "Frozen identity and executed-source receipt disagree")
        frozen_ref = identity(frozen_identity)
    historical_sources = []
    for relative, digest in source_map.items():
        require(identity(frozen / relative)["sha256"] == digest,
                f"Executed source snapshot changed: {stage}/{relative}")
        if identity(repo / relative)["sha256"] != digest:
            historical_sources.append(relative)
    # The final campaign must bind the code being integrated. Earlier probe
    # snapshots can precede explicitly documented orchestration/guard changes.
    require(stage not in ("guard", "campaign") or not historical_sources,
            "Final guard/campaign sources differ from current code")
    quantile_variants = VARIANTS - {x for x in VARIANTS if x.startswith("N-")}
    if stage == "probe":
        require({x for x in ids if x.startswith("complete_input_parity_")} ==
                {f"complete_input_parity_{v}" for v in quantile_variants}
                and {x for x in ids if x.startswith("missing_actual_driver_")} ==
                {f"missing_actual_driver_{v}" for v in quantile_variants},
                "Missing representative parity/mask coverage")
    if stage == "campaign":
        require({x for x in ids if x.endswith("_forecast_cube")} ==
                {f"{v}_forecast_cube" for v in quantile_variants},
                "Missing seven-constituent forecast groups")
    if stage == "guard":
        require("observed_history_diagnostics" in ids
                and fit_rows[0]["id"] == "exAL_M_T1_50_missing_mask_observed_diagnostics_r01",
                "Missing exact post-correction masked diagnostic fit")
    return {"identity": identity(path), "actual_fits": fits,
            "frozen_identity": frozen_ref,
            "executed_snapshot_sources": len(source_map),
            "earlier_source_versions": historical_sources}


def assess(repo, runtime, main_repo):
    baseline = read(runtime / "preservation_baseline.json")
    protected = [check_ref(x) for x in baseline["protected"]]
    require(len(protected) == 18, "Unexpected preservation baseline")
    article = main_repo / "Evironmetrics----Corrected-3"
    article_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=article, text=True).strip()
    require(article_head == "b4a0b1f073dfb8658160ca4d98b8d29644b5c701", "Article revision changed")
    require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=article, text=True).strip(),
            "Article working tree changed")
    tests = {label: check_xml(runtime / relative) for label, relative in {
        "common_R": "common_checks/tests.r01.xml",
        "gaussian_R": "gaussian_checks/tests.r04.xml",
        "quantile_R": "quantile_unit.final.xml",
        "gig_budget_R": "quantile_absolute_budget_tests.r01.xml",
        "quantile_prior_math_R": "quantile_math_regression.r02.xml",
        "source_python": "source_parent_recovery/final_capture_checks.r03.xml",
    }.items()}
    gaussian = {}
    for name, expected in (("gaussian_actual_r02", 6), ("gaussian_masked_r01", 3)):
        path = runtime / name / "assessment.json"
        x = read(path)
        require(x["status"] == "PASS" and x["total_actual_fits"] == expected
                and x["source_adopted"] is False and x["full_data_models"] == 0,
                f"Unexpected Gaussian evidence: {name}")
        require(set(x["rows"]) == {v for v in VARIANTS if v.startswith("N-")},
                "Missing Gaussian variant coverage")
        for ref in x["source_refs"]:
            check_ref(ref)
        for row in x["rows"].values():
            require(row["status"] == "PASS", "Gaussian variant did not pass")
            check_ref(row["native_rds"])
            if name == "gaussian_actual_r02":
                parity = row["complete_data_native_parity"]
                require(isinstance(parity, dict) and parity and
                        all(value is True for value in parity.values()),
                        "Gaussian complete-data parity failed or absent")
        gaussian[name] = {"identity": identity(path), "actual_fits": expected}
    quantile = {stage: check_quantile_stage(runtime, repo, stage, attempt, fits)
                for stage, attempt, fits in (("components", "r01", 0),
                                            ("probe", "r04", 18),
                                            ("guard", "r01", 1),
                                            ("campaign", "r01", 42))}
    math_path = runtime / "quantile_absolute_budget_verification.r01.json"
    math = read(math_path)
    require(math["strict_factor_accepted"] is True and math["N"] == 1476
            and math["prior_and_support_unchanged"] is True
            and math["reference_override_used"] is False
            and math["new_max_active_crosscheck"] <= 1e-7
            and math["max_moment_relative_difference_from_old_128"] < 1e-9,
            "Strict GIG correction not qualified")
    for ref in math["source_refs"]:
        check_ref(ref)
    compact_path = runtime / "compact_all9_r03" / "assessment.json"
    compact = read(compact_path)
    require(compact["status"] == "PASS" and compact["variants_completed"] == 9
            and set(compact["variants"]) == VARIANTS
            and compact["fitted_quantile_constituents"] == 42
            and compact["input_release_promoted"] is False
            and compact["full_history_models"] == 0 and compact["source_adopted"] is False,
            "All-nine compact evidence incomplete")
    for ref in compact["source_refs"] + compact["input_refs"]:
        check_ref(ref)
    for row in compact["variants"].values():
        require(row["status"] == "PASS" and row["targets"] == 28
                and row["exact_score_replay"] and row["input_fit_object_unchanged"]
                and row["score_readback_changed_rng"] is False,
                "Compact replay changed scientific output")
        for ref in row["compact_files"]:
            check_ref(ref)
    source_path = runtime / "source_parent_recovery/assessment.r01.json"
    source = read(source_path)
    require(source["overall_disposition"] == "HOLD" and source["http_status"] == 404
            and source["delta_resources"] == {"attempts": 1, "charged_bytes": 0, "observed_bytes": 0}
            and source["cumulative_attempts"] == 140 and source["active"] == 0
            and source["reserved_bytes"] == 0 and source["source_adopted"] is False
            and source["archive_nonexistence_proven"] is False,
            "Source investigation scope changed")
    for ref in source["inputs"].values():
        check_ref(ref)
    gefs_path = runtime.parent / "gefs_recovery_20261208_r01/controller_status.json"
    gefs = read(gefs_path)
    free = shutil.disk_usage(runtime).free
    return {
        "kind": "bounded_model_consumer_execution", "schema_version": 1,
        "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "bounded_execution_completed": True, "bounded_numerical_checks": "PASS",
        "authoritative_input_release": "HOLD", "full_history_storage": "HOLD",
        "full_history_fits": 0, "source_adopted": False,
        "preserved_identities": len(protected), "article_head_unchanged": article_head,
        "selected_test_reports": tests, "gaussian": gaussian, "quantile": quantile,
        "qualifying_quantile_fit_executions": 61,
        "qualifying_gaussian_fit_executions": 9,
        "gig_numerical_evidence": identity(math_path),
        "all9_compact_evidence": identity(compact_path),
        "compact_retained_bytes": compact["total_final_compact_bytes"],
        "source_evidence": identity(source_path),
        "source_disposition": "HOLD; exact attempted archive route returned 404",
        "gefs_observation_only": gefs, "runtime_free_bytes_at_check": free,
        "production_authorization_inferred": False,
        "scope": "Synthetic capped implementation qualification, not posterior-accuracy, convergence or forecast-skill validation",
        "verifier": identity(pathlib.Path(__file__)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=pathlib.Path, required=True)
    parser.add_argument("--main-repository", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Use a new closeout path")
    result = assess(pathlib.Path(__file__).resolve().parents[1], args.runtime.resolve(strict=True),
                    args.main_repository.resolve(strict=True))
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"bounded_checks": "PASS", "input_release": "HOLD",
                      "models": 9, "output": str(args.output)}))


if __name__ == "__main__":
    main()
