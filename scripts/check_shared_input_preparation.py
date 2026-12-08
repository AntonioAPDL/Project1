#!/usr/bin/env python3
"""Read-only progress audit of the pinned shared-input preparation evidence.

This versioned baseline audit checks the six registered JSON identities and
their mutually consistent claims. New CFS numerical evidence requires an updated
audit schema. It does not replay native data, inspect unregistered files,
authorize a source, or authorize fitting. --output creates one new JSON file.
"""
import argparse
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys


EVIDENCE = {
    "stage_contract": "weather_to_refit_stage_contract",
    "cfs_execution": "cfs_native_qualification_execution",
    "gefs_pilot": "gefs_prior_cycle_complete_path_pilot",
    "archive_execution": "weather_archive_preparation_summary",
    "historical_qualification": "historical_input_qualification_evidence",
    "legacy_input_config": "calibration_input_preparation",
}
MODEL_NAMES = tuple(f"{family}-{structure}" for family in ("N", "AL", "exAL")
                    for structure in ("U-T1", "M-T0", "M-T1"))


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(value, name):
    _require(type(value) is int and value >= 0, f"invalid integer: {name}")
    return value


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _json(raw, label):
    def reject(value):
        raise ValueError(f"nonfinite JSON value: {value}")
    def finite_float(value):
        number = float(value)
        _require(math.isfinite(number), "nonfinite JSON number")
        return number
    result = json.loads(raw, object_pairs_hook=_pairs, parse_constant=reject, parse_float=finite_float)
    _require(isinstance(result, dict), f"expected JSON object: {label}")
    return result


def _identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _regular_path(root, relative):
    """Resolve only a normalized relative path, refusing every symlink."""
    _require(isinstance(relative, str) and relative and "\\" not in relative,
             "invalid relative evidence path")
    parts = PurePosixPath(relative)
    _require(not parts.is_absolute() and parts.as_posix() == relative
             and all(p not in (".", "..") for p in parts.parts),
             f"invalid relative evidence path: {relative}")
    root = Path(root).absolute()
    _require(root.is_dir() and not root.is_symlink(), f"invalid root: {root}")
    _require(not any(parent.is_symlink() for parent in root.parents), f"symlink root parent: {root}")
    current = root
    for index, part in enumerate(parts.parts):
        current = current / part
        mode = current.lstat().st_mode
        _require(not stat.S_ISLNK(mode), f"symlink evidence path: {relative}")
        if index < len(parts.parts) - 1:
            _require(stat.S_ISDIR(mode), f"non-directory evidence parent: {relative}")
        else:
            _require(stat.S_ISREG(mode), f"not a regular evidence file: {relative}")
    return current


def _read_bound(record, roots):
    _require(isinstance(record, dict) and set(record) == {"root", "path", "bytes", "sha256"},
             "unexpected evidence identity schema")
    _require(record["root"] in roots, "unexpected evidence root")
    _integer(record["bytes"], "evidence bytes")
    _require(isinstance(record["sha256"], str)
             and re.fullmatch(r"[0-9a-f]{64}", record["sha256"]), "invalid evidence SHA256")
    path = _regular_path(roots[record["root"]], record["path"])
    with path.open("rb") as handle:
        raw = handle.read()
    _require(_identity(raw) == {k: record[k] for k in ("bytes", "sha256")},
             f"evidence identity mismatch: {record['path']}")
    return _json(raw, record["path"])


def _dates(values, label):
    _require(isinstance(values, list) and values, f"missing origin calendar: {label}")
    _require(all(isinstance(v, str) and date.fromisoformat(v).isoformat() == v for v in values),
             f"invalid origin date: {label}")
    _require(values == sorted(set(values)), f"duplicate or unordered origins: {label}")
    return values


def _false(record, key, label):
    _require(record.get(key) is False, f"unexpected authorization/adoption: {label}.{key}")


