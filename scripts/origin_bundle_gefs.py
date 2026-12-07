#!/usr/bin/env python3
"""Retrieve the GEFS point inputs for a declared forecast-origin study.

Only indexed messages for surface precipitation and the 0--0.1 m soil layer
are fetched. Global GRIB files are never saved. Successful native point
extractions live in a resumable SQLite ledger. The canonical daily target T+1
uses the UTC interval [T+1 00:00, T+2 00:00), so 28 days require lead 696 h.

Both variables use a common six-hour grid. APCP at odd three-hour endpoints
overlaps the following six-hour accumulation. SOILW three-hour archive objects
also have verified holes at one study origin; a common six-hour sample avoids
interpolation and varying sampling recipes across origins.
"""

from __future__ import annotations

import argparse
import csv
import fcntl
import hashlib
import io
import json
import math
import os
import shutil
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

HTTP_ROOT = "https://noaa-gefs-pds.s3.amazonaws.com"
SITE = {"site_id": "11160500", "lat": 37.0443931, "lon": -122.072464}
CELL = {"lat": 37.0, "lon": 238.0, "index": 106 * 720 + 476}
CONTRACT = "gefs_point_daily_v2_calendar_start_utc_common_6h"
_LOCAL = threading.local()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    os.replace(temp, path)


def atomic_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Cannot write empty CSV: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp, path)


def native_leads(max_lead: int = 696) -> list[int]:
    if max_lead < 0 or max_lead > 840 or max_lead % 6:
        raise ValueError("GEFS maximum lead must be a multiple of 6 in [0,840]")
    return list(range(0, max_lead + 1, 6))


def legacy_native_leads(max_lead: int = 840) -> list[int]:
    """Original cache contract, retained solely for complete native replay."""
    if max_lead < 0 or max_lead > 840 or max_lead % 6:
        raise ValueError("Legacy GEFS maximum lead must be a multiple of 6 in [0,840]")
    return list(range(0, min(240, max_lead) + 1, 3)) + list(range(246, max_lead + 1, 6))


def object_url(origin: str, member: int, lead: int) -> str:
    date.fromisoformat(origin)
    if not 0 <= member <= 30 or lead not in native_leads(840):
        raise ValueError("Invalid GEFS member or native lead")
    code = "gec00" if member == 0 else f"gep{member:02d}"
    return (f"{HTTP_ROOT}/gefs.{origin.replace('-', '')}/00/atmos/pgrb2ap5/"
            f"{code}.t00z.pgrb2a.0p50.f{lead:03d}")


def read_origins(path: Path) -> list[str]:
    content = path.read_text()
    if "," in content.splitlines()[0]:
        origins = [row["origin"] for row in csv.DictReader(io.StringIO(content))]
    else:
        origins = [line.strip() for line in content.splitlines() if line.strip()]
    for origin in origins:
        date.fromisoformat(origin)
    if len(origins) != len(set(origins)):
        raise ValueError("Duplicate origins")
    return sorted(origins)


def parse_idx(text: str) -> list[dict[str, Any]]:
    entries = []
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) < 6:
            raise ValueError(f"Malformed GRIB index row: {line}")
        entries.append({"offset": int(parts[1]), "short_name": parts[3],
                        "level": parts[4], "description": parts[5], "raw": line})
    offsets = [row["offset"] for row in entries]
    if not entries or offsets != sorted(set(offsets)):
        raise ValueError("GRIB index offsets must be unique and ascending")
    return entries


def select_ranges(entries: list[dict[str, Any]], lead: int) -> list[dict[str, Any]]:
    wanted = [("SOILW", "0-0.1 m below ground")]
    if lead and lead % 6 == 0:
        wanted.append(("APCP", "surface"))
    selected = []
    for variable, level in wanted:
        indexes = [i for i, entry in enumerate(entries)
                   if (entry["short_name"], entry["level"]) == (variable, level)]
        if len(indexes) != 1:
            raise ValueError(f"Expected exactly one index match for {variable}:{level}")
        index = indexes[0]
        if index + 1 >= len(entries):
            raise ValueError("Selected final GRIB message requires unsupported object HEAD")
        selected.append({**entries[index], "start": entries[index]["offset"],
                         "end": entries[index + 1]["offset"] - 1})
    return selected


