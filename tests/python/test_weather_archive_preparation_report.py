"""Offline reporting fixtures; synthetic approvals never authorize real work."""
import copy
import csv
import importlib.util
import json
from pathlib import Path
import socket
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("archive_report", ROOT / "scripts/report_weather_archive_preparation.py")
m = importlib.util.module_from_spec(loader)
loader.loader.exec_module(m)
fixture_loader = importlib.util.spec_from_file_location("archive_native_fixtures", ROOT / "tests/python/test_gefs_prior_cycle_preparation.py")
fixtures = importlib.util.module_from_spec(fixture_loader)
fixture_loader.loader.exec_module(fixtures)


class World:
    def __init__(self, base):
        self.runtime = base / "synthetic_runtime"
        self.runtime.mkdir()
        self.spec = json.loads(m.DEFAULT_CONFIG.read_text())
        # Real captures are added to the committed manifest as work completes.
        # Each synthetic world declares its own receipts and starts pending.
        self.spec["body_accounting_receipts"] = []
        self.config = base / "report_configuration.json"
        self.store_config()
        scope_path = self.put("synthetic_scope.json", {"resource_limits": self.spec["limits"]})
        self.put(self.spec["approval"], {"kind": "weather_archive_preparation_user_approval",
            "authority": "user", "authorized": True, "source_adoption_authorized": False,
            "model_fitting_authorized": False, "request_scope": m.identity(scope_path),
            "approval_basis": "SYNTHETIC OFFLINE TEST FIXTURE, not a real user decision"})

    def put(self, relative, record):
        p = self.runtime / relative
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(record) + "\n")
        return p

    def store_config(self):
        self.config.write_text(json.dumps(self.spec) + "\n")

    def add(self, key, record):
        return self.put(self.spec[key], record)

    def report(self):
        return m.compile_report(self.config, self.runtime)

    def completed_inventory(self):
        origins = json.loads((ROOT / "config/calibration_input_preparation_20261207.json").read_text())["origins"]
        self.add("gefs_inventory", {"kind": m.KINDS["gefs_inventory"], "completed_origins": 51,
            "status": "complete", "origins": [{"study_origin": r["date"]} for r in origins]})

    def table(self, name, count):
        p = self.runtime / "pilot_tables" / (name + ".csv")
        p.parent.mkdir(exist_ok=True)
        if not hasattr(self, "_tables"):
            native = fixtures.native_rows()
            members = fixtures.mod.prior.aggregate_daily(native, fixtures.ORIGIN)
            self._tables = {"native_points": native, "daily_members": members,
                            "daily_means": fixtures.mod.prior.member_means(members, fixtures.ORIGIN)}
        rows = self._tables[name][:count]
        with p.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return m.identity(p)

    def completed_pilot(self):
        self.add("gefs_pilot", {"kind": m.KINDS["gefs_pilot"], "study_origin": "2021-01-23",
            "status": "complete", "complete_28_day_path": True, "all31_means_qualified": True,
            "completed_tasks": 3472, "native_rows": 6944, "weather_issue_date": "2021-01-22",
            "time_contract": fixtures.mod.prior.CONTRACT,
            **{k: self.table(k, n) for k, n in (("native_points", 6944), ("daily_members", 868), ("daily_means", 28))}})

    def completed_replay(self):
        pilot_path = self.runtime / self.spec["gefs_pilot"]
        pilot = json.loads(pilot_path.read_text())
        inventory = self.put(str(pilot_path.parent.relative_to(self.runtime) / "inventory_binding.json"), {"synthetic": True})
        freeze = self.put(str(pilot_path.parent.parent.relative_to(self.runtime) / "source_freeze.json"), {"synthetic": True})
        self.add("gefs_replay", {"kind": m.KINDS["gefs_replay"], "status": "verified",
            "study_origin": pilot["study_origin"], "time_contract": pilot["time_contract"],
            "native_rows_redecoded": 6944, "daily_members_reproduced": 868,
            "daily_means_reproduced": 28, "network_requests": 0,
            "bindings": {"pilot_receipt": m.identity(pilot_path),
                         **{k: pilot[k] for k in ("native_points", "daily_members", "daily_means")},
                         "inventory_binding": m.identity(inventory), "source_freeze": m.identity(freeze)}})


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def test_missing_evidence_is_pending_and_never_a_ready_release(world):
    r = world.report()
    assert r["status"]["gefs_complete_28_day_paths"] == 0
    assert r["status"]["gefs_paths_remaining_for_all51"] == 51
    assert not r["status"]["production_ready"]
    assert not r["resources"]["body_accounting_complete"]


