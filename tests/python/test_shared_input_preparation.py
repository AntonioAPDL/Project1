"""Offline pinned-evidence progress checks; no network, inference or live data."""
from datetime import date, timedelta
import hashlib
import importlib.util
import json
from pathlib import Path
import socket

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("shared_inputs_check", ROOT / "scripts/check_shared_input_preparation.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


class World:
    def __init__(self, tmp):
        self.repository = tmp / "repository"
        self.runtime = tmp / "runtime"
        self.repository.mkdir()
        self.runtime.mkdir()
        self.origins = sorted({(date(2021, 1, 23) + timedelta(days=15*k)).isoformat() for k in range(47)}
                              | {"2021-11-12", "2021-12-21", "2022-05-11", "2022-12-25"})
        self.docs = {
            "stage_contract": {"settled_invariants": {
                "registered_input_origins": self.origins.copy(), "models": list(mod.MODEL_NAMES),
                "older_nldas_edition_policy": "recovered_original_editions_only",
                "full_history_fitting_requires_named_user_approval": True,
                "historical_calendar_start": "1993-01-01", "information_cutoff": "T23:59:00Z",
                "historical_publication_policy": "reconstruct_original_availability",
                "source_adoption_or_edition_assumption_requires_user_decision": True,
                "reference_replacement_requires_separate_user_approval": True,
                "gefs_issue_day_offset": -1,
                "gefs_issue_hour_utc": 0, "gefs_last_native_lead_hours": 720,
                "forecast_target_day_offsets": list(range(1,29)), "gefs_members": list(range(31))}},
            "cfs_execution": {
                "model_fits_started": 0, "source_recipe_adopted": False,
                "full_history_retrieval_started": False, "article_modified": False,
                "numerical_cfs": {"successful_native_response_count": 0, "verified_native_field_count": 0,
                                  "verified_daily_row_count": 0, "real_numerical_result_replayed": False},
                "source_qualification_gates": {"early": {"availability": "UNKNOWN"},
                                               "modern": {"availability": "UNKNOWN"}}},
            "gefs_pilot": {
                "study_origin": "2021-01-23", "weather_issue_date": "2021-01-22",
                "time_contract": "gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h",
                "status": "complete", "complete_28_day_path": True, "all31_means_qualified": True,
                "completed_tasks": 3472, "total_tasks": 3472, "native_rows": 6944,
                "first_publication_proven": False, "remaining_50_full_paths_started": False,
                "source_recipe_adopted": False, "model_fits_started": 0,
                "checks": {"native_rows": 6944, "complete_all31_coverage": True,
                           "retained_archive_timestamps_before_information_cutoff": True,
                           "first_publication_proven": False}},
            "archive_execution": {"status": {
                "gefs_origins_inventoried": 51, "gefs_inventory_complete": True,
                "gefs_offline_replay_verified": True, "gefs_complete_28_day_paths": 1,
                "gefs_paths_remaining_for_all51": 50, "gefs_completed_pilot_tasks": 3472,
                "gefs_total_pilot_tasks": 3472, "hydrological_fits_started": 0,
                "source_recipe_adopted": False, "new_model_input_release_complete": False,
                "production_ready": False}, "evidence": {}},
            "historical_qualification": {"usgs_utc_candidate": {
                "candidate_days": [{"date": f"1993-01-{i:02d}", "qualification_complete": i <= 12}
                                   for i in range(1,16)],
                "distinct_target_days": 15, "days_meeting_strict_quadrature_rule": 12,
                "full_1993_history_qualified": False, "historical_publication_vintage_reconstructed": False,
                "scientific_quality_policy_adopted": False}, "scope_status": {
                    "fitting_authorized": False, "new_weather_source_adopted": False,
                    "new_UTC_gauge_series_adopted": False, "hydrological_model_fits_started": 0}},
            "legacy_input_config": {"origins": [{"date": d, "role": "retained_fixture_role"} for d in self.origins],
                "common_start": "1993-01-01", "qualification_limits": {"vintages": "not certified"},
                "permissions": {"model_fitting": False, "reference_replacement": False, "article_changes": False}},
        }
        for key, kind in mod.EVIDENCE.items():
            self.docs[key]["kind"] = kind
            if key != "cfs_execution":
                self.docs[key]["schema_version"] = 1
        self.config = {"schema_version": 1, "kind": "shared_input_preparation_register", "scope": [1,2,3,4],
                       "origins": self.origins.copy(), "evidence": {}}
        self.config_path = self.repository / "register.json"
        self.save()

    def save(self):
        for key in mod.EVIDENCE:
            if key == "archive_execution":
                pilot = self.config["evidence"]["gefs_pilot"]
                self.docs[key]["evidence"]["gefs_pilot"] = {
                    "path": str(self.runtime / pilot["path"]), "bytes": pilot["bytes"], "sha256": pilot["sha256"]}
            root = "runtime" if key == "gefs_pilot" else "repository"
            path = (self.runtime if root == "runtime" else self.repository) / f"{key}.json"
            raw = json.dumps(self.docs[key]).encode()
            path.write_bytes(raw)
            self.config["evidence"][key] = {"root": root, "path": path.name, "bytes": len(raw),
                                             "sha256": hashlib.sha256(raw).hexdigest()}
        self.config_path.write_text(json.dumps(self.config))

    def audit(self):
        return mod.audit(self.config_path, self.repository, self.runtime)


@pytest.fixture
def world(tmp_path, monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("a status auditor must not use the network")
    monkeypatch.setattr(socket, "socket", no_network)
    return World(tmp_path)


def test_all51_one_numerical_path_zero_authoritative_and_nine_pending(world):
    report = world.audit()
    assert report["summary"] == {
        "registered_origins": 51, "gefs_origins_inventoried": 51,
        "forecast_numerically_complete_origins": 1, "forecast_paths_remaining": 50,
        "cfs_verified_native_fields": 0, "cfs_verified_daily_rows": 0,
        "gauge_sample_days": 15, "gauge_strict_complete_sample_days": 12,
        "authoritative_shared_bundles_with_qualifying_receipts": 0}
    assert len(report["origins"]) == 51
    completed = [r["origin"] for r in report["origins"] if r["numerical_daily_data"]["forecast_numerical_complete"]]
    assert completed == ["2021-01-23"]
    assert all(r["source_editions_and_access"] == r["shared_origin_views"] == "UNKNOWN" for r in report["origins"])
    assert all(r["numerical_daily_data"]["forecast_source_eligibility"] == "UNKNOWN" for r in report["origins"])
    assert {r["model"] for r in report["model_capabilities"]} == set(mod.MODEL_NAMES)
    assert all(r["status"] == "pending_qualification" for r in report["model_capabilities"])
    assert not report["model_fitting_authorized"] and report["model_fits_started_by_auditor"] == 0
    assert not report["source_recipe_adopted"] and not report["legacy_inputs"]["authoritative_for_new_recipe"]


def test_counts_are_derived_and_receipt_claims_are_not_native_replay(world):
    gauge = world.docs["historical_qualification"]["usgs_utc_candidate"]
    gauge["candidate_days"] = gauge["candidate_days"][:2]
    gauge["distinct_target_days"] = gauge["days_meeting_strict_quadrature_rule"] = 2
    world.save()
    report = world.audit()
    assert report["summary"]["gauge_sample_days"] == report["summary"]["gauge_strict_complete_sample_days"] == 2
    assert "nested native files not replayed" in report["verification_scope"]


@pytest.mark.parametrize("field,value", [("bytes", 0), ("sha256", "0"*64)])
def test_altered_evidence_identity_refused(world, field, value):
    world.config["evidence"]["gefs_pilot"][field] = value
    world.config_path.write_text(json.dumps(world.config))
    with pytest.raises(ValueError, match="identity mismatch"):
        world.audit()


def test_body_altered_after_register_refused(world):
    (world.runtime / "gefs_pilot.json").write_text("{}")
    with pytest.raises(ValueError, match="identity mismatch"):
        world.audit()


@pytest.mark.parametrize("target", ["register", "stage_contract", "legacy_input_config"])
def test_duplicate_or_mismatched_origin_calendar_refused(world, target):
    if target == "register":
        world.config["origins"].append(world.origins[-1])
        world.config_path.write_text(json.dumps(world.config))
    else:
        if target == "stage_contract":
            world.docs[target]["settled_invariants"]["registered_input_origins"] = world.origins[:-1]
        else:
            world.docs[target]["origins"][-1]["date"] = "2022-12-24"
        world.save()
    with pytest.raises(ValueError, match="origins|origin mismatch"):
        world.audit()


@pytest.mark.parametrize("path", ["../outside.json", "/tmp/outside.json", "sub/../gefs_pilot.json", "./gefs_pilot.json", "sub//file.json", "sub\\file.json"])
def test_invalid_evidence_paths_refused(world, path):
    world.config["evidence"]["gefs_pilot"]["path"] = path
    world.config_path.write_text(json.dumps(world.config))
    with pytest.raises(ValueError, match="path"):
        world.audit()


def test_evidence_symlink_file_and_directory_refused(world):
    original = world.runtime / "gefs_pilot.json"
    saved = world.runtime / "real.json"
    original.rename(saved)
    original.symlink_to(saved)
    with pytest.raises(ValueError, match="symlink"):
        world.audit()
    original.unlink()
    real_dir = world.runtime / "real_dir"
    real_dir.mkdir()
    saved.rename(real_dir / "data.json")
    (world.runtime / "alias").symlink_to(real_dir, target_is_directory=True)
    world.config["evidence"]["gefs_pilot"]["path"] = "alias/data.json"
    world.config_path.write_text(json.dumps(world.config))
    with pytest.raises(ValueError, match="symlink"):
        world.audit()


@pytest.mark.parametrize("key", list(mod.EVIDENCE))
def test_unexpected_bound_evidence_kind_refused(world, key):
    world.docs[key]["kind"] = "unqualified_alternative"
    world.save()
    with pytest.raises(ValueError, match="kind"):
        world.audit()


@pytest.mark.parametrize("change", ["version", "extra", "scope", "missing_evidence", "wrong_root"])
def test_unexpected_register_schema_refused(world, change):
    if change == "version": world.config["schema_version"] = True
    if change == "extra": world.config["launch"] = True
    if change == "scope": world.config["scope"].append(5)
    if change == "missing_evidence": del world.config["evidence"]["cfs_execution"]
    if change == "wrong_root": world.config["evidence"]["gefs_pilot"]["root"] = "external"
    world.config_path.write_text(json.dumps(world.config))
    with pytest.raises(ValueError): world.audit()


@pytest.mark.parametrize("change", ["wrong_origin", "wrong_issue", "wrong_tasks", "wrong_fields", "partial_coverage", "publication_conflict", "remaining_started"])
def test_pilot_complete_claim_requires_consistent_calendar_and_counts(world, change):
    pilot = world.docs["gefs_pilot"]
    if change == "wrong_origin": pilot["study_origin"] = "2021-01-24"
    if change == "wrong_issue": pilot["weather_issue_date"] = pilot["study_origin"]
    if change == "wrong_tasks": pilot["completed_tasks"] -= 1
    if change == "wrong_fields": pilot["native_rows"] -= 1
    if change == "partial_coverage": pilot["checks"]["complete_all31_coverage"] = False
    if change == "publication_conflict": pilot["first_publication_proven"] = True
    if change == "remaining_started": pilot["remaining_50_full_paths_started"] = True
    world.save()
    with pytest.raises(ValueError): world.audit()


def test_archive_pilot_identity_conflict_and_inflated_complete_count_refused(world):
    world.docs["archive_execution"]["status"]["gefs_complete_28_day_paths"] = 51
    world.save()
    with pytest.raises(ValueError, match="disagree"): world.audit()
    world.docs["archive_execution"]["status"]["gefs_complete_28_day_paths"] = 1
    world.save()
    path = world.repository / "archive_execution.json"
    changed = world.docs["archive_execution"]
    changed["evidence"]["gefs_pilot"]["sha256"] = "0"*64
    raw = json.dumps(changed).encode()
    path.write_bytes(raw)
    world.config["evidence"]["archive_execution"].update(mod._identity(raw))
    world.config_path.write_text(json.dumps(world.config))
    with pytest.raises(ValueError, match="identity conflict"): world.audit()


@pytest.mark.parametrize("key,path", [
    ("gefs_pilot", ("model_fits_started",)),
    ("legacy_input_config", ("permissions", "model_fitting")),
    ("archive_execution", ("status", "source_recipe_adopted")),
    ("historical_qualification", ("scope_status", "fitting_authorized")),
    ("cfs_execution", ("source_recipe_adopted",)),
])
def test_false_launch_or_source_adoption_claim_cannot_be_laundered(world, key, path):
    item = world.docs[key]
    for part in path[:-1]: item = item[part]
    item[path[-1]] = True
    world.save()
    with pytest.raises(ValueError): world.audit()


def test_gauge_duplicate_days_and_inconsistent_counts_refused(world):
    gauge = world.docs["historical_qualification"]["usgs_utc_candidate"]
    gauge["candidate_days"][-1]["date"] = gauge["candidate_days"][-2]["date"]
    world.save()
    with pytest.raises(ValueError, match="duplicate"): world.audit()


def test_cli_default_only_stdout_and_exclusive_output(world, capsys):
    args = ["--config", str(world.config_path), "--repository-root", str(world.repository),
            "--runtime-root", str(world.runtime)]
    before = {str(p): p.read_bytes() for p in world.repository.glob("*.json")}
    assert mod.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["model_fitting_authorized"] is False
    assert before == {str(p): p.read_bytes() for p in world.repository.glob("*.json")}
    output = world.runtime / "status.json"
    assert mod.main(args + ["--output", str(output)]) == 0
    original = output.read_bytes()
    assert mod.main(args + ["--output", str(output)]) == 2
    assert output.read_bytes() == original
    output.unlink()
    output.symlink_to(world.runtime / "nonexistent")
    assert mod.main(args + ["--output", str(output)]) == 2
    assert not (world.runtime / "nonexistent").exists()


def test_strict_json_refuses_duplicate_keys_and_nonfinite_register(world):
    for raw in ['{"kind":"a","kind":"b"}', '{"value":NaN}', '{"value":1e400}']:
        world.config_path.write_text(raw)
        with pytest.raises(ValueError): world.audit()


def test_cli_refuses_symlink_output_parent_without_creating_file(world):
    alias = world.repository / "alias"
    alias.symlink_to(world.runtime, target_is_directory=True)
    args = ["--config", str(world.config_path), "--repository-root", str(world.repository),
            "--runtime-root", str(world.runtime), "--output", str(alias / "not_created.json")]
    assert mod.main(args) == 2
    assert not (world.runtime / "not_created.json").exists()


def test_boolean_counter_is_not_accepted_as_one_completed_path(world):
    world.docs["archive_execution"]["status"]["gefs_complete_28_day_paths"] = True
    world.save()
    with pytest.raises(ValueError, match="integer"):
        world.audit()


@pytest.mark.parametrize("key,value", [
    ("historical_calendar_start", "2010-01-01"),
    ("information_cutoff", "T23:00:00Z"),
    ("historical_publication_policy", "finalized_reanalysis_assumption"),
    ("source_adoption_or_edition_assumption_requires_user_decision", False),
    ("reference_replacement_requires_separate_user_approval", False),
])
def test_settled_source_and_clock_policy_changes_require_explicit_new_audit(world, key, value):
    world.docs["stage_contract"]["settled_invariants"][key] = value
    if key == "historical_calendar_start":
        world.docs["legacy_input_config"]["common_start"] = value
    world.save()
    with pytest.raises(ValueError, match="settled"):
        world.audit()


@pytest.mark.parametrize("key,path", [
    ("gefs_pilot", ("model_fits_started",)),
    ("archive_execution", ("status", "hydrological_fits_started")),
    ("historical_qualification", ("scope_status", "hydrological_model_fits_started")),
    ("cfs_execution", ("model_fits_started",)),
])
@pytest.mark.parametrize("value", [False, 0.0])
def test_zero_model_fit_counts_are_strict_integers(world, key, path, value):
    item = world.docs[key]
    for part in path[:-1]: item = item[part]
    item[path[-1]] = value
    world.save()
    with pytest.raises(ValueError, match="integer"):
        world.audit()
