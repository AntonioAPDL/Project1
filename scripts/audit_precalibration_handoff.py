#!/usr/bin/env python3
"""Reconcile old synthetic evidence, current sources and the new bounded run."""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from qualify_precalibration import ref, checked, need, read, write, jobs, VARIANTS, retained

REPO = Path(__file__).resolve().parents[1]


def audit(runtime, output, mail_review=None):
    pointer = read(REPO / "config/current_input_preparation.json")
    for key in ("numerical_release", "source_view", "calibration_decisions", "source_guard_checks"):
        checked(pointer[key])
    view = read(pointer["source_view"]["path"])
    decisions = read(pointer["calibration_decisions"]["path"])
    need(not decisions["candidates_selected"] and not decisions["fit_queue_created"]
         and not decisions["fitting_authorized"], "STOP_BEFORE_CALIBRATION_REQUIRED")
    state = read(runtime / "state.json")
    need(state["status"] == "PASS_SYNTHETIC_PRECALIBRATION_STOP_BEFORE_CALIBRATION",
         "SYNTHETIC_QUALIFICATION_NOT_FINISHED")
    checked(state["assembly"])
    assembly = read(state["assembly"]["path"])
    old_root = runtime.parent / "model_consumer_20261208_r01"
    old_execution = REPO / "docs/model_audit/model_consumer_qualification_execution_20261208.json"
    old = read(old_execution)
    for reference in old["evidence"].values():
        checked(reference)
    comparison = {}
    for stage in ("guard", "campaign"):
        stage_path = old_root / "quantile" / f"{stage}_evidence.r01.json"
        report = read(stage_path)
        mapping = next(row["metric"] for row in report["rows"]
                       if row["id"] == "execution_source_identity")
        changed = {}
        for relative, sha in mapping.items():
            frozen = old_root / "quantile" / f"{stage}_source_freeze.r01" / relative
            need(ref(frozen)["sha256"] == sha, "EARLIER_EXECUTED_SOURCE_CHANGED")
            current = ref(REPO / relative)
            if sha != current["sha256"]:
                changed[relative] = dict(earlier=ref(frozen), current=current)
        need(set(changed) == {"R/calibration/shared_model_inputs.R",
                             "R/calibration/shared_inputs_v2.R",
                             "R/calibration/shared_product_forecasts_v2.R"},
             "UNREVIEWED_OLD_TO_CURRENT_SOURCE_DIFFERENCE")
        comparison[stage] = dict(receipt=ref(stage_path), changed_input_modules=changed,
                                old_mathematical_source_bytes_preserved=True)
    protected = read(old_root / "preservation_baseline.json")["protected"]
    for reference in protected:
        checked(reference)
    # The article is a nested independent repository in the main workspace.
    main_repo = Path("/data/muscat_data/jaguir26/project1_ucsc_phd")
    article = main_repo / "Evironmetrics----Corrected-3"
    article_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=article, text=True).strip()
    need(article_head == "b4a0b1f073dfb8658160ca4d98b8d29644b5c701", "ARTICLE_CHANGED")
    need(not subprocess.check_output(["git", "status", "--porcelain"], cwd=article, text=True).strip(),
         "ARTICLE_WORKSPACE_CHANGED")
    sources = read(runtime / "source_snapshot.json")
    for reference in sources["files"]:
        checked(reference)
    job_receipts = []
    numerical_diagnostics = {}
    for job in jobs():
        reference = state["completed"][job["id"]]["receipt"]
        checked(reference); row = read(reference["path"]); checked(row["forecast"])
        job_receipts.append(reference)
        numerical_diagnostics[job["id"]] = row["diagnostics"]
    driver_evidence = [ref(path) for path in sorted((runtime / "drivers").glob("*/*"))
                       if path.is_file() and path.name in (
                           "evidence.json", "adapter_manifest.json", "executed_adapter.R",
                           "factor_coordinate_calls.jsonl")]
    parities = [state["stages"][key]["receipt"] for key in state["stages"] if key.startswith("parity_")]
    need(len(parities) == 6, "SIX_CAPTURE_PARITY_REFERENCES_REQUIRED")
    for reference in parities:
        checked(reference)
        need(read(reference["path"])["maximum_prediction_error"] == 0, "PREDICTION_PARITY_FAILED")
    for row in assembly["variants"].values():
        for reference in row["files"]:
            checked(reference)
    masked_path = runtime / "masked_verification" / "assessment.json"
    masked = read(masked_path)
    need(masked["status"] == "PASS_ALL_NINE_MASKED_VERIFICATION" and
         masked["scored_horizon_records"] == 18 and masked["fits_launched"] == 0 and
         masked["selection_performed"] is False, "MASKED_SCORING_NOT_QUALIFIED")
    for row in masked["rows"].values():
        for reference in row["files"]:
            checked(reference)
    for reference in masked["source_refs"]:
        checked(reference)
    supplemental_sources = masked["source_refs"][:]
    if state.get("finalization_source"):
        checked(state["finalization_source"])
        supplemental_sources.append(state["finalization_source"])
    environment_path = runtime / "software_environment.json"
    environment = read(environment_path)
    for package in environment["packages"].values():
        for reference in package.get("installed_numerical_files", []):
            checked(reference)
    test_root = runtime.parent / "precalibration_tests_20261215_r01"
    test_paths = list(sorted(test_root.glob("test_*.xml"))) + [test_root / "verification_scores.r02.xml"]
    need(len(test_paths) == 7, "EXACT_FOCUSED_R_TEST_REPORTS_REQUIRED")
    test_paths.append(runtime.parent / "precalibration_python_tests_20261215_r05.xml")
    tests = []
    for path in test_paths:
        tree = ET.parse(path)
        cases = list(tree.iter("testcase"))
        need(cases and not any(list(tree.iter(tag)) for tag in ("failure", "error", "skipped")),
             "FOCUSED_TEST_REPORT_NOT_PASSING")
        tests.append(dict(file=ref(path), assertions_or_cases=len(cases)))
    resources = {}
    for variant in VARIANTS:
        rows = [state["completed"][job["id"]] for job in jobs() if job["variant"] == variant]
        resident = []
        for row in rows:
            if "resources" in row:
                checked(row["resources"])
                match = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",
                                  Path(row["resources"]["path"]).read_text())
                need(match is not None, "MEASURED_RESOURCE_REPORT_REQUIRED")
                resident.append(int(match.group(1)))
        resources[variant] = dict(main_constituent_jobs=len(rows),
            worker_elapsed_seconds=sum(row.get("elapsed_seconds", 0) for row in rows),
            maximum_reported_process_resident_KiB=max(resident) if resident else None,
            final_compact_bytes=assembly["variants"][variant]["retained_compact_bytes"])
    report = dict(kind="precalibration_preparation_handoff_v1", schema_version=1,
        checked_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        status="PASS_AVAILABLE_PREPARATION_STOP_BEFORE_CALIBRATION",
        source_acceptance="HOLD", production_fitting_qualification="HOLD",
        calibration_agreed=False, calibration_queue_created=False,
        real_data_solver_runs=0, replacement_fits=0, sources_adopted=False,
        origins_numerically_prepared=51, scientifically_accepted_complete_origins=0,
        new_synthetic_main_constituents=45, new_capture_parity_solver_runs=6,
        completed_variant_outputs=9, historical_draws_saved_by_new_workers=False,
        earlier_evidence=ref(old_execution), earlier_current_source_reconciliation=comparison,
        current_input_pointer=ref(REPO / "config/current_input_preparation.json"),
        calibration_decisions=pointer["calibration_decisions"], source_view=pointer["source_view"],
        remaining_source_claims=view["remaining_requirements_by_profile"],
        worker_receipts=job_receipts, parity_receipts=parities,
        executed_driver_evidence=driver_evidence, numerical_diagnostics=numerical_diagnostics,
        assembly=state["assembly"], state=ref(runtime / "state.json"),
        masked_verification=ref(masked_path), software_environment=ref(environment_path),
        focused_tests=tests,
        source_snapshot=ref(runtime / "source_snapshot.json"),
        supplemental_source_refs=supplemental_sources,
        complete_qualification_retained_bytes=retained(runtime),
        resources_by_variant=resources,
        resource_scope="Measured synthetic workers, including startup; process maxima are not aggregate machine RAM or full-history cost estimates",
        compact_forecasts_retained_bytes=sum(row["retained_compact_bytes"] for row in assembly["variants"].values()),
        protected_files_checked=len(protected), protected_refs=protected,
        article_repository=str(article), article_head=article_head,
        mail_review=checked(mail_review) if mail_review else None,
        next_owner_decisions=["Historical-source evidence/assumptions", "Production quantile method and support",
          "Covariate and parameter-selection protocol", "Named real-data diagnostic pilots from 2010",
          "Separate approval of full-data replacement fits for all families"],
        limitations=["Synthetic capped execution does not establish variational convergence or posterior accuracy",
          "Forecast marginals do not provide joint trajectories, exact restart or unrestricted resynthesis",
          "Fixture time and memory are not full-history cost estimates",
          "The existing real-data structured-factor guard and source loader remain unchanged"])
    write(output, report, exclusive=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mail-review", type=Path)
    args = parser.parse_args()
    report = audit(args.runtime.resolve(strict=True), args.output,
                   ref(args.mail_review) if args.mail_review else None)
    print(json.dumps({k: report[k] for k in ("status", "completed_variant_outputs",
          "new_synthetic_main_constituents", "source_acceptance", "calibration_agreed")}, indent=2))
