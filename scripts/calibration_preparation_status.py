#!/usr/bin/env python3
"""Read preparation progress, storage and immutable references; never launch fits."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from datetime import datetime, timezone

RUNTIME_PARENT = Path("/data/muscat_data/jaguir26/project1_ucsc_phd_runtime")
PROTECTED = RUNTIME_PARENT / "origin_input_bundles_20261206_r01/protected/reference_files.json"


def read_json(path):
    return json.loads(Path(path).read_text())


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def charged_bytes(path):
    """Ledger rows are charged payload bytes, not file sizes or successful-only bytes."""
    path = Path(path)
    if not path.exists():
        return 0
    values = path.read_text().splitlines()
    try:
        numbers = [int(value) for value in values]
    except ValueError as exc:
        raise ValueError(f"Non-numeric transfer ledger: {path}") from exc
    if any(value < 0 for value in numbers):
        raise ValueError(f"Negative transfer ledger entry: {path}")
    return sum(numbers)


def protected_status(index=PROTECTED):
    reference = read_json(index)
    changed = []
    missing = []
    for path, expected in reference.items():
        p = Path(path)
        if not p.is_file():
            missing.append(path)
        elif sha256(p) != expected:
            changed.append(path)
    return dict(checked=len(reference), unchanged=not changed and not missing,
                changed=changed, missing=missing, index_sha256=sha256(index))


def runtime_status(runtime, verify_protected=False):
    root = Path(runtime).expanduser().resolve(strict=True)
    rel = root.relative_to(RUNTIME_PARENT.resolve())
    if len(rel.parts) != 1 or not rel.name.startswith("calibration_preparation_"):
        raise ValueError("Expected one isolated calibration_preparation_* runtime root")
    inputs = root / "inputs"
    assembly_path = inputs / "assembly_status.json"
    catalogue_path = inputs / "catalogue.json"
    assembly = read_json(assembly_path) if assembly_path.exists() else None
    catalogue = read_json(catalogue_path) if catalogue_path.exists() else None
    progress_path = inputs / "origin_input_bundles_gefs_15day/progress.json"
    progress = read_json(progress_path) if progress_path.exists() else None
    metadata = charged_bytes(inputs / "gefs_availability/metadata_transfer_bytes.ledger")
    payload = charged_bytes(inputs / "origin_input_bundles_gefs_15day/transfer_bytes.ledger")
    usage = os.statvfs(root)
    free = usage.f_bavail * usage.f_frsize
    active = []
    for line in subprocess.check_output(
            ["ps", "-u", str(os.getuid()), "-o", "pid=,comm=,args="], text=True).splitlines():
        parts = line.split(None, 2)
        if len(parts) != 3:
            continue
        pid, command, args = parts
        if command.startswith(("python", "R")) and str(root) in args and int(pid) != os.getpid():
            active.append(dict(pid=int(pid), command=command))
    return dict(
        schema_version=1, kind="calibration_preparation_status",
        captured_utc=datetime.now(timezone.utc).isoformat(), runtime=str(root),
        data_catalogue_published=catalogue is not None,
        qualified_origin_count=catalogue.get("origin_count") if catalogue else None,
        assembly=assembly, gefs_retrieval=progress, active_preparation_processes=active,
        transferred_bytes=dict(metadata=metadata, payload=payload,
                               cumulative=metadata+payload, cap=40_000_000_000),
        disk=dict(available_bytes=free, reserve_bytes=20*1024**3,
                  reserve_satisfied=free >= 20*1024**3),
        transfer_budget_satisfied=metadata+payload <= 40_000_000_000,
        protected=protected_status() if verify_protected else "not_rechecked_in_this_snapshot",
        model_fitting_authorized=False, reference_replacement_authorized=False,
        note="A published data catalogue is not an approved fitting specification.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--verify-protected", action="store_true")
    args = parser.parse_args(argv)
    document = runtime_status(args.runtime, args.verify_protected)
    print(json.dumps(document, indent=2, sort_keys=True, allow_nan=False))
    if (not document["disk"]["reserve_satisfied"] or not document["transfer_budget_satisfied"]
            or (isinstance(document["protected"], dict)
                and not document["protected"]["unchanged"])):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
