"""Synthetic metadata only: no network, credentials, model runs or real approvals."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("weather_readiness", ROOT / "scripts/check_weather_to_refit_readiness.py")
m = importlib.util.module_from_spec(loader)
loader.loader.exec_module(m)
MISSING = object()


class World:
    def __init__(self, directory):
        self.root = directory / "repository"
        self.root.mkdir()
        self.roots = {"repository": self.root, "runtime": directory / "fixture_runtime"}
        self.roots["runtime"].mkdir()
        self.counter = 0
        self.contract = json.loads((ROOT / "config/weather_to_refit_stage_contract_20261207.json").read_text())
        self.contract["decisions"] = {key: {"status": "pending", "receipt": None} for key in m.DECISIONS}
        self.contract["qualifications"] = {key: {"status": "pending", "receipt": None} for key in m.QUALIFICATIONS}
        self.decisions, self.qualifications = {}, {}
        self.proof = self.put("synthetic_proof", {"kind": "synthetic_metadata_not_real_scientific_evidence"})
        code = self.root / "fixture_code.R"
        code.write_text("# Synthetic code identity; no inference algorithm.\n")
        self.code = self.ident(code)
        for key, claims in m.EXISTING_CLAIMS.items():
            record = {}
            for path, value in claims:
                node = record
                for token in path[:-1]:
                    node = node.setdefault(token, {})
                node[path[-1]] = value
            self.contract["existing_evidence"][key]["receipt"] = self.put(key, record)

    def ident(self, path):
        raw = path.read_bytes()
        return {"root": "repository", "path": path.relative_to(self.root).as_posix(),
                "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def put(self, name, record):
        self.counter += 1
        path = self.root / (name + "_" + str(self.counter) + ".json")
        path.write_text(json.dumps(record, allow_nan=False) + "\n")
        return self.ident(path)

    def base(self, kind, key):
        return {"schema_version": 1, "kind": kind, "contract_id": m.CONTRACT_ID,
                "requirement_id": key, "study_invariants_sha256": m.invariant_digest()}

    def decision(self, key, choice=MISSING, **changes):
        if choice is MISSING:
            choice = {"synthetic_policy": True}
            if key == "historical_edition_policy":
                choice = {"accepted_policy": "recovered_original_editions_only"}
            elif key == "weather_recipe_support_and_boundary":
                choice = {"source_ids": ["nldas_fora_precipitation", "nldas_noah_soil"]}
            elif key == "numerical_method_and_controls":
                choice = {"method_by_model": {model: "synthetic_fixture_method" for model in m.MODELS},
                          "effective_control_specification": self.proof}
            elif key == "statistical_selection_and_assessment":
                choice = {"calibration_origins": ["2021-01-23"], "assessment_origins": ["2022-01-18"],
                          "scoring_and_selection_specification": self.proof}
            elif key == "bounded_comparison_scope":
                choice = {"authorized": True, "request_plan": self.proof}
        record = {**self.base("weather_to_refit_user_decision", key), "status": "approved",
                  "policy_id": "synthetic_" + key, "choice": choice,
                  "decided_at_utc": "2026-12-08T00:00:00Z",
                  "approval_basis": {"authority": "user", "message_reference": "synthetic:message:1",
                                     "quote": "Synthetic user choice for offline testing only."}, **changes}
        self.decisions[key] = record
        self.contract["decisions"][key] = {"status": "approved", "receipt": self.put(key, record)}
        return record

    def edition_register(self, origins=None):
        origins = origins or ["2021-01-23"]
        source_ids = sorted({"usgs_discharge", "nwm_discharge", "glofas_discharge", "gefs_forecast_precipitation",
                             "gefs_forecast_soil", *self.decisions["weather_recipe_support_and_boundary"]["choice"]["source_ids"]})
        records = []
        for source in source_ids:
            for origin in origins:
                records.append({"source_id": source, "origin": origin,
                    "family": "older_nldas" if source.startswith("nldas_") else "synthetic_other_source",
                    "edition_class": "recovered_original", "availability_by_cutoff_established": True,
                    "publication_evidence": [self.proof], "original_object_manifest": self.proof})
        return {"kind": "weather_to_refit_source_origin_edition_register",
                "older_nldas_edition_policy": "recovered_original_editions_only",
                "release_scope": {"origins": origins, "source_ids": source_ids},
                "required_source_origins": [[row["source_id"], row["origin"]] for row in records], "records": records}

    def qualification(self, key, **changes):
        rule = m.QUALIFICATIONS[key]
        record = {**self.base("weather_to_refit_qualification", key), "status": "qualified", "scope": rule["scope"],
            "qualified_at_utc": "2026-12-08T01:00:00Z", "models": m.MODELS if rule["all9"] else [],
            "policy_bindings": {policy: {"policy_id": self.decisions[policy]["policy_id"],
                "sha256": self.contract["decisions"][policy]["receipt"]["sha256"]} for policy in rule["policies"]},
            "prerequisite_qualifications": {name: self.contract["qualifications"][name]["receipt"]["sha256"]
                for name in m.QUALIFICATION_BINDINGS.get(key, [])},
            "claims": {name: True for name in rule["claims"]}, "evidence": [self.proof], "code_files": [self.code]}
        if key == "reference_preservation_snapshot":
            record["preservation_snapshot"] = self.put("preservation", {"kind": "weather_to_refit_reference_preservation_snapshot",
                "hash_checks_completed": True, "checked_references": [self.proof]})
        if key == "daily_weather_comparison":
            record["daily_pair_status"] = {"2020-10-03": "provisional_cache", "2020-10-22": "provisional_cache",
                                          "2021-01-01": "native_all31_qualified", "2021-01-02": "native_all31_qualified"}
            record["source_recipe_adopted"] = False
        if key == "source_edition_availability":
            register = self.edition_register()
            record.update(release_scope=register["release_scope"], source_origin_register=self.put("source_register", register))
        if key == "versioned_input_release":
            record["release_scope"] = self.qualifications["source_edition_availability"]["release_scope"]
            record["origin_manifests"] = {origin: self.proof for origin in record["release_scope"]["origins"]}
        if key == "final_production_method":
            record["method_by_model"] = self.decisions["numerical_method_and_controls"]["choice"]["method_by_model"]
            record["qualified_model_specifications"] = {model: self.proof for model in m.MODELS}
        approval = {"pilot_measurements": "named_pilot_approval", "calibration_selection_freeze": "named_calibration_approval",
                    "assessment_results": "named_assessment_approval"}.get(key)
        if approval:
            record["approved_run_plan_sha256"] = self.decisions[approval]["choice"]["run_plan"]["sha256"]
        record.update(changes)
        self.qualifications[key] = record
        self.contract["qualifications"][key] = {"status": "qualified", "receipt": self.put(key, record)}
        return record

    def production(self):
        for key in ["bounded_comparison_scope", *m.INPUT_DECISIONS, "numerical_method_and_controls", "statistical_selection_and_assessment"]:
            self.decision(key)
        for key in ["reference_preservation_snapshot", "daily_weather_comparison", "source_edition_availability", "versioned_input_release",
                    "all9_observation_mask_preparation", "all9_compact_preparation", "final_production_method"]:
            self.qualification(key)

    def plan(self, stage="full_history_pilots", **changes):
        dependencies = ["versioned_input_release", "all9_observation_mask_preparation", "all9_compact_preparation", "final_production_method"]
        if stage == "assessment_campaign":
            dependencies.append("calibration_selection_freeze")
        bindings = {key: self.contract["qualifications"][key]["receipt"]["sha256"] for key in dependencies}
        bindings.update({key: self.contract["decisions"][key]["receipt"]["sha256"] for key in
                        ("numerical_method_and_controls", "statistical_selection_and_assessment")})
        record = {"schema_version": 1, "kind": "weather_to_refit_named_run_plan", "contract_id": m.CONTRACT_ID,
            "stage": stage, "study_invariants_sha256": m.invariant_digest(), "prerequisite_sha256": bindings,
            "runs": [{"run_id": "synthetic_run_1", "model": "N-M-T1", "history_start": "1993-01-01", "origin": "2021-01-23",
                      "role": {"full_history_pilots": "pilot", "calibration_campaign": "calibration", "assessment_campaign": "assessment"}[stage],
                      "input_manifest": self.proof, "model_specification": self.proof}],
            "resource_limits": {key: 1 for key in ("wall_seconds", "workers", "memory_bytes", "scratch_bytes", "retained_bytes")}, **changes}
        return record

    def approve_plan(self, record):
        identity = self.put("named_plan", record)
        self.decision(m.RUN_APPROVALS[record["stage"]], {"authorized": True, "run_plan": identity})
        return identity

    def report(self, **kwargs):
        return m.evaluate(self.contract, self.roots, **kwargs)


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def test_current_register_preserves_scope_and_does_not_invent_production(world):
    result = world.report()
    assert all(row["status"] == "verified_within_recorded_scope" for row in result["existing_evidence"].values())
    assert not result["stages"]["preserve_references"]["completed"]
    assert not result["production_ready"] and not result["ready_for_requested_stage"]
    assert result["model_runs_launched"] == result["source_requests_made"] == 0
    assert not result["approval_inferred_from_implementation_or_fixture"]


@pytest.mark.parametrize("change", ["history", "cycle", "members", "models", "editions", "stages", "decision", "existing"])
def test_settled_invariants_and_mandatory_graph_cannot_be_silently_weakened(world, change):
    c = world.contract
    if change == "history": c["settled_invariants"]["historical_calendar_start"] = "2010-01-01"
    if change == "cycle": c["settled_invariants"]["gefs_issue_day_offset"] = 0
    if change == "members": c["settled_invariants"]["gefs_members"] = [0]
    if change == "models": c["settled_invariants"]["models"] = m.MODELS[:-1]
    if change == "editions": c["settled_invariants"]["older_nldas_edition_policy"] = "equivalent_current_netcdf"
    if change == "stages": c["stages"]["full_history_pilots"]["after"] = []
    if change == "decision": del c["decisions"]["utc_gauge_quality_and_availability"]
    if change == "existing": del c["existing_evidence"]["nldas_native_fixture"]
    with pytest.raises(m.ContractError): world.report()


def test_false_scientific_choice_can_be_explicitly_approved_without_becoming_an_execution_approval(world):
    world.decision("weather_conditioning", False)
    assert world.report()["decisions"]["weather_conditioning"]["status"] == "approved"
    world.decision("named_pilot_approval", {"authorized": False})
    assert world.report()["decisions"]["named_pilot_approval"]["reason"] == "explicit_scope_authorization_required"


@pytest.mark.parametrize("changes,reason", [
    ({"approval_basis": {"authority": "agent", "message_reference": "fixture", "quote": "fixture"}}, "missing_explicit_user_basis"),
    ({"contract_id": "other_contract"}, "wrong_receipt_requirement"),
    ({"study_invariants_sha256": "0"*64}, "receipt_study_mismatch"),
    ({"decided_at_utc": "2026-12-08T00:00:00"}, "offset_required_in_receipt_timestamp"),
    ({"choice": None}, "unapproved_decision_receipt"),
])
def test_decision_receipts_require_explicit_matching_user_basis(world, changes, reason):
    world.decision("weather_conditioning", **changes)
    assert world.report()["decisions"]["weather_conditioning"]["reason"] == reason


def test_original_edition_only_policy_cannot_be_replaced_by_equivalence(world):
    world.decision("historical_edition_policy", {"accepted_policy": "equivalent_current_netcdf"})
    assert world.report()["decisions"]["historical_edition_policy"]["reason"] == "older_NLDAS_requires_recovered_original_editions"


def test_source_fixture_cannot_be_promoted_to_production_by_changing_a_status(world):
    world.contract["qualifications"]["final_production_method"] = {
        "status": "qualified", "receipt": world.contract["existing_evidence"]["nldas_native_fixture"]["receipt"]}
    result = world.report()
    assert result["qualifications"]["final_production_method"]["reason"] == "wrong_receipt_kind"
    assert not result["production_ready"]


def test_one_origin_release_is_sufficient_for_one_named_pilot_without_qualifying_all51(world):
    world.production()
    identity = world.approve_plan(world.plan())
    result = world.report(candidate_plan=identity)
    assert len(world.qualifications["versioned_input_release"]["release_scope"]["origins"]) == 1
    assert result["production_ready"] and result["ready_for_requested_stage"]
    assert not result["target_stage_completed"]  # Permission/readiness is not execution.
    assert not result["stages"]["calibration_campaign"]["prerequisites_met"]


def test_statistical_agreement_does_not_require_expanded_input_release(world):
    for key in ["bounded_comparison_scope", *m.INPUT_DECISIONS]: world.decision(key)
    for key in ["reference_preservation_snapshot", "daily_weather_comparison", "all9_observation_mask_preparation", "all9_compact_preparation"]:
        world.qualification(key)
    result = world.report(target="statistical_agreement")
    assert result["ready_for_requested_stage"] and not result["target_stage_completed"]
    assert not result["production_ready"]


@pytest.mark.parametrize("change,reason", [
    ("scope", "qualification_scope_mismatch"), ("models", "all9_qualification_missing"),
    ("policies", "qualification_policy_binding_mismatch"), ("claims", "qualification_claims_incomplete"),
    ("date", "production_qualification_predates_scientific_decision"), ("method", "qualified_method_differs_from_user_decision"),
])
def test_final_method_qualification_must_match_selected_methods_and_follow_decisions(world, change, reason):
    world.production()
    record = copy.deepcopy(world.qualifications["final_production_method"])
    if change == "scope": record["scope"] = "bounded_algorithm_preparation"
    if change == "models": record["models"] = m.MODELS[:-1]
    if change == "policies": record["policy_bindings"] = {}
    if change == "claims": record["claims"]["selected_methods_qualified_after_user_decision"] = 1
    if change == "date": record["qualified_at_utc"] = "2026-12-07T23:00:00Z"
    if change == "method": record["method_by_model"]["exAL-M-T1"] = "other_method"
    world.qualification("final_production_method", **record)
    result = world.report()
    assert result["qualifications"]["final_production_method"]["reason"] == reason
    assert not result["production_ready"]


def test_changed_current_code_invalidates_production_qualification(world):
    world.production()
    (world.root/world.code["path"]).write_text("changed code\n")
    result = world.report()
    assert result["qualifications"]["all9_observation_mask_preparation"]["reason"] == "evidence_identity_mismatch"
    assert result["qualifications"]["final_production_method"]["reason"] == "qualification_prerequisite_unresolved"
    assert not result["production_ready"]


@pytest.mark.parametrize("change,reason", [("current_edition", "current_NLDAS_reconstruction_not_eligible"),
                                          ("missing_source", "source_origin_coverage_mismatch"),
                                          ("missing_publication", "source_origin_availability_unestablished")])
def test_source_register_requires_selected_source_coverage_and_originals(world, change, reason):
    world.production()
    register = world.edition_register()
    if change == "current_edition":
        next(row for row in register["records"] if row["family"] == "older_nldas")["edition_class"] = "equivalent_current_netcdf"
    if change == "missing_source": register["records"].pop()
    if change == "missing_publication": register["records"][0]["availability_by_cutoff_established"] = False
    world.qualification("source_edition_availability", source_origin_register=world.put("changed_register", register))
    assert world.report()["qualifications"]["source_edition_availability"]["reason"] == reason


@pytest.mark.parametrize("change,reason", [("outside_release", "run_origin_outside_qualified_release"),
    ("old_history", "run_model_or_history_mismatch"), ("duplicate", "invalid_or_duplicate_run_id"),
    ("resource", "explicit_positive_resource_limits_required"), ("wrong_binding", "run_plan_prerequisites_changed")])
def test_named_full_history_plan_is_finite_scoped_and_matches_current_evidence(world, change, reason):
    world.production()
    plan = world.plan()
    if change == "outside_release": plan["runs"][0]["origin"] = "2021-06-07"
    if change == "old_history": plan["runs"][0]["history_start"] = "1987-01-01"
    if change == "duplicate": plan["runs"].append(copy.deepcopy(plan["runs"][0]))
    if change == "resource": plan["resource_limits"]["workers"] = True
    if change == "wrong_binding": plan["prerequisite_sha256"]["final_production_method"] = "0"*64
    identity = world.approve_plan(plan)
    assert "named_plan:"+reason in world.report(candidate_plan=identity)["stages"]["full_history_pilots"]["blockers"]


def test_approval_does_not_cover_another_or_unspecified_plan(world):
    world.production()
    identity = world.approve_plan(world.plan())
    assert "named_plan:candidate_named_run_plan_required" in world.report()["stages"]["full_history_pilots"]["blockers"]
    other = world.put("other_plan", world.plan())
    assert other != identity
    assert "named_plan:candidate_plan_not_approved" in world.report(candidate_plan=other)["stages"]["full_history_pilots"]["blockers"]


@pytest.mark.parametrize("field,reason", [("input_manifest", "run_input_manifest_not_qualified"),
                                         ("model_specification", "run_model_specification_not_qualified")])
def test_named_approval_cannot_substitute_unqualified_inputs_or_model_specifications(world, field, reason):
    world.production()
    plan = world.plan()
    plan["runs"][0][field] = world.put("different_unqualified_artifact", {"not_the_qualified_artifact": True})
    identity = world.approve_plan(plan)
    assert "named_plan:" + reason in world.report(candidate_plan=identity)["stages"]["full_history_pilots"]["blockers"]


@pytest.mark.parametrize("path", ["../outside.json", "/absolute.json", "a/../b.json", "a//b.json", "a\\b.json"])
def test_relative_evidence_paths_cannot_escape_or_change_meaning(world, path):
    ref = {**world.proof, "path": path}
    with pytest.raises(m.ContractError): m.read_ref(ref, world.roots)


def test_symlink_escape_and_identity_size_changes_are_rejected(world, tmp_path):
    outside = tmp_path/'outside.json';outside.write_text('{}')
    link = world.root/'escape.json';link.symlink_to(outside)
    with pytest.raises(m.ContractError, match="outside_root"):
        m.read_ref({**world.proof, "path": "escape.json"}, world.roots)
    for changed in [{"bytes": True}, {"bytes": m.MAX_DOCUMENT_BYTES+1}, {"sha256": "0"*64}]:
        with pytest.raises(m.ContractError): m.read_ref({**world.proof, **changed}, world.roots)


def test_duplicate_json_keys_and_nonfinite_numbers_are_not_silently_accepted():
    for raw in [b'{"kind":1,"kind":2}', b'{"a":NaN}', b'{"a":Infinity}']:
        with pytest.raises(m.ContractError): m.parse_json(raw)


def test_cli_is_read_only_and_blocked_is_a_normal_report(world, monkeypatch, capsys):
    path = world.root/'contract.json';path.write_text(json.dumps(world.contract))
    def forbidden(*args, **kwargs): pytest.fail("Readiness checker must not execute, request or mutate")
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    monkeypatch.setattr(sys, "argv", ['check', '--contract', str(path), '--repository-root', str(world.root)])
    assert m.main() == 2
    result = json.loads(capsys.readouterr().out)
    assert result["kind"] == "weather_to_refit_readiness_report"
    assert not result["ready_for_requested_stage"] and result["checker_never_launches_work"]


def test_malformed_config_returns_closed_cli_status_without_dumping_contents(world, monkeypatch, capsys):
    path = world.root/'bad.json';path.write_text('{"PRIVATE_SENTINEL": NaN}')
    monkeypatch.setattr(sys, "argv", ['check', '--contract', str(path)])
    assert m.main() == 2
    result = capsys.readouterr().out
    assert "PRIVATE_SENTINEL" not in result and '"model_runs_launched": 0' in result
