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
| Actual r02 offline qualification | Not launched |
| Separate production admission and metadata | Not launched |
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
