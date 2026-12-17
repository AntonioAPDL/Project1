#!/usr/bin/env python3
"""Finite concurrent numerical diagnostics; hold before any statistical calibration."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

from qualify_precalibration import need, read, ref, checked, write, locked, environment, timestamp, jobs, retained

REPO = Path(__file__).resolve().parents[1]
PILOTS = ("exAL-U-T1.q05", "AL-M-T1.q05", "exAL-M-T1.q05")
ADDRESS = 8 * 1024**3
RESERVE = 30 * 1024**3
RETAIN = 10 * 1024**3
TOLERANCES = dict(mean_sd_rms=1e-4, mean_sd_max=1e-3, covariance_relative_max=1e-4,
                  sigma_relative=1e-4, gamma_scaled=1e-4,
                  consumed_factor_moments=1e-4, latent_relative=1e-3)


def scope(c):
    need(c["kind"] == "approved_quantile_iteration_diagnostic_v2"
         and c["origin"] == "2021-01-23" and c["history_start"] == "2010-01-01"
         and c["history_rows"] == 4041 and c["max_iter"] == 300
         and c["pilot_workers"] == 3 and c["expansion_workers"] <= 6
         and c["jobs"] == [j for j in jobs() if j["probability"] is not None], "ITERATION_SCOPE_CHANGED")
    for key in ("source_adopted", "calibration_agreed", "reference_replacement", "full_history_fitting"):
        need(c[key] is False, "ITERATION_SCOPE_PROMOTED: " + key)
    for key in ("diagnostic_only_archive_use_approved", "structured_exact_candidate_approved",
                "iteration_observability_approved", "one_sweep_witness_approved"):
        need(c[key] is True, "ITERATION_APPROVAL_MISSING: " + key)


def verify(root):
    c = read(root/"campaign.json"); scope(c)
    for key in ("input_release", "input_pointer", "snapshot", "quantile_policy", "iteration_policy",
                "old_campaign", "fixture_proof"):
        checked(c[key])
    for item in read(c["snapshot"]["path"])["files"]:
        checked(item)
    policy = read(c["iteration_policy"]["path"])
    need(policy == dict(mode="scaled_map_v1", minimum_sweeps=10, consecutive=5,
                        tolerances=TOLERANCES), "NUMERICAL_POLICY_CHANGED_AFTER_DECLARATION")
    for r in read(c["fixture_proof"]["path"])["receipts"]:
        checked(r)
    return c


def fixture_proof(directory):
    receipts = []
    for v in ("exAL-U-T1", "AL-M-T1", "exAL-M-T1"):
        paths = [directory/f"{v}_{n}"/"receipt.json" for n in (4, 5)]
        a, b = map(read, paths)
        for x in (a,b):
            for item in x["diagnostic_code"]: checked(item)
        need(a["status"] == b["status"] == "PASS_OBSERVER_FIXTURE"
             and a["exact_old_forecast_parity"] is True
             and a["witness"]["original_unchanged"] is True
             and a["witness"]["accepted_fit_replaced"] is False
             and a["witness"]["witness_state_digest"] == b["state_digest"],
             "COPIED_SWEEP_NOT_EQUIVALENT_TO_INDEPENDENT_FIFTH_SWEEP: " + v)
        receipts.extend(map(ref, paths))
    return dict(kind="quantile_iteration_exact_fixture_proof_v1", receipts=receipts,
                old_forecast_and_endpoint_parity=True, independent_fifth_sweep_parity=True,
                created_utc=timestamp())


def initialize(root, old, fixtures):
    need(not root.exists(), "PRESERVE_PRIOR_ATTEMPTS_USE_NEW_RUNTIME")
    proof = fixture_proof(fixtures)
    prior = read(old/"campaign.json")
    need(read(old/"state.json").get("active") is None, "OLD_DIAGNOSTIC_STILL_ACTIVE")
    for k in ("input_release", "input_pointer", "snapshot"):
        checked(prior[k])
    root.mkdir(parents=True)
    for name in ("source", "logs", "jobs", "drivers", "inputs", "reviews"):
        (root/name).mkdir()
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=REPO).decode().split("\0")
    paths = {p for p in paths if p and Path(p).suffix.lower() in (".r", ".cpp", ".h", ".hpp")
             and (p.startswith(("R/", "scripts/")) or "/" not in p)}
    paths.update(("R/calibration/quantile_iteration_monitor.R", "scripts/qualify_quantile_iteration.py",
                  "scripts/qualify_precalibration.py", "scripts/report_real_diagnostic.R"))
    frozen = []
    for p in sorted(paths):
        target = root/"source"/p; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO/p, target); frozen.append(ref(target))
    write(root/"source_snapshot.json", dict(files=frozen, repository=str(REPO),
        original_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
        created_utc=timestamp(), note="Exact file identities include uncommitted diagnostic additions"), exclusive=True)
    write(root/"fixture_proof.json", proof, exclusive=True)
    policy = dict(UNIV_GAMSIG_MAX_ITER="300", UNIV_GAMSIG_MIN_TOTAL_ITERS="10",
        DISC_GAMSIG_MAX_ITER="300", DISC_GAMSIG_MIN_TOTAL_ITERS="10",
        DISC_GAMSIG_MIN_UPDATE_ITERS="10", DISC_GAMSIG_FREEZE_ITERS="0")
    write(root/"quantile_policy.json", policy, exclusive=True)
    write(root/"iteration_policy.json", dict(mode="scaled_map_v1", minimum_sweeps=10,
          consecutive=5, tolerances=TOLERANCES), exclusive=True)
    c = {k: prior[k] for k in ("diagnostic_only_archive_use_approved", "structured_exact_candidate_approved",
        "history_start", "origin", "history_rows", "feature_recipe", "n_draws", "lambda", "discount", "c", "epsilon",
        "input_release", "input_pointer", "source_adopted", "calibration_agreed", "reference_replacement", "full_history_fitting")}
    reused = {v: ref(old/"jobs"/v/"receipt.json") for v in ("N-U-T1", "N-M-T0", "N-M-T1")}
    c.update(kind="approved_quantile_iteration_diagnostic_v2", max_iter=300,
        authority="Owner authorized numerical diagnostic implementation on 2026-12-16; no calibration decision",
        iteration_observability_approved=True, one_sweep_witness_approved=True,
        jobs=[j for j in jobs() if j["probability"] is not None], pilots=list(PILOTS),
        purpose="Implemented-map numerical stability; no posterior-accuracy or forecast-skill assessment",
        pilot_workers=3, expansion_workers=6, process_address_space_bytes=ADDRESS,
        aggregate_memory_reservation_bytes=6*ADDRESS, max_retained_bytes=RETAIN, disk_reserve_bytes=RESERVE,
        job_timeout_seconds=7200, campaign_timeout_seconds=24*3600, copied_witness_extra_sweeps=1,
        quantile_policy=ref(root/"quantile_policy.json"), iteration_policy=ref(root/"iteration_policy.json"),
        snapshot=ref(root/"source_snapshot.json"), fixture_proof=ref(root/"fixture_proof.json"),
        old_campaign=ref(old/"campaign.json"), reused_gaussian=reused,
        previous_quantile_results_reused=False, verification_results_used_for_decisions=False)
    scope(c); write(root/"campaign.json", c, exclusive=True)
    write(root/"state.json", dict(status="INITIALIZED", completed={}, active={}, stages={}, failures=[],
          source_adopted=False, calibration_agreed=False, updated_utc=timestamp()), exclusive=True)


def resources(root, c):
    need(shutil.disk_usage(root).free >= c["disk_reserve_bytes"], "FREE_SPACE_RESERVE")
    need(retained(root) <= c["max_retained_bytes"], "ITERATION_RETENTION_CAP")
    lines = Path("/proc/meminfo").read_text().splitlines()
    available = int(next(x for x in lines if x.startswith("MemAvailable:")).split()[1])*1024
    need(available >= c["aggregate_memory_reservation_bytes"], "INSUFFICIENT_MEMORY_RESERVE")


def spawn(root, mode, tail, label, c):
    resources(root, c)
    path = root/"logs"/(label+".log")
    need(not path.exists(), "INCOMPLETE_ATTEMPT_PRESERVED: " + label)
    measure = root/"logs"/(label+".resources.txt")
    command = ["/usr/bin/time", "-v", "-o", str(measure), "prlimit", "--as="+str(ADDRESS), "--core=0",
        "Rscript", "--vanilla", str(root/"source/scripts/real_diagnostic_worker.R"),
        mode, str(root/"source"), str(root), *map(str, tail)]
    stream = path.open("x")
    try:
        process = subprocess.Popen(command, cwd=root/"source", env=environment(), stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True)
    except BaseException:
        stream.close(); raise
    stream.close()
    return dict(process=process, start=time.monotonic(), started_utc=timestamp(), log=path, measurement=measure)


def stop_all(active):
    for item in active.values():
        p = item["process"]
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
    for item in active.values():
        p = item["process"]
        try: p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL); p.wait()


def returned(root, job):
    p = root/"jobs"/job["id"]/"receipt.json"; r = read(p); checked(r["forecast"])
    need(r["status"] == "DIAGNOSTIC_FIT_RETURNED" and r["variant"] == job["variant"]
         and r["probability"] == job["probability"] and r["source_adopted"] is False
         and r["calibration_agreed"] is False and r["production_fitting_qualified"] is False,
         "WORKER_RECEIPT_SCOPE_CHANGED")
    return dict(receipt=ref(p), converged=r["converged"], numerical_status=r["numerical_status"])


def gaussian_reuse(c):
    completed = {}
    for ident, item in c["reused_gaussian"].items():
        checked(item); r = read(item["path"]); checked(r["forecast"])
        need(r["variant"] == ident and ident.startswith("N-") and r["probability"] is None
             and r["converged"] is True and r["source_adopted"] is False
             and r["calibration_agreed"] is False and r["production_fitting_qualified"] is False,
             "GAUSSIAN_REUSE_NOT_QUALIFIED")
        completed[ident] = dict(receipt=item, converged=True,
            numerical_status=r["numerical_status"], reused_without_refit=True)
    return completed


def pool(root, c, state, selected, width, deadline):
    active = {}; queue = [j for j in selected if j["id"] not in state["completed"]]
    def persist():
        state["active"] = {k: dict(pid=v["process"].pid, started_utc=v["started_utc"])
                           for k, v in active.items()}
        state["updated_utc"] = timestamp(); write(root/"state.json", state)
    try:
        while queue or active:
            need(time.time() < deadline, "CAMPAIGN_DEADLINE")
            resources(root, c)
            while queue and len(active) < width:
                job = queue.pop(0)
                # Durable receipts can be recovered; incomplete attempts cannot be silently retried.
                if (root/"jobs"/job["id"]/"receipt.json").exists():
                    state["completed"][job["id"]] = dict(**returned(root, job), recovered_without_refit=True)
                    persist(); continue
                active[job["id"]] = spawn(root, "fit", [job["id"], job["variant"], job["probability"]], job["id"], c)
                active[job["id"]]["job"] = job; persist()
            for ident, item in list(active.items()):
                p = item["process"]
                need(time.monotonic()-item["start"] <= c.get("job_timeouts", {}).get(ident, c["job_timeout_seconds"]), "JOB_TIMEOUT: " + ident)
                if p.poll() is None: continue
                need(p.returncode == 0, "WORKER_FAILED: " + str(item["log"]))
                state["completed"][ident] = dict(**returned(root, item["job"]), execution=dict(
                    elapsed_seconds=time.monotonic()-item["start"], log=ref(item["log"]), resources=ref(item["measurement"])))
                del active[ident]; persist()
            time.sleep(3)
    finally:
        stop_all(active); state["active"] = {}; write(root/"state.json", state)


def gate(report, ids):
    for key in ("source_adopted", "calibration_agreed", "production_fitting_qualified",
                "forecast_skill_evaluated", "verification_outcomes_read"):
        need(report[key] is False, "REVIEW_SCOPE_CHANGED")
    need(set(ids) <= set(report["reviews"]), "MISSING_DIAGNOSTIC_REVIEW")
    reasons = []
    for ident in ids:
        x = report["reviews"][ident]
        for key in ("forecast_finite", "inverse_transform_finite", "covariance_check_passed",
                    "observed_stopping_criteria_satisfied", "factor_quadrature_accepted", "copied_sweep_check_passed"):
            if x.get(key) is not True: reasons.append(ident+":"+key)
        if x["warning_count"]: reasons.append(ident+":warnings")
    return dict(expand=not reasons, hold_reasons=reasons, verification_used=False,
                interpretation="Prespecified implemented-map stability, not posterior accuracy or statistical calibration")


def report(root, label):
    output = root/"reviews"/label
    need(not output.exists(), "REPORT_ALREADY_EXISTS")
    with (root/"logs"/(label+".log")).open("x") as stream:
        subprocess.run(["Rscript", "--vanilla", str(root/"source/scripts/report_real_diagnostic.R"),
                        str(root/"source"), str(root), str(output)], check=True, timeout=600,
                       env=environment(), stdout=stream, stderr=subprocess.STDOUT)
    return read(output/"report.json")


def run(root):
    def interrupted(sig, frame): raise RuntimeError("SUPERVISOR_SIGNAL: " + str(sig))
    signal.signal(signal.SIGTERM, interrupted); signal.signal(signal.SIGINT, interrupted)
    with locked(root/"controller.lock"), locked(root.parent/"model_worker.lock"):
        c = verify(root); state = read(root/"state.json")
        need(not state["active"] and not state["failures"], "REVIEW_PREVIOUS_ATTEMPT_BEFORE_RESUMING")
        deadline = dt.datetime.fromisoformat(read(c["snapshot"]["path"])["created_utc"]).timestamp()+c["campaign_timeout_seconds"]
        try:
            if "prepare" not in state["stages"]:
                task = spawn(root, "prepare", [], "prepare", c)
                try:
                    task["process"].wait(timeout=min(600, max(1, deadline-time.time())))
                    need(task["process"].returncode == 0, "INPUT_PREPARATION_FAILED")
                finally: stop_all(dict(prepare=task))
                old = Path(c["old_campaign"]["path"]).parent
                need(ref(root/"input.rds")["sha256"] == ref(old/"input.rds")["sha256"],
                     "SHARED_INPUT_NOT_BYTE_IDENTICAL_TO_PRIOR_DIAGNOSTIC")
                state["completed"].update(gaussian_reuse(c))
                state["input_files"] = [ref(p) for p in sorted((root/"inputs").rglob("*")) if p.is_file()]
                state["input_files"].append(ref(root/"input.rds"))
                state["stages"]["prepare"] = dict(input_byte_parity=True, gaussian_refits=0)
                write(root/"state.json", state)
            for item in state["input_files"]: checked(item)
            if "startup_review" not in state["stages"]:
                initial=report(root,"startup")
                need(set(initial["reviews"])==set(c["reused_gaussian"]),"GAUSSIAN_REUSE_REVIEW_SCOPE")
                state["stages"]["startup_review"] = dict(report=ref(root/"reviews/startup/report.json"))
                write(root/"state.json", state)
            pilots = [j for j in c["jobs"] if j["id"] in PILOTS]
            state["status"] = "PILOTS_RUNNING"; write(root/"state.json", state)
            pool(root, c, state, pilots, c["pilot_workers"], deadline)
            review = report(root, "pilots"); decision = gate(review, PILOTS)
            write(root/"pilot_decision.json", dict(**decision, report=ref(root/"reviews/pilots/report.json")), exclusive=True)
            state["stages"]["pilots"] = decision
            if not decision["expand"]:
                state["status"] = "HELD_FOR_NUMERICAL_REVIEW"
            else:
                verify(root)
                state["status"] = "FULL_QUANTILE_DIAGNOSTIC_RUNNING"; write(root/"state.json", state)
                pool(root, c, state, c["jobs"], c["expansion_workers"], deadline)
                review = report(root, "complete"); decision = gate(review, [j["id"] for j in c["jobs"]])
                write(root/"completion_decision.json", dict(**decision, report=ref(root/"reviews/complete/report.json")), exclusive=True)
                state["stages"]["complete"] = decision
                state["status"] = "NUMERICAL_DIAGNOSTICS_RETURNED_REVIEW_REQUIRED" if decision["expand"] else "HELD_FOR_NUMERICAL_REVIEW"
            state["updated_utc"] = timestamp(); write(root/"state.json", state)
        except BaseException as error:
            state.update(status="STOPPED_FOR_DIAGNOSIS", active={}, updated_utc=timestamp())
            state["failures"].append(dict(utc=timestamp(), error=str(error)))
            write(root/"state.json", state); raise


def status(root):
    c = verify(root); s = read(root/"state.json")
    quantile = {k:v for k,v in s["completed"].items() if not k.startswith("N-")}
    for item in s["completed"].values(): checked(item["receipt"])
    return dict(status=s["status"], quantile_returned=len(quantile), quantile_total=42,
        quantile_remaining=42-len(quantile), scaled_checks_satisfied=sum(x["converged"] for x in quantile.values()),
        gaussian_reused=sum(k.startswith("N-") for k in s["completed"]), active=s["active"],
        failures=s["failures"], retained_bytes=retained(root), source_adopted=False, calibration_agreed=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("init", "run", "status")); p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--old-runtime", type=Path); p.add_argument("--fixtures", type=Path)
    a = p.parse_args()
    if a.action == "init": initialize(a.runtime.resolve(), a.old_runtime.resolve(), a.fixtures.resolve())
    elif a.action == "run": run(a.runtime.resolve())
    else: print(json.dumps(status(a.runtime.resolve()), indent=2))
