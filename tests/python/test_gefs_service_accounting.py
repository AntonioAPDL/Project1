"""Independent service-accounting evidence; fixtures never acquire data."""
from datetime import timezone
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location(
    "independent_gefs_service_accounting", ROOT / "scripts/continue_gefs_mean_future.py")
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


@pytest.fixture(autouse=True)
def refuse_network(monkeypatch):
    def refused(*args, **kwargs):
        pytest.fail("Accounting verification attempted network access")
    monkeypatch.setattr(socket, "create_connection", refused)
    monkeypatch.setattr(socket, "getaddrinfo", refused)
    monkeypatch.setattr(socket.socket, "connect", refused)
    monkeypatch.setattr(socket.socket, "connect_ex", refused)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n")
    return m.identity(path)


def test_actual_closed_1500_attempt_ancestry_has_exact_cumulative_prefix():
    """Use retained real receipts, not counters synthesized by this test."""
    path = m.DEFAULT_PARENT
    before = m.identity(path)
    nodes = m.ancestry(path)
    assert [node["schema_version"] for node in nodes] == [1, 1]
    latest = nodes[-1]
    assert latest["counters"] == dict(
        request_attempts=1500, bytes=102076900, observed_bytes=102076900,
        index_bytes=2446784, uncertain_bytes=0)
    assert m.future.preflight.ledger_counts(m.checked(latest["ledger"]).read_bytes())["pending_requests"] == 0
    assert m.checked(latest["ledger"]).read_bytes().startswith(
        m.checked(nodes[0]["ledger"]).read_bytes())
    assert m.identity(path) == before


@pytest.mark.parametrize("change", ["counter", "failure_class"])
def test_parent_counter_or_failure_class_cannot_be_relabelled(tmp_path, change):
    receipt = m.read(m.DEFAULT_PARENT)
    if change == "counter":
        receipt["counters"]["bytes"] += 1
        reason = "counters differ"
    else:
        receipt["error"] = dict(type="ValueError", message="Changed source identity")
        reason = "qualified settled body-unread"
    path = tmp_path / "altered_receipt.json"
    put(path, receipt)
    with pytest.raises(ValueError, match=reason):
        m.ancestry(path)


def test_real_valid_cache_remains_readable_at_two_attempts_but_missing_field_stays_missing():
    receipt = m.read(m.DEFAULT_PARENT)
    parent_manifest = m.read(m.checked(receipt["manifest"]))
    catalogue = m.read(m.checked(parent_manifest["catalogue"]))
    objects = next(row["objects"] for row in catalogue["catalogue"]
                   if row["origin"] == "2022-12-25")
    ctx = m.Context(Path(receipt["ledger"]["path"]).parent)
    ledger_before = m.identity(ctx.runtime / "requests.jsonl")
    store = m.future.original.Storage(ctx.runtime, m.LIMITS)
    budget = m.future.original.Budget(ctx.runtime, m.LIMITS, store, "native", settle_abandoned=False)
    valid = next(task for task in parent_manifest["tasks"] if task["origin"] == "2022-12-25"
                 and task["role"] == "provider_mean" and task["lead"] == 636)
    assert budget.attempts[budget.key(valid["url"], 9137796, 9233833)] == 2
    cached = m.cache_find(ctx, parent_manifest, valid, objects[valid["key"]],
                          start=9137796, end=9233833)
    assert cached is not None and len(cached[0]) == 96038
    blocked = next(task for task in parent_manifest["tasks"] if task["origin"] == "2022-12-25"
                   and task["role"] == "control" and task["lead"] == 504)
    assert budget.attempts[budget.key(blocked["url"], 11205990, 11300735)] == 2
    assert m.cache_find(ctx, parent_manifest, blocked, objects[blocked["key"]],
                        start=11205990, end=11300735) is None
    assert m.identity(ctx.runtime / "requests.jsonl") == ledger_before


@pytest.mark.parametrize("status", ["fatal", "running", "checkpoint", "phase_complete"])
def test_nonterminal_or_fatal_parent_is_refused_before_reading_manifest(tmp_path, status):
    path = tmp_path / "receipt.json"
    put(path, dict(status=status))
    with pytest.raises(ValueError, match="closed terminal"):
        m.ancestry(path)


