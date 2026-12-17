#!/usr/bin/env python3
"""Two finite real-data IW coordinate diagnostics; no expansion or calibration."""
import argparse
import json
import shutil
import signal
import subprocess
import time
from pathlib import Path
from qualify_quantile_iteration import (need, read, ref, checked, write, locked,
    environment, timestamp, retained, spawn, stop_all, pool, report, gate, TOLERANCES)

REPO = Path(__file__).resolve().parents[1]
JOBS = [dict(id="AL-M-T0.q50", variant="AL-M-T0", probability=.5),
        dict(id="exAL-M-T1.q95", variant="exAL-M-T1", probability=.95)]


def verify(root):
    c = read(root/"campaign.json")
    need(c["kind"] == "approved_quantile_covariance_diagnostic_v4" and c["jobs"] == JOBS
         and c["worker_count"] == 2 and c["expansion_authorized"] is False
         and c["history_start"] == "2010-01-01" and c["origin"] == "2021-01-23"
         and c["history_rows"] == 4041 and c["max_iter"] == 600
         and c["route_caps"] == {"AL-M-T0":400,"exAL-M-T1":600}, "COVARIANCE_SCOPE_CHANGED")
    for k in ("source_adopted","calibration_agreed","reference_replacement","full_history_fitting"):
        need(c[k] is False, "SCOPE_PROMOTED:"+k)
    for k in ("snapshot","input_release","spatial_handoff","iteration_policy","quantile_policy"):
        checked(c[k])
    for r in c["route_policies"].values(): checked(r)
    for r in read(c["snapshot"]["path"])["files"]: checked(r)
    need(read(c["iteration_policy"]["path"]) == dict(mode="scaled_map_v1",minimum_sweeps=10,
         consecutive=5,tolerances=TOLERANCES),"ITERATION_POLICY_CHANGED")
    return c


def initialize(root):
    need(not root.exists(),"PRESERVE_PREVIOUS_ATTEMPT")
    prior = read(Path("/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_extension_20261217_r01/campaign.json"))
    for name in ("source","logs","jobs","drivers","inputs","reviews"):
        (root/name).mkdir(parents=True)
    paths = set(subprocess.check_output(["git","ls-files","-z"],cwd=REPO).decode().split("\0"))
    paths.update(("scripts/qualify_covariance_real.py","scripts/check_covariance_real_input.R"))
    frozen=[]
    for p in sorted(paths):
        if not p or Path(p).suffix.lower() not in (".r",".cpp",".h",".hpp",".py"): continue
        if not (p.startswith(("R/","scripts/")) or "/" not in p): continue
        target=root/"source"/p; target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(REPO/p,target); frozen.append(ref(target))
    write(root/"source_snapshot.json",dict(files=frozen,repository=str(REPO),created_utc=timestamp(),
        original_revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip(),
        note="Exact hashes bind diagnostic additions as executed"),exclusive=True)
    policies={}
    for variant,cap in (("AL-M-T0",400),("exAL-M-T1",600)):
        policy=dict(UNIV_GAMSIG_MAX_ITER=str(cap),UNIV_GAMSIG_MIN_TOTAL_ITERS="10",
            DISC_GAMSIG_MAX_ITER=str(cap),DISC_GAMSIG_MIN_TOTAL_ITERS="10",
            DISC_GAMSIG_MIN_UPDATE_ITERS="10",DISC_GAMSIG_FREEZE_ITERS="0")
        path=root/(variant+".policy.json");write(path,policy,exclusive=True);policies[variant]=ref(path)
    shutil.copyfile(policies["exAL-M-T1"]["path"],root/"quantile_policy.json")
    write(root/"iteration_policy.json",dict(mode="scaled_map_v1",minimum_sweeps=10,
          consecutive=5,tolerances=TOLERANCES),exclusive=True)
    keys=("diagnostic_only_archive_use_approved","structured_exact_candidate_approved",
        "history_start","origin","history_rows","feature_recipe","n_draws","lambda","discount","c","epsilon",
        "input_release","source_adopted","calibration_agreed","reference_replacement","full_history_fitting")
    c={k:prior[k] for k in keys}
    c.update(kind="approved_quantile_covariance_diagnostic_v4",jobs=JOBS,max_iter=600,
        route_caps={"AL-M-T0":400,"exAL-M-T1":600},route_policies=policies,
        expansion_authorized=False,worker_count=2,iteration_observability_approved=True,
        one_sweep_witness_approved=True,spatial_handoff=ref(REPO/"config/glofas_spatial_input_preparation.json"),
        snapshot=ref(root/"source_snapshot.json"),quantile_policy=ref(root/"quantile_policy.json"),
        iteration_policy=ref(root/"iteration_policy.json"),
        process_address_space_bytes=8*1024**3,aggregate_memory_reservation_bytes=16*1024**3,
        disk_reserve_bytes=30*1024**3,max_retained_bytes=2*1024**3,
        job_timeout_seconds=14400,job_timeouts={"AL-M-T0.q50":7200,"exAL-M-T1.q95":14400},
        campaign_timeout_seconds=21600,copied_witness_extra_sweeps=1,
        verification_results_used_for_decisions=False,
        purpose="Numerical stability of conditional IW coordinate; no posterior-accuracy or skill claim")
    write(root/"campaign.json",c,exclusive=True)
    write(root/"state.json",dict(status="INITIALIZED",completed={},active={},stages={},failures=[],
          source_adopted=False,calibration_agreed=False,updated_utc=timestamp()),exclusive=True)
    verify(root)


