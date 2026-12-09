#!/usr/bin/env python3
"""Read-only, dated storage observation for the existing weather handoff.

This adds measurements to ``weather_input_release_handoff.joint_storage``;
it does not choose acquisition caps, estimate unobserved origins, delete data,
make network requests, or promote numerical/source qualification. The sole
write is an exclusively created immutable report at the requested new path.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat

import prepare_gefs_prior_cycle_release as prior
import weather_input_release_handoff as handoff


def require(ok, message):
    if not ok:
        raise ValueError(message)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def bound_json(path):
    """Refuse symlinks and a source changing during its individual read."""
    path = Path(path).absolute()
    require(not path.is_symlink() and path.is_file(), "not_a_regular_source_file")
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
            "source_changed_during_read")
    return json.loads(raw), {"path": str(path), "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest()}


def filesystem(path):
    path = Path(path).resolve(strict=True)
    fs = os.statvfs(path)
    return {"path": str(path), "device": path.stat().st_dev,
        "fragment_bytes": fs.f_frsize,
        "total_bytes": fs.f_blocks * fs.f_frsize,
        "free_bytes_including_system_reserved": fs.f_bfree * fs.f_frsize,
        "available_to_this_user_bytes": fs.f_bavail * fs.f_frsize,
        "reserved_or_unavailable_bytes": (fs.f_bfree - fs.f_bavail) * fs.f_frsize,
        "available_inodes": fs.f_favail}


def retained(paths):
    """Count inode allocation, never follow symlinks or double-count hardlinks.

    Directory allocation is included. Filesystem-wide metadata, shared physical
    extents and compression are not reconstructed from st_blocks. The free-space
    observation, rather than this subtotal, controls the capacity worksheet.
    """
    roots = [Path(path).absolute() for path in paths]
    require(len(roots) == len(set(roots)), "duplicate_retention_root")
    for i, left in enumerate(roots):
        require(left.is_dir() and not left.is_symlink(), "retention_root_not_directory")
        for right in roots[i + 1:]:
            require(left not in right.parents and right not in left.parents,
                    "overlapping_retention_roots")
    seen = set()
    result = []
    for root in roots:
        started = utc_now()
        device = root.stat().st_dev
        row = {"path": str(root), "device": device, "files": 0,
            "directories": 0, "symlinks": 0, "duplicate_inode_entries": 0,
            "logical_regular_file_bytes": 0, "allocated_inode_bytes": 0,
            "scan_started_at_utc": started}
        stack = [root]
        while stack:
            path = stack.pop()
            item = path.lstat()
            require(item.st_dev == device, "nested_filesystem_requires_separate_measurement")
            key = item.st_dev, item.st_ino
            if key in seen:
                row["duplicate_inode_entries"] += 1
                continue
            seen.add(key)
            row["allocated_inode_bytes"] += item.st_blocks * 512
            if stat.S_ISLNK(item.st_mode):
                row["symlinks"] += 1
            elif stat.S_ISDIR(item.st_mode):
                row["directories"] += 1
                with os.scandir(path) as entries:
                    stack.extend(Path(entry.path) for entry in entries)
            else:
                require(stat.S_ISREG(item.st_mode), "unsupported_retained_inode_type")
                row["files"] += 1
                row["logical_regular_file_bytes"] += item.st_size
        row["scan_finished_at_utc"] = utc_now()
        row["atomic_tree_snapshot"] = False
        result.append(row)
    return {"roots": result,
        "logical_regular_file_bytes": sum(r["logical_regular_file_bytes"] for r in result),
        "allocated_inode_bytes": sum(r["allocated_inode_bytes"] for r in result),
        "hardlinks_counted_once_across_all_roots": True,
        "symlink_targets_followed": False,
        "filesystem_metadata_fully_measured": False,
        "shared_extents_and_compression_not_resolved": True,
        "not_an_atomic_filesystem_snapshot": True}


def index_plan_measurements(campaign, configuration):
    """Recompute selected bytes for each completed plan without extrapolation."""
    campaign = Path(campaign)
    origins = [item["study_origin"] for item in configuration["origins"]]
    rows = []
    for path in sorted(campaign.glob("origin=*/index_plan.json")):
        plan, ref = bound_json(path)
        origin = plan["study_origin"]
        require(plan.get("kind") == "gefs_origin_frozen_index_plan" and origin in origins
                and path.parent.name == "origin=" + origin, "index_plan_origin_mismatch")
        require([row["task"] for row in plan["tasks"]] == prior.pilot_tasks(origin),
                "incomplete_or_reordered_index_plan")
        total = 0
        by_field = {"APCP": 0, "SOILW": 0}
        for task in plan["tasks"]:
            ranges = task["ranges"]
            require(len(ranges) == 2 and {r["short_name"] for r in ranges} == set(by_field),
                    "selected_field_set_mismatch")
            amount = 0
            for field in ranges:
                require(type(field["start"]) is int and type(field["end"]) is int
                        and 0 <= field["start"] <= field["end"], "invalid_selected_range")
                size = field["end"] - field["start"] + 1
                amount += size
                by_field[field["short_name"]] += size
            require(task["selected_native_bytes"] == amount, "selected_task_bytes_mismatch")
            total += amount
        require(plan["selected_native_bytes"] == total, "selected_origin_bytes_mismatch")
        rows.append({"origin": origin, "identity": ref, "tasks": len(plan["tasks"]),
            "selected_native_body_bytes": total, "selected_native_body_bytes_by_field": by_field,
            "index_body_bytes": sum(task["index_bytes"] for task in plan["tasks"])})
    require(len({r["origin"] for r in rows}) == len(rows), "duplicate_index_origin")
    return {"completed_index_plans": len(rows), "campaign_origins": len(origins),
        "origins_without_complete_index_plan": [o for o in origins if o not in {r["origin"] for r in rows}],
        "selected_native_body_bytes_in_completed_plans": sum(r["selected_native_body_bytes"] for r in rows),
        "selected_native_body_bytes_for_unobserved_origins": None,
        "complete_native_forecast_origins_inferred": False,
        "selected_body_bytes_are_retention_or_scratch_cap": False,
        "parent_object_consistency_requalified_by_this_size_audit": False,
        "forecast_source_eligibility_established": False, "origins": rows}


def observe(configuration_path, cost_path, campaign, controller_path, retention_roots):
    started = utc_now()
    configuration, cfg_ref = bound_json(configuration_path)
    cost, cost_ref = bound_json(cost_path)
    controller, controller_ref = bound_json(controller_path)
    before = filesystem(campaign)
    measured = retained(retention_roots)
    require(all(r["device"] == before["device"] for r in measured["roots"]),
            "joint_storage_paths_on_different_devices")
    plans = index_plan_measurements(campaign, configuration)
    after = filesystem(campaign)
    # Use the smaller available-space observation; other jobs may still run.
    available = min(before["available_to_this_user_bytes"], after["available_to_this_user_bytes"])
    worksheet = handoff.joint_storage(configuration, cost, available)
    residual = worksheet["free_after_conservative_forecast_and_reserve_bytes"]
    return {"schema_version": 1, "kind": "weather_storage_dated_observation",
        "started_at_utc": started, "finished_at_utc": utc_now(),
        "configuration": cfg_ref, "history_body_cost_evidence": cost_ref,
        "controller_snapshot": {"identity": controller_ref, "status": controller.get("status"),
            "heartbeat_utc": controller.get("heartbeat_utc"), "phase": controller.get("phase"),
            "collector_progress": controller.get("collector_progress"), "not_a_live_health_claim": True},
        "filesystem_before": before, "filesystem_after": after,
        "retention_measurement": measured, "completed_plan_measurement": plans,
        "existing_conservative_joint_storage": worksheet,
        "history_body_only_additional_free_space_needed_under_existing_reservation": {
            "low_bytes": max(0, cost["remaining_body_bytes_low"] - residual),
            "high_bytes": max(0, cost["remaining_body_bytes_high"] - residual),
            "excludes_history_retention_overhead_scratch_shared_tables": True,
            "not_an_allocation_or_authorization": True},
        "forecast_remaining_retained_allocation_not_inferred_from_partial_plans": True,
        "measured_retained_bytes_not_subtracted_from_existing_40GiB_reservation": True,
        "storage_status": "HOLD_UNDECLARED_HISTORY_RETENTION_SCRATCH_AND_SHARED_CAPS",
        "actions": {"source_requests": 0, "model_fits": 0, "data_deleted": False,
            "data_moved": False, "storage_allocated": False, "source_adopted": False,
            "release_promoted": False},
        "script_identity": handoff.identity(Path(__file__))}


def write_new_report(output, report):
    path = Path(output)
    # O_EXCL refuses both an existing file and a symlink; chmod is unnecessary.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
    with os.fdopen(descriptor, "w") as handle:
        json.dump(report, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configuration", required=True)
    parser.add_argument("--history-cost", required=True)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--controller", required=True)
    parser.add_argument("--retention-root", action="append", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    report = observe(args.configuration, args.history_cost, args.campaign,
                     args.controller, args.retention_root)
    write_new_report(args.output, report)
    print(json.dumps({"output": handoff.identity(args.output),
        "storage_status": report["storage_status"],
        "completed_index_plans": report["completed_plan_measurement"]["completed_index_plans"]},
        sort_keys=True))


if __name__ == "__main__":
    main()