def claim_manifest(tmp_path, name, root, parent_manifest, parent_receipt, ledger):
    ctx = m.Context(tmp_path / name)
    ctx.runtime.mkdir()
    value = dict(root_manifest=root, parent_manifest=parent_manifest,
                 parent_receipt=parent_receipt, parent_ledger=ledger, ancestry=[])
    put(ctx.runtime / "manifest.json", value)
    return ctx, value


def test_zero_spend_generations_advance_tip_without_reopening_an_older_parent(tmp_path, monkeypatch):
    family = tmp_path / "family"
    monkeypatch.setattr(m, "FAMILY", family)
    root = put(tmp_path / "root.json", dict(generation="root"))
    parent = put(tmp_path / "parent.json", dict(generation="A"))
    receipt = put(tmp_path / "parent_receipt.json", dict(generation="A", status="deferred_service"))
    ledger_path = tmp_path / "ledger.jsonl"
    ledger_path.write_bytes(b"")
    ledger = m.identity(ledger_path)
    first, first_manifest = claim_manifest(tmp_path, "first", root, parent, receipt, ledger)
    first_claim = m.claim_child(first, first_manifest)
    assert m.claim_child(first, first_manifest) == first_claim
    next_receipt = put(tmp_path / "next_receipt.json", dict(generation="B", status="deferred_service"))
    second, second_manifest = claim_manifest(
        tmp_path, "second", root, m.identity(first.runtime / "manifest.json"), next_receipt, ledger)
    m.claim_child(second, second_manifest)
    tip = m.identity(family / "tip_v2.json")
    assert m.claim_token(first_manifest) != m.claim_token(second_manifest)
    stale, stale_manifest = claim_manifest(tmp_path, "stale", root, parent, receipt, ledger)
    with pytest.raises(ValueError, match="Stale parent|competing"):
        m.claim_child(stale, stale_manifest)
    assert m.identity(family / "tip_v2.json") == tip
    assert m.identity(ledger_path) == ledger


def test_unreconciled_v1_child_cannot_be_skipped_even_without_new_spending(tmp_path, monkeypatch):
    family = tmp_path / "family"
    (family / "claims").mkdir(parents=True)
    monkeypatch.setattr(m, "FAMILY", family)
    root = put(tmp_path / "root.json", {})
    parent = put(tmp_path / "parent.json", dict(generation="A"))
    receipt = put(tmp_path / "receipt.json", dict(generation="A"))
    ledger_path = tmp_path / "ledger.jsonl"
    ledger_path.write_bytes(b"")
    old_child = put(tmp_path / "old_child.json", dict(generation="unreconciled"))
    put(family / "claims" / "v1.json", dict(child_manifest=old_child))
    ctx, manifest = claim_manifest(tmp_path, "new", root, parent, receipt, m.identity(ledger_path))
    with pytest.raises(ValueError, match="Unreconciled existing"):
        m.claim_child(ctx, manifest)
    assert not (family / "tip_v2.json").exists()


def test_closed_window_prefix_survives_append_but_detects_prefix_mutation(tmp_path):
    path = tmp_path / "requests.jsonl"
    path.write_bytes(b'{"event":"first"}\n')
    ref = m.identity(path)
    with path.open("ab") as stream:
        stream.write(b'{"event":"second"}\n')
    assert m.prefix_checked(ref) == path
    path.write_bytes(b"X" + path.read_bytes()[1:])
    with pytest.raises(ValueError, match="prefix changed"):
        m.prefix_checked(ref)


def shadow_world(tmp_path):
    ctx = m.Context(tmp_path / "current")
    ctx.runtime.mkdir()
    old = tmp_path / "ancestor"
    old.mkdir()
    task = dict(url="https://example.invalid/declared", origin="2021-02-07", lead=54)
    old_record = put(old / "record.json", dict(task=dict(task), marker="old"))
    receipt = put(old / "receipt.json", dict(parent_records=[old_record]))
    ancestor_manifest = put(old / "manifest.json", {})
    current_record = ctx.directory(task, True) / "parent_completion.json"
    put(current_record, dict(task=dict(task), marker="current"))
    manifest = dict(tasks=[task], ancestry=[dict(receipt=receipt, manifest=ancestor_manifest)])
    return ctx, task, old_record, current_record, manifest


