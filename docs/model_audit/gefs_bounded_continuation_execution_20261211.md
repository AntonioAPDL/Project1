# GEFS bounded continuation: execution and evidence

This record implements the
[prospective plan](gefs_bounded_continuation_plan_20261211.md) and continues the
[costed metadata analysis](gefs_remaining_metadata_cost_plan_20261211.md).
The source worktree is
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_continuation_20261211`,
branch `audit/gefs-bounded-continuation-20261211`, based on main
`9ba53b35098675d1950d4610ccc57512cb2b3e2e`.

## Starting audit and justified refinements

At **1:46 p.m. Pacific on December 11**, the previous packet remained
`CACHED_PILOT_AND_REMAINING_SAMPLE_FINISHED`. Its three producer identities
were inactive. The main checkout retained only the preexisting user changes
to `.gitignore` and `docs/environmetrics_rejection_audit_20261107/`; these are
excluded from this work. No fit, manuscript or original source was changed.

At **1:52 p.m.**, a fresh hash check verified all **50 protected objects /
394,047,041 bytes** unchanged. Free filesystem space was **78,512,373,760
bytes**. This is a historical measurement, not an admission decision or a
substitute for fresh per-request free-space checks.

The manifest audit distinguishes the frozen original two-run retirement from
the next prospective output. Full old audits run during pure preparation
before a third run exists. The new source-bound manifest then certifies that
closed historical state; a separate explicit registry admits the new output
and refuses unknown ledgers. Old admission code is never silently relaxed.

The resource-path audit refined the earlier hypothesis about the 23-second
checks. Several overlapping `Path.rglob`/`stat` traversals repeat accounting
work, while existing proof functions already cache some immutable closure
work. The first optimization therefore consolidates fresh accounting scans
without a broad new proof cache. Both original file-only and directory-inclusive
metrics must remain equal. This is a narrower, more directly verifiable change
than caching the entire prior snapshot.

The coordinator design uses **one qualification child and one production
child**, with separate mode-specific authorities and sequential parent runs.
The qualification never enables HTTP automatically. After its actual measured
result, production admission will bind that exact report and an explicit
maximum parent count. One continuous production ledger/Budget preserves costs
across task checkpoints and avoids unnecessary per-wave ancestry replays.
The first mixed-mode production checkpoint must pass an independent audit
before remaining admitted tasks proceed. All old records remain immutable.

## Stage status

| Stage | Current status |
|---|---|
| Closed sample and protected evidence | Verified |
| Exact 951-parent manifest and tests | Implemented; read-only 512 MiB probe and 34 tests passed |
| Fresh resource-accounting optimization and parity/failure tests | Implemented; 28 tests and independent review passed |
| Composed coordinator and tests | Implemented; 42 tests and independent review passed |
| Actual source-bound 512 MiB offline qualification | Launched; stopped before resource benchmarking: historical-manifest reader bound incompatible |
| New production authority / HTTP | Not admitted or launched |
| Full-study scientific input acceptance | Separate unresolved gates |
| Model fits / article changes | None authorized by this stage |

Append actual source identities, commands, tests, runtime controls, benchmark
results, admission decisions and independent production evidence below. A
passing fixture or stopped process must never be reported as completed real
metadata acquisition.

## First actual pure manifest probe

The manifest developer's read-only probe passed under **512 MiB** in **77.70
seconds**, using the same qualified interpreter as the frozen authority:
`/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python`.
It replayed **210,984 full historical request keys**, bound **165 closed
evidence references**, and reproduced the 951 parents / 1,886 queries and all
ten prior requests/costs. No runtime file, ledger, lock or request was created.
Static prior META occupancy was **2,240,383 logical / 2,392,064 allocated
bytes**, over 48 files / 61 entries. The mutable META root directory's
allocation is delegated explicitly to the fresh live resource check.

The initial default-serialized candidate was about **2.04 MB**. Final exact
compact/pretty sizes and source identity follow after tests freeze the source;
monitor admission must account for its actual serialized bytes. This probe
is evidence preparation, not the composed current-source offline resource
qualification or production permission.

## Manifest source and focused independent review

The final manifest source is **22,803 bytes**, SHA-256
`4fd4396928ff01a92f34b5cd37855ba077b88eb6bfe4789a8bad3470ce947e53`.
Its **34 tests passed** in 1.47 seconds. The final-source 512 MiB pure probe
took **85.09 seconds** to prepare, **23.81 seconds** for a cold independent
validation and **0.154 seconds** for hot validation, **109.07 seconds** overall.
Peak RSS was **127,980 KiB**. The private temporary output was removed; no
runtime file, owner lock or HTTP request was created.

The exact manifest size is **1,973,267 compact bytes / 2,356,495 pretty-printed
bytes**, before the helper's final newline. The latter must be charged along
with existing monitor occupancy and incoming allocation allowance under the
unchanged 4 MiB monitor quota. Its source test file is 12,348 bytes, SHA-256
`c1c53b2eb049c6cbe1576fa7c2dbb6f102e9cd341ed64f6d34f54cbb43d88ee4`.

Independent resource review found the one-pass file-only/directory-inclusive
accounting mathematics equivalent, including nested roots, missing roots and
directory allocations. A subsequent coordinator review identified a distinct
control-publication issue: pending compact controls need their incoming bytes
reserved against the monitor quota, rather than relying on the ordinary
metadata-output exposure check. That source correction and its tests are
being completed prospectively before admission; no runtime grant has yet
been created.

## Final source review and combined test result

The control-publication correction is complete. Owned control writes now
reserve their pending bytes against both the outer metadata exposure and
the original monitor quota within the same packet transaction. The resource
checker also records baseline and hot-check timing components; the coordinator
separately times complete callbacks, including validation and packet waits,
so engine-only timing cannot be mistaken for end-to-end savings.

| Final source | Bytes | SHA-256 |
|---|---:|---|
| `scripts/prepare_gefs_remaining_manifest.py` | 22,803 | `4fd4396928ff01a92f34b5cd37855ba077b88eb6bfe4789a8bad3470ce947e53` |
| `scripts/gefs_bounded_resources.py` | 40,639 | `5eda49f539a5db28d94070dbfd887d1d97c83747d6976a9b7c7501a6fe83669c` |
| `scripts/continue_gefs_bounded_metadata.py` | 49,375 | `1900719e2cb4ad59995c7598f355f1f188645114204c93101064e7c4d2050420` |

The root ran all three suites together on those final sources: **104 passed
in 65.59 seconds**. Independent reviews approved source bindings, exact
historical costs, fresh file/directory accounting, device/alias/tree/ctime
checks, live retained kernel ownership, unchanged free-space/cap mathematics,
typed receipt flags and exact one-pass request scope. Both earlier failed
and successful packets remain untouched. Production is still gated by the
actual composed offline qualification and separate prospective authority.

Reproduce the final checks from the new worktree or merged repository:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B -m pytest -q \
tests/python/test_prepare_gefs_remaining_manifest.py \
tests/python/test_gefs_bounded_resources.py \
tests/python/test_continue_gefs_bounded_metadata.py
```

