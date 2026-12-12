# Closed partial metadata: handoff, qualification and finite continuation

December 12, 2026, Pacific. Baseline main
`888e776dc1ea35789a2de41d44d089458dff5bd7` (PR 68).
Branch: `audit/gefs-partial-handoff-20261212`.
This implements stages 1–3 of the
[current continuation plan](input_preparation_continuation_plan_20261212.md).
Scientific-source qualification, native-data preparation, calibration and
replacement fitting remain separate. The article and original results remain
preserved.

## Current audit and selected implementation

At 01:35 Pacific the original parent, failed fourth child and guardian were
absent. Their final records remain HOLD. The failed child recorded a prospective
free-space reservation refusal, not disk exhaustion; no guardian signal was sent.
The [independent diagnostic](gefs_capacity_partial_closeout_20261212.json)
already verifies 61 complete parent/index pairs and one further settled HEAD.
Its 123 requests are fully settled, with zero uncertain bytes. It issues no
acceptance or continuation authority. Repeating that diagnostic or restarting
the spent parent would not complete the missing handoff.

Implement a source-bound derivative handoff and exact residual, a small batch
core reusing the existing request/capture/role machinery, and one finite owned
launcher. Reusing the whole original seven-batch controller would require
overriding its hardcoded lineage, namespace and partition. Reuse its qualified
pure components instead; preserve all original code and authorities.

## 1. Establish the closed-evidence bridge

Bind the saved diagnostic by exact reference and independently reproduce its
critical inputs, original source identities and closed-process witnesses.
Retain original HOLD/cleanup wrappers; never rewrite them as successful original
receipts. Require the narrow recorded resource error, exact successful earlier
batch closures, settled ledger costs and complete partition against the original
960-parent plan. A source change, active owner, unbound record, uncertain charge
or incompatible failure stops preparation.

Accept only technical metadata reuse in a new derivative handoff. Its 61 complete
objects must retain exact request/native-index provenance and selected ranges.
The extra HEAD becomes a **journal-derived current-HEAD input**, with request ID
123, ledger/receipt hashes, status, size, ETag, Last-Modified and response-header
witnesses. No old parent file is invented. The derivative row requests only the
missing index and keeps its separate journal-derived provenance.

Keep two distinct ancestry scopes: 1,141 spent metadata queries and their
cumulative body/header charges, versus the older full request ancestry. Bind
the original full-ancestry references/digests and perform the necessary cold
validation/projection before live qualification. An absent metadata query does
not imply that the older lifetime counter is zero. The one-new-query rule and
the inherited per-query lifetime ceiling both apply.

Exit: immutable handoff plus explicit 378-row / 755-query residual, with no HTTP,
source adoption, native retrieval, model fit or original-evidence mutation.

## 2. Reconcile physical storage under a prospective policy

Measure current registered groups using the qualified inventory engine and
original closure/ownership observations. Read-only diagnosis is not live
admission and may not fabricate an owner witness to call a production guard.
Keep fresh free space separate from an old saved reserve snapshot.

Investigate the observed overlap of ancillary roots inside the aggregate
candidate roots. A new joint-union physical calculation is permitted only if
all applicable current roots and prospective writes are contained and the
allocated-file/directory overhead is explicitly bounded. Prove that the same
future byte is not independently required by two disjoint allocations before
deducting any overlapping reserve. Keep every ancillary and metadata logical
subquota independently enforced. Missing overlap or changed root membership
refuses the new calculation; do not simply subtract an estimated saving.

Preserve the untouched 30 GiB floor, full uncredited 40 GiB campaign obligation,
4 GiB aggregate candidate limit, scratch reservation, old spending, uncertainty
and closeout capacity. Use new explicit authority and current clocks, never
patch the old predicate or authority. Admit the complete finite residual and
its controls prospectively, rechecking physical free space at write/request
boundaries. No native data or scientific evidence is deleted to obtain a pass.

Exit: independently reviewed resource proof and fresh admission for exactly the
new scope. A failed check produces a held result and no provider requests.

## 3. Compose three single-use batches and owned supervision

