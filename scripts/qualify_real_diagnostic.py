#!/usr/bin/env python3
"""Bounded authorized real-data diagnostics; never select a calibration model."""
import argparse
import datetime as dt
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import time

from qualify_precalibration import need, read, ref, checked, write, locked, environment, timestamp, jobs, retained

REPO = Path(__file__).resolve().parents[1]
RETAIN = 4*1024**3
RESERVE = 30*1024**3
ADDRESS = 8*1024**3


def schedule():
    ordered = jobs()
    first = ["N-M-T1", "exAL-M-T1.q50"]
    return sorted(ordered, key=lambda j: (first.index(j["id"]) if j["id"] in first else 2,
                                        ordered.index(j)))


def stage_jobs(campaign, stage):
    need(stage in ("sentinel", "median", "tails", "all"), "UNKNOWN_DIAGNOSTIC_STAGE")
    if stage == "sentinel":
        return [j for j in campaign["jobs"] if j["id"] in campaign["first_stage_job_ids"]]
    probabilities = {None, .5} if stage == "median" else {None, .05, .5, .95}
    return [j for j in campaign["jobs"] if stage == "all" or j["probability"] in probabilities]


def stage_review(root, campaign, stage):
    if stage == "sentinel":
        return
    previous = dict(median="sentinel", tails="median", all="tails")[stage]
    review = read(root/(previous+"_review.json"))
    need(review["kind"] == "bounded_diagnostic_stage_review_v1"
         and review["reviewed_stage"] == previous
         and review["expand_diagnostic_coverage"] is True
         and review["source_adopted"] is False and review["calibration_agreed"] is False,
         "EXPLICIT_STAGE_REVIEW_REQUIRED")
    expected = {j["id"] for j in stage_jobs(campaign, previous)}
    need(set(review["receipts"]) == expected, "EXACT_STAGE_REVIEW_SCOPE")
    for ident, item in review["receipts"].items():
        need(Path(item["path"]).resolve() == (root/"jobs"/ident/"receipt.json").resolve(),
             "STAGE_REVIEW_RECEIPT_PATH")
        checked(item)


def freeze_controller(root):
    # Inference sources stay in their original immutable snapshot. A later
    # orchestration improvement has its own retained code and identity.
    sources = [Path(__file__).resolve(), Path(environment.__code__.co_filename).resolve()]
    identity = "_".join(ref(p)["sha256"][:16] for p in sources)
    target = root/"controller_revisions"/identity
    manifest = target/"manifest.json"
    if manifest.exists():
        for item in read(manifest)["files"]:
            checked(item)
    else:
        target.mkdir(parents=True)
        for path in sources:
            shutil.copyfile(path, target/path.name)
        write(manifest, dict(kind="diagnostic_controller_revision_v1", created_utc=timestamp(),
            files=[ref(target/p.name) for p in sources]), exclusive=True)
    return ref(manifest)


def resources(root):
    need(shutil.disk_usage(root).free >= RESERVE, "DIAGNOSTIC_FREE_RESERVE")
    need(retained(root) <= RETAIN, "DIAGNOSTIC_RETENTION_CAP")


