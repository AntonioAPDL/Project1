#!/usr/bin/env python3
"""Finite, resumable synthetic qualification. Never fit real data or calibrate."""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import time

REPO = Path(__file__).resolve().parents[1]
VARIANTS = [f"{f}-{s}" for s in ("U-T1", "M-T0", "M-T1") for f in ("N", "AL", "exAL")]
PROBS = [.05, .2, .35, .5, .65, .8, .95]
LIMIT_BYTES = 2 * 1024**3
RESERVE_BYTES = 30 * 1024**3


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text())


def ref(path):
    path = Path(path).resolve(strict=True)
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):
            h.update(block)
    return dict(path=str(path), bytes=path.stat().st_size, sha256=h.hexdigest())


def checked(reference):
    actual = ref(reference["path"])
    need(actual["path"] == reference["path"] and actual["sha256"] == reference["sha256"]
         and ("bytes" not in reference or actual["bytes"] == reference["bytes"]),
         f"CHANGED_REFERENCED_FILE: {reference['path']}")
    return actual


def write(path, value, exclusive=False):
    path = Path(path)
    if exclusive:
        with path.open("x") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    else:
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("w") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)


def timestamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def retained(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file() and not p.is_symlink())


def resources(root):
    need(shutil.disk_usage(root).free >= RESERVE_BYTES, "FREE_SPACE_RESERVE")
    used = retained(root)
    need(used <= LIMIT_BYTES, "QUALIFICATION_RETENTION_CAP")
    return used


@contextlib.contextmanager
def locked(path):
    with Path(path).open("a+") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("CONTROLLER_OR_WORKER_ALREADY_ACTIVE") from error
        yield


def jobs():
    return [dict(id=v if v.startswith("N-") else f"{v}.q{round(p*100):02d}",
                 variant=v, probability=p)
            for v in VARIANTS for p in ([None] if v.startswith("N-") else PROBS)]


def environment():
    env = {k: v for k, v in os.environ.items() if not k.startswith((
        "NDLM_", "UNIV_", "DISC_", "DIRECT_REGRESSION_", "CALIBRATION_",
        "SHARED_QUANTILE_", "QUANTILE_", "MODEL_AUDIT_", "UNIFIED_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1")
    return env


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS, (LIMIT_BYTES, LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def execute(root, repo, mode, tail=(), label=None, timeout=1800, script_override=None):
    label = label or mode
    log = root / "logs" / f"{label}.log"
    measurement = root / "logs" / f"{label}.resources.txt"
    need(not log.exists() and not measurement.exists(), "ATTEMPT_ALREADY_EXISTS")
    command = ["/usr/bin/time", "-v", "-o", str(measurement), "Rscript", "--vanilla",
               str(script_override or repo / "scripts/precalibration_fixture_worker.R"), mode, str(repo), str(root),
               *map(str, tail)]
    started = time.monotonic()
    with log.open("x") as stream:
        proc = subprocess.Popen(command, cwd=repo, env=environment(), stdout=stream,
                                stderr=subprocess.STDOUT, start_new_session=True,
                                preexec_fn=child_limits)
        try:
            while proc.poll() is None:
                need(time.monotonic() - started <= timeout, f"JOB_TIMEOUT: {label}")
                resources(root)
                time.sleep(2)
            need(proc.returncode == 0, f"WORKER_FAILED: {label}; see {log}")
        except BaseException:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
            raise
    return dict(elapsed_seconds=time.monotonic() - started, log=ref(log), resources=ref(measurement))


def verify_sources(root):
    manifest = read(root / "source_snapshot.json")
    for item in manifest["files"]:
        checked(item)
    checked(manifest["original_input_pointer"])
    checked(manifest["calibration_decisions"])
    decisions = read(manifest["calibration_decisions"]["path"])
    need(decisions["calibration_protocol_frozen"] is False if "calibration_protocol_frozen" in decisions
         else decisions.get("fitting_authorized") is False, "CALIBRATION_BOUNDARY_CHANGED")
    return manifest


def initialize(root):
    need(not root.exists(), "USE_A_NEW_RUNTIME_DIRECTORY")
    root.mkdir(parents=True)
    resources(root)
    for directory in ("logs", "jobs", "drivers", "reference_drivers", "fixtures", "source"):
        (root / directory).mkdir()
    # Both procedures compile the same hash-pinned C++ sources. One worker
    # owns this campaign, so the independent R executions can reuse the cache.
    (root / "reference_drivers" / "native_cache").symlink_to(root / "drivers" / "native_cache",
                                                            target_is_directory=True)
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=REPO).decode().split("\0")
    paths = {p for p in tracked if p and Path(p).suffix.lower() in (".r", ".cpp", ".h", ".hpp")
             and (p.startswith(("R/", "scripts/")) or "/" not in p)}
    paths.update(("scripts/prepare_quantile_audit_fixtures.py", "scripts/qualify_precalibration.py",
                  "scripts/precalibration_fixture_worker.R", "R/calibration/precalibration_producer.R"))
    frozen = []
    for relative in sorted(paths):
        target = root / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / relative, target)
        frozen.append(ref(target))
    pointer = read(REPO / "config/current_input_preparation.json")
    snapshot = dict(kind="precalibration_source_snapshot_v1", files=frozen,
                    original_input_pointer=ref(REPO / "config/current_input_preparation.json"),
                    calibration_decisions=pointer["calibration_decisions"],
                    original_repository=str(REPO), created_utc=timestamp())
    write(root / "source_snapshot.json", snapshot, exclusive=True)
    write(root / "campaign.json", dict(kind="synthetic_precalibration_qualification_v1",
          baseline_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO,
                                                   text=True).strip(),
          created_utc=timestamp(), jobs=jobs(), source_snapshot=ref(root / "source_snapshot.json"),
          calibration_agreed=False, real_data_fits_authorized=False,
          purpose="Implementation and retention qualification, no statistical selection",
          max_retained_bytes=LIMIT_BYTES, free_reserve_bytes=RESERVE_BYTES,
          process_address_space_bytes=LIMIT_BYTES, per_job_timeout_seconds=1800), exclusive=True)
    write(root / "state.json", dict(status="INITIALIZED", completed={}, stages={}, failures=[],
          real_data_fits=0, calibration_agreed=False, updated_utc=timestamp()), exclusive=True)