Partition the exact ordered residual into 128/128/122 parents, with 255/256/244
requests when the journal-derived HEAD is first. Every old completed or spent
query is rejected before any new intent, file or transport side effect. Global
metadata spending remains 1,141 + 755 = 1,896, with the inherited 128 MiB body
and 32 MiB header ceilings. No retry, automatic restart, native GET or fitting
path is added.

Use new runtime namespace `gefs_partial_continuation_20261212_r02` for handoff,
grant, frozen sources, controls and the explicitly fictional offline capture.
Keep the three new metadata outputs under the existing cumulative metadata root,
with exact names `run=metadata_partial_20261212_batch01` through `batch03`.
This justified layout preserves direct enforcement of its cumulative 24 MiB cap.
The new control pool has a separate 4 MiB cap; all these roots also count toward
the unchanged aggregate 4 GiB candidate cap.
Revision r01 remains closed and immutable: admission passed, but its isolated
qualification child exited before capture because its outer launcher's hard
limits prevented installing the child's required limits. No production grant,
capture, provider request or new metadata output was created. The r02 inventory
includes every retained r01 byte. Parent soft limits remain 512 MiB and 600 CPU
seconds, with hard ceilings allowing the declared child to install 2 GiB and
7,200 CPU seconds. A real two-level process test verifies that inheritance.
Subsequent live measurement justified the separately recorded
[parent-only CPU amendment](gefs_partial_parent_cpu_amendment_20261212.json) to
1,800 soft seconds within the same hard ceiling. Its
[observed result](gefs_partial_parent_cpu_amendment_result_20261212.json) preserves
the frozen source and all grants; the execution record distinguishes initial
configuration from final live limits.
Bind interpreter, all executing source files, original dependencies, handoff,
resource authority and exact batch contract. Original lock ownership remains
mandatory during acquisition; a callback returning True in a fixture cannot
stand in for real ownership or resource admission.

The launcher owns each direct child, its PID/start/argument identity and process
group. Enforce kernel memory/CPU/file limits, an end-to-end child wall limit
covering setup, finite acquisition and reserved closeout, and original UTC review
and resource expiry. Catchable parent termination performs bounded owned-child
cleanup. Keep a separate independent overall observer; interpret both normal
and reserved failure-wrapper receipts, with neither treated as successful solely
because a process exited. A failure forbids later batches. All actual outcomes,
including ambiguous closeout, remain recorded.

## 4. Verify composition before launch

Use small fictional cases for both missing-both and HEAD-already-spent modes.
Test exact partition, changed handoff/source/query/HEAD witnesses, original HOLD
preservation, unknown costs, old lifetime projection, spent-query refusal,
slow admission/deadline boundaries, finite cleanup, resource overlap/padding,
normal and reserved wrappers and all false scientific/fitting permissions.
Exercise actual owned local child processes and the composed original capture
and range reader with network prohibited. Reuse unchanged parser tests rather
than rerunning them or counting them as new.

The cold original closure and genuine free-owner probe run before any new output
name exists. Later boundaries bind that cold closure and repeat fresh source,
immutable-tree, quota and actual-lock checks; they do not claim to rerun the old
output registry after new names appear. The conservative cold projection keeps
the original baseline replay and an additional counter pass; report their actual
cost rather than claiming a single replay.

After source freeze, run one bounded actual read-only handoff/resource proof and
one composed offline qualification with the real source/ownership/resource
bindings. Independently replay saved outputs and verify preservation. Publish
a distinct production grant only after every actual gate passes. If prospective
runway no longer fits the original noon review/13:00 expiry, record the hold;
do not silently renew an old clock.

## 5. Launch, monitor, close and integrate

Start only the admitted finite job. Monitor fixed small progress and launch/
closure records, not repeated whole inventories. Accept a batch only after
producer closure and independent ledger/object/range validation. Record actual
accepted counts, cumulative spending and ETA in Pacific time. A partial HOLD
retains all evidence and forbids automatic continuation.

Commit/push/merge the reviewed code, exact evidence and execution record with
an expected-head check; advance main by fast-forward while preserving the user's
files. Keep frozen executing copies stable during integration. At complete
metadata closure, independently reconcile all 960 parents and price exact native
requirements. This phase prepares that next decision; it does not accept the
51 physical bundles or run calibration/refits.