def test_two_original_samples_and_complete_metadata_do_not_complete_history(world):
    world.add("nldas_report", {"kind": m.KINDS["nldas_report"], "native_fora_samples_recovered": 2,
        "native_noah_samples_recovered": 0, "full_history_pair_recovered": False})
    world.add("era5_inventory", {"kind": m.KINDS["era5_inventory"], "summary": {
        "listed_files": 1345, "dated_listing_coverage_complete": True,
        "historical_edition_identity_proven": False}})
    r = world.report()["status"]
    assert r["original_fora_samples_recovered"] == 2
    assert r["era5_dated_listing_coverage_complete"]
    assert not r["complete_original_historical_pair_recovered"]
    assert not r["era5_original_edition_identity_proven"]
    assert not r["new_model_input_release_complete"]


def test_51_inventories_do_not_imply_51_numerical_forecast_paths(world):
    world.completed_inventory()
    r = world.report()["status"]
    assert r["gefs_inventory_complete"]
    assert r["gefs_origins_inventoried"] == 51
    assert r["gefs_complete_28_day_paths"] == 0


def test_one_complete_pilot_and_replay_leave_fifty_paths_and_source_decision(world):
    world.completed_inventory()
    world.completed_pilot()
    world.completed_replay()
    r = world.report()
    assert r["status"]["gefs_complete_28_day_paths"] == 1
    assert r["status"]["gefs_paths_remaining_for_all51"] == 50
    assert r["status"]["gefs_offline_replay_verified"]
    assert not r["status"]["source_recipe_adopted"]
    assert "1/51" in m.render(r)


@pytest.mark.parametrize("change", ["tamper", "missing_member", "wrong_origin", "wrong_count"])
def test_pilot_identity_and_scope_are_checked(world, change):
    world.completed_pilot()
    p = world.runtime / world.spec["gefs_pilot"]
    record = json.loads(p.read_text())
    if change == "tamper":
        Path(record["daily_means"]["path"]).write_text("tampered\n")
    elif change == "missing_member":
        record["daily_members"] = world.table("daily_members", 840)
    elif change == "wrong_origin":
        record["study_origin"] = "2021-02-07"
    else:
        record["completed_tasks"] = 3471
    p.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        world.report()


def test_conservative_body_charges_include_failed_capture_bytes(world):
    path = world.spec["retained_roots"][0] + "/failed/receipt.json"
    world.put(path, {"response_bytes_read": 10, "body_budget_charged_bytes": 100})
    world.spec["body_accounting_receipts"] = [{"path": path,
        "observed_key": "response_bytes_read", "charged_key": "body_budget_charged_bytes"}]
    world.store_config()
    r = world.report()["resources"]
    assert r["observed_source_body_bytes"] == 10
    assert r["charged_source_body_bytes"] == 100
    assert r["body_accounting_complete"]


@pytest.mark.parametrize("change", ["duplicate", "undercharge", "over_cap", "scope_tamper"])
def test_accounting_cannot_be_reset_or_expanded(world, change):
    world.put("capture.json", {"observed": 10, "charged": 100})
    row = {"path": "capture.json", "observed_key": "observed", "charged_key": "charged"}
    world.spec["body_accounting_receipts"] = [row]
    if change == "duplicate":
        world.spec["body_accounting_receipts"].append(copy.deepcopy(row))
    elif change == "undercharge":
        world.put("capture.json", {"observed": 11, "charged": 10})
    elif change == "over_cap":
        world.put("capture.json", {"observed": 10, "charged": 1500000001})
    else:
        (world.runtime / "synthetic_scope.json").write_text("{}")
    world.store_config()
    with pytest.raises(ValueError):
        world.report()


@pytest.mark.parametrize("key,value", [("source_recipe_adopted", True), ("model_fits_started", 1),
                                      ("model_fits_started", False)])