class TransferBudget:
    """Cumulative append-only payload charge ledger, including failed retries.

    A response already in flight can cross the cap by at most one 64 KiB chunk
    per worker. No further HTTP request begins once the cap is reached.
    """
    def __init__(self, maximum_bytes: int, ledger: Path | None = None):
        if maximum_bytes <= 0:
            raise ValueError("Transfer budget must be positive")
        self.maximum = maximum_bytes
        self.bytes = 0
        self.requests = 0
        self.lock = threading.Lock()
        self.ledger = ledger
        self.fd = None
        if ledger is not None:
            if ledger.exists():
                with ledger.open() as handle:
                    self.bytes = sum(int(line.strip()) for line in handle if line.strip())
            self.fd = os.open(ledger, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)

    def assert_available(self) -> None:
        with self.lock:
            if self.bytes >= self.maximum:
                raise RuntimeError("Cumulative GEFS transfer budget exhausted")

    def record(self, size: int) -> None:
        with self.lock:
            self.bytes += size
            self.requests += 1
            if self.fd is not None:
                os.write(self.fd, f"{size}\n".encode())
            if self.bytes > self.maximum:
                raise RuntimeError("GEFS transfer budget exceeded; resume with a larger explicit budget")

    def sync(self) -> None:
        if self.fd is not None:
            os.fsync(self.fd)


def session():
    import requests
    if not hasattr(_LOCAL, "session"):
        _LOCAL.session = requests.Session()
        _LOCAL.session.headers.update({"User-Agent": "hydrologic-origin-point-extraction/1.0",
                                       "Accept-Encoding": "identity"})
        adapter = requests.adapters.HTTPAdapter(pool_connections=2, pool_maxsize=2)
        _LOCAL.session.mount("https://", adapter)
    return _LOCAL.session


def fetch(url: str, budget: TransferBudget, start: int | None = None,
          end: int | None = None, retries: int = 3) -> tuple[bytes, dict[str, Any]]:
    headers = {} if start is None else {"Range": f"bytes={start}-{end}"}
    for attempt in range(retries):
        try:
            budget.assert_available()
            with session().get(url, headers=headers, timeout=(10, 35), stream=True) as response:
                response.raise_for_status()
                if start is not None:
                    expected = end - start + 1
                    expected_range = f"bytes {start}-{end}/"
                    if response.status_code != 206 or not response.headers.get("Content-Range", "").startswith(expected_range):
                        raise ValueError("Server did not honor exact byte range; refusing global download")
                else:
                    expected = 128 * 1024
                chunks = []
                count = 0
                for chunk in response.iter_content(65536):
                    count += len(chunk)
                    budget.record(len(chunk))
                    if count > expected:
                        raise ValueError("Response exceeds permitted byte count")
                    chunks.append(chunk)
                if start is not None and count != expected:
                    raise ValueError("Truncated GRIB byte range")
                return b"".join(chunks), {"etag": response.headers.get("ETag"),
                                          "last_modified": response.headers.get("Last-Modified"),
                                          "content_range": response.headers.get("Content-Range")}
        except Exception:
            if attempt + 1 == retries:
                raise
            time.sleep(0.5 * 2 ** attempt)
    raise AssertionError("Unreachable")


