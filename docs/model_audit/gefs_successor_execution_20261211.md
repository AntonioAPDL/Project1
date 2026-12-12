# Finite successor: implementation and execution

Latest status, **11 December 2026, 17:51 Pacific**: the reviewed implementation
is merged in PR 59; the actual 512 MiB offline qualification and independently
recomputed timing/storage assessments passed. A separate production grant is
live, batch 1 of 7 is collecting metadata under verified process limits and
exclusive locks. Its first-eight-record audit passed (12 settled requests,
zero uncertainty); those eight records remain provisional pending full batch
closure. The accepted baseline remains **137/960 records**. Conservative completion estimate for
this first metadata packet: **12 December, approximately 06:15 Pacific**.
No article, fitted result or scientific-source adoption has changed.


This follows the [frozen successor plan](gefs_successor_execution_plan_20261211.md)
and the [actual closeout/benchmark assessment](gefs_postclosure_review_execution_20261211.md).
The latter was pushed and merged in [PR 56](https://github.com/AntonioAPDL/Project1/pull/56),
main commit `69bd1dd686567ed63107494d1d2b9fd54ebcaa0d`.

## Audit and scope

The baseline is the independently accepted **137/960** records of the first
registered metadata packet, **254 charged requests**, **685,308 body bytes**,
**101,680 header bytes**, and zero uncertain charges. The exact residual is
**823 records / 1,642 first-pass queries**. This packet is not the full
51-origin numerical study. Metadata progress must not be reported as complete
forecast-origin bundles, source adoption or fitted-model validation.

The actual inventory candidate did not meet the fixed advancement threshold;
the reference implementation remains selected. A new helper/controller is
needed because the previous source, fixed scope, raw HOLD and finite clock
cannot legitimately serve as the new producer. The implementation preserves
the old sources and ledgers, actual source/owner identities, original
accounting equations and every cumulative limit.

The root plan is frozen at its retained physical postclosure worktree path:
**8,250 bytes**, SHA-256
`6a867eeaa0e6ffb0ed49255f7f884bea1ddb3be356d58741d363bc0ce535a6dc`.
The new prospective review is **12 December, 12:00 Pacific**, resource expiry
**13:00 Pacific**; the original grant remains unchanged. Maximum new children
are **one offline qualification plus seven production**, retaining the three
old bounded children for an eleven-child lineage ceiling.

At **16:27 Pacific**, all **50 protected objects / 394,047,041 bytes** were
rehash-verified unchanged. The nested article remained clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`; main's existing `.gitignore` edits
and untracked rejection-audit directory were preserved through the merge.

## Independent review during implementation

Review confirmed the accepted counts, every raw timing sample, the failed
0.5-second advancement criterion and the decision to retain the reference.
It clarified the eight-child successor ceiling before the plan was frozen.
Code review then identified and corrected transaction-object identity,
historical flags needed for exact handoff reproduction, skipped-batch refusal,
bounded JSON reads and post-slow-guard source/clock checks. These were source
findings before any new runtime authority or service request.

Bootstrap ordering also requires explicit treatment: the new helper cannot
read a candidate plan that has not been published, and cannot publish it under
an authority that does not yet exist. The plan must first be admitted through
the still-live original counted monitor transaction. The separate prospective
resource authority then binds that actual plan; qualification and production
grants follow in that order. New directories confer no extra allowance.

Final exact source identities, test results, actual qualification, admission,
process limits, progress and terminal outcomes are recorded below as observed.
No planned, launched or partially captured result is described as accepted.

## Resource implementation verified before bootstrap

The helper and unchanged default assembler were committed and pushed in
`d9653ade7e8fe5f4406d7bec2c738d7b11561eab` and
`f160cb2e20e30a06382f9198c2be4566521cee4f`, then cherry-picked into the root
integration branch. Their retained physical worktree is
`gefs_successor_resources_20261211`.

| Source | Bytes | SHA-256 |
|---|---:|---|
| `scripts/gefs_successor_resources.py` | 21,287 | `8943e305872bac085aaebc2160e52f97cd87b14d4bca325c3211716bf48da15e` |
| `scripts/gefs_successor_inventory.py` | 40,706 | `67625483e51ba3fb8cc2a91d5231714b7bddd3bafeead3d3d1856233afbca711` |

All **47 focused tests** passed. Independent review reproduced the tests and
confirmed AST equivalence to the frozen default except for the purpose text
and true new entry-point identity. Refusal tests cover source/plan mutation,
old identity claims, transaction ownership, clock crossing during slow guards,
bootstrap ordering, overwritten targets, bounded reads and unchanged limits.
An import-only probe under the actual qualified interpreter and **512 MiB**
address-space limit passed at **289,108 KiB VmPeak**. It performed no full
inventory, ownership acquisition, request or runtime publication; it is not
the real callback qualification.

## Timing policy fixed before actual qualification

Before observing successor qualification timings, the root specified a
reproducible production assessment, separately bound into the execution grant:

- Complete-callback cost is the larger of **1.10 times its measured mean**
  and its **nearest-rank 90th percentile** in the actual qualification. Use
  complete callbacks, including validation and transaction work.
- Method-specific request cost is the **nearest-rank 95th percentile** of
  the accepted predecessor's 244 request-to-settlement durations: **5.236931
  seconds for HEAD**, **4.757418 for GET**. Derive these from the original
  closed ledger, rather than accepting those numbers without provenance.
- Every child includes **1.25 times the complete measured cold setup**,
  from before initial validation through history replay and resource-session
  initialization, plus **120 seconds closeout and 60 seconds contingency**.
- Derive callback and method counts from the actual batch and implementation.
  The per-child actual-sample audits add callbacks for every batch, in
  addition to request/persistence guards, checkpoints and initial/final guards.
  This overhead must not be priced as a single audit for the whole campaign.
- Refuse production if any projected full batch exceeds **7,200 seconds**,
  the combined projection fails the global review window, the qualification
  parents/children have not closed normally, or the required **7,530-second**
  child-launch margin is absent. Bind the exact qualification, timing vectors,
  predecessor ledger, sources and recomputable assessment.

This is a conservative descriptive operating projection with hard runtime
limits, not a probabilistic completion guarantee. A refusal is evidence for
a separately justified smaller partition; it does not justify weakening
checks or changing an observed threshold to force launch.

## Controller and outer-supervisor verification

The true controller was committed as
`205e1e46d13d3b30b48c41b322f38d8265d1696d`, then cherry-picked and pushed in
the root integration branch. Retain its physical
`gefs_successor_controller_20261211` worktree: **76,861 bytes**, SHA-256
`f7df7577e1345834743b01f8ec658bb792c9ed2dfb15123bbe3740bc554177ec`.
All **61 focused tests passed in 72.74 seconds**. These include a complete
local 823-record / 1,642-query simulation using the original parsers, exact
source/role/range checks, all inherited spending, finite transitions, no retry,
failure preservation, kernel-limit checks and reproducible timing refusal.
An independent reviewer additionally passed 18 targeted cases and approved
the final source. Actual callback counts are **510, 518, 518, 518, 518, 518,
225**, **3,325 total**; each batch includes its own actual-sample audit.

The root's separate outer supervisor is **10,175 bytes**, SHA-256
`734732c905318d4411fa86ccb65c9d4dfa080064b066e5c5a0672b588711f488`,
committed and pushed as `fed71dd`. Its **14 focused tests** passed, including
independent reproduction. It delegates exact PID/start/argv termination and
bounded stderr reading to the actual controller. Counted 32 KiB raw stderr
preallocation preserves failure output even if a later JSON publication is
refused. It rechecks sources, authority and launch margin after slow guards;
SIGTERM invokes exact-owned-parent cleanup. Qualification-parent wall limit
is **2,400 seconds**; production supervision ends at the global review plus
five minutes for cleanup. Both use **2 GiB address space**, **64 MiB file
limit**, CPU **3,600 seconds soft / 43,200 hard**, with stdout discarded and
stderr **128 KiB read / 32 KiB retained**. Metadata children independently
reduce their limits to **512 MiB** and **1,800 / 7,200 CPU seconds**.

Root integration verification passed **119 tests in 72.75 seconds** before
the final three outer-supervisor refusal cases; the final 14-case outer suite
then passed separately. The current suites comprise **122 distinct cases**
(47 resource, 61 controller, 14 outer). Source files remained fixed thereafter.

At **16:46 Pacific**, the actual pure plan preparation exited **0** under
the qualified interpreter, **512 MiB address space**, **300 CPU seconds** and
**600 wall seconds**. An audit hook prohibited network/DNS, writes, mutation,
subprocesses and locks. It reproduced the accepted historical handoff and
returned a **10,233-byte stdout** candidate with parent counts
**128,128,128,128,128,128,55** and query counts
**252,256,256,256,256,256,110**. No runtime publication or new request occurred.
This verifies the real historical replay and partition, not the complete
live callback qualification.

## Actual counted bootstrap and qualification launch

The reviewed sources and execution record were merged in
[PR 57](https://github.com/AntonioAPDL/Project1/pull/57), main commit
`925583f7799bc65f0018d89c6a19b1545e5e173c`, before the qualification launch.
Main was fast-forwarded with the user's existing edits preserved. All
physical source paths remain retained and unchanged.

The bounded bootstrap used the qualified interpreter with **512 MiB address
space**, **600 CPU seconds**, **64 MiB files** and **900 wall seconds**. It
published the candidate plan under the original still-live counted monitor
guard, then the separate prospective resource authority, then the offline
execution authority under the new helper. It exited **0** at **16:49 Pacific**.
All three files are immutable in the existing service-retry runtime under
`monitor/metadata_successor_r01/`:

| Object | Bytes | SHA-256 |
|---|---:|---|
| `plan.json` | 15,879 | `2a31f29051cce2e022ee9e835f6481264d8729de7d3ad3aa8b2497fbca51b4cf` |
| `resource.authorization.json` | 5,058 | `67e3da5dfdaf98c5ac9202efc8624d2f7814e988a272c5941c7c0b751bd5481e` |
| `qualification.authority.json` | 1,712 | `906c744e1d9bce69fc3518687b0b170c310d186656819fd9016d11b8eba2c325` |

At **16:49:10 Pacific**, root launched the committed outer supervisor with:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_postclosure_review_20261211/scripts/supervise_gefs_successor_parent.py --authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/metadata_successor_r01/qualification.authority.json
```

Its live result is provisional until the child, parent and outer wrapper all
close successfully. A separate lightweight observer checks only the fixed
launch records and exact `/proc` identities/limits/descriptors; it does not
scan data trees, acquire ownership, repeat ancestry or make service requests.
Production remains unadmitted pending actual qualification and timing results.

The independent lightweight observation verified outer PID **2087393**, start
ticks **1937061710**, exact wrapper source/arguments; and parent PID **2087719**,
start ticks **1937067299**, exact controller source/arguments and parent-child
relationship. Both actual kernels show **2 GiB AS**, **3,600/43,200 CPU
seconds**, **64 MiB file limit**. Outer/parent VmPeak values at observation
were **467,616 / 461,248 KiB**, HWM **158,696 / 151,748 KiB**. These are
provisional process observations, not child qualification results. The actual
parent launch timestamp was **16:50:04.757 Pacific**.

## Actual r01 qualification failure, preserved

The actual child was PID **2088182**, start ticks **1937072792**. Independent
observation verified its exact source/arguments, **512 MiB AS**, **1,800 CPU
seconds**, **64 MiB file limit**, and actual exclusive retained FLOCKs on
descriptors **4, 5 and 6** for the original family, worker and campaign paths.
Observed VmPeak was **395,748 KiB**, HWM **86,984 KiB**.

At **16:51:59.614 Pacific**, the child exited **1** before reaching the local
fixture: `AttributeError: 'Helper' object has no attribute 'usage'` in the
unchanged reference assembler's constructor. The parent and outer wrapper
then closed; the outer exited **2** at **16:52:31.486**. All three exact
identities are independently verified stopped. No real HTTP request or new
metadata ledger was created; the accepted baseline remains **137/960** and
**254 spent requests**. No successful qualification or production grant exists.

The helper interface tests missed a method called by the actual constructor.
The failed actual-limit test exposed that omission before acquisition. The
complete bounded stderr and original HOLD/exit records remain unchanged:

| Object in the r01 monitor namespace | Bytes | SHA-256 |
|---|---:|---|
| `qualification.child.exit.json` | 2,029 | `a5a4077e52c92ad69f4d5f83150e89ce430a6323e47d13ea047aac336c7dab60` |
| `qualification.child.diagnostic.json` | 5,837 | `78d6ffc0bed848a2c746da7d43c5fd35d42d1185bfeaa50dabe636e690e6ef26` |
| `qualification.parent.receipt.json` | 8,029 | `82b9639aa9dfcfc36f4af83380c02c9e41131d3c779b40ed7d47aeba86453465` |
| `qualification.outer.exit.json` | 6,056 | `c26b4d9f3f88ced47c57a8f36e921244f0336e0515d8b56a8bfa37a509d85a15` |

A static contract audit derives 31 unique helper attributes from the actual
assembler; `usage` is the sole unresolved member. The justified repair is
the exact `packet_usage(ROOT, ALLOCATIONS)` adapter plus complete interface
coverage. It requires separate physical r02 sources, a new prospective plan
and counted permissions, preservation of this failed attempt, and repetition
of the real 512 MiB qualification. No old source, certificate or HOLD is
rewritten, and no request/storage allowance is renewed.

## Prospective r02 repair verified

The [separate repair plan](gefs_successor_usage_repair_plan_20261211.md) is
frozen at its retained `gefs_successor_repair_20261211` physical worktree:
**6,078 bytes**, SHA-256
`1705269ed5c5636be89f4c25e7a8859533c8e65b4fd0f41bf6fcdbf80dff18f5`.
It explicitly retains the failed qualification: eight current r02 children,
one previous failed successor child, nine successor children total, twelve
including the three original bounded children. The request/storage quotas,
accepted baseline, prospective review/expiry and timing policy are unchanged.

The helper correction is the exact `usage()` adapter. New tests derive all
**31 required attributes** from the actual assembler AST, verify their
resolution, compare packet-usage equivalence and exercise the genuine
default constructor on private measurements. They also bind the actual r01
failure: thirteen closed controls, four old sources, full **1,480-byte**
stderr, three stopped process identities, no qualification report and no
real output ledger. That history remains valid after legitimate r02 output.

| Retained physical source | Bytes | SHA-256 |
|---|---:|---|
| r02 resources / `gefs_successor_resources.py` | 28,845 | `02de26d54395d2b6e2ce45ac3ba7c20b243bb81047f1f90b3e72c4a8ca6e57a1` |
| r02 resources / `gefs_successor_inventory.py` | 40,710 | `a8dd8ceaa3a917246be4d244215d3b74f6bbaed3191df0e4959fd273195954de` |
| r02 controller / `continue_gefs_successor_metadata.py` | 77,328 | `e4261721716ddaadbe384bd3bc1673969c928bebee5ca734c24092750b97b2a2` |
| repair root / `supervise_gefs_successor_parent.py` | 10,179 | `01c65d049dac3ccd257a610d372330ea1f96c25a6f67d0ebe14175356b1c21f7` |

Helper/inventory source commit **511e3eed8eecd0a78e037fe2442961c99603d70c**
and controller commit **ccab2b9eb44a5d2f1cf1f1e12b5ccb3ba6c8ddb6** were
pushed, independently reviewed and cherry-picked. The controller's remaining
algorithms are AST-identical to r01; only true sources, namespace, plan and
preserved failure/lineage bindings change. The outer wrapper likewise changes
only its two true namespace/source constants, with AST parity enforced.
All **137 focused tests** pass across suites: **59 resource**, **63 controller**,
**15 outer**. Independent review reproduced the resource suite and targeted
controller parity/lineage cases.

At **17:02 Pacific**, the actual r02 pure preparation exited **0** under the
same bounded read-only **512 MiB / 300 CPU / 600 wall-second** protocol. It
returned **15,417 stdout bytes**, reproducing the full historical handoff and
the new failed-attempt proof with the same seven-batch residual. No locks,
runtime writes or network requests were permitted. The real callback
qualification is still a separate gate.


## Actual r02 qualification and independent storage diagnosis

After PR 58 merged the interface repair, the actual repeated read-only replay
and counted bootstrap completed successfully. The r02 runtime namespace is
`gefs_service_retry_20261211_r01/monitor/metadata_successor_r02`:

| Object | Bytes | SHA-256 |
|---|---:|---|
| `plan.json` | 21,927 | `368a50f7c63ddd9fecd188c2596ebb6f342bf9595246f52477a8335bd06db8f2` |
| `resource.authorization.json` | 11,037 | `d0c0862ab41bc5f59041c81131d58b7b3bcca6298b4d920949e4f410aa2deda9` |
| `qualification.authority.json` | 7,748 | `bb4a76f1447ed040c2b336d835074450e691760ee40a1ad865db04cac298caca` |
| `qualification.parent.receipt.json` | 9,356 | `aede189c6bb10aff8acae417de482f77d143459203cc2e483e42a940fcf6b05e` |
| `qualification.outer.cleanup.json` | 3,836 | `17aa3c31bb9d62f76fca9b8e876ce50c5b0ac6c4671bf22a67f6e37487d179c5` |

The outer, parent and child identities were **2098829/1937181670**,
**2099172/1937187374** and **2099512/1937192898** (PID/start ticks), respectively.
Independent observation verified the same actual kernel limits and retained
exclusive family/worker/campaign descriptors. The repaired default resource
constructor and reference comparisons completed. The child entered the
fixture function, but its first 512 KiB guard failed before fixture directory
creation or local transport with `Dynamic unused-capacity free-space reserve
does not fit`. It exited **1 at 17:12:27.590 Pacific**.

The normal exit/diagnostic publications encountered that same free-space
refusal. Preallocated parent cleanup retained the complete **2,130-byte** child
stderr, SHA-256
`30717e4cf802e6339280b4cd2b34c61cc7f9460d0c1ae26441254da342ce335b`.
The outer closed with exit **2** and reserved `HOLD_EXIT_PUBLICATION` cleanup
at **17:12:43.467**. All three exact process identities are independently
confirmed closed. No simulated or real HTTP started, no new acquisition
ledger exists, and there is no r02 qualification PASS or production grant.
Accepted progress remains **137/960 records, 254 spent requests**.

A separate pre-production audit found the metadata directory nested inside
both original 64 MiB ancillary scopes: their saved headroom was only
**629,813 / 1,132,304 bytes**, while the observed 128-record output suggests
about **12.2 MB** for the remaining 823 records. The packet monitor is outside
these two groups and remains separately counted. Raising only its allocation
would not fix the nested metadata restriction.

The [new prospective capacity plan](gefs_metadata_capacity_plan_20261211.md)
therefore preserves both failed attempts and introduces an explicit 24 MiB
metadata-only ancillary supplement, with new 88 MiB inner/outer and 256 MiB
aggregate obligations. No original limit is silently patched. All other
caps, full campaign reservation, source checks and timing requirements remain.
Both fresh physical admission and a complete-remainder storage assessment
must pass before production.

A closed read-only diagnosis measured **76,994,945,024 free bytes** against
**77,074,202,340 required**, a **79,257,316-byte** deficit under the original
rules (512 KiB incoming plus directory exposure). Safe Git sparse checkout
then recovered **337,346,560 bytes** across sixteen closed, clean metadata
worktrees. Every retained script/document/configuration and root-file identity,
commit and clean status was checked before and after. The reversible commands
and results are in [the compaction record](gefs_checkout_compaction_20261211.json).
The primary workspace, nested article, runtime evidence, data, fits and active
capacity worktrees were untouched. This creates room without reducing any
reserve; only a fresh actual guard can establish current admission.


## Capacity implementation reviewed before admission

The frozen prospective capacity plan is **9,701 bytes**, SHA-256
`fe9d473afebcbe7686c2d1aab1a005fd90477b0d673237713df95d2643dc7fbb`.
Resource commit `096ff76e53205feef934618c90095311f0e10956` and controller
commit `b5aa0a00bd720951d49d1dda0cad22bd74e59034` were pushed and independently
reviewed before any new runtime publication.

| New physical source | Bytes | SHA-256 |
|---|---:|---|
| Capacity resource helper | 42,970 | `5218b183696304c565cbdc5449a0bea51ba77dbc651bfec0164006393c4ac9ce` |
| Capacity inventory | 47,014 | `c1c222df97651050edfb080f5110b29cd953624fd72efa5b0fcd29a1b74b3a67` |
| Capacity controller | 87,020 | `f086fdbb749bc8a77955d8f1ace3f5e556ef0d1c9a123f7603d448beb1127d71` |
| Capacity outer wrapper | 10,182 | `d43d53707ada189903841989196416d78bf0e99fa2be1c20b1586d2c551722c4` |

The integrated **178 tests passed in 69.37 seconds** (88 resource, 75
controller, 15 outer). Independent review reproduced all 88 resource and 15
outer tests plus 14 targeted controller cases. The default inventory class
remains AST-equivalent; explicit policy changes cover only the prospective
supplement, exact non-metadata bounds, preserved failures and separate storage
certificate. The actual candidate resource authority is **5,809 bytes**:
compact proof digests bind both full failure proofs retained in the plan,
so the original **16 KiB** authority-reader bound remains unchanged.

The actual read-only preparation exited **0** under the qualified interpreter,
**512 MiB address space**, **300 CPU seconds** and **600 wall seconds**, with
network/DNS, writes, locks and subprocesses prohibited by an audit hook. Its
**20,445-byte** stdout candidate reproduced **823 records / 1,642 queries**,
seven disjoint partitions, **254 inherited requests**, and the explicit
**88 MiB / 256 MiB / 24 MiB supplement** limits. It preserves two earlier
failed qualification children: eight currently permitted children, ten total
successor children and thirteen total bounded lineage children. Preparation
is not actual callback qualification or a production grant.

All **50 protected objects / 394,047,041 bytes** were rehashed unchanged after
the checkout compaction. The nested article remains clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`, and the primary workspace's existing
`.gitignore` edit and untracked rejection-audit directory remain preserved.


## Actual prospective capacity bootstrap and qualification launch

[PR 59](https://github.com/AntonioAPDL/Project1/pull/59) merged the reviewed
capacity implementation into main as
`95a877d18f7c03aacc650cc086db0fdec765cb05`. The primary workspace was
fast-forwarded with the user's existing edits preserved. Both historical
physical source sets remain unchanged.

The actual bounded bootstrap exited **0**, before the original **18:00 Pacific**
expiry, and passed the original physical free-space reservation. It published
these immutable counted controls under `monitor/metadata_capacity_r01`:

| Object | Bytes | SHA-256 |
|---|---:|---|
| `plan.json` | 27,767 | `c4c4fee58d01a4dba9a103bb0ea16f6ee638bc44e16dc6780fa334090a244e19` |
| `resource.authorization.json` | 5,821 | `c7d60bef9a8a2ce41501c63d88a215f94b74249531cff3cdd96243071b6eb908` |
| `qualification.authority.json` | 13,514 | `5eeffbb6181ec511e27adafaa96a0dd27038ae2667704bc8ee80fd8e722a2dfb` |

The actual outer, parent and child identities are **2116209/1937302126**,
**2117244/1937308044** and **2118190/1937314065**. Parent launch was
**17:30:12.213 Pacific** and child launch **17:31:12.417**. Independent fixed-file
and `/proc` observation verified exact source/arguments, parent relationships,
**2 GiB** outer/parent and **512 MiB** child address-space limits, prescribed
CPU/file limits, and retained child descriptors **4/5/6** with exclusive locks
on the original family, worker and campaign paths. The observed child VmPeak
was **498,932 KiB**, HWM **189,916 KiB**.

This is an actual launched offline test, with network/DNS prohibited. Its
result remains provisional until the child, parent and outer wrapper all close
successfully. No production authority or new real metadata request has been
issued at this stage. Separate measured timing and whole-remainder storage
assessments remain mandatory.


## Actual qualification PASS and full-remainder assessments

The actual qualification completed successfully in **354.881571 seconds**, with
**81.651034 seconds** complete cold setup and **28** complete guard callbacks.
It independently audited all eight local fixture records (four both-missing,
four HEAD-only; twelve simulated queries), and verified a settled 503 stops
before a second query or another batch. The simulated uncertain body charge
was retained only in the isolated failure fixture and never accepted or
applied to the real request ledger. Network/DNS were prohibited; real HTTP
remained **zero**. The child exited **0**, parent reported
`QUALIFIED_AWAITING_SEPARATE_PRODUCTION_GRANT`, and outer exited **0** with
`PARENT_EXITED`. All three exact process identities are independently confirmed
closed, with no outer stderr.

| Counted object | Bytes | SHA-256 |
|---|---:|---|
| `qualification.json` | 18,295 | `c29fdb09971b5abc5e12deb1f0e7ce396e84a322fb6c26a324a83fd93318e90a` |
| `qualification.child.exit.json` | 2,052 | `ffb7d5bb9070fe943aa3929371a034fe9965f2d1f647f2fb101aceae59a521c9` |
| `qualification.parent.receipt.json` | 2,575 | `717a65d1642ad29be936a52cfb4786e0e6731b7d91ee7a5ed70b78237f874441` |
| `qualification.outer.exit.json` | 6,092 | `4188528a9571cd0ac884ed0c020b9c35bf7bbc2031cbb86927f52c55c4c73c7a` |
| `timing.assessment.json` | 8,883 | `455485168d2fdaebc4b7a8df13d64faf586ac8f00f1833cb9fa8beb72142870b` |
| `storage.assessment.json` | 4,782 | `1898a0b038ca6c3349dcf46e0dc86535793d4f0bd608d291ff46c0d24bbcf38b` |

The same independent reviewer reproduced both assessment calculations and
source bindings without runtime mutations or additional scans. The measured
mean/p90 callback cost was **9.499823 / 9.775245 seconds**; the prescribed
cost is **10.449805**, the larger of 1.10 times mean and p90. Inventory
construction averaged **7.079872 seconds** across **148,983 entries**, which
explains most of the cost; the reference remains selected. All **3,325**
callbacks, **1,642** first-pass queries, setup and closeout allowances are
included in the **44,926.368-second (12.48-hour)** total projection. Every
batch fits 7,200 seconds; the largest is **6,974.340 seconds**, leaving a
**225.660-second** per-child margin. This is a descriptive conservative
projection, not a probabilistic completion guarantee or permission to retry.
Actual source-bound timeouts and stop rules remain enforced.

The whole-remainder storage assessment reserves all remaining metadata
(**21,032,139 bytes**), monitor (**1,123,088**) and pending publication
(**655,360**) exposure. Worst-case inner/outer ancillary occupancy is
**88,166,550 / 87,664,059 bytes**, below 88 MiB. The candidate upper bound is
**2,869,785,932 bytes**, below 4 GiB. All required physical components sum to
**77,098,558,756 bytes**, against **77,321,703,424 free** at assessment:
**223,144,668 bytes** additional margin. The full uncredited 40 GiB campaign,
30 GiB reserve and all other caps remain intact. Live free space is checked
again at grant publication, launch and each request/persistence boundary.

The approved next action is the distinct, counted production authority and
finite supervised seven-batch collection. First-batch continuation beyond
eight records is conditioned on the implementation's actual sample audit;
each later batch also has its own sample and complete independent closeout.
The approximate projected finish from launch is **Saturday 12 December,
06:15 Pacific**, subject to actual service performance and all stop conditions.
This remains completion of the first 960-record metadata packet, rather than
complete 51-origin numerical bundles or model fitting.


## Distinct production grant and supervised launch

After both assessments passed independent review, root issued the separate
counted `production.authority.json`: **14,271 bytes**, SHA-256
`558ed21022b1223eebe5cc0bb10ae0801edada0be10ad16ecb2d1222f83863c2`.
Its publication passed a fresh physical guard. It binds the actual successful
qualification and both counted assessments, preserves all 254 spent requests,
and permits only the seven disjoint remaining batches and 1,642 first-pass
queries. No retry, native GRIB retrieval, source adoption, fitting, article
change or input-release promotion is authorized.

The actual launch command is:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_metadata_capacity_20261211/scripts/supervise_gefs_successor_parent.py --authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/metadata_capacity_r01/production.authority.json
```

The persistent outer/parent/child supervisors retain actual launch records,
kernel limits, bounded diagnostics and exact-owner termination. They repeat
live source/resource/request checks and independently audit each closed child
before launching the next. Global review remains **12 December, noon Pacific**,
with finite cleanup and the unchanged **13:00** resource expiry. Launch or
partial capture is not a completed or accepted batch.


Independent production observation verified outer **2128052/1937379626**,
parent **2129133/1937385857** and first-batch child **2130215/1937394085**.
The child launched **17:44:32.619 Pacific**. Exact source/authority/arguments
and parent relationships match. Outer/parent limits are **2 GiB**, CPU
**3,600/43,200 seconds**, and **64 MiB** files; the actual child has **512 MiB**,
CPU **7,200/7,200**, and **64 MiB** files. Its descriptors **4/5/6** retain the
three exact exclusive owner/worker/campaign FLOCKs. The first actual metadata
requests began; this provisional activity does not alter the accepted baseline.


## Initial real-record audit passed

At **17:51:09.976 Pacific**, the first eight actual records had completed.
`batch01.sample.audit.json` is **1,102 bytes**, SHA-256
`81908d6b0b88af19bed82b345cd0bd542eb2c51b4104df031b4cb7eaa6848a29`.
It reports **PASS**, exact producing source/authority, eight parents, twelve
settled requests, **22,642 body bytes / 4,804 header bytes**, and **zero uncertain
body/header charges**. It checks the strict roles, original ranges and typed
permission flags. Its immutable **31,344-byte** ledger prefix has SHA-256
`4a277e571b1bdfd914d0c9fa84b45a2b2dc1901491aa20bb67a4bb699c75ccf2`.

The producer continued beyond the mandatory initial sample under the same
finite grant. Batch 1 of 7 remains active, with six later batches queued;
none is called closed before its complete audit and producer exit. The
accepted baseline remains **137/960**, with eight additional sample-audited
records provisional at this observation. All later sample/complete closeouts
and stop conditions remain enforced automatically by the existing supervisor.
