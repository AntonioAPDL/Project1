"""Explicit prospective A42 preservation; no real requests or counter resets."""
import copy
import fcntl
import io
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import run_cfs_fixed_day_campaign as base


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("Real network attempted"))


class Response(io.BytesIO):
    status = 200
    def __init__(self):
        super().__init__(b"abcd")
        self.headers = {"Content-Length": "4"}


def task(index):
    return {"id": "document_" + str(index),
        "url": "https://www.ncei.noaa.gov/archive/document_" + str(index) + ".xml",
        "method": "GET", "category": "metadata", "metadata_only": True,
        "max_body_bytes": 8, "timeout_seconds": 30, "expected_status": 200,
        "automatic_retries": 0}


def put(path, value):
    path.write_bytes(capture.canonical(value))
    return access.identity(path)


def parent_fixture(tmp_path, *, amended=True):
    original = tmp_path / "fixture_runtime" / "original"
    original.mkdir(parents=True)
    c = capture.BoundedCapture(original / "capture", opener=lambda *a, **k: Response(), pace_seconds=0)
    old_tasks = [task(100 + i) for i in range(40)]
    c.register_manifest("old40", old_tasks)
    c.fetch(old_tasks[0])
    with c._state() as state:
        state["hosts"]["tds.gdex.ucar.edu"] = {"blocked": True, "reason": "HTTP429",
            "recovery": {"used": 1}}
    middle = tmp_path / "fixture_runtime" / "ABC"
    middle.mkdir()
    access.fork_capture(original, middle)
    c = capture.BoundedCapture(middle / "capture", opener=lambda *a, **k: Response(), pace_seconds=0)
    c.amend_policy(base.POLICY, expected_state=access.identity(c.root / "state.json"),
        expected_journal=access.identity(c.root / "journal.jsonl"),
        parent=access.identity(middle / "capture_fork.json"), reason="Explicit synthetic C extension")
    parent = tmp_path / "fixture_runtime" / "source_evidence"
    base.fork_preserved(middle, parent)
    c = capture.BoundedCapture(parent / "capture", policy=base.POLICY,
        opener=lambda *a, **k: Response(), pace_seconds=0)
    (c.root / "operation.lock").touch(exist_ok=True)
    if amended:
        tasks = [task(0), task(1)]
        manifest = put(parent / "manifest.json", {"kind": "cfs_targeted_source_evidence_manifest", "tasks": tasks})
        authorization = put(parent / "authorization.json", {
            "kind": "cfs_source_evidence_capture_authorization", "scope_urls": [t["url"] for t in tasks],
            "maximum_new_requests": 2, "maximum_new_body_bytes": 2 * 1024**2,
            "old_A_logical_requests": 40, "new_A_logical_requests": 42,
            "source_adopted": False, "model_fits_started": 0})
        c.amend_source_evidence_policy(expected_state=access.identity(c.root / "state.json"),
            expected_journal=access.identity(c.root / "journal.jsonl"),
            parent=access.identity(parent / "capture_fork.json"), authorization=authorization,
            manifest=manifest, reason="Two explicit documentary identities, fixture only")
        c.register_manifest("two_documents", tasks)
        for t in tasks:
            c.fetch(t)
    return parent, c


def target(tmp_path):
    return tmp_path / "next_runtime" / "prospective"


def test_old_ABC40_default_behavior_and_receipt_remain_supported(tmp_path):
    parent, c = parent_fixture(tmp_path, amended=False)
    before = c.snapshot()
    result = base.fork_preserved(parent, target(tmp_path))
    assert result["preserved_policy"] == base.POLICY
    after = capture.BoundedCapture(target(tmp_path) / "capture", policy=base.POLICY).snapshot()
    assert after["attempts"] == before["attempts"] == 1
    assert after["packages"] == before["packages"]


