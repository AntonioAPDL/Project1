# Explicit continuation of the future weather candidate

This implementation extends orchestration of the frozen future GEFS candidate;
it changes neither the old collector nor its transport, decoder, mathematical
rules, article or fitted models. The controlling scientific scope remains the
[input recovery and release plan](weather_input_recovery_and_release_plan_20261209.md).

## Accounting and ownership

`scripts/continue_gefs_mean_future.py` prepares a distinct runtime and copies the
closed failed ledger byte for byte. Its 1,322 attempts and 85,252,980 charged
bytes remain the starting lifetime expenditure. The original failed receipt is
preserved. The durable Budget reconstructs all five counters, requires settled
ancestry and retains the two-attempt limit for each exact URL/range, 68,634 total
attempts, 8 GiB response-body cap and 2 GiB index-body cap. No phase resets these
allowances.

An exclusive family claim binds the one child of that closed ledger. A shared
family lock and local worker lock prevent competing acquisition processes. All
candidate revisions, copied ledgers, source freezes, summaries and logs consume
one 4 GiB logical retention allowance. Allocated usage is reported separately.
The joint free-space guard retains the original 40 GiB obligation, 30 GiB reserve
and candidate/scratch/shared reservations, totalling 74.3125 GiB.

`prepare`, `verify`, `recover` and `replay` make no HTTP request. `recover`
rehashes/re-decodes every retained parent, inventories the full finite task set
against exact qualified cache keys, and closes complete origins locally.
Identical immutable daily exports and receipts are verified rather than
replaced. Changed cache/source identities are terminal and cannot trigger a
fallback download. Immediately before any later acquisition, all inherited
parent records and payload hashes are checked again; the bound decoded values
therefore remain applicable to the same native bytes.

## Probe, continuation and stopping

The first new eligible request is the failed December mean-soil range. The
`probe` phase permits at most 25 new wire attempts and 16 MiB additional charged
body, inside the unchanged lifetime caps. Cache hits use no wire allowance.
Probe reservations are checked before a request starts. A clean boundary
retains a single completed field even if its parent is incomplete; the offline
replay verifies this field as well as complete parents. `continue` consumes the
same ledger after an explicit successful probe authorization.

All index ranges for a finite wave are verified before its native costing gate.
Origins close immediately after their 224 parents are available, independently
of later wave failure. The existing physical daily operators, fixed point,
layer, native ensemble-count evidence and conditional numerical bounds apply.
No source-adoption, input-release or fitting flag is promoted.

`STOP_AFTER_SETTLED_REQUEST` is checked before each index and native field. It
requests an observable checkpoint; it does not interrupt a response. Each phase
has a one-shot start marker and immutable final receipt. Further continuation
after an unsuccessful or deferred phase requires a new explicit reconciliation;
there is no automatic allowance reset or uncontrolled restart.

The [HTTP 503 adapter](../../scripts/gefs_mean_http503.py) records the actual
new `Retry-After` header and preserves the original status guard's unread error
body. Only a typed, settled 503 may use the remaining second lifetime attempt.
Valid long delays produce a deferred receipt rather than an early request.
Other source/header/cache errors and HTTP 429 remain terminal. A 503 at the
probe's final available attempt cannot extend the probe and is an unsuccessful
operational probe, requiring reconciliation.

## Reproduction

Use the qualified GEFS Python environment and the frozen source path returned
by preparation. The root execution record binds exact manifest, source,
authorization and ledger identities; commands below describe phase order, not
permission to omit those guards.

```text
continue_gefs_mean_future.py prepare
<frozen-source> verify
<frozen-source> recover
<frozen-source> probe
<frozen-source> replay
<frozen-source> continue
<frozen-source> replay
```

The persistent supervisor owns the long continuation and captures its final
replay. The strict continued R converter binds actual continuation producer,
failed ancestor and numerical evidence before generating compact summaries.
The authoritative history/source and publication gates remain independent of
successful numerical future-weather collection.
