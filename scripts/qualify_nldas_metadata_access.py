#!/usr/bin/env python3
"""Bounded authenticated metadata check of four fixed NLDAS granules.

Default: print the plan. --execute authenticates with the official client and
retrieves DMR metadata only. This is not source adoption or model fitting.
"""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import logging
import os
from pathlib import Path
import re
import stat
from urllib.parse import unquote, urljoin, urlsplit
import xml.etree.ElementTree as ET


VERSION = "0.17.0"
HOST = "opendap.earthdata.nasa.gov"
ROOT = "https://" + HOST
NAMESPACE = "http://xml.opendap.org/ns/DAP/4.0#"
SOURCES = []
for product, collection in (("FORA", "C2033151148-GES_DISC"), ("NOAH", "C2069246977-GES_DISC")):
    for day in ("19930101", "20210119"):
        basename = "NLDAS_" + product + "0125_H.A" + day + ".0000.020.nc"
        SOURCES.append({"name": "nldas_" + product.lower() + "_advertised_dmr_" + day,
            "url": ROOT + "/collections/" + collection + "/granules/NLDAS_" + product +
            "0125_H.2.0%3A" + basename + ".dmr.xml", "expected_basename": basename})
SENSITIVE = re.compile(r"authorization|bearer\s|(?:access|refresh|id)[_-]?token|"
    r"client[_-]?secret|password|set-cookie|oauth|login/urs|"
    r"x-amz-(?:credential|signature|security-token)|eyJ[A-Za-z0-9_-]{10,}", re.I)
ATTRIBUTES = {"units", "long_name", "standard_name", "calendar", "axis", "bounds",
    "coordinates", "cell_methods", "cell_measures", "_FillValue", "missing_value", "scale_factor", "add_offset",
    "valid_min", "valid_max", "valid_range", "time_coverage_start", "time_coverage_end",
    "time_coverage_duration", "time_coverage_resolution", "geospatial_vertical_units",
    "geospatial_vertical_min", "geospatial_vertical_max", "geospatial_vertical_positive"}
VARIABLE_TYPES = {"Byte", "UByte", "Int8", "UInt8", "Int16", "UInt16", "Int32",
    "UInt32", "Int64", "UInt64", "Float32", "Float64", "String", "Char"}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def clock():
    return datetime.now(timezone.utc).isoformat()


def read_spec(path, raw=None):
    spec = json.loads(Path(path).read_bytes() if raw is None else raw)
    if (spec.get("schema_version") != 1 or spec.get("kind") != "nldas_authenticated_dmr_metadata_only"
            or spec.get("earthaccess_version") != VERSION or spec.get("sources") != SOURCES):
        raise ValueError("Fixed metadata specification differs")
    for key, value in (("max_body_bytes", 524288), ("total_body_bytes_cap", 4194304),
                       ("timeout_seconds", 15), ("workers", 1), ("retries", 0)):
        if type(spec.get(key)) is not int or spec[key] != value:
            raise ValueError("Fixed metadata bounds differ")
    if spec.get("source_body_budget_excludes_official_authentication_transport") is not True:
        raise ValueError("Authentication transport must be distinguished")
    return spec


def credential_preflight(home=None, environ=None):
    env = os.environ if environ is None else environ
    if "NETRC" in env:
        raise ValueError("Alternate credential path is unsupported")
    path = (Path.home() if home is None else Path(home)) / ".netrc"
    info = path.lstat()  # Never parse or display credential contents here.
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600:
        raise ValueError("Credential metadata does not qualify")
    if metadata.version("earthaccess") != VERSION:
        raise ValueError("Pinned client is required")


def open_authenticated_session():
    # Both service errors and official-client logs can contain private details.
    old_logging = logging.root.manager.disable
    try:
        logging.disable(logging.CRITICAL)
        with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
            from earthaccess import Auth
            auth = Auth()
            auth.login(strategy="netrc", persist=False)
            if not auth.authenticated:
                raise RuntimeError("Authentication failed")
            session = auth.get_session()
    finally:
        logging.disable(old_logging)
    session.trust_env = False
    session.hooks.clear()  # In particular, remove BasicAuthResponseHook.
    session.cookies.clear()
    return session


def safe_text(value, maximum=512):
    if value is None:
        return None
    value = str(value)
    if len(value) > maximum or any(ord(char) < 32 for char in value) or SENSITIVE.search(value):
        return "[redacted]"
    return value


