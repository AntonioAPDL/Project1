# GEFS service recovery: implementation and execution

Implementation date: 9 December 2026 (Pacific). Baseline:
`4d0ece7810ac42a6fe6d8a173dbc7f9e71ed579b`.

This record implements the [recovery plan](gefs_service_recovery_plan_20261209.md).
It separates verified extraction, source eligibility and permission to fit.
Future-weather preparation does not establish an accepted common input release.
The article, saved model fits and numerical calibration settings are preserved.

## Audited starting point

The latest closed parent is
`weather_input_recovery_20261209_r01/future_mean/continue_receipt.json`,
not the earlier successful probe. Its cumulative ledger has 1,500 attempts,
102,076,900 charged response bytes, 2,446,784 index bytes, and zero pending
requests, reservations or uncertain charges. All 635 complete parents / 1,270
native fields passed the previous offline replay. Two origins are complete.

The control soil request at issue 2022-12-24 00 UTC, lead 504 h, exhausted its
two attempts with HTTP 503 and unread bodies. It remains blocked. December 25
is retained as an incomplete illustration; the regular origin calendar and
roles remain fixed. A different already-cached December parent can be closed
offline after revalidation.

## Implementation decisions

| Component | Decision and reason |
|---|---|
| Continuation | One schema-versioned collector, with explicit immediate-parent and root lineage; previous frozen producers remain intact. |
| Accounting | Carry the entire cumulative ledger forward; compare locked family ownership using manifest and receipt identities, including zero-spend generations. |
| HTTP 503 | Defer after the first failure instead of immediately spending the remaining attempt. Preserve `Retry-After`, exact-key limits and the shared execution deadline. |
| Exhausted request | Hold the affected origin and continue eligible origins; do not change a range, URL or issue to reset the request history. |
| Qualification | Recover retained evidence offline, then qualify missing indexes, native transport, and one complete origin in separate finite windows. |
| Export | Pause acquisition at a settled origin boundary, replay its 448 fields, and prepare its compact typed summary before resuming. |
| Numerical calculations | Retain the qualified native decoder, mean/control arithmetic, physical daily operators and R reader; test the new lineage handling separately. |
| Sources | Keep historical editions, publication evidence, spatial support and source acceptance as independent requirements. |

The previously stated requirement to recover original NLDAS editions is now
recorded in the machine-readable readiness contract. This records an existing
user decision; it does not claim that those editions have been recovered.
The finite provider observation and unresolved component requirements are in
the [source handoff](gefs_service_source_handoff_20261209.md).

## Reproducibility and preservation

