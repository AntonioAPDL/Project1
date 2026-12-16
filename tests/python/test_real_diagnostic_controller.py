import importlib.util
from pathlib import Path
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]/"scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("real_diagnostic", SCRIPTS/"qualify_real_diagnostic.py")
q = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(q)


def test_first_stage_is_explicit_and_complete_queue_counts_constituents():
    jobs = q.schedule()
    assert [x["id"] for x in jobs[:2]] == ["N-M-T1", "exAL-M-T1.q50"]
    assert len(jobs) == len({x["id"] for x in jobs}) == 45
    assert sum(x["probability"] is not None for x in jobs) == 42


def test_source_held_status_cannot_be_promoted_by_a_returned_fit(tmp_path):
    job = q.schedule()[0]
    path = tmp_path/"jobs"/job["id"]
    path.mkdir(parents=True)
    forecast = path/"forecast.rds"; forecast.write_bytes(b"bounded result")
    receipt = dict(status="DIAGNOSTIC_FIT_RETURNED", variant=job["variant"], probability=None,
        source_adopted=True, calibration_agreed=False, production_fitting_qualified=False,
        forecast=q.ref(forecast),converged=True,numerical_status="returned")
    q.write(path/"receipt.json", receipt)
    with pytest.raises(ValueError, match="RECEIPT_SCOPE_CHANGED"):
        q.completed(tmp_path, job)


def test_numerical_cap_is_retained_as_cap_not_qualified(tmp_path):
    job=q.schedule()[0]; path=tmp_path/"jobs"/job["id"];path.mkdir(parents=True)
    forecast=path/"forecast.rds";forecast.write_bytes(b"result")
    receipt=dict(status="DIAGNOSTIC_FIT_RETURNED",variant=job["variant"],probability=None,
        source_adopted=False,calibration_agreed=False,production_fitting_qualified=False,
        forecast=q.ref(forecast),converged=False,numerical_status="iteration_cap")
    q.write(path/"receipt.json",receipt)
    result=q.completed(tmp_path,job)
    assert result["converged"] is False and result["numerical_status"]=="iteration_cap"
    forecast.write_bytes(b"corrupt")
    with pytest.raises(ValueError,match="CHANGED_REFERENCED_FILE"):q.completed(tmp_path,job)


def test_resource_limits_do_not_use_all_machine_capacity(tmp_path,monkeypatch):
    monkeypatch.setattr(q.shutil,"disk_usage",lambda _:type("D",(),{"free":q.RESERVE-1})())
    with pytest.raises(ValueError,match="FREE_RESERVE"):q.resources(tmp_path)
    monkeypatch.setattr(q.shutil,"disk_usage",lambda _:type("D",(),{"free":q.RESERVE+1})())
    monkeypatch.setattr(q,"retained",lambda _:q.RETAIN+1)
    with pytest.raises(ValueError,match="RETENTION_CAP"):q.resources(tmp_path)


def test_staged_coverage_reuses_results_and_does_not_jump_to_all_quantiles():
    campaign = dict(jobs=q.schedule(), first_stage_job_ids=["N-M-T1", "exAL-M-T1.q50"])
    stages = [q.stage_jobs(campaign, s) for s in ("sentinel", "median", "tails", "all")]
    assert [len(x) for x in stages] == [2, 9, 21, 45]
    assert all({j["id"] for j in a} <= {j["id"] for j in b} for a, b in zip(stages, stages[1:]))
    assert {j["variant"] for j in stages[1]} == {j["variant"] for j in q.schedule()}


def test_stage_review_binds_exact_previous_receipts_and_explicit_decision(tmp_path):
    campaign = dict(jobs=q.schedule(), first_stage_job_ids=["N-M-T1", "exAL-M-T1.q50"])
    refs = {}
    for ident in campaign["first_stage_job_ids"]:
        path = tmp_path/"jobs"/ident/"receipt.json"
        path.parent.mkdir(parents=True); path.write_text("{}")
        refs[ident] = q.ref(path)
    review = dict(kind="bounded_diagnostic_stage_review_v1", reviewed_stage="sentinel",
        expand_diagnostic_coverage=False, source_adopted=False, calibration_agreed=False, receipts=refs)
    q.write(tmp_path/"sentinel_review.json", review)
    with pytest.raises(ValueError, match="EXPLICIT_STAGE_REVIEW"):
        q.stage_review(tmp_path, campaign, "median")
    review["expand_diagnostic_coverage"] = True
    q.write(tmp_path/"sentinel_review.json", review)
    q.stage_review(tmp_path, campaign, "median")
    refs["N-M-T1"] = refs["exAL-M-T1.q50"]
    q.write(tmp_path/"sentinel_review.json", review)
    with pytest.raises(ValueError, match="RECEIPT_PATH"):
        q.stage_review(tmp_path, campaign, "median")


def test_controller_revision_retains_the_code_and_detects_changed_copy(tmp_path):
    manifest = q.freeze_controller(tmp_path)
    assert q.freeze_controller(tmp_path) == manifest
    first = q.read(manifest["path"])["files"][0]
    Path(first["path"]).write_text("changed")
    with pytest.raises(ValueError, match="CHANGED_REFERENCED_FILE"):
        q.freeze_controller(tmp_path)
