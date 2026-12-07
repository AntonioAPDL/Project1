#!/usr/bin/env python3
"""Small independent controls for audit reporting and prerequisite decisions."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec=importlib.util.spec_from_file_location(name, ROOT/"scripts"/(name+".py"))
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value)
    return value


def main():
    out=Path(sys.argv[1]).resolve()
    if out.exists() or out==ROOT or ROOT in out.parents:
        raise ValueError("Use a new external directory")
    out.mkdir(parents=True)
    summary=module("summarize_quantile_model_audit")
    execute=module("execute_quantile_model_audit")
    rows=[]
    def check(name, condition):
        rows.append({"id":name,"status":"pass" if condition else "fail"})
    evidence=out/"fixture.json"
    evidence.write_text(json.dumps({"rows":[{"id":"required","status":"pass"}]}))
    receipt={"case":"route","attempt":1,"status":"process_completed",
        "dependencies":{"expected":str(evidence)},"artifact_sha256":hashlib.sha256(evidence.read_bytes()).hexdigest()}
    first=summary.artifact_for(receipt)
    check("report.valid_artifact",summary.gate_status(first,["required"])=="pass")
    missing=copy.deepcopy(receipt);missing.update(case="route_final",attempt=2)
    missing["dependencies"]["expected"]=str(out/"absent.json")
    selected=summary.select_latest({"route":first,"route_final":summary.artifact_for(missing)},"route")
    check("report.missing_latest_never_falls_back",selected["attempt"]==2 and summary.gate_status(selected,["required"])=="inconclusive")
    evidence.write_text(json.dumps({"rows":[{"id":"required","status":"pass"}],"tampered":True}))
    changed=summary.artifact_for(receipt)
    check("report.altered_evidence_rejected",changed["identity"]=="digest_mismatch" and summary.gate_status(changed,["required"])=="inconclusive")
    failed=copy.deepcopy(first);failed["rows"][0]["status"]="fail"
    check("report.explicit_failure_preserved",summary.gate_status(failed,["required"])=="fail")
    check("report.missing_required_row",summary.gate_status(first,["absent"])=="inconclusive" and summary.gate_status({},["required"])=="not_run")
    metric={"prerequisites":dict.fromkeys(range(9),True),"iteration_cap_or_FLAG_active":False,
        "maximum_latent_residual":1e-8,"maximum_state_refresh_residual":1e-8,
        "maximum_plugin_covariance_map_residual":1e-10,
        "maximum_frozen_scale_target_gradient_or_AL_mode_residual":1e-5,"modifiers":{},"tolerance":1e-6}
    gate={"id":"fit.returned_factor_stationarity_gate","status":"inconclusive","metric":metric}
    coherence={"id":"fit.returned_coefficient_coherence","status":"measured","metric":[
        {"min_eigen":-1.8e-7,"scale_inverse_product":1.01,"GIG_rate":2.0}]}
    check("reproduction.known_exal_coherence_scoped",execute.known_incomplete("fit_checks_U_exal",gate,[gate,coherence]) and not execute.known_incomplete("fit_checks_U_al",gate,[gate,coherence]))
    for key,value in (("iteration_cap_or_FLAG_active",True),("maximum_latent_residual",.1),
                      ("prerequisites",{"source_identity":False})):
        bad=copy.deepcopy(gate);bad["metric"][key]=value
        check("reproduction.reject_"+key,not execute.known_incomplete("fit_checks_U_exal",bad,[bad,coherence]))
    dest=out/"never_created_runtime"
    jobs=execute.commands(dest)
    check("reproduction.unique_cases_and_existing_scripts",len({j["case"] for j in jobs})==len(jobs) and all(
        (ROOT/j["command"][next(i for i,a in enumerate(j["command"]) if a.startswith("scripts/"))]).is_file() for j in jobs) and not dest.exists())
    (out/"reporting_contracts.json").write_text(json.dumps({"rows":rows},indent=2)+"\n")
    if any(r["status"]!="pass" for r in rows):raise SystemExit(1)


if __name__=="__main__":main()
