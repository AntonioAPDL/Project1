# Project1 Research Workflow

This live research repository contains the study-specific workflow for the revised article
``Bayesian Quantile-Based Correction and Synthesis of River Flow Forecasts``.
It connects the reusable `exdqlm` estimation package to the Santa Cruz River
forecasting analysis, generated tables, figures, and cross-repository
validation checks.

The public journal-facing reproducibility bundle is the curated export at
`https://github.com/AntonioAPDL/san-lorenzo-exdqlm-reproducibility`. It is
generated from this workspace by
`scripts/export_san_lorenzo_exdqlm_reproducibility.py`.

## Reproducibility Contract

The active article checkout is now `Evironmetrics----Corrected-3/`, linked to
`https://github.com/AntonioAPDL/Evironmetrics----Corrected-3`.
`Evironmetrics---REVISED-DOC-Corrected-2/` preserves the submitted snapshot.
The active binding is `config/article_repository_binding.json`; publication
writers verify the destination repository before changing article assets.

Use `python3 -B scripts/article_repository_binding.py --check-write-target` to
verify the active checkout, and
`python3 -B docs/article_repository_migration_20261108/run_checks.py --report-dir /tmp/NEW_article_checks`
for the combined article checks. The older dated campaign wrappers remain
historical execution evidence. Migration identities, verification and usage are
documented in `docs/article_repository_migration_20261108/README.txt`.

The current revision uses a three-layer software and reproducibility contract:

1. Reusable estimation routines are provided by the CRAN R package `exdqlm`
   version 1.1.0: `https://CRAN.R-project.org/package=exdqlm`. The package
   methods and software interface are described in the accompanying arXiv paper:
   `https://arxiv.org/abs/2607.22760`.
2. The clean public reproducibility repository,
   `https://github.com/AntonioAPDL/san-lorenzo-exdqlm-reproducibility`,
   contains the curated study-specific workflow, compact staged inputs,
   manuscript-facing outputs, provenance, and validators exported from this
   live workspace.
3. The revised article repository freezes manuscript-facing figures, tables,
   generated TeX fragments, and compact provenance manifests.

The permanent archive DOI for this workflow is pending final revision freeze.
The archive should be minted only after the article, corrections response,
generated assets, and validation gates are final.

Canonical documentation:

- Current input-evidence work: [GEFS exception recovery, native pilot and held overlay](docs/model_audit/gefs_exception_recovery_execution_20261213.md),
  with its [bounded plan](docs/model_audit/gefs_exception_recovery_plan_20261213.md).
- Prior [GEFS archive-date audit and next actions](docs/model_audit/gefs_archive_timing_execution_20261213.md),
  with the [bounded execution plan](docs/model_audit/source_timing_execution_plan_20261213.md).
- `repro/run/REVISION_SOFTWARE_REPRODUCIBILITY_CONTRACT_20260615.md`
- `docs/current_authority_refresh_runbook.md`
- `docs/software_reproducibility_release_plan_20260615.md`
- `docs/workflow_archive_readiness_20260615.md`
- `repro/run/CANONICAL_REVISED_ARTICLE_WORKFLOW.md`
- `repro/ENV_LOCK_STRATEGY.md`

## Data And Artifact Scope

Large runtime outputs, raw forecast archives, `.RData` objects, generated
reports, and basin-specific local data products are intentionally not tracked in
this repository. Applying the workflow to another basin requires staging the
corresponding observations, current forecast products, and covariates.
Reproducing the retrospective validation design additionally requires
constructing a basin-specific, version-consistent archive that aligns
historical observations, retrospective products, issued forecast products,
forecast-window covariates, product versions, spatial extraction rules, and
source-specific forecast horizons.

Run-scoped environment captures are the active reproducibility mechanism until
the planned formal `renv` migration is complete.

The current [successor repair plan](docs/model_audit/gefs_successor_usage_repair_plan_20261211.md)
and [execution record](docs/model_audit/gefs_successor_execution_20261211.md)
preserve the first zero-HTTP qualification failure and correct its missing
helper API method. All 137 focused tests and the actual read-only 512 MiB
historical replay passed. A separate real callback qualification and timing
assessment remain necessary before new acquisition; all quotas, previous
costs, source requirements and fitting gates remain unchanged.

The preceding input-preparation stage follows the
[postclosure review plan](docs/model_audit/gefs_postclosure_review_plan_20261211.md)
and [actual execution record](docs/model_audit/gefs_postclosure_review_execution_20261211.md).
The **128-parent batch is closed and independently accepted**: all 244 new
requests returned HTTP 200 with zero uncertain charges. The original
inherited-clock HOLD remains preserved alongside its separate
[actual-grant acceptance](docs/model_audit/gefs_metadata_clock_acceptance_plan_20261211.md).
The read-only handoff observer also completed successfully. The resulting
**137/960 verified records** leave **823 records and 1,642 queries**, carrying
all three ledgers and **254 charged requests**.

The compact [handoff](docs/model_audit/gefs_metadata_handoff_execution_20261211.md)
was saved immutably through the original counted resource guard. The
[representative inventory benchmark](docs/model_audit/gefs_closed_inventory_benchmark_20261211.md)
compares the isolated accounting candidate on actual closed trees; it is not
complete resource-callback qualification. Its **0.410-second median paired
saving** failed the fixed 0.5-second advancement criterion, so the default
inventory is retained. The [finite successor plan](docs/model_audit/gefs_successor_execution_plan_20261211.md)
specifies new source-bound qualification and bounded overnight supervision. A
[successor contract](docs/model_audit/gefs_successor_collection_contract_20261211.md)
specifies exact remaining modes, inherited costs, finite supervision and
unchanged resource obligations. Another acquisition needs its appropriate
qualification and a separate prospective finite authority. Scientific input
eligibility and model fitting retain their separate requirements.

