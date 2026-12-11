# GEFS index service-failure recovery: final staged plan

December 10, 2026, Pacific. Baseline main `3b546042158a780b201f807f4b18fd08900868cf`
(PR #48). The user authorizes implementation, bounded acquisition and safe
background execution, with preparation decisions delegated. Replacement model
fits remain outside this stage. This plan supersedes the previous recommendation
to wait for the collector: that collector has now stopped and will not resume
without a new continuation.

## Diagnosis and preserved evidence

At 22:57:59 Pacific, AWS returned HTTP 503 for the index
`gefs.20221128/00/atmos/pgrb2ap5/gep28.t00z.pgrb2a.0p50.f348.idx`.
This was the first lifetime attempt for that exact URL. The collector retained
166,368 qualified tasks and one previously approved quarantine, leaving 7,231
tasks unvisited. Its terminal receipt is a failure. Both the settlement waiter
and finite observer subsequently closed on HOLD; none is still collecting.

The original lifetime ledger is 178,672,028 bytes, SHA-256
`97aa9e3845013863c1ee3ab792e8c4a809fab85672624ecf4a23661f0b5a36eb`.
Its prefix, old source bindings, receipts, authorities, plans and successful
caches are immutable ancestry. New attempts append to that same lifetime ledger.
The old Budget releases the failed request's application-read reservation on
`request_error`; the invocation correctly retains it as unsuccessful because
there is no `request_complete`. Those facts are compatible and do not establish
a qualified index or successful phase.

The inherited transport counts application-read body bytes. It did not retain
the unread 503 body or all response headers. Its reported zero uncertainty is
not a measurement of zero raw network traffic. Preserve this accounting scope
and all spent attempts; do not invent a retroactive exact wire charge or alter
the qualified transport to read error bodies in this recovery.

## Stages and gates

| Stage | Implementation | Required result before proceeding |
|---|---|---|
| 1. Preserve and admit | Verify failed receipts, ledger prefix, inactive old process identities and locks, original resource/source bindings and the exact remaining inventory. Create a separate source-bound recovery authority. | No concurrent owner; original failure unchanged; new allocation fits all existing reservations and the unchanged expiry. |
| 2. Test the new continuation | Exercise exact-URL retry selection, exhausted attempts, second 503, other service/structural stops, changed source identities, cache reuse with zero HTTP, expiry, costs/diagnostics counted once and partial-versus-complete states. | Only affected small tests pass; independent code/accounting review approves the frozen source. No real request during tests. |
| 3. Retry one exact request | Permit only the previously failed URL's second lifetime GET through the unchanged qualified transport and native inventory checks. | Valid HTTP 200 and the correct complete index. Another 503, exhausted attempts, unexpected redirects, 4xx/service stop or changed/malformed source stops recovery. No extra quarantine or alternate host. |
| 4. Qualify continuation | Use a small additional window of at most 63 new attempts; the retry plus window therefore uses at most 64 attempts. Reuse successful caches rather than repeating requests. | Recorded bounded closeout, unchanged cumulative limits and independently checked task/request accounting. A failed window does not authorize a larger run. |
| 5. Continue in background | Launch one durable owner for the remaining absent descriptors, with new PID/start identity, progress/heartbeat and finite monitoring. | Missing requests only; original URL/range lifetime cap of two attempts, one worker, source/index/storage limits and stop rules remain binding. No automatic process restart. |
| 6. Reconcile and hand off | Independently combine old retained evidence and the new continuation; verify each selected task and all failed-attempt ancestry. | Exactly 173,600 visited, 173,599 qualified, the same one quarantine, and 49 complete campaign origins plus one partial origin. No fabricated old success receipt. |
| 7. Execute the bounded follow-on | After the new terminal proof passes, use an explicit adapter for the closed metadata waiter's new lineage. Reuse the frozen worker's request/Budget/selector/ownership primitives. | Fresh one-parent pilot, independent readback, then at most eight additional parents; at most nine parents/18 attempts in total. No historical native GRIB GET or source adoption. |
| 8. Preserve and integrate | Retain actual source, authority, test, launch and result hashes; check protected objects and article; commit, push and merge through expected-head verification. | Main/remote agreement; user changes and reference results intact; background processes bound to retained source paths. |

The 50-origin index inventory is distinct from the 51-origin numerical-input
study. Completion of this index stage does not qualify historical publication,
release a real model bundle or calibrate/refit a model.

## Exact remaining scope and resource decisions

| Study origin | Missing indices | Expected successful response bytes from retained inventory |
|---|---:|---:|
| 2022-11-29 | 287 | 1,500,204 |
| 2022-12-14 | 3,472 | 18,132,949 |
| 2022-12-25 | 3,472 | 18,132,054 |
| Total | 7,231 | 37,765,207 |

These are inventory expectations, not a new allowance or completion guarantee.
The existing index body allowance has 230,868,898 bytes remaining at failure.
Every new attempt must still pass the durable Budget; the blanket 128 KiB
per-response worst case cannot be multiplied into a larger campaign allowance.
Five previous diagnostic attempts / 10,076,160 body bytes remain counted once.

The new sibling runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_503_index_recovery_20261210_r01/`.
It requires admission for a separate **32 MiB** bound: control 4 MiB, indices
24 MiB and monitor 4 MiB. The ancestral ancillary ceiling becomes 200 MiB from
168 MiB; the candidate ceiling remains 4 GiB. Preserve the existing campaign's
40 GiB retention, the old partial runtime's 64 MiB, the diagnostics' 32 MiB and
all prior free-space obligations. The new space holds code, compact proofs and
the three remaining origin plans; it does not duplicate 46 complete plans or
index payloads. Shared campaign caches and ledger remain in their original
reserved location. Account actual allocation as well as logical size.

The metadata adapter's control belongs under the new monitor packet. Its two
fresh result directories use the already reserved original metadata area:
`run=503_recovery_pilot_r01` and `run=503_recovery_inventory_r01`. This preserves
the existing 24 MiB metadata retention and 32 MiB scratch reservation rather
than creating a second allowance. Old unused acquisition must be proved, not
assumed. The adapter must verify both the prior numerical result and the new
index terminal proof; the old worker's hardcoded successful-parent check cannot
be bypassed or satisfied with a rewritten failure receipt.

## Admission finding and finite waiting

The first actual admission on December 11 UTC failed before creating a new
authority or starting HTTP. The inherited resource audit reported only
`HOLD_FREE_SPACE_RESERVE`: available space was 79,587,786,752 bytes against the
original 79,792,439,296-byte floor, before the supplemental obligations. Other
project workers share this filesystem. Do not signal those workers, delete
their outputs, reduce the reserve or reinterpret available space as total free
blocks.

A separately bounded, single-use supervisor may wait on the system temporary
filesystem, which is a different device. Its compact status and logs must stay
within 1 MiB. It polls the original resource admission every 300 seconds, makes
no acquisition request and creates no new acquisition authority while held.
It must never substitute temporary-filesystem space for the data filesystem's
reserve. At the first valid admission it rechecks sources, original evidence,
ownership and deadline, then executes stages 3 and 4 sequentially before
launching the collector and finite monitor. A scientific or structural failure
ends the supervisor on HOLD; it does not retry or restart a failed stage.
The latest admission is **04:00 Pacific on December 11 (12 UTC)**, leaving four
hours before the fixed supervisory review for qualification, collection and the
bounded metadata sample. This earlier start cutoff does not extend any inherited
deadline. There is no reliable completion ETA while storage is held.

## Monitoring, time and stopping

The fixed review boundary remains **08:00 Pacific, December 11** (16 UTC), and
expiry remains **noon Pacific** (20 UTC). Check expiry before every new HTTP
boundary and allow the complete request/child and cleanup window. Monitoring
is finite, with no new child after the review boundary and no automatic restart.
Preserve the declared limits on child time, memory, retained output and logs.
Failure produces a bounded HOLD receipt using pre-reserved cleanup space.

The conditional collection estimate is about three hours after a validated
resume, plus final reconciliation and any bounded metadata work. Actual progress
must replace that estimate after launch. Provider replies and whole-input source
qualification have no reliable ETA. No new provider email is part of recovery.

See [the execution record](gefs_503_recovery_execution_20261210.md) for actual
tests, decisions, exceptions, launch identities, charges, progress and integration.
