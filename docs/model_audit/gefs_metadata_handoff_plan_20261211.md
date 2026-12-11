# Closed-batch handoff and isolated accounting investigation

This stage implements the parallel preparation recommended after the
[reader-recovery execution](gefs_bounded_reader_recovery_execution_20261211.md).
The current 128-record collector, frozen physical sources, authority, resource
limits and independent acceptance waiter continue unchanged. This plan grants
no native-data acquisition, source adoption, calibration or model fitting.

## Audit and decisions

At 15:21 Pacific on December 11, 59 records had been captured. The growing
ledger contained 108 requests and 107 settlements; the last request was still
in progress. Parent, child, original observer and acceptance waiter were live.
These are captured records, not final verified completion. A growing ledger
must be read as a complete-line prefix with in-flight reservations retained;
a status observation cannot be treated as a terminal ledger audit.

The existing manifest builder deliberately requires nine completed records,
two prior runs and 951 remaining records. The controller deliberately grants
only 128 records. Neither may be silently reused for the expected 823-record
successor. In addition, the frozen worker rejects a HOLD receipt even when a
separate certificate subsequently establishes an exact clock-only rejection.
A successor needs explicit certificate-aware prior accounting, while preserving
all original receipts and costs. The saved acceptance certificate must be
validated historically; an expired acquisition grant must never be renewed by
calling its old live admission routine.

Fresh inventory averaged 7.54 seconds of each 9.19-second callback in the
completed qualification. The current scanner already traverses once. An
isolated experiment may batch arithmetic by shared group mask. It must retain
fresh observations, unchanged fingerprints, mutation/alias refusal and all
file-only versus directory-inclusive accounting conventions. A tiny-fixture
CPU improvement alone cannot justify deploying it or claiming a production
speedup; full-tree timing and actual resource qualification come after closure.

## Work and acceptance criteria

1. **Preserve the active run.** Create separate physical worktrees. Inventory
   current immutable source identities, process/start identities and protected
   article/fit references. Do not edit active controls, acquire their locks,
   scan the full campaign tree or initiate another provider request.
2. **Provide an honest read-only status tool.** Report exact process state,
   observed captured files, complete ledger lines, requests, responses,
   settlements and pending requests. Treat progress as advisory. Refuse
   malformed evidence and mismatched process/source bindings. While active,
   report the final acceptance and exact successor scope as pending.
3. **Prepare a certificate-aware handoff builder.** After all original owners
   close and the existing independent acceptance certificate exists, replay
   all three metadata ledgers once, verify all 137 completed records against
   original tasks/ranges/provenance, reconcile 254 requests and all body/header
   spending, and reconstruct the full original exact-query ancestry. Preserve
   any original HOLD and bind its separate acceptance certificate explicitly.
   Derive the remaining task indices and exact query projection from the
   immutable 960-task plan: expected 823 records, 819 requiring both queries,
   four requiring HEAD only, and 1,642 queries. Never invent a completed record,
   reset an allowance, credit a request twice or grant an automatic retry.
4. **Keep the handoff compact and non-executable.** Store immutable input
   references, original row indices, independently reconciled counters and
   canonical digests instead of copying large task definitions or ledgers.
   Reconstruct and compare its complete derived scope when validating it.
   A finite observer may wait for acceptance and print the derived handoff to
   its retained output. It must perform no runtime writes, network activity,
   lock acquisition or acquisition launch. A new production authority remains
   a separate step after closeout, actual qualification and fresh costing.
5. **Exercise meaningful isolated failures.** Cover complete normal and exact
   clock-only HOLD fixtures, partial completion, missing acceptance, live
   owners, source/evidence changes, duplicate/extra/missing ledger queries,
   unsettled or uncertain charges, false typed permissions, counter reset,
   wrong ranges/provenance and exhausted historical attempts. Cover a status
   snapshot taken during an in-flight or partially written final ledger line.
   Tests cannot contact providers or change the active runtime.
6. **Investigate accounting separately.** Compare baseline and mask-batched
   accumulators on small generated trees, with exact per-group counts,
   allocations, logical bytes, fingerprints and refusal behavior. Interleave
   matched repetitions and report CPU and peak-memory methodology. Adopt no
   production change without a representative post-closure benchmark and an
   actual 512 MiB qualification preserving every original resource check.
7. **Monitor and close out.** Run the read-only observer with an explicit
   finite deadline and memory/output limits. Inspect launch identity and
   initial state. After acceptance, analyze the handoff and preserve all old
   terminal records. If collection or acceptance fails, report that failure
   and retained partial work; do not restart it. Record tests, commands,
   source identities, observations and remaining gates in the execution record.
8. **Integrate reviewed work.** Commit sources and documentation, run focused
   regression checks, independently review the diff, push and merge through a
   PR, then update main without touching its existing user changes. Keep bound
   physical worktrees available to running and future historical validators.

## Next acquisition decision

The current batch retains its 17:30 Pacific review and 18:00 resource expiry.
Those clocks are not extended here. The successor must have a new explicit
prospective finite window, source, exact output namespace and fresh actual
resource qualification, inheriting all original cumulative costs and retention
obligations. The current 1,896-request lifetime cap leaves exactly 1,642 first-
pass requests after successful closeout; this leaves no discretionary retry
capacity. Existing scientific source/publication requirements remain in force.

Results and reproducible commands belong in the
[handoff execution record](gefs_metadata_handoff_execution_20261211.md).