def test_valid_current_row_cannot_shadow_an_invalid_bound_ancestor_row(tmp_path, monkeypatch):
    ctx, task, old_ref, _, manifest = shadow_world(tmp_path)
    bad = dict(task=dict(task, origin="2022-12-25"), marker="old")
    new_ref = put(Path(old_ref["path"]), bad)
    receipt_path = Path(manifest["ancestry"][0]["receipt"]["path"])
    manifest["ancestry"][0]["receipt"] = put(receipt_path, dict(parent_records=[new_ref]))
    def validate(expected, record, inv, decode=False):
        m.require(record["task"] == expected, "Shadow ancestor task differs")
        return record
    monkeypatch.setattr(m.legacy, "verify_record", validate)
    with pytest.raises(ValueError, match="Shadow ancestor|finite targets or conflicting task identity"):
        m.known_records(ctx, manifest, {}, decode=True)


def gate_world(tmp_path, monkeypatch, previous_phase="native_probe"):
    ctx = m.Context(tmp_path / "current")
    ctx.runtime.mkdir()
    manifest = dict(pilot_origin="2021-02-07", tasks=[])
    manifest_ref = put(ctx.runtime / "manifest.json", manifest)
    ledger = ctx.runtime / "requests.jsonl"
    ledger.write_bytes(b"")
    ledger_ref = m.identity(ledger)
    recovery = put(tmp_path / "recovery.json", dict(status="passed", retained_parents=635,
                                                   parent_records=[], ledger_prefix=ledger_ref))
    proof = put(tmp_path / "replay.json", dict(status="passed", checked_new_native_fields=1,
                                               ledger_prefix=ledger_ref))
    previous = dict(phase=previous_phase, status="checkpoint", error=None,
                    manifest=manifest_ref, pilot_origin=manifest["pilot_origin"],
                    ledger_prefix=ledger_ref, phase_native_successes=1,
                    actual_native_successes=1, window_replay=proof)
    monkeypatch.setattr(m, "verify_qualification", lambda *args: None)
    return ctx, manifest, recovery, previous


def write_gate_authorization(ctx, manifest, recovery, previous, phase):
    window = "fixture_" + phase
    previous_ref = put(ctx.runtime.parent / "previous.json", previous)
    put(ctx.runtime / "windows" / window / "authorization.json", dict(
        root_review_approved=True, phase=phase, window_id=window,
        manifest=m.identity(ctx.runtime / "manifest.json"), source=m.identity(m.__file__),
        limits=m.LIMITS, window_limits=m.WINDOWS[phase],
        ledger_before=m.identity(ctx.runtime / "requests.jsonl"), offline_recovery=recovery,
        previous_gate=previous_ref))
    return window


@pytest.mark.parametrize("changed", ["manifest", "pilot"])
def test_previous_gate_cannot_come_from_another_generation_or_pilot(tmp_path, monkeypatch, changed):
    ctx, manifest, recovery, previous = gate_world(tmp_path, monkeypatch)
    if changed == "manifest":
        previous["manifest"] = put(tmp_path / "other_manifest.json", {})
    else:
        previous["pilot_origin"] = "2021-02-22"
    window = write_gate_authorization(ctx, manifest, recovery, previous, "pilot")
    with pytest.raises(ValueError, match="another generation or pilot"):
        m.authorize(ctx, manifest, "pilot", window)


@pytest.mark.parametrize("successes,fields", [(0, 0), (2, 1)])
def test_zero_wire_or_incomplete_replay_cannot_qualify_native_probe(tmp_path, monkeypatch, successes, fields):
    ctx, manifest, recovery, previous = gate_world(tmp_path, monkeypatch)
    previous["phase_native_successes"] = previous["actual_native_successes"] = successes
    previous["window_replay"] = put(tmp_path / "native_replay.json", dict(
        status="passed", checked_new_native_fields=fields,
        ledger_prefix=m.identity(ctx.runtime / "requests.jsonl")))
    window = write_gate_authorization(ctx, manifest, recovery, previous, "pilot")
    with pytest.raises(ValueError, match="Actual native probe"):
        m.authorize(ctx, manifest, "pilot", window)


@pytest.mark.parametrize("stamp", ["2026-12-10T00:00:00", "2026-12-10"])
def test_service_clock_refuses_naive_timestamps(stamp):
    with pytest.raises((ValueError, TypeError)):
        m.utc(stamp)


def test_service_clock_normalizes_explicit_offsets_to_utc():
    assert m.utc("2026-12-09T16:00:00-08:00") == m.utc("2026-12-10T00:00:00Z")
    assert m.utc("2026-12-10T00:00:00Z").utcoffset() == timezone.utc.utcoffset(None)


