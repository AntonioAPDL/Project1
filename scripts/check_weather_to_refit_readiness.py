#!/usr/bin/env python3
"""Read-only stage and decision checks; this program never launches work.

Receipts are explicit review records, not cryptographic proof of scientific
correctness or of who wrote a decision. Hashes prevent accidental substitution;
the recorded user decision and scientific review remain human responsibilities.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path, PurePosixPath
import re


CONTRACT_ID = "weather_to_refit_20261207_v1"
MAX_DOCUMENT_BYTES = 4_194_304
MODELS = ["N-U-T1", "N-M-T0", "N-M-T1", "AL-U-T1", "AL-M-T0", "AL-M-T1",
          "exAL-U-T1", "exAL-M-T0", "exAL-M-T1"]
ORIGINS = sorted({(date(2021, 1, 23) + timedelta(days=15*i)).isoformat() for i in range(47)}
                 | {"2021-11-12", "2021-12-21", "2022-05-11", "2022-12-25"})
INVARIANTS = {
    "models": MODELS, "historical_calendar_start": "1993-01-01",
    "registered_input_origins": ORIGINS,
    "study_origin": "hydrological_issue_day_T", "information_cutoff": "T23:59:00Z",
    "forecast_target_day_offsets": list(range(1, 29)),
    "gefs_issue_day_offset": -1, "gefs_issue_hour_utc": 0,
    "gefs_members": list(range(31)), "gefs_last_native_lead_hours": 720,
    "gefs_daily_mean_order": "physical_daily_quantity_per_member_then_arithmetic_mean_all31",
    "direct_regression": "additional_to_transfer_common_gauge_product_coefficients",
    "direct_coefficient_evolution": "configurable_near_static_numeric_settings_unselected",
    "M_T0_transfer": "retain_through_T_remove_from_T_plus_1",
    "M_T0_direct_regression": "retain_in_history_and_forecast",
    "univariate_quantile_forecast_innovations": "recursive_historical_discount",
    "historical_publication_policy": "reconstruct_original_availability",
    "older_nldas_edition_policy": "recovered_original_editions_only",
    "source_adoption_or_edition_assumption_requires_user_decision": True,
    "full_history_fitting_requires_named_user_approval": True,
    "reference_replacement_requires_separate_user_approval": True,
}
INPUT_DECISIONS = ["historical_edition_policy", "weather_recipe_support_and_boundary",
                   "historical_weather_lead_rule", "utc_gauge_quality_and_availability",
                   "weather_conditioning"]
DECISIONS = ["bounded_comparison_scope", *INPUT_DECISIONS,
             "numerical_method_and_controls", "statistical_selection_and_assessment",
             "named_pilot_approval", "named_calibration_approval", "named_assessment_approval",
             "reference_replacement_approval"]
QUALIFICATIONS = {
    "reference_preservation_snapshot": {"scope": "verified_reference_preservation_snapshot", "all9": False,
        "policies": [], "claims": ["protected_reference_identities_verified", "new_outputs_separate",
                                    "no_reference_deletion_or_replacement"]},
    "daily_weather_comparison": {"scope": "bounded_daily_source_comparison", "all9": False,
        "policies": ["bounded_comparison_scope"],
        "claims": ["complete_native_January_pairs", "cached_October_status_explicit",
                   "all31_checks_for_native_January_pairs", "source_adoption_not_implied"]},
    "source_edition_availability": {"scope": "source_specific_original_editions_and_availability", "all9": False,
        "policies": INPUT_DECISIONS,
        "claims": ["source_by_origin_register_complete", "original_older_NLDAS_editions_recovered",
                   "source_specific_publication_evidence_bound", "current_reconstructions_not_substituted"]},
    "versioned_input_release": {"scope": "versioned_input_release", "all9": True,
        "policies": INPUT_DECISIONS,
        "claims": ["full_calendar_through_T", "finite_weather_features",
                   "source_specific_observation_masks", "qualified_complete_prior_cycle_paths",
                   "source_editions_and_assumptions_explicit", "protected_originals_preserved"]},
    "all9_observation_mask_preparation": {"scope": "bounded_algorithm_preparation", "all9": True,
        "policies": INPUT_DECISIONS,
        "claims": ["source_specific_likelihood_counts", "daily_state_evolution_preserved",
                   "all_missing_and_ragged_sources_checked", "T_and_day8_day9_boundaries_checked",
                   "direct_transfer_joint_covariance_checked", "complete_input_parity_checked"]},
    "all9_compact_preparation": {"scope": "bounded_compact_preparation", "all9": True,
        "policies": INPUT_DECISIONS,
        "claims": ["actual_fit_to_export_reload_score_checked", "seven_quantile_constituents_checked",
                   "scientific_and_numerical_summaries_truthful", "no_inference_change_from_retention"]},
    "final_production_method": {"scope": "production_method_qualification", "all9": True,
        "policies": [*INPUT_DECISIONS, "numerical_method_and_controls", "statistical_selection_and_assessment"],
        "claims": ["selected_methods_qualified_after_user_decision", "requested_effective_controls_checked",
                   "selected_scale_skewness_support_qualified", "complete_compact_producer_qualified",
                   "input_release_identity_checked"]},
    "pilot_measurements": {"scope": "approved_full_history_pilot_measurements", "all9": False,
        "policies": ["numerical_method_and_controls", "statistical_selection_and_assessment", "named_pilot_approval"],
        "claims": ["named_plan_only", "timing_memory_scratch_and_retention_measured", "numerical_outcomes_explicit"]},
    "calibration_selection_freeze": {"scope": "calibration_selection_freeze", "all9": True,
        "policies": ["numerical_method_and_controls", "statistical_selection_and_assessment", "named_calibration_approval"],
        "claims": ["common_origin_comparisons", "full_quantile_synthesis_checked",
                   "selection_frozen_before_assessment", "failures_and_deviations_retained"]},
    "assessment_results": {"scope": "frozen_assessment_results", "all9": True,
        "policies": ["numerical_method_and_controls", "statistical_selection_and_assessment", "named_assessment_approval"],
        "claims": ["frozen_selection_used", "all_approved_variants_accounted_for",
                   "paired_results_and_failures_retained", "reference_replacement_not_implied"]},
    "reference_replacement_record": {"scope": "approved_reference_replacement", "all9": True,
        "policies": ["reference_replacement_approval"],
        "claims": ["approved_manifest_only", "article_and_appendix_outputs_consistent", "original_fits_preserved"]},
}
STAGES = {
    "preserve_references": {"after": [], "decisions": [], "qualifications": [], "outputs": ["reference_preservation_snapshot"]},
    "bounded_daily_comparison": {"after": ["preserve_references"], "decisions": ["bounded_comparison_scope"],
        "qualifications": [], "outputs": ["daily_weather_comparison"]},
    "input_policy_agreement": {"after": ["bounded_daily_comparison"], "decisions": [],
        "qualifications": [], "outputs": INPUT_DECISIONS},
    "versioned_input_preparation": {"after": ["input_policy_agreement"], "decisions": [],
        "qualifications": ["source_edition_availability"], "outputs": ["versioned_input_release"]},
    "all9_algorithm_preparation": {"after": ["input_policy_agreement"], "decisions": [],
        "qualifications": [], "outputs": ["all9_observation_mask_preparation", "all9_compact_preparation"]},
    "statistical_agreement": {"after": ["input_policy_agreement", "all9_algorithm_preparation"],
        "decisions": [], "qualifications": [],
        "outputs": ["numerical_method_and_controls", "statistical_selection_and_assessment"]},
    "production_method_qualification": {"after": ["statistical_agreement", "versioned_input_preparation"], "decisions": [],
        "qualifications": [], "outputs": ["final_production_method"]},
    "full_history_pilots": {"after": ["production_method_qualification"], "decisions": ["named_pilot_approval"],
        "qualifications": [], "outputs": ["pilot_measurements"]},
    "calibration_campaign": {"after": ["full_history_pilots"], "decisions": ["named_calibration_approval"],
        "qualifications": [], "outputs": ["calibration_selection_freeze"]},
    "assessment_campaign": {"after": ["calibration_campaign"], "decisions": ["named_assessment_approval"],
        "qualifications": [], "outputs": ["assessment_results"]},
    "reference_replacement": {"after": ["assessment_campaign"], "decisions": ["reference_replacement_approval"],
        "qualifications": [], "outputs": ["reference_replacement_record"]},
}
RUN_APPROVALS = {"full_history_pilots": "named_pilot_approval",
                 "calibration_campaign": "named_calibration_approval",
                 "assessment_campaign": "named_assessment_approval"}
IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
EXISTING_CLAIMS = {
    "previous_day_source_fixture": [( ["accepted_decisions", "history_start"], "1993-01-01"),
        (["accepted_decisions", "information_cutoff"], "T23:59:00Z"),
        (["scope_status", "all31_real_data_means_qualified_from_sparse_probes"], False)],
    "historical_source_fixture": [(["usgs_utc_candidate", "distinct_target_days"], 15),
        (["usgs_utc_candidate", "days_meeting_strict_quadrature_rule"], 12),
        (["scope_status", "new_UTC_gauge_series_adopted"], False)],
    "nldas_native_fixture": [(["scope_status", "native_metadata_samples_qualified"], 4),
        (["scope_status", "native_netcdf_point_neighborhoods_qualified"], 4),
        (["scope_status", "source_recipe_adopted"], False),
        (["scope_status", "complete_daily_NLDAS_GEFS_comparison_done"], False)],
    "direct_model_bounded": [(["scope"], "opt_in_direct_plus_transfer_across_nine_active_variants"),
        (["status"], "passed_bounded_pre_fit_qualification"), (["real_data_fits"], 0)],
    "compact_and_input_preparation": [(["common_history_start"], "1993-01-01"), (["origins"], 51),
        (["capabilities", "complete_new_fit_to_forecast_qualified"], False),
        (["capabilities", "automatic_compact_model_saving_qualified"], False)],
}
QUALIFICATION_BINDINGS = {"versioned_input_release": ["source_edition_availability"],
    "final_production_method": ["versioned_input_release", "all9_observation_mask_preparation", "all9_compact_preparation"],
    "reference_replacement_record": ["assessment_results"]}


class ContractError(ValueError):
    """A malformed or mismatched record is not eligible evidence."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def equal(actual, expected):
    return canonical(actual) == canonical(expected)


