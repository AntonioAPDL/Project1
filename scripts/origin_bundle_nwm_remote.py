#!/usr/bin/env python3
"""Recover missing daily NWM point cells with bounded public HTTP range reads.

Only missing cells from an exact previous-day issue are requested. Prefer the
12UTC cycle in the seven-member era, then 00, 06 and 18UTC for the same target
hour if the preferred object is absent. The one-member v1.2 archive uses 00UTC.
No next-day issue, other-version retrospective or interpolation is substituted.
HTTP objects are pinned by their generation and every received range is hashed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import h5py
import numpy as np
import requests

from origin_bundle_nwm import forecast_version, iter_scalar_dictionary, parse_key, sha256, validate_history_exceptions


BASE_URL = "https://storage.googleapis.com/national-water-model/"
FEATURE_ID = 17684066
MAX_NETWORK_BYTES = 2 * 1024**3


class RemoteUnavailable(Exception):
    pass


class NetworkBudget:
    def __init__(self, maximum=MAX_NETWORK_BYTES):
        self.maximum = maximum
        self.used = 0
        self.lock = threading.Lock()

    def consume(self, amount):
        with self.lock:
            if self.used + amount > self.maximum:
                raise RuntimeError("NWM recovery network byte budget exhausted")
            self.used += amount


class HTTPRangeFile(io.RawIOBase):
    """Small-block read-only seekable adapter with generation-pinned ranges."""
    def __init__(self, url, budget, block_size=65536, session=None):
        super().__init__()
        if not url.startswith(BASE_URL):
            raise ValueError("URL is outside the public NWM archive")
        self.url, self.budget, self.block_size = url, budget, block_size
        self.session = session or requests.Session()
        self.position, self.cache, self.ranges = 0, {}, []
        response = self.session.head(url, timeout=(10, 25))
        if response.status_code == 404:
            raise RemoteUnavailable("HTTP 404")
        response.raise_for_status()
        self.length = int(response.headers["Content-Length"])
        self.generation = response.headers.get("x-goog-generation")
        if not self.generation:
            raise ValueError("Public NWM object lacks a generation identifier")
        self.headers = {key: response.headers.get(key) for key in
                        ("ETag", "Last-Modified", "x-goog-generation", "Content-Length")}

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        position = offset if whence == 0 else self.position + offset if whence == 1 else self.length + offset
        if position < 0:
            raise ValueError("Negative remote seek")
        self.position = position
        return position

    def _block(self, start):
        if start not in self.cache:
            end = min(start + self.block_size, self.length) - 1
            if end < start:
                return b""
            self.budget.consume(end - start + 1)
            with self.session.get(self.url, params={"generation": self.generation},
                                  headers={"Range": f"bytes={start}-{end}"}, stream=True,
                                  timeout=(10, 30)) as response:
                if response.status_code != 206:
                    raise ValueError(f"Expected HTTP206 range, got {response.status_code}")
                expected = f"bytes {start}-{end}/{self.length}"
                if response.headers.get("Content-Range") != expected:
                    raise ValueError("Remote Content-Range differs from requested range")
                data = response.raw.read(end - start + 2)
            if len(data) != end - start + 1:
                raise ValueError("Remote range length differs")
            self.ranges.append({"start": start, "end": end, "sha256": hashlib.sha256(data).hexdigest()})
            self.cache[start] = data
        return self.cache[start]

    def read(self, size=-1):
        if size is None or size < 0:
            size = self.length - self.position
        size = min(size, max(self.length - self.position, 0))
        remaining, result = size, []
        while remaining:
            start = (self.position // self.block_size) * self.block_size
            block = self._block(start)
            offset = self.position - start
            part = block[offset:offset + remaining]
            if not part:
                break
            result.append(part)
            remaining -= len(part)
            self.position += len(part)
        return b"".join(result)

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)


def point_key(issue, cycle, member, lead):
    version = forecast_version(issue)
    folder = "medium_range" if version == "1.2" else f"medium_range_mem{member}"
    suffix = "channel_rt" if version == "1.2" else f"channel_rt_{member}"
    return (f"nwm.{issue:%Y%m%d}/{folder}/nwm.t{cycle:02d}z.medium_range."
            f"{suffix}.f{lead:03d}.conus.nc")


def missing_tasks(archive: Path, expected_sha: str, history_csv: Path):
    if archive.stat().st_size > 256 * 1024**2 or sha256(archive) != expected_sha:
        raise ValueError("Archive size/hash mismatch")
    with history_csv.open(newline="") as handle:
        gap_rows = [row for row in csv.DictReader(handle) if row["status"] != "complete"]
    issues = {row["issue_date"]: date.fromisoformat(row["issue_date"]) for row in gap_rows}
    wanted = {issue.strftime("%Y%m%d") for issue in issues.values()}
    present = set()
    for key, value in iter_scalar_dictionary(archive):
        if key[4:12] not in wanted:
            continue
        parsed = parse_key(key)
        if parsed is None:
            continue
        issue, cycle, member, lead = parsed
        target = datetime.combine(issue, datetime.min.time()) + timedelta(hours=cycle + lead)
        if target.date() == issue + timedelta(days=1) and math.isfinite(value) and value >= 0:
            present.add((issue, member, target.hour))
    tasks = []
    for issue in sorted(issues.values()):
        version = forecast_version(issue)
        members = [1] if version == "1.2" else range(1, 8)
        cadence = 3 if issue < date(2021, 4, 20) else 1
        preferred = 0 if version == "1.2" else 12
        for member in members:
            for target_hour in range(0, 24, cadence):
                if (issue, member, target_hour) not in present:
                    tasks.append({"issue_date": issue.isoformat(), "target_date": (issue + timedelta(days=1)).isoformat(),
                                  "target_hour": target_hour, "member": member,
                                  "forecast_version": version, "preferred_cycle": preferred})
    return tasks


def read_point(url, budget, feature_index=None):
    remote = HTTPRangeFile(url, budget)
    with h5py.File(remote, "r") as handle:
        feature = handle["feature_id"]
        if feature_index is None or feature_index >= len(feature) or int(feature[feature_index]) != FEATURE_ID:
            matches = np.flatnonzero(feature[:] == FEATURE_ID)
            if len(matches) != 1:
                raise ValueError("Operational feature not uniquely present")
            feature_index = int(matches[0])
        streamflow = handle["streamflow"]
        native = streamflow[feature_index].item()
        fill = streamflow.attrs.get("_FillValue")
        if fill is not None and native == np.asarray(fill).item():
            raise ValueError("Selected operational feature is missing")
        scale = float(np.asarray(streamflow.attrs.get("scale_factor", 1)).item())
        offset = float(np.asarray(streamflow.attrs.get("add_offset", 0)).item())
        value = float(native) * scale + offset
        if not math.isfinite(value) or value < 0:
            raise ValueError("Invalid physical discharge from remote point")
        units = streamflow.attrs.get("units", b"")
        if isinstance(units, bytes):
            units = units.decode()
    return value, feature_index, {"url": url, "headers": remote.headers,
                                   "ranges": remote.ranges, "feature_id": FEATURE_ID,
                                   "feature_index": feature_index, "native_value": native,
                                   "scale_factor": scale, "add_offset": offset, "units": str(units)}


def recover(archive: Path, expected_sha: str, history_csv: Path, output: Path, *, workers=4,
            max_network_bytes=MAX_NETWORK_BYTES, previous_manifest: Path | None = None,
            approved_exceptions: dict | None = None, exception_ledger_path: Path | None = None):
    if output.exists():
        raise FileExistsError("Refusing existing NWM recovery directory")
    if not 1 <= workers <= 4 or not 0 < max_network_bytes <= MAX_NETWORK_BYTES:
        raise ValueError("Recovery must use at most four workers and 2GiB")
    if archive.stat().st_size > 256 * 1024**2 or sha256(archive) != expected_sha:
        raise ValueError("Archive size/hash mismatch")
    exception_source = None
    if exception_ledger_path is not None:
        ledger_from_file = json.loads(exception_ledger_path.read_text())
        if approved_exceptions is not None and approved_exceptions != ledger_from_file:
            raise ValueError("Exception file and supplied approval differ")
        approved_exceptions = ledger_from_file
        exception_source = {"path": str(exception_ledger_path.resolve()), "sha256": sha256(exception_ledger_path)}
    inherited = []
    previous = None
    if previous_manifest is not None:
        previous = json.loads(previous_manifest.read_text())
        if previous["source_archive"]["sha256"] != expected_sha or previous["history_csv"]["sha256"] != sha256(history_csv):
            raise ValueError("Previous recovery uses different archive or history identities")
        inherited = [row for row in previous["results"] if row["status"] == "recovered" or row["issue_date"] == "2019-03-10"]
        tasks = [row for row in previous["results"] if row["status"] != "recovered" and row["issue_date"] != "2019-03-10"]
    else:
        tasks = missing_tasks(archive, expected_sha, history_csv)
    exceptions = None
    if approved_exceptions is not None:
        exception_entries = approved_exceptions.get("exceptions", approved_exceptions)
        targets = [date.fromisoformat(target) for target in exception_entries]
        if not targets:
            raise ValueError("Exception recovery needs a nonempty approved ledger")
        exceptions = validate_history_exceptions(approved_exceptions, min(targets), max(targets))
        inherited = [row for row in (previous or {}).get("results", []) if row["status"] == "recovered"]
        tasks = []
        for target, specification in sorted(exceptions.items()):
            issue = date.fromisoformat(specification["issue_date"])
            version = forecast_version(issue)
            cadence = 3 if issue < date(2021, 4, 20) else 1
            members = [1] if version == "1.2" else range(1, 8)
            for member in members:
                for hour in range(0, 24, cadence):
                    tasks.append({"issue_date": issue.isoformat(), "target_date": target,
                                  "target_hour": hour, "member": member, "forecast_version": version,
                                  "preferred_cycle": specification["cycle_hour_utc"],
                                  "approved_exception": specification})
    prior_bytes = previous.get("cumulative_network_bytes_reserved", previous["network_bytes_reserved"]) if previous else 0
    if prior_bytes >= max_network_bytes:
        raise ValueError("Previous recovery exhausted the cumulative byte budget")
    budget, index_lock, indexes = NetworkBudget(max_network_bytes - prior_bytes), threading.Lock(), {}
    output.mkdir(parents=True, exist_ok=False)
    (output / "tasks.json").write_text(json.dumps(tasks, indent=2) + "\n")

    def worker(task):
        issue = date.fromisoformat(task["issue_date"])
        attempts = list(task.get("attempts", []))
        known_absent = {attempt["url"] for attempt in attempts if attempt["status"] == "unavailable"}
        cycles = [task["preferred_cycle"]] if "approved_exception" in task else ([task["preferred_cycle"], 0, 6, 18] if task["preferred_cycle"] != 0 else [0])
        for cycle in cycles:
            lead = (date.fromisoformat(task["target_date"]) - issue).days * 24 + task["target_hour"] - cycle
            key = point_key(issue, cycle, task["member"], lead)
            url = BASE_URL + key
            if url in known_absent:
                continue
            try:
                with index_lock:
                    index = indexes.get(task["forecast_version"])
                value, index, receipt = read_point(url, budget, index)
                with index_lock:
                    indexes[task["forecast_version"]] = index
                return {**task, "status": "recovered", "key": key, "value_cms": value,
                        "source_url": url, "source_cycle": cycle,
                        "fallback_cycle": cycle != task["preferred_cycle"],
                        "attempts": attempts, "receipt": receipt}
            except RemoteUnavailable as exc:
                attempts.append({"url": url, "status": "unavailable", "reason": str(exc)})
            except Exception as exc:
                attempts.append({"url": url, "status": "error", "reason": f"{type(exc).__name__}: {exc}"})
                break
        return {**task, "status": "unresolved", "attempts": attempts}

    results = list(inherited)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(worker, tasks):
            results.append(result)
            with (output / "attempts.jsonl").open("a") as handle:
                handle.write(json.dumps(result, sort_keys=True) + "\n")
            print(json.dumps({"finished": len(results), "tasks": len(tasks) + len(inherited),
                              "status": result["status"], "network_bytes": budget.used}), flush=True)
    recovered = [row for row in results if row["status"] == "recovered"]
    fields = ["key", "value_cms", "source_url", "source_cycle", "fallback_cycle", "issue_date",
              "target_date", "target_hour", "member", "forecast_version"]
    csv_path = output / "supplement_points.csv"
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(recovered)
    manifest = {"schema_version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
                "source_archive": {"path": str(archive.resolve()), "sha256": expected_sha},
                "history_csv": {"path": str(history_csv.resolve()), "sha256": sha256(history_csv)},
                "source_module": {"path": str(Path(__file__).resolve()), "sha256": sha256(Path(__file__).resolve())},
                "budget_bytes": max_network_bytes, "network_bytes_reserved": budget.used,
                "workers": workers, "task_count": len(results), "new_tasks": len(tasks),
                "mode": "approved_explicit_issue_exceptions" if exceptions else "exact_previous_day_recovery",
                "approved_exceptions": exceptions,
                "issue_exception_ledger": exception_source,
                "previous_recovery": {"path": str(previous_manifest.resolve()), "sha256": sha256(previous_manifest)} if previous_manifest else None,
                "cumulative_network_bytes_reserved": budget.used + prior_bytes,
                "recovered_count": len(recovered),
                "unresolved_count": len(results) - len(recovered),
                "supplement": {"path": str(csv_path.resolve()), "sha256": sha256(csv_path)},
                "results": results}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--history-csv", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--previous-manifest", type=Path)
    parser.add_argument("--approved-exceptions-json", type=Path)
    args = parser.parse_args()
    manifest = recover(args.archive, args.archive_sha256, args.history_csv, args.output, workers=args.workers,
                       previous_manifest=args.previous_manifest,
                       exception_ledger_path=args.approved_exceptions_json)
    print(json.dumps({key: manifest[key] for key in
                      ("task_count", "recovered_count", "unresolved_count", "network_bytes_reserved")}, sort_keys=True))


if __name__ == "__main__":
    main()
