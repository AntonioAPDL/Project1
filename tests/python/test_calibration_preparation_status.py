import importlib.util
import hashlib
import json
from pathlib import Path
import pytest

SPEC = importlib.util.spec_from_file_location(
    "calibration_preparation_status",
    Path(__file__).resolve().parents[2] / "scripts/calibration_preparation_status.py")
status = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(status)


def test_transfer_accounting_counts_unsuccessful_charges_too(tmp_path):
    ledger = tmp_path / "ledger"
    ledger.write_text("65536\n12\n65536\n")
    assert status.charged_bytes(ledger) == 131084
    ledger.write_text("3\n-2\n")
    with pytest.raises(ValueError, match="Negative"):
        status.charged_bytes(ledger)
    ledger.write_text("three\n")
    with pytest.raises(ValueError, match="Non-numeric"):
        status.charged_bytes(ledger)


def test_protected_audit_reports_mutation_and_missing_without_writing(tmp_path):
    a = tmp_path / "source"
    b = tmp_path / "missing"
    a.write_bytes(b"reference")
    index = tmp_path / "index.json"
    index.write_text(json.dumps({
        str(a): hashlib.sha256(a.read_bytes()).hexdigest(),
        str(b): "0" * 64}))
    before = set(tmp_path.iterdir())
    result = status.protected_status(index)
    assert result["checked"] == 2
    assert result["missing"] == [str(b)]
    assert result["changed"] == []
    a.write_bytes(b"modified")
    assert status.protected_status(index)["changed"] == [str(a)]
    assert set(tmp_path.iterdir()) == before
