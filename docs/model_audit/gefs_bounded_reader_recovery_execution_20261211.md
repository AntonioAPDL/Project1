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
| Separate production admission and metadata | 128-parent run active; first 12 real parents passed strict audit |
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

## Production launch and supervision

The projection was committed and pushed in execution-document commit
`057ddfd6cbeba68a58b6937ea16be418078289d8` before production admission.
The separate production authority is **1,643 bytes**, SHA-256
`073c1169003141308a4bed2ef328b114e6405e6f92add66bb0cbb822f2962c66`,
binding the completed qualification and exactly 128 parents / two checkpoints.
Counted production admission took **44.09 seconds**.

The parent launched at **2:39:53 p.m. Pacific**, PID **2026029**, start ticks
**1936286093**. Independent inspection verified its exact source/authority/
command and 2 GiB address-space / 64 MiB file limits. At **2:41:15 p.m.**,
inspection verified child PID **2026337**, start ticks **1936292036**, exact
`--phase inventory` command/source/authority and 512 MiB / 64 MiB kernel limits.
The source file remains unchanged at its reviewed and qualified hash.

The parent supervises its one child with a 7,500-second outer deadline and
bounded stderr. The child uses its continuous 7,200-second acquisition Budget,
fresh resource checks, a first-mixed-twelve audit before continuation, and
64-parent checkpoints. An independent outer observer remains attached to the
parent and records its terminal receipt and exit; it cannot launch a retry.
No subsequent stage automatically adopts data, begins a native GRIB download,
changes the article or fits a model.

Initial completion estimate: approximately **4:00–4:30 p.m. Pacific on
December 11**, conditional on successful requests and observed resource cost.
This estimate must be updated from real progress; the finite deadlines and
5:30 p.m. review remain authoritative. Startup is not evidence of completion.

## First actual mixed-mode audit passed

At **2:48 p.m. Pacific**, the first twelve real parents passed their strict
audit. They cover all three retained-data modes, with **12 actual requests**,
all HTTP **200** and settled, **21,430 body bytes / 4,824 header bytes**, and
**zero uncertain charges**. Including the ten earlier requests, cumulative
metadata costs at this checkpoint were **22 requests / 47,463 body bytes /
8,804 header bytes**. No original request was repeated.

The compact proof binds the exact **31,345-byte ledger prefix**, SHA-256
`606b3a920f34c07557050e8b6d857fb49c7947a54c26323868a5fd3205ca913e`,
and the current source/authority. The audit verifies strict member role,
original scientific ranges, native-size totals, raw index digest, retained
provenance, response/request identity and typed permission flags. The running
ledger may grow after that prefix; later requests do not retroactively change
the audited checkpoint.

The observed request-to-settlement time averaged **3.525 seconds**, maximum
**7.490 seconds** over twelve requests. These durations include client and
ledger work, not just network transit, and exceed the initial two-second
allowance. Using actual mean callbacks and these observed request durations
still gives a central estimate within the hard acquisition limit. The margin
is not a guarantee; no authority or deadline is altered. The updated practical
estimate is approximately **4:15–4:40 p.m. Pacific** on December 11, conditional
on subsequent request and resource behavior.

The finite controller and its outer observer continue in the background.
This checkpoint establishes **21 of 960** registered parents including the
previous nine; it does not establish completion of all inputs or all cutoffs.

Independent review reproduced the exact-prefix and all twelve scientific
parent checks in **0.35 seconds** while the running ledger had already grown
to 44,513 bytes. It verified only the bound 31,345-byte checkpoint prefix;
later legitimate requests were not misclassified as corruption. All current
request IDs, roles, raw digests, original ranges, retained references and typed
flags passed. Its private temporary prefix copy was removed without HTTP.

## Additional inherited-clock finding and prospective remedy

