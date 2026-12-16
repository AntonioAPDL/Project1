#!/usr/bin/env python3
"""Finite numerical diagnostic stages; hold on failures, caps or bad moments."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

import qualify_real_diagnostic as q

STAGES = ("sentinel", "median", "tails", "all")
REPO = Path(__file__).resolve().parents[1]


def prepare(root):
    q.verify(root)
    target = root/"supervisor_source"
    q.need(not target.exists(), "PRESERVE_EXISTING_SUPERVISOR_SOURCE")
    shutil.copytree(root/"source", target)
    # The fit workers continue using their original frozen source directory.
    # This second snapshot contains orchestration and read-only report changes.
    for relative in ("scripts/qualify_real_diagnostic.py", "scripts/qualify_precalibration.py",
                     "scripts/supervise_real_diagnostic.py", "scripts/report_real_diagnostic.R",
                     "scripts/check_real_diagnostic_synthetic_parity.R",
                     "R/calibration/real_diagnostic_report.R"):
        shutil.copyfile(REPO/relative, target/relative)
    files = [q.ref(p) for p in sorted(target.rglob("*")) if p.is_file()]
    q.write(root/"supervisor_setup.json",dict(kind="bounded_diagnostic_supervisor_v1",
        files=files,stages=list(STAGES),source_adopted=False,calibration_agreed=False,
        forecast_performance_used_for_expansion=False,created_utc=q.timestamp(),
        synthetic_reference_receipt=q.ref(root.parent/"precalibration_qualification_20261215_r01/jobs/exAL-M-T1.q50/receipt.json")),
        exclusive=True)
    q.resources(root)


def decision(report, ids):
    q.need(report["source_adopted"] is False and report["calibration_agreed"] is False
           and report["production_fitting_qualified"] is False
           and report["forecast_skill_evaluated"] is False
           and report["verification_outcomes_read"] is False,"REVIEW_SCOPE_CHANGED")
    q.need(set(ids)<=set(report["reviews"]),"MISSING_STAGE_REVIEW_RESULTS")
    reasons = []
    for ident in ids:
        item = report["reviews"][ident]
        for field in ("forecast_finite", "inverse_transform_finite", "covariance_check_passed",
                      "observed_stopping_criteria_satisfied"):
            if item[field] is not True:
                reasons.append(ident+":"+field)
        if not ident.startswith("N-") and item["factor_quadrature_accepted"] is not True:
            reasons.append(ident+":factor_quadrature_not_accepted")
        if item["warning_count"]:
            reasons.append(ident+":warnings_require_review")
    return dict(expand_diagnostic_coverage=not reasons,hold_reasons=reasons,
        interpretation="Existing stopping criteria and finite numerical outputs only; no posterior-accuracy or skill claim")


def log(**fields):
    print(json.dumps(dict(utc=q.timestamp(),**fields)),flush=True)


def interrupted(signum, frame):
    raise SystemExit("Diagnostic supervisor signal "+str(signum))


def supervise(root):
    signal.signal(signal.SIGTERM,interrupted)
    signal.signal(signal.SIGINT,interrupted)
    with q.locked(root/"supervisor.lock"):
        setup = q.read(root/"supervisor_setup.json")
        q.need(setup["kind"]=="bounded_diagnostic_supervisor_v1" and setup["stages"]==list(STAGES),
               "SUPERVISOR_SCOPE_CHANGED")
        for item in setup["files"]: q.checked(item)
        campaign=q.verify(root)
        created=q.read(campaign["snapshot"]["path"])["created_utc"]
        deadline=dt.datetime.fromisoformat(created).timestamp()+campaign["campaign_timeout_seconds"]
        # A prior foreground sentinel controller may still own the worker lock.
        # Wait without starting another fitter or changing that controller.
        last_log=0
        while q.read(root/"state.json").get("active"):
            state=q.read(root/"state.json")
            q.need(time.time()<deadline,"DIAGNOSTIC_CAMPAIGN_TIMEOUT")
            try:
                os.kill(state["active"]["pid"],0)
            except ProcessLookupError as error:
                raise ValueError("STALE_ACTIVE_CONTROLLER_REQUIRES_REVIEW") from error
            if time.monotonic()-last_log>=60:
                log(status="WAITING_FOR_EXISTING_SENTINEL",active=state["active"])
                last_log=time.monotonic()
            time.sleep(3)
        q.need(not q.read(root/"state.json")["failures"],"REVIEW_EXISTING_FAILURES_BEFORE_CONTINUING")
        review_repo=root/"supervisor_source"
        compatibility=root/"compatibility"
        compatibility_receipt=compatibility/"receipt.json"
        if not compatibility_receipt.exists():
            q.need(not compatibility.exists(),"PRESERVE_INCOMPLETE_COMPATIBILITY_ATTEMPT")
            q.checked(setup["synthetic_reference_receipt"])
            prior=Path(setup["synthetic_reference_receipt"]["path"]).parents[2]
            with q.locked(root.parent/"model_worker.lock"), (root/"logs/compatibility.log").open("x") as stream:
                subprocess.run(["Rscript","--vanilla",str(review_repo/"scripts/check_real_diagnostic_synthetic_parity.R"),
                    str(root/"source"),str(root),str(prior),str(compatibility)],check=True,timeout=600,
                    env=q.environment(),preexec_fn=q.limits,stdout=stream,stderr=subprocess.STDOUT)
        q.need(q.read(compatibility_receipt)["status"]=="PASS_UNCHANGED_SYNTHETIC_BRANCH_EXACT_PARITY",
               "SYNTHETIC_COMPATIBILITY_NOT_QUALIFIED")
        for stage in STAGES:
            log(status="RUNNING_BOUNDED_STAGE",stage=stage)
            q.run(root,stage)
            destination=root/"reviews"/("automatic_"+stage)
            if not destination.exists():
                with (root/"logs"/("review_"+stage+".log")).open("x") as stream:
                    subprocess.run(["Rscript","--vanilla",str(review_repo/"scripts/report_real_diagnostic.R"),
                        str(review_repo),str(root),str(destination)],check=True,timeout=600,
                        env=q.environment(),preexec_fn=q.limits,stdout=stream,stderr=subprocess.STDOUT)
            report_path=destination/"report.json"
            report=q.read(report_path)
            for item in report["files"]: q.checked(item)
            ids=[j["id"] for j in q.stage_jobs(campaign,stage)]
            verdict=decision(report,ids)
            state=q.read(root/"state.json")
            review=dict(kind="bounded_diagnostic_stage_review_v1",reviewed_stage=stage,
                **verdict,report=q.ref(report_path),source_adopted=False,calibration_agreed=False,
                receipts={ident:state["completed"][ident]["receipt"] for ident in ids})
            path=root/(stage+"_review.json")
            if path.exists():
                q.need(q.read(path)==review,"PRESERVE_EXISTING_STAGE_REVIEW")
            else:
                q.write(path,review,exclusive=True)
            log(status="NUMERICAL_STAGE_REVIEW",stage=stage,**verdict)
            if not verdict["expand_diagnostic_coverage"]:
                q.write(root/"supervisor_result.json",dict(status="HELD_FOR_NUMERICAL_REVIEW",stage=stage,
                    **verdict,health=q.status(root),source_adopted=False,calibration_agreed=False))
                return
        q.write(root/"supervisor_result.json",dict(status="FINITE_DIAGNOSTIC_STAGES_RETURNED_REVIEW_REQUIRED",
            health=q.status(root),source_adopted=False,calibration_agreed=False,
            production_fitting_qualified=False,posterior_accuracy_assessed=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","run"))
    parser.add_argument("--runtime",type=Path,required=True)
    args=parser.parse_args()
    if args.action=="prepare": prepare(args.runtime)
    else:
        try:
            supervise(args.runtime)
        except BaseException as error:
            log(status="SUPERVISOR_STOPPED_FOR_REVIEW",error=str(error))
            q.write(args.runtime/"supervisor_result.json",dict(status="STOPPED_FOR_REVIEW",
                error=str(error),utc=q.timestamp(),source_adopted=False,calibration_agreed=False))
            raise
