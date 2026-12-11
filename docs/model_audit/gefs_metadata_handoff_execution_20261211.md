# Metadata handoff preparation: execution

## Scope and audit outcome

This implements the [closed-batch handoff plan](gefs_metadata_handoff_plan_20261211.md).
The active collector, its physical source worktree, authority and automatic
acceptance verifier remain unchanged. No provider request, native-data
acquisition, article change or model fit is part of this implementation.

The main audit findings were consequential for the successor:

- The existing builder is fixed to nine completed records and two prior runs;
  its 951-record output is not a current successor manifest.
- A complete clock-only HOLD must retain its original receipt. The frozen
  worker cannot consume it as a successful prior merely because a separate
  acceptance certificate exists. The new handoff explicitly records
  `worker_prior_ready=false` and whether an accepted derivative receipt is
  required; a certificate-aware successor must be qualified separately.
- Current acquisition and resource authorities have finite clocks. Historical
  evidence verification must not call their live admission routines after
  expiry or use a fourth namespace to reset costs or capacity.
- Another copy of the large original manifest is unnecessary. The compact
  handoff stores zero-based indices into the bound predecessor's
  `remaining_rows`, exact input references, costs and derived-domain digests.

## Implemented read-only tool

Source: [prepare_gefs_metadata_handoff.py](../../scripts/prepare_gefs_metadata_handoff.py).
The source was **29,743 bytes**, SHA-256
`4be428361f26e945cac18f5e4f1c65b556f52ac59e684a348f819f879a69d280`
at the focused test completion.

`--status` reports provisional captured records, exact original process/start
identities, a complete-line ledger snapshot, responses, settlements, pending
requests and uncertainty. It checks the independently verified first-twelve
prefix within the same bytes used for its counts. Appending legitimate later
requests does not invalidate that fixed prefix. It verifies the finite query
domain, historical grant clocks, reservations and per-request charged limits;
it neither scans the complete campaign tree nor acquires ownership locks.

With no status option, the tool requires complete original producer/observer
closure, a valid existing acceptance certificate and closure of that exact
acceptance writer. It independently replays the scientific and request
records, including the original versus corrected clock diagnosis, all worker
permissions, original range/edition/provenance checks and all three ledgers'
spending. It verifies the original full lifetime ancestry digest before adding
the third run. Large closed evidence is checked by streaming; full Counter
copies and large serialized ancestry dictionaries are avoided.

The expected successful result is **137/960 verified records**, **254 charged
metadata requests**, and **823 records / 1,642 queries remaining**. The
remainder has 819 missing HEAD/index pairs and four HEAD-only tasks. These
counts are derived, not accepted from stored certificate totals. Every old
ledger and original HOLD remains unchanged. All cumulative metadata and body/
header limits remain in force; completing the first-pass remainder reaches
1,896 requests and leaves no discretionary retry capacity.

`--watch-until` provides a finite read-only wait for the existing collector and
acceptance verifier. It revalidates immutable inputs during observation and
prints the full handoff only after historical verification succeeds. It has
no runtime publication or acquisition path. `--validate PATH` reconstructs
and compares a saved handoff before future admission; its three-run registry
is intentionally not a future fourth-run hot guard.

## Tests

All **41 focused tests passed in 68.79 seconds** under the qualified
interpreter, with external network access forbidden in tests. The full
128-record normal and clock-only-HOLD fixtures each exercise all **244 local
simulated HTTP responses**, without provider requests. They cover retained
and missing evidence modes, historical reporting after expiry, exact residual
scope, byte reservations and cost inheritance.

Adversarial checks cover changed evidence, invalid source/clock/typed flags,
partial completion, missing acceptance, active producers and verifier, PID
reuse, contradictory clock diagnosis, query-range aliases, exhausted or
already spent queries, changed ancestry digest, unknown nested ledgers,
trailing partial live records and stale prefix proofs. The disposable actual
`--status` test installs an audit hook rejecting filesystem mutations and
network activity before import; it passed. Small tests write only their private
fixture directories.

