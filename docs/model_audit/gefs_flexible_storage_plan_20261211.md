# GEFS recovery: prospective flexible storage policy

The user explicitly authorizes replacing the fixed reservation with a more
flexible cap. This plan changes storage admission for the existing index-only
recovery and bounded metadata sample. It does not enlarge a download allowance,
authorize native fields or model fits, change the article, or renew a deadline.
Baseline main is `702c392126532c33f2ebc87c803ea106d953298e` (PR #49).

## Finding

The previous 74.3125 GiB free-space floor reserved 30 GiB untouched, the full
40 GiB earlier campaign allowance, the full 4 GiB candidate allowance and
320 MiB scratch. Actual files had already reduced available filesystem space,
but the rule continued to reserve each entire allowance again.

The earlier campaign contains 1,362,264,091 logical bytes and approximately
2,443,685,888 allocated bytes including directories. Tiny index files explain
much of the difference. This is evidence for crediting consumed capacity; it
does not justify reducing or renewing the original 40 GiB logical cap.
The campaign and original candidate root sets are distinct.

## Policy

For each capped group, let `L` be the total logical bytes and `A` the allocated
bytes of its unique regular files. Define consumed-capacity credit as
`min(L, A)` and remaining capacity as `max(0, cap - min(L, A))`.
Directories earn no credit; sparse logical size cannot be treated as occupied
physical space. Reject symlinks, aliased files and unexpected storage devices.

Reserve the following before admitting incoming work:

1. The unchanged **30 GiB minimum free-space reserve**.
2. The full original **40 GiB campaign** allowance, with no credit for this
   actively written archive in the deployed policy.
3. The unused portion of the original **4 GiB candidate** cap.
4. The unchanged **320 MiB scratch** allowance.
5. All remaining ancillary allocations and bounded incoming/atomic-write
   overhead, conservatively reserved in addition to candidate headroom.

The deployed policy credits the candidate allowance only. A scan of the active
campaign could encounter temporary files being renamed by its collector;
keeping its full 40 GiB reservation avoids that race and still leaves sufficient
headroom. The original collector independently enforces its logical 40 GiB cap
before every HTTP request. Report that campaign occupancy is not measured by
this guard; do not present a synthetic zero as observed usage. Crediting a
stable closed campaign can be reconsidered in a later policy revision.

All original logical retention, per-packet, source-body, index-body,
per-request and total-attempt limits remain binding. Credits require actual
measurements; expected response sizes are not credits or renewed allowances.
Any cap violation, source change, unknown writer growth or insufficient reserve
produces HOLD. Continue using the original collector's fresh per-request
30 GiB storage check and its periodic full resource checks; metadata requests
retain full resource admission at every request.

## Implementation boundaries

| Component | Prospective change | Preserved behavior |
|---|---|---|
| Resource helper | Explicit version-2 authority and dynamic free-space calculation; independently validate all ancestral sources, authorities, plans, packet caps and closed-writer evidence. | No modification of frozen sources, forged free-space evidence or retrospective change to an authority. Same recovery allocation and runtime API. |
| Supervisor | New version-2 intent uses the new helper's preflight and binds the stopped zero-request supervisor's retirement receipt. | Private temporary filesystem, bounded outputs/memory, single-use stages, exact retry and 63-request qualification, startup acknowledgements. |
| Collector | Reuse the previously qualified source unchanged, binding the new helper. | Successful caches, original 503 history, lifetime ledger and limits, sole quarantine and source selectors. |
| Metadata monitor | Replace its direct legacy fixed-floor check with an explicit helper adapter preserving every other legacy resource assertion. | Numerical acceptance, independent terminal/ledger reconciliation, one-parent pilot then eight parents, at most eighteen attempts, no native GRIB GETs. |

The metadata adapter must still check the original 4 GiB candidate, 64 MiB
legacy ancillary and 16 MiB summary caps, device agreement, output cap and
bounded logs. Only the exact new recovery root is classified separately under
its already authorized 32 MiB allocation; it is not charged a second time to the
legacy 64 MiB group. All other legacy roots remain in that group. The newer
200 MiB aggregate envelope does not replace those packet restrictions.

## Control timing and metadata gate

The initial dual-credit proposal took approximately 35 seconds per full
resource check. The final policy removes that proposal's large campaign scan;
its actual metadata execution timing has not yet been qualified. The metadata
sample requires several checks per parent and has a 120-second pilot limit.
Its execution therefore remains explicitly **unqualified for timing** and must close
on HOLD after terminal inventory reconciliation, before any metadata request.
The nine-parent/eighteen-attempt scope and 120/600-second request windows remain
unchanged. A separately reviewed timing qualification is needed before that
sample can proceed. This storage revision may resume index collection without
claiming the metadata qualification is complete.

For control writes, serialize the shared resource lock with a bounded
120-second wait. Within one owned lock transaction, reuse its first complete
ancestral measurement; every admission still rechecks the authority, expiry,
available filesystem space and current recovery packet usage. Discard that
measurement when the lock is released. This avoids duplicate full scans within
one atomic write without caching evidence across transactions. No HTTP occurs
under this lock; campaign acquisition ownership remains separate and exclusive.
Increase only the background startup acknowledgement allowance from 90 to
180 seconds to accommodate this measured control overhead. The metadata
request windows and absolute study deadlines are unchanged.

## Rollout and verification

The old waiting supervisor was safely stopped at **00:29:39 Pacific on
December 11**. Exact PID/start identity, no active children, no admission marker,
no recovery runtime and zero scientific requests were verified before retirement.
Its intent is not reusable. The retirement receipt is
`/tmp/project1_gefs_503_recovery_20261211_r01/retirement.root.json`, SHA-256
`03a9068c3243e45a660e37337a6aba28b2ef66d6b0b67c0853411577f14186b2`.

Before deployment, test sparse-file and allocated/logical credit calculations,
cap exhaustion, negative/nonfinite or mistyped counts, hardlinks/symlinks and
root overlap/device errors, source/authority/plan changes, unknown writers,
retirement/duplicate launch and metadata non-free parity. Exercise old-floor
HOLD to new-policy ALLOW without changing an acquisition allowance, and require
HOLD whenever the new full reserve cannot be met. Run the affected combined
suite, perform independent review and read back an actual no-request preflight.

Only then create one fresh private bootstrap intent, admit the source-bound
resource authority and execute the reviewed retry and qualification stages.
Verify real receipts and cumulative accounting before the collecting owner and
finite monitor start. No failure is automatically retried or restarted.

The latest bootstrap child launch remains **04:00 Pacific, December 11**;
review remains **08:00** and expiry **noon**. The source-volume estimate remains
7,231 missing indices / 37,765,207 successful-body bytes, with 230,868,898 bytes
of the original index allowance remaining. These are retained inventory and
accounting expectations, not a completion guarantee.

Preserve protected objects, original authorities and all reference results;
commit, push and merge after verification. Retain every worktree named by an
active source binding. Record actual policy measurements, test counts, launch
identities and outcomes in the
[execution record](gefs_flexible_storage_execution_20261211.md).
