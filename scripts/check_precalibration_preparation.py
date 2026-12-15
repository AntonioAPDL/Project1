#!/usr/bin/env python3
"""Read the completed pre-calibration handoff without starting a job."""
import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
import subprocess

from qualify_precalibration import read, checked, need, ref
from check_current_input_preparation import check as check_current_inputs
from qualify_precalibration import VARIANTS, PROBS

REPO = Path(__file__).resolve().parents[1]

SOURCE_QUESTIONS = {
    "gauge_utc_history": "Earlier discharge editions and publication bounds; retain the known revision exclusion.",
    "nldas_fora_rainf_prefix": "FORA numerical cohort and pre-2021 release correspondence, including known precipitation corrections.",
    "nldas_noah_soil0_10_prefix": "Noah soil-specific numerical cohort and pre-2021 release correspondence; do not inherit the FORA conclusion.",
    "gefs_recent_ppt": "Scope the archive-generation/public-dissemination correspondence, retaining the February issue exception.",
    "gefs_recent_soil": "Scope the same public-stream correspondence for the 0-10 cm soil field.",
    "gefs_future_ppt": "Scope the prior-day 00 UTC public-stream correspondence for all consumed forecast fields.",
    "gefs_future_soil": "Scope the corresponding soil fields; the composite mean/control is not individual-member uncertainty.",
    "nwm_history": "Version-scoped gauge association, retrospective numerical cohorts and release bounds; native fills are complete.",
    "nwm_future": "Version-scoped gauge association and original dissemination versus later archive generations; native reach extraction is complete.",
    "glofas_history": "Fixed-cell physical representation and version-matched retrospective numerical cohort/publication evidence.",
    "glofas_future": "Fixed-cell representation and operational numerical/dissemination correspondence; a UI release alone is not a numerical change.",
}


def source_review(view):
    """Describe the held release, never manufacture an acceptance decision."""
    ids = view["recipes"]["nldas_prefix_gefs_recent"]["required_profile_ids"]
    need(len(ids) == len(set(ids)) == 11 and set(ids) == set(SOURCE_QUESTIONS),
         "REVIEW_EXACT_PRIMARY_PROFILES")
    rows = []
    for key in ids:
        profile = view["profiles"][key]
        need(profile["profile_id"] == key and profile["complete_consumed_support"] is True,
             "REVIEW_COMPLETE_NUMERICAL_SUPPORT_REQUIRED")
        need(profile["accepted_for_model_inputs"] is False and
             profile["accepted_source_decisions"] == [], "REVIEW_NEW_SOURCE_DECISION_REQUIRED")
        rows.append(dict(profile_id=key, provider_dataset_id=profile["provider_dataset_id"],
            native_field_id=profile["native_field_id"], role=profile["role"],
            numerical_support_complete=True, accepted_for_model_inputs=False,
            criteria={k: profile[k] for k in ("physical_status", "attribution_status",
                "numerical_edition_status", "publication_status")},
            remaining_question=SOURCE_QUESTIONS[key], evidence_refs=profile["evidence"]))
    return rows


def design_review(roles):
    need(Counter(roles.values()) == Counter(calibration=21, separation=3,
         assessment=23, illustration=4), "REVIEW_ORIGIN_ROLES_CHANGED")
    groups = {role: sorted(k for k, value in roles.items() if value == role)
              for role in ("calibration", "separation", "assessment", "illustration")}
    for role in ("calibration", "assessment"):
        dates = [date.fromisoformat(x) for x in groups[role]]
        need(all((b-a).days == 15 for a, b in zip(dates, dates[1:])),
             "REVIEW_REGULAR_ORIGIN_SPACING_CHANGED")
    last_target = date.fromisoformat(groups["calibration"][-1]) + timedelta(days=28)
    first_assessment = date.fromisoformat(groups["assessment"][0])
    need(last_target < first_assessment, "REVIEW_CALIBRATION_TARGETS_OVERLAP_ASSESSMENT")
    # This is a calendar check, not proof of verification publication by freeze.
    return dict(origins=groups, calibration_last_target=str(last_target),
        first_assessment_origin=str(first_assessment),
        outcome_release_by_selection_freeze_established=False,
        overlapping_28_day_windows_are_independent=False)