def redirect_summary(source_url, location):
    parsed = urlsplit(urljoin(source_url, location))
    host = parsed.hostname or ""
    path = unquote(parsed.path)
    return {"host": safe_text(host, 253), "path": safe_text(path, 512)}


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def safe_attributes(nodes):
    attrs = {}
    for node in nodes:
        if local_name(node.tag) == "Attribute" and node.get("name") in ATTRIBUTES:
            values = [safe_text(item.text or "") for item in node if local_name(item.tag) == "Value"]
            if len(values) > 16:
                raise ValueError("Oversized metadata attribute")
            attrs[node.get("name")] = values
    return attrs


def parse_dmr(body, expected_basename):
    text = body.decode("utf-8")
    if SENSITIVE.search(text) or "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("Sensitive or unsupported metadata")
    root = ET.fromstring(body)
    if root.tag != "{" + NAMESPACE + "}Dataset":
        raise ValueError("Response is not DMR Dataset metadata")
    basename = root.get("name", "").rsplit("/", 1)[-1].split(":")[-1]
    if basename != expected_basename:
        raise ValueError("Dataset identity differs")
    variables, dimensions = [], []
    parents = {child: parent for parent in root.iter() for child in parent}
    for node in root.iter():
        tag = local_name(node.tag)
        if tag == "Value" and local_name(parents[node].tag) != "Attribute":
            raise ValueError("Inline data values are unsupported")
        if tag == "Dimension":
            size = node.get("size", "")
            if not size.isdigit():
                raise ValueError("Dimension lacks an integer size")
            dimensions.append({"name": safe_text(node.get("name")), "size": int(size)})
        if tag in VARIABLE_TYPES:
            variables.append({"name": safe_text(node.get("name")), "type": tag,
                "dimensions": [{"name": safe_text(child.get("name")), "size": safe_text(child.get("size"))}
                               for child in node if local_name(child.tag) == "Dim"],
                "attributes": safe_attributes(node)})
    if not variables:
        raise ValueError("DMR contains no variable metadata")
    global_nodes = [item for child in root if local_name(child.tag) == "Attribute" for item in child.iter()]
    return {"dataset_basename": basename, "dimensions": dimensions, "variables": variables,
            "global_attributes": safe_attributes(global_nodes),
            "numerical_arrays_retrieved": False}


