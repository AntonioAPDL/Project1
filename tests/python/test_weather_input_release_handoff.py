"""Offline handoff checks; synthetic metadata never qualifies real sources."""
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import weather_input_release_handoff as m


def config():
    return {"kind": "gefs_remaining_origins_preparation", "resource_limits": {
        "retained_bytes": 40 * m.GIB, "minimum_free_bytes": 30 * m.GIB,
        "source_body_bytes": 40_000_000_000}}


def cost():
    return {"remaining_body_bytes_low": 18_902_183_040,
            "remaining_body_bytes_high": 27_530_345_088,
            "remaining_body_bytes_median": 19_514_750_976.0,
            "not_an_authorized_acquisition_budget": True}


def readiness():
    return {"qualifications": {key: {"status": "blocked"} for key in (
        "source_edition_availability", "versioned_input_release",
        "all9_observation_mask_preparation", "all9_compact_preparation")}}


def baseline():
    return {"kind": "shared_input_preparation_status", "existing_role_counts": m.ROLE_COUNTS,
        "origins": [{"origin": origin, "numerical_daily_data": {
            "forecast_numerical_complete": origin == "2021-01-23"}} for origin in m.gate.ORIGINS]}


def controller():
    return {"kind": "gefs_qualified_recovery_controller", "model_fits_started": 0,
        "source_recipe_adopted": False, "heartbeat_utc": "2026-12-09T04:45:00+00:00",
        "phase": "indices", "status": "running", "collector_progress": {
            "completed_tasks": 173600, "total_tasks": 173600, "completed_origins": 50}}


def binding():
    return {"kind": "gefs_transport_recovery_source_binding", "model_fits_started": 0,
            "source_recipe_adopted": False}


def test_roles_reuse_contract_exact_disjoint_calendar():
    role_map = m.roles()
    assert len(role_map) == 51
    assert role_map["2021-11-12"] == "illustration"
    assert role_map["2021-11-19"] == "calibration"
    assert role_map["2022-01-03"] == "separation"
    assert role_map["2022-01-18"] == "assessment"
    assert role_map["2022-12-25"] == "illustration"
    assert list(role_map) == list(m.gate.ORIGINS)


def test_forecast_body_budget_is_not_retention_cap():
    result = m.joint_storage(config(), cost(), 200 * m.GIB)
    assert result["forecast_source_response_body_budget_bytes"] == 40_000_000_000
    assert result["forecast_total_retention_limit_bytes"] == 42_949_672_960
    assert result["history_body_estimate_is_retention_cap"] is False
    assert result["all_future_storage_caps_declared"] is False
    assert result["conservative_joint_storage_fits_at_snapshot"] is None
    assert result["status"].startswith("HOLD")
    assert result["free_after_conservative_forecast_and_reserve_bytes"] == 130 * m.GIB


def test_storage_includes_forecast_history_scratch_shared_and_reserve():
    result = m.joint_storage(config(), cost(), 110 * m.GIB,
        history_retained_cap=30 * m.GIB, history_scratch_cap=8 * m.GIB, shared_store_cap=2 * m.GIB)
    assert result["all_future_allocations_plus_reserve_conservative_bytes"] == 110 * m.GIB
    assert result["conservative_joint_storage_fits_at_snapshot"] is True
    assert result["storage_snapshot_authorizes_history_acquisition"] is False
    assert result["forecast_upper_bound_subtracted_from_free_space_requirement"] is False


def test_joint_storage_refuses_overcommit_by_one_byte():
    result = m.joint_storage(config(), cost(), 110 * m.GIB - 1,
        history_retained_cap=30 * m.GIB, history_scratch_cap=8 * m.GIB, shared_store_cap=2 * m.GIB)
    assert result["conservative_joint_storage_fits_at_snapshot"] is False


@pytest.mark.parametrize("key,value", [("history_retained_cap", -1), ("history_retained_cap", True),
    ("history_scratch_cap", 1.5), ("shared_store_cap", 0)])
def test_invalid_prospective_storage_limits_rejected(key, value):
    with pytest.raises(ValueError):
        m.joint_storage(config(), cost(), 200 * m.GIB, **{key: value})


@pytest.mark.parametrize("key,value", [("remaining_body_bytes_low", 30_000_000_000),
    ("not_an_authorized_acquisition_budget", False)])
