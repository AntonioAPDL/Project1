# GEFS reader recovery: execution and analysis

Implements the [prospective amendment](gefs_bounded_reader_recovery_plan_20261211.md).
The physical source worktree is
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_bounded_reader_recovery_20261211`,
branch `audit/gefs-bounded-reader-recovery-20261211`, based on `d6334bf`.

## Starting diagnosis

At **2:17 p.m. Pacific on December 11**, independent review confirmed both
failed qualification producers stopped, the original HOLD preserved and no
prospective output, success report or production authority. The exact bound
resource manifest has 3,941,765 bytes; the generic 2 MiB reader rejected it.
No network request occurred. Historical metadata costs remain ten requests.

## Current stage status

| Stage | Status |
|---|---|
| Original failure and source preservation | Confirmed |
| Precise reader correction and actual-input regression | Implemented; actual bound manifest readable |
| Independent review and focused tests | Static review and all 122 tests passed |
| Actual r02 offline qualification | Passed; both verified producers exited cleanly |
| Separate production admission and metadata | 128-parent admission selected from actual timings; not yet launched |
| Source acceptance / model fitting / article modification | Not part of this stage |

Append source hashes, tests, counted admission, actual qualification timings,
production decision and terminal receipts here. Preserve earlier observations
with their timestamps rather than converting a failed run into a success.

## Correction and independent review

The new controller is **56,130 bytes**, SHA-256
`ce683d4087e556e56e5ff19ce170a9abe975adeaf29559dc04449b030b583231`.
Its test source is 22,491 bytes, SHA-256
`346dea778efa91a6dde56ea1a8aa2af5f2dfbdf20fe4b45596b26392d0796890`.
The frozen resource engine and remaining-manifest source are unchanged.
The candidate records one earlier failed qualification child plus at most
two new children, preserving that earlier work rather than resetting it.

The role-specific reader bounds allocation to 4 MiB plus one detection byte
and checks the actual parsed bytes against the exact length and SHA-256.
Generic JSON remains bounded to 2 MiB. Predecessor controls include mode,
link-count and inode/time witnesses; the original source is checked even on
a hot control cache. Existing launch/authority/command/diagnostic/exit links
are verified, and both old process identities must remain stopped.

Independent read-only review passed the actual resource-manifest read and
cold/hot predecessor proof in **0.129 seconds**, with all 13 closed controls
and the exact failed source preserved. Eighteen new focused tests passed in
0.88 seconds. The root independently ran the unchanged manifest and resource
suites from the prospective worktree: **62 passed in 2.72 seconds**. All 32
local documentation links checked resolve. These results do not substitute
for the actual composed 512 MiB qualification.

The final complete controller suite passed **60 tests in 67.30 seconds** on
the stated frozen source, including the 18 new tests. Together with the 62
manifest/resource tests, all **122 checks passed**. No further source or test
change followed these checks. Reproduce using the three pytest paths in the
preceding execution document from this prospective worktree. Independent
source review approved the exact final hash before counted admission.

## Actual r02 admission

Source commit `2a0ae0af4820071ccd244aa0efcd764ea52d6e71` was pushed
before launch. Pure candidate preparation reused and independently validated
the exact old remaining manifest in **24.07 seconds**; counted admission
completed in **41.51 seconds**. The old 2,356,496-byte manifest was not copied.
The new qualification authority is 1,397 bytes, SHA-256
`1dfd8d820a61afca22432cbe2fd53cc6f4a6a3c484e747012b7b60b257daadc2`.

Independent inspection at **2:27:48 p.m. Pacific** verified the actual parent
PID **2021269**, start ticks **1936213059**, exact command/source/authority,
2 GiB address-space limit and 64 MiB file limit. Child qualification and its
measured outcome remain pending at this observation. No production grant
or new HTTP request is implied by parent startup.

At approximately **2:27 p.m.**, the root rehashed all **50 protected objects /
394,047,041 bytes**: none changed. Main still retained only its original
`.gitignore` and untracked rejection-audit user changes, and the article
checkout remained clean at `b4a0b1f073dfb8658160ca4d98b8d29644b5c701`.
Draft PR **54** contains the complete implementation and supersedes the
closed draft PR 53 while retaining its commits and physical source path.

## Actual qualification passed

At **2:35:40 p.m. Pacific**, independent review confirmed successful closure
and both process identities stopped. The actual child was PID **2021620**,
start ticks **1936219046**, with the exact 512 MiB address-space and 64 MiB
file limits. The source-bound report is **24,788 bytes**, SHA-256
`70709ec1e91440bb107955bd5e37032bca9d2500e531fc012e41af246dd849af`.
The parent receipt is 2,538 bytes, SHA-256
`fa83c082aabaed11f63afeefce8eb4cc6c1173b59048ba545f250ed90b3f9a39`.
The independent outer observer recorded exit code zero at **2:35:52 p.m.**

| Actual measurement | Result |
|---|---:|
| Fixture parents / reuse modes | 12 / four in each of three modes |
| Simulated requests / settled | 12 / 12 |
| Real HTTP / native GRIB / fits | 0 / 0 / 0 |
| Complete resource callbacks | 31 |
| Total timed qualification, before report publication | 352.92 s |
| Setup and ancestry | 22.38 s |
| Initial original-accounting reference | 26.12 s |
| Optimized resource engine, mean | 8.85 s |
| Complete callback, mean / maximum | 9.19 s / 9.34 s |
| Fresh inventory, mean component | 7.54 s |
| Entries / immutable entries | 148,671 / 148,661 |
| Peak sampled virtual size | 496,640 KiB; below the 512 MiB limit |

The reference is one initial measurement and the optimized mean uses 31 later
checks. Their observed difference includes startup/cache effects; it is not
a controlled estimate of the optimization's isolated speedup. Complete actual
callback times, rather than that comparison, determine production admission.
Fresh inventory scanning accounts for most remaining cost.

## Explicit finite production decision

The full 951-parent implementation needs about **3,795 callbacks**, including
checkpoints and owned control publication. At the measured mean, checks alone
would take **34,888 seconds / 9.69 hours**, exceeding the unchanged 7,200-second
acquisition allowance. The full remaining packet is therefore not admitted.

Admit **128 parents**: 120 both-missing, four HEAD-only and four fully cached.
They need **244 new queries**, **498 resource callbacks**, and two checkpoints.
The recorded conservative projection is

`498 * (1.25 * 9.3394252174) + 244 * 2 + 300 = 6601.79 seconds`.

This reserves a 25% margin over the observed maximum callback, two seconds per
query for network time, and 300 seconds for setup/closeout. Network latency was
not measured by the offline run; the projection is an admission estimate, not
a guarantee. The controller retains its hard wall-time, request, storage,
review and original resource-expiry limits, and stops on the first failure.
The first twelve actual parents must pass their independent audit before the
remaining admitted parents proceed. No new quota or automatic retry is added.

If all 128 complete, the total becomes **137 of 960 registered parents**, with
**823 still unprocessed**, and **254 cumulative metadata requests**. This is
metadata qualification, not native-data retrieval or completed scientific
input bundles. A separate follow-up must address the remaining scope and
inventory cost; the original 3,552 auxiliary member-index gaps also remain
historical unresolved work, never relabelled complete.