def write_json(path, value):
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def capture(spec_path, output_root, *, session_factory=open_authenticated_session):
    spec_raw = Path(spec_path).read_bytes()
    spec = read_spec(spec_path, spec_raw)
    credential_preflight()
    output = Path(output_root).resolve()
    if not any(part.endswith("_runtime") for part in output.parent.parts):
        raise ValueError("Use a fresh project runtime directory")
    output.mkdir(parents=True, exist_ok=False)
    source_raw = Path(__file__).read_bytes()
    (output / "specification.json").write_bytes(spec_raw)
    (output / "capture_source.py").write_bytes(source_raw)
    receipt = {"schema_version": 1, "kind": "nldas_authenticated_dmr_metadata_probe",
        "started_at_utc": clock(), "specification": identity(spec_raw), "source": identity(source_raw),
        "earthaccess_version": VERSION, "source_body_bytes_read": 0, "source_body_bytes_charged": 0,
        "source_body_cap_bytes": spec["total_body_bytes_cap"], "workers": 1, "retries": 0,
        "authentication_transport_excluded_from_source_body_budget": True,
        "credential_metadata_checked_without_reading_contents": True,
        "authentication": {"outcome": "pending"}, "sources": [], "complete": False,
        "source_recipe_selected": False, "historical_publication_proven": False,
        "numerical_arrays_retrieved": False, "model_fits_started": 0}
    receipt_path = output / "receipt.json"
    write_json(receipt_path, receipt)
    try:
        session = session_factory()
    except Exception as error:
        receipt["authentication"] = {"outcome": "failed", "error_type": type(error).__name__}
        receipt["finished_at_utc"] = clock()
        write_json(receipt_path, receipt)
        return receipt
    receipt["authentication"] = {"outcome": "completed"}
    stopped = False
    try:
        for source in spec["sources"]:
            record = {"name": source["name"], "requested_url": source["url"],
                      "source_body_bytes_read": 0, "source_body_bytes_charged": 0}
            if stopped:
                record["outcome"] = "not_requested_after_blocking_response"
                receipt["sources"].append(record)
                continue
            response = None
            try:
                # Session.send(stream=True, allow_redirects=False) still reads
                # redirect bodies for response.next. Bypass it and all hooks.
                import requests
                request = requests.Request("GET", source["url"], headers={
                    "Accept": "application/xml,text/xml", "Accept-Encoding": "identity"})
                prepared = session.prepare_request(request)
                if prepared.url != source["url"]:
                    raise ValueError("Prepared source URL differs")
                adapter = session.get_adapter(source["url"])
                if adapter.max_retries.total != 0:
                    raise ValueError("Automatic transport retries are unsupported")
                response = adapter.send(prepared, stream=True, timeout=15, verify=True, proxies={})
                record["status"] = response.status_code
                record["response_headers"] = {key: safe_text(response.headers.get(key)) for key in
                    ("Content-Type", "Content-Length", "Date", "ETag", "Last-Modified")}
                if 300 <= response.status_code < 400:
                    record.update(outcome="blocking_redirect", redirect=redirect_summary(
                        source["url"], response.headers.get("Location", "")))
                    stopped = True
                elif response.status_code != 200:
                    record["outcome"] = "blocking_status"
                    stopped = True
                else:
                    if response.headers.get("Content-Encoding", "identity").lower() not in ("", "identity"):
                        raise ValueError("Nonidentity encoding is unsupported")
                    limit = min(spec["max_body_bytes"],
                                spec["total_body_bytes_cap"] - receipt["source_body_bytes_charged"])
                    if limit <= 0:
                        raise ValueError("Source body budget exhausted")
                    try:
                        body = response.raw.read(limit, decode_content=False)
                    except Exception as error:
                        partial = getattr(error, "partial", None)
                        known = len(partial) if isinstance(partial, bytes) else 0
                        record.update(source_body_bytes_read=known, source_body_bytes_charged=limit,
                                      read_accounting="conservative_full_allowance")
                        raise
                    record.update(source_body_bytes_read=len(body), source_body_bytes_charged=len(body),
                                  body_identity=identity(body))
                    if len(body) >= limit:
                        raise ValueError("Source body reached its completeness limit")
                    declared = response.headers.get("Content-Length")
                    if declared is not None and int(declared) != len(body):
                        raise ValueError("Source body length mismatch")
                    if "xml" not in response.headers.get("Content-Type", "").lower():
                        raise ValueError("Non-XML metadata response")
                    parsed = parse_dmr(body, source["expected_basename"])
                    path = output / (source["name"] + ".dmr.xml")
                    path.write_bytes(body)
                    record.update(outcome="dmr_metadata_captured", metadata=parsed,
                                  retained_xml={"path": path.name, **identity(body)})
            except Exception as error:
                record.update(outcome="unresolved", error_type=type(error).__name__)
                stopped = True
            finally:
                if response is not None:
                    try:
                        response.close()
                    except Exception as error:
                        record["cleanup_error_type"] = type(error).__name__
                        stopped = True
                receipt["source_body_bytes_read"] += record["source_body_bytes_read"]
                receipt["source_body_bytes_charged"] += record["source_body_bytes_charged"]
            receipt["sources"].append(record)
            write_json(receipt_path, receipt)
    finally:
        try:
            session.close()
        except Exception as error:
            receipt["session_cleanup_error_type"] = type(error).__name__
    receipt.update(finished_at_utc=clock(), complete=True,
        captured=sum(row["outcome"] == "dmr_metadata_captured" for row in receipt["sources"]))
    write_json(receipt_path, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specification", type=Path, required=True)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    try:
        if not args.execute:
            spec = read_spec(args.specification)
            print(json.dumps({"kind": "nldas_metadata_probe_plan", "sources": spec["sources"],
                              "authentication_attempted": False, "source_body_cap_bytes": spec["total_body_bytes_cap"]}))
            return 0
        if args.output_root is None:
            parser.error("--execute requires a fresh --output-root")
        receipt = capture(args.specification, args.output_root)
        print(json.dumps({"captured": receipt.get("captured", 0),
                          "source_body_bytes_charged": receipt["source_body_bytes_charged"],
                          "authentication_outcome": receipt["authentication"]["outcome"]}))
        return 0 if receipt.get("captured") == 4 and "session_cleanup_error_type" not in receipt else 2
    except Exception as error:
        print(json.dumps({"outcome": "setup_failed", "error_type": type(error).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
