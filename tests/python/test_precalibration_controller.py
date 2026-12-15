import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

SPEC = importlib.util.spec_from_file_location("precalibration_controller",
    Path(__file__).resolve().parents[2] / "scripts/qualify_precalibration.py")
pc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc)


def test_finite_synthetic_schedule_has_all_nine_and_42_probabilities():
    jobs = pc.jobs()
    assert len(jobs) == 45
    assert len({j["id"] for j in jobs}) == 45
    for variant in pc.VARIANTS:
        selected = [j["probability"] for j in jobs if j["variant"] == variant]
        assert selected == ([None] if variant.startswith("N-") else pc.PROBS)


def test_digest_refuses_corrupted_completed_output(tmp_path):
    result = tmp_path / "result.rds"
    result.write_bytes(b"actual immutable output")
    receipt = dict(status="PASS_SYNTHETIC_WORKER", variant="AL-U-T1", probability=.05,
                   forecast=pc.ref(result), source_adopted=False,
                   production_fitting_qualified=False, historical_draws_saved=False,
                   diagnostics=dict(factor_quadrature_accepted=True))
    path = tmp_path / "receipt.json"
    pc.write(path, receipt, exclusive=True)
    completed = dict(receipt=pc.ref(path))
    job = dict(variant="AL-U-T1", probability=.05)
    pc.validate_completed(tmp_path, job, completed)
    result.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="CHANGED_REFERENCED_FILE"):
        pc.validate_completed(tmp_path, job, completed)


def test_r_style_refs_without_length_preserve_mandatory_hash_check(tmp_path):
    path = tmp_path / "forecast.rds"; path.write_bytes(b"lossless forecast")
    reference = pc.ref(path); del reference["bytes"]
    pc.checked(reference)
    path.write_bytes(b"different forecast")
    with pytest.raises(ValueError, match="CHANGED_REFERENCED_FILE"):
        pc.checked(reference)


@pytest.mark.parametrize("field,value", [("probability", .5), ("source_adopted", True),
    ("production_fitting_qualified", True), ("historical_draws_saved", True)])
def test_success_cannot_promote_scope_or_change_probability(tmp_path, field, value):
    output = tmp_path / "out"
    output.write_text("small forecast")
    receipt = dict(status="PASS_SYNTHETIC_WORKER", variant="N-U-T1", probability=None,
                   forecast=pc.ref(output), source_adopted=False,
                   production_fitting_qualified=False, historical_draws_saved=False)
    receipt[field] = value
    path = tmp_path / "receipt.json"
    pc.write(path, receipt, exclusive=True)
    with pytest.raises(ValueError, match="INVALID_COMPLETED_JOB"):
        pc.validate_completed(tmp_path, dict(variant="N-U-T1", probability=None),
                              dict(receipt=pc.ref(path)))


def test_incomplete_attempt_retained_and_retry_explicit(tmp_path):
    (tmp_path / "jobs" / "AL-U-T1.q05").mkdir(parents=True)
    (tmp_path / "logs").mkdir()
    assert pc.attempt_id(tmp_path, "N-U-T1", False) == "N-U-T1"
    with pytest.raises(ValueError, match="EXPLICIT_RETRY"):
        pc.attempt_id(tmp_path, "AL-U-T1.q05", False)
    assert pc.attempt_id(tmp_path, "AL-U-T1.q05", True) == "AL-U-T1.q05.attempt02"
    assert (tmp_path / "jobs" / "AL-U-T1.q05").exists()


def test_duplicate_controller_refused(tmp_path):
    lock = tmp_path / "controller.lock"
    with pc.locked(lock):
        with pytest.raises(ValueError, match="ALREADY_ACTIVE"):
            with pc.locked(lock):
                pass


def test_low_space_and_excess_retention_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(pc.shutil, "disk_usage", lambda _: type("D", (), {"free": 1})())
    with pytest.raises(ValueError, match="FREE_SPACE_RESERVE"):
        pc.resources(tmp_path)
    monkeypatch.setattr(pc.shutil, "disk_usage", lambda _: type("D", (), {"free": 10**12})())
    monkeypatch.setattr(pc, "retained", lambda _: pc.LIMIT_BYTES + 1)
    with pytest.raises(ValueError, match="RETENTION_CAP"):
        pc.resources(tmp_path)


def test_environment_excludes_ambient_model_settings(monkeypatch):
    monkeypatch.setenv("UNIV_LAMBDA", "0.1")
    monkeypatch.setenv("CALIBRATION_INPUT_SPEC", "/must/not/read")
    monkeypatch.setenv("QUANTILE_FACTOR_SCOPE", "real")
    env = pc.environment()
    assert not any(k in env for k in ("UNIV_LAMBDA", "CALIBRATION_INPUT_SPEC", "QUANTILE_FACTOR_SCOPE"))
    assert env["OPENBLAS_NUM_THREADS"] == env["OMP_NUM_THREADS"] == "1"


def test_exclusive_reports_never_overwrite(tmp_path):
    p = tmp_path / "receipt.json"
    pc.write(p, {"status": "original"}, exclusive=True)
    before = p.read_bytes()
    with pytest.raises(FileExistsError):
        pc.write(p, {"status": "changed"}, exclusive=True)
    assert p.read_bytes() == before