def decode_message(data: bytes, expected_variable: str, expected_lead: int) -> dict[str, Any]:
    from eccodes import codes_get, codes_get_double_element, codes_new_from_message, codes_release
    handle = codes_new_from_message(data)
    try:
        short = str(codes_get(handle, "shortName"))
        expected_short = "soilw" if expected_variable == "SOILW" else "tp"
        if short != expected_short:
            raise ValueError(f"GRIB variable mismatch {short} != {expected_short}")
        for key, expected in {"Ni": 720, "Nj": 361,
                              "latitudeOfFirstGridPointInDegrees": 90,
                              "longitudeOfFirstGridPointInDegrees": 0,
                              "iDirectionIncrementInDegrees": 0.5,
                              "jDirectionIncrementInDegrees": 0.5,
                              "iScansNegatively": 0, "jScansPositively": 0,
                              "jPointsAreConsecutive": 0, "alternativeRowScanning": 0}.items():
            if float(codes_get(handle, key)) != expected:
                raise ValueError(f"Unexpected GEFS grid geometry: {key}")
        start = int(codes_get(handle, "startStep"))
        end = int(codes_get(handle, "endStep"))
        if end != expected_lead:
            raise ValueError("GRIB end step does not match requested lead")
        step_type = str(codes_get(handle, "stepType"))
        units = str(codes_get(handle, "units"))
        if expected_variable == "APCP" and (step_type != "accum" or start != end - 6):
            raise ValueError("APCP six-hour endpoint is not the expected nonoverlapping six-hour accumulation")
        if expected_variable == "APCP" and units not in {"kg m**-2", "kg m-2", "mm"}:
            raise ValueError(f"Unsupported precipitation units: {units}")
        if expected_variable == "SOILW" and (step_type != "instant" or units not in {"Proportion", "m**3 m**-3", "m3/m3"}):
            raise ValueError("Unsupported soil time statistic or physical units")
        value = float(codes_get_double_element(handle, "values", CELL["index"]))
        if not math.isfinite(value) or value < 0 or (expected_variable == "SOILW" and value > 1):
            raise ValueError(f"Invalid physical point value: {value}")
        return {"short_name": expected_variable, "value": value, "units": units,
                "start_step_hours": start, "end_step_hours": end, "step_type": step_type,
                "grib_data_date": int(codes_get(handle, "dataDate")),
                "grib_data_time": int(codes_get(handle, "dataTime")),
                "grib_perturbation_number": int(codes_get(handle, "perturbationNumber")),
                "selected_cell_lat": CELL["lat"], "selected_cell_lon_0_360": CELL["lon"],
                "message_sha256": sha256_bytes(data), "message_bytes": len(data)}
    finally:
        codes_release(handle)


def extract_task(task: tuple[str, int, int], budget: TransferBudget) -> dict[str, Any]:
    origin, member, lead = task
    url = object_url(origin, member, lead)
    started = time.monotonic()
    idx, idx_headers = fetch(url + ".idx", budget)
    ranges = select_ranges(parse_idx(idx.decode()), lead)
    rows = []
    for entry in ranges:
        raw, headers = fetch(url, budget, entry["start"], entry["end"])
        point = decode_message(raw, entry["short_name"], lead)
        if (point["grib_data_date"] != int(origin.replace("-", ""))
                or point["grib_data_time"] != 0 or point["grib_perturbation_number"] != member):
            raise ValueError("Decoded GRIB initialization or ensemble member mismatch")
        rows.append({"origin": origin, "cycle_hour_utc": 0, "member": member,
                     "lead_hours": lead, **point, "object_url": url,
                     "byte_start": entry["start"], "byte_end": entry["end"],
                     "index_sha256": sha256_bytes(idx), "index_line": entry["raw"],
                     "etag": headers["etag"], "last_modified": headers["last_modified"],
                     "index_etag": idx_headers["etag"], "interval_evidence": "decoded_grib_message"})
    return {"rows": rows, "elapsed_seconds": time.monotonic() - started,
            "processed_utc": utc_now()}


def aggregate_daily(records: list[dict[str, Any]], origin: str,
                    horizon_days: int = 28, member_count: int = 31) -> list[dict[str, Any]]:
    """Build canonical dates T+1..T+horizon, never sum overlapping APCP."""
    required_lead = (horizon_days + 1) * 24
    expected_soil = native_leads(required_lead)
    grouped: dict[tuple[int, str], dict[int, dict[str, Any]]] = {}
    for row in records:
        key = (int(row["member"]), str(row["short_name"]))
        lead = int(row["lead_hours"])
        if lead in grouped.setdefault(key, {}):
            raise ValueError(f"Duplicate GEFS native record {key} lead {lead}")
        grouped[key][lead] = row
    output = []
    for member in range(member_count):
        soil = grouped.get((member, "SOILW"), {})
        precip = grouped.get((member, "APCP"), {})
        for day in range(1, horizon_days + 1):
            start = 24 * day
            end = start + 24
            ap_leads = list(range(start + 6, end + 1, 6))
            soil_leads = [lead for lead in expected_soil if start < lead <= end]
            if any(lead not in precip for lead in ap_leads) or any(lead not in soil for lead in soil_leads):
                raise ValueError(f"Incomplete native coverage for {origin}, member={member}, day={day}")
            total = 0.0
            for lead in ap_leads:
                row = precip[lead]
                if int(row["start_step_hours"]) != lead - 6 or int(row["end_step_hours"]) != lead:
                    raise ValueError("APCP intervals overlap or leave a gap")
                total += float(row["value"])
            previous = start
            soil_sum = 0.0
            for lead in soil_leads:
                soil_sum += (lead - previous) * float(soil[lead]["value"])
                previous = lead
            target = date.fromisoformat(origin) + timedelta(days=day)
            output.append({"origin": origin, "target_date": target.isoformat(), "forecast_day": day,
                           "member": member, "precip_mm": total, "soil_m3_m3": soil_sum / 24,
                           "interval_start_utc": target.isoformat() + "T00:00:00Z",
                           "interval_end_utc": (target + timedelta(days=1)).isoformat() + "T00:00:00Z",
                           "native_precip_intervals": 4, "native_soil_samples": len(soil_leads),
                           "soil_daily_statistic": "six_hour_right_endpoint_mean",
                           "time_contract": CONTRACT})
    return output


