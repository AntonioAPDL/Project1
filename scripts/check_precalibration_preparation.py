#!/usr/bin/env python3
"""Read the completed pre-calibration handoff without starting a job."""
import argparse
import json
from pathlib import Path
import subprocess

from qualify_precalibration import read, checked, need, ref
from check_current_input_preparation import check as check_current_inputs

REPO = Path(__file__).resolve().parents[1]


def check(pointer):
    pointer = read(pointer)
    need(pointer["kind"] == "current_precalibration_preparation_v1", "EXPLICIT_POINTER_REQUIRED")
    checked(pointer["handoff"])
    handoff = read(pointer["handoff"]["path"])
    need(handoff["status"] == "PASS_AVAILABLE_PREPARATION_STOP_BEFORE_CALIBRATION"
         and handoff["calibration_agreed"] is False and handoff["real_data_solver_runs"] == 0,
         "PRECALIBRATION_SCOPE_CHANGED")
    need(ref(REPO / "config/current_input_preparation.json")["sha256"] ==
         handoff["current_input_pointer"]["sha256"],
         "CURRENT_INPUT_RELEASE_CHANGED_REVIEW_QUALIFICATION")
    inputs = check_current_inputs(REPO / "config/current_input_preparation.json")
    need(inputs["status"] == "PASS_CURRENT_NUMERICAL_PREPARATION_SOURCE_HELD",
         "CURRENT_INPUT_PREPARATION_NOT_VERIFIED")
    for key in ("current_input_pointer", "calibration_decisions", "source_view",
                "source_snapshot", "assembly", "state", "masked_verification", "software_environment"):
        checked(handoff[key])
    for reference in read(handoff["source_snapshot"]["path"])["files"]:
        checked(reference)
    for reference in read(handoff["state"]["path"])["fixture_files"]:
        checked(reference)
    need(len(handoff["worker_receipts"]) == 45 and len(handoff["parity_receipts"]) == 6,
         "EXACT_BOUNDED_FIT_COUNTS_REQUIRED")
    for reference in handoff["worker_receipts"]:
        checked(reference)
        checked(read(reference["path"])["forecast"])
    for reference in handoff["parity_receipts"]:
        checked(reference)
    for reference in handoff["executed_driver_evidence"]:
        checked(reference)
    for reference in handoff["supplemental_source_refs"]:
        checked(reference)
    assembly = read(handoff["assembly"]["path"])
    for row in assembly["variants"].values():
        for reference in row["files"]:
            checked(reference)
    checked(assembly["forecast_pdf"])
    for row in read(handoff["masked_verification"]["path"])["rows"].values():
        for reference in row["files"]:
            checked(reference)
    for test in handoff["focused_tests"]:
        checked(test["file"])
    for reference in handoff["protected_refs"]:
        checked(reference)
    need(subprocess.check_output(["git", "rev-parse", "HEAD"],
         cwd=handoff["article_repository"], text=True).strip() == handoff["article_head"],
         "ARTICLE_REVISION_CHANGED")
    need(not subprocess.check_output(["git", "status", "--porcelain"],
         cwd=handoff["article_repository"], text=True).strip(), "ARTICLE_WORKSPACE_CHANGED")
    return dict(status=handoff["status"], numerically_prepared_origins=51,
        synthetic_main_fits_completed=45, synthetic_capture_parity_fits_completed=6,
        remaining_synthetic_fits=0, compact_variant_outputs=9,
        masked_score_horizon_records=18,
        source_acceptance="HOLD", real_data_production_method="HOLD",
        calibration_agreed=False, real_data_fits_started=0,
        article_changed=False, collection_jobs_needed=0,
        forecast_pdf=assembly["forecast_pdf"]["path"], network_requests=0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pointer", type=Path, default=REPO / "config/current_precalibration_preparation.json")
    args = p.parse_args()
    print(json.dumps(check(args.pointer), indent=2, sort_keys=True))