The tests exercise actual original HTTP-byte parsing through all three reuse
modes; raw role/range/native-size/provenance mutations; exhausted and repeated
queries before side effects; actual child kernel AS/file limits; DNS/connect/
connect_ex/name/address audit refusal; typed candidate/authority/receipt
mutations; fresh disk and incoming-monitor refusals; and old-tree changes even
when size/mtime are restored. Twenty-six local README/current-plan/execution
links resolve. No model or article change is part of this implementation.

Before new runtime controls, existing monitor occupancy was **292,913 logical /
438,272 allocated bytes** over 53 files. The prospective pretty manifest plus
newline is **2,356,496 bytes**, leaving about 1.40 MB under the 4 MiB monitor
cap before other new controls and per-write exposure. Actual counted admission
must independently check the full current allocation; these observations do
not waive that check.

## Actual qualification and preserved failure

The source commit `d6334bf8f0e0ca7dce5d111b9ecf77755b1cd1e9` was pushed
before qualification. Counted admission took 125.58 seconds, including 83.95
seconds for the complete pure manifest preparation. The saved remaining
manifest is 2,356,496 bytes, SHA-256
`6cdb33c5d6a54efa295286b0c226253a0e3009e649b91d5b35550678a6cbbee8`.

The actual 2 GiB parent started at **2:14:23 p.m. Pacific** and the actual
512 MiB child at **2:15:22 p.m.** on December 11. Independent `/proc` checks
verified both exact process/start/command/source identities, address-space
limits and 64 MiB file limits. The child exited at **2:15:46 p.m.**, and the
parent closed with preserved `HOLD` at **2:16:13 p.m.**

The error is precise: `setup()` sent the existing **3,941,765-byte historical
resource manifest** to the new controller's generic **2 MiB JSON reader**.
The reader refused it before resource-session construction, ownership or
HTTP. This establishes a reader-compatibility defect; it provides no actual
composed resource-engine benchmark. Synthetic tests had not covered that
actual input size.

All records remain in `monitor/bounded_metadata_r01`. The diagnostic is
5,863 bytes, SHA-256
`3722b0a0370bd5fefbf7ce1d069af0d069819da255ad7d1a9d275f5b1df83dc5`;
the terminal HOLD is 5,609 bytes, SHA-256
`8874f51f4b6d606ddd97bca05736315291a36ab6c2dba40e4dce0b7cc7e975c6`.
Both processes are stopped. No qualification-success report, production
authority, prospective output or new HTTP request was created.

The prospective correction and repeat qualification are documented in the
[reader-recovery plan](gefs_bounded_reader_recovery_plan_20261211.md).
The original bound physical worktree and all failed controls are retained.