def test_explicit_A42_fork_preserves_all_costs_keys_journal_hosts_and_cache_bindings(tmp_path):
    parent, c = parent_fixture(tmp_path)
    before = c.snapshot()
    parent_state = access.identity(c.root / "state.json")
    old_journal = (c.root / "journal.jsonl").read_bytes()
    result = base.fork_preserved(parent, target(tmp_path), preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    out = target(tmp_path)
    after = capture.BoundedCapture(out / "capture", policy=capture.SOURCE_EVIDENCE_POLICY).snapshot()
    assert result["preserved_policy"] == capture.SOURCE_EVIDENCE_POLICY
    assert result["baseline_attempts"] == after["attempts"] == before["attempts"] == 3
    assert after["charged_bytes"] == before["charged_bytes"] == 12
    assert after["observed_bytes"] == before["observed_bytes"] == 12
    assert after["packages"] == before["packages"]
    assert len(after["packages"]["A"]["logical_keys"]) == 42
    assert after["hosts"] == before["hosts"]
    assert after["hosts"]["tds.gdex.ucar.edu"]["recovery"]["used"] == 1
    assert (out / "capture/journal.jsonl").read_bytes().startswith(old_journal)
    assert access.identity(c.root / "state.json") == parent_state
    for key, request in after["requests"].items():
        assert request["lifetime_attempts"] == before["requests"][key]["lifetime_attempts"]
        expected = copy.deepcopy(before["requests"][key])
        for record in [expected.get("cache"), *expected["attempt_records"]]:
            if record and record.get("path"):
                record["path"] = result["path_rebindings"][record["path"]]
        assert request == expected
        for record in [request.get("cache"), *request["attempt_records"]]:
            if record and record.get("path"):
                assert Path(record["path"]).parent == out / "capture/responses"
                access.verify({k: record[k] for k in ("path", "bytes", "sha256")})
    assert result["path_rebindings"]


def test_A42_parent_requires_explicit_opt_in_without_rewriting_parent(tmp_path):
    parent, c = parent_fixture(tmp_path)
    before = access.identity(c.root / "state.json")
    with pytest.raises(ValueError, match="closed_amended_parent"):
        base.fork_preserved(parent, target(tmp_path))
    assert access.identity(c.root / "state.json") == before
    assert not (target(tmp_path) / "capture").exists()


def test_selecting_A42_never_amends_an_old_parent(tmp_path):
    parent, c = parent_fixture(tmp_path, amended=False)
    before = access.identity(c.root / "state.json")
    with pytest.raises(ValueError, match="closed_amended_parent"):
        base.fork_preserved(parent, target(tmp_path), preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    assert access.identity(c.root / "state.json") == before


def test_arbitrary_policy_refused_before_new_runtime_created(tmp_path):
    p = copy.deepcopy(capture.SOURCE_EVIDENCE_POLICY)
    p["A"]["logical_requests"] = 43
    with pytest.raises(ValueError):
        base.fork_preserved(tmp_path / "absent", target(tmp_path), preserved_policy=p)
    assert not target(tmp_path).exists()


def test_changed_authorization_bytes_refused_before_copy(tmp_path):
    parent, c = parent_fixture(tmp_path)
    (parent / "authorization.json").write_bytes(b"{}")
    with pytest.raises(capture.CaptureError, match="identity changed"):
        base.fork_preserved(parent, target(tmp_path), preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    assert not (target(tmp_path) / "capture").exists()


def test_rebound_but_out_of_scope_authorization_cannot_be_laundered(tmp_path):
    parent, c = parent_fixture(tmp_path)
    value = access.read_json(parent / "authorization.json")
    value["maximum_new_requests"] = 3
    changed = put(parent / "authorization.json", value)
    with c._state() as state:
        state["policy_amendments"][-1]["authorization"] = changed
    with pytest.raises(capture.CaptureError, match="two-document"):
        base.fork_preserved(parent, target(tmp_path), preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    assert not (target(tmp_path) / "capture").exists()


def test_counter_reset_is_refused_even_with_a_valid_amendment_and_journal(tmp_path):
    parent, c = parent_fixture(tmp_path)
    with c._state() as state:
        state["attempts"] = 0
    with pytest.raises(ValueError, match="accounting_mismatch"):
        base.fork_preserved(parent, target(tmp_path), preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    assert not (target(tmp_path) / "capture_fork.json").exists()


def test_existing_gdex_service_stop_is_not_bypassed_by_new_policy(tmp_path):
    parent, c = parent_fixture(tmp_path)
    with c._state() as state:
        state["hosts"]["gdex.ucar.edu"] = {"blocked": True, "reason": "HTTP429"}
    with pytest.raises(ValueError, match="host_closed"):
        base.fork_preserved(parent, target(tmp_path), preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    assert not (target(tmp_path) / "capture_fork.json").exists()


def test_active_parent_operation_lock_refuses_fork(tmp_path):
    parent, c = parent_fixture(tmp_path)
    with (c.root / "operation.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        with pytest.raises(BlockingIOError):
            base.fork_preserved(parent, target(tmp_path), preserved_policy=capture.SOURCE_EVIDENCE_POLICY)
    assert not (target(tmp_path) / "capture_fork.json").exists()
