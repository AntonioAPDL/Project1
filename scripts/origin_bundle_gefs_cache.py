#!/usr/bin/env python3
"""Reuse original GEFS point values and recover missing accumulation metadata.

This does not change or download the existing 25 native point-cache CSVs. It
checks the APCP inventory at every selected six-hour lead and ensemble member;
there is no assumption that control-member metadata represent all members.
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import origin_bundle_gefs as gefs


def read_csv(path: Path):
    with path.open() as handle:
        return list(csv.DictReader(handle))


def fetch_interval(task, budget):
    origin, member, lead = task
    url = gefs.object_url(origin, member, lead)
    raw, headers = gefs.fetch(url + ".idx", budget)
    entries = gefs.parse_idx(raw.decode())
    selected = [entry for entry in entries if entry["short_name"] == "APCP" and entry["level"] == "surface"]
    if len(selected) != 1:
        raise ValueError("Expected exactly one surface APCP index entry")
    entry = selected[0]
    match = re.fullmatch(r"(\d+)-(\d+) hour acc fcst", entry["description"])
    if not match or (int(match[1]), int(match[2])) != (lead - 6, lead):
        raise ValueError(f"Unexpected APCP accumulation interval: {entry['raw']}")
    if f":d={origin.replace('-', '')}00:" not in entry["raw"]:
        raise ValueError("Index initialization does not match requested origin")
    return {"index_sha256": gefs.sha256_bytes(raw), "index_line": entry["raw"],
            "index_etag": headers["etag"], "index_last_modified": headers["last_modified"],
            "start_step_hours": lead - 6, "end_step_hours": lead,
            "index_url": url + ".idx", "interval_evidence": "same_member_same_lead_public_grib_index"}


def build_cached_records(origin, catalog, metadata):
    selected = [row for row in catalog if row["init_date"] == origin and
                (row["short_name"] == "APCP" or row["level_descriptor"] == "0-0.1 m below ground")]
    if len(selected) != 2:
        raise ValueError("Missing or duplicate original topsoil/APCP cache")
    records = []
    for entry in selected:
        source = Path(entry["file_path"])
        digest = gefs.sha256_file(source)
        for row in read_csv(source):
            lead = int(row["lead_hours"])
            variable = entry["short_name"]
            if lead > 696 or lead % 6:
                continue
            for member in range(31):
                value = float(row[f"member_{member:02d}"])
                if not math.isfinite(value) or value < 0 or (variable == "SOILW" and value > 1):
                    raise ValueError("Invalid cached point value")
                meta = metadata[(member, lead)] if variable == "APCP" else {}
                records.append({"origin": origin, "cycle_hour_utc": 0, "member": member,
                                "lead_hours": lead, "short_name": variable, "value": value,
                                "units": entry["units"],
                                "start_step_hours": meta.get("start_step_hours", lead),
                                "end_step_hours": meta.get("end_step_hours", lead),
                                "step_type": "accum" if variable == "APCP" else "instant",
                                "selected_cell_lat": gefs.CELL["lat"],
                                "selected_cell_lon_0_360": gefs.CELL["lon"],
                                "source_cache": str(source), "source_cache_sha256": digest,
                                "index_sha256": meta.get("index_sha256", ""),
                                "index_line": meta.get("index_line", ""),
                                "index_etag": meta.get("index_etag", ""),
                                "index_last_modified": meta.get("index_last_modified", ""),
                                "index_url": meta.get("index_url", ""),
                                "interval_evidence": meta.get("interval_evidence", "native_soil_cache_variable_contract")})
    return sorted(records, key=lambda row: (row["member"], row["lead_hours"], row["short_name"]))


def run(args):
    output = args.output_root.resolve()
    if not any(part.startswith("origin_input_bundles_") for part in output.parts) or not any(parent.name.endswith("_runtime") for parent in output.parents):
        raise ValueError("Output must be inside an origin_input_bundles_* runtime campaign")
    if not 1 <= args.workers <= 32:
        raise ValueError("Workers must be in [1,32]")
    if output.exists() and any(output.iterdir()) and not (output / "interval_metadata.sqlite").exists():
        raise ValueError("Refusing nonempty foreign output root")
    output.mkdir(parents=True, exist_ok=True)
    lock = (output / "campaign.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    catalog = read_csv(args.catalog)
    origins = sorted({row["init_date"] for row in catalog})
    if len(origins) != 5:
        raise ValueError("Expected the original five-date GEFS catalog")
    config = {"catalog_sha256": gefs.sha256_file(args.catalog), "origins": origins,
              "main_algorithm_sha256": gefs.sha256_file(Path(gefs.__file__)),
              "cache_algorithm_sha256": gefs.sha256_file(Path(__file__)),
              "maximum_transfer_bytes_cumulative": int(args.max_transfer_gb * 10 ** 9),
              "contract": gefs.CONTRACT}
    conn = gefs.open_ledger(output / "interval_metadata.sqlite", config)
    # Keep the same task schema as the native extractor, but payloads are index metadata.
    completed = set(conn.execute("SELECT origin,member,lead FROM tasks WHERE status='ok'"))
    tasks = [(origin, member, lead) for origin in origins for member in range(31)
             for lead in range(6, 697, 6) if (origin, member, lead) not in completed]
    if args.max_files:
        tasks = tasks[:args.max_files]
    budget = gefs.TransferBudget(config["maximum_transfer_bytes_cumulative"], output / "transfer_bytes.ledger")
    counters = {"successful": 0, "failed": 0}
    started = time.monotonic()
    receipt = output / "invocations" / (gefs.datetime.now(gefs.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    gefs.atomic_json(receipt, {"started_utc": gefs.utc_now(), "configuration": config,
                               "workers": args.workers, "pending": len(tasks)})
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for offset in range(0, len(tasks), args.workers * 4):
            budget.assert_available()
            if shutil.disk_usage(output).free < 20 * 10 ** 9:
                raise RuntimeError("Free disk reserve exhausted")
            futures = {pool.submit(fetch_interval, task, budget): task
                       for task in tasks[offset:offset + args.workers * 4]}
            for future in as_completed(futures):
                origin, member, lead = futures[future]
                try:
                    payload = future.result()
                    conn.execute("INSERT OR REPLACE INTO tasks VALUES (?,?,?,'ok',?,'',?)",
                                 (origin, member, lead, json.dumps(payload, sort_keys=True), gefs.utc_now()))
                    counters["successful"] += 1
                except Exception as exc:
                    conn.execute("INSERT OR REPLACE INTO tasks VALUES (?,?,?,'failed','',?,?)",
                                 (origin, member, lead, str(exc), gefs.utc_now()))
                    counters["failed"] += 1
            conn.commit()
            budget.sync()
            progress = {**counters, "previously_successful": len(completed), "expected_files": len(origins) * 31 * 116,
                        "transferred_bytes_cumulative": budget.bytes, "elapsed_seconds": time.monotonic() - started}
            gefs.atomic_json(output / "progress.json", progress)
            print(json.dumps(progress), flush=True)
            if counters["failed"] >= max(32, counters["successful"] // 5):
                raise RuntimeError("Excessive index failures; successful records retained for resume")
    statuses = []
    for origin in origins:
        rows = conn.execute("SELECT member,lead,payload FROM tasks WHERE origin=? AND status='ok'", (origin,)).fetchall()
        if len(rows) != 31 * 116:
            statuses.append({"origin": origin, "status": "incomplete", "metadata_files": len(rows)})
            continue
        metadata = {(member, lead): json.loads(payload) for member, lead, payload in rows}
        native = build_cached_records(origin, catalog, metadata)
        daily = gefs.aggregate_daily(native, origin)
        folder = output / f"origin={origin}"
        gefs.atomic_csv(folder / "native_points.csv", native)
        gefs.atomic_csv(folder / "daily_members.csv", daily)
        manifest = {"origin": origin, "status": "complete", "native_rows": len(native),
                    "daily_rows": len(daily), "members": 31, "horizon_days": 28,
                    "time_contract": gefs.CONTRACT, "values_reused_from_original_cache": True,
                    "APCP_interval_metadata_verified_all_members": True,
                    "original_files_mutated": False,
                    "files": {name: gefs.sha256_file(folder / name) for name in ["native_points.csv", "daily_members.csv"]}}
        gefs.atomic_json(folder / "manifest.json", manifest)
        statuses.append(manifest)
    summary = {"origins": statuses, "all_complete": all(row["status"] == "complete" for row in statuses),
               **counters, "transferred_bytes_cumulative": budget.bytes, "elapsed_seconds": time.monotonic() - started}
    gefs.atomic_json(output / "summary.json", summary)
    gefs.atomic_json(receipt, {"finished_utc": gefs.utc_now(), "configuration": config, "result": summary})
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()
    lock.close()
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--max-transfer-gb", type=float, default=0.5)
    parser.add_argument("--max-files", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(run(args), indent=2))


if __name__ == "__main__":
    main()
