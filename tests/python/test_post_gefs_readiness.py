"""Failure-sensitive checks of completed-data reconciliation and physical pricing."""
import copy
import json
import os
from pathlib import Path
import sys
import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import prepare_post_gefs_readiness as ready
import prepared_history_batches as batches
from shared_gefs_weather import Evidence

BASE = Path("/data/muscat_data/jaguir26/project1_ucsc_phd_runtime")
REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def prep():
    return json.loads((REPO / "docs/model_audit/remaining_history_preparation_20261213.json").read_text())


@pytest.fixture
def case():
    e = Evidence()
    paths = {
        "source_view": BASE / "source_evidence_resolution_20261210_r01/evidence/source_evidence_view.r02.json",
        "catalog": BASE / "shared_history_integration_20261213_r01/gefs.catalog.final.json",
        "integration": REPO / "docs/model_audit/shared_history_integration_20261213.json",
        "native_completion": REPO / "docs/model_audit/gefs_exact_completion_20261213.json",
    }
    values, refs = {}, {}
    for name, path in paths.items():
        values[name], refs[name] = e.document(path)
    return values, refs


def amended(case):
    x, refs = case
    return ready.reconcile(x["source_view"], refs, x["catalog"], x["integration"],
                           x["native_completion"], "2026-12-14T04:10:26Z")


def test_real_completed_gefs_updates_only_numerical_scope(case):
    x, refs = case
    old = copy.deepcopy(x["source_view"])
    new = amended(case)
    assert x["source_view"] == old
    assert new["origin_roles"] == old["origin_roles"]
    assert new["recipes"] == old["recipes"]
    assert new["supersedes"] == refs["source_view"]
    for name, p in new["profiles"].items():
        assert p["accepted_for_model_inputs"] is False
        assert p["complete_consumed_support"] is False
        if name in ready.GEFS:
            assert p["completed_numerical_scope"]["full_required_numerical_scope_prepared"]
            for key in ready.SCIENTIFIC:
                assert p[key] == old["profiles"][name][key]
        else:
            assert p == old["profiles"][name]


@pytest.mark.parametrize("name", list(ready.GEFS))
def test_no_completion_can_adopt_a_source(case, name):
    case[0]["source_view"]["profiles"][name]["accepted_for_model_inputs"] = True
    with pytest.raises(ValueError, match="adopt"):
        amended(case)


@pytest.mark.parametrize("field,wrong", [
    ("history_dates", 820), ("forecast_origin_target_pairs", 1427),
    ("unique_daily_records", 2198), ("unique_native_fields", 35183),
    ("origins", ["2021-01-23"] * 51),
])
def test_incomplete_or_changed_catalog_refused(case, field, wrong):
    case[0]["catalog"][field] = wrong
    with pytest.raises(ValueError, match="disagree"):
        amended(case)


def test_independent_catalog_identity_must_match(case):
    case[1]["catalog"] = dict(case[1]["catalog"], sha256="a"*64)
    with pytest.raises(ValueError, match="evidence changed"):
        amended(case)


@pytest.mark.parametrize("field", ["source_adopted", "fitting_authorized", "model_fits_started"])
def test_top_level_authority_cannot_hide_behind_held_profiles(case, field):
    case[0]["source_view"][field] = 1 if field == "model_fits_started" else True
    with pytest.raises(ValueError, match="Held source"):
        amended(case)


@pytest.mark.parametrize("field", ["source_adopted", "fitting_authorized", "historical_publication_proven"])
def test_catalog_cannot_supply_scientific_authority(case, field):
    case[0]["catalog"][field] = True
    with pytest.raises(ValueError, match="adopt"):
        amended(case)


def test_protocol_review_preserves_actual_partition_and_does_not_choose(case):
    view = amended(case)
    r = ready.protocol_review(view, {"path":"/declared/protocol", "bytes":10, "sha256":"f"*64})
    assert r["counts"] == dict(calibration=21, separation=3, assessment=23, illustration=4)
    assert r["last_calibration_target"] == "2021-12-17"
    assert r["first_assessment_origin"] == "2022-01-18"
    assert r["adjacent_target_overlap_days"] == 13
    assert r["assessment_solver_counts_for_one_configuration"]["dense_23_origins"] == 1035
    assert r["settings_selected"] is False
    assert r["assessment_scores_read"] is False


def test_nldas_scope_does_not_wait_for_all_bundle_sources(case):
    d = ready.dependencies(amended(case))
    assert d["nldas_collection"]["required_profiles"] == [
        "nldas_fora_rainf_prefix", "nldas_noah_soil0_10_prefix"]
    assert len(d["complete_bundle"]["required_profiles"]) == 11
    assert d["nldas_collection"]["does_not_require_nwm_or_glofas_adoption"]
    assert d["nldas_collection"]["complete_consumed_support_not_required_to_start_collection"]
    assert not d["nldas_collection"]["historical_science_evidence_accepted"]
    assert d["gauge_collection"]["verification_permission_is_not_training_permission"]


