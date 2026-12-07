#!/usr/bin/env python3
"""Explicitly migrate qualified six-hour points without editing the old campaign.

The old source configuration and successful payloads are checked. All preceding
payload charges, including unused three-hour retrievals, are carried forward
once into the new cumulative budget. Failed records stay in the old ledger.
"""
import argparse
import fcntl
import hashlib
import json
import math
import shutil
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import origin_bundle_gefs as gefs

OLD_SHA = "c83c2eab660d249a943adc52464491e7a1f0530135b07c3005cd9bd5796b4fa4"


def validate_payload(origin, member, lead, encoded):
    payload = json.loads(encoded)
    rows = payload["rows"]
    expected = {"SOILW"} if lead == 0 else {"SOILW", "APCP"}
    if len(rows) != len(expected) or {row["short_name"] for row in rows} != expected:
        raise ValueError("Source payload has wrong variable membership")
    for row in rows:
        if (row["origin"], int(row["member"]), int(row["lead_hours"]), int(row["cycle_hour_utc"])) != (origin, member, lead, 0):
            raise ValueError("Source task identity disagrees with point payload")
        if row["object_url"] != gefs.object_url(origin, member, lead):
            raise ValueError("Source task URL disagrees with declared origin/member/lead")
        if (int(row["grib_data_date"]), int(row["grib_data_time"]), int(row["grib_perturbation_number"])) != (int(origin.replace("-", "")), 0, member):
            raise ValueError("Source decoded GRIB identity mismatch")
        if row["selected_cell_lat"] != gefs.CELL["lat"] or row["selected_cell_lon_0_360"] != gefs.CELL["lon"]:
            raise ValueError("Source selected cell differs")
        value = float(row["value"])
        if not math.isfinite(value) or value < 0:
            raise ValueError("Invalid source physical value")
        variable = row["short_name"]
        if variable == "SOILW":
            if value > 1 or row["step_type"] != "instant" or row["units"] not in {"Proportion", "m**3 m**-3", "m3/m3"}:
                raise ValueError("Invalid soil source units/statistic/value")
        else:
            if (int(row["start_step_hours"]), int(row["end_step_hours"])) != (lead - 6, lead) or row["step_type"] != "accum":
                raise ValueError("Invalid precipitation source interval")
            if row["units"] not in {"kg m**-2", "kg m-2", "mm"}:
                raise ValueError("Invalid precipitation source units")
        for field in ["message_sha256", "index_sha256"]:
            if len(row[field]) != 64 or any(char not in "0123456789abcdef" for char in row[field]):
                raise ValueError("Invalid source message/index hash")
    return len(rows)


def migrate(args):
    source = args.source_root.resolve()
    output = args.output_root.resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("Source and destination campaigns must be distinct siblings")
    if (not any(part.startswith("origin_input_bundles_") for part in output.parts)
            or not any(parent.name.endswith("_runtime") for parent in output.parents)):
        raise ValueError("Destination must be inside an origin_input_bundles_* runtime campaign")
    if output.exists():
        raise ValueError("Migration destination must not exist")
    origins = gefs.read_origins(args.origins_file)
    lock = (source / "campaign.lock").open("rb")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError("Source campaign is still running; stop it before migration")
    old_configuration = json.loads((source / "campaign_configuration.json").read_text())
    required = {"algorithm_sha256": OLD_SHA, "origins": origins, "members": 31, "cycle_hour": 0,
                "max_lead": 696, "variables": ["APCP_6h", "SOILW_0_0.1m_native"],
                "contract": "gefs_point_daily_v1_calendar_start_utc"}
    if any(old_configuration.get(key) != value for key, value in required.items()):
        raise ValueError("Old source configuration is not the qualified v02 campaign")
    maximum = int(args.max_transfer_gb * 10 ** 9)
    if old_configuration["maximum_transfer_bytes_cumulative"] != maximum:
        raise ValueError("Migration must preserve the old cumulative payload cap")
    if shutil.disk_usage(output.parent).free < 20 * 10 ** 9:
        raise RuntimeError("Insufficient free disk reserve")
    source_files = [source / name for name in ["native.sqlite", "native.sqlite-wal", "transfer_bytes.ledger", "campaign_configuration.json"] if (source / name).exists()]
    source_hashes = {str(path): gefs.sha256_file(path) for path in source_files}
    output.mkdir()
    snapshot = output / "migration_source_snapshot"
    snapshot.mkdir()
    # Copy the frozen SQLite+WAL before opening; the original SQLite is untouched.
    for path in source_files:
        shutil.copy2(path, snapshot / path.name)
    old = sqlite3.connect(snapshot / "native.sqlite")
    old_config = json.loads(old.execute("SELECT value FROM metadata WHERE key='configuration'").fetchone()[0])
    if any(old_config.get(key) != value for key, value in required.items()):
        raise ValueError("SQLite source configuration differs from its external receipt")
    config = gefs.retrieval_config(origins, maximum)
    if old_config["decoder_versions"] != config["decoder_versions"]:
        raise ValueError("Decoder environment changed; source payload migration requires review")
    conn = gefs.open_ledger(output / "native.sqlite", config)
    selected = []
    skipped = []
    native_rows = 0
    statuses = dict(old.execute("SELECT status,COUNT(*) FROM tasks GROUP BY status"))
    for origin, member, lead, encoded, updated in old.execute("SELECT origin,member,lead,payload,updated_utc FROM tasks WHERE status='ok' ORDER BY origin,member,lead"):
        if origin not in origins or member not in range(31) or lead not in gefs.legacy_native_leads(696):
            raise ValueError("Unexpected source task identity")
        identity = {"origin": origin, "member": member, "lead": lead,
                    "source_payload_sha256": gefs.sha256_bytes(encoded.encode())}
        if lead % 6:
            skipped.append(identity)
            continue
        native_rows += validate_payload(origin, member, lead, encoded)
        conn.execute("INSERT INTO tasks VALUES (?,?,?,'ok',?,'',?)", (origin, member, lead, encoded, updated))
        selected.append(identity)
    conn.commit()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()
    old.close()
    shutil.copy2(source / "transfer_bytes.ledger", output / "transfer_bytes.ledger")
    transferred = sum(int(line) for line in (output / "transfer_bytes.ledger").read_text().splitlines())
    receipt = {"migration_utc": gefs.utc_now(), "source_root": str(source), "destination_root": str(output),
               "source_files_sha256": source_hashes, "qualified_old_algorithm_sha256": OLD_SHA,
               "new_algorithm_sha256": config["algorithm_sha256"], "source_status_counts": statuses,
               "migration_algorithm_sha256": gefs.sha256_file(Path(__file__)),
               "copied_successful_sixhour_tasks": len(selected), "copied_native_records": native_rows,
               "unused_successful_threehour_tasks_retained_only_in_source": len(skipped),
               "selected_payloads": selected, "unused_payloads": skipped,
               "payload_bytes_carried_forward_once": transferred,
               "sampling_decision": "Common six-hour soil/APCP grid at all study origins; no interpolation",
               "source_campaign_modified": False}
    gefs.atomic_json(output / "migration_receipt.json", receipt)
    for path in source_files:
        if gefs.sha256_file(path) != source_hashes[str(path)]:
            raise RuntimeError("Source changed during migration")
    lock.close()
    return {key: value for key, value in receipt.items() if key not in {"selected_payloads", "unused_payloads"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--origins-file", type=Path, required=True)
    parser.add_argument("--max-transfer-gb", type=float, required=True)
    args = parser.parse_args()
    print(json.dumps(migrate(args), indent=2))


if __name__ == "__main__":
    main()