def validate_completed(root, job, completed):
    checked(completed["receipt"])
    receipt = read(completed["receipt"]["path"])
    checked(receipt["forecast"])
    need(receipt["status"] == "PASS_SYNTHETIC_WORKER" and receipt["variant"] == job["variant"]
         and receipt["probability"] == job["probability"]
         and receipt["source_adopted"] is False and receipt["production_fitting_qualified"] is False
         and receipt["historical_draws_saved"] is False, "INVALID_COMPLETED_JOB")
    if not job["variant"].startswith("N-"):
        need(receipt["diagnostics"]["factor_quadrature_accepted"] is True, "UNACCEPTED_FACTOR")


def attempt_id(root, ident, retry_failed):
    count = 1
    candidate = ident
    while ((root / "jobs" / candidate).exists() or
           (root / "logs" / (candidate + ".log")).exists()):
        need(retry_failed, f"INCOMPLETE_ATTEMPT_REQUIRES_EXPLICIT_RETRY: {candidate}")
        count += 1
        candidate = f"{ident}.attempt{count:02d}"
    return candidate


def run(root, retry_failed=False, retry_finalization=False):
    with locked(root / "controller.lock"), locked(root.parent / "model_worker.lock"):
        verify_sources(root)
        campaign = read(root / "campaign.json")
        need(campaign["jobs"] == jobs() and campaign["calibration_agreed"] is False
             and campaign["real_data_fits_authorized"] is False, "CAMPAIGN_SCOPE_CHANGED")
        checked(campaign["source_snapshot"])
        repo = root / "source"; state = read(root / "state.json")
        def save(status):
            state.update(status=status, updated_utc=timestamp(), retained_bytes=resources(root))
            write(root / "state.json", state)
        try:
            if "prepare" not in state["stages"]:
                save("PREPARING_SYNTHETIC_FIXTURES")
                state["stages"]["prepare"] = execute(root, repo, "prepare")
                # Bind every generated fixture, including the synthetic guard files.
                state["fixture_files"] = [ref(p) for p in sorted((root / "fixtures").rglob("*")) if p.is_file()]
                save("FIXTURES_PREPARED")
            for item in state["fixture_files"]:
                checked(item)
            for job in campaign["jobs"]:
                ident = job["id"]
                if ident in state["completed"]:
                    validate_completed(root, job, state["completed"][ident])
                    continue
                # Recover the narrow crash window after a successful durable
                # worker receipt but before the controller's checkpoint.
                receipt_path = root / "jobs" / ident / "receipt.json"
                if receipt_path.exists():
                    recovered = dict(receipt=ref(receipt_path), recovered_after_interruption=True)
                    try:
                        validate_completed(root, job, recovered)
                    except json.JSONDecodeError:
                        need(retry_failed, "PARTIAL_RECEIPT_REQUIRES_EXPLICIT_RETRY")
                        state["failures"].append(dict(time_utc=timestamp(),
                            error="Interrupted incomplete receipt retained", receipt=recovered["receipt"]))
                    else:
                        state["completed"][ident] = recovered
                        save("RECOVERED_COMPLETED_SYNTHETIC:" + ident)
                        continue
                actual_id = attempt_id(root, ident, retry_failed)
                save("FITTING_SYNTHETIC:" + actual_id)
                metrics = execute(root, repo, "fit", (actual_id, job["variant"],
                    "none" if job["probability"] is None else job["probability"]), label=actual_id)
                completed = dict(receipt=ref(root / "jobs" / actual_id / "receipt.json"), **metrics)
                validate_completed(root, job, completed)
                state["completed"][ident] = completed
                save("COMPLETED_SYNTHETIC:" + ident)
            # Two-sided tail/median controls span all six quantile routes.
            quantile_variants = [v for v in VARIANTS if not v.startswith("N-")]
            for index, variant in enumerate(quantile_variants):
                probability = (.05, .95, .5)[index % 3]
                ident = f"{variant}.q{round(probability*100):02d}"
                label = "parity_" + ident
                if label not in state["stages"]:
                    save("CHECKING_CAPTURE_PARITY:" + ident)
                    state["stages"][label] = execute(root, repo, "parity",
                        (ident, variant, probability), label=label)
                    state["stages"][label]["receipt"] = ref(root / (label + ".json"))
                    save("CAPTURE_PARITY_COMPLETE:" + ident)
                checked(state["stages"][label]["receipt"])
            if "assemble" not in state["stages"] and (root / "compact").exists():
                need(retry_finalization, "PARTIAL_FINAL_EXPORT_REQUIRES_EXPLICIT_RETRY")
                number = 2
                while (root / f"finalization_r{number:02d}").exists():
                    number += 1
                tag = f"r{number:02d}"
                directory = root / ("finalization_" + tag)
                directory.mkdir()
                script = directory / "precalibration_fixture_worker.R"
                shutil.copyfile(REPO / "scripts/precalibration_fixture_worker.R", script)
                state["finalization_tag"] = tag
                state["finalization_source"] = ref(script)
                save("PREPARED_EXPORT_ONLY_RETRY:" + tag)
            tag = state.get("finalization_tag", "")
            override = state.get("finalization_source")
            if override:
                checked(override)
            for mode in ("assemble", "readback"):
                if mode not in state["stages"]:
                    save(mode.upper())
                    state["stages"][mode] = execute(root, repo, mode,
                        tail=(tag,) if tag else (), label=f"{mode}.{tag}" if tag else mode,
                        script_override=Path(override["path"]) if override else None)
                    if mode == "assemble":
                        state["stages"][mode]["receipt"] = ref(root /
                            (f"assembly.{tag}.json" if tag else "assembly.json"))
                    save(mode.upper() + "_COMPLETE")
            verify_sources(root)
            assembly = read(state["stages"]["assemble"]["receipt"]["path"])
            need(assembly["status"] == "PASS_SYNTHETIC_ALL_NINE" and set(assembly["variants"]) == set(VARIANTS),
                 "ALL_NINE_OUTPUTS_REQUIRED")
            for row in assembly["variants"].values():
                for reference in row["files"]:
                    checked(reference)
            state["assembly"] = state["stages"]["assemble"]["receipt"]
            state["assembly_directory"] = str(root / ("compact_" + tag if tag else "compact"))
            state["new_main_fit_executions"] = 45
            state["new_parity_fit_executions"] = 6
            state["calibration_agreed"] = False
            state["production_fitting_qualified"] = False
            save("PASS_SYNTHETIC_PRECALIBRATION_STOP_BEFORE_CALIBRATION")
        except BaseException as error:
            state["failures"].append(dict(time_utc=timestamp(), error=str(error)))
            state.update(status="STOPPED_REQUIRES_DIAGNOSIS", updated_utc=timestamp())
            write(root / "state.json", state)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "run", "status", "verify"))
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--retry-failed", action="store_true",
                        help="Retain interrupted worker attempts and use a new attempt directory")
    parser.add_argument("--retry-finalization", action="store_true",
                        help="Use a newly frozen exporter and new directory; never refit completed workers")
    args = parser.parse_args(); root = args.runtime.resolve()
    if args.command == "init":
        initialize(root)
    elif args.command == "run":
        run(root, args.retry_failed, args.retry_finalization)
    elif args.command == "verify":
        verify_sources(root)
        state = read(root / "state.json")
        for job in jobs():
            validate_completed(root, job, state["completed"][job["id"]])
        checked(state["assembly"])
        tag = state.get("finalization_tag", "")
        override = state.get("finalization_source")
        if override:
            checked(override)
        execute(root, root / "source", "readback", tail=(tag,) if tag else (),
                script_override=Path(override["path"]) if override else None,
                label="independent_readback_" + dt.datetime.now().strftime("%Y%m%dT%H%M%S"))
    state = read(root / "state.json")
    print(json.dumps(dict(status=state["status"], completed=len(state["completed"]),
                         remaining=45-len(state["completed"]),
                         calibration_agreed=False, real_data_fits=0), indent=2))


if __name__ == "__main__":
    main()