At approximately **2:50 p.m. Pacific**, independent review found that the
frozen ledger parser used by the live source's final audit retains an earlier
**4 p.m.** review bound. Acquisition itself uses the actual current **5:30
p.m.** grant and **6 p.m.** resource expiry. Requests in that currently
authorized interval could therefore trigger a final inherited-parser HOLD
despite all 128 parents being captured correctly. This is a concrete late
validation mismatch; it does not invalidate the before-4-p.m. first-twelve
audit or justify changing the live source.

The [separate prospective-clock verification plan](gefs_metadata_clock_acceptance_plan_20261211.md)
keeps collection unchanged and preserves any original HOLD. A new, exactly
bound, network-prohibited verifier will apply the clock already present in
the actual grant and independently check all retained evidence. It may accept
only a normal complete run or that specific full-parent, clock-only failure;
it refuses every other failure. It cannot repeat requests, change original
receipts/ledgers/costs, adopt a scientific source or start fitting.

Its input authority will be committed outside the active runtime tree. A
bounded waiter performs no runtime writes until the producer parent, child
and independent outer observer all stopped and the observer's exit record
exists. Only then can the original free-owner helper count its new compact
certificate against the existing monitor quota. The live outer observer was
verified at **2:51:51 p.m.**, PID **2025615**, start ticks **1936279958**,
qualified interpreter argv `python -B -`, and actual PPid relationship to
production supervisor 2026029. That relationship is bound while it is live.
The complete invocation path is recorded in the tracked input authority.

## Separate validator: final source and tests

The new acceptance-only source is **28,762 bytes**, SHA-256
`e82e411fdf95a16b634696cd9c6cf150889e242633ab7a0c58cfc647dd65f417`.
Its tests are 21,075 bytes, SHA-256
`3b5ed39986c1f964b9ea2b4f3b5c1af5b47d25fc8fe96b6b2755482c8af7bacb`.
All **36 tests passed in 6.00 seconds**, bringing the verified implementation
total to **158 tests** with the unchanged earlier 122 checks.

The new suite exercises all actual selected 128 task definitions through 244
local, simulated HTTP byte streams, full receipt construction and verification
of both normal and exact-clock-only HOLD outcomes. It checks cumulative 254
requests, 137 total parents and the 823-parent / 1,642-query remainder, and
refuses incomplete/counter/adoption mutations. These are isolated fixtures,
not scientific data or actual provider requests. No runtime output was changed.

Structural comparison verifies the copied ledger parser is identical after
only explicit review/expiry parameter normalization. Tests also cover UTC and
clock boundaries, raw index/range/permission mutations, actual live-kernel
parent/observer relationship capture, bounded no-write waiting, diagnostic
lineage, and post-resource-guard source/evidence/clock changes. All retained
ledger, receipt, parent and index hashes are rechecked after the counted guard
before exclusive certificate creation within the same packet lock.

Independent static review confirmed that the unchanged free-owner resource
helper counts the third metadata run without invoking the old two-run
retirement registry. Its original storage/free-space/expiry checks remain
active. The verifier cannot bypass a refusal of those checks.

