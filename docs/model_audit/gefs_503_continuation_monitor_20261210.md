# Finite monitoring of the explicit GEFS503 continuation

This component is preparation only. It neither starts nor restarts the index collector. It cannot adopt a source, obtain native GRIB fields, fit a model, change the manuscript, or promote an input bundle. The older collector's failure and the two closed HOLD observers remain immutable evidence. The new metadata route does not represent them as successful executions.

## Scope and inherited limits

The recovery namespace is `gefs_503_index_recovery_20261210_r01`; monitor control files are confined to its `monitor` directory. The original review time remains **December11,2026,08:00PST /16:00UTC**, and the allocation expires at **12:00PST /20:00UTC**. Polling is finite, every300seconds until the review time. There is no automatic restart or renewal.

The monitor uses the root-approved4MiB control allocation, including an actual allocated/fsynced32KiB closeout reserve. Admission and compact writes use the existing shared packet lock; the lock is released before waiting or issuing HTTP. Existing metadata inventory/family/worker/campaign locks protect each single metadata wave. The private reserve allows a final immutable HOLD receipt when ordinary resource admission or the clock refuses further work.

The metadata sample retains the earlier, unused allocation:24MiB cumulative retention,32MiB scratch,128MiB response-body and32MiB response-header ceilings. These are inherited reservations, not renewed budgets. A fresh one-parent pilot may use at most2requests in120seconds; only an independently checked pilot can authorize up to8additional parents/16requests in600seconds. All nine parents come from the existing960-parent plan. The fresh outputs are `run=503_recovery_pilot_r01` and `run=503_recovery_inventory_r01` under the original metadata inventory root. No complete960-parent campaign is authorized. Each child must fit, including a30second closeout margin, before the original review time; its supervisor has a finite deadline and a512MiB address-space limit plus sampled RSS checks. Only these newly created children may be stopped by their own supervisor.

## Readiness and independent reconciliation

The new collector supplies `terminal_handoff(root=...)`. Absence of its final receipt, or its still-live exact PID/start identity, means WAIT. A new terminal failure means HOLD. The monitor checks all of the following before any metadata child:

1. The older collector remains the recorded failure; its writers and the old waiter/observer are stopped. The old waiter remains a zero-acquisition HOLD and the old observer remains a zero-child HOLD.
2. The fresh continuation source, source binding, authority, plan, actual failed invocation, stopped ledger prefix, final ledger, stage receipt and aggregate inventory agree.
3. The new aggregate has exactly50original inventory origins,173600visited tasks,173599qualified tasks,49complete origins, and the single original unsupported parent. The numerical study calendar of51origins is a different object.
4. A frozen independent ledger reader replays the actual common ancestor-plus-continuation ledger, requires no pending reservation, preserves exact-request attempt ceilings, and adds the five previously charged diagnostic requests/10076160bytes exactly once. Final-stage `new_requests` is distinguished from lifetime request attempts. The inherited application-read accounting scope remains explicit; unknown raw-header/unread-error-body transmission is not assigned zero.
5. An explicit validator checks the new inventory schema against the original50-origin configuration and each bound member/lead/issue/parent calendar, including the unchanged quarantine evidence. The old inventory schema is not substituted or relabelled.
6. The actual numerical `r02` acceptance certificate and its unchanged parent ledger pass the previously qualified bridge. This does not adopt any historical source edition or publication assumption.

Before each metadata request, the original shared resource report and fresh allocation guard run. Terminal files are hashed at child entry, then their device/inode/size/mtime identities must remain unchanged under the owned writer locks; the large ledger is not repeatedly rehashed for every request. Frozen metadata `Budget`, HEAD/index transport, historical ancestry replay, prior-run replay, range validation and pilot assessment are reused. The new adapter has an explicit continuation boundary; it does not change a frozen loader or patch a legacy completion function.

The pilot receipt also passes the frozen independent metadata ledger reader. Its exact raw request counters, zero uncertainty, source/plan/adapter lineage, declared parent keys and pre-review timing must agree before the second wave. The second wave preserves the first wave's ledger as spent ancestry. Its final receipt is independently reconciled and all combined parent/request counts remain at most9/18. Failed or uncertain requests remain charged and stop the sequence; neither an output alias nor a new phase retries them.

## API and root-controlled execution

`scripts/monitor_gefs_503_continuation.py` exposes:

- `build_plan(continuation_source, resource_source, monitor_source=None)`: read-only static plan. Freeze all exact source paths before building the plan. The plan binds the earlier authorities, old closed receipts, original metadata plan and acceptance certificate.
- `deploy(authority_path)`: validates a fresh `gefs_503_continuation_monitor_authority_v1`, creates the new monitor namespace and dense closeout reservation, and records a deployment receipt. It does not launch work.
- `execute(authority_path)`: validates the deployment, writes a single-use process/PID/start-time marker, observes the new collector, independently reconciles terminal evidence and launches only the explicitly permitted fresh metadata children.
- `metadata_child(authority_path, child_path)`: the explicit adapter, called only through a freshly emitted, source-bound child authority.

The root authority names `source`, `plan`, `runtime`, `python_executable`, `review_utc`, `until_utc`, `root_review_approved:true`, the exact authority kind and all unchanged preparation-only flags. The plan's detailed limits are fixed by validation. CLI forms are `--continuation-source ... --resource-source ...` for a plan on stdout, `--authority ... --deploy`, and `--authority ... --execute`. No runtime files, collector launch, HTTP request or metadata authority has been produced by developing or testing this component.

Only root admission and the later source freeze may authorize runtime execution. Source changes after the freeze invalidate authority. Deployment, monitoring and each child are single use; a failure requires explicit review and a new lineage, never automatic resumption.

## Verification

Focused offline tests exercise exact authority and preserved old closure, immutable/prefix identities, duplicate/nonfinite JSON rejection, PID reuse/live-writer refusal, finite review and single-use closeout, dense reserve allocation, and correct new-terminal/ancestor/cumulative-cost semantics. Nonconstant synthetic index payloads exercise the actual frozen metadata `Budget`, HEAD/index call order, retained-cache behavior, interval/ensemble-role rejection, service-HOLD propagation and independent ledger accounting. A bounded read-only smoke check uses the actual retained authority schemas to prevent a fixture-only API mismatch. No real HTTP, native-array access, source adoption or model fitting is part of these tests.

Actual test counts, frozen identities and runtime outcomes are recorded by root after final review. This document is not a completion or source-acceptance receipt.