def audit(config_path, repository_root, runtime_root):
    """Verify registered receipt identities and summarize, without changing state."""
    roots = {"repository": Path(repository_root), "runtime": Path(runtime_root)}
    config_path = Path(config_path)
    _require(not config_path.is_symlink() and config_path.is_file()
             and not any(p.is_symlink() for p in config_path.absolute().parents), "invalid register path")
    raw_config = config_path.read_bytes()
    config = _json(raw_config, "register")
    _require(set(config) == {"schema_version", "kind", "scope", "origins", "evidence"},
             "unexpected register schema")
    _require(type(config["schema_version"]) is int and config["schema_version"] == 1
             and config["kind"] == "shared_input_preparation_register", "unsupported register schema")
    _require(config["scope"] == [1, 2, 3, 4] and all(type(n) is int for n in config["scope"]),
             "only preparation stages 1 through 4 are supported")
    origins = _dates(config["origins"], "register")
    _require(isinstance(config["evidence"], dict) and set(config["evidence"]) == set(EVIDENCE),
             "register must bind exactly the six preparation evidence files")
    sources = {key: _read_bound(config["evidence"][key], roots) for key in EVIDENCE}
    for key, expected_kind in EVIDENCE.items():
        item = sources[key]
        _require(item.get("kind") == expected_kind, f"unexpected evidence kind: {key}")
        # The published CFS closeout predates a numeric schema_version member.
        _require((key == "cfs_execution" and "schema_version" not in item)
                 or (type(item.get("schema_version")) is int and item["schema_version"] == 1),
                 f"unsupported evidence schema: {key}")
    contract = sources["stage_contract"]
    settled = contract["settled_invariants"]
    _require(_dates(settled["registered_input_origins"], "stage contract") == origins,
             "register and stage contract origin mismatch")
    models = settled["models"]
    _require(isinstance(models, list) and len(models) == len(set(models))
             and set(models) == set(MODEL_NAMES), "stage contract must contain all nine models exactly once")
    _require(settled["older_nldas_edition_policy"] == "recovered_original_editions_only"
             and settled["full_history_fitting_requires_named_user_approval"] is True,
             "settled source or fitting policy changed")
    _require(settled["historical_calendar_start"] == "1993-01-01"
             and settled["information_cutoff"] == "T23:59:00Z"
             and settled["historical_publication_policy"] == "reconstruct_original_availability",
             "settled history or information policy changed")
    for key in ("source_adoption_or_edition_assumption_requires_user_decision",
                "reference_replacement_requires_separate_user_approval"):
        if key in settled:
            _require(settled[key] is True, f"settled approval policy changed: {key}")
    legacy = sources["legacy_input_config"]
    rows = legacy["origins"]
    _require(isinstance(rows, list) and _dates([r["date"] for r in rows], "legacy input config") == origins,
             "legacy and preparation origin mismatch")
    _require(legacy["common_start"] == settled["historical_calendar_start"], "history start mismatch")
    _require(isinstance(legacy.get("qualification_limits"), dict) and legacy["qualification_limits"],
             "legacy qualification limitations missing")
    for key in ("model_fitting", "reference_replacement", "article_changes"):
        _false(legacy["permissions"], key, "legacy permissions")

    pilot = sources["gefs_pilot"]
    archive = sources["archive_execution"]
    status = archive["status"]
    for key in ("gefs_complete_28_day_paths", "gefs_paths_remaining_for_all51",
                "gefs_completed_pilot_tasks", "gefs_total_pilot_tasks", "hydrological_fits_started"):
        _integer(status[key], "archive " + key)
    pilot_link = archive["evidence"]["gefs_pilot"]
    _require(all(pilot_link[k] == config["evidence"]["gefs_pilot"][k] for k in ("bytes", "sha256")),
             "archive and registered GEFS pilot identity conflict")
    # Internal legacy absolute paths are not opened; only compare their declared identity/path suffix.
    _require(isinstance(pilot_link.get("path"), str)
             and Path(pilot_link["path"]).as_posix().endswith("/" + config["evidence"]["gefs_pilot"]["path"]),
             "archive and registered GEFS pilot path conflict")
    inventoried = _integer(status["gefs_origins_inventoried"], "inventoried origins")
    _require(inventoried == len(origins) and status["gefs_inventory_complete"] is True,
             "archive inventory does not cover registered calendar")
    origin = pilot["study_origin"]
    _require(origin in origins, "GEFS pilot origin outside registered calendar")
    _require(pilot["weather_issue_date"] == (date.fromisoformat(origin)
             + timedelta(days=settled["gefs_issue_day_offset"])).isoformat(), "GEFS pilot issue date mismatch")
    _require(pilot["time_contract"] == "gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h",
             "unsupported GEFS pilot time contract")
    days = settled["forecast_target_day_offsets"]
    members = settled["gefs_members"]
    _require(days == list(range(1, 29)) and members == list(range(31))
             and settled["gefs_issue_day_offset"] == -1 and settled["gefs_issue_hour_utc"] == 0
             and settled["gefs_last_native_lead_hours"] == 720, "unsupported settled GEFS calendar")
    expected_tasks = len(days) * len(members) * 4  # four common six-hour intervals per UTC day
    tasks = _integer(pilot["completed_tasks"], "pilot completed tasks")
    fields = _integer(pilot["native_rows"], "pilot native fields")
    _integer(pilot["total_tasks"], "pilot total tasks")
    _integer(pilot["checks"]["native_rows"], "pilot checked native fields")
    _require(type(pilot["first_publication_proven"]) is bool, "invalid GEFS publication proof flag")
    _require(pilot["status"] == "complete" and pilot["complete_28_day_path"] is True
             and pilot["all31_means_qualified"] is True
             and pilot["checks"]["complete_all31_coverage"] is True
             and pilot["checks"]["retained_archive_timestamps_before_information_cutoff"] is True
             and tasks == pilot["total_tasks"] == expected_tasks
             and fields == pilot["checks"]["native_rows"] == 2 * expected_tasks,
             "GEFS pilot completeness invariant failed")
    _require(pilot["first_publication_proven"] is pilot["checks"]["first_publication_proven"],
             "GEFS publication evidence inconsistent")
    _require(status["gefs_offline_replay_verified"] is True
             and status["gefs_complete_28_day_paths"] == 1
             and status["gefs_paths_remaining_for_all51"] == len(origins) - 1
             and status["gefs_completed_pilot_tasks"] == status["gefs_total_pilot_tasks"] == tasks,
             "archive and pilot completeness claims disagree")
    _false(pilot, "remaining_50_full_paths_started", "GEFS pilot")
    for item, keys, label in [
        (pilot, ("source_recipe_adopted",), "pilot"),
        (status, ("source_recipe_adopted", "new_model_input_release_complete", "production_ready"), "archive"),
        (sources["cfs_execution"], ("source_recipe_adopted", "full_history_retrieval_started", "article_modified"), "CFS"),
    ]:
        for key in keys:
            _false(item, key, label)
    _require(_integer(pilot["model_fits_started"], "pilot model fits") == 0
             and status["hydrological_fits_started"] == 0,
             "unexpected model fit in preparation evidence")

    cfs = sources["cfs_execution"]
    _require(_integer(cfs["model_fits_started"], "CFS model fits") == 0, "unexpected CFS-stage fit")
    numeric = cfs["numerical_cfs"]
    for key in ("successful_native_response_count", "verified_native_field_count", "verified_daily_row_count"):
        _integer(numeric[key], "CFS " + key)
    _false(numeric, "real_numerical_result_replayed", "CFS numerical evidence")
    _require(numeric["verified_native_field_count"] == 0 and numeric["verified_daily_row_count"] == 0,
             "new CFS numerical qualification requires a new preparation evidence schema")
    gauge = sources["historical_qualification"]["usgs_utc_candidate"]
    candidates = gauge["candidate_days"]
    _require(isinstance(candidates, list), "invalid gauge candidate days")
    _dates([row["date"] for row in candidates], "gauge samples")
    _require(all(type(row["qualification_complete"]) is bool for row in candidates), "invalid gauge qualification flag")
    complete_days = sum(row["qualification_complete"] for row in candidates)
    _integer(gauge["distinct_target_days"], "gauge distinct days")
    _integer(gauge["days_meeting_strict_quadrature_rule"], "gauge complete days")
    _require(len(candidates) == gauge["distinct_target_days"]
             and complete_days == gauge["days_meeting_strict_quadrature_rule"], "gauge sample counts disagree")
    for key in ("full_1993_history_qualified", "historical_publication_vintage_reconstructed", "scientific_quality_policy_adopted"):
        _false(gauge, key, "gauge")
    hist_scope = sources["historical_qualification"]["scope_status"]
    for key in ("fitting_authorized", "new_weather_source_adopted", "new_UTC_gauge_series_adopted"):
        _false(hist_scope, key, "historical scope")
    _require(_integer(hist_scope["hydrological_model_fits_started"], "historical model fits") == 0,
             "unexpected historical-stage fit")

    result = {
        "schema_version": 1, "kind": "shared_input_preparation_status", "scope": [1, 2, 3, 4],
        "status": "preparation_incomplete", "register_identity": _identity(raw_config),
        "verification_scope": "exact six registered JSON identities and their receipt claims; nested native files not replayed",
        "evidence": config["evidence"],
        "summary": {
            "registered_origins": len(origins), "gefs_origins_inventoried": inventoried,
            "forecast_numerically_complete_origins": status["gefs_complete_28_day_paths"],
            "forecast_paths_remaining": len(origins) - status["gefs_complete_28_day_paths"],
            "cfs_verified_native_fields": numeric["verified_native_field_count"],
            "cfs_verified_daily_rows": numeric["verified_daily_row_count"],
            "gauge_sample_days": len(candidates), "gauge_strict_complete_sample_days": complete_days,
            "authoritative_shared_bundles_with_qualifying_receipts": 0,
        },
        "gefs_pilot": {"origin": origin, "native_objects": tasks, "native_fields": fields,
                       "member_days_declared_complete": len(days) * len(members),
                       "mean_days_declared_complete": len(days),
                       "first_publication_proven": pilot["first_publication_proven"]},
        "legacy_inputs": {"registered_origins": len(rows), "authoritative_for_new_recipe": False,
                          "qualification_limits": legacy["qualification_limits"]},
        "cfs_source_qualification_gates": cfs["source_qualification_gates"],
        "origins": [], "model_capabilities": [],
        "source_recipe_adopted": False, "model_fitting_authorized": False,
        "model_fits_started_by_auditor": 0, "reference_replacement_authorized": False,
        "article_changes": False,
    }
    for row in rows:
        result["origins"].append({
            "origin": row["date"], "existing_role_metadata": row["role"],
            "source_editions_and_access": "UNKNOWN",
            "numerical_daily_data": {"forecast_numerical_complete": row["date"] == origin,
                                     "forecast_source_eligibility": "UNKNOWN", "readiness": "UNKNOWN"},
            "shared_origin_views": "UNKNOWN",
            "all9_consumption_and_compact_outputs": "UNKNOWN",
            "authoritative_shared_bundle_with_qualifying_receipt": False,
        })
    result["model_capabilities"] = [{"model": model, "observation_masks": "UNKNOWN",
                                      "as_of_bridge": "UNKNOWN", "shared_input_adapter": "UNKNOWN",
                                      "status": "pending_qualification"} for model in models]
    result["existing_role_counts"] = dict(sorted(Counter(row["role"] for row in rows).items()))
    # Refuse a register or receipt changed during the audit.
    _require(config_path.read_bytes() == raw_config, "register changed during audit")
    for key in EVIDENCE:
        _read_bound(config["evidence"][key], roots)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output", type=Path, help="create a fresh JSON file; never overwrite")
    args = parser.parse_args(argv)
    try:
        config = args.config or args.repository_root / "config/shared_input_preparation_20261208.json"
        report = audit(config, args.repository_root, args.runtime_root)
        rendered = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            _require(not any(parent.is_symlink() for parent in args.output.absolute().parents),
                     "symlink output parent")
            # O_EXCL also rejects a dangling symlink at the output path.
            descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w") as handle:
                handle.write(rendered)
        else:
            sys.stdout.write(rendered)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.stderr.write(f"Preparation audit refused: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