The implementation uses the isolated branch
`audit/gefs-service-recovery-20261209`. Runtime evidence is under:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01/
```

`preservation.r01.json` records the initial article, repository and user-file
identities. `preservation_health.before.r01.json` verifies all 50 protected
objects and the article/user files; its overall HOLD reflects the old failed
controller. It is not evidence about a newly launched controller.

Each execution window must bind its exact frozen source, manifest, producer
qualification, cumulative ledger before acquisition, limits and preceding
gate. Window receipts bind settled ledger prefixes; completed origins retain
their actual producing manifest and source. No generic adapter relabels an old
origin as produced by the new collector.

## Verification and execution status

The final frozen sources passed **261 checks**: 117 connected collector,
accounting and transport tests, 25 monitor tests, 58 R assertions and 61
readiness tests. Earlier failing regression reports are retained beside the
passing reports. The independent review identified and verified corrections to
shadowed ancestor records, inherited deadlines, standalone partial fields and
the distinction between cache reuse and new wire requests.

`final_source_review.r01.json` binds the final tested source identities and
reports. The canonical collector SHA-256 is
`8d187be7128940c268bde70f1992cb03d7edb6ff4b78db0d4f88718a6144d49d`.
The producer qualification and consumer closure were frozen before acquisition.

A follow-up portability check adds the exact legacy reference to the repository
without altering existing source bytes or the live frozen closure. Its 50-case
follow-up suite passes (the 49 collector/accounting regressions plus one new
offline-import check with the external runtime absent). Thus there are **262
distinct checks**, with the overlap in the follow-up suite stated explicitly.
See `repository_reference_tests.r01.xml` and the
[reference protocol](gefs_service_recovery_protocol_20261209.md).

The new converter passed actual-data qualification on the preserved January
and October origins: **112 physical values match exactly**, and both complete
RDS outputs are byte-identical to their earlier outputs. Qualification copies
are separate; production continues to reference the unchanged original files.
See `consumer_r01/actual_converter_parity.r01.json`.

Offline recovery then redecoded retained evidence and closed the cached
December control-720 parent: **636 parents / 1,272 native fields**, zero new
requests and the unchanged 1,500-attempt ledger. December has 188 / 224 parents.
The two complete inherited origins retain their actual old producer receipts.
See `future_mean/offline_recovery.json` and `future_mean/cache_inventory.json`.

The index, native and complete-origin qualification results are recorded below
from their actual settled receipts. The qualified outer monitor currently
requires the February 7 pilot; changing that pilot requires qualification of
the corresponding monitor policy as well.

| Gate | Observed result |
|---|---|
| F1 indexes | Passed at 18:49 Pacific: 224 indexes verified, 112 new requests, 593,215 additional body bytes; no pending or uncertain accounting. |
| F2 native probe | Passed at 18:51 Pacific: 25 requests / 25 verified new fields, 2,218,904 bytes. The checkpoint preserves 648 complete parents plus one standalone field: 1,297 fields in total. |
| F3 complete pilot | Passed: 224 parents / 448 fields / 28 daily rows, complete native replay and validated R conversion. F3 added 423 requests / 40,795,789 bytes; including F2, exactly 448 native requests / 43,014,693 bytes were used. |

The settled F1/F2 receipts are under `future_mean/windows/f1_indexes_r01/` and
`future_mean/windows/f2_native_r01/`. `f1_assessment.r01.json` and
`f2_assessment.r01.json` record the independent root checks before advancement.

`f3_assessment.r01.json` records the complete pilot gate. The closed pilot
boundary has 2,060 lifetime attempts, 145,684,808 charged bytes, zero uncertain
charges and no pending requests/reservations. All inherited accounting remains
included. There are now **three complete future-weather origins**, with 860
complete parents / 1,720 native fields including incomplete December evidence.

## Physical output analysis

The prepared values have complete T+1 through T+28 calendars, nonnegative
precipitation and soil fractions within [0,1]. Independent native replay and
the existing R reader passed. The observed forecast summaries are:

| Origin | 28-day precipitation (mm) | Soil range (m³/m³) |
|---|---:|---:|
| 2021-01-23 | 177.718 | 0.229960–0.311379 |
| 2021-02-07 | 54.844 | 0.219903–0.248573 |
| 2021-10-05 | 20.145 | 0.095202–0.144282 |

These summarize forecast quantities and physical checks; they are not skill
scores against observations or evidence that the historical sources qualify.
`pilot_physical_analysis.r01.json` retains full-precision values and each
origin's actual producer/completion references.

## Continuing acquisition and remaining work

After all three gates passed, `collect_r01` was launched under the frozen
monitor. At approximately **19:05 Pacific**, monitor PID **998780** and worker
PID **998796** were active, acquiring indexes for the next origin, with empty
monitor stderr and zero uncertain charges. Free space was **80.865 GiB**,
above the 74.3125 GiB joint guard. This is a dated running observation, not a
claim that the remaining downloads are complete.

Coverage is **3 complete / 47 pending eligible / 1 held**, out of the unchanged
51 origins. The best possible closure under the unchanged exhausted-request
policy is 50 complete plus December held. Other service holds remain possible.
Each new complete origin is replayed and converted immediately. No process
restart or budget renewal is automatic. The inherited execution deadline is
**10 December 2026, 18:46 Pacific**.

The exact detached command, source/authorization identities and deadline are in
`detached_collection_launch.r01.json`. Current state is in
`future_mean/progress.json` and
`future_mean/windows/collect_r01/monitor/status.json`. Settled termination will
produce `future_mean/windows/collect_r01/receipt.json`, its monitor receipt and,
when the generation closes, `future_mean/campaign_receipt.json`.

Historical/source eligibility and the first accepted common input release
remain **HOLD** for the precise component reasons in the
[source handoff](gefs_service_source_handoff_20261209.md). That handoff records
the named CFS route and evidence-bounded NLDAS/ERA5 alternatives. It does not
relax the originals-only instruction or promote numerical preparation to
scientific source acceptance.

Replacement model fitting remains unlaunched and requires the separate approval
specified for full-data replacement runs.