The preceding [bounded continuation](docs/model_audit/gefs_bounded_continuation_plan_20261211.md)
and [reader recovery](docs/model_audit/gefs_bounded_reader_recovery_execution_20261211.md)
document the actual 512 MiB qualification, admitted scope and preserved earlier
reader failure. The [parallel handoff preparation](docs/model_audit/gefs_metadata_handoff_execution_20261211.md)
passed all 237 combined tests before this actual closeout.
The preceding
[strict role-format and retained-pilot recovery plan](docs/model_audit/gefs_role_compatibility_recovery_plan_20261211.md),
with its [execution record](docs/model_audit/gefs_role_compatibility_recovery_execution_20261211.md).
The strict adapter recovered the original pilot from saved responses without
repeating its requests. Its actual 512 MiB offline qualification passed, followed
by the registered eight-parent service sample: **nine parents verified, eight
new requests and ten cumulative actual requests**, all settled. The previous
pilot HOLD and all original costs remain preserved. The correction continues the
[metadata memory recovery](docs/model_audit/required_weather_memory_recovery_plan_20261211.md)
within the
[required-weather continuation plan](docs/model_audit/required_weather_continuation_plan_20261211.md),
with its [execution record](docs/model_audit/required_weather_continuation_execution_20261211.md).
The auxiliary individual-member inventory stopped with 3,552 indices missing;
its settled failure and all prior spending remain preserved. Independently
verified mean/control dependencies permit the required historical metadata
checks to proceed through a new source-bound partial-accounting certificate.
That nine-parent packet is complete; no producer from it remains running. Scientific source
acceptance and model fitting remain separate. The earlier
[bounded service continuation](docs/model_audit/gefs_service_continuation_plan_20261211.md),
[execution record](docs/model_audit/gefs_service_continuation_execution_20261211.md)
and unlaunched
[metadata r01 plan](docs/model_audit/gefs_service_metadata_plan_20261211.md)
are retained as historical evidence.
Later bulk metadata preparation must bind and reuse the strict role adapter;
the frozen worker's original role-text check is retained for provenance and
is not the corrected standalone entrypoint.
The [remaining-metadata cost plan](docs/model_audit/gefs_remaining_metadata_cost_plan_20261211.md)
distinguishes the first 960-parent packet from the wider study, prices the
remaining work, and specifies the next accounting and execution boundary.
The preceding
[prospective flexible storage plan](docs/model_audit/gefs_flexible_storage_plan_20261211.md),
with its [execution record](docs/model_audit/gefs_flexible_storage_execution_20261211.md),
credits already consumed storage while preserving unused allowances, the
30 GiB minimum reserve, successful caches and the stopped collector's failure
evidence. The preceding
[GEFS service-failure recovery plan](docs/model_audit/gefs_503_recovery_plan_20261210.md)
and [execution record](docs/model_audit/gefs_503_recovery_execution_20261210.md)
preserve its initial fixed-reserve policy and qualified recovery algorithms.
The preceding [first-origin acquisition and NWM correspondence plan](docs/model_audit/acquisition_envelope_nwm_inquiry_plan_20261210.md)
and [execution record](docs/model_audit/acquisition_envelope_nwm_inquiry_execution_20261210.md)
remain historical evidence.
The [completed v2 loader and pricing stage](docs/model_audit/nwm_loader_release_preparation_execution_20261210.md)
records the nine-model synthetic mappings and scoped native-version evidence.
Earlier nine-model calibration preparation is tracked in
[the authenticated NLDAS qualification record](docs/model_audit/nldas_authenticated_access_execution_20261207.md).
The [historical-input qualification](docs/model_audit/historical_input_qualification_execution_20261207.md)
and [earlier execution record](docs/model_audit/calibration_next_stage_execution_20261207.md)
preserve preceding evidence, alongside the [study plan](docs/model_audit/calibration_validation_plan.md) and
[direct-plus-transfer implementation](docs/model_audit/direct_regression_transfer_execution.md).
Source qualification, bounded synthetic checks and approved fitting campaigns
have separate evidence and status; preparing inputs does not authorize refits.

## Validation

Core cross-repository gates from the workflow repository are:

```bash
scripts/validate_current_authority_sync.sh
python3 scripts/validate_publication_freeze.py
python3 scripts/validate_revision_cross_repo_wiring.py --after-patch
```

Use `scripts/validate_current_authority_sync.sh --compile` before committing a
deliberate authority refresh that changes rendered PDFs. The revised article
and corrections response have their own compile/test gates; see the current
authority refresh runbook and revision software reproducibility contract for
the full checklist.

## Legacy Figure Helper

The old headless figure script is retained for compatibility only. For current
revision assets, use the canonical workflow runbook and article-side refresh
helpers instead of direct notebook or one-off copying.

```bash
Rscript scripts/check_inputs.R
scripts/run_environmetrics_figures_bg.sh
tail -f repro/logs/script_runs/<RUN_ID>/run_log.txt
```