def test_inverted_or_promoted_history_estimate_rejected(key, value):
    c = cost(); c[key] = value
    with pytest.raises(ValueError):
        m.joint_storage(config(), c, 200 * m.GIB)


def test_decimal_40gb_is_not_40gib_retention():
    c = config(); c["resource_limits"]["retained_bytes"] = 40_000_000_000
    with pytest.raises(ValueError, match="retention_or_reserve"):
        m.joint_storage(c, cost(), 200 * m.GIB)


def test_current_index_success_cannot_be_counted_as_native_forecasts():
    result = m.controller_snapshot(controller(), binding(), config())
    assert result["phase_origins_completed"] == 50
    assert result["complete_forecast_origins_inferred_from_phase_progress"] is False
    assert result["not_a_live_health_claim"] is True
    release = m.release_handoff(readiness(), m.roles(), baseline())
    assert sum(r["baseline_forecast_numerical_complete"] for r in release["origins"]) == 1
    assert all(r["new_authoritative_release_status"] == "HOLD" for r in release["origins"])


@pytest.mark.parametrize("key,value", [("source_recipe_adopted", True), ("model_fits_started", 1),
    ("heartbeat_utc", None), ("heartbeat_utc", "2026-12-09T04:45:00"),
    ("heartbeat_utc", "2026-12-09T04:45:00+08:00")])
def test_bad_controller_snapshot_rejected(key, value):
    c = controller(); c[key] = value
    with pytest.raises(ValueError):
        m.controller_snapshot(c, binding(), config())


def test_metadata_does_not_promote_release_even_if_some_contract_claims_qualified():
    r = readiness()
    for value in r["qualifications"].values():
        value["status"] = "qualified"
    report = m.release_handoff(r, m.roles(), baseline())
    assert report["existing_contract_versioned_input_release_qualified"] is True
    assert report["complete_native_history_replayed_by_this_metadata_audit"] is False
    assert report["status"] == "HOLD"
    assert report["new_authoritative_release_published"] is False


@pytest.mark.parametrize("change", ["duplicate", "roles", "omit"])
def test_baseline_calendar_and_role_corruption_rejected(change):
    b = baseline()
    if change == "duplicate":
        b["origins"][1] = b["origins"][0]
    elif change == "roles":
        b["existing_role_counts"] = dict(m.ROLE_COUNTS, calibration=22)
    else:
        b["origins"].pop()
    with pytest.raises(ValueError):
        m.release_handoff(readiness(), m.roles(), b)


def test_all9_consumers_keep_sources_horizons_and_seven_constituents_distinct():
    rows = m.consumer_matrix(readiness())
    assert [row["model"] for row in rows] == m.gate.MODELS
    assert len(rows) == 9
    for row in rows:
        assert row["observation_mask_qualification"] == "blocked"
        assert row["actual_fit_forecast_compact_qualification"] == "blocked"
        assert row["quantile_constituents_required"] == (0 if row["model"].startswith("N-") else 7)
        assert row["historical_likelihood_sources"] == (["gauge"] if "-U-" in row["model"] else ["gauge", "nwm", "glofas"])


def test_existing_bound_evidence_reader_rejects_tampered_payload(tmp_path):
    path = tmp_path / "evidence.json"; path.write_text('{"kind":"synthetic"}')
    ref = {**m.identity(path), "root": "runtime", "path": "evidence.json"}
    assert m.bound_document(ref, {"runtime": tmp_path})["kind"] == "synthetic"
    path.write_text('{"kind":"changed"}')
    with pytest.raises(m.gate.ContractError):
        m.bound_document(ref, {"runtime": tmp_path})


def test_existing_strict_reader_rejects_duplicate_and_nonfinite_json():
    for raw in (b'{"x":1,"x":2}', b'{"x":NaN}'):
        with pytest.raises(m.gate.ContractError):
            m.gate.parse_json(raw)


