#!/usr/bin/env python3
"""Read-only consolidation of quantile audit receipts; never runs a model."""
from __future__ import annotations
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text())


def csv_read(path):
    return list(csv.DictReader(Path(path).open()))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"Empty register: {path}")
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with Path(path).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def artifact_for(receipt):
    """Keep a missing or altered latest attempt; never fall back to an old pass."""
    expected = receipt.get("dependencies", {}).get("expected")
    path = Path(expected) if expected else None
    actual = hashlib.sha256(path.read_bytes()).hexdigest() if path and path.is_file() else None
    identity = "missing" if actual is None else (
        "verified" if actual == receipt.get("artifact_sha256") else "digest_mismatch")
    value = read(path) if identity == "verified" else {}
    return {"case":receipt["case"], "path":str(path) if path else "", "sha256":actual,
            "recorded_sha256":receipt.get("artifact_sha256"), "identity":identity,
            "attempt":receipt["attempt"], "receipt_status":receipt["status"],
            "rows":value.get("rows", []) if isinstance(value, dict) else value,
            "configuration":value.get("configuration", {}) if isinstance(value, dict) else {}}


def select_latest(artifacts, case):
    candidates = [a for name, a in artifacts.items()
                  if name == case or name.startswith(case+"_r") or name == case+"_final"]
    return max(candidates, key=lambda a:a["attempt"]) if candidates else {}


