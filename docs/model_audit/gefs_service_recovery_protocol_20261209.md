# Version 2 future-weather recovery protocol

This protocol documents the canonical collector in
[`continue_gefs_mean_future.py`](../../scripts/continue_gefs_mean_future.py).
Its scientific and operational scope is the
[service recovery plan](gefs_service_recovery_plan_20261209.md). The execution
record supplies actual run results; commands below describe guarded interfaces.
They are not evidence that a stage has run.

## Source and accounting lineage

Version 2 uses an explicit runtime context and supported ancestry from the
original candidate campaign through closed continuation generations. The current
immediate parent has 1,500 attempts, 102,076,900 charged bytes and no uncertain
charge. Its complete ledger is copied once; all lifetime caps remain applicable.
A root-family claim binds the immediate parent receipt and manifest, rather than
only its ledger hash. A locked family tip prevents stale-parent or sibling
spending, including when an offline generation adds no requests.

Each source revision has its own immutable manifest and frozen code. The v1
collector is retained byte-for-byte in
[`scripts/reference/legacy_continuation.py`](../../scripts/reference/legacy_continuation.py),
SHA-256 `fd22ebaa988fae36d806f73ad72c3f7dcf4a1774883a9ba1847bd633e5804d40`.
Preparation freezes it under `sources/reference/legacy_continuation.py`; it
cannot collide with the canonical v2 filename. The repository's offline plan
therefore loads without an external legacy runtime tree. Actual acquisition
still requires its bound, documented data and accounting evidence.
Producer qualification binds tested code bytes to explicit schema
profiles and the actual original-to-frozen source binding. Source, model-fitting
and scientific input-release flags remain false.

The registered calendar contains all 51 origins. Existing January and October
completion receipts keep their original producer identities and exact bytes.
New origins use their actual v2 manifest, producer and qualification. The
exhausted December control-504 soil field remains a named service hold. Valid
cached data remain reusable even when their exact request has spent two attempts.

## Finite execution windows

The CLI accepts `--runtime`; preparation also accepts `--parent-receipt`,
`--producer-qualification` and an explicitly registered `--pilot-origin`.
The default pilot is February 7, 2021. Live phases accept a unique `--window-id`.

```text
prepare → verify → recover
index_probe → native_probe → pilot → collect
replay / status
```

Preparation, recovery and replay are offline. `recover` revalidates retained
parent records and can close fully cached missing parents, including control
lead 720. It measures actual coverage before requesting data.

For every live window, the root creates
`windows/<window-id>/authorization.json`, binding:

- Root approval, phase/window identifier, current manifest and frozen source.
- Exact current ledger identity before append, global and phase limits.
- Offline recovery and source-producer qualification evidence.
- The appropriate previous gate for native probe, pilot and collection.
- The qualified offline origin hook before any new origin export.

F1 permits 224 index attempts and 32 MiB for the pilot's missing indexes. F2
permits 25 native attempts and 16 MiB. F3 permits 896 native attempts and
128 MiB **cumulatively from F2's baseline**. A new window identifier does not
renew those phase or lifetime limits. Immutable window receipts bind ledger
prefix length/hash, so subsequent append-only work preserves earlier evidence.

## Service scheduling and cancellation

The deferred transport owns per-request not-before evidence. The scheduler
owns candidate-family waits, 15/30/60-minute backoff and three unsuccessful
recovery checks. Actual successful retrievals clear health state only for the
same request class: an index success cannot certify recovery of native data.
After the family cooldown, useful index preparation may proceed without being
labelled a native recovery check. The old independent index caller is outside
this candidate-family pause.

The 24-hour clock persists across windows and is inherited from a v2 parent;
a new directory does not renew it. Cancellation is checked before each actual
GET, including communication retries. Source/header/cache/physical failures
remain fatal. A valid later server deadline is honored; exhausted requests
never receive an implicit third attempt.

## Origin completion and state interpretation

At each new 224-parent closure, the collector creates its daily/provenance
artifacts, performs network-refused native replay at a settled owned boundary,
then invokes the qualified R conversion hook. The hook writes `conversion.json`
with exact completion, replay and compact-summary identities. It does not
reacquire the held family lock. Its bounded process receives graceful termination
before forced cleanup if finalization exceeds its allowance.

Window states are `phase_complete`, `checkpoint`, `deferred_service`,
`finished_with_holds`, `complete` and `fatal`. A checkpoint leaves the qualified
generation open for an explicit later window. A terminal collection writes
`campaign_receipt.json` and closes the generation. Fatal parents are refused by
the next-generation parser until an explicit reviewed resolution exists.

`registered_scope_complete` is true only at 51/51. Fifty complete origins and
one hold are useful numerical progress, with scientific source eligibility and
accepted common-input release still assessed independently.