def run(root):
    def interrupted(sig,frame): raise RuntimeError("SUPERVISOR_SIGNAL:"+str(sig))
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
    with locked(root/"controller.lock"),locked(root.parent/"model_worker.lock"):
        c=verify(root);s=read(root/"state.json")
        need(s["status"]=="INITIALIZED" and not s["active"] and not s["completed"],"SINGLE_USE_CONTROLLER")
        deadline=time.time()+c["campaign_timeout_seconds"]
        try:
            task=spawn(root,"prepare",[],"prepare",c)
            try:
                task["process"].wait(timeout=600)
                need(task["process"].returncode==0,"INPUT_PREPARATION_FAILED")
            finally:stop_all(dict(prepare=task))
            with (root/"logs/input_check.log").open("x") as log:
                subprocess.run(["Rscript","--vanilla",str(root/"source/scripts/check_covariance_real_input.R"),
                    str(root/"source"),str(root),str(root/"input_check.json")],check=True,timeout=120,
                    env=environment(),stdout=log,stderr=subprocess.STDOUT)
            files=[ref(p) for p in sorted((root/"inputs").rglob("*")) if p.is_file()]+[ref(root/"input.rds")]
            s["stages"]["prepare"]=dict(files=files,diagnostic_history_rows=4041,spatial_overlay=True)
            s["status"]="TWO_COVARIANCE_DIAGNOSTICS_RUNNING";write(root/"state.json",s)
            pool(root,c,s,JOBS,2,deadline)
            review=report(root,"complete");decision=gate(review,[j["id"] for j in JOBS])
            # A successful screen ends this campaign; it never opens another queue.
            decision["numerical_screen_passed"]=decision.pop("expand")
            decision["expansion_authorized"]=False
            for ident,x in review["reviews"].items():
                need(x["covariance_coordinate"]["recomputation_passed"] is True,"IW_RECOMPUTATION_FAILED:"+ident)
            write(root/"decision.json",decision,exclusive=True)
            s["stages"]["review"]=ref(root/"reviews/complete/report.json")
            s["status"]="NUMERICAL_SCREEN_PASSED_REVIEW_REQUIRED" if decision["numerical_screen_passed"] else "HELD_FOR_NUMERICAL_REVIEW"
        except BaseException as error:
            s["status"]="STOPPED_FOR_DIAGNOSIS";s["failures"].append(dict(utc=timestamp(),error=str(error)));raise
        finally:
            s["active"]={};s["updated_utc"]=timestamp();write(root/"state.json",s)


