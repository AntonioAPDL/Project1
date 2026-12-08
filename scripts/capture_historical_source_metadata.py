#!/usr/bin/env python3
"""Capture small public source documents/listings, without model data or fitting.

A dated retrieval is evidence about today's archive. It is not, by itself,
evidence of the values or publication time at a historical forecast origin.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        # urllib's default redirect handler can consume an unbounded response
        # body before following. Record redirects as unresolved instead.
        return None


open_metadata = build_opener(NoRedirect()).open


def now():
    return datetime.now(timezone.utc).isoformat()


def identity(path):
    path = Path(path).resolve()
    body = path.read_bytes()
    return {"path": str(path), "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest()}


def read_spec(path, raw=None):
    spec = json.loads(Path(path).read_bytes() if raw is None else raw)
    if spec.get("kind") != "historical_source_metadata_only" or spec.get("schema_version") != 1:
        raise ValueError("Expected metadata-only specification version 1")
    for key, maximum in [("max_body_bytes", 4 * 1024**2),
                         ("total_body_bytes_cap", 16 * 1024**2), ("timeout_seconds", 30)]:
        value = spec.get(key)
        if type(value) is not int or not 0 < value <= maximum:
            raise ValueError("Invalid bounded " + key)
    sources = spec.get("sources")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 16:
        raise ValueError("Expected 1 to 16 named public metadata requests")
    names = set()
    for row in sources:
        name, url = row.get("name", ""), row.get("url", "")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", name) or name in names:
            raise ValueError("Invalid or duplicate source name")
        names.add(name)
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Public metadata URLs must use HTTPS without credentials")
    return spec


def capture(spec_path, output_root, opener=open_metadata):
    spec_raw = Path(spec_path).read_bytes()
    spec = read_spec(spec_path, spec_raw)
    output_root = Path(output_root).resolve()
    # An existing capture, including an incomplete one, is never overwritten.
    output_root.mkdir(parents=True, exist_ok=False)
    (output_root / "specification.json").write_bytes(spec_raw)
    (output_root / "capture_source.py").write_bytes(Path(__file__).read_bytes())
    receipt = {"schema_version": 1, "kind": "historical_source_metadata_capture",
               "started_at_utc": now(), "specification": {
                   "path": str(Path(spec_path).resolve()), "bytes": len(spec_raw),
                   "sha256": hashlib.sha256(spec_raw).hexdigest()},
               "script": identity(__file__), "sources": [], "response_bytes_read": 0,
               "body_budget_charged_bytes": 0,
               "frozen_specification": identity(output_root / "specification.json"),
               "frozen_script": identity(output_root / "capture_source.py"),
               "max_body_bytes": spec["max_body_bytes"],
               "total_body_bytes_cap": spec["total_body_bytes_cap"],
               "http_headers_are_current_retrieval_metadata_not_historical_publication_proof": True,
               "historical_publication_reconstruction_complete": False,
               "source_recipe_selected": False, "raw_model_inputs_downloaded": False,
               "model_fits_started": 0, "fitting_authorized": False}
    for source in spec["sources"]:
        record = {"name": source["name"], "requested_url": source["url"],
                  "requested_at_utc": now(), "read_bytes": 0}
        remaining = spec["total_body_bytes_cap"] - receipt["body_budget_charged_bytes"]
        if remaining == 0:
            record.update(outcome="not_requested", reason="total_body_budget_exhausted")
        else:
            request = Request(source["url"], headers={
                "User-Agent": "Project1-historical-source-audit/2.0",
                "Accept": "text/html,application/json,application/xml,text/plain,application/pdf"})
            try:
                try:
                    response = opener(request, timeout=spec["timeout_seconds"])
                except HTTPError as error:
                    # Retain bounded diagnostic HTML/XML (e.g. a retired service
                    # notice). An error response never becomes a successful source.
                    response = error
                    record.update(error_type=type(error).__name__, error=str(error))
                with response:
                    record.update(status=response.status, final_url=response.url)
                    record["response_headers"] = {key: response.headers.get(key) for key in
                        ("Content-Type", "Content-Length", "Date", "ETag", "Last-Modified", "Location")}
                    kind = response.headers.get("Content-Type", "").lower()
                    if not any(token in kind for token in ("text/", "json", "xml", "application/pdf")):
                        raise ValueError("Rejected non-document/listing content type: " + kind)
                    limit = min(spec["max_body_bytes"], remaining)
                    # Read no more than the remaining body budget. A body reaching
                    # the limit is conservatively unresolved, never called complete.
                    try:
                        body = response.read(limit)
                    except (HTTPException, OSError) as error:
                        partial = getattr(error, "partial", None)
                        known = isinstance(partial, bytes)
                        count = len(partial) if known else 0
                        charge = count if known else limit
                        record.update(read_bytes=count, budget_charged_bytes=charge,
                                      read_accounting="reported_partial" if known else "conservative_limit")
                        receipt["response_bytes_read"] += count
                        receipt["body_budget_charged_bytes"] += charge
                        raise
                    record["read_bytes"] = len(body)
                    record["budget_charged_bytes"] = len(body)
                    receipt["response_bytes_read"] += len(body)
                    receipt["body_budget_charged_bytes"] += len(body)
                    if len(body) >= limit:
                        raise ValueError("Response reached a body limit; completeness unestablished")
                    declared = response.headers.get("Content-Length")
                    if declared is not None and int(declared) != len(body):
                        raise ValueError("Response size differs from declared Content-Length")
                    if "application/pdf" in kind and not body.startswith(b"%PDF-"):
                        raise ValueError("PDF content type without a PDF header")
                    path = output_root / (source["name"] + ".response")
                    path.write_bytes(body)
                    record.update(outcome="captured" if 200 <= response.status < 300 else "unresolved",
                                  identity=identity(path))
            except (HTTPError, URLError, TimeoutError, ValueError, OSError, HTTPException) as error:
                record.update(outcome="unresolved", error_type=type(error).__name__, error=str(error))
                if isinstance(error, HTTPError):
                    record["status"] = error.code
                    error.close()
        record["finished_at_utc"] = now()
        receipt["sources"].append(record)
        print(json.dumps({key: record[key] for key in ("name", "outcome", "read_bytes")}), flush=True)
    receipt.update(finished_at_utc=now(),
                   captured=sum(row["outcome"] == "captured" for row in receipt["sources"]),
                   requested=sum(row["outcome"] != "not_requested" for row in receipt["sources"]))
    (output_root / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specification", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    receipt = capture(args.specification, args.output_root)
    return 0 if receipt["captured"] == len(receipt["sources"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())