def test_assessment_rejects_no_evidence_before_any_network(monkeypatch):
    def forbid(*args, **kwargs):
        raise AssertionError("network forbidden")
    monkeypatch.setattr(socket, "socket", forbid)
    monkeypatch.setattr(socket, "getaddrinfo", forbid)
    with pytest.raises(ValueError, match="evidence_set"):
        m.assess({"kind": "weather_input_release_handoff_request", "schema_version": 1, "evidence": {}}, {})


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Small synthetic bound documents; existing gate is tested separately."""
    repo = tmp_path / "repository"; runtime = tmp_path / "runtime"
    repo.mkdir(); runtime.mkdir()
    roots = {"repository": repo, "runtime": runtime}
    def put(name, record):
        p = runtime / (name + ".json")
        p.write_text(json.dumps(record))
        return {**m.identity(p), "root": "runtime", "path": p.name}
    cfg = put("configuration", config())
    b = binding(); b["original_collector"] = {"configuration": cfg}
    bind = put("binding", b)
    c = controller(); c["source_binding"] = bind
    snap = put("snapshot", c)
    evidence = {
        "stage_contract": put("contract", {"kind": "synthetic_gate_contract"}),
        "legacy_preparation_release": put("legacy", {"kind": "calibration_preparation_release",
            "roles": m.ROLE_COUNTS, "common_history_start": "1993-01-01", "model_fitting_executed": False}),
        "shared_preparation_status": put("baseline", baseline()),
        "history_bridge_cost": put("cost", cost()),
        "controller_snapshot": snap, "controller_source_binding": bind,
        "gefs_campaign_configuration": cfg,
        "legacy_design_readback": put("design", {"kind": "calibration_input_consumer_qualification",
            "model_fitting_executed": False, "data_designs_checked": 153,
            "origins": [{"origin": origin} for origin in m.gate.ORIGINS]})}
    code = {}
    for name in m.CODE_FILES:
        p = repo / name; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# Synthetic code binding; no algorithm qualification.\n")
        code[name] = {**m.identity(p), "root": "repository", "path": name}
    request = {"kind": "weather_input_release_handoff_request", "schema_version": 1,
        "evidence": evidence, "code": code,
        "filesystem_snapshot": {"measured_at_utc": "2026-12-09T00:00:00Z", "path": str(runtime),
            "device": 1, "free_bytes": 200 * m.GIB, "named_existing_parents_same_device": True},
        "future_storage_caps": {"history_retained_cap": None, "history_scratch_cap": None, "shared_store_cap": None}}
    monkeypatch.setattr(m.gate, "evaluate", lambda *a, **kw: readiness())
    return request, roots, put


def test_connected_handoff_reads_bound_documents_without_network(world, monkeypatch):
    def forbid(*args, **kwargs):
        raise AssertionError("network forbidden")
    monkeypatch.setattr(socket, "socket", forbid)
    monkeypatch.setattr(socket, "getaddrinfo", forbid)
    request, roots, _ = world
    report = m.assess(request, roots)
    assert len(report["input_release"]["origins"]) == 51
    assert len(report["all9_consumers"]) == 9
    assert report["input_release"]["status"] == "HOLD"
    assert report["legacy_design_readbacks"]["actual_model_fits"] == 0
    assert report["joint_storage"]["status"].startswith("HOLD")
    assert report["evidence_roots"] == {key: str(path.resolve()) for key, path in roots.items()}


@pytest.mark.parametrize("case,reason", [
    ("code_omitted", "required_existing_consumer_code"),
    ("snapshot_binding_changed", "snapshot_source_binding"),
    ("config_binding_changed", "configuration_binding"),
    ("different_filesystem", "one_filesystem"),
    ("storage_slots_omitted", "explicit_future_storage"),
])
def test_connected_handoff_rejects_broken_ancestry_or_capacity_scope(world, case, reason):
    request, roots, put = world
    if case == "code_omitted":
        request["code"].pop(m.CODE_FILES[0])
    elif case == "snapshot_binding_changed":
        c = controller(); c["source_binding"] = {"bytes": 1, "sha256": "0" * 64}
        request["evidence"]["controller_snapshot"] = put("bad_snapshot", c)
    elif case == "config_binding_changed":
        b = binding(); b["original_collector"] = {"configuration": {"bytes": 1, "sha256": "0" * 64}}
        ref = put("bad_binding", b)
        c = controller(); c["source_binding"] = ref
        request["evidence"]["controller_source_binding"] = ref
        request["evidence"]["controller_snapshot"] = put("changed_snapshot", c)
    elif case == "different_filesystem":
        request["filesystem_snapshot"]["named_existing_parents_same_device"] = False
    else:
        request.pop("future_storage_caps")
    with pytest.raises(ValueError, match=reason):
        m.assess(request, roots)
