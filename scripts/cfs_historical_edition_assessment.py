#!/usr/bin/env python3
"""Offline CFS product/edition assessment from retained, hash-bound evidence.

This program never requests data or adopts a source. Product documentation,
collection publication, parent modification and the edition actually available
at an origin are separate statements. An original compiler binary or a checksum
from every historical day is not required: an authoritative cohort release
statement can establish an edition when it explicitly covers the candidate.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re

PASS, FAIL, UNKNOWN = "PASS", "FAIL", "UNKNOWN"
UTC = timezone.utc
MAX_MANIFEST_BYTES = 2 * 1024**2
MAX_EVIDENCE_BYTES = 10 * 1024**2
RELEASE_KINDS = {"provider_cohort_release_statement", "provider_release_manifest",
                 "historical_capture_receipt"}


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON evidence key")
            result[key] = value
        return result
    raw = Path(path).read_bytes()
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("Evidence manifest exceeds limit")
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def identity(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verified_bytes(row, root):
    path = Path(row["path"])
    if not path.is_absolute():
        path = Path(root) / path
    if row.get("bytes", MAX_EVIDENCE_BYTES + 1) > MAX_EVIDENCE_BYTES:
        raise ValueError("Evidence body exceeds limit")
    raw = path.read_bytes()
    if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Evidence identity differs: " + str(path))
    return raw


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def normalized_text(raw, kind="text"):
    text = raw.decode("utf-8")
    if kind == "html":
        parser = VisibleText()
        parser.feed(text)
        text = " ".join(parser.parts)
    return " ".join(text.split()).casefold()


def time_utc(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("An explicit UTC offset is required")
    return result.astimezone(UTC)


def combine(values):
    values = list(values)
    if not values:
        return UNKNOWN
    if FAIL in values:
        return FAIL
    return PASS if all(x == PASS for x in values) else UNKNOWN


def cohort_assignment(collection, valid_time):
    """Archive boundary and operational handoff are distinct documented dates."""
    valid = time_utc(valid_time)
    boundary = time_utc("2011-01-01T00:00:00Z")
    handoff = time_utc("2011-03-30T12:00:00Z")
    if collection == "d093001" and valid < boundary:
        return {"status": PASS, "cohort": "CFSR_selected_hourly_pre2011"}
    if collection == "d094001" and valid >= boundary:
        return {"status": PASS, "cohort": (
            "CFSv2_continuation_before_operational_handoff" if valid < handoff
            else "CFSv2_operational_continuation")}
    return {"status": FAIL, "cohort": None,
            "reason": "Selected-hourly collection does not cover the declared valid date"}


def assess_historical_availability(record, cutoff, sources):
    """An authoritative cohort statement can suffice; an mtime cannot."""
    cutoff = time_utc(cutoff)
    modification = record.get("reported_parent_modification_utc")
    support = modification is not None and time_utc(modification) <= cutoff
    result = {"publication_bound": UNKNOWN, "numerical_edition": UNKNOWN,
              "parent_modification_precedes_cutoff": support,
              "accepted_release_evidence": [], "reason": "No candidate-bound historical edition/release evidence"}
    edition = record.get("numerical_edition_id")
    for evidence in record.get("historical_release_evidence", []):
        if evidence.get("kind") not in RELEASE_KINDS:
            continue
        source = sources.get(evidence.get("source_id"))
        if source is None:
            raise ValueError("Unknown historical release source")
        if (not edition or evidence.get("numerical_edition_id") != edition or
                evidence.get("collection") != record["collection"] or
                record["variable"] not in evidence.get("variables", [])):
            continue
        start, end = time_utc(evidence["valid_start_utc"]), time_utc(evidence["valid_end_utc"])
        valid = time_utc(record["valid_time_utc"])
        if start > end:
            raise ValueError("Reversed cohort coverage")
        if not start <= valid <= end:
            continue
        anchor = " ".join(evidence.get("statement_anchor", "").split()).casefold()
        if not anchor or anchor not in source["text"]:
            raise ValueError("Historical release statement is absent from bound source")
        if evidence.get("statement_explicitly_binds_candidate_edition") is not True:
            continue
        available = time_utc(evidence["available_no_later_than_utc"])
        if available < end:
            raise ValueError("A complete cohort cannot be published before its declared end")
        result["accepted_release_evidence"].append(evidence)
        result["numerical_edition"] = PASS
        result["publication_bound"] = PASS if available <= cutoff else FAIL
        result["reason"] = ("Candidate-bound authoritative cohort evidence precedes cutoff"
                            if available <= cutoff else "Candidate edition released after cutoff")
        return result
    return result


def assess_native_field(record):
    headers = record.get("native_headers")
    if headers is None:
        return {"status": UNKNOWN, "reason": "No bound native field inspected"}
    if record["variable"] == "soilm1":
        expected = {"centre": 7, "discipline": 2, "parameterCategory": 0, "parameterNumber": 192,
                    "topLevel": 0.0, "bottomLevel": 0.1, "stepType": "instant"}
        status = PASS if (all(headers.get(k) == v for k, v in expected.items()) and
                          headers.get("units") in {"Proportion", "proportion", "m3 m-3", "m**3 m**-3"}) else FAIL
        return {"status": status, "meaning": "volumetric soil water, 0–0.1 m, instantaneous",
                "process_identifier": headers.get("generatingProcessIdentifier"),
                "process_identifier_is_unique_software_version": False}
    if record["variable"] == "prate":
        expected = {"centre": 7, "discipline": 0, "parameterCategory": 1, "parameterNumber": 7,
                    "typeOfFirstFixedSurface": 1}
        if (not all(headers.get(k) == v for k, v in expected.items()) or
                headers.get("units") not in {"kg m**-2 s**-1", "kg m-2 s-1"}):
            return {"status": FAIL, "reason": "Native field is not surface precipitation rate"}
        if headers.get("stepType") != "avg":
            return {"status": FAIL, "reason": "Precipitation rate requires interval-average metadata"}
        start, end = headers.get("startStep"), headers.get("endStep")
        if (not isinstance(start, (int, float)) or not isinstance(end, (int, float)) or
                isinstance(start, bool) or isinstance(end, bool) or
                not math.isfinite(start) or not math.isfinite(end) or end <= start):
            return {"status": FAIL, "reason": "Nonpositive/missing precipitation averaging interval"}
        return {"status": PASS, "meaning": "interval-average precipitation rate",
                "correction_semantics_verified_at_sample_only": True}
    raise ValueError("Unsupported candidate variable")


def json_pointer(raw, pointer):
    value = json.loads(raw)
    if not pointer.startswith("/"):
        raise ValueError("Native observation requires a JSON pointer")
    for part in pointer[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def assess(manifest, root):
    if manifest.get("kind") != "cfs_historical_edition_evidence_manifest" or manifest.get("schema_version") != 1:
        raise ValueError("Unknown historical-edition manifest")
    capture_summary = None
    if "capture_ledger" in manifest:
        ledger = json.loads(verified_bytes(manifest["capture_ledger"], root))
        attempts = ledger["attempts"]
        limits = ledger["limits"]
        if (len(attempts) > limits["requests"] or ledger["charged_bytes"] > limits["source_body_bytes"] or
                limits["workers"] != 1 or limits["automatic_retries"] != 0 or
                any(x["status"] == "inflight" for x in attempts) or
                sum(x["charged_bytes"] for x in attempts) != ledger["charged_bytes"] or
                sum(x["observed_bytes"] for x in attempts) != ledger["observed_bytes"]):
            raise ValueError("Public documentation capture accounting differs")
        for row in attempts:
            verified_bytes(row["body"], root)
            verified_bytes(row["capture_source"], root)
        capture_summary = {"attempts": len(attempts), "complete": sum(x["status"] == "complete" for x in attempts),
                           "observed_bytes": ledger["observed_bytes"], "charged_bytes": ledger["charged_bytes"],
                           "automatic_retries": 0, "workers": 1, "native_data_requests": 0,
                           "ledger": manifest["capture_ledger"]}
    sources, identities = {}, []
    for source in manifest["sources"]:
        key = source["id"]
        if key in sources:
            raise ValueError("Duplicate source identity")
        raw = verified_bytes(source, root)
        text_record = source.get("text_derivative")
        if text_record is not None:
            text_raw = verified_bytes(text_record, root)
            text = normalized_text(text_raw)
        else:
            text = normalized_text(raw, source.get("format", "text"))
        sources[key] = {"text": text, "identity": source, "raw": raw}
        identities.append(source)
    claims = []
    for claim in manifest["documentary_claims"]:
        checks = []
        for selection in claim["selections"]:
            source = sources.get(selection["source_id"])
            if source is None:
                raise ValueError("Claim references unknown source")
            anchor = " ".join(selection["anchor"].split()).casefold()
            if not anchor:
                raise ValueError("Empty documentary anchor")
            checks.append(anchor in source["text"])
        claims.append({"id": claim["id"], "claim": claim["claim"],
                       "status": PASS if checks and all(checks) else FAIL,
                       "scope": claim["scope"], "selections": claim["selections"]})
    records, ids = [], set()
    for record in manifest["candidate_records"]:
        if record["id"] in ids:
            raise ValueError("Duplicate candidate record")
        ids.add(record["id"])
        if record["variable"] not in ("soilm1", "prate"):
            raise ValueError("Unsupported candidate variable")
        if record.get("native_headers") is not None:
            binding = record.get("native_observation_binding")
            if not binding or binding.get("source_id") not in sources:
                raise ValueError("Unbound native observation")
            observation = json_pointer(sources[binding["source_id"]]["raw"], binding["json_pointer"])
            native_record = json_pointer(sources[binding["source_id"]]["raw"],
                                         binding["json_pointer"].rsplit("/", 1)[0])
            if (observation["headers"] != record["native_headers"] or
                    time_utc(observation["time"]["valid_utc"]) != time_utc(record["valid_time_utc"])):
                raise ValueError("Candidate native metadata differ from bound observation")
            payload = verified_bytes(record["native_payload"], root)
            if record["native_payload"] != native_record["file"]:
                raise ValueError("Native file binding differs from retained observation")
            offset, length = native_record["byte_offset"], native_record["message_bytes"]
            if (type(offset) is not int or type(length) is not int or offset < 0 or
                    length <= 0 or offset + length > len(payload)):
                raise ValueError("Invalid native message range")
            if hashlib.sha256(payload[offset:offset + length]).hexdigest() != native_record["message_sha256"]:
                raise ValueError("Native payload differs from observation")
        availability = assess_historical_availability(record, manifest["earliest_cutoff_utc"], sources)
        native = assess_native_field(record)
        cohort = cohort_assignment(record["collection"], record["valid_time_utc"])
        records.append({"id": record["id"], "collection": record["collection"],
                        "variable": record["variable"], "native_field": native,
                        "documented_collection_cohort": cohort,
                        "historical_availability": availability,
                        "edition_qualification": combine([native["status"], cohort["status"],
                            availability["publication_bound"], availability["numerical_edition"]])})
    gates = {"documentary_anchor_integrity": combine(x["status"] for x in claims),
             "documented_collection_cohorts": combine(x["documented_collection_cohort"]["status"] for x in records),
             "native_field_semantics": combine(x["native_field"]["status"] for x in records),
             "historical_candidate_editions": combine(x["historical_availability"]["numerical_edition"] for x in records),
             "historical_candidate_publication_bounds": combine(x["historical_availability"]["publication_bound"] for x in records)}
    return {"kind": "cfs_historical_edition_assessment", "schema_version": 1,
            "earliest_cutoff_utc": manifest["earliest_cutoff_utc"],
            "sources": identities, "claims": claims, "candidate_records": records,
            "public_document_capture": capture_summary,
            "gates": gates, "edition_scope_status": combine(gates.values()),
            "source_recipe_adopted": False, "full_history_preparation_launched": False,
            "network_requests": 0, "model_fits_started": 0,
            "limitations": ["Documentary anchors verify retained statements, not their historical immutability",
                            "Native samples do not establish every month or the 2011 transition",
                            "Spatial representativeness is assessed separately",
                            "Collection issuance and parent modification do not identify an as-of numerical edition"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    before = identity(args.manifest)
    result = assess(read_json(args.manifest), args.manifest.parent)
    if identity(args.manifest) != before:
        raise ValueError("Input manifest changed during assessment")
    result["manifest"] = before
    result["evaluator"] = identity(__file__)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"gates": result["gates"], "edition_scope_status": result["edition_scope_status"],
                      "output": str(args.output)}))


if __name__ == "__main__":
    main()