def test_timeout_terminates_worker_process_group(tmp_path, monkeypatch):
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(pc, "resources", lambda _: 0)
    clock = iter((0., 100.))
    monkeypatch.setattr(pc.time, "monotonic", lambda: next(clock))
    class Process:
        pid = 12345
        returncode = None
        def poll(self):
            return None
        def wait(self, timeout=None):
            self.returncode = -15
    process = Process()
    monkeypatch.setattr(pc.subprocess, "Popen", lambda *a, **k: process)
    killed = []
    monkeypatch.setattr(pc.os, "killpg", lambda pid, sig: killed.append((pid, sig)))
    with pytest.raises(ValueError, match="JOB_TIMEOUT"):
        pc.execute(tmp_path, tmp_path, "fit", timeout=1)
    assert killed == [(12345, pc.signal.SIGTERM)]
    assert process.returncode == -15


def test_source_or_decision_changes_refuse_resume(tmp_path):
    code = tmp_path / "source.R"
    pointer = tmp_path / "input_pointer.json"
    decisions = tmp_path / "decisions.json"
    code.write_text("executed source")
    pc.write(pointer, {"input": "frozen"}, exclusive=True)
    pc.write(decisions, {"fitting_authorized": False}, exclusive=True)
    snapshot = dict(files=[pc.ref(code)], original_input_pointer=pc.ref(pointer),
                    calibration_decisions=pc.ref(decisions))
    pc.write(tmp_path / "source_snapshot.json", snapshot, exclusive=True)
    pc.verify_sources(tmp_path)
    code.write_text("changed source")
    with pytest.raises(ValueError, match="CHANGED_REFERENCED_FILE"):
        pc.verify_sources(tmp_path)
    code.write_text("executed source")
    pc.write(decisions, {"fitting_authorized": True})
    snapshot["calibration_decisions"] = pc.ref(decisions)
    pc.write(tmp_path / "source_snapshot.json", snapshot)
    with pytest.raises(ValueError, match="CALIBRATION_BOUNDARY_CHANGED"):
        pc.verify_sources(tmp_path)


@pytest.mark.parametrize("retry", [False, True])
def test_partial_json_receipt_needs_a_new_explicit_attempt(tmp_path, monkeypatch, retry):
    (tmp_path / "jobs/N-U-T1").mkdir(parents=True)
    (tmp_path / "logs").mkdir()
    receipt = tmp_path / "jobs/N-U-T1/receipt.json"
    receipt.write_text('{"interrupted":')
    snapshot = tmp_path / "source_snapshot.json"
    pc.write(snapshot, {}, exclusive=True)
    pc.write(tmp_path / "campaign.json", dict(jobs=pc.jobs(), calibration_agreed=False,
             real_data_fits_authorized=False, source_snapshot=pc.ref(snapshot)), exclusive=True)
    pc.write(tmp_path / "state.json", dict(completed={}, stages={"prepare": {}},
             fixture_files=[], failures=[]), exclusive=True)
    monkeypatch.setattr(pc, "verify_sources", lambda _: {})
    monkeypatch.setattr(pc, "resources", lambda _: 0)
    calls = []
    def stopped_execute(root, repo, mode, tail=(), **kwargs):
        calls.append((mode, tail))
        assert tail[0] == "N-U-T1.attempt02"
        raise ValueError("TEST_STOP_BEFORE_LAUNCH")
    monkeypatch.setattr(pc, "execute", stopped_execute)
    with pytest.raises(ValueError, match="TEST_STOP_BEFORE_LAUNCH" if retry else "EXPLICIT_RETRY"):
        pc.run(tmp_path, retry_failed=retry)
    assert bool(calls) is retry
    assert receipt.read_text() == '{"interrupted":'


@pytest.mark.parametrize("retry", [False, True])
def test_export_failure_recovery_reuses_all_fits(tmp_path, monkeypatch, retry):
    (tmp_path / "compact").mkdir()
    marker = tmp_path / "compact/retained_failed_attempt"
    marker.write_text("preserve")
    snapshot = tmp_path / "source_snapshot.json"
    pc.write(snapshot, {}, exclusive=True)
    pc.write(tmp_path / "campaign.json", dict(jobs=pc.jobs(), calibration_agreed=False,
             real_data_fits_authorized=False, source_snapshot=pc.ref(snapshot)), exclusive=True)
    parities = {"prepare": {}}
    variants = [v for v in pc.VARIANTS if not v.startswith("N-")]
    for i, variant in enumerate(variants):
        p = (.05,.95,.5)[i % 3]
        parities[f"parity_{variant}.q{round(p*100):02d}"] = {"receipt": {}}
    pc.write(tmp_path / "state.json", dict(completed={j["id"]: {} for j in pc.jobs()},
             stages=parities, fixture_files=[], failures=[]), exclusive=True)
    monkeypatch.setattr(pc, "verify_sources", lambda _: {})
    monkeypatch.setattr(pc, "checked", lambda x: x)
    monkeypatch.setattr(pc, "resources", lambda _: 0)
    validated = []
    monkeypatch.setattr(pc, "validate_completed", lambda root,job,done: validated.append(job["id"]))
    calls = []
    def stopped_export(root, repo, mode, tail=(), **kwargs):
        calls.append(mode)
        assert mode == "assemble" and tail == ("r02",)
        assert kwargs["script_override"].exists()
        raise ValueError("TEST_STOP_BEFORE_EXPORT")
    monkeypatch.setattr(pc, "execute", stopped_export)
    with pytest.raises(ValueError, match="TEST_STOP_BEFORE_EXPORT" if retry else "EXPLICIT_RETRY"):
        pc.run(tmp_path, retry_finalization=retry)
    assert len(validated) == 45
    assert calls == (["assemble"] if retry else [])
    assert marker.read_text() == "preserve"