Reproduce the focused suite:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B -m pytest -q \
tests/python/test_prepare_gefs_metadata_handoff.py
```

At **15:32:59 Pacific**, the actual read-only status command completed in
0.182 seconds. It reported **76/128 provisional records**, **140 requests,
responses and settlements, all HTTP 200**, no pending request at that instant
and zero uncertain charges. The fixed first-twelve proof passed and all three
original identities remained active. Final acceptance and the real handoff
were still pending; no expected-success totals were reported as achieved.

## Isolated accounting experiment

The [separate prototype investigation](gefs_inventory_mask_prototype_20261211.md)
retains the production traversal, fresh stat checks, fingerprints and refusal
behavior, and experiments only with batching arithmetic by group membership.
Its synthetic/private-tree CPU results cannot establish a real campaign or
model-fitting speedup. The candidate is not deployed. A representative
post-closure benchmark and actual 512 MiB resource qualification are required
before any production source uses it.

## Remaining gates

The automatic production closeout and acceptance certificate are pending at
this record's initial observation. The new observer must be launched from a
committed physical source and independently inspected. Its source, command,
process identity, finite deadline and actual terminal outcome belong below.

After acceptance, persist the compact handoff only through a separately
counted admission, verify it again before successor preparation, and qualify
a certificate-aware collector/resource authority with its own prospective
window. Preserve all existing retention obligations and the full historical
request ancestry. The current 17:30 review and 18:00 resource expiry remain
unchanged. Scientific input eligibility, full-history preparation, calibration
and reference replacement retain their separate requirements.

## Actual background observer launch and independent inspection

Source/tests/plan were committed and pushed as `b291ac7` before launch. The
reviewer approved the exact source digest above. The new observer is PID
**2053674**, start ticks **1936638879**, from the separate physical worktree
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_continuation_readiness_20261211`.
It is running this command with `OPENBLAS_NUM_THREADS=1`,
`OMP_NUM_THREADS=1` and `PYTHONDONTWRITEBYTECODE=1`:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B \
/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_continuation_readiness_20261211/scripts/prepare_gefs_metadata_handoff.py \
--watch-until 2026-12-12T01:25:00+00:00 --poll-seconds 30 --maximum-seconds 7200
```

It starts no provider request, writes no runtime artifact and never launches
a successor. The latest time to begin its final historical audit is **17:25
Pacific on December 11**; the wait is also bounded to two hours. Its owning
bootstrap has a 7,300-second outer limit, retains at most **128 KiB stdout /
32 KiB stderr**, and can terminate only this new Popen child. The observer's
kernel limits were independently verified: **512 MiB address space**, **64 MiB
per-file size**, **300 CPU seconds**. Its exact argv/PID/start matched the
launch. The process was sleeping between observations, with **zero write
system calls and zero written bytes** in `/proc/io`.

At **15:39:20 Pacific**, the new status tool reported **85/128 provisional
records**, **158 requests/responses/settlements**, all HTTP **200**, no pending
request at that snapshot and zero uncertainty. The first-twelve prefix still
passed; parent, child and original observer remained live. The original
acceptance waiter also remained live. No final certificate existed. The
conditional current-batch estimate remains approximately **16:15–16:40 Pacific**;
this is not an estimate for all remaining metadata or complete input release.

A fresh streaming preservation check verified all **50 protected objects /
394,047,041 bytes unchanged**, including the preexisting user changes and
article/reference assets. Actual original process/start/argv identities and
all active source paths remain unchanged.

The first expanded regression attempt found a historical test fixture that
called the old two-run loader against the now legitimately three-run live
registry. It failed the intended strict namespace rule; production rules were
not changed. The test now uses a private two-directory view of the exact
immutable historical runs. Its full **34-test suite passed in 2.24 seconds**.
The first expanded attempt otherwise passed 236 cases; a fresh complete
combined run is required before merge and will be recorded below.

## Final regression and integration review

After isolating that historical test, the complete combined suite passed:
**237 tests in 141.21 seconds**. This comprises 34 predecessor-manifest,
28 resource-reference, 60 bounded-controller, 36 acceptance-verifier,
41 new handoff and 38 isolated-prototype cases.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B -m pytest -q \
tests/python/test_prepare_gefs_remaining_manifest.py \
tests/python/test_gefs_bounded_resources.py \
tests/python/test_continue_gefs_bounded_metadata.py \
tests/python/test_accept_gefs_bounded_metadata_clock.py \
tests/python/test_prepare_gefs_metadata_handoff.py \
tests/python/test_gefs_inventory_mask_prototype.py
```

Independent final review approved the exact handoff source
`4be428361f26e945cac18f5e4f1c65b556f52ac59e684a348f819f879a69d280`.
Its blocking findings were addressed before launch. The prototype received
separate accounting/traversal review and retains its later deployment gate.
All **174 local documentation links** checked in the two indexes and current
stage documents resolved; `git diff --check` passed.

At **15:40:56 Pacific**, the three active physical source digests still matched:
producer `ce683d40...b583231`, resource checker `5eda49f5...83669c`, and acceptance
verifier `e82e411f...5f417`. No production source, current authority, ledger,
article or reference-fit object was modified by this stage. The observer and
its physical source must remain available after merge. Its actual full-data
handoff outcome remains pending while collection is active; fixture success
is not substituted for that result.
