# Accepted-metadata adapter repair and native collection

This is the implementation plan following the
[midday diagnosis](gefs_dual_site_health_20261213_midday.md). Its scope is the
missing GEFS native packet and its independently verified daily values. It does
not authorize model fitting, scientific source adoption, input-release promotion
or changes to Corrected-3. The [execution record](gefs_adapter_recovery_execution_20261213.md)
records what actually happened; the runtime receipts remain the progress source.

## Diagnosis and decisions

All 11 metadata recovery groups are accepted. Their domain contains 5,208
parents, 10,416 selected ranges and 651 daily definitions. The r02 worker failed
in preparation before publishing a manifest, granting a batch or issuing a
native request. Its expired authority and the separately sealed r01 ancestor
must remain intact. Waiting or repeating metadata retrieval cannot fix this.

The producer stores its identifier in `task.source_key`. Three adapter reads
and a synthetic fixture incorrectly assumed a top-level identifier. Repair the
consumer and its test contract, with explicit task, key, URL and optional alias
consistency checks. Do not add fields to accepted evidence. The five qualified
extraction/calculation implementations remain byte-identical; therefore reuse
their completed local and Hummingbird numerical qualification.

The former preflight checked packaging and resources without running the full
producer-to-consumer path. Make the actual composed path mandatory before
launch. The new worker independently rebuilds the manifest and compares its
canonical digest with the preflight before any grant. This directly covers the
observed failure mechanism instead of relying on additional synthetic examples.

Reuse the qualified physical Hummingbird storage parent, with **new batch
directories that must not already exist**. This refines the former request for
an entirely new remote parent: r02 created no batch directory or job, while its
storage/software evidence is already tied to the qualified parent. New local
control/native directories and a new finite authority are still required.
Fresh per-batch capacity checks remain mandatory. An empirical write/read test
is evidence of current batch capacity, not evidence of administrative quota.

## Ordered implementation and acceptance

| Stage | Work | Acceptance / response to failure |
|---|---|---|
| 1. Preserve and seal | Independently verify r02's pinned authority/controller/adapter, exact pre-dispatch HOLD, closed processes, empty native store, absent post-preparation checkpoints, frozen package and r01 receipt. Seal outside the old trees. | A distinct failure-stage verifier; unchanged legacy verifier; every file preserved; r02 and r01 logical usage counted once. Any issuance, child, unknown artifact or changed ancestor blocks the handoff. |
| 2. Repair the contract | Read the nested task identifier, verify its URL, reject malformed/mismatched aliases, and remove the invented fixture alias. | Real producer-shaped positive coverage plus missing/type/URL/alias negative checks. No numerical or scientific specification change. |
| 3. Check control flow | Share the pure layout/storage calculation between preflight and worker. Require source/authority-bound proof at launch and recheck its launch-bound identity in the worker. Bound missing-key reporting to a short field name. | Invalid/missing/changed proofs stop before planning or dispatch; no arbitrary exception payload is published. Existing concurrency, ownership, accounting and closure tests pass. |
| 4. Freeze the successor | Use fresh r03 local namespaces. Freeze all 13 source files, qualification, metadata authority, remote configuration and the r02/r01 evidence chain. | Unchanged five numerical sources, new 12-hour authority, at most 10,416 requests / 2 GiB native body / eight combined workers, existing filesystem reserves and 6 GiB joint ceiling. No reset of an earlier allowance. |
| 5. Run actual offline preparation | In a bounded child with HTTP/DNS and child creation blocked, reconstruct the accepted full manifest, serialize/parse it, partition it, validate every pilot and all local/remote/mixed worker options, including remote-unavailable fallback. | Exact field-domain/body quote, complete-day disjoint unions, finite JSON, actual source identity, complete spending ancestry and fresh resource admission. Retain only its digest/report, avoiding another large manifest copy. A failure blocks launch. |
| 6. Launch supervised pilots | Recheck SSH, empty prior remote batch domain, source/evidence identities, expiry and free space. Launch one worker with an independent watcher. Rebuild and match the preflight manifest before native HTTP. | Durable owned-process receipts; live watcher; whole-domain locks; each native batch independently validated before acceptance; failures preserve spending and stop peers safely. |
| 7. Measure and choose production | Run the ten preplanned disjoint trials, including 12 local/remote components. Include queue, capacity test, staging, execution, return and local replay in trial timing. | Smallest worker count within 10% of the best clean rate; mixed production only when its measured projected saving exceeds both 15 minutes and 10%. No assumed linear speedup. Update the ETA from measured throughput. |
| 8. Collect and close | Run the 77 remaining complete-day groups with the selected allocation. Replay every accepted batch and reconcile the exact union, requests, bytes, daily intervals and transformations. | 10,416 new native fields / 651 daily records, including physical and `log(1+x)` values, with independent final replay. Preserve HOLD on any discrepancy; retry requires a separately reconciled residual, never a blind restart. |

The preparation child has 4 GiB address space, 300/330 CPU seconds, a 32 MiB
per-file ceiling and 128 descriptors; the invocation additionally has a finite
wall limit. The campaign retains its own finite worker/watcher/child limits.
No credentials or unbounded home-directory copies enter packages or receipts.

## Monitoring and reproducibility

The execution record binds tests, source hashes, authority, handoff, preparation
proof and launch. Inspect `campaign.heartbeat.json`, `*.trial.json`,
`pilot.selection.json`, accepted-batch receipts, `campaign.final.json` and
`campaign.watch.final.json` under the r03 root. During pilots, trial completion
is the reliable progress unit. During production, report accepted fields and
remaining groups separately from the number of live Slurm jobs. A background
watcher remains active after an interactive turn ends; it does not imply that
the assistant keeps observing the run between turns.

Retain source-bound failed attempts and spent intents. Do not delete data,
clear journals, modify expired authorities, reuse completed batch identifiers,
credit hoped-for compression or spend unused expired allowances. Existing old
allocations are already reflected in observed free space; only new growth is
added to future physical reservations. Preserved logical data are counted once.

## What follows technical collection

A complete GEFS native union is one input-preparation milestone. It is not a
release of 51 common model-input bundles. The next separate stages remain:

1. Complete and qualify the conditional NLDAS history and full UTC gauge
   training history, retaining source edition/publication/quality conditions.
   The [retained NLDAS reuse record](nldas_retained_reuse_execution_20261212.md)
   preserves four responses/seven spent requests and the conditional residual
   of 331 months, 10,074 dates and 993 requests. Bind that exact residual in a
   fresh authority; do not rerun the original all-new 999-slot proposal.
2. Resolve the NWM reach/version and other source-correspondence conditions;
   provider responses may change scientific admissibility, never silently
   overwrite archived values. The [physical-input record](physical_input_readiness_execution_20261210.md)
   separates those requirements from completed technical preparation and the
   scoped provider-equivalence amendment.
3. Build the first common bundle and exercise all nine no-fit model mappings;
   then check boundary, seasonal and all 51 origins against one common schema.
   Keep [verification outcomes](verification_gauge_preparation_plan_20261210.md)
   separate from the gauge history eligible for training.
4. Freeze compact outputs and the calibration/validation specification before
   any separately approved fitting experiment. Parameter selection and the
   eventual full-model refits remain outside this recovery.

Use existing verified data while independent preparation continues. Where a
scientific gate remains unresolved, retain a conditional product and its exact
reason rather than calling it authoritative or claiming model readiness.
