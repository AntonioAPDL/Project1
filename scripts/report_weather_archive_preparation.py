#!/usr/bin/env python3
"""Summarize retained archive evidence without requesting data or fitting models.

Metadata availability, complete weather values and scientific source adoption
are distinct results. This report never changes the existing readiness contract.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config/weather_archive_report_20261207.json"
KINDS = {
    "nldas_report": "bounded_original_nldas_archive_recovery",
    "era5_inventory": "era5_dated_listing_inventory",
    "gefs_inventory": "gefs_prior_cycle_registered_inventory",
    "gefs_pilot": "gefs_prior_cycle_complete_path_pilot",
    "gefs_replay": "gefs_prior_cycle_offline_native_replay",
}


def parse_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def identity(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path.resolve()), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def within(root, relative):
    p = Path(relative)
    if p.is_absolute() or ".." in p.parts or "\\" in relative:
        raise ValueError("Expected a relative runtime evidence path")
    target = root / p
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Evidence path escapes runtime root")
    return target


def read_record(path):
    if path.stat().st_size > 16 * 1024**2:
        raise ValueError("Expected compact metadata evidence")
    return parse_json(path.read_bytes())


def integer(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer count")
    return value


def table_data(binding, runtime):
    path = Path(binding["path"])
    if not path.resolve().is_relative_to(runtime.resolve()):
        raise ValueError("Pilot table escapes runtime root")
    observed = identity(path)
    if any(observed[key] != binding[key] for key in ("bytes", "sha256")):
        raise ValueError("Pilot table identity differs")
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def pilot_tables(pilot, runtime):
    """Reproduce the statistical quantities, not just the CSV row counts."""
    scripts = str(Path(__file__).resolve().parent)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import origin_bundle_gefs_prior_cycle as prior
    origin = pilot["study_origin"]
    if pilot.get("time_contract") != prior.CONTRACT or pilot.get("weather_issue_date") != prior.weather_issue(origin):
        raise ValueError("Pilot timing contract differs")
    native = table_data(pilot["native_points"], runtime)
    members = table_data(pilot["daily_members"], runtime)
    means = table_data(pilot["daily_means"], runtime)
    prior.validate_native(native, origin, complete=True)
    expected_members = prior.aggregate_daily(native, origin)
    expected_means = prior.member_means(members, origin)
    def same(actual, expected):
        if len(actual) != len(expected):
            raise ValueError("Pilot table row count differs")
        for row, target in zip(actual, expected):
            if row.keys() != target.keys():
                raise ValueError("Pilot table quantities differ")
            for key, value in target.items():
                if type(value) in (int, float):
                    observed = float(row[key])
                    if not math.isfinite(observed) or not math.isclose(observed, value, rel_tol=1e-12, abs_tol=1e-12):
                        raise ValueError("Pilot table does not reproduce native arithmetic: " + key)
                elif row[key] != str(value):
                    raise ValueError("Pilot table date, member or timing differs: " + key)
    same(members, expected_members)
    same(means, expected_means)
    return {"native_rows": len(native), "daily_members": len(members), "daily_means": len(means),
            "native_and_daily_arithmetic_reproduced": True}


def replay_verified(replay, pilot, evidence, runtime):
    if not replay or replay.get("status") != "verified":
        return False
    expected_counts = {"native_rows_redecoded": 6944, "daily_members_reproduced": 868,
                       "daily_means_reproduced": 28, "network_requests": 0}
    if (replay.get("study_origin") != pilot["study_origin"] or
            replay.get("time_contract") != pilot["time_contract"] or
            any(type(replay.get(key)) is not int or replay[key] != value for key, value in expected_counts.items())):
        raise ValueError("Offline replay scope differs from the qualified pilot")
    bindings = replay.get("bindings")
    if not bindings:
        return False
    directory = Path(evidence["gefs_pilot"]["path"]).parent
    expected = {"pilot_receipt": evidence["gefs_pilot"],
                **{key: pilot[key] for key in ("native_points", "daily_members", "daily_means")},
                "inventory_binding": identity(directory/"inventory_binding.json"),
                "source_freeze": identity(directory.parent/"source_freeze.json")}
    if bindings.keys() != expected.keys():
        raise ValueError("Offline replay identity bindings are incomplete")
    for key, value in expected.items():
        path = Path(bindings[key]["path"])
        if not path.resolve().is_relative_to(runtime):
            raise ValueError("Replay binding escapes runtime")
        if bindings[key] != value or identity(path) != value:
            raise ValueError("Offline replay binding differs: " + key)
    return True


def body_counts(record):
    if "source_body_bytes_read" in record:
        return integer(record["source_body_bytes_read"]), integer(record.get("source_body_bytes_charged", record["source_body_bytes_read"]))
    if "response_bytes_read" in record:
        key = "response_body_bytes_charged" if "response_body_bytes_charged" in record else "body_budget_charged_bytes"
        if key in record:
            return integer(record["response_bytes_read"]), integer(record[key])
    return None


def compile_report(configuration, runtime):
    runtime = Path(runtime).resolve()
    spec = read_record(configuration)
    if spec.get("schema_version") != 1 or spec.get("kind") != "weather_archive_preparation_report_configuration":
        raise ValueError("Unexpected report configuration")
    if spec.get("registered_origins") != 51 or any(spec.get(key) is not False for key in
            ("source_recipe_adopted", "model_fitting_authorized", "reference_replacement_authorized")):
        raise ValueError("Preparation report cannot adopt sources or authorize fitting")
    evidence, records = {}, {}
    for key in (*KINDS, "production_readiness"):
        path = within(runtime, spec[key])
        if not path.exists():
            records[key] = None
            continue
        record = read_record(path)
        if key in KINDS and record.get("kind") != KINDS[key]:
            raise ValueError("Unexpected evidence kind: " + key)
        for flags in (record, record.get("summary", {})):
            if "source_recipe_adopted" in flags and flags["source_recipe_adopted"] is not False:
                raise ValueError("Source adoption requires a separate reviewed release")
            for counter in ("model_fits_started", "hydrological_fits_started"):
                if counter in flags and (type(flags[counter]) is not int or flags[counter] != 0):
                    raise ValueError("A preparation report cannot conceal model fitting")
        records[key] = record
        evidence[key] = identity(path)
    approval_path = within(runtime, spec["approval"])
    approval = read_record(approval_path)
    if (approval.get("kind") != "weather_archive_preparation_user_approval" or
            approval.get("authority") != "user" or approval.get("authorized") is not True or
            approval.get("source_adoption_authorized") is not False or
            approval.get("model_fitting_authorized") is not False):
        raise ValueError("Missing explicit preparation-only approval")
    plan_ref = approval["request_scope"]
    plan_path = Path(plan_ref["path"])
    if not plan_path.resolve().is_relative_to(runtime) or any(
            identity(plan_path)[k] != plan_ref[k] for k in ("bytes", "sha256")):
        raise ValueError("Approved scope identity differs")
    plan = read_record(plan_path)
    if any(spec["limits"][key] != plan["resource_limits"][key] for key in spec["limits"]):
        raise ValueError("Report limits differ from the approved package")
    evidence["approval"] = identity(approval_path)
    evidence["approved_scope"] = identity(plan_path)

    charged = observed = 0
    accounting = []
    accounted = {}
    seen = set()
    for entry in spec["body_accounting_receipts"]:
        path = within(runtime, entry["path"])
        if path.resolve() in seen:
            raise ValueError("Duplicate source-body accounting receipt")
        seen.add(path.resolve())
        record = read_record(path)
        body = integer(record[entry["observed_key"]])
        charge = integer(record[entry["charged_key"]])
        if charge < body:
            raise ValueError("Conservative charge is smaller than observed bytes")
        observed += body
        charged += charge
        accounting.append({"receipt": identity(path), "observed_bytes": body, "charged_bytes": charge})
        accounted[path.resolve()] = (body, charge)
    retained_files = {}
    required_accounting = {}
    for relative in spec["retained_roots"]:
        directory = within(runtime, relative)
        if directory.exists():
            for path in directory.rglob("*"):
                if path.is_symlink():
                    raise ValueError("Retained evidence must not follow symbolic links")
                if path.is_file():
                    retained_files[path.resolve()] = path.stat().st_size
                    if path.name == "receipt.json":
                        counts = body_counts(read_record(path))
                        if counts is not None:
                            required_accounting[path.resolve()] = counts
    for path, counts in required_accounting.items():
        if path in accounted and accounted[path] != counts:
            raise ValueError("Accounting entry differs from source capture receipt")
    missing_accounting = sorted(str(p) for p in required_accounting.keys() - accounted.keys())
    accounting_complete = bool(required_accounting) and not missing_accounting
    # Never report zero consumption merely because a manifest is still being
    # completed. Include known capture totals once, while flagging missing links.
    for path in required_accounting.keys() - accounted.keys():
        body, charge = required_accounting[path]
        if charge < body:
            raise ValueError("Discovered source capture undercharges observed bytes")
        observed += body
        charged += charge
    retained = sum(retained_files.values())
    limits = spec["limits"]
    if charged > limits["total_source_response_bytes"] or retained > limits["retained_bytes"]:
        raise ValueError("Preparation package exceeds an approved resource limit")

    nldas, era5, inventory, pilot, replay = (records[k] for k in KINDS)
    original_samples = integer(nldas["native_fora_samples_recovered"]) if nldas else 0
    noah_samples = integer(nldas["native_noah_samples_recovered"]) if nldas else 0
    if nldas and nldas.get("full_history_pair_recovered") is not False:
        raise ValueError("New claim of full recovery needs a separate reviewed qualification")
    coverage = era5["summary"] if era5 else {}
    completed = integer(inventory["completed_origins"]) if inventory else 0
    if completed > 51:
        raise ValueError("Inventoried origins exceed registered scope")
    if inventory and (len(inventory["origins"]) != completed or
                      len({r["study_origin"] for r in inventory["origins"]}) != completed):
        raise ValueError("Inventoried origin records are missing or duplicated")
    full_path = bool(pilot and pilot.get("status") == "complete" and
                     pilot.get("complete_28_day_path") is True and pilot.get("all31_means_qualified") is True)
    tasks = integer(pilot["completed_tasks"]) if pilot else 0
    if full_path:
        if pilot["study_origin"] != "2021-01-23" or tasks != 3472 or pilot.get("native_rows") != 6944:
            raise ValueError("Complete pilot scope differs")
        pilot_tables(pilot, runtime)
    reproduced = bool(full_path and replay_verified(replay, pilot, evidence, runtime))
    readiness = records["production_readiness"]
    if readiness and readiness.get("production_ready") is not False:
        raise ValueError("Preparation stage must not silently advance production readiness")
    return {"schema_version": 1, "kind": "weather_archive_preparation_summary",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "configuration": identity(configuration), "evidence": evidence,
        "status": {"original_fora_samples_recovered": original_samples,
            "original_noah_samples_recovered": noah_samples, "complete_original_historical_pair_recovered": False,
            "era5_listed_files": integer(coverage.get("listed_files", 0)),
            "era5_dated_listing_coverage_complete": coverage.get("dated_listing_coverage_complete") is True,
            "era5_original_edition_identity_proven": coverage.get("historical_edition_identity_proven") is True,
            "gefs_origins_inventoried": completed,
            "gefs_inventory_complete": bool(inventory and inventory.get("status") == "complete" and completed == 51),
            "gefs_completed_pilot_tasks": tasks, "gefs_total_pilot_tasks": 3472,
            "gefs_complete_28_day_paths": int(full_path), "gefs_paths_remaining_for_all51": 51 - int(full_path),
            "gefs_offline_replay_verified": reproduced,
            "source_recipe_adopted": False, "new_model_input_release_complete": False,
            "hydrological_fits_started": 0, "production_ready": False},
        "resources": {"observed_source_body_bytes": observed, "charged_source_body_bytes": charged,
            "body_accounting_complete": accounting_complete, "accounting_receipts": accounting,
            "required_accounting_receipts": sorted(str(p) for p in required_accounting),
            "missing_accounting_receipts": missing_accounting,
            "retained_bytes": retained, "free_bytes_at_report": shutil.disk_usage(runtime).free,
            "minimum_free_reserve_met": shutil.disk_usage(runtime).free >= limits["minimum_free_bytes"],
            "limits": limits,
            "exclusions": ["public research tools", "authentication", "HTTP and TLS transport overhead"]},
        "remaining_decisions": ["historical source and numerical edition", "spatial and soil-depth definitions",
            "historical source boundary and recent-history rule", "gauge availability and quality policy",
            "weather conditioning", "remaining forecast retrieval budget",
            "statistical selection protocol and numerical settings", "named full-history fitting approval"]}


def render(report):
    s, r = report["status"], report["resources"]
    yes = lambda x: "Complete" if x else "Pending"
    rows = [("Original NLDAS samples", f"{s['original_fora_samples_recovered']} FORA; {s['original_noah_samples_recovered']} Noah", "Samples do not establish full historical coverage"),
        ("ERA5 dated inventory", yes(s["era5_dated_listing_coverage_complete"]), "Numerical edition and source adoption remain separate"),
        ("Revised GEFS inventories", f"{s['gefs_origins_inventoried']}/51", "Archive listings; not 51 extracted paths"),
        ("Complete revised GEFS paths", f"{s['gefs_complete_28_day_paths']}/51", f"{s['gefs_paths_remaining_for_all51']} remaining; this package covers one pilot"),
        ("GEFS offline replay", yes(s["gefs_offline_replay_verified"]), "Retained native fields and derived tables"),
        ("New model input release", "Pending", "Historical recipe requires owner decision")]
    text = ["# Weather archive preparation results", "", "| Component | Result | Scope |", "|---|---|---|"]
    text.extend("| " + " | ".join(row) + " |" for row in rows)
    text += ["", f"Observed source-response bytes: {r['observed_source_body_bytes']:,}; conservative charge: {r['charged_source_body_bytes']:,} / {r['limits']['total_source_response_bytes']:,}.",
             "", "Source adoption and new hydrological fits remain pending. Native evidence and failure receipts are retained outside git.", ""]
    return "\n".join(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configuration", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_root.resolve()
    if not output.is_relative_to(args.runtime_root.resolve()):
        parser.error("Report output must remain in the runtime directory")
    report = compile_report(args.configuration, args.runtime_root)
    output.mkdir(parents=True, exist_ok=False)
    (output / "report_source.py").write_bytes(Path(__file__).read_bytes())
    (output / "configuration.json").write_bytes(args.configuration.read_bytes())
    (output / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (output / "summary.md").write_text(render(report))
    print(json.dumps(report["status"], sort_keys=True))


if __name__ == "__main__":
    main()