def gate_status(artifact, required_ids):
    if not artifact:
        return "not_run"
    if artifact["receipt_status"] != "process_completed" or artifact["identity"] != "verified":
        return "inconclusive"
    seen = {x.get("id"):x.get("status") for x in artifact["rows"]}
    statuses = [seen.get(x, "not_run") for x in required_ids]
    if any(s in ("fail", "error") for s in statuses):
        return "fail"
    return "pass" if statuses and all(s == "pass" for s in statuses) else "inconclusive"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    runtime, out = args.runtime.resolve(), args.output.resolve()
    if runtime == out or runtime in out.parents:
        raise ValueError("Consolidated report must be separate from immutable evidence")
    out.mkdir(parents=True, exist_ok=True)
    receipt_paths = sorted((runtime/"attempts").glob("*/receipt.json"))
    receipts = [read(p) for p in receipt_paths]
    if not receipts or any(r["status"] == "running" for r in receipts):
        raise ValueError("Receipts must exist and all attempts must be terminal")
    experiments, tests, artifacts = [], [], {}
    for receipt_path, r in zip(receipt_paths, receipts):
        row = {k:r.get(k) for k in ("attempt", "case", "tier", "status", "started_utc",
              "charged_seconds", "peak_group_rss_mib", "peak_owned_rss_mib", "rss_scope", "fingerprint", "sources_unchanged", "protected_unchanged")}
        row["rss_scope"] = row["rss_scope"] or "original_process_group_only"
        row["command"] = json.dumps(r["command"])
        row["evidence_counts"] = json.dumps(r.get("evidence_counts"))
        row["receipt"] = str(receipt_path)
        artifact = artifact_for(r)
        artifacts[r["case"]] = artifact
        row["artifact_identity"] = artifact["identity"]
        experiments.append(row)
        for i, ev in enumerate(artifact["rows"]):
            tests.append({"case":r["case"], "row":i, "id":ev.get("id", ev.get("test", str(i))),
                "status":ev.get("status", "unclassified"), "scope":ev.get("scope", ""),
                "receipt_status":r["status"], "evidence_path":artifact["path"],
                "detail":json.dumps(ev.get("detail", "")),
                "metrics":json.dumps(ev.get("metric", ev.get("metrics", {})))})
    write_csv(out/"experiment_manifest.csv", experiments)
    write_csv(out/"test_matrix.csv", tests)

    def selected(case):
        return select_latest(artifacts, case)

    def gate(case, required_ids):
        return gate_status(selected(case), required_ids)

    route_rows = []
    for family in ("al", "exal"):
        for route in ("U", "drop", "keep"):
            case = f"integration_{route}_{family}_policy_sample"
            post_case = f"post_{route}_{family}"
            checks_case = f"fit_checks_{route}_{family}"
            post = selected(post_case)
            mode = post.get("configuration",{}).get("mode","not_run")
            compatible = next((x for x in post.get("rows",[]) if x.get("id")=="post.requested_probability_identity"),{})
            requested = compatible.get("metric",{}).get("requested_probabilities",[])
            row = {"family":family,"route":route,
                "actual_fit":gate(case,["adapter.qualification","route.sample"]),
                "policy_identity_and_updates":gate(checks_case,["fit.actual_policy_and_stopping","fit.active_scale_updates"]),
                "save_reload":gate(case,["route.save_reload"]),
                "actual_selected_post":gate(post_case,["post.required_actual_driver_gate"]),
                "post_mode":mode,"post_probabilities":json.dumps(requested),
                "native_saved_fit_count":len(requested) if mode=="native" else 0,
                "independent_saved_object_count":len(requested) if mode=="independent_fixture" else 0,
                "native_fit_to_selected_post":gate(post_case,["post.required_actual_driver_gate"]) if mode=="native" else "not_assessed",
                "returned_state_covariance_validity":gate(checks_case,["fit.returned_state_covariances","fit.returned_projection_identity"]),
                "necessary_stationarity_diagnostics":gate(checks_case,["fit.returned_factor_stationarity_gate"]),
                "fit_checks_evidence":selected(checks_case).get("path",""),
                "fit_evidence":selected(case).get("path",""),
                "post_evidence":post.get("path",""),
                "joint_dynamic_posterior_accuracy":"not_established",
                "full_history_refits":"not_run"}
            route_rows.append(row)
    write_csv(out/"route_coverage.csv", route_rows)

    initial = read(runtime/"source_manifest.initial.json")
    preserved = all(r.get("protected_unchanged", False) for r in receipts)
    models = csv_read(runtime/"inventory/model_register.csv")
    slots = csv_read(runtime/"inventory/quantile_slot_register.csv")
    lineage=read(runtime/"inventory/historical_lineage.json")
    historical_models={(m["model"],str(m["cutoff"])):m for m in lineage["models"]}
    historical_slots={s["slot_id"]:s for m in lineage["models"] for s in m["slots"]}
    committed={(s["declared_commit"],s["path"]):s.get("blob_sha256","") for s in lineage["source_snapshots"]}
    policies=read(runtime/"policy_contracts/policy_register.json")["slots"]
    by_policy={p["slot_id"]:p for p in policies}
    capability=read(runtime/"artifact_capabilities/evidence.json")
    cubes={r["id"].split("artifact_capability/",1)[-1]:r.get("detail",{}).get("constituent_cube_candidates",[]) for r in capability["rows"]}
    # Impact is a source-level recommendation, never a retrospective claim that
    # dirty historical files exactly matched the currently reproduced function.
    for s in slots:
        h=historical_slots[s["slot_id"]]
        hm=historical_models[(s["model"],str(s["cutoff"]))]
        s["inference_source_identity"]=h["constituent_origin_status"]
        s["declared_commit"]=h.get("declared_manifest_commit","")
        s["manifest_dirty"]=h.get("manifest_dirty")
        s["committed_source_sha256"]=committed.get((s["declared_commit"],hm["current_source"]),"")
        s["declared_factor_links"]=json.dumps(h.get("declared_fit_object_links",[]),sort_keys=True)
        s["retained_constituent_cubes"]=json.dumps(cubes.get(s["model"]+"/"+str(s["cutoff"]),[]),sort_keys=True)
        s["factor_draw_source_status"]="candidate_cube_verified_by_structure; source_order_dates_require_verification"
        s["synthesis_source"]="current_namespace_body_recorded; historical_namespace_identity_not_proven"
        s["active_policy_signature_sha256"]=by_policy[s["slot_id"]]["active_signature_sha256"]
        s["component_probability_coverage"] = "all_seven; shared_native_kernel_has_no_probability_argument"
        family="al" if s["model"].startswith("AL-") else "exal"
        fit_case=f'integration_{s["route"]}_{family}_policy_sample'
        lower_case=f'integration_U_{family}_q05_sample'
        s["native_fit_probability_coverage"] = "not_run"
        s["additional_fit_only_policy_evidence"] = ""
        s["evidence_mapping_scope"] = "shared_synthetic_route_evidence; not_a_rerun_of_this_historical_origin"
        if float(s["probability"])==.5 and gate(fit_case,["route.sample"])=="pass":
            s["native_fit_probability_coverage"]="shared_synthetic_median_policy"
        elif s["route"]=="U" and float(s["probability"])==.05 and gate(lower_case,["route.sample"])=="pass":
            s["native_fit_probability_coverage"]="shared_synthetic_lower_tail_short_only"
        extra_key = {("drop","exal",.35):"R1",("drop","al",.65):"R2",("drop","exal",.05):"R3"}.get(
            (s["route"],family,float(s["probability"])))
        if extra_key:
            extra = selected("policy_extra_"+extra_key)
            if gate("policy_extra_"+extra_key,["adapter.qualification","route.fit"])=="pass":
                s["native_fit_probability_coverage"]="shared_synthetic_fit_only_policy; no_sampling_or_stationarity_claim"
                s["additional_fit_only_policy_evidence"]=extra["path"]
        s["historical_execution_identity"] = "declared_commit_and_dirty_manifest; exact_runtime_not_proven"
        s["structured_candidate"] = "audit_only; full_driver_and_draw_integration_pending" if family=="exal" else "not_applied; AL_factor_definition_pending"
        s["recommended_action"] = "retain_current_authority; resolve_method_decisions; refit_corrected_inference_and_refresh_draws"
        s["reason"] = ("objective/stopping, GIG numerics and RNG law" if s["route"] == "U" else
            "forecast source row, state smoother/objective, GIG numerics and RNG law") + (
            "; AL scale law decision" if family=="al" else "; exAL moment coherence and variance dispatch interpretation")
        s["status"] = "source_impact_classified; historical_numerical_effect_unmeasured"
    for m in models:
        h=historical_models[(m["model"],str(m["cutoff"]))]
        m["historical_source_status"] = h["historical_source_status"]
        m["declared_commit"]=h.get("manifest_git",{}).get("commit","")
        m["manifest_dirty"]=h.get("manifest_git",{}).get("dirty")
        m["retained_capability"] = "candidate_seven_constituent_draw_cube; source/date/probability_identity_required"
        m["full_fit_continuation_available"] = "not_established_in_authority_roots"
        m["mathematical_specification"] = "docs/model_audit/quantile_theory.tex"
        m["candidate_specification"] = "docs/model_audit/quantile_structured_update.tex" if m["model"].startswith("exAL-") else ""
    write_csv(out/"model_register.csv", models)
    write_csv(out/"quantile_slot_register.csv", slots)
    eq = [
        ("AL/exAL marginal and augmentation", "all six", "quantile_theory.tex: AL/exAL observation family", "R/model_audit/quantile_math_v3.R", "math_basic"),
        ("source member pseudo-data", "M-T0/M-T1", "conditional Gaussian completion", "DISC_Optimal_Synth_Ranges_W*.r: FFF_j/QQQ_j and seed", "forecast_source_rows_corrected"),
        ("TN/GIG factors and entropy", "all six", "latent coordinate factors", "OptimalModelSLexAL.r; DISC_Optimal_Synth_Ranges_W*.r", "math_basic"),
        ("extreme GIG log moment and entropy", "all six", "scaled E1 and independent quadrature", "Kprime_over_K_half; gig_entrop", "gig_extremes_corrected"),
        ("frozen scale/skewness targets", "all six", "Jacobian, normalized prior, GIG collapse", "update_gamsig/the actual transformed target", "math_coordinate"),
        ("state means/covariances/lag", "U-T1", "fixed-W dense joint precision", "kalman.cpp:update_theta_cpp", "native_U"),
        ("ragged state and scatter", "M-T0", "rectangular fixed-W dense joint precision", "DISC_kalman_synth.cpp:DISC_update_theta_synth_cpp_W", "corrected_native_drop"),
        ("ragged state and transfer", "M-T1", "head-tail rectangular fixed-W dense joint precision", "DISC_kalman_synth_transfer_forecast.cpp:DISC_update_theta_synth_cpp_W", "corrected_native_keep"),
        ("assembled objective", "all six", "likelihood counts/cross terms/entropy", "seq.elbo assembly", "corrected_source_contracts"),
        ("joint sampling law", "all six", "independence under declared factors", "sampling_exal.cpp; sampling_truncnorm.cpp", "sampling_corrected"),
        ("quantile synthesis", "all six", "interior knots and rearrangement", "R/environmetrics/02_helpers_core.R", "corrected_prediction"),
        ("score normalization", "all six", "empirical CRPS versus quantile-grid approximation", "post quantile-score helpers", "corrected_prediction"),
        ("joint approximation discrepancy", "reduced scalar models only", "integrated posterior versus attained CAVI", "R/model_audit/quantile_math_v3.R", "math_joint"),
        ("structured original-v kernel and GIG scale conditional", "audit-only exAL candidate", "quantile_structured_update.tex", "R/model_audit/quantile_structured_candidate.R", "structured_basic"),
        ("structured high-order tail conditionals", "audit-only exAL candidate", "independent normalized log-scale reference", "qsc_gig and qsc_gig_centered", "structured_stress"),
        ("structured coupled moments, entropy and actual consumers", "audit-only exAL candidate", "independent gamma/log-scale integrals", "qsc_update and qsc_as_legacy", "structured_quadrature"),
        ("structured comparison at attained native factors", "frozen synthetic exAL source blocks only", "current Delta versus exact Gaussian versus structured", "read-only saved synthetic captures", "structured_attained"),
    ]
    eq_rows=[]
    for x in eq:
        row=dict(zip(("mathematics","routes","reference","implementation","evidence_case"),x))
        a=selected(x[-1]);row.update(evidence_case=a.get("case",x[-1]),evidence_path=a.get("path",""),
            evidence_identity=a.get("identity","missing"))
        eq_rows.append(row)
    write_csv(out/"equation_code_matrix.csv", eq_rows)
    findings = [
        ("F01","forecast source-factor row","both M, AL/exAL","corrected","forecast_source_rows_corrected","quantile_source_findings.md","Use source row j+1 in main and seed callers","Affected corrected inference refits; historical numerical effect unmeasured"),
        ("F02","forecast GIG historical boundary","M-T0, AL/exAL","corrected","corrected_source_contracts","quantile_source_findings.md","Use TT_sub at iteration and sampling call sites","Affected corrected inference refits"),
        ("F03","state smoothing and innovation moments","both M, AL/exAL","corrected","corrected_native_drop|corrected_native_keep","quantile_native_findings.md","Independent fixed-W joint posterior agreement","Affected corrected inference refits; adaptive covariance interpretation remains separate"),
        ("F04","assembled objective and factor tuple","all six","corrected","corrected_source_contracts","quantile_source_findings.md","Use common returned tuple, source/member counts, entropy and forecast terms","Reassess stopping in corrected refits"),
        ("F05","GIG log moments and entropy stability","all six","corrected","gig_extremes_corrected","quantile_gig_tail_findings.md","Scaled E1 agrees with independent extreme-case quadrature","No retained terminal-factor corruption established; earlier/historical impact unmeasured"),
        ("F06","repeated native random streams","all six","corrected","sampling_corrected","quantile_sampling_findings.md","Independent streams, seed replay and exact checkpoint restore","Regenerate affected factor draws after mathematical decisions"),
        ("F07","interior synthesis knots","all six","corrected","corrected_prediction","quantile_prediction_findings.md","Exact interior knots retained; private namespace and cache v2","Candidate retained cubes permit separately verified resynthesis"),
        ("F08","AL factor definition and variance argument","AL; shared dispatch in exAL","unresolved","corrected_source_contracts","quantile_source_findings.md","Choose point versus IG coordinate and corresponding uncertainty law before field changes","Resolve before replacement campaign; no silent rename"),
        ("F09","Delta coefficient moment coherence","current exAL drivers","unresolved_in_production_drivers","fit_checks_U_exal|fit_checks_drop_exal|fit_checks_keep_exal","quantile_integrated_findings.md","Common-factor coefficient Gram matrices must be coherent","Structured candidate checked separately; complete full-driver integration gates before replacement"),
        ("F10","transfer timing and covariance map interpretation","U/M transfer; forecast M covariance","unresolved","math_coordinate","quantile_mathematical_findings.md","Reconcile previous/current-time convention and guarded plug-in map","Document chosen model; rerun affected independent references"),
        ("F11","joint posterior approximation accuracy","all six","not_established_full_model","math_joint","quantile_mathematical_findings.md","Reduced references quantify discrepancies only","Design independent dynamic posterior/calibration study after method choices"),
        ("F12","historical executable attribution","30 model origins / 210 constituents","partially_identified","policy_contracts","quantile_execution_report.md","Declared commits, dirty sources, packages and effective policies distinguished","Freeze exact sources, inputs and identities for new campaign"),
        ("F13","extreme truncated-normal approximation","exAL-M-T1 at standardized mean -40","measured_approximation_discrepancy","math_basic","quantile_mathematical_findings.md","Normalized integration differs substantially in second moment at stress point","Revisit stable tail moments with exAL moment evaluation; attained/historical frequency unmeasured"),
        ("F14","structured joint scale-skewness alternative","audit-only exAL candidate","components_evaluated; not_enabled_in_production","structured_basic|structured_stress|structured_quadrature|structured_attained","quantile_structured_findings.md","Independent kernel, conditional, coupled-moment/entropy and selected actual-consumer agreement","Complete lifecycle, objective, joint-draw and dynamic-pilot gates; affects105 exAL constituents if adopted"),
    ]
    finding_rows=[]
    for x in findings:
        row=dict(zip(("id","finding","affected_scope","status","evidence_cases","details_document","criterion","next_action"),x))
        row["evidence_paths"]="|".join(selected(c).get("path","") for c in x[4].split("|"))
        finding_rows.append(row)
    write_csv(out/"findings_register.csv",finding_rows)
    current_cases=["preflight","runner_contracts","reporting_contracts","corrected_source_contracts","policy_contracts","artifact_capabilities",
        "gig_extremes_corrected","math_basic","math_coordinate","math_joint","native_U",
        "corrected_native_drop","corrected_native_keep","sampling_corrected","forecast_source_rows_corrected",
        "corrected_prediction","guard_paths","quantile_regressions","theory_build"]
    current_cases += [f"{kind}_{rt}_{f}"+suffix for rt in ("U","drop","keep") for f in ("al","exal")
                     for kind,suffix in (("integration","_policy_sample"),("fit_checks",""),("post",""))]
    current_cases += ["policy_extra_"+k for k in ("R1","R2","R3")]+["post28_keep_exal"]
    current_cases += ["integration_U_"+f+"_q05_sample" for f in ("al","exal")]
    structured_cases=["structured_basic","structured_stress","structured_quadrature","structured_attained","structured_theory_build"]
    current_cases += [c for c in structured_cases if selected(c)]
    write_csv(out/"current_evidence.csv",[{
        "stage":case,"selected_case":selected(case).get("case",""),
        "receipt_status":selected(case).get("receipt_status","not_run"),
        "artifact_identity":selected(case).get("identity","missing"),
        "row_status_counts":json.dumps(dict(Counter(x.get("status","unclassified") for x in selected(case).get("rows",[]))),sort_keys=True),
        "evidence_path":selected(case).get("path","")} for case in current_cases])
    summary = {"runtime":str(runtime),"base_commit":initial["git_commit"],"models":len(models),"slots":len(slots),
        "protected_unchanged_all_attempts":preserved,"attempt_count":len(receipts),
        "charged_seconds":sum(r.get("charged_seconds",0) for r in receipts),
        "charged_seconds_by_tier":{t:sum(r.get("charged_seconds",0) for r in receipts if r.get("tier")==t) for t in ("A","B")},
        "receipt_status_counts":dict(Counter(r["status"] for r in receipts)),
        "artifact_identity_counts":dict(Counter(a["identity"] for a in artifacts.values())),
        "all_attempt_evidence_status_counts":dict(Counter(x["status"] for x in tests)),
        "counts_note":"All-attempt counts include baseline failures, retries and repeated checks; they are not unique current-code certification counts.",
        "routes":route_rows,"evidence_artifacts":{k:{q:v for q,v in a.items() if q!="rows"} for k,a in artifacts.items()},
        "unresolved":["AL V.sig/V.sigma dispatch and plug-in versus conjugate scale-factor definition",
            "exAL Delta coefficient moment coherence and extreme truncated-normal approximation", "transfer coefficient timing versus canonical notes", "full dynamic joint posterior approximation accuracy", "historical dirty source/package attribution",
            "coverage beyond the explicitly exercised policy/guard signatures"],
        "not_run":["full-history quantile refits","article result promotion","real-data subset fits","all 42 native probability/route fits"],
        "conditional_work_reason":"Proven implementation defects already justify affected refits. Remaining method decisions precede longer diagnostics; real data and blanket tail expansion add no necessary diagnosis at this stage."}
    summary["structured_candidate"]={"status":"isolated_component_comparison; not_enabled_in_production_drivers",
        "evidence":{c:{k:v for k,v in selected(c).items() if k!="rows"} for c in structured_cases if selected(c)},
        "preserved_reference_commit":"f3cd08b",
        "interpretation":"Frozen-coordinate accuracy and coherence are separate from full-driver convergence, variational draws and predictive performance."}
    write_json(out/"execution_summary.json", summary)
    print(json.dumps({k:summary[k] for k in ("models","slots","attempt_count","charged_seconds","protected_unchanged_all_attempts")}))


if __name__ == "__main__":
    main()
