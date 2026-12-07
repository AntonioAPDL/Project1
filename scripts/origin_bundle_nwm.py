#!/usr/bin/env python3
"""Extract bounded NWM point ensembles without executing pickle instructions.

The archived point file is a protocol-4 native dictionary of string keys and
float values. Only that simple opcode dialect is accepted. Output is always a
new directory; neither the archive nor existing reference bundles are changed.

``reference_date_only`` preserves the established five-bundle convention:
source cycles are recorded, but the effective issue hour is zero. ``source_utc``
is a separate, explicitly labelled sensitivity extraction, never a silent fix.
Both policies select only forecasts issued on the requested origin date. New
primary inputs can aggregate on raw cms or log1p(cms), explicitly declared. A
separately named historical double-log
option exists only to reproduce the archived five reference inputs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import pickletools
import re
from itertools import chain
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator


SCHEMA_VERSION = 1
EXPECTED_MEMBERS = tuple(range(1, 8))
TIME_POLICIES = ("reference_date_only", "source_utc")
AGGREGATION_SCALES = ("raw_cms", "log1p_cms", "reference_log_log1p_cms")
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024
MAX_SELECTED_POINTS = 100_000
KEY_RE = re.compile(
    r"^(?:nwm|nwm2|nwmv3|nwmv2)\.(\d{8})/medium_range(?:_mem(\d+))?/"
    r"[^/]*\.t(\d{2})z\..*\.f(\d{1,3})\."
)
KNOWN_EXCEPTION_PAIRS = {
    "2019-03-11": ("2019-03-09", 0),
    "2020-03-15": ("2020-03-13", 6),
    "2020-03-16": ("2020-03-13", 6),
    "2020-03-17": ("2020-03-13", 6),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_origins(path: Path) -> list[date]:
    """Read either an origin_inventory CSV or one ISO date per text line."""
    if path.suffix.lower() == ".csv":
        with path.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        if not rows or "origin" not in rows[0]:
            raise ValueError("Origin CSV must have an origin column and rows")
        values = [row["origin"] for row in rows]
    else:
        values = [line.strip() for line in path.read_text().splitlines()
                  if line.strip() and not line.lstrip().startswith("#")]
    origins = [date.fromisoformat(value) for value in values]
    if not origins or len(origins) != len(set(origins)):
        raise ValueError("Origins must be nonempty and unique")
    return sorted(origins)


def iter_scalar_dictionary(path: Path) -> Iterator[tuple[str, float]]:
    """Parse a native string/float dictionary, without calling pickle.load.

    GLOBAL, REDUCE, BUILD, object construction, persistent references, memo reads,
    nested containers and all other pickle operations are refused. The parser
    retains only one key/value pair; its memory does not scale with archive size.
    A consumer must exhaust the iterator before writing qualified outputs.
    """
    seen_protocol = seen_dictionary = seen_stop = inside_batch = False
    pending_key = None
    with path.open("rb") as handle:
        for opcode, arg, position in pickletools.genops(handle):
            name = opcode.name
            if name == "PROTO":
                if seen_protocol or seen_dictionary or arg not in (4, 5):
                    raise ValueError("Only one protocol-4/5 native dictionary is supported")
                seen_protocol = True
            elif name == "FRAME":
                if not seen_protocol:
                    raise ValueError("FRAME before protocol")
            elif name == "EMPTY_DICT":
                if not seen_protocol or seen_dictionary:
                    raise ValueError("Nested or repeated dictionary is forbidden")
                seen_dictionary = True
            elif name == "MEMOIZE":
                if not seen_dictionary:
                    raise ValueError("Memo before dictionary")
            elif name == "MARK":
                if not seen_dictionary or inside_batch or pending_key is not None:
                    raise ValueError("Unexpected dictionary batch")
                inside_batch = True
            elif name in ("SHORT_BINUNICODE", "BINUNICODE", "BINUNICODE8"):
                if not seen_dictionary or pending_key is not None:
                    raise ValueError("Dictionary key/value shape is not string/float")
                pending_key = arg
            elif name == "BINFLOAT":
                if pending_key is None:
                    raise ValueError("Dictionary float has no string key")
                yield pending_key, arg
                pending_key = None
            elif name in ("SETITEMS", "SETITEM"):
                if not seen_dictionary or pending_key is not None:
                    raise ValueError("Incomplete dictionary pair")
                if name == "SETITEMS":
                    if not inside_batch:
                        raise ValueError("SETITEMS without MARK")
                    inside_batch = False
                elif inside_batch:
                    raise ValueError("SETITEM inside a batched dictionary")
            elif name == "STOP":
                if not seen_dictionary or inside_batch or pending_key is not None:
                    raise ValueError("Incomplete dictionary at STOP")
                seen_stop = True
                if handle.read(1):
                    raise ValueError("Trailing data after native dictionary")
            else:
                raise ValueError(f"Unsupported pickle opcode {name} at byte {position}")
    if not seen_stop:
        raise ValueError("Native dictionary has no STOP")


def parse_key(key: str) -> tuple[date, int, int, int] | None:
    match = KEY_RE.match(key)
    if match is None:
        return None
    issue, member, hour, lead = match.groups()
    parsed = (datetime.strptime(issue, "%Y%m%d").date(), int(hour),
              int(member or 1), int(lead))
    if not 0 <= parsed[1] < 24 or parsed[3] < 0:
        raise ValueError(f"Invalid source issue hour or lead in {key!r}")
    return parsed


def _csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _forward(value: float, scale: str) -> float:
    if scale == "raw_cms":
        return value
    if scale == "log1p_cms":
        return math.log1p(value)
    # Historical helper floored nonpositive raw flows before the outer log.
    return math.log(math.log1p(value if value > 0 else 1e-6))


def _inverse(value: float, scale: str) -> float:
    if scale == "raw_cms":
        return value
    return math.expm1(value if scale == "log1p_cms" else math.exp(value))


def _reference_comparison(path: Path, rows: list[dict], tolerance: float = 1e-10) -> dict:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        fields, reference = reader.fieldnames, list(reader)
    expected_fields = ["target_date"] + [f"member_{member:02d}" for member in EXPECTED_MEMBERS]
    if fields != expected_fields or [r["target_date"] for r in reference] != [r["target_date"] for r in rows]:
        raise ValueError(f"Reference daily schema/dates differ: {path}")
    differences = [abs(float(old[key]) - new[key]) for old, new in zip(reference, rows)
                   for key in expected_fields[1:]]
    maximum = max(differences, default=0.0)
    return {"path": str(path.resolve()), "sha256": sha256(path), "cells": len(differences),
            "max_abs_difference_cms": maximum, "absolute_tolerance_cms": tolerance,
            "passed": maximum <= tolerance}


def forecast_version(issue: date) -> str:
    """Historical operational chronology for this archive's 2018–2024 span."""
    if issue < date(2019, 6, 19):
        return "1.2"
    if issue < date(2021, 4, 20):
        return "2.0"
    if issue < date(2023, 9, 20):
        return "2.1"
    return "3.0"


