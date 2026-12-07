"""Small artifact-only fixtures: never invokes R, a model or a subprocess."""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from all_model_optimization_evidence import EvidenceError, load_evidence, main, validate_evidence


class OptimizationEvidenceTests(unittest.TestCase):
    def document(self):
        return {"schema_version": 1, "kind": "isolated_guard_fixture", "metadata": {"full_data": False},
                "rows": [{"id": "required", "status": "pass", "scope": "deterministic synthetic",
                          "metrics": {"error": 0.0, "descendants": []}, "reference_error": 0.0}]}

    def test_complete_finite_evidence_passes_with_required_metrics(self):
        result = validate_evidence(self.document(), ["required"], {"required": ["error", "descendants"]})
        self.assertEqual(result["case_count"], 1)
        self.assertEqual(result["status"], "pass")

    def test_closed_statuses_do_not_treat_process_or_unknown_status_as_pass(self):
        for status in ("process_completed", "PASS", "error", "passed", None, []):
            doc = self.document(); doc["rows"][0]["status"] = status
            with self.subTest(status=status), self.assertRaises(EvidenceError):
                validate_evidence(doc, ["required"])

    def test_no_failure_incomplete_or_measured_case_satisfies_mandatory_gate(self):
        for status in ("fail", "inconclusive", "not_run", "measured"):
            doc = self.document(); doc["rows"][0]["status"] = status
            with self.subTest(status=status), self.assertRaises(EvidenceError):
                validate_evidence(doc, ["required"])

    def test_explicit_auxiliary_measurement_is_retained_not_counted_as_required_pass(self):
        doc = self.document()
        doc["rows"].append({"id": "limitation", "status": "measured", "scope": "separate limitation"})
        result = validate_evidence(doc, ["required"], auxiliary_case_ids=["limitation"])
        self.assertEqual(result["required_cases"], 1)
        self.assertEqual(result["measured_limitations"], ["limitation"])
        doc["rows"][1]["status"] = "inconclusive"
        with self.assertRaises(EvidenceError):
            validate_evidence(doc, ["required"], auxiliary_case_ids=["limitation"])

    def test_empty_partial_unexpected_and_duplicate_case_sets_are_rejected(self):
        variants = [[], self.document()["rows"], self.document()["rows"] * 2,
                    self.document()["rows"] + [{"id": "other", "status": "pass", "scope": "unexpected"}]]
        for rows in variants:
            doc = self.document(); doc["rows"] = rows
            with self.subTest(rows=rows), self.assertRaises(EvidenceError):
                validate_evidence(doc, ["required", "missing"])

    def test_unknown_schema_fields_are_rejected(self):
        for at_row in (False, True):
            doc = self.document(); target = doc["rows"][0] if at_row else doc
            target["unreviewed_field"] = True
            with self.assertRaises(EvidenceError):
                validate_evidence(doc, ["required"])

    def test_missing_null_and_nonfinite_required_metrics_are_rejected(self):
        for value in (None, "", float("nan"), float("inf")):
            doc = self.document(); doc["rows"][0]["metrics"]["error"] = value
            with self.subTest(value=value), self.assertRaises(EvidenceError):
                validate_evidence(doc, ["required"], {"required": ["error"]})
        doc = self.document(); del doc["rows"][0]["metrics"]["error"]
        with self.assertRaises(EvidenceError):
            validate_evidence(doc, ["required"], {"required": ["error"]})

    def test_nested_nonfinite_metadata_cannot_hide_behind_pass(self):
        doc = self.document(); doc["metadata"]["nested"] = [{"bad": float("nan")}]
        with self.assertRaises(EvidenceError):
            validate_evidence(doc, ["required"])

    def test_invalid_contracts_and_reference_errors_are_rejected(self):
        for required in ([], ["required", "required"], "required", [None]):
            with self.subTest(required=required), self.assertRaises(EvidenceError):
                validate_evidence(self.document(), required)
        with self.assertRaises(EvidenceError):
            validate_evidence(self.document(), ["required"], {"undeclared": ["error"]})
        for error in (-1, True, None):
            doc = self.document(); doc["rows"][0]["reference_error"] = error
            with self.assertRaises(EvidenceError):
                validate_evidence(doc, ["required"])

    def test_duplicate_json_keys_are_not_silently_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"; path.write_text('{"rows": [], "rows": []}')
            with self.assertRaises(EvidenceError):
                load_evidence(path)

    def test_cli_validates_without_creating_or_changing_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "evidence.json"; path.write_text(json.dumps(self.document()))
            original = path.read_bytes(); printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                main(["--evidence", str(path), "--required-case", "required"])
            self.assertEqual(json.loads(printed.getvalue())["status"], "pass")
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(tmp).iterdir()), [path])

    def test_cli_rejects_incomplete_evidence_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "evidence.json"; doc = copy.deepcopy(self.document()); doc["rows"] = []
            path.write_text(json.dumps(doc))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                main(["--evidence", str(path), "--required-case", "required"])
            self.assertEqual(caught.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