def open_ledger(path: Path, config: dict[str, Any]) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY,value TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS tasks (origin TEXT,member INTEGER,lead INTEGER,status TEXT,payload TEXT,error TEXT,updated_utc TEXT,PRIMARY KEY(origin,member,lead))")
    encoded = json.dumps(config, sort_keys=True)
    existing = conn.execute("SELECT value FROM metadata WHERE key='configuration'").fetchone()
    if existing and existing[0] != encoded:
        raise ValueError("Ledger configuration differs; use a fresh output directory")
    conn.execute("INSERT OR IGNORE INTO metadata VALUES ('configuration',?)", (encoded,))
    conn.commit()
    return conn


def retrieval_config(origins: list[str], maximum_transfer_bytes: int) -> dict[str, Any]:
    """Shared configuration identity for a fresh campaign or explicit migration."""
    import eccodes
    import requests
    if not callable(getattr(eccodes, "codes_get_double_element", None)):
        raise RuntimeError("Installed ecCodes lacks codes_get_double_element")
    return {"origins": origins, "max_lead": 696, "members": 31, "cycle_hour": 0,
            "variables": ["APCP_6h", "SOILW_0_0.1m_6h"], "contract": CONTRACT,
            "site": SITE, "cell": CELL, "algorithm_sha256": sha256_file(Path(__file__)),
            "decoder_versions": {"eccodes_python": eccodes.__version__,
                                 "eccodes_c": eccodes.codes_get_api_version(),
                                 "requests": requests.__version__},
            "maximum_transfer_bytes_cumulative": maximum_transfer_bytes}


def publish_origin(conn: sqlite3.Connection, output: Path, origin: str, expected_files: int) -> dict[str, Any]:
    successful = conn.execute("SELECT payload FROM tasks WHERE origin=? AND status='ok' ORDER BY member,lead", (origin,)).fetchall()
    if len(successful) != expected_files:
        return {"origin": origin, "status": "incomplete", "successful_files": len(successful),
                "expected_files": expected_files}
    native = [row for (payload,) in successful for row in json.loads(payload)["rows"]]
    daily = aggregate_daily(native, origin)
    folder = output / f"origin={origin}"
    atomic_csv(folder / "native_points.csv", native)
    atomic_csv(folder / "daily_members.csv", daily)
    manifest = {"origin": origin, "status": "complete", "native_rows": len(native),
                "daily_rows": len(daily), "members": 31, "horizon_days": 28,
                "time_contract": CONTRACT, "site": SITE, "cell": CELL,
                "files": {name: sha256_file(folder / name) for name in ["native_points.csv", "daily_members.csv"]}}
    atomic_json(folder / "manifest.json", manifest)
    return manifest