def validate_history_exceptions(entries: dict | None, start: date | None, end: date | None,
                                allow_20190311_two_day_exception: bool = False) -> dict:
    """Require explicit approval and the exact availability-audited source pairs."""
    entries = dict(entries or {})
    if "exceptions" in entries:
        entries = dict(entries["exceptions"])
    if allow_20190311_two_day_exception and start is not None and start <= date(2019, 3, 11) <= end:
        entries.setdefault("2019-03-11", {"issue_date": "2019-03-09", "cycle_hour_utc": 0,
                                         "approval_status": "approved",
                                         "approval_reference": "explicit user approval recorded by supervising task"})
    if entries and (start is None or end is None):
        raise ValueError("Historical exceptions require a declared history interval")
    result = {}
    for target_string, specification in entries.items():
        if target_string not in KNOWN_EXCEPTION_PAIRS:
            raise ValueError(f"Unknown historical exception target: {target_string}")
        target, issue = date.fromisoformat(target_string), date.fromisoformat(specification["issue_date"])
        cycle = specification["cycle_hour_utc"]
        if issue >= target:
            raise ValueError("Historical exception issue must precede its target")
        if (issue.isoformat(), cycle) != KNOWN_EXCEPTION_PAIRS[target_string]:
            raise ValueError("Historical exception source differs from the audited issue/cycle")
        if not start <= target <= end:
            raise ValueError("Historical exception target is outside the requested interval")
        if specification.get("approval_status") != "approved" or not specification.get("approval_reference"):
            raise ValueError("Historical exception lacks explicit approval")
        result[target_string] = {**specification, "issue_lead_days": (target - issue).days}
    return result


