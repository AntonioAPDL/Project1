# Postclosure inventory comparison, 11 December 2026

This is a prospective, read-only benchmark of the mask accounting prototype.
It measures construction of the actual inventory with identical production
groups. It does **not** qualify a complete resource guard, measure an entire
production callback, change an active collector, authorize HTTP requests, renew
an authority, fit models, or adopt an input source.

## Entry conditions and execution order

The root controller first waits for the original producer, inventory child,
outer observer, independent acceptance writer and handoff watcher to close.
Their five exact PID/start-tick/argument identities are fixed in the runner.
The runner refuses any matching live owner before importing the historical
context or scanning an inventory. A changed command for a matching live
identity also refuses execution. It requires the original outer exit record,
independent acceptance certificate and fixed counted handoff file.

The root controller separately publishes
`monitor/bounded_metadata_r02/closed_metadata_handoff.json` under the existing
resource contract. It records the publisher PID/start/arguments, waits for
return code zero and verifies that publisher has stopped **before** launching
this benchmark. That sequential publisher closure is an external launch
condition, not an assertion inferred from file existence. The runner then
requires the saved handoff to equal a fresh execution of the exact pinned
handoff `prepare()` function. This replays the historical numerical ancestry,
three settled metadata ledgers, scientific selectors and source/authority
lineage. The historical authorities are evidence; no expired admission is
called or extended.

The runner has no output-file option. Its sole output is at most 128 KiB of
JSON on standard output; the root records that output outside the measured
tree. An optional `--handoff-ref` value can bind the exact published
path/size/SHA reference in the launch record. Without that argument the same
fixed path is still independently hashed, reproduced and recorded.

## Exact measurement membership

The reference is the physical producer's unchanged 40,639-byte
`gefs_bounded_resources.py`, SHA256
`5eda49f539a5db28d94070dbfd887d1d97c83747d6976a9b7c7501a6fe83669c`.
The candidate is the isolated 14,214-byte
`gefs_inventory_mask_prototype.py`, SHA256
`0acc3aacc943ef071e19d872c361675a001ce190573ab4f669a2616d43e64ba0`.
Its adjacent reference must have exactly the same frozen bytes. The pinned
physical handoff source is 29,743 bytes, SHA256
`4be428361f26e945cac18f5e4f1c65b556f52ac59e684a348f819f879a69d280`.

The runner copies only the pure manifest/consumer/profile portion of the
unchanged producer's `setup()`. It obtains immutable witness paths using the
unchanged five-level `validate_ancestor` chain, original auditor/helper/authority
references, campaign configuration, physical producer entry point and physical
resource source. It does not call `Resources.__init__`, `_check`,
`_inherited_measured`, an owner probe or any lock operation.

The unchanged `Resources._inventory()` creates the first reference warmup and
exposes its exact groups. Every later reference and candidate scan uses those
same groups, including file-only legacy groups, directory-inclusive outer
groups, overlapping ancestor packets, current packet/control storage and proof
witnesses. The production dynamic roots remain exactly the existing r02
control directory and `run=bounded_continuation_r01` output. No root is dropped
to improve the result. All group roots and dynamic membership are recorded.

The runner binds its initial own source, candidate, both reference paths,
original controller, inputs and full closed evidence before timing, and
rechecks those identities before and after every scan. Historical ledger
prefixes retain their original role in the pinned handoff replay; subsequent
whole-file rechecks use their complete closed descendants from the manifest,
never reinterpret a prefix hash as a whole-file hash. The 182 MB historical
ledger is hashed in 1 MiB chunks. The full ancestry Counter is released before
inventory construction.

In addition, two **untimed** reference scans use the same groups with no
dynamic exclusions. The first follows reference warmup, before candidate
warmup and measured rounds; the second follows all rounds. Their complete
fingerprints and totals must match, proving that the entire measured tree,
including progress files and logs in the two dynamic namespaces, stayed
unchanged. These extra scans are stability evidence and are excluded from
variant timing.

## Fixed experiment and acceptance rule

There is one warmup per variant, then exactly three measured matched rounds:
reference/candidate, candidate/reference, reference/candidate. Each sample
times only the inventory constructor with monotonic wall time and process CPU
time. Historical replay, evidence hashing, closed-process checks, equality
tests and garbage collection occur outside constructor timing and are reported
separately. The entire experiment is local and sequential; no adaptive extra
rounds are allowed.

Before observing actual results, the advancement rule is fixed as follows:

1. Every source, root, integer metric and fingerprint comparison passes; all
   owners remain closed, the entire tree stays unchanged, and every limit holds.
2. All three paired wall-time differences favor the candidate.
3. The median paired wall-time saving is at least 0.5 seconds per inventory.

Passing these conditions permits consideration of **separate complete-callback
qualification**, not deployment. A 0.5-second saving over approximately 3,301
remaining callbacks would correspond to about 27.5 minutes, before allowing
for other work or changes in actual callback counts. Smaller or inconsistent
gains retain the reference. CPU changes and memory are descriptive; no CPU
ratio is imposed when elapsed time is the operational concern. Synthetic
prototype gains are not predictions for this actual-tree experiment.

Per-sample `/proc` Vm endpoints and `getrusage` memory are reported. VmPeak,
VmHWM and ru_maxrss are cumulative process high-water marks including setup;
they are not falsely assigned as separate variant peak allocations. The
candidate's distinct active-mask count must be positive and no greater than
the number of distinct registered root paths. No per-node path cache or
full-tree `tracemalloc` experiment is added.

## Bounds and reproduction

The CLI enforces 512 MiB address space, 64 MiB file-size limit, 300 seconds CPU,
900 seconds wall time, one million inventory entries, three matched rounds and
128 KiB stdout. A process audit hook rejects filesystem mutation, network,
subprocess creation and `flock`/`lockf`. Bytecode writes are disabled. There
are no runtime writes, ownership claims, requests or source changes.

After the counted handoff publisher has closed, the root may run:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_postclosure_inventory_20261211/scripts/benchmark_gefs_closed_inventory.py
```

The launched source SHA and exact saved handoff identity belong in the root
execution record. An optional `--handoff-ref` takes a literal JSON object with
`path`, `bytes` and `sha256`; only the fixed counted handoff path is accepted.
Do not run this command while any original owner or publisher is active.

Focused verification uses private tiny trees and mocks, without accessing the
actual runtime inventory. Tests cover all five live-owner refusals; source
pins; prefix/whole-file roles; exact profile/witness recipes; matched order;
file/directory/missing-root parity; source and dynamic-tree mutations; entry
bounds; fixed round count; preregistered advancement; hard limits; and actual
audit-hook refusal of writes, network, subprocesses and locks. The actual-tree
experiment remains unrun when these source files are committed.

Verification before commitment: 24 focused benchmark tests passed. The combined
benchmark, isolated prototype and frozen resource suites passed 90 tests in
8.25 seconds. Independent review approved the exact source, witness/profile
recipe, prefix roles, source checks, whole-tree bracketing and decision rule.
These are private-fixture/source checks; they do not satisfy the actual 512 MiB
benchmark or future complete-callback qualification gates.

## Actual result and decision

The [root execution record](gefs_postclosure_review_execution_20261211.md)
records the subsequently completed actual 512 MiB benchmark, all six timing
samples, source/owner identities, complete parity, whole-tree stability,
memory observations and counted result publication. Median paired wall saving
was **0.410113 seconds**, below the fixed **0.5-second** advancement threshold.
The reference inventory remains selected. No adaptive additional rounds or
candidate full-callback qualification is justified by this experiment.
