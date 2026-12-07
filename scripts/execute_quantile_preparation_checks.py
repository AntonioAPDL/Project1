#!/usr/bin/env python3
"""Reproduce bounded synthetic preparation; never run or promote full-data fits."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_quantile_model_audit as supervisor

def protected_output_roots():
    roots={ROOT.resolve(),supervisor.ARTICLE.resolve(),supervisor.ARTICLE.resolve().parent}
    pointer=ROOT/"config/he2_current_authority.json"
    if pointer.is_file():
        data=json.loads(pointer.read_text())
        for key in ("article_root","campaign_root"):
            if data.get(key): roots.add(Path(data[key]).resolve())
        manifest=Path(data.get("publication_manifest",""))
        if manifest.is_file():
            for row in csv.DictReader(manifest.open()):
                for key in ("run_root","artifact_run_root"):
                    if row.get(key):
                        run=Path(row[key]).resolve()
                        roots.add(run.parent.parent if run.parent.name=="runs" else run)
    return roots

def plan(out: Path, archive: Path):
    fixture = out / "fixture"
    jobs = []
    def add(name, command, tier="A", seconds=90, evidence=None):
        jobs.append(dict(name=name, command=command, tier=tier, seconds=seconds,
                         evidence=str(evidence) if evidence else None))
    add("fixture", [sys.executable,"scripts/prepare_quantile_audit_fixtures.py",str(fixture)], seconds=20)
    add("stable_moments", ["Rscript","--vanilla","scripts/run_quantile_stable_moments_audit.R",
        "--repo-root",str(ROOT),"--output-dir",str(out/"stable_moments")],
        evidence=out/"stable_moments/stable_moments_summary.json")
    add("factor_engine", ["Rscript","--vanilla","scripts/run_quantile_factor_engine_checks.R",
        "--repo-root",str(ROOT),"--output-dir",str(out/"factor_engine"),"--suite","all"],
        seconds=150,evidence=out/"factor_engine/factor_engine_summary.json")
    add("cran_distributions", ["Rscript","--vanilla","scripts/run_quantile_cran_distribution_checks.R",
        str(archive),str(out/"cran_distributions")],seconds=120,evidence=out/"cran_distributions/evidence.json")
    add("preparation_contracts", [sys.executable,"-m","pytest","tests/python/test_quantile_replacement_preparation.py",
        "tests/python/test_execute_quantile_preparation_checks.py",
        "-q","-p","no:cacheprovider"],seconds=60)
    add("cran_source_review",[sys.executable,"scripts/prepare_quantile_replacement.py","review-cran",
        "--config",str(out/"effective_preparation.json"),"--tarball",str(archive),
        "--output-dir",str(out/"cran_source_review")],seconds=30)
    for probability in (.5,.05,.95):
        for route in ("U","drop","keep"):
            for family in ("al","exal"):
                name=f"{route}_{family}_p{round(100*probability):02d}"
                output=out/"integration"/name
                add(name,["Rscript","--vanilla","scripts/run_quantile_audit_integration.R",
                    route,family,"sample",str(fixture),str(output),str(probability),"short","structured_ig"],
                    tier="B",seconds=240,evidence=output/"evidence.json")
    add("independent_output_checks",["Rscript","--vanilla","scripts/check_quantile_preparation_outputs.R",
        str(out),str(out/"independent_output_checks")],seconds=90,evidence=out/"independent_output_checks/evidence.json")
    add("driver_contracts",["Rscript","--vanilla","scripts/run_quantile_driver_hook_checks.R",
        str(fixture),str(out/"integration/U_al_p50/after_sampling.rds"),str(out/"driver_contracts")],
        evidence=out/"driver_contracts/evidence.json")
    add("regressions",["Rscript","--vanilla","scripts/run_quantile_audit_regressions.R",str(out/"regressions")],
        seconds=150,evidence=out/"regressions/regression_summary.json")
    add("prepare",[sys.executable,"scripts/prepare_quantile_replacement.py","prepare",
        "--repo-root",str(ROOT),"--config",str(out/"effective_preparation.json"),
        "--output-dir",str(out/"preparation")],seconds=90)
    add("verify",[sys.executable,"scripts/prepare_quantile_replacement.py","verify",
        "--bundle",str(out/"preparation")],seconds=90)
    return jobs

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--cran-tarball",type=Path,required=True)
    parser.add_argument("--execute",action="store_true",help="Run only the declared small synthetic checks")
    args=parser.parse_args(argv)
    out=args.output.expanduser().resolve()
    if any(out==p or p in out.parents for p in protected_output_roots()):
        parser.error("Evidence must be outside source, article and protected reference campaign roots")
    jobs=plan(out,args.cran_tarball.expanduser().resolve())
    document=dict(scope="bounded_synthetic_preparation",history_rows=48,full_data_execution_permitted=False,
                  publication_changes_permitted=False,jobs=jobs)
    if not args.execute:
        print(json.dumps(document,indent=2));return
    if out.exists(): parser.error("Use a new output directory; earlier evidence is never overwritten")
    if not args.cran_tarball.is_file(): parser.error("The pinned source archive is required")
    out.mkdir(parents=True)
    config=json.loads((ROOT/"config/quantile_replacement_preparation.json").read_text())
    config["cran_review_directory"]=str(out/"cran_source_review")
    supervisor.write(out/"effective_preparation.json",config)
    supervisor.inventory(out)
    wrapper_sources={}
    for relative in ("scripts/execute_quantile_preparation_checks.py", "scripts/run_quantile_model_audit.py",
                     "tests/python/test_execute_quantile_preparation_checks.py"):
        path=ROOT/relative
        wrapper_sources[relative]=supervisor.sha(path)
        target=out/"wrapper_sources"/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,target)
    supervisor.write(out/"wrapper_source_manifest.json",wrapper_sources)
    supervisor.write(out/"execution_plan.json",document)
    for job in jobs:
        if any(supervisor.sha(ROOT/p)!=h for p,h in wrapper_sources.items()):
            supervisor.write(out/"closeout.json",dict(status="dependent_work_stopped",
                case=job["name"],reason="controller_source_changed",
                full_data_fits_started=0,publication_changes=0))
            raise RuntimeError("Preparation controller source changed; dependent work is stopped")
        receipt=supervisor.run(out,job["name"],job["command"],job["seconds"],job["tier"],
            Path(job["evidence"]) if job["evidence"] else None,env_extra={"PYTHONDONTWRITEBYTECODE":"1"})
        counts=receipt.get("evidence_counts") or {}
        print(json.dumps({k:receipt.get(k) for k in ("case","status","charged_seconds","evidence_counts")}),flush=True)
        if receipt["status"]!="process_completed" or any(counts.get(k,0) for k in ("fail","inconclusive","not_run")):
            supervisor.write(out/"closeout.json",dict(status="dependent_work_stopped",case=job["name"],
                full_data_fits_started=0,publication_changes=0))
            raise SystemExit(1)
    preserved=supervisor.protected()==json.loads((out/"source_manifest.initial.json").read_text())["protected"]
    supervisor.write(out/"closeout.json",dict(status="bounded_preparation_complete" if preserved else "preservation_failed",
        full_data_fits_started=0,publication_changes=0,protected_unchanged=preserved))
    if not preserved: raise SystemExit(1)

if __name__=="__main__":main()