def retrieve(args: argparse.Namespace) -> dict[str, Any]:
    # Fail on an unsupported local decoder before any transfer or ledger creation.
    import eccodes
    import requests
    if not callable(getattr(eccodes, "codes_get_double_element", None)):
        raise RuntimeError("Installed ecCodes lacks codes_get_double_element")
    origins = read_origins(args.origins_file)
    output = args.output_root.resolve()
    if not 1 <= args.workers <= 32:
        raise ValueError("Workers must be in [1,32]")
    source_root = Path(__file__).resolve().parents[1]
    if output == source_root or source_root in output.parents or output == Path("/"):
        raise ValueError("GEFS output must be an external fresh directory or its own resumable ledger")
    if (not any(part.startswith("origin_input_bundles_") for part in output.parts)
            or not any(parent.name.endswith("_runtime") for parent in output.parents)):
        raise ValueError("GEFS output must be inside an origin_input_bundles_* runtime campaign")
    if output.exists() and any(output.iterdir()) and not (output / "native.sqlite").is_file():
        raise ValueError("Refusing a nonempty output directory without this campaign's ledger")
    if shutil.disk_usage(output.parent).free < args.minimum_free_gb * 10 ** 9:
        raise RuntimeError("Insufficient free disk space")
    output.mkdir(parents=True, exist_ok=True)
    campaign_lock = (output / "campaign.lock").open("a")
    try:
        fcntl.flock(campaign_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError("Another GEFS worker already owns this campaign")
    config = retrieval_config(origins, int(args.max_transfer_gb * 10 ** 9))
    conn = open_ledger(output / "native.sqlite", config)
    expected_per_origin = 31 * len(native_leads())
    completed = set(conn.execute("SELECT origin,member,lead FROM tasks WHERE status='ok'"))
    pending = [(origin, member, lead) for origin in origins for member in range(31)
               for lead in native_leads() if (origin, member, lead) not in completed]
    all_pending = len(pending)
    if args.max_files:
        pending = pending[:args.max_files]
    budget = TransferBudget(int(args.max_transfer_gb * 10 ** 9), output / "transfer_bytes.ledger")
    initial_bytes = budget.bytes
    started = time.monotonic()
    counters = {"successful": 0, "failed": 0}
    configuration_path = output / "campaign_configuration.json"
    if not configuration_path.exists():
        atomic_json(configuration_path, {**config,
                    "expected_files": expected_per_origin * len(origins),
                    "maximum_in_flight_overshoot_bytes": 32 * 65536})
    invocation = {"started_utc": utc_now(), "workers": args.workers, "initial_pending": all_pending,
                  "previously_transferred_bytes": initial_bytes, "max_files": args.max_files}
    receipt = output / "invocations" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    atomic_json(receipt, invocation)
    # Limit outstanding futures; never enqueue 100,000 futures at once.
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for offset in range(0, len(pending), args.workers * 4):
            budget.assert_available()
            if shutil.disk_usage(output).free < args.minimum_free_gb * 10 ** 9:
                raise RuntimeError("Free disk reserve exhausted; ledger retained for resume")
            batch = pending[offset:offset + args.workers * 4]
            futures = {pool.submit(extract_task, task, budget): task for task in batch}
            for future in as_completed(futures):
                origin, member, lead = futures[future]
                try:
                    payload = future.result()
                    conn.execute("INSERT OR REPLACE INTO tasks VALUES (?,?,?,'ok',?,'',?)",
                                 (origin, member, lead, json.dumps(payload, sort_keys=True), utc_now()))
                    counters["successful"] += 1
                except Exception as exc:
                    conn.execute("INSERT OR REPLACE INTO tasks VALUES (?,?,?,'failed','',?,?)",
                                 (origin, member, lead, f"{type(exc).__name__}: {exc}", utc_now()))
                    counters["failed"] += 1
            conn.commit()
            budget.sync()
            progress = {**counters, "requests_payload_chunks": budget.requests,
                        "transferred_bytes_this_invocation": budget.bytes - initial_bytes,
                        "transferred_bytes_cumulative": budget.bytes,
                        "elapsed_seconds": time.monotonic() - started,
                        "previously_successful": len(completed),
                        "expected_files": expected_per_origin * len(origins), "updated_utc": utc_now()}
            atomic_json(output / "progress.json", progress)
            print(json.dumps(progress), flush=True)
            if budget.bytes > budget.maximum:
                break
            if counters["failed"] >= max(32, counters["successful"] // 5):
                raise RuntimeError("Excessive failures; successful ledger rows retained for resume")
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    origins_status = [publish_origin(conn, output, origin, expected_per_origin) for origin in origins]
    summary = {"origins": origins_status, "all_complete": all(row["status"] == "complete" for row in origins_status),
               **counters, "transferred_bytes_this_invocation": budget.bytes - initial_bytes,
               "transferred_bytes_cumulative": budget.bytes,
               "elapsed_seconds_this_invocation": time.monotonic() - started}
    atomic_json(output / "summary.json", summary)
    atomic_json(receipt, {**invocation, "finished_utc": utc_now(), "result": summary})
    conn.close()
    campaign_lock.close()
    return summary


def audit_existing_catalog(catalog: Path, output: Path, max_lead: int = 840) -> dict[str, Any]:
    """Read-only replay of all cached variables/members; no daily reinterpretation."""
    with catalog.open() as handle:
        entries = list(csv.DictReader(handle))
    results = []
    expected_members = [f"member_{member:02d}" for member in range(31)]
    for entry in entries:
        path = Path(entry["file_path"])
        with path.open() as handle:
            reader = csv.DictReader(handle)
            if any(member not in reader.fieldnames for member in expected_members):
                raise ValueError(f"Missing cached ensemble members in {path}")
            rows = list(reader)
        leads = [int(row["lead_hours"]) for row in rows]
        expected = legacy_native_leads(max_lead)
        if entry["short_name"] == "APCP":
            expected = expected[1:]
        if leads != expected:
            raise ValueError(f"Incomplete or duplicate cached leads: {path}")
        values = [float(row[member]) for row in rows for member in expected_members]
        if any(not math.isfinite(value) or value < 0 for value in values):
            raise ValueError(f"Invalid cached native value: {path}")
        if entry["short_name"] == "SOILW" and max(values) > 1:
            raise ValueError(f"Nonphysical cached soil fraction: {path}")
        if any(int(row["cycle_hour"]) != 0 or row["init_date"] != entry["init_date"] for row in rows):
            raise ValueError(f"Cached issuance mismatch: {path}")
        results.append({"origin": entry["init_date"], "short_name": entry["short_name"],
                        "level_descriptor": entry["level_descriptor"], "units": entry["units"],
                        "path": str(path), "sha256": sha256_file(path), "native_rows": len(rows),
                        "members": 31, "max_lead_hours": max(leads), "minimum": min(values),
                        "maximum": max(values), "status": "native_cache_values_validated",
                        "accumulation_metadata": "not_present_in_cache_requires_idx_or_grib_evidence"})
    origins = sorted({entry["init_date"] for entry in entries})
    if any(sum(row["origin"] == origin for row in results) != 5 for origin in origins):
        raise ValueError("Each existing origin must retain APCP and all four soil layers")
    summary = {"catalog": str(catalog), "catalog_sha256": sha256_file(catalog),
               "origin_count": len(origins), "variable_files": len(results), "files": results,
               "original_files_mutated": False}
    atomic_json(output / "existing_cache_audit.json", summary)
    return summary


def plan(origins_file: Path) -> dict[str, Any]:
    origins = read_origins(origins_file)
    files = len(origins) * 31 * len(native_leads())
    soil_messages = files
    precip_messages = len(origins) * 31 * (696 // 6)
    return {"origins": origins, "file_count": files, "soil_messages": soil_messages,
            "precip_messages": precip_messages, "get_requests_without_retries": files + soil_messages + precip_messages,
            "sampled_estimate_transfer_gb": (files * 6000 + soil_messages * 95000 + precip_messages * 145000) / 10 ** 9,
            "raw_global_files_saved": 0, "site": SITE, "time_contract": CONTRACT,
            "last_required_lead_hours": 696,
            "estimate_basis": "Single 2021-02-22 control f003 probe; message sizes and latency vary"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    planning = sub.add_parser("plan")
    planning.add_argument("--origins-file", type=Path, required=True)
    extraction = sub.add_parser("retrieve")
    extraction.add_argument("--origins-file", type=Path, required=True)
    extraction.add_argument("--output-root", type=Path, required=True)
    extraction.add_argument("--workers", type=int, default=16)
    extraction.add_argument("--max-transfer-gb", type=float, default=40)
    extraction.add_argument("--minimum-free-gb", type=float, default=20)
    extraction.add_argument("--max-files", type=int, default=0)
    audit = sub.add_parser("audit-caches")
    audit.add_argument("--catalog", type=Path, required=True)
    audit.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "plan":
        result = plan(args.origins_file)
    elif args.command == "audit-caches":
        result = audit_existing_catalog(args.catalog, args.output_root)
    else:
        result = retrieve(args)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
