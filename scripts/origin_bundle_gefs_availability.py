#!/usr/bin/env python3
"""Inventory GEFS six-hour objects and indexes without retrieving GRIB bodies."""
import argparse
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import origin_bundle_gefs as gefs

NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}


def inventory(origin, budget):
    prefix = f"gefs.{origin.replace('-', '')}/00/atmos/pgrb2ap5/"
    token = None
    objects = {}
    pages = []
    for page in range(20):
        params = {"list-type": "2", "prefix": prefix, "max-keys": "1000"}
        if token:
            params["continuation-token"] = token
        budget.assert_available()
        with gefs.session().get(gefs.HTTP_ROOT, params=params, timeout=(10, 35), stream=True) as response:
            response.raise_for_status()
            chunks = []
            size = 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                budget.record(len(chunk))
                if size > 2 * 1024 * 1024:
                    raise ValueError("Unexpectedly large object listing page")
                chunks.append(chunk)
            raw = b"".join(chunks)
        root = ET.fromstring(raw)
        pages.append({"sha256": gefs.sha256_bytes(raw), "response_bytes": size,
                      "url": response.url, "page": page + 1})
        for item in root.findall("s:Contents", NS):
            key = item.findtext("s:Key", namespaces=NS)
            objects[key] = {"bytes": int(item.findtext("s:Size", namespaces=NS)),
                            "etag": item.findtext("s:ETag", namespaces=NS),
                            "last_modified": item.findtext("s:LastModified", namespaces=NS)}
        if root.findtext("s:IsTruncated", namespaces=NS) == "false":
            break
        token = root.findtext("s:NextContinuationToken", namespaces=NS)
        if not token:
            raise ValueError("Truncated listing lacks continuation token")
    else:
        raise ValueError("GEFS prefix exceeds bounded 20-page listing")
    missing = []
    required = {}
    for member in range(31):
        for lead in range(0, 697, 6):
            key = gefs.object_url(origin, member, lead).removeprefix(gefs.HTTP_ROOT + "/")
            for suffix in ["", ".idx"]:
                if key + suffix not in objects:
                    missing.append(key + suffix)
                else:
                    required[key + suffix] = objects[key + suffix]
    return {"origin": origin, "all_sixhour_objects_and_indices_present": not missing,
            "missing": missing, "required_present": len(required), "required_expected": 31 * 117 * 2,
            "prefix": prefix, "pages": pages, "required_objects": required,
            "listed_objects": len(objects)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origins-file", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    origins = gefs.read_origins(args.origins_file)
    budget = gefs.TransferBudget(100_000_000, args.output_root / "metadata_transfer_bytes.ledger")
    output = []
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=min(8, args.workers)) as pool:
        futures = {pool.submit(inventory, origin, budget): origin for origin in origins}
        for future in as_completed(futures):
            result = future.result()
            gefs.atomic_json(args.output_root / f"origin={result['origin']}.json", result)
            output.append({key: result[key] for key in ["origin", "all_sixhour_objects_and_indices_present", "missing", "required_present", "required_expected", "listed_objects"]})
            print(json.dumps(output[-1]), flush=True)
    budget.sync()
    summary = {"origins": sorted(output, key=lambda row: row["origin"]),
               "all_complete": all(row["all_sixhour_objects_and_indices_present"] for row in output),
               "metadata_payload_bytes": budget.bytes, "elapsed_seconds": time.monotonic() - started}
    gefs.atomic_json(args.output_root / "summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