def test_new_generation_does_not_silently_renew_an_inherited_execution_clock(tmp_path):
    ctx = m.Context(tmp_path / "current")
    ctx.runtime.mkdir()
    old_clock = dict(started_utc="2000-01-01T00:00:00+00:00",
                     deadline_utc="2000-01-02T00:00:00+00:00")
    parent = put(tmp_path / "parent_receipt.json", dict(
        kind="gefs_future_mean_generation_receipt", schema_version=2,
        status="deferred_service", closed=True, deadline=old_clock))
    put(ctx.runtime / "manifest.json", dict(parent_receipt=parent))
    class Store:
        def json(self, path, value):
            return put(path, value)
    clock = m.execution_clock(ctx, Store())
    assert clock == old_clock
    with pytest.raises(m.ExecutionBoundary, match="deadline"):
        m.before_get(ctx, clock)


def test_ancestor_standalone_field_is_replayed_in_a_new_generation(tmp_path, monkeypatch):
    ctx = m.Context(tmp_path / "current")
    ctx.runtime.mkdir()
    task = dict(url="https://example.invalid/declared", origin="2021-02-07", key="declared")
    ancestor = tmp_path / "ancestor"
    ancestor_manifest = put(ancestor / "manifest.json", {})
    payload = ancestor / "native.grib"
    payload.write_bytes(b"retained-native-fixture")
    receipt = put(ancestor / "response.json", {})
    evidence = dict(receipt=receipt, payload=m.identity(payload))
    selected = dict(short_name="SOILW", start=0, end=22)
    decoded = dict(value=.25)
    field = dict(variable="SOILW", range=selected, decoded=decoded, evidence=evidence)
    field_ref = put(ancestor / "cache" / "parent" / "field=SOILW_completion.json",
                    dict(task=task, field=field))
    manifest = dict(tasks=[task], ancestry=[dict(manifest=ancestor_manifest)],
                    cache_roots=[dict(name="ancestor", root=str(ancestor / "cache"), layout="url_sha256")])
    inv = {task["origin"]: dict(objects={task["key"]: {}, task["key"] + ".idx": {}})}
    monkeypatch.setattr(m, "cache_find", lambda *args, **kwargs: (b"index", {}))
    monkeypatch.setattr(m.future, "index_record", lambda *args: dict(ranges=[selected]))
    monkeypatch.setattr(m.future.preflight, "cached_payload",
                        lambda *args, **kwargs: (payload.read_bytes(), evidence))
    monkeypatch.setattr(m, "decode_field", lambda *args, **kwargs: dict(decoded=decoded))
    fields = m.validate_single_fields(ctx, manifest, inv)
    assert fields == {(task["url"], "SOILW"): field_ref}


def test_native_probe_proof_counts_new_successes_separately_from_cache_reuse(tmp_path, monkeypatch):
    ctx = m.Context(tmp_path / "current")
    ctx.runtime.mkdir()
    ledger = ctx.runtime / "requests.jsonl"
    ledger.write_bytes(b"")
    baseline = dict(bytes=0, index_bytes=0, observed_bytes=0, request_attempts=0,
                    uncertain_bytes=0, ledger_prefix=m.identity(ledger))
    put(ctx.runtime / "native_baseline.json", baseline)
    url = "https://example.invalid/native"
    events = [dict(event="request", request_id="new", url=url, byte_start=1, byte_end=1, reserved_bytes=1),
              dict(event="body_charge", request_id="new", read_bytes=1),
              dict(event="request_complete", request_id="new", response_body_bytes=1)]
    ledger.write_text("".join(json.dumps(event) + "\n" for event in events))
    refs = {}
    for variable, start in [("SOILW", 0), ("APCP", 1)]:
        refs[(url, variable)] = put(tmp_path / (variable + ".json"), dict(
            task=dict(url=url), field=dict(variable=variable,
                range=dict(start=start, end=start, short_name=variable))))
    manifest = dict(catalogue=put(tmp_path / "catalogue.json", {}))
    monkeypatch.setattr(m.future, "inventories", lambda *args: {})
    monkeypatch.setattr(m, "validate_single_fields", lambda *args, **kwargs: refs)
    proof = m.window_replay_proof(ctx, manifest, {})
    assert proof["checked_new_native_fields"] == 1
    assert proof["ledger_prefix"] == m.identity(ledger)
