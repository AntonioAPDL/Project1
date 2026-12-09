"""Storage evidence remains a measurement and cannot promote a weather release."""
import copy
import json
import os
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import audit_weather_storage_20261209 as m


def write(path, value):
    path.write_text(json.dumps(value))
    return path


def config():
    return {"origins": [{"study_origin": "2021-02-07"}, {"study_origin": "2021-02-22"}],
        "resource_limits": {"retained_bytes": 40 * m.handoff.GIB,
            "minimum_free_bytes": 30 * m.handoff.GIB, "source_body_bytes": 40_000_000_000}}


def cost():
    return {"remaining_body_bytes_low": 18_902_183_040,
        "remaining_body_bytes_high": 27_530_345_088,
        "remaining_body_bytes_median": 19_514_750_976.0,
        "not_an_authorized_acquisition_budget": True}


def plan(tmp_path):
    directory = tmp_path / "origin=2021-02-07"
    directory.mkdir()
    tasks = [{"task": item, "index_bytes": 5, "selected_native_bytes": 30,
        "ranges": [{"short_name": "APCP", "start": 100, "end": 109},
                   {"short_name": "SOILW", "start": 200, "end": 219}]}
        for item in m.prior.pilot_tasks("2021-02-07")]
    value = {"kind": "gefs_origin_frozen_index_plan", "study_origin": "2021-02-07",
        "tasks": tasks, "selected_native_bytes": 30 * len(tasks)}
    path = write(directory / "index_plan.json", value)
    return path, value


def test_exact_completed_plan_bytes_not_extrapolated_or_qualified(tmp_path):
    _, value = plan(tmp_path)
    result = m.index_plan_measurements(tmp_path, config())
    assert result["completed_index_plans"] == 1
    assert result["origins_without_complete_index_plan"] == ["2021-02-22"]
    assert result["selected_native_body_bytes_in_completed_plans"] == value["selected_native_bytes"]
    assert result["origins"][0]["selected_native_body_bytes_by_field"] == {
        "APCP": 10 * 3472, "SOILW": 20 * 3472}
    assert result["selected_native_body_bytes_for_unobserved_origins"] is None
    assert result["complete_native_forecast_origins_inferred"] is False
    assert result["forecast_source_eligibility_established"] is False
    assert result["parent_object_consistency_requalified_by_this_size_audit"] is False


@pytest.mark.parametrize("corruption", ["missing_task", "task_sum", "origin_sum", "inverted", "field"])
def test_corrupt_or_incomplete_plan_refused(tmp_path, corruption):
    path, value = plan(tmp_path)
    if corruption == "missing_task":
        value["tasks"].pop()
    elif corruption == "task_sum":
        value["tasks"][0]["selected_native_bytes"] += 1
    elif corruption == "origin_sum":
        value["selected_native_bytes"] += 1
    elif corruption == "inverted":
        value["tasks"][0]["ranges"][0]["end"] = 99
    else:
        value["tasks"][0]["ranges"][0]["short_name"] = "OTHER"
    write(path, value)
    with pytest.raises(ValueError):
        m.index_plan_measurements(tmp_path, config())


def test_hardlinks_counted_once_and_symlink_targets_never_followed(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir(); second.mkdir()
    data = first / "data"
    data.write_bytes(b"a" * 12000)
    os.link(data, second / "same")
    (second / "outside").symlink_to("/does/not/exist")
    result = m.retained([first, second])
    assert result["logical_regular_file_bytes"] == 12000
    assert sum(r["files"] for r in result["roots"]) == 1
    assert sum(r["duplicate_inode_entries"] for r in result["roots"]) == 1
    assert sum(r["symlinks"] for r in result["roots"]) == 1
    expected = sum(p.lstat().st_blocks * 512 for p in [first, second, data, second / "outside"])
    assert result["allocated_inode_bytes"] == expected
    assert result["filesystem_metadata_fully_measured"] is False


def test_sparse_file_keeps_logical_and_allocated_bytes_distinct(tmp_path):
    data = tmp_path / "sparse"
    with data.open("wb") as handle:
        handle.truncate(10_000_000)
    result = m.retained([tmp_path])
    assert result["logical_regular_file_bytes"] == 10_000_000
    assert result["allocated_inode_bytes"] == sum(p.stat().st_blocks * 512 for p in [tmp_path, data])


@pytest.mark.parametrize("kind", ["overlap", "duplicate", "symlink"])
def test_invalid_retention_roots_refused(tmp_path, kind):
    child = tmp_path / "child"; child.mkdir()
    link = tmp_path / "link"; link.symlink_to(child)
    roots = {"overlap": [tmp_path, child], "duplicate": [child, child], "symlink": [link]}[kind]
    with pytest.raises(ValueError):
        m.retained(roots)


def test_report_write_is_new_only_read_only_and_not_symlink_following(tmp_path):
    output = tmp_path / "snapshot.json"
    m.write_new_report(output, {"value": 1})
    assert output.stat().st_mode & 0o777 == 0o444
    with pytest.raises(FileExistsError):
        m.write_new_report(output, {"value": 2})
    target = tmp_path / "target"; target.write_text("protected")
    link = tmp_path / "link"; link.symlink_to(target)
    with pytest.raises(FileExistsError):
        m.write_new_report(link, {})
    assert target.read_text() == "protected"


def test_symlink_source_file_refused(tmp_path):
    source = write(tmp_path / "source", {})
    link = tmp_path / "link"; link.symlink_to(source)
    with pytest.raises(ValueError):
        m.bound_json(link)


def test_observation_uses_existing_joint_storage_no_network_or_caps(tmp_path, monkeypatch):
    campaign = tmp_path / "campaign"; campaign.mkdir()
    plan(campaign)
    cfg = write(tmp_path / "configuration", config())
    historical = write(tmp_path / "cost", cost())
    controller = write(tmp_path / "controller", {"status": "failed", "phase": "indices"})
    called = []
    original = m.handoff.joint_storage
    def captured(*args, **kwargs):
        called.append((copy.deepcopy(args), kwargs))
        return original(*args, **kwargs)
    def forbidden(*args, **kwargs):
        raise AssertionError("network attempted")
    monkeypatch.setattr(m.handoff, "joint_storage", captured)
    monkeypatch.setattr(socket, "socket", forbidden)
    result = m.observe(cfg, historical, campaign, controller, [campaign])
    assert len(called) == 1 and called[0][1] == {}
    assert result["existing_conservative_joint_storage"]["all_future_storage_caps_declared"] is False
    assert result["storage_status"].startswith("HOLD")
    assert result["actions"] == {"source_requests": 0, "model_fits": 0,
        "data_deleted": False, "data_moved": False, "storage_allocated": False,
        "source_adopted": False, "release_promoted": False}
