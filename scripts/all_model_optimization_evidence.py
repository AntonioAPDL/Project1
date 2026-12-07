#!/usr/bin/env python3
"""Closed, complete evidence contracts for bounded all-model optimization.

This module validates artifacts only. It does not launch tests, fits or other jobs.
Legacy summaries must be explicitly projected into this schema rather than silently
normalizing unknown statuses or treating process completion as scientific success.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Iterable, Mapping


class EvidenceError(ValueError):
    """An artifact is malformed, incomplete, or does not pass a required gate."""


STATUSES = frozenset({"pass", "fail", "inconclusive", "not_run", "measured"})
TOP_FIELDS = frozenset({"schema_version", "kind", "rows", "metadata"})
ROW_FIELDS = frozenset({"id", "status", "scope", "metrics", "detail", "reference_error"})


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise EvidenceError(message)


def _identifiers(values: Iterable[str], label: str) -> tuple[str, ...]:
    _require(not isinstance(values, (str, bytes)), f"{label} must be an identifier collection")
    try:
        result = tuple(values)
    except TypeError as error:
        raise EvidenceError(f"{label} must be an identifier collection") from error
    _require(all(isinstance(v, str) and v.strip() == v and v for v in result),
             f"{label} contains an empty or malformed identifier")
    _require(len(result) == len(set(result)), f"{label} contains duplicates")
    return result


def _finite_json(value, label: str) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        _require(math.isfinite(value), f"{label} contains a nonfinite number")
        return
    if isinstance(value, list):
        for i, item in enumerate(value):
            _finite_json(item, f"{label}[{i}]")
        return
    if isinstance(value, dict):
        _require(all(isinstance(k, str) and k for k in value), f"{label} has malformed keys")
        for key, item in value.items():
            _finite_json(item, f"{label}.{key}")
        return
    raise EvidenceError(f"{label} is not finite JSON data")


def validate_evidence(document: dict, required_case_ids: Iterable[str],
                      required_metrics_by_case: Mapping[str, Iterable[str]] | None = None,
                      auxiliary_case_ids: Iterable[str] = ()) -> dict:
    """Require the exact declared case set and PASS for every mandatory case.

    Auxiliary cases are also mandatory as records, but may be explicitly measured
    limitations. Failed/incomplete auxiliary cases still block release. Empty
    arrays can be legitimate metrics (e.g. no descendants); null required metrics
    cannot substitute for a computed quantity. Interpretation of metric thresholds
    belongs to the independent check that supplies each row's PASS classification.
    """
    required = _identifiers(required_case_ids, "required_case_ids")
    auxiliary = _identifiers(auxiliary_case_ids, "auxiliary_case_ids")
    _require(bool(required), "At least one mandatory case must be declared")
    _require(not set(required) & set(auxiliary), "Mandatory and auxiliary cases overlap")
    _require(isinstance(document, dict) and set(document) <= TOP_FIELDS,
             "Unknown top-level evidence fields")
    _require(type(document.get("schema_version")) is int and document["schema_version"] == 1,
             "Require evidence schema_version 1")
    _require(isinstance(document.get("kind"), str) and bool(document["kind"].strip()),
             "Evidence kind is required")
    _require(isinstance(document.get("rows"), list) and bool(document["rows"]),
             "Evidence rows must be a nonempty array")
    _require(isinstance(document.get("metadata", {}), dict), "metadata must be an object")
    _finite_json(document, "evidence")
    metrics_contract = dict(required_metrics_by_case or {})
    _require(set(metrics_contract) <= set(required) | set(auxiliary),
             "Metric requirements refer to undeclared cases")
    metrics_contract = {key: _identifiers(value, f"required metrics for {key}")
                        for key, value in metrics_contract.items()}
    by_id = {}
    for row in document["rows"]:
        _require(isinstance(row, dict) and set(row) <= ROW_FIELDS, "Unknown evidence row fields")
        row_id = row.get("id")
        _identifiers([row_id], "row id")
        _require(row_id not in by_id, f"Duplicate case: {row_id}")
        _require(isinstance(row.get("status"), str) and row["status"] in STATUSES,
                 f"Unknown case status: {row_id}")
        _require(isinstance(row.get("scope"), str) and bool(row["scope"].strip()),
                 f"Case scope is required: {row_id}")
        metrics = row.get("metrics", {})
        _require(isinstance(metrics, dict), f"Case metrics must be an object: {row_id}")
        for name in metrics_contract.get(row_id, ()):
            _require(name in metrics and metrics[name] is not None and metrics[name] != "",
                     f"Missing required metric {name}: {row_id}")
        if "reference_error" in row:
            error = row["reference_error"]
            _require(type(error) in (int, float) and error >= 0,
                     f"reference_error must be a finite nonnegative number: {row_id}")
        by_id[row_id] = row
    expected = set(required) | set(auxiliary)
    _require(set(by_id) == expected,
             f"Case membership differs: missing={sorted(expected-set(by_id))}, unexpected={sorted(set(by_id)-expected)}")
    for row_id in required:
        _require(by_id[row_id]["status"] == "pass", f"Required case did not pass: {row_id}")
    for row_id in auxiliary:
        _require(by_id[row_id]["status"] in {"pass", "measured"},
                 f"Auxiliary case failed or is incomplete: {row_id}")
    return {"status": "pass", "kind": document["kind"], "required_cases": len(required),
            "auxiliary_cases": len(auxiliary), "case_count": len(by_id),
            "measured_limitations": [key for key in auxiliary if by_id[key]["status"] == "measured"]}


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_evidence(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(), object_pairs_hook=_unique_pairs)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--required-case", action="append", required=True)
    parser.add_argument("--auxiliary-case", action="append", default=[])
    parser.add_argument("--required-metrics-file", type=Path)
    args = parser.parse_args(argv)
    try:
        contract = load_evidence(args.required_metrics_file) if args.required_metrics_file else None
        result = validate_evidence(load_evidence(args.evidence), args.required_case, contract, args.auxiliary_case)
    except (EvidenceError, OSError, json.JSONDecodeError, TypeError) as error:
        parser.exit(1, f"Evidence gate rejected: {error}\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
