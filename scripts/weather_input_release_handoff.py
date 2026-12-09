#!/usr/bin/env python3
"""Offline pre-calibration handoff and joint storage assessment.

Reuses the established weather-to-refit gate. This is neither a source/data
producer nor a replacement release validator: metadata/sample receipts cannot
qualify a complete native history. No network, fitting, controller write, file
deletion or release promotion is performed. Outputs must have new names.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import check_weather_to_refit_readiness as gate


GIB = 1024 ** 3
ROLE_COUNTS = {"calibration": 21, "separation": 3, "assessment": 23, "illustration": 4}
REQUIRED_EVIDENCE = {
    "stage_contract", "legacy_preparation_release", "shared_preparation_status",
    "history_bridge_cost", "controller_snapshot", "controller_source_binding",
    "gefs_campaign_configuration", "legacy_design_readback",
}
CODE_FILES = (
    "scripts/prepare_calibration_inputs.py", "scripts/check_weather_to_refit_readiness.py",
    "scripts/qualify_calibration_input_consumers.R", "R/calibration/input_contract.R",
    "R/calibration/shared_inputs_v2.R", "R/calibration/shared_product_forecasts_v2.R",
    "R/calibration/gaussian_inputs.R", "R/calibration/quantile_inputs.R",
    "R/calibration/driver_adapters.R", "R/calibration/finalize_forecast.R",
    "R/calibration/producer_handoff.R", "R/calibration/compact_outputs.R",
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def integer(value, reason):
    require(type(value) is int and value >= 0, reason)
    return value


def identity(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def roles():
    # Reuse the frozen origin set rather than introducing a second calendar.
    from datetime import date, timedelta
    regular = {(date(2021, 1, 23) + timedelta(days=15 * k)).isoformat() for k in range(47)}
    result = {}
    for origin in gate.ORIGINS:
        result[origin] = ("illustration" if origin not in regular else
                          "calibration" if origin <= "2021-11-19" else
                          "assessment" if origin >= "2022-01-18" else "separation")
    require(Counter(result.values()) == ROLE_COUNTS, "frozen_calendar_role_mismatch")
    return result


def bound_document(ref, roots):
    return gate.read_ref(ref, roots)


def controller_snapshot(snapshot, binding, configuration):
    require(snapshot.get("kind") == "gefs_qualified_recovery_controller", "wrong_controller_snapshot")
    require(binding.get("kind") == "gefs_transport_recovery_source_binding", "wrong_controller_binding")
    require(configuration.get("kind") == "gefs_remaining_origins_preparation", "wrong_forecast_configuration")
    require(snapshot.get("model_fits_started") == 0 and binding.get("model_fits_started") == 0,
            "unexpected_controller_model_runs")
    require(snapshot.get("source_recipe_adopted") is False and binding.get("source_recipe_adopted") is False,
            "controller_does_not_adopt_source")
    stamp = snapshot.get("heartbeat_utc")
    require(isinstance(stamp, str) and datetime.fromisoformat(stamp.replace("Z", "+00:00")).utcoffset()
            == timezone.utc.utcoffset(None),
            "controller_snapshot_time_missing")
    # Index tasks are not completed native forecasts. Even a native-phase
    # checkpoint cannot replace the complete producer and offline replay.
    progress = snapshot.get("collector_progress", {})
    return {"snapshot_heartbeat_utc": stamp, "phase": snapshot.get("phase"),
            "status_at_snapshot": snapshot.get("status"),
            "phase_tasks_completed": progress.get("completed_tasks"),
            "phase_tasks_total": progress.get("total_tasks"),
            "phase_origins_completed": progress.get("completed_origins"),
            "complete_forecast_origins_inferred_from_phase_progress": False,
            "not_a_live_health_claim": True, "controller_mutated": False}


def joint_storage(configuration, cost, free_bytes, *, history_retained_cap=None,
                  history_scratch_cap=None, shared_store_cap=None):
    """Conservative future-allocation worksheet; estimates never become caps.

    The live controller's retained upper bound is not a measured lower bound.
    Therefore do not subtract it from the future forecast allowance: that would
    under-reserve if actual retained bytes are smaller. This deliberately safe
    worksheet may double-count currently allocated bytes in its 40 GiB reserve.
    """
    limits = configuration["resource_limits"]
    require(limits["retained_bytes"] == 40 * GIB and limits["minimum_free_bytes"] >= 30 * GIB,
            "forecast_retention_or_reserve_changed")
    integer(free_bytes, "invalid_filesystem_free_bytes")
    body = integer(limits["source_body_bytes"], "invalid_forecast_body_budget")
    low = integer(cost["remaining_body_bytes_low"], "invalid_history_body_low")
    high = integer(cost["remaining_body_bytes_high"], "invalid_history_body_high")
    require(0 < low <= high and cost.get("not_an_authorized_acquisition_budget") is True,
            "history_estimate_not_scoped")
    caps = {"history_retained_bytes": history_retained_cap,
            "history_peak_scratch_bytes": history_scratch_cap,
            "shared_store_and_metadata_bytes": shared_store_cap}
    for key, value in caps.items():
        if value is not None:
            integer(value, "invalid_" + key)
            require(value > 0, "nonpositive_" + key)
    complete = all(value is not None for value in caps.values())
    baseline = limits["retained_bytes"] + limits["minimum_free_bytes"]
    total = baseline + sum(caps.values()) if complete else None
    return {"free_bytes_at_snapshot": free_bytes,
        "forecast_source_response_body_budget_bytes": body,
        "forecast_total_retention_limit_bytes": limits["retained_bytes"],
        "required_free_reserve_bytes": limits["minimum_free_bytes"],
        "forecast_plus_reserve_conservative_bytes": baseline,
        "free_after_conservative_forecast_and_reserve_bytes": free_bytes - baseline,
        "hypothetical_retention_of_high_body_estimate_fits_before_any_extra_overhead":
            baseline + high <= free_bytes,
        "history_remaining_response_body_estimate_bytes": {"low": low, "high": high,
            "median": cost["remaining_body_bytes_median"]},
        "history_body_estimate_is_retention_cap": False,
        "history_body_estimate_is_authorized_acquisition_budget": False,
        "history_estimate_excludes_retries_and_retained_metadata": True,
        "future_storage_caps": caps,
        "all_future_storage_caps_declared": complete,
        "all_future_allocations_plus_reserve_conservative_bytes": total,
        "conservative_joint_storage_fits_at_snapshot": total <= free_bytes if complete else None,
        "forecast_upper_bound_subtracted_from_free_space_requirement": False,
        "already_allocated_forecast_bytes_may_be_double_counted": True,
        "forecast_and_history_paths_must_share_this_filesystem_for_joint_test": True,
        "separate_filesystems_require_separate_reserves_and_checks": True,
        "storage_snapshot_authorizes_history_acquisition": False,
        "status": "PROVISIONAL_CAPACITY_CHECK" if complete else "HOLD_UNSELECTED_HISTORY_RETENTION_AND_SCRATCH"}


def release_handoff(readiness, origin_roles, baseline):
    require(baseline.get("kind") == "shared_input_preparation_status", "wrong_shared_preparation_status")
    require(baseline.get("existing_role_counts") == ROLE_COUNTS, "baseline_role_counts_changed")
    require([row["origin"] for row in baseline["origins"]] == list(gate.ORIGINS), "baseline_origins_changed")
    # Baseline numerical counts are explicitly historical evidence. They are
    # never updated from the running controller's index-progress counters.
    old = {row["origin"]: row for row in baseline["origins"]}
    qualifications = readiness["qualifications"]
    qualified = lambda key: qualifications[key]["status"] == "qualified"
    per_origin = [{"origin": origin, "study_role": role,
        "history_start": "1993-01-01", "information_cutoff_utc": origin + "T23:59:00Z",
        "baseline_forecast_numerical_complete": old[origin]["numerical_daily_data"]["forecast_numerical_complete"],
        "baseline_receipt_only_not_current_campaign_progress": True,
        "new_authoritative_release_status": "HOLD",
        "blocking_verification": ["complete_native_history_and_origin_view_replay",
            "source_edition_and_publication_by_origin", "UTC_gauge_and_product_version_timing",
            "source_specific_observation_masks_and_all9_consumption"]}
        for origin, role in origin_roles.items()]
    return {"status": "HOLD", "new_authoritative_release_published": False,
        "existing_contract_source_edition_qualified": qualified("source_edition_availability"),
        "existing_contract_versioned_input_release_qualified": qualified("versioned_input_release"),
        "existing_contract_observation_masks_qualified": qualified("all9_observation_mask_preparation"),
        "existing_contract_actual_fit_to_compact_qualified": qualified("all9_compact_preparation"),
        "complete_native_history_replayed_by_this_metadata_audit": False,
        "this_handoff_cannot_promote_a_release": True,
        "numerical_sample_or_inventory_success_never_establishes_full_native_coverage": True,
        "origins": per_origin}


def consumer_matrix(readiness):
    qualifications = readiness["qualifications"]
    masks = qualifications["all9_observation_mask_preparation"]["status"]
    compact = qualifications["all9_compact_preparation"]["status"]
    return [{"model": model,
        "historical_likelihood_sources": ["gauge"] if "-U-" in model else ["gauge", "nwm", "glofas"],
        "common_feature_recipe_and_direct_coefficients": True,
        "M_T0_forecast_transfer_removed_direct_regression_retained": "-M-T0" in model,
        "quantile_constituents_required": 0 if model.startswith("N-") else 7,
        "observation_mask_qualification": masks,
        "actual_fit_forecast_compact_qualification": compact,
        "shared_array_preparation_does_not_establish_driver_integration": True}
        for model in gate.MODELS]


def assess(request, roots):
    require(request.get("kind") == "weather_input_release_handoff_request"
            and request.get("schema_version") == 1, "wrong_handoff_request")
    require(set(request.get("evidence", {})) == REQUIRED_EVIDENCE, "handoff_evidence_set_mismatch")
    docs = {name: bound_document(ref, roots) for name, ref in request["evidence"].items()}
    context = {}
    for name, ref in request.get("context_evidence", {}).items():
        require(name in {"pilot_eligibility", "combined_source_readiness"}, "unknown_context_evidence")
        record = bound_document(ref, roots)
        require(record.get("kind") == {"pilot_eligibility": "weather_pilot_eligibility_handoff",
            "combined_source_readiness": "cfs_combined_source_readiness"}[name], "wrong_context_evidence_kind")
        context[name] = {"identity": ref, "kind": record["kind"],
            "not_a_full_history_input_release": True}
    readiness = gate.evaluate(docs["stage_contract"], roots, target="versioned_input_preparation")
    expected_roles = roles()
    legacy = docs["legacy_preparation_release"]
    require(legacy.get("kind") == "calibration_preparation_release" and legacy.get("roles") == ROLE_COUNTS
            and legacy.get("common_history_start") == "1993-01-01", "legacy_release_scope_changed")
    require(legacy.get("model_fitting_executed") is False, "legacy_preparation_not_fitting")
    design = docs["legacy_design_readback"]
    require(design.get("kind") == "calibration_input_consumer_qualification"
            and design.get("model_fitting_executed") is False and design.get("data_designs_checked") == 153,
            "wrong_legacy_design_readback")
    require([row["origin"] for row in design["origins"]] == list(gate.ORIGINS),
            "legacy_design_calendar_changed")
    snapshot_ref = docs["controller_snapshot"].get("source_binding", {})
    bound = request["evidence"]["controller_source_binding"]
    require(all(snapshot_ref.get(key) == bound[key] for key in ("bytes", "sha256")),
            "controller_snapshot_source_binding_mismatch")
    original_cfg = docs["controller_source_binding"]["original_collector"]["configuration"]
    cfg_ref = request["evidence"]["gefs_campaign_configuration"]
    require(all(original_cfg.get(key) == cfg_ref[key] for key in ("bytes", "sha256")),
            "forecast_configuration_binding_mismatch")
    controller = controller_snapshot(docs["controller_snapshot"], docs["controller_source_binding"],
                                     docs["gefs_campaign_configuration"])
    require(set(request.get("code", {})) == set(CODE_FILES), "required_existing_consumer_code_not_bound")
    for name, ref in request["code"].items():
        require(ref.get("root") == "repository" and ref.get("path") == name, "consumer_code_path_mismatch")
        gate.read_ref(ref, roots, json_document=False)
    storage = request["filesystem_snapshot"]
    require(storage.get("measured_at_utc") and storage.get("path") and type(storage.get("device")) is int,
            "filesystem_snapshot_identity_missing")
    require(storage.get("named_existing_parents_same_device") is True,
            "joint_storage_requires_one_filesystem_or_separate_assessments")
    limits = request.get("future_storage_caps", {})
    require(set(limits) == {"history_retained_cap", "history_scratch_cap", "shared_store_cap"},
            "explicit_future_storage_slots_required")
    return {"schema_version": 1, "kind": "weather_input_release_handoff_assessment",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(), "role_counts": ROLE_COUNTS,
        "evidence_roots": {name: str(Path(path).resolve(strict=True)) for name, path in roots.items()},
        "registered_origins": len(expected_roles), "common_history_start": "1993-01-01",
        "input_release": release_handoff(readiness, expected_roles, docs["shared_preparation_status"]),
        "existing_stage_readiness": readiness, "controller_snapshot": controller,
        "all9_consumers": consumer_matrix(readiness),
        "legacy_design_readbacks": {"checked": 153, "actual_model_fits": 0,
            "qualifies_all9_masked_fit_or_compact_producer": False},
        "shared_storage_design": {"implemented_as_new_pipeline": False,
            "physical_history": "one content-addressed asset per accepted source/version segment",
            "origin_views": "small hash-bound selections, source masks, UTC cutoff and verification references",
            "feature_cache": "one per physical view and feature specification; reused across families",
            "roles_and_model_controls": "separate from physical-asset identity",
            "weather": "retain31 physical member paths and arithmetic means; transform after mean",
            "verification": "separate resolver role; fitting must not open verification",
            "existing_builders_and_R_contracts_reused": True},
        "joint_storage": joint_storage(docs["gefs_campaign_configuration"], docs["history_bridge_cost"],
            storage["free_bytes"], **limits),
        "filesystem_snapshot": storage, "evidence": request["evidence"], "code": request["code"],
        "context_evidence": context,
        "model_runs_launched": 0, "source_requests_made": 0, "controller_mutated": False,
        "source_recipe_adopted": False, "article_results_changed": False,
        "parameter_selection_executed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "output_already_exists")
    request = gate.parse_json(args.request.read_bytes())
    report = assess(request, {"repository": args.repository_root, "runtime": args.runtime_root})
    report["request"] = identity(args.request)
    report["assessor"] = identity(__file__)
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"kind": report["kind"], "input_release_status": report["input_release"]["status"],
                      "output": str(args.output), "source_requests_made": 0, "model_runs_launched": 0}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