def decision_review(pointer):
    status = check(pointer)
    selected = read(pointer)
    handoff = read(selected["handoff"]["path"])
    view = read(handoff["source_view"]["path"])
    register = read(handoff["calibration_decisions"]["path"])
    need(register["candidates_selected"] is False and register["fit_queue_created"] is False
         and register["fitting_authorized"] is False, "REVIEW_STOP_BEFORE_CALIBRATION")
    source_rows = source_review(view)
    # These documentary inputs were already read; verify their own bound evidence
    # without opening the much larger native source datasets again.
    refs = {}
    for row in source_rows:
        for reference in row["evidence_refs"]:
            need(reference["path"] not in refs or refs[reference["path"]] == reference,
                 "REVIEW_CONFLICTING_EVIDENCE_IDENTITIES")
            refs[reference["path"]] = reference
    for reference in refs.values():
        checked(reference)
    costs = dict(gaussian_variants=sum(v.startswith("N-") for v in VARIANTS),
                 quantile_variants=sum(not v.startswith("N-") for v in VARIANTS),
                 probabilities_per_quantile_variant=len(PROBS))
    per_origin = costs["gaussian_variants"] + costs["quantile_variants"] * len(PROBS)
    need(per_origin == 45, "REVIEW_MODEL_DIMENSIONS_CHANGED")
    costs.update(solvers_per_all_variant_origin=per_origin,
        one_specification_all_21_calibration_origins=21*per_origin,
        two_finalists_all_21_calibration_origins=2*21*per_origin,
        one_specification_all_23_assessment_origins=23*per_origin,
        one_specification_12_origin_cost_fallback=12*per_origin,
        optional_four_illustrations=4*per_origin,
        quantile_two_candidates_six_origins_three_probabilities=6*2*6*3,
        quantile_two_candidates_six_origins_all_probabilities=6*2*6*len(PROBS),
        quantile_two_candidates_21_origins_all_probabilities=6*2*21*len(PROBS),
        costs_are_unlaunched_scenarios_not_approved_budget=True,
        nested_stages_must_reuse_identical_completed_fits=True)
    return dict(kind="precalibration_decision_review_v1", status="AVAILABLE_REVIEW_COMPLETE_SOURCE_AND_METHOD_HELD",
        preparation=status, current_pointer=ref(pointer),
        review_source=ref(Path(__file__).resolve()),
        plan=ref(REPO / "docs/model_audit/precalibration_decision_review_20261215.md"),
        discussion=ref(REPO / "docs/model_audit/calibration_recommendation_20261215.md"),
        source_view=handoff["source_view"], calibration_decisions=handoff["calibration_decisions"],
        reviewed_source_profiles=source_rows, source_evidence_files_verified=len(refs),
        chronological_design=design_review(view["origin_roles"]), cost_scenarios=costs,
        proposal=dict(kind="discussion_only_not_a_run_configuration", calibration_agreed=False,
            candidates_selected=False, fit_queue_created=False, full_fit_approval=False),
        next_actions=["Resolve scoped source claims or obtain an explicit study-policy amendment.",
            "Qualify a production method and a named 2010-start diagnostic pilot before calibration fits.",
            "Only then agree the selection protocol and measured launch budget."],
        source_policy_changed=False, source_adopted=False, article_changed=False,
        real_data_fits_started=0, network_requests=0)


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
    p.add_argument("--decision-review", action="store_true",
                   help="Add a source-by-source and calendar review; starts no jobs and adopts no settings")
    args = p.parse_args()
    print(json.dumps(decision_review(args.pointer) if args.decision_review else check(args.pointer),
                     indent=2, sort_keys=True))
