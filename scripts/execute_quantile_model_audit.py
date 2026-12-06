#!/usr/bin/env python3
"""Reproduce the corrected bounded quantile audit in a new external directory.

Default: display the stage order. --execute runs it through the durable serial
supervisor. Historical before-correction attempts are evidence, not rerun here.
No production campaign, real-data fit, article exporter or Git operation occurs.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RSCRIPT = "/usr/bin/Rscript"


def known_incomplete(case, row, rows):
    """Admit only the recorded uncertainty-law/coherence limitations."""
    if not case.startswith("fit_checks_"):
        return False
    if row.get("id") == "fit.variance_argument_law":
        return True
    if row.get("id") != "fit.returned_factor_stationarity_gate" or not case.endswith("_exal"):
        return False
    m = row.get("metric", {})
    prerequisites = m.get("prerequisites", {})
    if len(prerequisites) != 9 or not all(v is True for v in prerequisites.values()):
        return False
    if m.get("iteration_cap_or_FLAG_active") is not False:
        return False
    if any(m.get("modifiers", {}).get(k) is True for k in
           ("state_freeze_now", "state_hold_now", "latent_hold_now", "gamsig_frozen_now")):
        return False
    for name in ("maximum_latent_residual", "maximum_state_refresh_residual",
                 "maximum_plugin_covariance_map_residual"):
        x, tol = m.get(name), m.get("tolerance")
        if not isinstance(x, (float,int)) or not math.isfinite(x) or not isinstance(tol,(float,int)) or not 0 < tol <= 1e-6 or x >= tol:
            return False
    grad = m.get("maximum_frozen_scale_target_gradient_or_AL_mode_residual")
    if not isinstance(grad,(float,int)) or not math.isfinite(grad) or grad >= 1e-3:
        return False
    coherence = next((x for x in rows if x.get("id")=="fit.returned_coefficient_coherence"), {})
    blocks = coherence.get("metric", [])
    return (coherence.get("status")=="measured" and isinstance(blocks,list) and bool(blocks)
            and any(b.get("min_eigen",0) < -1e-8 for b in blocks)
            and all(b.get("min_eigen",-math.inf) > -1e-6
                    and b.get("scale_inverse_product",0) >= 1-1e-8
                    and b.get("GIG_rate",0) > 0 for b in blocks))


def commands(runtime):
    r, w = runtime, ROOT
    def rscript(script, *args):
        return [RSCRIPT,"--vanilla",f"scripts/{script}",*map(str,args)]
    def entry(case, expected, command, tier="A", seconds=180):
        return {"case":case,"expected":str(expected),"command":command,"tier":tier,"seconds":seconds}
    jobs = [entry("preflight",r/"preflight/evidence.json",rscript("run_quantile_audit_preflight.R",r/"preflight")),
        entry("runner_contracts",r/"runner_contracts/runner_contracts.json",
              [sys.executable,"scripts/check_quantile_audit_runner.py",str(r/"runner_contracts")],seconds=90),
        entry("reporting_contracts",r/"reporting_contracts/reporting_contracts.json",
              [sys.executable,"scripts/check_quantile_audit_reporting.py",str(r/"reporting_contracts")],seconds=30),
        entry("corrected_source_contracts",r/"corrected_source/source_contracts.json",
              rscript("run_quantile_audit_source.R",r/"corrected_source")),
        entry("policy_contracts",r/"policy_contracts/policy_contracts.json",
              rscript("run_quantile_audit_policies.R","--root",w,"--runtime",r,"--output",r/"policy_contracts")),
        entry("artifact_capabilities",r/"artifact_capabilities/evidence.json",
              rscript("run_quantile_audit_artifacts.R",r/"inventory/retained_artifacts.csv",r/"artifact_capabilities"))]
    jobs.append(entry("gig_extremes_corrected",r/"gig_extremes_corrected/gig_extremes_summary.json",
        rscript("run_quantile_audit_gig_extremes.R","--repo-root",w,"--output-dir",r/"gig_extremes_corrected"),seconds=120))
    for suite in ("basic","coordinate","joint"):
        jobs.append(entry(f"math_{suite}",r/f"math_{suite}/math_{suite}_summary.json",
            rscript("run_quantile_audit_math.R","--repo-root",w,"--output-dir",r/f"math_{suite}","--suite",suite)))
    for route in ("U","drop","keep"):
        case = "native_U" if route=="U" else "corrected_native_"+route
        jobs.append(entry(case,r/f"native/{route}/evidence.json",rscript("run_quantile_audit_native.R",route,r/f"native/{route}"),seconds=240))
    jobs += [entry("sampling_corrected",r/"sampling_corrected/sampling_contracts.json",
        rscript("run_quantile_audit_sampling.R","--root",w,"--runtime",r,"--output",r/"sampling_corrected"),seconds=240),
        entry("forecast_source_rows_corrected",r/"forecast_source_rows_corrected/fit_checks_summary.json",
            rscript("run_quantile_audit_fit_checks.R","--repo-root",w,"--output-dir",r/"forecast_source_rows_corrected","--suite","pseudoindex","--route","all")),
        entry("corrected_prediction",r/"corrected_prediction/evidence.json",rscript("run_quantile_audit_prediction.R",r/"corrected_prediction","corrected")),
        entry("guard_paths",r/"guard_paths/guard_paths_summary.json",rscript("run_quantile_audit_guard_paths.R","--repo-root",w,"--output-dir",r/"guard_paths")),
        entry("quantile_regressions",r/"regressions/regression_summary.json",rscript("run_quantile_audit_regressions.R",r/"regressions"),seconds=240),
        entry("theory_build",r/"theory/compile/typesetting_manifest.json",[sys.executable,"scripts/compile_quantile_audit_theory.py","docs/model_audit/quantile_theory.tex",str(r/"theory/compile")],seconds=90)]
    for route,label in (("U","U-T1"),("drop","M-T0"),("keep","M-T1")):
        for family in ("al","exal"):
            case=f"integration_{route}_{family}_policy_sample";out=r/"integration"/case
            envfile=r/"policy_contracts/environments"/f'{"AL" if family=="al" else "exAL"}-{label}_q50.json'
            jobs.append(entry(case,out/"evidence.json",rscript("run_quantile_audit_integration.R",route,family,"sample",r/"synthetic_inputs",out,".5",envfile),"B"))
            out=r/"fit_checks"/f"{route}_{family}"
            jobs.append(entry(f"fit_checks_{route}_{family}",out/"fit_checks_summary.json",rscript("run_quantile_audit_fit_checks.R","--repo-root",w,"--output-dir",out,"--suite","fit","--fit-dir",r/"integration"/case,"--route",route,"--family",family,"--p0",".5")))
    for family in ("al","exal"):
        case=f"integration_U_{family}_q05_sample";out=r/"integration"/case
        jobs.append(entry(case,out/"evidence.json",rscript("run_quantile_audit_integration.R","U",family,"sample",r/"synthetic_inputs",out,".05","short"),"B"))
    for route in ("U","drop","keep"):
        for family in ("al","exal"):
            case=f"post_{route}_{family}";out=r/"post_checks"/case
            cmd=rscript("run_quantile_audit_post.R","--repo-root",w,"--output-dir",out,"--fixture-dir",r/"synthetic_inputs","--route",route,"--family",family,"--mode","native" if route=="U" else "independent_fixture")
            if route=="U":
                cmd += ["--fit-path","05="+str(r/"integration"/f"integration_U_{family}_q05_sample/fit.RData"),
                        "--fit-path","50="+str(r/"integration"/f"integration_U_{family}_policy_sample/fit.RData")]
            jobs.append(entry(case,out/"post_summary.json",cmd,"B",210))
    for key,family,p in (("R1","exal",".35"),("R2","al",".65"),("R3","exal",".05")):
        case="policy_extra_"+key;out=r/"integration"/case
        jobs.append(entry(case,out/"evidence.json",rscript("run_quantile_audit_integration.R","drop",family,"fit",r/"synthetic_inputs",out,p,r/f"policy_contracts/extra_environments/{key}.json"),"B",240))
    out=r/"post_checks/post28_keep_exal"
    jobs.append(entry("post28_keep_exal",out/"post_summary.json",rscript("run_quantile_audit_post.R","--repo-root",w,"--output-dir",out,"--fixture-dir",r/"synthetic_inputs_28day","--route","keep","--family","exal","--mode","independent_fixture"),"B",210))
    # The structured candidate is tested after the legacy witnesses have been
    # preserved. It never changes their driver selector or launches extra fits.
    for suite in ("basic","stress","quadrature","attained"):
        out=r/("structured_"+suite)
        jobs.append(entry("structured_"+suite,out/("structured_"+suite+"_summary.json"),
            rscript("run_quantile_audit_structured.R","--repo-root",w,"--output-dir",out,
                    "--suite",suite,"--runtime",r),seconds=180 if suite in ("basic","stress") else 300))
    jobs.append(entry("structured_theory_build",r/"theory/structured_compile/typesetting_manifest.json",
        [sys.executable,"scripts/compile_quantile_audit_theory.py","docs/model_audit/quantile_structured_update.tex",
         str(r/"theory/structured_compile")],seconds=90))
    return jobs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--execute",action="store_true")
    a=p.parse_args();r=a.output.resolve();jobs=commands(r)
    if not a.execute:
        print(json.dumps({"mode":"dry_run","jobs":jobs},indent=2));return
    if r==ROOT or ROOT in r.parents or r.exists():
        raise ValueError("Execution requires a new output directory outside the worktree")
    r.mkdir(parents=True)
    def call(cmd):
        subprocess.run(cmd,cwd=ROOT,check=True)
    call([sys.executable,"scripts/run_quantile_model_audit.py","--output",str(r),"--action","inventory"])
    call([sys.executable,"scripts/trace_quantile_audit_lineage.py",str(r)])
    for suffix,extra in (("synthetic_inputs",[]),("synthetic_inputs_28day",["28","12"])):
        call([sys.executable,"scripts/prepare_quantile_audit_fixtures.py",str(r/suffix),*extra])
    (r/"corrected_execution_plan.json").write_text(json.dumps({
        "orchestrator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope":"corrected bounded audit only; historical baseline attempts are not regenerated",
        "jobs":jobs},indent=2)+"\n")
    for job in jobs:
        if job["case"].startswith("policy_extra_"):
            key=job["case"].split("_")[-1]
            model,cutoff,prob={"R1":("exAL-M-T0",20220511,.35),"R2":("AL-M-T0",20221225,.65),"R3":("exAL-M-T0",20221225,.05)}[key]
            slots=json.loads((r/"policy_contracts/policy_register.json").read_text())["slots"]
            selected=[x for x in slots if x["model"]==model and int(x["cutoff"])==cutoff and float(x["probability"])==prob]
            if len(selected)!=1:raise RuntimeError("Required exact representative policy missing")
            dest=r/f"policy_contracts/extra_environments/{key}.json";dest.parent.mkdir(exist_ok=True)
            dest.write_text(json.dumps(selected[0]["exported_environment"],indent=2)+"\n")
        call([sys.executable,"scripts/run_quantile_model_audit.py","--output",str(r),"--action","run",
              "--case",job["case"],"--tier",job["tier"],"--seconds",str(job["seconds"]),"--expected",job["expected"],"--",*job["command"]])
        receipt_paths=list((r/"attempts").glob("*_"+job["case"]+"/receipt.json"))
        if len(receipt_paths)!=1:raise RuntimeError("Expected one immutable case receipt")
        receipt=json.loads(receipt_paths[0].read_text())
        actual_hash=hashlib.sha256(Path(job["expected"]).read_bytes()).hexdigest()
        if receipt.get("status")!="process_completed" or not receipt.get("sources_unchanged") or not receipt.get("protected_unchanged") or receipt.get("artifact_sha256")!=actual_hash:
            raise RuntimeError("Receipt or artifact identity no longer satisfies the acceptance contract")
        value=json.loads(Path(job["expected"]).read_text());rows=value.get("rows",[]) if isinstance(value,dict) else value
        allowed={"U_SIGMA_VARIANCE_ARGUMENT","MT0_SIGMA_VARIANCE_ARGUMENT","MT1_SIGMA_VARIANCE_ARGUMENT"}
        unexpected=[x for x in rows if x.get("status") in ("fail","error","not_run") and
                    not(job["case"]=="corrected_source_contracts" and x.get("id") in allowed)]
        incomplete=[x for x in rows if x.get("status")=="inconclusive" and not known_incomplete(job["case"],x,rows)]
        if unexpected or incomplete:raise RuntimeError(f'{job["case"]}: inspect retained evidence before dependent work')
    call([sys.executable,"scripts/summarize_quantile_model_audit.py","--runtime",str(r),"--output",str(r.parent/(r.name+"_report"))])


if __name__=="__main__":main()