def _history_rows(groups: dict, start: date, end: date, aggregation_scale: str = "log1p_cms",
                  exceptions: dict | None = None) -> list[dict]:
    rows = []
    for offset in range((end - start).days + 1):
        target = start + timedelta(days=offset)
        exception = (exceptions or {}).get(target.isoformat())
        issue = date.fromisoformat(exception["issue_date"]) if exception else target - timedelta(days=1)
        lead_days = (target - issue).days
        version = forecast_version(issue)
        expected = (1,) if version == "1.2" else tuple(range(1, 7 if version == "3.0" else 8))
        group = groups.get(target, {})
        member_values, member_raw_values, counts, source_hours, leads = [], [], [], set(), []
        complete = set(group) == set(expected)
        for member in expected:
            candidates = group.get(member, [])
            by_time = defaultdict(list)
            for point in candidates:
                by_time[point["target"]].append(point)
            hours = sorted(t.hour for t in by_time)
            complete = complete and hours in (list(range(24)), list(range(0, 24, 3)))
            hourly, hourly_raw = [], []
            for points in by_time.values():
                newest = max(p["source_issue_hour_utc"] for p in points)
                chosen = [p for p in points if p["source_issue_hour_utc"] == newest]
                hourly.append(sum(math.log1p(p["value_cms"]) for p in chosen) / len(chosen))
                hourly_raw.append(sum(p["value_cms"] for p in chosen) / len(chosen))
            if hourly:
                member_values.append(sum(hourly) / len(hourly))
                member_raw_values.append(sum(hourly_raw) / len(hourly_raw))
            counts.append(len(hours))
            source_hours.update(p["source_issue_hour_utc"] for p in candidates)
            leads.extend(p["lead_hours"] for p in candidates)
        raw_mean = sum(member_raw_values) / len(member_raw_values) if complete else ""
        log1p_mean = math.expm1(sum(member_values) / len(member_values)) if complete else ""
        rows.append({"date": target.isoformat(),
                     "discharge_cms": raw_mean if aggregation_scale == "raw_cms" else log1p_mean,
                     "discharge_arithmetic_mean_cms": raw_mean,
                     "discharge_log1p_mean_cms": log1p_mean,
                     "source_id": f"nwm_forecast_daily_{('two_day_exception' if lead_days == 2 else str(lead_days) + '_day_exception') if exception else 'one_step'}_v{version}",
                     "issue_date": issue.isoformat(), "forecast_version": version,
                     "issue_lead_days": lead_days,
                     "status": "complete" if complete else "missing_or_incomplete_native_bins",
                     "member_count": len(group), "expected_member_count": len(expected),
                     "daily_native_hour_counts": ";".join(map(str, counts)),
                     "source_issue_hours_utc": ";".join(map(str, sorted(source_hours))),
                     "lead_hours_min": min(leads) if leads else "",
                     "lead_hours_max": max(leads) if leads else ""})
    return rows