def initialize(root):
    need(not root.exists(), "NEW_DIAGNOSTIC_RUNTIME_REQUIRED")
    root.mkdir(parents=True)
    resources(root)
    for name in ("source", "logs", "jobs", "drivers", "inputs"):
        (root/name).mkdir()
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=REPO).decode().split("\0")
    paths = {p for p in paths if p and Path(p).suffix.lower() in (".r", ".cpp", ".h", ".hpp")
             and (p.startswith(("R/", "scripts/")) or "/" not in p)}
    paths.update(["R/calibration/real_diagnostic.R", "scripts/real_diagnostic_worker.R",
                  "scripts/qualify_real_diagnostic.py", "scripts/qualify_precalibration.py"])
    frozen = []
    for relative in sorted(paths):
        target = root/"source"/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO/relative, target)
        frozen.append(ref(target))
    write(root/"source_snapshot.json", dict(files=frozen, repository=str(REPO),
        original_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
        created_utc=timestamp()), exclusive=True)
    policy = {"UNIV_GAMSIG_MAX_ITER": "150", "UNIV_GAMSIG_MIN_TOTAL_ITERS": "10",
        "DISC_GAMSIG_MAX_ITER": "150", "DISC_GAMSIG_MIN_TOTAL_ITERS": "10",
        "DISC_GAMSIG_MIN_UPDATE_ITERS": "10", "DISC_GAMSIG_FREEZE_ITERS": "0"}
    write(root/"quantile_policy.json", policy, exclusive=True)
    pointer = read(REPO/"config/current_input_preparation.json")
    campaign = dict(kind="approved_bounded_real_diagnostic_v1", diagnostic_only_archive_use_approved=True,
        structured_exact_candidate_approved=True, authority="Explicit owner answers in this session on 2026-12-15",
        purpose="Numerical qualification only, without fitting to verification or selecting hyperparameters",
        history_start="2010-01-01", origin="2021-01-23", history_rows=4041, feature_recipe="ppt_soil",
        max_iter=150, n_draws=256, lambda_=.97, discount=.9999, c=1, epsilon=365,
        input_release=pointer["numerical_release"], input_pointer=ref(REPO/"config/current_input_preparation.json"),
        quantile_policy=ref(root/"quantile_policy.json"), snapshot=ref(root/"source_snapshot.json"),
        jobs=schedule(), first_stage_job_ids=["N-M-T1", "exAL-M-T1.q50"],
        source_adopted=False, calibration_agreed=False, reference_replacement=False, full_history_fitting=False,
        process_address_space_bytes=ADDRESS, max_retained_bytes=RETAIN, disk_reserve_bytes=RESERVE,
        job_timeout_seconds=7200, campaign_timeout_seconds=24*3600)
    campaign["lambda"] = campaign.pop("lambda_")
    write(root/"campaign.json", campaign, exclusive=True)
    write(root/"state.json", dict(status="INITIALIZED", completed={}, failures=[], stages={},
        source_adopted=False, calibration_agreed=False, updated_utc=timestamp()), exclusive=True)


def verify(root):
    c = read(root/"campaign.json")
    need(c["kind"] == "approved_bounded_real_diagnostic_v1" and c["jobs"] == schedule()
         and c["source_adopted"] is False and c["calibration_agreed"] is False
         and c["full_history_fitting"] is False, "DIAGNOSTIC_CAMPAIGN_CHANGED")
    for key in ("input_release", "input_pointer", "snapshot", "quantile_policy"):
        checked(c[key])
    for item in read(c["snapshot"]["path"])["files"]:
        checked(item)
    return c


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS, ADDRESS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def execute(root, mode, tail, state, deadline=None):
    ident = tail[0] if tail else mode
    log = root/"logs"/(ident+".log")
    measure = root/"logs"/(ident+".resources.txt")
    need(not log.exists(), "PRESERVE_EXISTING_ATTEMPT_USE_NEW_RUNTIME")
    command = ["/usr/bin/time", "-v", "-o", str(measure), "Rscript", "--vanilla",
        str(root/"source/scripts/real_diagnostic_worker.R"), mode, str(root/"source"), str(root), *tail]
    started = time.monotonic()
    with log.open("x") as stream:
        proc = subprocess.Popen(command, cwd=root/"source", env=environment(), stdout=stream,
            stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=limits)
        state.update(active=dict(id=ident, pid=proc.pid, started_utc=timestamp()), status="RUNNING_"+ident)
        write(root/"state.json", state)
        try:
            while proc.poll() is None:
                need(time.monotonic()-started <= 7200, "DIAGNOSTIC_JOB_TIMEOUT")
                need(deadline is None or time.time() <= deadline, "DIAGNOSTIC_CAMPAIGN_TIMEOUT")
                resources(root)
                time.sleep(3)
            need(proc.returncode == 0, "DIAGNOSTIC_WORKER_FAILED: "+str(log))
        except BaseException:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL); proc.wait()
            raise
        finally:
            state.pop("active", None)
            write(root/"state.json", state)
    return dict(elapsed_seconds=time.monotonic()-started, log=ref(log), resources=ref(measure))