def test_report_refuses_to_conceal_unapproved_scientific_actions(world, key, value):
    world.add("gefs_replay", {"kind": m.KINDS["gefs_replay"], key: value})
    with pytest.raises(ValueError):
        world.report()


def test_changed_kind_duplicated_origins_and_production_claims_are_refused(world):
    world.add("gefs_inventory", {"kind": "unrelated"})
    with pytest.raises(ValueError): world.report()
    world.add("gefs_inventory", {"kind": m.KINDS["gefs_inventory"], "completed_origins": 2,
        "origins": [{"study_origin": "2021-01-23"}] * 2})
    with pytest.raises(ValueError): world.report()
    (world.runtime / world.spec["gefs_inventory"]).unlink()
    world.add("production_readiness", {"production_ready": True})
    with pytest.raises(ValueError): world.report()


@pytest.mark.parametrize("relative", ["../escape", "/tmp/escape", "a\\escape"])
def test_runtime_paths_are_bounded(world, relative):
    world.spec["nldas_report"] = relative
    world.store_config()
    with pytest.raises(ValueError): world.report()


def test_report_is_read_only_and_offline(world, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Report must not request data or execute a process")
    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    before = {p: p.read_bytes() for p in world.runtime.rglob("*") if p.is_file()}
    world.report()
    assert before == {p: p.read_bytes() for p in world.runtime.rglob("*") if p.is_file()}


def test_ambiguous_json_is_refused():
    with pytest.raises(ValueError): m.parse_json('{"a":1,"a":2}')
    with pytest.raises(ValueError): m.parse_json('{"a":NaN}')


@pytest.mark.parametrize("kind", ["duplicate_day", "duplicate_member", "bad_mean", "wrong_native_unit"])
def test_correct_row_counts_cannot_conceal_bad_pilot_quantities(world, kind):
    world.completed_pilot()
    receipt_path = world.runtime / world.spec["gefs_pilot"]
    pilot = json.loads(receipt_path.read_text())
    key = {"duplicate_day": "daily_means", "duplicate_member": "daily_members",
           "bad_mean": "daily_means", "wrong_native_unit": "native_points"}[kind]
    path = Path(pilot[key]["path"])
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if kind == "duplicate_day": rows[-1] = rows[0].copy()
    elif kind == "duplicate_member": rows[1]["member"] = rows[0]["member"]
    elif kind == "bad_mean": rows[0]["ppt_mm"] = str(float(rows[0]["ppt_mm"]) + 1)
    else: rows[0]["units"] = "mm/day"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    pilot[key] = m.identity(path)
    receipt_path.write_text(json.dumps(pilot))
    with pytest.raises(ValueError): world.report()


@pytest.mark.parametrize("change", ["wrong_origin", "stale_binding", "missing_binding", "wrong_count"])
def test_replay_requires_exact_current_pilot_binding(world, change):
    world.completed_pilot(); world.completed_replay()
    p = world.runtime / world.spec["gefs_replay"]
    replay = json.loads(p.read_text())
    if change == "wrong_origin": replay["study_origin"] = "2021-02-07"
    elif change == "stale_binding": replay["bindings"]["pilot_receipt"]["sha256"] = "0"*64
    elif change == "missing_binding": replay.pop("bindings")
    else: replay["daily_members_reproduced"] = 840
    p.write_text(json.dumps(replay))
    if change == "missing_binding":
        assert world.report()["status"]["gefs_offline_replay_verified"] is False
    else:
        with pytest.raises(ValueError): world.report()


def test_partial_accounting_is_not_complete_and_lists_missing_captures(world):
    prefix = world.spec["retained_roots"][0]
    a = prefix + "/first/receipt.json"
    b = prefix + "/second/receipt.json"
    for path in (a,b):
        world.put(path, {"response_bytes_read": 10, "body_budget_charged_bytes": 100})
    world.spec["body_accounting_receipts"] = [{"path": a,
        "observed_key": "response_bytes_read", "charged_key": "body_budget_charged_bytes"}]
    world.store_config()
    report = world.report()["resources"]
    assert report["body_accounting_complete"] is False
    assert report["missing_accounting_receipts"] == [str((world.runtime/b).resolve())]
    assert report["observed_source_body_bytes"] == 20
    assert report["charged_source_body_bytes"] == 200