def test_all_request_and_retained_categories_are_priced(prep):
    r = ready.residual_storage(prep)
    assert r["requests"] == 1328 and r["candidate_batches"] == 334
    assert r["components"]["gauge_native_gzip"] >= prep["gauge"]["prospective_no_retry_body_ceiling"]
    assert r["components"]["nldas_science_native_gzip"] >= 662*65536
    assert sum(r["components"].values()) <= r["retained_envelope_bytes"]
    assert not r["live_admission_created"]
    assert not r["physical_storage_reserved"]


def snapshot(home=34*ready.GIB, data=60*ready.GIB, same=False):
    return dict(home=dict(device=1, free_bytes=home),
                data=dict(device=1 if same else 2, free_bytes=home if same else data))


def test_home_route_can_fit_without_growing_low_data_filesystem(prep):
    r = ready.capacity(ready.residual_storage(prep), snapshot())
    assert r["status"] == "CAPACITY_FITS_AT_OBSERVATION"
    assert r["data_below_prior_campaign_floor"]
    assert r["data_payload_growth_proposed_bytes"] == 0
    assert r["fresh_request_time_admission_required"]
    assert not r["physical_storage_reserved"]


def test_same_filesystem_cannot_claim_independent_home_headroom(prep):
    r = ready.capacity(ready.residual_storage(prep), snapshot(same=True))
    assert r["status"] == "HOLD_CAPACITY"
    assert r["target_floor_bytes"] == 70*ready.GIB


def test_home_floor_boundary_is_exact(prep):
    e = ready.residual_storage(prep)
    threshold = 30*ready.GIB + e["retained_envelope_bytes"] + e["scratch_bytes"] + e["worktree_cap_bytes"]
    assert ready.capacity(e, snapshot(home=threshold))["status"] == "CAPACITY_FITS_AT_OBSERVATION"
    assert ready.capacity(e, snapshot(home=threshold-1))["status"] == "HOLD_CAPACITY"


def test_existing_allocations_subtracted_once(prep):
    e = ready.residual_storage(prep)
    a = ready.capacity(e, snapshot())
    b = ready.capacity(e, snapshot(), control_used=1024, worktree_used=2048)
    assert a["required_free_bytes"] - b["required_free_bytes"] == 3072


def test_shared_device_conflicting_snapshot_refused(prep):
    x = snapshot(same=True); x["data"]["free_bytes"] -= 1
    with pytest.raises(ValueError, match="conflicting"):
        ready.capacity(ready.residual_storage(prep), x)


@pytest.mark.parametrize("field", ["control_used", "worktree_used"])
def test_oversized_existing_namespace_refused(prep, field):
    with pytest.raises(ValueError, match="allocation"):
        ready.capacity(ready.residual_storage(prep), snapshot(), **{field:129*ready.MIB})


def test_existing_actual_batch_source_hold_precedes_all_io(prep, tmp_path):
    plan = batches.batch_plan(prep, "nldas", [1])
    calls=[]
    def forbidden(*args, **kwargs):
        calls.append("unexpected"); raise AssertionError("No I/O after source HOLD")
    with pytest.raises(ValueError, match="HOLD_SOURCE_QUALIFICATION"):
        batches.run_nldas(prep, plan, tmp_path/"must-not-be-created",
            qualification_gate=lambda *a:False, resource_guard=forbidden, owned_gate=forbidden,
            session_options=dict(publisher=forbidden, credential_loader=forbidden,
                connection_factory=forbidden, fixed_control_bytes=0,
                review_deadline=100, closeout_deadline=110), clock=lambda:1)
    assert calls == [] and not (tmp_path/"must-not-be-created").exists()


def test_source_review_not_promoted_to_whole_cohort(case):
    new = amended(case)
    for name in ("nldas_fora_rainf_prefix", "nldas_noah_soil0_10_prefix"):
        assert new["profiles"][name]["numerical_edition_status"] == "UNKNOWN"
        assert new["profiles"][name]["publication_status"] == "UNKNOWN"


def test_exclusive_publication_refuses_second_call_and_preserves_first(tmp_path):
    tmp_path.chmod(0o700)
    ready.publish(tmp_path, {"a.json":{"value":1}})
    original=(tmp_path/"a.json").read_bytes()
    with pytest.raises(ValueError, match="Fresh"):
        ready.publish(tmp_path, {"a.json":{"value":2}, "b.json":{}})
    assert (tmp_path/"a.json").read_bytes() == original
    assert not (tmp_path/"b.json").exists()


def test_symlinked_output_root_refused(tmp_path):
    target=tmp_path/"target";target.mkdir(mode=0o700)
    link=tmp_path/"alias";link.symlink_to(target,target_is_directory=True)
    with pytest.raises(ValueError, match="caller-owned"):
        ready.publish(link, {"a.json":{}})


def test_changed_bound_evidence_is_not_silently_read(tmp_path):
    p=tmp_path/"evidence.json";p.write_text('{"original":true}')
    e=Evidence(); _,ref=e.document(p)
    p.write_text('{"original":false}')
    with pytest.raises(ValueError, match="identity changed"):
        Evidence().checked(ref)