def completed(root, job):
    path = root/"jobs"/job["id"]/"receipt.json"
    r = read(path); checked(r["forecast"])
    need(r["status"] == "DIAGNOSTIC_FIT_RETURNED" and r["variant"] == job["variant"]
         and r["probability"] == job["probability"] and r["source_adopted"] is False
         and r["calibration_agreed"] is False and r["production_fitting_qualified"] is False,
         "DIAGNOSTIC_RECEIPT_SCOPE_CHANGED")
    return dict(receipt=ref(path), converged=r["converged"], numerical_status=r["numerical_status"])


def run(root, stage="sentinel"):
    with locked(root/"controller.lock"), locked(root.parent/"model_worker.lock"):
        c = verify(root); state = read(root/"state.json"); began = time.monotonic()
        created = read(c["snapshot"]["path"])["created_utc"]
        deadline = dt.datetime.fromisoformat(created).timestamp()+c["campaign_timeout_seconds"]
        try:
            stage_review(root, c, stage)
            control_ref = freeze_controller(root)
            revisions = state.setdefault("controller_revisions", [])
            if control_ref not in revisions:
                revisions.append(control_ref)
            write(root/"state.json", state)
            if "prepare" not in state["stages"]:
                need(time.time() < deadline, "DIAGNOSTIC_CAMPAIGN_TIMEOUT")
                state["stages"]["prepare"] = execute(root, "prepare", [], state, deadline)
                state["input_files"] = [ref(p) for p in sorted((root/"inputs").rglob("*")) if p.is_file()]
                state["input_files"].append(ref(root/"input.rds"))
                write(root/"state.json", state)
            for item in state["input_files"]:
                checked(item)
            selected = stage_jobs(c, stage)
            for job in selected:
                need(time.monotonic()-began < c["campaign_timeout_seconds"], "DIAGNOSTIC_CAMPAIGN_TIMEOUT")
                if job["id"] in state["completed"]:
                    checked(state["completed"][job["id"]]["receipt"])
                    completed(root, job)
                    continue
                verify(root)
                # An interruption after the durable worker receipt can be recovered
                # without rerunning a solver. Incomplete attempts are never deleted.
                if not (root/"jobs"/job["id"]/"receipt.json").exists():
                    need(time.time() < deadline, "DIAGNOSTIC_CAMPAIGN_TIMEOUT")
                    execution = execute(root, "fit", [job["id"], job["variant"],
                        "none" if job["probability"] is None else str(job["probability"])], state, deadline)
                else:
                    execution = dict(recovered_without_refit=True)
                state["completed"][job["id"]] = dict(**completed(root, job), execution=execution)
                state.update(updated_utc=timestamp(), status="RETURNED_"+job["id"])
                write(root/"state.json", state)
            state["status"] = stage.upper()+"_DIAGNOSTIC_FITS_RETURNED_REVIEW_REQUIRED"
            write(root/"state.json", state)
        except BaseException as error:
            state.update(status="STOPPED_FOR_DIAGNOSIS", updated_utc=timestamp())
            state["failures"].append(dict(utc=timestamp(), error=str(error)))
            write(root/"state.json", state)
            raise


def status(root):
    campaign = verify(root); state = read(root/"state.json")
    by_id = {j["id"]: j for j in campaign["jobs"]}
    need(set(state["completed"]) <= set(by_id), "UNREGISTERED_DIAGNOSTIC_RESULT")
    for ident, result in state["completed"].items():
        checked(result["receipt"])
        completed(root, by_id[ident])
    for revision in state.get("controller_revisions", []):
        for item in read(checked(revision)["path"])["files"]:
            checked(item)
    return dict(status=state["status"], completed=len(state["completed"]), total=45,
        remaining=45-len(state["completed"]), numerical_criteria_satisfied=sum(
            bool(x["converged"]) for x in state["completed"].values()), active=state.get("active"),
        failures=state["failures"], source_adopted=False, calibration_agreed=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["init", "run", "status"])
    p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--stage", choices=["sentinel", "median", "tails", "all"], default="sentinel")
    a = p.parse_args()
    if a.action == "init": initialize(a.runtime)
    elif a.action == "run": run(a.runtime, a.stage)
    else:
        import json
        print(json.dumps(status(a.runtime), indent=2))