def review_returned(root, output):
    """Review existing hash-bound fits with current reporting code; never refit."""
    with locked(root/"controller.lock"),locked(root.parent/"model_worker.lock"):
        c=verify(root);state=read(root/"state.json")
        need(not state["active"] and set(state["completed"])=={j["id"] for j in JOBS},
             "REVIEW_REQUIRES_BOTH_RETURNED_FITS_AND_IDLE_CONTROLLER")
        need(not output.exists(),"PRESERVE_PRIOR_REVIEW")
        # All loaded R fitting/preparation dependencies must match the frozen
        # campaign. The sole permitted R difference is the report module.
        for item in read(c["snapshot"]["path"])["files"]:
            relative=Path(item["path"]).relative_to(root/"source")
            if str(relative)=="scripts/check_covariance_real_input.R":
                # This read-only checker was strengthened after launch, as
                # documented in the original execution record. It is not
                # sourced by the fit or report; bind its final check explicitly.
                final_check=read(root/"input_check_final.json")
                checked(final_check["code"])
                need(final_check["status"]=="PASS" and
                    ref(REPO/relative)["sha256"]==final_check["code"]["sha256"],
                    "FINAL_INPUT_CHECK_CHANGED")
                continue
            if relative.suffix.lower()==".r" and str(relative)!="R/calibration/real_diagnostic_report.R":
                need(ref(REPO/relative)["sha256"]==item["sha256"],"FIT_DEPENDENCY_CHANGED:"+str(relative))
        before=ref(root/"state.json")
        receipts=[]
        for job in JOBS:
            item=state["completed"][job["id"]]["receipt"];checked(item)
            forecast=read(item["path"])["forecast"];checked(forecast)
            receipts.extend([item,forecast])
        output.parent.mkdir(parents=True,exist_ok=True)
        log=output.with_suffix(".log")
        with log.open("x") as stream:
            subprocess.run(["Rscript","--vanilla",str(REPO/"scripts/report_real_diagnostic.R"),
                str(REPO),str(root),str(output)],check=True,timeout=600,env=environment(),
                stdout=stream,stderr=subprocess.STDOUT)
        report_path=output/"report.json";result=read(report_path)
        decision=gate(result,[j["id"] for j in JOBS])
        decision["numerical_screen_passed"]=decision.pop("expand")
        decision.update(expansion_authorized=False,refits=0,report=ref(report_path),
            interpretation="Two-case implemented-map numerical screen; no posterior-accuracy or forecast-skill claim")
        need(set(result["reviews"])=={j["id"] for j in JOBS},"REVIEW_JOB_SET_CHANGED")
        for ident,x in result["reviews"].items():
            need(x["covariance_coordinate"]["recomputation_passed"] is True,"IW_RECOMPUTATION_FAILED:"+ident)
        checked(before)
        for item in receipts:checked(item)
        write(output/"decision.json",decision,exclusive=True)
        write(output/"review_provenance.json",dict(kind="covariance_report_only_closeout_v1",
            created_utc=timestamp(),campaign=ref(root/"campaign.json"),preserved_state=before,
            preserved_fits=receipts,report=ref(report_path),decision=ref(output/"decision.json"),
            review_sources=[ref(REPO/p) for p in ("scripts/qualify_covariance_real.py",
                "scripts/report_real_diagnostic.R","R/calibration/real_diagnostic_report.R")],
            refits=0,frozen_source_modified=False,original_failure_preserved=True,
            source_adopted=False,calibration_agreed=False,reference_replacement=False),exclusive=True)
        return decision


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("init","run","status","review"))
    p.add_argument("--runtime",type=Path,required=True);p.add_argument("--review-output",type=Path)
    a=p.parse_args();root=a.runtime.resolve()
    if a.action=="init":initialize(root)
    elif a.action=="run":run(root)
    elif a.action=="review":
        need(a.review_output is not None,"REVIEW_OUTPUT_REQUIRED")
        print(json.dumps(review_returned(root,a.review_output.resolve()),indent=2))
    else:
        c=verify(root);s=read(root/"state.json")
        summary=dict(status=s["status"],raw_controller_status=s["status"],completed=len(s["completed"]),total=2,
            remaining=2-len(s["completed"]),active=s["active"],failures=s["failures"],
            retained_bytes=retained(root),updated_utc=s["updated_utc"])
        pointer_path=REPO/"config/current_covariance_real_diagnostic.json"
        pointer=read(pointer_path) if pointer_path.exists() else {}
        if pointer.get("runtime")==str(root) and "report_closeout" in pointer:
            closeout=pointer["report_closeout"];checked(closeout);evidence=read(closeout["path"])
            checked(evidence["campaign"]);checked(evidence["preserved_state"])
            need(evidence["campaign"]==ref(root/"campaign.json") and
                evidence["preserved_state"]==ref(root/"state.json") and not s["active"],"CLOSEOUT_CAMPAIGN_CHANGED")
            for item in evidence["preserved_fits"]+evidence["review_sources"]:checked(item)
            checked(evidence["report"]);checked(evidence["decision"])
            decision=read(evidence["decision"]["path"])
            summary.update(status="NUMERICAL_SCREEN_PASSED" if decision["numerical_screen_passed"] else
                "HELD_FOR_NUMERICAL_REVIEW",report_only_closeout=closeout,
                numerical_screen_passed=decision["numerical_screen_passed"],refits=0)
        print(json.dumps(summary,indent=2))
