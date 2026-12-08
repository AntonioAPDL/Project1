#!/usr/bin/env python3
"""Finite public-archive evidence capture; never adopts inputs or fits a model.

Raw responses, including HTTP errors and redirect bodies, are retained outside git.
The NCAR request deliberately retains only a header prefix: its server can ignore
Range. A small surviving FORA file is not a complete PPT/Noah historical series.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import urljoin, urlparse
import xml.etree.ElementTree as ET
import zlib


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def read_spec(path):
    spec = json.loads(Path(path).read_bytes())
    if (spec.get("schema_version") != 1 or type(spec.get("schema_version")) is not int
            or spec.get("kind") != "bounded_original_nldas_archive_recovery"
            or type(spec.get("total_body_bytes_cap")) is not int
            or not 0 < spec["total_body_bytes_cap"] <= 5_000_000
            or type(spec.get("workers")) is not int or spec["workers"] != 1
            or type(spec.get("retries")) is not int or spec["retries"] != 0
            or spec.get("source_recipe_adopted") is not False
            or spec.get("full_history_recovered") is not False):
        raise ValueError("Unsafe recovery scope")
    hosts = set(spec["allowed_hosts"])
    if not hosts or any(not isinstance(x, str) or "/" in x for x in hosts):
        raise ValueError("Invalid allowed hosts")
    seen = set()
    for task in spec["tasks"]:
        key = task["id"]
        parsed = urlparse(task["url"])
        if (not re.fullmatch(r"[a-z0-9_]+", key) or key in seen
                or parsed.scheme != "https" or parsed.hostname not in hosts
                or parsed.username or parsed.password
                or type(task["max_body_bytes"]) is not int
                or not 0 < task["max_body_bytes"] <= spec["total_body_bytes_cap"]
                or task.get("method", "GET") not in ("GET", "PROPFIND")
                or task.get("kind") not in ("metadata", "cdf_header", "grib")):
            raise ValueError("Unsafe task")
        seen.add(key)
    return spec


def nasa_xml(raw):
    root = ET.fromstring(raw)
    values = {}
    for el in root.iter():
        key = el.tag.rsplit("}", 1)[-1].lower()
        if el.text and el.text.strip():
            values.setdefault(key, []).append(el.text.strip())
    def one(*keys):
        found = {v for key in keys for v in values.get(key, [])}
        if len(found) != 1:
            raise ValueError("Missing or ambiguous NASA XML field: " + "/".join(keys))
        return found.pop()
    psa = {}
    for el in root.iter():
        child = {c.tag.rsplit("}", 1)[-1]: (c.text or "").strip() for c in el}
        if child.get("PSAName", "").startswith("APCPsfc_sfc_"):
            psa[child["PSAName"]] = child.get("PSAValue")
    checksum_type = one("checksumtype", "checksumalgorithm").upper().replace("-", "")
    if checksum_type != "CRC32":
        raise ValueError("NASA XML checksum is not CRC32")
    return {"file_name": one("distributedfilename", "filename", "granuleid"),
            "file_size": int(one("filesize", "sizebytesdatagranule")),
            "crc32": int(one("checksum", "checksumvalue")),
            "insert_time": values.get("inserttime", values.get("insertdatetime", values.get("insertdate", []))),
            "last_update": values.get("lastupdate", []),
            "precipitation_psa": psa,
            "checksum_type": checksum_type}


def posix_cksum(raw):
    """POSIX cksum CRC used by the retained NASA S4PA XML (not zlib CRC32)."""
    table = []
    for byte in range(256):
        crc = byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04c11db7 if crc & 0x80000000 else 0)) & 0xffffffff
        table.append(crc)
    crc = 0
    for byte in raw:
        crc = ((crc << 8) & 0xffffffff) ^ table[((crc >> 24) ^ byte) & 255]
    length = len(raw)
    while length:
        crc = ((crc << 8) & 0xffffffff) ^ table[((crc >> 24) ^ length) & 255]
        length >>= 8
    return (~crc) & 0xffffffff


def verify_grib_bytes(raw, xml_raw, task):
    meta = nasa_xml(xml_raw)
    if not raw.startswith(b"GRIB") or not raw.endswith(b"7777"):
        raise ValueError("Not complete native GRIB")
    crc = posix_cksum(raw)
    if (len(raw) != meta["file_size"] or crc != meta["crc32"]
            or meta["file_name"] != task["file_name"]
            or len(raw) != task["expected_bytes"]):
        raise ValueError("NASA XML name, size or CRC32 differs")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if task.get("expected_git_blob_sha1") and blob != task["expected_git_blob_sha1"]:
        raise ValueError("Git blob identity differs")
    return {**identity(raw), "crc32_posix_cksum": crc,
            "crc32_zlib_diagnostic_only": zlib.crc32(raw) & 0xffffffff, "git_blob_sha1": blob,
            "nasa_xml": meta, "native_checksum_matches_xml": True}


def decode_grib(raw, task):
    import eccodes as ec
    rows = []
    offset = 0
    while offset < len(raw):
        if raw[offset:offset+4] != b"GRIB" or raw[offset+7:offset+8] != b"\x01":
            raise ValueError("Invalid GRIB-1 framing")
        length = int.from_bytes(raw[offset+4:offset+7], "big")
        if length < 12 or offset+length > len(raw) or raw[offset+length-4:offset+length] != b"7777":
            raise ValueError("Incomplete GRIB-1 message")
        handle = ec.codes_new_from_message(raw[offset:offset+length])
        offset += length
        try:
            row = {k: ec.codes_get(handle, k) for k in
                   ("edition", "dataDate", "dataTime", "gridType", "Ni", "Nj",
                    "indicatorOfParameter", "shortName", "units", "stepRange",
                    "startStep", "endStep", "stepType", "stepUnits", "validityDate", "validityTime")}
            if (row["edition"] != 1 or row["validityDate"] != task["data_date"]
                    or row["validityTime"] != task["data_time"]
                    or row["gridType"] != "regular_ll" or (row["Ni"], row["Nj"]) != (464, 224)):
                raise ValueError("Native GRIB edition, time or grid differs")
            if row["indicatorOfParameter"] == 61:
                near = ec.codes_grib_find_nearest(handle, 37.0625, -122.0625)[0]
                row["nearest_gauge_cell"] = dict(near)
                # Retain exact metadata first; require accumulated hourly amounts.
                psa = task.get("nasa_precipitation_psa", {})
                if (psa.get("APCPsfc_sfc_ParameterLongName") != "Precipitation hourly total [kg/m^2]"
                        or psa.get("APCPsfc_sfc_forecastTimeUnit") != "1"
                        or psa.get("APCPsfc_sfc_periodTime1") != "0"
                        or psa.get("APCPsfc_sfc_periodTime2") != "1"
                        or row["stepType"] != "accum" or row["stepUnits"] != 1
                        or row["endStep"] - row["startStep"] != 1
                        # GRIB-1 encodes millidegrees: nominal half-millidegrees
                        # are rounded. Verify the selected integer cell as well.
                        or abs(near["lat"] - 37.063) > 1e-8
                        or abs((near["lon"] + 180) % 360 - 180 + 122.063) > 1e-8
                        or near["index"] != 96 * 464 + 23
                        or not 0 <= near["distance"] < 0.1
                        or not math.isfinite(near["value"]) or near["value"] < 0):
                    raise ValueError("Precipitation hourly amount, temporal support or selected cell differs")
                row["physical_units"] = "kg m-2 = mm hourly amount"
                row["units_authority"] = "checksum-paired NASA S4PA XML APCPsfc_sfc_ParameterLongName"
                row["ecCodes_local_parameter_names_may_be_unknown"] = row["units"] == "unknown"
                row["nominal_cell"] = {"latitude": 37.0625, "longitude": -122.0625,
                                       "zero_based_indices": [96, 23]}
                row["coordinate_encoding"] = "GRIB-1 millidegrees; nominal half-millidegrees rounded"
            rows.append(row)
        finally:
            ec.codes_release(handle)
    if not rows or sum(r["indicatorOfParameter"] == 61 for r in rows) != 1:
        raise ValueError("Expected one precipitation field")
    return rows


def propfind_metadata(raw):
    root = ET.fromstring(raw)
    values = {}
    for el in root.iter():
        key = el.tag.rsplit("}", 1)[-1]
        if key in ("creationdate", "getlastmodified", "version-name", "getcontentlength",
                   "sha1-checksum", "md5-checksum") and el.text:
            values[key] = el.text
    if not {"creationdate", "version-name", "getcontentlength"} <= values.keys():
        raise ValueError("Missing Subversion provenance")
    return values


def cdf_header_metadata(raw):
    if raw[:4] not in (b"CDF\x01", b"CDF\x02", b"CDF\x05"):
        raise ValueError("Not a classic NetCDF header")
    tokens = [x.decode() for x in re.findall(rb"[ -~]{5,}", raw)]
    if "noleap" not in tokens or "PRECTmms" not in tokens:
        raise ValueError("Expected documented NCAR calendar and precipitation field")
    return {"calendar": "noleap", "variable": "PRECTmms",
            "flux_units_present": "mm H2O / sec" in tokens,
            "header_only": True, "calendar_relabelled": False,
            "leap_days_recovered": False, "native_original_grib": False,
            "tokens": tokens[:55]}


def capture(spec_path, output_root, *, session_factory=None):
    raw_spec = Path(spec_path).read_bytes()
    spec = read_spec(spec_path)
    output = Path(output_root).resolve()
    if not any(x.endswith("_runtime") for x in output.parts):
        raise ValueError("Raw capture must use external runtime")
    output.mkdir(parents=True, exist_ok=False)
    (output/"raw").mkdir()
    (output/"specification.json").write_bytes(raw_spec)
    source = Path(__file__).read_bytes()
    (output/Path(__file__).name).write_bytes(source)
    freeze = {"created_utc": now(), "specification": identity(raw_spec),
              "collector": identity(source), "tasks": spec["tasks"]}
    write_json(output/"before_run.json", freeze)
    receipt = {"schema_version": 1, "kind": spec["kind"], "started_utc": now(),
               "source_body_bytes_read": 0, "source_body_bytes_cap": spec["total_body_bytes_cap"],
               "source_body_bytes_charged": 0,
               "requests": [], "records": [], "complete": False,
               "source_recipe_adopted": False, "full_history_recovered": False,
               "hydrological_fits_started": 0, "workers": 1, "retries": 0,
               "body_accounting": "Every consumed response body, including errors and redirects; transport excluded"}
    write_json(output/"receipt.json", receipt)
    import requests
    session = session_factory() if session_factory else requests.Session()
    session.trust_env = False
    session.headers.update({"User-Agent": "NLDAS-original-edition-bounded-audit/1.0"})
    try:
        for task in spec["tasks"]:
            record = {"id": task["id"], "url": task["url"], "kind": task["kind"]}
            receipt["records"].append(record)
            url = task["url"]
            try:
                for redirect in range(4):
                    remaining = spec["total_body_bytes_cap"] - receipt["source_body_bytes_charged"]
                    if remaining <= 0:
                        raise ValueError("Source-body budget exhausted")
                    headers = {}
                    if task["kind"] == "cdf_header":
                        headers["Range"] = "bytes=0-" + str(task["max_body_bytes"] - 1)
                    if task.get("method") == "PROPFIND":
                        headers["Depth"] = "0"
                    request = {"task_id": task["id"], "url": url, "method": task.get("method", "GET"),
                               "started_utc": now(), "body_bytes": 0, "body_bytes_charged": 0}
                    receipt["requests"].append(request)
                    body = bytearray()
                    try:
                        response = session.request(task.get("method", "GET"), url, headers=headers,
                            data=('<?xml version="1.0"?><propfind xmlns="DAV:"><allprop/></propfind>'
                                  if task.get("method") == "PROPFIND" else None),
                            timeout=(10, 25), stream=True, allow_redirects=False)
                        try:
                            request["status"] = response.status_code
                            request["response_headers"] = {k.lower(): v for k, v in response.headers.items()
                                if k.lower() in ("content-length", "content-type", "content-range", "etag",
                                                 "last-modified", "location")}
                            limit = min(task["max_body_bytes"], remaining)
                            # read(size) bounds consumed decoded bytes even when Range is ignored.
                            while len(body) < limit:
                                try:
                                    chunk = response.raw.read(min(65536, limit - len(body)), decode_content=True)
                                except BaseException:
                                    reserved = limit - len(body)
                                    request["unobserved_possible_bytes_reserved"] = reserved
                                    request["body_bytes_charged"] += reserved
                                    receipt["source_body_bytes_charged"] += reserved
                                    raise
                                if not chunk:
                                    break
                                body.extend(chunk)
                                request["body_bytes"] += len(chunk)
                                request["body_bytes_charged"] += len(chunk)
                                receipt["source_body_bytes_read"] += len(chunk)
                                receipt["source_body_bytes_charged"] += len(chunk)
                            request["body_limit_reached"] = len(body) == limit
                        finally:
                            response.close()
                    finally:
                        suffix = f"{task['id']}_{redirect}.body"
                        (output/"raw"/suffix).write_bytes(body)
                        request.update({"raw_path": "raw/"+suffix, **identity(body), "finished_utc": now()})
                        write_json(output/"receipt.json", receipt)
                    if request["status"] in (301, 302, 303, 307, 308):
                        url = urljoin(url, request["response_headers"].get("location", ""))
                        parsed = urlparse(url)
                        if parsed.scheme != "https" or parsed.hostname not in spec["allowed_hosts"]:
                            raise ValueError("Redirect outside public allowed hosts")
                        continue
                    record.update({"status": request["status"], "raw_path": request["raw_path"],
                                   **identity(body), "outcome": "captured"})
                    break
                else:
                    raise ValueError("Redirect limit exceeded")
            except Exception as error:
                record.update({"outcome": "error", "error_type": type(error).__name__,
                               "error": str(error)[:400]})
            write_json(output/"receipt.json", receipt)
        receipt["complete"] = True
    finally:
        session.close()
        receipt["finished_utc"] = now()
        write_json(output/"receipt.json", receipt)
    return receipt


def report(output_root, *, decoder=decode_grib):
    output = Path(output_root)
    spec = read_spec(output/"specification.json")
    receipt = json.loads((output/"receipt.json").read_bytes())
    freeze = json.loads((output/"before_run.json").read_bytes())
    if (identity((output/"specification.json").read_bytes()) != freeze["specification"]
            or identity((output/Path(__file__).name).read_bytes()) != freeze["collector"]
            or spec["tasks"] != freeze["tasks"]):
        raise ValueError("Frozen specification or capture source changed")
    if receipt.get("source_body_bytes_charged", receipt["source_body_bytes_read"]) > spec["total_body_bytes_cap"]:
        raise ValueError("Recorded capture exceeded byte budget")
    observed = 0
    charged = 0
    for request in receipt["requests"]:
        raw = (output/request["raw_path"]).read_bytes()
        if identity(raw) != {k: request[k] for k in ("bytes", "sha256")}:
            raise ValueError("Retained source response changed")
        observed += len(raw)
        charged += request.get("body_bytes_charged", len(raw))
    if (observed != receipt["source_body_bytes_read"] or
            charged != receipt.get("source_body_bytes_charged", observed)):
        raise ValueError("Source accounting differs")
    rows = []
    tasks = {x["id"]: x for x in spec["tasks"]}
    records = {x["id"]: x for x in receipt["records"]}
    historical_commit_proven = False
    try:
        commit_record = records["boise_commit"]
        commit = json.loads((output/commit_record["raw_path"]).read_bytes())
        date = commit["commit"]["committer"]["date"]
        historical_commit_proven = (commit_record.get("status") == 200
            and commit.get("sha") == spec["boise_commit"]
            and datetime.fromisoformat(date.replace("Z", "+00:00")) <
                datetime.fromisoformat(spec["earliest_study_cutoff_utc"].replace("Z", "+00:00")))
    except (KeyError, TypeError, ValueError):
        pass
    for key, task in tasks.items():
        rec = records.get(key, {})
        row = {"id": key, "source": task["source"], "quantity": task["quantity"],
               "classification": "unqualified", "full_history_recovered": False}
        rows.append(row)
        try:
            if rec.get("status") not in (200, 206, 207):
                row["classification"] = "captured_response_unavailable" if rec.get("status") else "request_failed"
                raise ValueError("No successful public response")
            raw = (output/rec["raw_path"]).read_bytes()
            if task["kind"] == "grib":
                meta_rec = records[task["xml_task_id"]]
                xml_raw = (output/meta_rec["raw_path"]).read_bytes()
                verified = verify_grib_bytes(raw, xml_raw, task)
                fields = decoder(raw, {**task, "nasa_precipitation_psa": verified["nasa_xml"]["precipitation_psa"]})
                row.update({"classification": ("recovered_native_fora_sample" if historical_commit_proven else
                            "native_fora_sample_checksum_verified_commit_unqualified"), "checks": verified,
                            "native_fields": fields, "soil_sample_recovered": False,
                            "sample_only": True, "time": [task["data_date"], task["data_time"]]})
            elif task["kind"] == "cdf_header":
                row.update({"classification": "historical_reformatted_precipitation_copy_header_only",
                            "checks": cdf_header_metadata(raw)})
            elif task.get("method") == "PROPFIND":
                row.update({"classification": "institutional_revision_metadata", "checks": propfind_metadata(raw)})
            elif key == "boise_commit":
                data = json.loads(raw)
                if data.get("sha") != spec["boise_commit"]:
                    raise ValueError("Historical commit identity differs")
                date = data["commit"]["committer"]["date"]
                if date >= spec["earliest_study_cutoff_utc"]:
                    raise ValueError("Commit does not precede study")
                row.update({"classification": "historical_repository_commit_metadata", "commit_date": date})
            elif key == "usgs_catalogue":
                data = json.loads(raw)
                row.update({"classification": "catalogue_only_not_native_inputs", "title": data.get("title"),
                            "files": [{k: f.get(k) for k in ("name", "size", "url")} for f in data.get("files", [])],
                            "calendar_and_aggregation_not_qualified": True})
            else:
                row["classification"] = "public_metadata_only"
        except Exception as error:
            row["qualification_error"] = str(error)[:400]
    native = [x for x in rows if x["classification"] == "recovered_native_fora_sample"]
    summary = {"schema_version": 1, "kind": spec["kind"], "created_utc": now(),
               "source_body_bytes_read": observed, "source_body_bytes_charged": charged,
               "source_body_bytes_cap": spec["total_body_bytes_cap"],
               "bounded_archive_audit_complete": receipt["complete"], "native_fora_samples_recovered": len(native),
               "historical_repository_commit_proven": historical_commit_proven,
               "native_noah_samples_recovered": 0, "full_history_pair_recovered": False,
               "source_recipe_adopted": False, "hydrological_fits_started": 0, "sources": rows,
               "next_decision": "Original full-history pair remains missing; no automatic substitution"}
    analysis_source = Path(__file__).read_bytes()
    analysis_name = "analysis_collector_" + identity(analysis_source)["sha256"][:12] + ".py"
    (output/analysis_name).write_bytes(analysis_source)
    summary["analysis_source"] = {"path": analysis_name, **identity(analysis_source)}
    write_json(output/"report.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "capture", "report"))
    parser.add_argument("--spec", default="config/nldas_recovery_archives_20261207.json")
    parser.add_argument("--output-root")
    args = parser.parse_args()
    if args.action == "plan":
        result = read_spec(args.spec)
    else:
        if not args.output_root:
            parser.error("--output-root is required")
        result = capture(args.spec, args.output_root) if args.action == "capture" else report(args.output_root)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
