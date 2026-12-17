#!/usr/bin/env python3
"""Two cap-only cold-start diagnostics. Never release the 39-fit expansion."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

import qualify_quantile_iteration as q

REPO = Path(__file__).resolve().parents[1]
TARGETS = ("exAL-U-T1.q05", "exAL-M-T1.q05")
CAPS = {"exAL-U-T1": 400, "exAL-M-T1": 600}
TIMEOUTS = {TARGETS[0]: 3600, TARGETS[1]: 10800}


def scope(c):
    q.need(c["kind"] == "approved_quantile_cap_extension_v3" and c["max_iter"] == 600
           and c["origin"] == "2021-01-23" and c["history_start"] == "2010-01-01"
           and c["history_rows"] == 4041 and c["route_caps"] == CAPS
           and c["jobs"] == [j for j in q.jobs() if j["id"] in TARGETS]
           and c["worker_count"] == 2 and c["job_timeouts"] == TIMEOUTS
           and c["campaign_timeout_seconds"] == 14400
           and c["expansion_authorized"] is False and c["held_quantile_constituents"]==39
           and c["process_address_space_bytes"]==q.ADDRESS
           and c["aggregate_memory_reservation_bytes"]==2*q.ADDRESS
           and c["disk_reserve_bytes"]==q.RESERVE and c["max_retained_bytes"]==q.RETAIN
           and c["job_timeout_seconds"]==10800, "CAP_EXTENSION_SCOPE_CHANGED")
    q.need(c["lambda"] == .97 and c["discount"] == .9999 and c["c"] == 1
           and c["epsilon"] == 365 and c["n_draws"] == 256
           and c["feature_recipe"] == "ppt_soil", "EXTENSION_SETTINGS_CHANGED")
    for k in ("source_adopted", "calibration_agreed", "reference_replacement", "full_history_fitting",
              "verification_results_used_for_decisions"):
        q.need(c[k] is False, "EXTENSION_SCOPE_PROMOTED: " + k)
    for k in ("diagnostic_only_archive_use_approved", "structured_exact_candidate_approved",
              "iteration_observability_approved", "one_sweep_witness_approved"):
        q.need(c[k] is True, "EXTENSION_APPROVAL_MISSING: " + k)


def fixture_proof(directory):
    receipts = []
    for v in CAPS:
        paths = [directory/f"{v}_{n}"/"receipt.json" for n in (4, 5)]
        a, b = map(q.read, paths)
        for x in (a, b):
            for item in x["diagnostic_code"]: q.checked(item)
        q.need(a["status"] == b["status"] == "PASS_OBSERVER_FIXTURE"
               and a["exact_old_forecast_parity"] is True
               and a["witness"]["original_unchanged"] is True
               and a["witness"]["accepted_fit_replaced"] is False
               and a["witness"]["witness_state_digest"] == b["state_digest"],
               "EXTENSION_FIXTURE_PARITY_FAILED: " + v)
        receipts.extend(map(q.ref, paths))
    return dict(receipts=receipts, common_prefix_and_predictive_rng_parity=True,
                independent_extra_sweep_parity=True, created_utc=q.timestamp())


def policy(cap):
    return dict(UNIV_GAMSIG_MAX_ITER=str(cap), UNIV_GAMSIG_MIN_TOTAL_ITERS="10",
        DISC_GAMSIG_MAX_ITER=str(cap), DISC_GAMSIG_MIN_TOTAL_ITERS="10",
        DISC_GAMSIG_MIN_UPDATE_ITERS="10", DISC_GAMSIG_FREEZE_ITERS="0")


def verify(root):
    c = q.read(root/"campaign.json"); scope(c)
    for key in ("input_release", "input_pointer", "snapshot", "quantile_policy", "iteration_policy",
                "old_campaign", "fixture_proof", "old_review"):
        q.checked(c[key])
    for r in q.read(c["snapshot"]["path"])["files"]: q.checked(r)
    old = Path(c["old_campaign"]["path"]).parent
    prior = q.verify(old)
    q.need(not q.read(old/"state.json")["active"], "PRIOR_CAMPAIGN_ACTIVE")
    q.need(q.read(c["iteration_policy"]["path"]) == q.read(prior["iteration_policy"]["path"]),
           "NUMERICAL_THRESHOLDS_CHANGED")
    for variant, cap in CAPS.items():
        q.checked(c["route_policies"][variant])
        q.need(q.read(c["route_policies"][variant]["path"]) == policy(cap), "ROUTE_POLICY_CHANGED")
    for r in q.read(c["fixture_proof"]["path"])["receipts"]: q.checked(r)
    for ident, item in c["reused_qualified"].items():
        q.checked(item); receipt = q.read(item["path"]); q.checked(receipt["forecast"])
        q.need(receipt["converged"] is True and receipt["source_adopted"] is False
               and receipt["calibration_agreed"] is False, "PRIOR_PASS_NOT_QUALIFIED: " + ident)
    for items in c["prior_evidence"].values():
        for r in items: q.checked(r)
    return c


def initialize(root, old, fixtures):
    q.need(not root.exists(), "PRESERVE_PRIOR_ATTEMPTS_USE_NEW_RUNTIME")
    prior = q.verify(old)
    q.need(not q.read(old/"state.json")["active"], "PRIOR_CAMPAIGN_ACTIVE")
    proof = fixture_proof(fixtures)
    review = q.read(old/"reviews/pilots/report.json")
    q.need(q.gate(review, ["AL-M-T1.q05"])["expand"], "PRIOR_AL_NOT_QUALIFIED")
    root.mkdir(parents=True)
    for name in ("source", "logs", "jobs", "drivers", "inputs", "reviews"):
        (root/name).mkdir()
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=REPO).decode().split("\0")
    paths = {p for p in paths if p and Path(p).suffix.lower() in (".r", ".cpp", ".h", ".hpp")
             and (p.startswith(("R/", "scripts/")) or "/" not in p)}
    paths.update("scripts/"+p for p in ("qualify_quantile_extension.py", "check_quantile_extension.py",
        "qualify_quantile_iteration.py", "qualify_precalibration.py", "report_real_diagnostic.R",
        "check_quantile_extension_predictions.R"))
    frozen = []
    for p in sorted(paths):
        target = root/"source"/p; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO/p, target); frozen.append(q.ref(target))
    q.write(root/"source_snapshot.json", dict(files=frozen, repository=str(REPO),
        original_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO,text=True).strip(),
        created_utc=q.timestamp(), note="Exact identities include the tested cap-extension changes"), exclusive=True)
    q.write(root/"fixture_proof.json", proof, exclusive=True)
    shutil.copyfile(prior["iteration_policy"]["path"], root/"iteration_policy.json")
    q.write(root/"quantile_policy.json", policy(600), exclusive=True)
    policies = {}
    for v, cap in CAPS.items():
        p = root/(v+".policy.json"); q.write(p, policy(cap), exclusive=True); policies[v] = q.ref(p)
    c = {k: prior[k] for k in ("diagnostic_only_archive_use_approved", "structured_exact_candidate_approved",
        "history_start", "origin", "history_rows", "feature_recipe", "n_draws", "lambda", "discount", "c", "epsilon",
        "input_release", "input_pointer", "source_adopted", "calibration_agreed", "reference_replacement", "full_history_fitting")}
    qualified = {k: v["receipt"] for k,v in q.read(old/"state.json")["completed"].items()
                 if k.startswith("N-") or k == "AL-M-T1.q05"}
    evidence = {ident: [q.ref(old/"drivers"/ident/"iteration_metrics.jsonl")] +
        [q.ref(old/"drivers"/ident/f"prediction_{n:04d}.rds") for n in (150,200,300)] for ident in TARGETS}
    c.update(kind="approved_quantile_cap_extension_v3", max_iter=600, route_caps=CAPS,
        route_policies=policies, expansion_authorized=False, held_quantile_constituents=39,
        authority="Owner authorized implementation of the bounded continuation plan on 2026-12-17",
        iteration_observability_approved=True, one_sweep_witness_approved=True,
        jobs=[j for j in q.jobs() if j["id"] in TARGETS], worker_count=2,
        process_address_space_bytes=q.ADDRESS, aggregate_memory_reservation_bytes=2*q.ADDRESS,
        max_retained_bytes=q.RETAIN, disk_reserve_bytes=q.RESERVE,
        job_timeout_seconds=10800, job_timeouts=TIMEOUTS, campaign_timeout_seconds=14400,
        copied_witness_extra_sweeps=1, quantile_policy=q.ref(root/"quantile_policy.json"),
        iteration_policy=q.ref(root/"iteration_policy.json"), snapshot=q.ref(root/"source_snapshot.json"),
        fixture_proof=q.ref(root/"fixture_proof.json"), old_campaign=q.ref(old/"campaign.json"),
        old_review=q.ref(old/"reviews/pilots/report.json"), reused_qualified=qualified,
        prior_evidence=evidence, previous_quantile_results_restarted=False,
        verification_results_used_for_decisions=False)
    scope(c); q.write(root/"campaign.json", c, exclusive=True)
    q.write(root/"state.json", dict(status="INITIALIZED", completed={}, active={}, stages={}, failures=[],
        source_adopted=False, calibration_agreed=False, updated_utc=q.timestamp()), exclusive=True)
    verify(root)


def trace_rows(path):
    # Ignore only an incomplete final line while a worker is writing it.
    return [json.loads(s) for s in path.read_text().splitlines(keepends=True) if s.endswith("\n")]


def prefix_check(root, c, ident):
    path = root/"drivers"/ident/"iteration_metrics.jsonl"
    if not path.exists(): return 0
    old = trace_rows(Path(c["prior_evidence"][ident][0]["path"]))[:300]
    current = trace_rows(path)[:300]
    q.need(len(old) == 300, "PRIOR_TRACE_INCOMPLETE")
    q.need(current == old[:len(current)], "REAL_PREFIX_CHANGED: " + ident)
    return len(current)


def run(root):
    def interrupted(sig, frame): raise RuntimeError("SUPERVISOR_SIGNAL: " + str(sig))
    signal.signal(signal.SIGTERM, interrupted); signal.signal(signal.SIGINT, interrupted)
    with q.locked(root/"controller.lock"), q.locked(root.parent/"model_worker.lock"):
        c = verify(root); state = q.read(root/"state.json")
        q.need(state["status"] == "INITIALIZED", "NO_SILENT_RELAUNCH_OR_DEADLINE_RESET")
        started = q.timestamp(); deadline = time.time()+c["campaign_timeout_seconds"]
        state.update(started_utc=started, deadline_utc=dt.datetime.fromtimestamp(deadline,dt.timezone.utc).isoformat())
        try:
            task = q.spawn(root, "prepare", [], "prepare", c)
            try:
                task["process"].wait(timeout=600)
                q.need(task["process"].returncode == 0, "INPUT_PREPARATION_FAILED")
            finally: q.stop_all(dict(prepare=task))
            old = Path(c["old_campaign"]["path"]).parent
            q.need(q.ref(root/"input.rds")["sha256"] == q.ref(old/"input.rds")["sha256"], "SHARED_INPUT_CHANGED")
            state["input_files"] = [q.ref(p) for p in sorted((root/"inputs").rglob("*")) if p.is_file()]
            state["input_files"].append(q.ref(root/"input.rds"))
            state["stages"]["prepare"] = dict(input_byte_parity=True, qualified_fits_reused=4, reference_refits=0)
            state["status"] = "TARGETED_CAP_EXTENSION_RUNNING"; q.write(root/"state.json", state)
            # Check the common prefix throughout the pool, stopping both workers on a discrepancy.
            ordinary_resources = q.resources
            def monitored_resources(r, configuration):
                ordinary_resources(r, configuration)
                for ident in TARGETS: prefix_check(root, c, ident)
            q.resources = monitored_resources
            try: q.pool(root, c, state, c["jobs"], 2, deadline)
            finally: q.resources = ordinary_resources
            verify(root)
            for item in state["input_files"]:q.checked(item)
            for ident in TARGETS:
                q.need(prefix_check(root,c,ident)==300, "REAL_PREFIX_NOT_COMPLETE")
            parity_log=root/"logs/prediction_parity.log"
            with parity_log.open("x") as stream:
                subprocess.run(["Rscript","--vanilla",str(root/"source/scripts/check_quantile_extension_predictions.R"),
                    str(root)],check=True,timeout=120,env=q.environment(),stdout=stream,stderr=subprocess.STDOUT)
            review = q.report(root, "targeted"); decision = q.gate(review, TARGETS)
            q.write(root/"targeted_decision.json", dict(numerical_checks_passed=decision["expand"],
                expand=False, expansion_authorized=False, hold_reasons=decision["hold_reasons"],
                all_300_trace_rows_exact=True, checkpoint_prediction_parity=q.ref(root/"prediction_parity.json"),
                report=q.ref(root/"reviews/targeted/report.json"), verification_used=False), exclusive=True)
            state["status"] = "TARGETED_NUMERICAL_PASS_REVIEW_REQUIRED" if decision["expand"] else "HELD_FOR_NUMERICAL_REVIEW"
        except BaseException as error:
            state.update(status="STOPPED_FOR_DIAGNOSIS", active={})
            state["failures"].append(dict(utc=q.timestamp(),error=str(error))); raise
        finally:
            state["updated_utc"]=q.timestamp();q.write(root/"state.json",state)


def status(root):
    c=verify(root); s=q.read(root/"state.json")
    for item in s["completed"].values(): q.checked(item["receipt"])
    return dict(status=s["status"],targeted_returned=len(s["completed"]),targeted_total=2,
        targeted_remaining=2-len(s["completed"]),targeted_passed=sum(x["converged"] for x in s["completed"].values()),
        prior_qualified_reused=4,held_unstarted_quantiles=39,active=s["active"],failures=s["failures"],
        retained_bytes=q.retained(root),source_adopted=False,calibration_agreed=False,reference_replacement=False)


def launch(root):
    verify(root)
    q.need(q.read(root/'state.json')['status']=='INITIALIZED' and
           not (root/'supervisor_process.json').exists(), 'NO_SILENT_RELAUNCH_OR_DEADLINE_RESET')
    controller=root/'source/scripts/qualify_quantile_extension.py'
    with (root/'logs/supervisor.log').open('x') as stream:
        child=subprocess.Popen(['python3','-B',str(controller),'run','--runtime',str(root)],
            cwd=root/'source',env=q.environment(),stdin=subprocess.DEVNULL,stdout=stream,
            stderr=subprocess.STDOUT,start_new_session=True)
    q.write(root/'supervisor_process.json',dict(pid=child.pid,frozen_controller=str(controller),
        started_utc=q.timestamp(),launcher_pid=os.getpid()),exclusive=True)
    return dict(supervisor_pid=child.pid,runtime=str(root),log=str(root/'logs/supervisor.log'))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("init","launch","run","status"));p.add_argument("--runtime",type=Path,required=True)
    p.add_argument("--old-runtime",type=Path);p.add_argument("--fixtures",type=Path);a=p.parse_args()
    if a.action=="init": initialize(a.runtime.resolve(),a.old_runtime.resolve(),a.fixtures.resolve())
    elif a.action=="launch":print(json.dumps(launch(a.runtime.resolve()),indent=2))
    elif a.action=="run":run(a.runtime.resolve())
    else:print(json.dumps(status(a.runtime.resolve()),indent=2))