def invariant_digest():
    return hashlib.sha256(canonical(INVARIANTS).encode()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ContractError(reason)


def parse_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    def invalid(_):
        raise ContractError("nonfinite_json_number")
    try:
        result = json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ContractError("invalid_json") from error
    require(isinstance(result, dict), "document_must_be_object")
    return result


def relative_path(value):
    require(isinstance(value, str) and bool(value) and "\\" not in value, "invalid_relative_path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and all(item not in ("", ".", "..") for item in value.split("/")),
            "noncanonical_relative_path")
    return path


def read_ref(ref, roots, *, json_document=True):
    require(isinstance(ref, dict) and set(ref) == {"root", "path", "bytes", "sha256"}, "invalid_evidence_identity")
    require(ref["root"] in ("repository", "runtime") and ref["root"] in roots, "missing_evidence_root")
    relative_path(ref["path"])
    require(type(ref["bytes"]) is int and 0 < ref["bytes"] <= MAX_DOCUMENT_BYTES, "invalid_evidence_size")
    require(isinstance(ref["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]), "invalid_evidence_hash")
    root = Path(roots[ref["root"]]).resolve()
    path = root.joinpath(ref["path"]).resolve()
    require(root in path.parents and path.is_file(), "evidence_path_outside_root_or_missing")
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_DOCUMENT_BYTES + 1)
    except OSError as error:
        raise ContractError("evidence_unreadable") from error
    require(len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"], "evidence_identity_mismatch")
    return parse_json(raw) if json_document else raw


def lookup(value, tokens):
    for token in tokens:
        try:
            value = value[token]
        except (KeyError, IndexError, TypeError):
            raise ContractError("evidence_claim_missing") from None
    return value


def validate_contract(contract):
    require(type(contract.get("schema_version")) is int and contract["schema_version"] == 1 and contract.get("kind") == "weather_to_refit_stage_contract"
            and contract.get("contract_id") == CONTRACT_ID, "wrong_contract")
    require(equal(contract.get("settled_invariants"), INVARIANTS), "settled_invariants_changed")
    require(equal(contract.get("stages"), STAGES), "stage_requirements_changed")
    require(set(contract.get("decisions", {})) == set(DECISIONS), "decision_registry_changed")
    require(set(contract.get("qualifications", {})) == set(QUALIFICATIONS), "qualification_registry_changed")
    require(equal(contract.get("qualification_requirements"), QUALIFICATIONS), "qualification_requirements_changed")
    for registry in (contract["decisions"], contract["qualifications"]):
        for slot in registry.values():
            require(isinstance(slot, dict) and set(slot) == {"status", "receipt"}, "invalid_registry_slot")
            require(slot["status"] in ("pending", "implemented", "fixture_qualified", "approved", "qualified"), "invalid_slot_status")
            require((slot["status"] == "pending") == (slot["receipt"] is None), "slot_receipt_state_mismatch")
    require(isinstance(contract.get("existing_evidence"), dict) and set(contract["existing_evidence"]) == set(EXISTING_CLAIMS),
            "missing_existing_evidence")
    for identifier, claims in EXISTING_CLAIMS.items():
        expected = [{"path": path, "equals": value} for path, value in claims]
        require(equal(contract["existing_evidence"][identifier].get("assertions"), expected),
                "existing_evidence_requirements_changed")


def common_receipt(record, kind, identifier):
    require(type(record.get("schema_version")) is int and record["schema_version"] == 1 and record.get("kind") == kind, "wrong_receipt_kind")
    require(record.get("contract_id") == CONTRACT_ID and record.get("requirement_id") == identifier,
            "wrong_receipt_requirement")
    require(record.get("study_invariants_sha256") == invariant_digest(), "receipt_study_mismatch")


def receipt_time(value):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, AttributeError, ValueError):
        raise ContractError("invalid_receipt_timestamp") from None
    require(stamp.utcoffset() is not None, "offset_required_in_receipt_timestamp")
    return stamp


def validate_decision(identifier, slot, roots):
    require(slot["status"] == "approved", "user_decision_unresolved")
    record = read_ref(slot["receipt"], roots)
    common_receipt(record, "weather_to_refit_user_decision", identifier)
    require(record.get("status") == "approved" and record.get("choice") is not None, "unapproved_decision_receipt")
    receipt_time(record.get("decided_at_utc"))
    # A scientifically meaningful False choice is not a missing decision.
    require(isinstance(record.get("policy_id"), str) and IDENTIFIER.fullmatch(record["policy_id"]), "invalid_policy_id")
    basis = record.get("approval_basis", {})
    require(basis.get("authority") == "user" and isinstance(basis.get("message_reference"), str)
            and bool(basis["message_reference"].strip()) and isinstance(basis.get("quote"), str)
            and bool(basis["quote"].strip()), "missing_explicit_user_basis")
    if identifier == "historical_edition_policy":
        require(isinstance(record["choice"], dict)
                and record["choice"].get("accepted_policy") == "recovered_original_editions_only",
                "older_NLDAS_requires_recovered_original_editions")
    if identifier in [*RUN_APPROVALS.values(), "bounded_comparison_scope", "reference_replacement_approval"]:
        require(isinstance(record["choice"], dict) and record["choice"].get("authorized") is True,
                "explicit_scope_authorization_required")
        if identifier == "bounded_comparison_scope":
            read_ref(record["choice"].get("request_plan"), roots)
        if identifier == "reference_replacement_approval":
            read_ref(record["choice"].get("release_manifest"), roots)
    if identifier == "numerical_method_and_controls":
        choice = record["choice"]
        require(isinstance(choice, dict) and set(choice.get("method_by_model", {})) == set(MODELS), "missing_all9_method_decision")
        require(all(isinstance(value, str) and IDENTIFIER.fullmatch(value)
                    for value in choice["method_by_model"].values()), "invalid_method_id")
        read_ref(choice.get("effective_control_specification"), roots)
    if identifier == "weather_recipe_support_and_boundary":
        choice = record["choice"]
        require(isinstance(choice, dict), "weather_recipe_choice_must_be_explicit")
        sources = choice.get("source_ids")
        require(isinstance(sources, list) and bool(sources) and len(set(sources)) == len(sources)
                and all(isinstance(value, str) and IDENTIFIER.fullmatch(value) for value in sources),
                "weather_source_ids_required")
    if identifier == "statistical_selection_and_assessment":
        choice = record["choice"]
        require(isinstance(choice, dict), "statistical_protocol_must_be_explicit")
        for key in ("calibration_origins", "assessment_origins"):
            values = choice.get(key)
            require(isinstance(values, list) and bool(values)
                    and all(isinstance(value, str) and value in ORIGINS for value in values)
                    and len(set(values)) == len(values), "statistical_origin_roles_required")
        cal, assess = set(choice["calibration_origins"]), set(choice["assessment_origins"])
        require(not cal & assess and date.fromisoformat(max(cal)) + timedelta(days=28) < date.fromisoformat(min(assess)),
                "calibration_assessment_chronology_mismatch")
        read_ref(choice.get("scoring_and_selection_specification"), roots)
    return record


def validate_qualification(identifier, slot, decisions, roots, qualifications=None):
    qualifications = qualifications or {}
    require(slot["status"] == "qualified", "qualification_not_complete")
    rule = QUALIFICATIONS[identifier]
    record = read_ref(slot["receipt"], roots)
    common_receipt(record, "weather_to_refit_qualification", identifier)
    qualified_at = receipt_time(record.get("qualified_at_utc"))
    require(record.get("status") == "qualified" and record.get("scope") == rule["scope"], "qualification_scope_mismatch")
    if rule["all9"]:
        require(equal(record.get("models"), MODELS), "all9_qualification_missing")
    expected_policies = {}
    for policy in rule["policies"]:
        require(policy in decisions, "qualification_policy_unresolved")
        expected_policies[policy] = {"policy_id": decisions[policy]["record"]["policy_id"],
                                   "sha256": decisions[policy]["identity"]["sha256"]}
    require(equal(record.get("policy_bindings"), expected_policies), "qualification_policy_binding_mismatch")
    dependencies = QUALIFICATION_BINDINGS.get(identifier, [])
    require(all(key in qualifications for key in dependencies), "qualification_prerequisite_unresolved")
    expected_dependencies = {key: qualifications[key]["identity"]["sha256"] for key in dependencies}
    require(equal(record.get("prerequisite_qualifications", {}), expected_dependencies), "qualification_prerequisite_mismatch")
    require(isinstance(record.get("claims"), dict) and all(record["claims"].get(key) is True for key in rule["claims"]),
            "qualification_claims_incomplete")
    evidence = record.get("evidence")
    require(isinstance(evidence, list) and bool(evidence), "qualification_has_no_evidence")
    for ref in evidence:
        read_ref(ref, roots)
    if identifier == "daily_weather_comparison":
        statuses = record.get("daily_pair_status")
        require(isinstance(statuses, dict) and set(statuses) == {"2020-10-03", "2020-10-22", "2021-01-01", "2021-01-02"},
                "daily_pair_scope_mismatch")
        require(all(statuses[key] == "native_all31_qualified" for key in ("2021-01-01", "2021-01-02"))
                and all(statuses[key] in ("native_all31_qualified", "provisional_cache") for key in ("2020-10-03", "2020-10-22")),
                "daily_native_or_provisional_status_missing")
        require(record.get("source_recipe_adopted") is False, "daily_comparison_does_not_adopt_source")
    if identifier == "reference_preservation_snapshot":
        snapshot = read_ref(record.get("preservation_snapshot"), roots)
        require(snapshot.get("kind") == "weather_to_refit_reference_preservation_snapshot"
                and snapshot.get("hash_checks_completed") is True
                and isinstance(snapshot.get("checked_references"), list) and bool(snapshot["checked_references"]),
                "verified_preservation_snapshot_required")
        for ref in snapshot["checked_references"]:
            read_ref(ref, roots, json_document=False)
    if identifier not in ("reference_preservation_snapshot", "daily_weather_comparison", "versioned_input_release", "reference_replacement_record"):
        if identifier == "source_edition_availability":
            register = read_ref(record.get("source_origin_register"), roots)
            require(register.get("kind") == "weather_to_refit_source_origin_edition_register"
                    and register.get("older_nldas_edition_policy") == "recovered_original_editions_only",
                    "original_edition_register_required")
            rows = register.get("records")
            require(isinstance(rows, list) and bool(rows), "source_origin_register_empty")
            pairs = set()
            for row in rows:
                require(isinstance(row, dict) and isinstance(row.get("source_id"), str)
                        and IDENTIFIER.fullmatch(row["source_id"]), "invalid_registered_source")
                try:
                    date.fromisoformat(row["origin"])
                except (KeyError, TypeError, ValueError):
                    raise ContractError("invalid_source_origin") from None
                pair = (row["source_id"], row["origin"])
                require(pair not in pairs, "duplicate_source_origin")
                pairs.add(pair)
                require(row.get("availability_by_cutoff_established") is True, "source_origin_availability_unestablished")
                refs = row.get("publication_evidence")
                require(isinstance(refs, list) and bool(refs), "source_publication_evidence_missing")
                for ref in refs:
                    read_ref(ref, roots)
                if row["source_id"].startswith("nldas_"):
                    require(row.get("family") == "older_nldas", "older_NLDAS_family_not_explicit")
                if row.get("family") == "older_nldas":
                    require(row.get("edition_class") == "recovered_original", "current_NLDAS_reconstruction_not_eligible")
                    read_ref(row.get("original_object_manifest"), roots)
            coverage = register.get("required_source_origins")
            release_scope = register.get("release_scope", {})
            origins = release_scope.get("origins")
            require(isinstance(origins, list) and bool(origins) and all(isinstance(origin, str) and origin in ORIGINS for origin in origins)
                    and len(set(origins)) == len(origins), "finite_selected_release_origins_required")
            source_ids = {"usgs_discharge", "nwm_discharge", "glofas_discharge",
                          "gefs_forecast_precipitation", "gefs_forecast_soil"}
            source_ids.update(decisions["weather_recipe_support_and_boundary"]["record"]["choice"]["source_ids"])
            require(equal(release_scope.get("source_ids"), sorted(source_ids)), "selected_source_scope_mismatch")
            require(equal(record.get("release_scope"), release_scope), "qualification_release_scope_mismatch")
            required_pairs = {(source_id, origin) for source_id in source_ids for origin in origins}
            require(isinstance(coverage, list) and len(coverage) == len(required_pairs)
                    and set(tuple(row) for row in coverage) == pairs == required_pairs, "source_origin_coverage_mismatch")
            return record
        code = record.get("code_files")
        require(isinstance(code, list) and bool(code), "qualification_code_identity_missing")
        for ref in code:
            require(ref.get("root") == "repository", "qualification_code_must_bind_current_repository")
            read_ref(ref, roots, json_document=False)
    if identifier == "final_production_method":
        selected = decisions["numerical_method_and_controls"]["record"]["choice"]["method_by_model"]
        require(equal(record.get("method_by_model"), selected), "qualified_method_differs_from_user_decision")
        for policy in ("numerical_method_and_controls", "statistical_selection_and_assessment"):
            require(qualified_at >= receipt_time(decisions[policy]["record"]["decided_at_utc"]),
                    "production_qualification_predates_scientific_decision")
        specs = record.get("qualified_model_specifications")
        require(isinstance(specs, dict) and set(specs) == set(MODELS), "qualified_model_specifications_missing")
        for ref in specs.values():
            read_ref(ref, roots)
    if identifier == "versioned_input_release":
        require(equal(record.get("release_scope"), qualifications["source_edition_availability"]["record"].get("release_scope")),
                "input_release_scope_not_edition_qualified")
        manifests = record.get("origin_manifests")
        require(isinstance(manifests, dict) and set(manifests) == set(record["release_scope"]["origins"]),
                "qualified_origin_manifest_map_missing")
        for ref in manifests.values():
            read_ref(ref, roots)
    approval = {"pilot_measurements": "named_pilot_approval", "calibration_selection_freeze": "named_calibration_approval",
                "assessment_results": "named_assessment_approval"}.get(identifier)
    if approval:
        approved = decisions[approval]["record"]["choice"].get("run_plan")
        read_ref(approved, roots)
        require(record.get("approved_run_plan_sha256") == approved["sha256"], "qualification_named_plan_mismatch")
    return record


def validate_run_plan(record, stage, decisions, qualifications, roots):
    require(record.get("kind") == "weather_to_refit_named_run_plan" and record.get("schema_version") == 1,
            "wrong_run_plan_kind")
    require(record.get("contract_id") == CONTRACT_ID and record.get("stage") == stage
            and record.get("study_invariants_sha256") == invariant_digest(), "run_plan_study_or_stage_mismatch")
    required_bindings = ["versioned_input_release", "all9_observation_mask_preparation",
                         "all9_compact_preparation", "final_production_method"]
    if stage == "assessment_campaign":
        required_bindings.append("calibration_selection_freeze")
    expected = {}
    for key in required_bindings:
        require(key in qualifications, "run_plan_qualification_unresolved")
        expected[key] = qualifications[key]["identity"]["sha256"]
    for key in ("numerical_method_and_controls", "statistical_selection_and_assessment"):
        require(key in decisions, "run_plan_decision_unresolved")
        expected[key] = decisions[key]["identity"]["sha256"]
    require(equal(record.get("prerequisite_sha256"), expected), "run_plan_prerequisites_changed")
    runs = record.get("runs")
    require(isinstance(runs, list) and 0 < len(runs) <= 10000, "finite_named_runs_required")
    names = set()
    for run in runs:
        require(isinstance(run, dict) and isinstance(run.get("run_id"), str)
                and IDENTIFIER.fullmatch(run["run_id"]) and run["run_id"] not in names, "invalid_or_duplicate_run_id")
        names.add(run["run_id"])
        require(run.get("model") in MODELS and run.get("history_start") == "1993-01-01", "run_model_or_history_mismatch")
        try:
            origin = date.fromisoformat(run["origin"])
        except (KeyError, TypeError, ValueError):
            raise ContractError("invalid_run_origin") from None
        require(origin.isoformat() in ORIGINS, "run_origin_not_registered")
        require(run["origin"] in qualifications["versioned_input_release"]["record"]["release_scope"]["origins"],
                "run_origin_outside_qualified_release")
        require(run.get("role") == {"full_history_pilots": "pilot", "calibration_campaign": "calibration",
                                    "assessment_campaign": "assessment"}[stage], "run_role_mismatch")
        if stage in ("calibration_campaign", "assessment_campaign"):
            key = "calibration_origins" if stage == "calibration_campaign" else "assessment_origins"
            require(run["origin"] in decisions["statistical_selection_and_assessment"]["record"]["choice"][key],
                    "run_origin_outside_approved_role")
        for key in ("input_manifest", "model_specification"):
            read_ref(run.get(key), roots)
        require(equal(run["input_manifest"], qualifications["versioned_input_release"]["record"]["origin_manifests"][run["origin"]]),
                "run_input_manifest_not_qualified")
        require(equal(run["model_specification"], qualifications["final_production_method"]["record"]["qualified_model_specifications"][run["model"]]),
                "run_model_specification_not_qualified")
    resources = record.get("resource_limits", {})
    for key in ("wall_seconds", "workers", "memory_bytes", "scratch_bytes", "retained_bytes"):
        require(type(resources.get(key)) is int and resources[key] > 0, "explicit_positive_resource_limits_required")
    return record


def evaluate(contract, roots, *, target="full_history_pilots", candidate_plan=None):
    validate_contract(contract)
    require(target in STAGES, "unknown_stage")
    existing, errors = {}, []
    for identifier, entry in contract["existing_evidence"].items():
        try:
            require(entry.get("scope") in ("source_fixture_only", "bounded_algorithm_only", "preparation_only"), "invalid_existing_evidence_scope")
            record = read_ref(entry.get("receipt"), roots)
            require(isinstance(entry.get("assertions"), list) and bool(entry["assertions"]), "existing_evidence_assertions_missing")
            for assertion in entry["assertions"]:
                require(equal(lookup(record, assertion["path"]), assertion["equals"]), "existing_evidence_claim_mismatch")
            existing[identifier] = {"status": "verified_within_recorded_scope", "scope": entry["scope"]}
        except (ContractError, KeyError, TypeError) as error:
            existing[identifier] = {"status": "invalid", "reason": str(error) if isinstance(error, ContractError) else "malformed_existing_evidence"}
            errors.append("existing_evidence:" + identifier)
    decisions, decision_status = {}, {}
    for identifier, slot in contract["decisions"].items():
        try:
            record = validate_decision(identifier, slot, roots)
            decisions[identifier] = {"record": record, "identity": slot["receipt"]}
            decision_status[identifier] = {"status": "approved", "policy_id": record["policy_id"]}
        except ContractError as error:
            decision_status[identifier] = {"status": "blocked", "reason": str(error)}
    qualifications, qualification_status = {}, {}
    for identifier, slot in contract["qualifications"].items():
        try:
            record = validate_qualification(identifier, slot, decisions, roots, qualifications)
            qualifications[identifier] = {"record": record, "identity": slot["receipt"]}
            qualification_status[identifier] = {"status": "qualified", "scope": record["scope"]}
        except ContractError as error:
            qualification_status[identifier] = {"status": "blocked", "reason": str(error)}
    stages = {}
    for name, rule in STAGES.items():
        blockers = list(errors)
        blockers += ["stage_not_complete:" + item for item in rule["after"] if not stages[item]["completed"]]
        blockers += ["decision:" + item for item in rule["decisions"] if item not in decisions]
        blockers += ["qualification:" + item for item in rule["qualifications"] if item not in qualifications]
        if name in RUN_APPROVALS and RUN_APPROVALS[name] in decisions:
            try:
                approved_ref = decisions[RUN_APPROVALS[name]]["record"]["choice"].get("run_plan")
                approved_plan = read_ref(approved_ref, roots)
                validate_run_plan(approved_plan, name, decisions, qualifications, roots)
                if target == name:
                    require(candidate_plan is not None, "candidate_named_run_plan_required")
                    require(equal(candidate_plan, approved_ref), "candidate_plan_not_approved")
                    read_ref(candidate_plan, roots)
            except (ContractError, AttributeError) as error:
                blockers.append("named_plan:" + (str(error) if isinstance(error, ContractError) else "malformed_approval_choice"))
        completed = not blockers and all(item in decisions or item in qualifications for item in rule["outputs"])
        stages[name] = {"prerequisites_met": not blockers, "completed": completed,
                        "missing_completion_records": [item for item in rule["outputs"] if item not in decisions and item not in qualifications],
                        "blockers": blockers}
    return {"schema_version": 1, "kind": "weather_to_refit_readiness_report", "contract_id": CONTRACT_ID,
            "study_invariants_sha256": invariant_digest(), "target_stage": target,
            "ready_for_requested_stage": stages[target]["prerequisites_met"],
            "target_stage_completed": stages[target]["completed"], "existing_evidence": existing,
            "decisions": decision_status, "qualifications": qualification_status, "stages": stages,
            "production_ready": stages["production_method_qualification"]["completed"],
            "model_runs_launched": 0, "source_requests_made": 0,
            "approval_inferred_from_implementation_or_fixture": False,
            "checker_never_launches_work": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, default=Path(__file__).resolve().parents[1] / "config/weather_to_refit_stage_contract_20261207.json")
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--runtime-root", type=Path)
    parser.add_argument("--stage", choices=list(STAGES), default="full_history_pilots")
    parser.add_argument("--candidate-plan-identity", type=Path, help="JSON identity object for the exact named plan; no launch is performed")
    args = parser.parse_args()
    try:
        roots = {"repository": args.repository_root}
        if args.runtime_root is not None:
            roots["runtime"] = args.runtime_root
        with args.contract.open("rb") as handle:
            raw = handle.read(MAX_DOCUMENT_BYTES + 1)
        require(len(raw) <= MAX_DOCUMENT_BYTES, "contract_too_large")
        candidate = None
        if args.candidate_plan_identity:
            with args.candidate_plan_identity.open("rb") as handle:
                candidate_raw = handle.read(MAX_DOCUMENT_BYTES + 1)
            require(len(candidate_raw) <= MAX_DOCUMENT_BYTES, "candidate_identity_too_large")
            candidate = parse_json(candidate_raw)
        report = evaluate(parse_json(raw), roots, target=args.stage, candidate_plan=candidate)
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
        return 0 if report["ready_for_requested_stage"] else 2
    except (ContractError, OSError, TypeError, KeyError, AttributeError) as error:
        print(json.dumps({"kind": "weather_to_refit_readiness_error", "ready_for_requested_stage": False,
                          "reason": str(error) if isinstance(error, ContractError) else "invalid_or_unreadable_contract_or_evidence",
                          "checker_never_launches_work": True, "model_runs_launched": 0, "source_requests_made": 0}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