Reproduce the new focused checks with the same qualified interpreter:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B -m pytest -q \
tests/python/test_accept_gefs_bounded_metadata_clock.py
```

The running three sources and its original bound root plan remain byte-for-
byte unchanged. The new validator's own input authority, memory preflight,
launch and final certificate must be recorded separately; passing tests is
not completed verification of the still-running 128-parent batch.

## Actual validator input preparation and 512 MiB preflight

New verifier source/plan/tests were committed and pushed in `fdf443f` before
input preparation. Its separate tracked immutable inputs are:

- [Acceptance plan input](gefs_metadata_clock_acceptance_input_20261211.json):
  **4,866 bytes**, SHA-256
  `f5e43567ba4a0efce1022c4370908f0ffd7bf908e301f1d458ed6616ed21c351`.
- [Acceptance authority input](gefs_metadata_clock_acceptance_authority_20261211.json):
  **1,650 bytes**, SHA-256
  `68151787fe9d1b199774d6befc26a714747ddb6d6cffb16fd5129c27153d8e02`.

The root prepared those inputs and ran an actual read-only validation using
the qualified interpreter, network/DNS prohibition, **512 MiB address-space**
and **64 MiB file** limits. At **3:04:44 p.m. Pacific**, it completed in
**25.31 seconds**, peak RSS **82,524 KiB**. It reproduced exact source/plan/
production-grant/observer bindings and confirmed all three original identities
still active. A non-waiting invocation correctly refused verification with
the exact live-owner error. No runtime file or certificate was created, and
the runtime control namespace's file set was unchanged.

This preflight demonstrates actual-input and memory compatibility. The future
full retained-data verification remains pending until collection and its outer
observer close. The waiter must stop by **5:20 p.m. Pacific** and finish audit/
publication within the unchanged review/expiry constraints; it cannot renew
the production grant or start any follow-up acquisition.

## Validator launched; original collection continues

Inputs and preflight were committed and pushed in `15f7b96` before launch.
The actual bounded waiter is PID **2037242**, start ticks **1936441944**,
using the qualified interpreter, `-B`, the immutable acceptance source,
`--authority` and the exact tracked authority-input path, followed by `--wait`.
The kernel reports **512 MiB address-space** and **64 MiB file** limits.
At **3:06:45 p.m. Pacific**, it had finished cold validation and was sleeping
in its bounded wait, with no acceptance certificate created. All original
producer/observer identities were still active; no runtime publication was
attempted while their family locks were held.

Both background processes are intentionally finite. The collector continues
its original admitted 128 parents with current caps and audits. The independent
validator waits for complete collector/observer closure, then verifies the
closed retained evidence and publishes only if every source, clock, cost,
scope, scientific-range and resource condition passes. It preserves any
original clock-only HOLD rather than rewriting it. Any unrelated failure
remains a failure. Completion and final certificate are still pending.

## Required closeout and following work

1. When the finite run exits, independently verify the terminal receipt,
   full ledger, exact producer/source/authority, completed-parent set, strict
   ranges/provenance, settled responses and cumulative costs. Confirm both
   actual producer identities stopped. Preserve any HOLD and partial results;
   never restart this authority or rename its output to repeat a request.
2. Only if all 128 parents complete, reconcile **137/960 complete** and the
   exact **823-parent remainder** against the original registered keys.
   Preserve the older auxiliary-member gaps and all scientific acceptance
   gates. Do not promote metadata checks into native-data or bundle acceptance.
3. Fresh scanning is the measured bottleneck. Before another large launch,
   assess reducing per-entry aggregation/fingerprint overhead using the same
   fresh file/directory accounting and mutation/alias/ctime/ownership checks.
   Compare warmed reference and candidate runs under identical limits; the
   initial-versus-later timing contrast above is insufficient for a causal
   speedup claim. Use a separate physical source and actual qualification;
   never edit this active source or relax checks in place.
4. If the remaining workload still requires a longer campaign, prepare a
   separate finite continuation decision after closeout. It must inherit
   every existing ledger/cost/obligation, explicitly account for the third
   run, preserve all old authorities and define its own prospective window.
   The current run cannot renew itself or silently cross its review/expiry.
5. Full-history source evidence, native-file checks and common input-bundle
   acceptance remain prerequisites to calibration. No model fit or reference
   replacement is launched by this software or its background supervision.

## Final pre-merge observation

At **3:07:03 p.m. Pacific**, independent inspection confirmed the exact waiter
PID/start/argv/source/input-authority and kernel limits. It was sleeping after
cold validation, had no children and reported **zero write system calls /
zero bytes written** in `/proc/io`. No acceptance runtime output existed.

At **3:07:46 p.m.**, collection had captured **40/128 parents**, with **69
settled HTTP 200 requests** and no failed response. This leaves 88 admitted
parents to capture; final independent verification remains pending. Including
the previous nine, 49 registered parent records existed at this observation.
The next admitted full checkpoint remains 64 parents; the first twelve already
passed their independent prefix/scientific audit.

A fresh root hash check again found all **50 protected objects / 394,047,041
bytes unchanged**. All **38 current local documentation links** resolved.
This is a timestamped running-state observation, not a terminal success claim.