def extract_archive(archive: Path, origins: list[date], output: Path, *,
                    expected_sha256: str, time_policy: str = "reference_date_only",
                    aggregation_scale: str = "log1p_cms",
                    horizon_days: int = 8, references: dict[str, Path] | None = None,
                    history_start: date | None = None, history_end: date | None = None,
                    supplement_points: Path | None = None, supplement_sha256: str | None = None,
                    allow_20190311_two_day_exception: bool = False,
                    history_issue_exceptions: dict | None = None,
                    history_exception_ledger_path: Path | None = None,
                    max_archive_bytes: int = MAX_ARCHIVE_BYTES) -> dict:
    """Validate a pinned local archive, extract selected days, and write new files."""
    if archive.is_symlink():
        raise ValueError("Archive must not be a symlink")
    archive, output = archive.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError(f"Refusing existing output directory: {output}")
    if not archive.is_file() or archive.is_symlink():
        raise ValueError("Archive must be an existing regular local file")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("An explicit lowercase archive SHA-256 is required")
    if not 0 < archive.stat().st_size <= max_archive_bytes:
        raise ValueError("Archive exceeds the configured byte bound")
    if time_policy not in TIME_POLICIES or horizon_days != 8:
        raise ValueError("Choose a declared timing policy and the common eight-day horizon")
    if aggregation_scale not in AGGREGATION_SCALES or (aggregation_scale == "reference_log_log1p_cms" and time_policy != "reference_date_only"):
        raise ValueError("Historical double-log aggregation is allowed only for reference_date_only replay")
    if not origins or len(origins) != len(set(origins)) or len(origins) > 100:
        raise ValueError("Expected 1–100 unique origins")
    if (history_start is None) != (history_end is None):
        raise ValueError("Both history start and end are required")
    if history_start is not None and (time_policy != "source_utc" or not 0 <= (history_end - history_start).days <= 2000):
        raise ValueError("Historical extraction requires source_utc and at most 2001 dates")
    exception_ledger_source = None
    if history_exception_ledger_path is not None:
        ledger_from_file = json.loads(history_exception_ledger_path.read_text())
        if history_issue_exceptions is not None and history_issue_exceptions != ledger_from_file:
            raise ValueError("Exception ledger file and supplied specifications differ")
        history_issue_exceptions = ledger_from_file
        exception_ledger_source = {"path": str(history_exception_ledger_path.resolve()),
                                   "sha256": sha256(history_exception_ledger_path)}
    exceptions = validate_history_exceptions(history_issue_exceptions, history_start, history_end,
                                             allow_20190311_two_day_exception)
    exception_issue_strings = {date.fromisoformat(item["issue_date"]).strftime("%Y%m%d") for item in exceptions.values()}
    actual_hash = sha256(archive)
    if actual_hash != expected_sha256:
        raise ValueError("Archive SHA-256 differs from the pinned source")
    supplemental = []
    if (supplement_points is None) != (supplement_sha256 is None):
        raise ValueError("Supplemental points require both CSV and SHA-256")
    if supplement_points is not None:
        if supplement_points.stat().st_size > 8 * 1024 * 1024 or sha256(supplement_points) != supplement_sha256:
            raise ValueError("Supplemental point CSV exceeds byte bound or differs from SHA-256")
        with supplement_points.open(newline="") as handle:
            reader = csv.DictReader(handle)
            if not {"key", "value_cms", "source_url"} <= set(reader.fieldnames or []):
                raise ValueError("Supplemental point CSV lacks source identity")
            for row in reader:
                if not row["source_url"].startswith("https://storage.googleapis.com/national-water-model/"):
                    raise ValueError("Supplemental point URL is outside the declared public archive")
                if row["source_url"] != "https://storage.googleapis.com/national-water-model/" + row["key"]:
                    raise ValueError("Supplemental key and source URL differ")
                supplemental.append((row["key"], float(row["value_cms"])))
        if len(supplemental) != len({key for key, value in supplemental}):
            raise ValueError("Repeated supplemental point keys")

    requested_strings = {origin.strftime("%Y%m%d") for origin in origins}
    history_issue_start = (history_start - timedelta(days=1)).strftime("%Y%m%d") if history_start else None
    history_issue_end = (history_end - timedelta(days=1)).strftime("%Y%m%d") if history_end else None
    selected = defaultdict(list)
    history_groups = defaultdict(lambda: defaultdict(list))
    seen_selected_keys = set()
    source_pairs = 0
    for key, value in chain(iter_scalar_dictionary(archive), supplemental):
        source_pairs += 1
        match = KEY_RE.match(key)
        if match is None:
            continue
        issue_string = match.group(1)
        is_forecast = issue_string in requested_strings
        is_history = history_issue_start is not None and history_issue_start <= issue_string <= history_issue_end
        if issue_string in exception_issue_strings:
            is_history = True
        if not is_forecast and not is_history:
            continue
        parsed = parse_key(key)
        issue, source_hour, member, lead = parsed
        if member not in EXPECTED_MEMBERS:
            raise ValueError(f"Unexpected selected ensemble member {member}")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid selected nonnegative discharge: {key}")
        if is_forecast:
            if key in seen_selected_keys:
                raise ValueError(f"Repeated selected archive key: {key}")
            seen_selected_keys.add(key)
            if len(seen_selected_keys) > MAX_SELECTED_POINTS:
                raise ValueError("Selected point count exceeds the configured memory bound")
        effective_hour = 0 if time_policy == "reference_date_only" else source_hour
        target = datetime.combine(issue, datetime.min.time()) + timedelta(hours=effective_hour + lead)
        day = (target.date() - issue).days
        point = {"key": key, "source_issue_hour_utc": source_hour,
                 "effective_issue_hour_utc": effective_hour,
                 "member": member, "lead_hours": lead,
                 "target": target, "value_cms": value}
        if is_forecast and 1 <= day <= horizon_days:
            selected[issue].append(point)
        exception = exceptions.get(target.date().isoformat())
        one_step_allowed = day == 1 and exception is None
        exception_allowed = (exception is not None and issue.isoformat() == exception["issue_date"]
                             and source_hour == exception["cycle_hour_utc"])
        if is_history and (one_step_allowed or exception_allowed):
            history_groups[target.date()][member].append(point)

    # All parsing and numerical checks precede creation of any output directory.
    results, daily_by_origin, bins_by_origin, alternatives_by_origin = {}, {}, {}, {}
    for origin in sorted(origins):
        points = selected.get(origin, [])
        if not points:
            raise ValueError(f"No selected NWM point values for {origin}")
        native_groups = defaultdict(list)
        latest = defaultdict(list)
        for point in points:
            native_groups[(point["target"].date(), point["member"])].append(point)
            latest[(point["target"], point["member"])].append(point)
        hourly = defaultdict(list)
        hourly_raw, hourly_log1p = defaultdict(list), defaultdict(list)
        for (target, member), candidates in latest.items():
            newest = max(p["effective_issue_hour_utc"] for p in candidates)
            chosen = [p for p in candidates if p["effective_issue_hour_utc"] == newest]
            # Equal effective issue stamps retain ties, as the legacy latest rule does.
            hourly[(target.date(), member)].append(
                sum(_forward(p["value_cms"], aggregation_scale) for p in chosen) / len(chosen)
            )
            hourly_raw[(target.date(), member)].append(sum(p["value_cms"] for p in chosen) / len(chosen))
            hourly_log1p[(target.date(), member)].append(sum(math.log1p(p["value_cms"]) for p in chosen) / len(chosen))
        daily, bins, raw_daily, log1p_daily = [], [], [], []
        for day in range(1, horizon_days + 1):
            target_day = origin + timedelta(days=day)
            row = {"target_date": target_day.isoformat()}
            raw_row, log1p_row = dict(row), dict(row)
            for member in EXPECTED_MEMBERS:
                values = hourly.get((target_day, member), [])
                source = native_groups.get((target_day, member), [])
                unique_hours = sorted({p["target"].hour for p in source})
                # Require complete calendar bins at one or three hourly cadence.
                complete_bin = unique_hours in (list(range(24)), list(range(0, 24, 3)))
                if not values or (not complete_bin and time_policy == "source_utc"):
                    raise ValueError(f"Incomplete/unsupported daily bin at {origin}/{target_day}/member {member}: {unique_hours}")
                row[f"member_{member:02d}"] = _inverse(sum(values) / len(values), aggregation_scale)
                raw_values, log_values = hourly_raw[(target_day, member)], hourly_log1p[(target_day, member)]
                raw_row[f"member_{member:02d}"] = sum(raw_values) / len(raw_values)
                log1p_row[f"member_{member:02d}"] = math.expm1(sum(log_values) / len(log_values))
                bins.append({"target_date": target_day.isoformat(), "member": member,
                             "unique_target_hours": len(unique_hours), "native_point_count": len(source),
                             "complete_calendar_day": complete_bin,
                             "lead_hours_min": min(p["lead_hours"] for p in source),
                             "lead_hours_max": max(p["lead_hours"] for p in source),
                             "source_issue_hours_utc": ";".join(map(str, sorted({p["source_issue_hour_utc"] for p in source}))),
                             "effective_issue_hours_utc": ";".join(map(str, sorted({p["effective_issue_hour_utc"] for p in source})))})
                bins[-1].update({"calendar_bin_start_utc": f"{target_day.isoformat()}T00:00:00Z",
                                 "calendar_bin_end_exclusive_utc": f"{(target_day + timedelta(days=1)).isoformat()}T00:00:00Z",
                                 "first_native_valid_time_utc": min(p["target"] for p in source).isoformat() + "Z",
                                 "last_native_valid_time_utc": max(p["target"] for p in source).isoformat() + "Z"})
            daily.append(row)
            raw_daily.append(raw_row)
            log1p_daily.append(log1p_row)
        item = {"origin": origin.isoformat(), "days": horizon_days, "members": list(EXPECTED_MEMBERS),
                "selected_native_points": len(points),
                "source_issue_hours_utc": sorted({p["source_issue_hour_utc"] for p in points}),
                "effective_issue_hours_utc": sorted({p["effective_issue_hour_utc"] for p in points}),
                "daily_bin_counts": sorted({row["unique_target_hours"] for row in bins}),
                "all_daily_bins_complete": all(row["complete_calendar_day"] for row in bins),
                "finite_nonnegative": all(math.isfinite(value) and value >= 0 for row in daily
                                           for key, value in row.items() if key != "target_date"),
                "complete_eight_day_seven_member_matrix": True}
        reference = (references or {}).get(origin.isoformat())
        if reference is not None:
            item["reference_comparison"] = _reference_comparison(reference, daily)
        daily_by_origin[origin], bins_by_origin[origin], results[origin.isoformat()] = daily, bins, item
        alternatives_by_origin[origin] = {"nws_members_arithmetic.csv": raw_daily,
                                          "nws_members_log1p.csv": log1p_daily}

    manifest = {"schema_version": SCHEMA_VERSION, "created_utc": datetime.now(timezone.utc).isoformat(),
                "source_archive": {"path": str(archive), "sha256": actual_hash,
                                   "bytes": archive.stat().st_size, "native_pairs_scanned": source_pairs - len(supplemental)},
                "supplemental_points": {"path": str(supplement_points.resolve()), "sha256": supplement_sha256,
                                         "rows": len(supplemental)} if supplement_points else None,
                "extractor": {"path": str(Path(__file__).resolve()), "sha256": sha256(Path(__file__).resolve())},
                "contract": {"time_policy": time_policy, "source_cycle_recorded_separately": True,
                             "selection_rule": "issue_date_equals_origin; latest_effective_issue_per_target_time_member; retain_equal_stamp_ties",
                             "daily_aggregation": "mean_of_hourly_means_on_declared_scale_then_inverse_transform",
                             "aggregation_scale": aggregation_scale,
                             "historical_double_log_replay_only": aggregation_scale == "reference_log_log1p_cms",
                             "partial_last_day_allowed_only_for_reference_replay": time_policy == "reference_date_only",
                             "storage_scale": "raw_cms", "units": "m^3/s", "common_horizon_days": 8,
                             "declared_operational_reach_id": "17684066",
                             "spatial_identity_evidence": "registry declaration; scalar archive does not itself encode reach",
                             "pickle_handling": "nonexecuting restricted-opcode streaming parser; source SHA-256 required"},
                "origins": results, "origin_count": len(results),
                "all_matrices_qualified": True,
                "reference_comparison_count": sum("reference_comparison" in item for item in results.values()),
                "all_supplied_reference_comparisons_pass": all(
                    item.get("reference_comparison", {}).get("passed", True) for item in results.values()),
                "model_fitting_executed": False}
    if sha256(archive) != actual_hash:
        raise ValueError("Archive changed during extraction")
    output.mkdir(parents=True, exist_ok=False)
    for origin in sorted(origins):
        directory = output / f"origin={origin.isoformat()}"
        directory.mkdir()
        _csv(directory / "nws_members.csv", daily_by_origin[origin],
             ["target_date"] + [f"member_{member:02d}" for member in EXPECTED_MEMBERS])
        for filename, rows in alternatives_by_origin[origin].items():
            _csv(directory / filename, rows,
                 ["target_date"] + [f"member_{member:02d}" for member in EXPECTED_MEMBERS])
        bins = bins_by_origin[origin]
        _csv(directory / "daily_bins.csv", bins, list(bins[0]))
        results[origin.isoformat()]["output_sha256"] = {
            filename: sha256(directory / filename) for filename in
            ("nws_members.csv", "daily_bins.csv", "nws_members_arithmetic.csv", "nws_members_log1p.csv")}
    if history_start is not None:
        rows = _history_rows(history_groups, history_start, history_end, aggregation_scale,
                             exceptions)
        path = output / "shared_synthetic_daily.csv"
        _csv(path, rows, list(rows[0]))
        history_manifest = {"path": str(path), "sha256": sha256(path),
                            "start": history_start.isoformat(), "end": history_end.isoformat(),
                            "rows": len(rows), "complete_rows": sum(row["status"] == "complete" for row in rows),
                            "incomplete_dates": [row["date"] for row in rows if row["status"] != "complete"],
                            "issue_rule": "exact previous calendar date, except separately recorded explicitly approved issue exceptions",
                            "explicit_issue_exceptions": exceptions,
                            "issue_exception_ledger": exception_ledger_source,
                            "explicit_two_day_exception": {"target_date": "2019-03-11", "issue_date": "2019-03-09",
                                                           "authorization": "explicit user approval recorded by supervising task",
                                                           "reason": "2019-03-10 has no archived medium-range issue"}
                            if allow_20190311_two_day_exception else None,
                            "time_policy": time_policy, "daily_target_bin": "UTC calendar day [00:00,24:00)",
                            "aggregation_scale": aggregation_scale,
                            "daily_functional": "raw_arithmetic_time_and_member_mean" if aggregation_scale == "raw_cms" else "inverse_log1p_time_and_member_mean",
                            "aggregation": "equal mean across native target times and expected members on declared scale; inverse to raw cms",
                            "alternative_summaries": ["discharge_arithmetic_mean_cms", "discharge_log1p_mean_cms"],
                            "member_policy": "all operationally expected members; missing bins remain explicit gaps",
                            "source_archive": manifest["source_archive"], "extractor": manifest["extractor"]}
        manifest["synthetic_history"] = history_manifest
        (output / "shared_synthetic_daily.metadata.json").write_text(json.dumps(history_manifest, indent=2, sort_keys=True) + "\n")
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--origins", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--time-policy", default=TIME_POLICIES[0], choices=TIME_POLICIES)
    parser.add_argument("--aggregation-scale", default=AGGREGATION_SCALES[0], choices=AGGREGATION_SCALES)
    parser.add_argument("--references-json", type=Path,
                        help="Optional mapping of ISO origin dates to existing raw-cms reference CSV paths")
    parser.add_argument("--history-start", type=date.fromisoformat)
    parser.add_argument("--history-end", type=date.fromisoformat)
    parser.add_argument("--supplement-points", type=Path)
    parser.add_argument("--supplement-sha256")
    parser.add_argument("--allow-history-two-day-exception-20190311", action="store_true")
    parser.add_argument("--history-exceptions-json", type=Path,
                        help="Explicit approved date→issue/cycle ledger; pending or unknown exceptions are refused")
    args = parser.parse_args()
    references = json.loads(args.references_json.read_text()) if args.references_json else {}
    manifest = extract_archive(args.archive, read_origins(args.origins), args.output,
                               expected_sha256=args.archive_sha256, time_policy=args.time_policy,
                               aggregation_scale=args.aggregation_scale,
                               history_start=args.history_start, history_end=args.history_end,
                               supplement_points=args.supplement_points, supplement_sha256=args.supplement_sha256,
                               allow_20190311_two_day_exception=args.allow_history_two_day_exception_20190311,
                               history_exception_ledger_path=args.history_exceptions_json,
                               references={key: Path(value) for key, value in references.items()})
    print(json.dumps({"origins": manifest["origin_count"], "time_policy": args.time_policy,
                      "all_matrices_qualified": manifest["all_matrices_qualified"],
                      "all_supplied_reference_comparisons_pass": manifest["all_supplied_reference_comparisons_pass"],
                      "output": str(args.output.resolve())}, sort_keys=True))


if __name__ == "__main__":
    main()
