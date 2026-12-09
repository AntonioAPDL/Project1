#!/usr/bin/env python3
"""Prepare compact, explicitly declared NWM EMOS predictors without fitting.

The source is scanned once using the existing nonexecuting native-dictionary
reader. Only scalar sums and hour/lead bitsets are retained, rather than the
1.83 million source records. A historical replay is an explicit option; it
never changes source timestamps, existing bundles, or the original archive.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
import shutil
import statistics

try:
    from . import origin_bundle_nwm as nwm
except ImportError:
    import origin_bundle_nwm as nwm

MAX_ISSUES = 1600
MAX_OUTPUT_BYTES = 64 * 1024**2
MEMBERS = tuple(range(1, 8))
CADENCES = (1, 3)


def issue_windows(cutoffs: list[date], training_days: int = 365) -> list[date]:
    if not cutoffs or len(cutoffs) != len(set(cutoffs)) or not 1 <= training_days <= 365:
        raise ValueError("Require unique cutoffs and 1–365 training days")
    issues = sorted({cutoff - timedelta(days=offset) for cutoff in cutoffs
                     for offset in range(training_days + 1)})
    if len(issues) > MAX_ISSUES:
        raise ValueError("Requested union exceeds the bounded issue count")
    return issues


def _bits(values: range) -> int:
    return sum(1 << hour for hour in values)


def _csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError("Cannot write an empty feature table")
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _reduce(groups: dict, cycles: dict, issues: list[date], *, time_policy: str,
            aggregation_scale: str, allow_reference_partial_day8: bool) -> tuple[list, list, list]:
    members_rows, feature_rows, coverage_rows = [], [], []
    for issue in issues:
        source_cycles = cycles.get(issue, set())
        if len(source_cycles) > 1:
            raise ValueError(f"Multiple source cycles require a separate selection policy: {issue}")
        source_hour = next(iter(source_cycles)) if source_cycles else None
        effective = 0 if time_policy == "reference_date_only" else source_hour
        for day in range(1, 9):
            vals = []
            complete = True
            partial = False
            valid = source_hour is not None
            row = {"origin_date": issue.isoformat(), "target_date": (issue + timedelta(days=day)).isoformat(),
                   "lead_day": day, "nwm_version": nwm.forecast_version(issue),
                   "source_issue_hour_utc": source_hour if source_hour is not None else "",
                   "effective_issue_hour_utc": effective if effective is not None else ""}
            bins = []
            full_cadences = set()
            for member in MEMBERS:
                item = groups.get((issue, member, day))
                is_full = item is not None and item[2] in (_bits(range(24)), _bits(range(0, 24, 3)))
                cadence = next((step for step in CADENCES if item is not None and
                                item[2] == _bits(range(0, 24, step))), None)
                if cadence is not None:
                    full_cadences.add(cadence)
                legacy_partial = bool(allow_reference_partial_day8 and day == 8 and member > 1 and
                                      item is not None and item[2] in
                                      (_bits(range(13)), _bits(range(0, 13, 3))))
                if legacy_partial:
                    full_cadences.add(1 if item[2] == _bits(range(13)) else 3)
                valid = valid and (is_full or legacy_partial)
                complete = complete and is_full
                partial = partial or legacy_partial
                value = nwm._inverse(item[0] / item[1], aggregation_scale) if item else None
                if value is not None and (not math.isfinite(value) or value < 0):
                    raise ValueError("Nonfinite or negative reduced discharge")
                row[f"member_{member:02d}"] = value if value is not None else ""
                if value is not None:
                    vals.append(value)
                bins.append({"origin_date": issue.isoformat(), "lead_day": day, "member": member,
                             "native_point_count": item[1] if item else 0,
                             "native_valid_hours": ";".join(str(h) for h in range(24) if item and item[2] & (1 << h)),
                             "complete_calendar_day": is_full,
                             "legacy_partial_day8": legacy_partial,
                             "lead_min": item[3] if item else "", "lead_max": item[4] if item else ""})
            # Mixing cadences between members is not a complete common support.
            if len(full_cadences) > 1:
                valid = complete = False
            row.update({"complete_calendar_day": complete, "legacy_partial_day8": partial,
                        "eligible_declared_support": bool(valid and len(vals) == 7)})
            members_rows.append(row)
            coverage_rows.extend(bins)
            feature = {key: row[key] for key in ("target_date", "lead_day", "nwm_version",
                       "source_issue_hour_utc", "effective_issue_hour_utc", "complete_calendar_day",
                       "legacy_partial_day8", "eligible_declared_support")}
            feature.update({"issue_date": issue.isoformat(), "product_family": "NWM-" + nwm.forecast_version(issue)})
            transformed = [math.log1p(x) for x in vals]
            feature.update({"ensemble_mean": statistics.fmean(transformed) if row["eligible_declared_support"] else "",
                            "ensemble_variance": statistics.variance(transformed) if row["eligible_declared_support"] else "",
                            "n_members": len(vals), "predictor_scale": "log1p_cms"})
            feature_rows.append(feature)
    return members_rows, feature_rows, coverage_rows


def prepare(archive: Path, output: Path, *, cutoffs: list[date], expected_sha256: str,
            time_policy: str, aggregation_scale: str, training_days: int = 365,
            allow_reference_partial_day8: bool = False, disk_reserve: int = 20 * 1024**3) -> dict:
    archive, output = archive.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError(output)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("Require an explicit lowercase archive SHA-256")
    if time_policy not in nwm.TIME_POLICIES or aggregation_scale not in nwm.AGGREGATION_SCALES:
        raise ValueError("Require declared time and aggregation policies")
    if aggregation_scale == "reference_log_log1p_cms" and time_policy != "reference_date_only":
        raise ValueError("Historical double-log aggregation requires reference-date replay")
    if allow_reference_partial_day8 and (time_policy, aggregation_scale) != ("reference_date_only", "reference_log_log1p_cms"):
        raise ValueError("Partial day eight is allowed only for the registered historical double-log replay")
    issues = issue_windows(cutoffs, training_days)
    if not 0 < archive.stat().st_size <= nwm.MAX_ARCHIVE_BYTES:
        raise ValueError("Archive exceeds the bounded source size")
    if nwm.sha256(archive) != expected_sha256:
        raise ValueError("Archive SHA-256 differs from the pinned source")
    ancestor = output.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    if shutil.disk_usage(ancestor).free < disk_reserve + MAX_OUTPUT_BYTES:
        raise ValueError("Free-space reserve would be violated")
    selected = {d.strftime("%Y%m%d"): d for d in issues}
    groups, cycles, seen_leads = {}, {}, {}
    scanned = selected_count = 0
    for key, value in nwm.iter_scalar_dictionary(archive):
        scanned += 1
        match = nwm.KEY_RE.match(key)
        if match is None or match.group(1) not in selected:
            continue
        issue, source_hour, member, lead = nwm.parse_key(key)
        if member not in MEMBERS or not 1 <= lead <= 240:
            raise ValueError("Selected native member/lead outside the declared archive support")
        if not math.isfinite(value) or value < 0:
            raise ValueError("Selected native discharge is not finite and nonnegative")
        identity = (issue, source_hour, member)
        bits = seen_leads.get(identity, 0)
        if bits & (1 << lead):
            raise ValueError("Duplicate selected native issue/cycle/member/lead")
        seen_leads[identity] = bits | (1 << lead)
        cycles.setdefault(issue, set()).add(source_hour)
        selected_count += 1
        valid = datetime.combine(issue, datetime.min.time()) + timedelta(
            hours=lead + (0 if time_policy == "reference_date_only" else source_hour))
        day = (valid.date() - issue).days
        if not 1 <= day <= 8:
            continue
        identity = (issue, member, day)
        item = groups.setdefault(identity, [0.0, 0, 0, lead, lead])
        if item[2] & (1 << valid.hour):
            raise ValueError("Repeated native target hour; multiple-cycle averaging is forbidden")
        item[0] += nwm._forward(value, aggregation_scale)
        item[1] += 1
        item[2] |= 1 << valid.hour
        item[3], item[4] = min(lead, item[3]), max(lead, item[4])
    members, features, coverage = _reduce(groups, cycles, issues, time_policy=time_policy,
        aggregation_scale=aggregation_scale, allow_reference_partial_day8=allow_reference_partial_day8)
    if nwm.sha256(archive) != expected_sha256:
        raise ValueError("Archive changed during streaming extraction")
    summary = {"kind": "bounded_emos_nwm_predictor_preparation", "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "archive": {"path": str(archive), "sha256": expected_sha256, "bytes": archive.stat().st_size,
                    "native_pairs_scanned": scanned, "selected_native_points": selected_count,
                    "hash_verified_before_and_after": True},
        "extractor": {"path": str(Path(__file__).resolve()), "sha256": nwm.sha256(Path(__file__))},
        "native_parser": {"path": str(Path(nwm.__file__).resolve()), "sha256": nwm.sha256(Path(nwm.__file__))},
        "contract": {"time_policy": time_policy, "aggregation_scale": aggregation_scale,
            "daily_aggregation": "equal_mean_of_native_valid_hour_values_on_declared_scale_then_inverse",
            "valid_hour_interval": "target_date 00:00 inclusive to next 00:00 exclusive",
            "allow_reference_partial_day8": allow_reference_partial_day8,
            "predictor_transform": "log1p_of_each_reduced_member_cms_then_ensemble_mean_and_sample_variance",
            "variance_denominator": 6, "members": list(MEMBERS),
            "cycle_policy": "require_one_source_cycle_per_issue; preserve_source_cycle_in_outputs",
            "operational_reach_id_declared": 17684066,
            "reach_identity_basis": "existing recovery registry; source scalar dictionary has no reach field",
            "source_edition_or_publication_qualification_inferred": False},
        "cutoffs": [d.isoformat() for d in cutoffs], "training_days": training_days,
        "issues_requested": len(issues), "issues_present": len(cycles),
        "absent_issues": [d.isoformat() for d in issues if d not in cycles],
        "eligible_origin_lead_rows": sum(r["eligible_declared_support"] for r in features),
        "complete_origin_lead_rows": sum(r["complete_calendar_day"] for r in features),
        "total_origin_lead_rows": len(features),
        "all_eight_leads_eligible_origins": sum(all(r["eligible_declared_support"] for r in features if r["issue_date"] == d.isoformat()) for d in issues),
        "model_fits_started": 0, "reference_inputs_replaced": False, "policy_adopted": False,
        "outcome_data_accessed": False,
        "training_case_eligibility": "downstream: outcome observed by cutoff, lead-specific, same declared operational version and common-product support",
        "retention_limit_bytes": MAX_OUTPUT_BYTES}
    output.mkdir(parents=True, exist_ok=False)
    tables = {"nwm_members_daily.csv": members, "nwm_features.csv": features, "nwm_daily_coverage.csv": coverage}
    for name, rows in tables.items():
        _csv(output / name, rows)
    summary["outputs"] = {name: {"path": str(output / name), "sha256": nwm.sha256(output / name),
                                      "bytes": (output / name).stat().st_size, "rows": len(rows)}
                          for name, rows in tables.items()}
    if sum(item["bytes"] for item in summary["outputs"].values()) > MAX_OUTPUT_BYTES:
        raise ValueError("Output retention bound exceeded; incomplete output is not qualified")
    (output / "manifest.json").write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cutoffs", nargs="+", required=True)
    parser.add_argument("--training-days", type=int, default=365)
    parser.add_argument("--time-policy", choices=nwm.TIME_POLICIES, required=True)
    parser.add_argument("--aggregation-scale", choices=nwm.AGGREGATION_SCALES, required=True)
    parser.add_argument("--allow-reference-partial-day8", action="store_true")
    args = parser.parse_args()
    result = prepare(args.archive, args.output, cutoffs=[date.fromisoformat(x) for x in args.cutoffs],
        expected_sha256=args.archive_sha256, time_policy=args.time_policy,
        aggregation_scale=args.aggregation_scale, training_days=args.training_days,
        allow_reference_partial_day8=args.allow_reference_partial_day8)
    print(json.dumps({k: result[k] for k in ("kind", "issues_requested", "issues_present", "eligible_origin_lead_rows", "all_eight_leads_eligible_origins", "model_fits_started")}))


if __name__ == "__main__":
    main()
