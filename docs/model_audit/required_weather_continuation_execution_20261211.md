# Required weather continuation: execution and interpretation

This record implements the [prospective plan](required_weather_continuation_plan_20261211.md).
Baseline main is `c6ea9eef9ad8e57322be8fa28e05c24d49b3ff4f`.
The earlier service worktree is frozen at
`b152569bf89058f7d3c498fa21fb8e790b0fa32b`; new work uses the separately
retained `required_weather_20261211` worktree. Earlier authorities, clocks,
sources, ledgers and successful payloads are preserved.

## Settled auxiliary failure

The exact prior failed member-28 request succeeded. The next 63 requests passed
qualification, and the collector subsequently obtained another 89 indices.
This turn therefore added **153 qualified indices**. The collector then received
HTTP 503 twice for the same member-30 index and stopped as required.

| Item | Settled state |
|---|---|
| Collector | Exited; acquisition stopped at 10:48:37 Pacific; final controller receipt at 10:48:57 |
| Independent observer | Exited; `HOLD_INDEPENDENT_REVIEW`, 10:53:42 Pacific |
| Qualified individual-member indices | 170,047 / 173,599 |
| Missing auxiliary indices | 3,552: 80 for December 14 and 3,472 for December 25 |
| Original quarantine | Preserved; no new quarantine introduced |
| Last continuation | 91 attempts: 89 successful, two 503 responses for one URL |
| Lifetime attempts | 170,066, including the five external diagnostics once |
| Measured/charged application-read bodies | 898,421,827 bytes |
| Index bodies | 888,345,667 bytes |
| Pending reservations / uncertain application-read charges | Zero / zero |

The closed ledger has **182,632,534 bytes**, SHA-256
`eef87c187279dfb6883c3b63d64d45ba154f659e0e7d3cb9ef820bf85dbf283c`.
Unread error entities and unmeasured network framing are not reclassified as
measured bytes. All old failed attempts and immutable prefixes remain present.

## Reason for the amendment

Independent reviewers reproduced the 960-parent first-origin, 6,568-parent
shared-history and 11,424-parent future mean/control sets. Their history/future
intersection is 400, and union is 17,592. The only unresolved exact URL is
outside every required set. The first 960 parents have no URL in common with
the auxiliary campaign. All 196 overlapping control index requests from the
full shared-history bridge have a settled successful response.

Global individual-member completion is therefore a legacy procedural gate for
this metadata experiment, rather than a data dependency. The original weather
completion plan explicitly anticipated retiring unnecessary individual-member
work at a settled checkpoint. The new certificate and metadata adapter implement
that provision without calling the auxiliary inventory complete or altering
scientific acceptance requirements. No third attempt is made.

## Verification, launch and results

The new retirement utility independently verified that metadata r01 contained
only its plan and authority, with no process, output or request ledger.
It published the immutable 3,538-byte retirement receipt under
`monitor/required_scope_r01/prior_metadata_zero_request_retirement.json`, SHA-256
`447ff25f98d2f39456e8d4b002fb96e2ea4745a41b641c23b98455611859af07`.
Its source SHA-256 is
`1adadb362ccc136336362a151813df8262156d7eaf0c3df1caaac5b99ee3aa42`.
Creation requires every shared metadata ledger to be absent. Revalidation
retains that historical fact and permits later activity only under the two
source-bound r02 output namespaces, with shared spending still checked.

Independent source review and the three new suites passed **118 tests**:
28 scope, 41 retirement and 49 metadata checks. The root coordinator reproduced
all 118 using the actual qualified interpreter in 10.58 seconds. These tests
use isolated local fixtures and make no scientific service requests.

The 512 MiB smoke initially exposed an unnecessary native-decoder library
reload. The corrected handoff verifies the unchanged qualified 51-origin
attestation, all field-record/native-payload identities, field union and ledgers.
It inherits the earlier numerical replay and does not claim a new decode.
Every cached validation checks the full native/record identity stamps,
stopped original process identities and current retirement state.

The metadata source is
[`continue_required_gefs_metadata.py`](../../scripts/continue_required_gefs_metadata.py),
46,584 bytes, SHA-256
`0449dbe88677c578a489b541812427cafd159b89af45022c52b9c50c26efa813`.
The scope source is
[`qualify_gefs_required_scope.py`](../../scripts/qualify_gefs_required_scope.py),
23,014 bytes, SHA-256
`7d389e03e87f5d71ddd439810213244d16c6c9663829cf2eb46f95a89f056394`.
The earlier r01 source and controls remain unchanged.

The final scope source is **23,014 bytes**; its focused suite now contains
**29 passing checks** after adding the ancestry-prefix regression. The combined
ten-suite run passed 366 tests in 45.24 seconds before that last narrow fix;
the revised scope suite passed all 29 checks afterward. Thus all **367** focused
checks have passed on the final corresponding sources. An ordinary full-file
identity still rejects an append. Only the declared historical
`generation.phase_baseline.ledger_prefix` (2,517,445 bytes) uses prefix semantics,
and its exact full closed descendant (37,250,696 bytes) is verified separately.

The final actual qualified-interpreter smoke passed under a 512 MiB address-space
limit in **50.44 seconds**, with **127,236 KiB peak resident memory**. It checked
80,944 native, index, record and dependency readback paths and the published
retirement receipt. This is real file/algorithm verification, with no service
requests or repeated native decode.

For precise interpretation of the plan's startup acknowledgement, each child
has immediate live kernel PID/start-tick/full-command verification and a durable
source/authority-bound launch record. Its later qualification report or service
output supplies its own result. The coordinator additionally writes its own
`started.json`; there is no separate early self-written acknowledgement file
for each child.

Actual certificate, authority, launch and resulting receipt identities are
recorded below once independently verified. Preparing an authority does not
establish that a child launched or a service sample passed.

## Actual handoff and finite background launch

The root coordinator independently prepared and force-replayed the certificate
before materializing the metadata authority. Its retained controls are all
under `gefs_service_retry_20261211_r01/monitor/`:

| Evidence | Bytes | SHA-256 |
|---|---:|---|
| `required_scope_r01/certificate.json` | 20,260 | `5f712b701b207316c202aaf827330c6f9189475bcc9415f9eaed4207e4e34dee` |
| `required_metadata_r02/plan.json` | 7,114 | `84108f0437e8d09f4605aa487480a726115d17f29cfeeb3504c438a4fd787d6d` |
| `required_metadata_r02/authority.json` | 1,318 | `9708d340a993b5b1910c33d62514522500a38fedfad566b2c3d116a446016a91` |
| `required_metadata_r02/coordinator.launch.json` | 1,941 | `851fb101a95a9568e2b69066091d0bbfbdb818b178e952648779c233c8c48267` |
| `required_metadata_r02/coordinator.acknowledged.json` | 988 | `7b81cecc5c0d56a01264a3a5cb0f289c927335c208145bc2d772137757e433c0` |

The deployed source commit is
`7f8e2f8e5f703e1d46c272cc7b7ffa7d35dbaa00`. The coordinator launched at
**11:17:29 Pacific**, PID **1897377**, start ticks **1935071732**.
Its self-written startup record reports **11:18:21** and matches its live
kernel identity, complete command, source and authority. The independent
reviewer checked those bindings again. Parent address space is 2 GiB; children
use the stricter actual 512 MiB limit. File size is bounded at 64 MiB, with
smaller metadata-specific limits still enforced by the guards.

The exact registered pipeline command is:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B \
/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/required_weather_20261211/scripts/continue_required_gefs_metadata.py \
--authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/required_metadata_r02/authority.json
```

This is the existing single-use live command, not an instruction to start a
duplicate. Its prelaunch intent, launch identity, startup and acknowledgement
are already durable. New stage materialization uses the source's pure
`prepare(root_plan, frozen_resource_source, scope_source, certificate_ref)` and
`make_authority(plan_path)` APIs, then guarded immutable saves through the
frozen resource helper. Only that exact saved authority can run the stage.

At the **11:20 Pacific** health check, the first qualification child was alive:
PID **1898272**, start ticks **1935081534**, launched at **11:19:07**. Kernel
limits confirmed soft and hard address space of **536,870,912 bytes**. Both
reviewers verified the full qualified-interpreter/source/authority/phase command.
No final HOLD was present. The pilot qualification report was still pending;
there had been no real metadata service request from this new packet.

| Component | Current disposition at that check | Remaining |
|---|---|---|
| Future GEFS numerical candidates | 51 / 51; unchanged qualified evidence | Scientific source acceptance remains separate |
| Auxiliary individual-member inventory | Settled incomplete; 170,047 qualified | 3,552 deliberately left outside this preparation's critical path |
| Required-scope handoff and unused r01 retirement | Passed and saved | None for this handoff |
| Real-guard local qualification | First of two children running | Two child results, then aggregate assessment |
| Real metadata sample | Not started; conditional | Pilot one parent, then next eight |
| Accepted common release / replacement fits | Not promoted / zero fits started | Historical/source decisions and later fit approval |

Based on the measured guard work, a clean pipeline is provisionally expected
around **11:55 a.m.–12:15 p.m. Pacific**. This is conditional on qualification,
service latency and all checks passing, not an ETA for the full input release.
Each child has a finite outer bound, the controller checks results before
proceeding, and its review remains **4 p.m. Pacific**. No automatic restart or
native historical acquisition follows a successful sample.

Read subsequent results from `required_metadata_r02/qualification.pilot.json`,
`qualification.inventory.json`, aggregate `qualification.json`, the exact
phase launch records, and terminal `receipt.json`. A failure closeout may wrap
its detailed HOLD under the preallocated cleanup receipt's `detail` field.
The two actual service outputs are
`rolling_gefs_metadata/run=required_weather_pilot_r02/` and
`rolling_gefs_metadata/run=required_weather_inventory_r02/`.
Use their immutable receipts and request ledgers for actual spending and parent
counts; a live PID or an earlier progress record is not completion evidence.

## Subsequent r02 HOLD and confirmed diagnosis

The later terminal receipt supersedes the 11:20 health snapshot above. The first
qualification child exited, and the coordinator published a wrapped
`HOLD_INDEPENDENT_REVIEW` at **11:20:11 Pacific**. Both recorded PIDs are gone.
There is no metadata owner lock, production output or request ledger: **zero
actual metadata requests occurred**. The provisional clean-run ETA above is
withdrawn for this stopped packet.

A read-only instrumented reproduction under the same 512 MiB limit found
`OSError: [Errno 12] Cannot allocate memory` in the first full inherited resource
scan, while `os.scandir` traversed the retained future-mean cache. Validation
took 53.22 seconds, terminal verification 55.38 seconds, setup 56.07 seconds;
the first guard began at 56.09 seconds and failed by 65.77 seconds. Virtual
peak reached 524,264 KiB. The source-only smoke had not exercised that combined
guard memory demand. Neither reproduction nor the stopped packet made a real
metadata request.

The existing cached path/stamp lists each occupy about 27 MiB on equivalent
80,944-path measurements; comparison can hold two concurrently. The
[prospective memory-recovery plan](required_weather_memory_recovery_plan_20261211.md)
replaces those comparison lists with a streamed digest, preserving every file
stat, integrity check, memory limit and resource guard. It also retains bounded
child stderr so a future failure's cause cannot be discarded. New source and
control names preserve all frozen r02 evidence; its unspent production storage
names and shared HTTP allowances remain unchanged.

## Recovery composition before r03 admission

The new compressed dependency validator and initial recovery adapter passed
**83 tests** in 12.26 seconds under the qualified interpreter. A subsequent
diagnostic-publication fallback test brings the adapter to 62 focused checks;
the validator has 22. Frozen r02 sources remain unchanged.

The first combined recovery smoke reduced preparation virtual memory from
425,704 to **348,424 KiB**. The first actual inherited resource scan peaked at
**472,860 KiB**, within the unchanged 524,288 KiB limit. It then exposed a
different semantic refusal: `Original future writer must be closed and settled`.
This is a genuine failed combined smoke, not a successful qualification.

Independent diagnosis traced that refusal to self-ownership: the metadata
worker holds the exact family and worker locks that the old resource auditor
tries to reopen to exclude an original forecast writer. The proposed correction
uses an exact retained-FD/kernel-lock witness through a new auditor proxy;
the original stopped-writer, source, ledger, growth, accounting and actual
resource functions remain required. Continuous ownership is retained. The
new bridge is separately source-bound, with no changes to frozen module globals.
Another full composed smoke is required before r03 materialization or launch.

### Exact ownership and bounded ancestry representation

The new owner bridge passed **34 checks**, including its exact pinned physical
resource dependency. The final adapter passed **84 checks** and the compressed
validator **22**; the combined final-source run passed all **140 tests** in
12.63 seconds, with an independent repeat passing in 13.39 seconds. The
independent review also compared the original and restricted Budget directly:
both permit the same two exact requests, refuse the third identically, and
preserve the same prior object, counters and guards.

Reproduce the final focused suite from the retained worktree or repository root:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B -m pytest -q \
tests/python/test_validate_required_gefs_scope.py \
tests/python/test_gefs_metadata_owned_resources.py \
tests/python/test_continue_required_gefs_metadata_recovery.py
```

A subsequent combined diagnostic passed both the original lock-free resource
guard and its exact-FD owned equivalent. It then exposed another allocation
failure after the complete **210,974-key** ancestry Counter remained live
during repeated scans. This failed smoke made no HTTP request. The correction
preserves the complete original replay and prior-cost merge, then retains only
the exact registered phase request counts before guarded work. Unknown queries
are refused before the unchanged Budget guard, event or wire operation. The
qualification releases its Counter only after recording actual eligibility.
All lifetime cost fields, exact-query limits and global accounting remain
unchanged. The full combined smoke must pass after this final correction;
unit tests alone do not authorize the service sample.

The final **combined 512 MiB smoke passed** in **296.85 seconds**. It executed
the original lock-free guard, the exact owned guard, the full actual ancestry
replay and all seven repeated local-fixture guards. Peak virtual memory was
**490,932 KiB** and peak resident memory **183,172 KiB**. Projection retained the
pilot's two exact request keys, both with zero historical attempts; the actual
prior metadata attempt, body and header costs were zero. The private fixture
settled one parent and two local requests (HEAD and index GET), with no unsettled
request. All original guards and spending checks executed.

The diagnostic process exited successfully and independently reprobed the three
family/worker/campaign locks and the packet lock as free. The metadata owner
file, production output roots and new r03 controls remained absent. This is
**prelaunch local verification**, with zero real HTTP or scientific outputs;
both actual source-bound qualification children remain mandatory after launch.

The final recovery source is 59,648 bytes, SHA-256
`4c4d18b8029c21c82d4ce32b0e4c7e723e8c881f4b3971080652a454e06c8740`;
the owned resource bridge is 14,716 bytes, SHA-256
`26c39c5e5c947d77bb453af436666a5bcc056f12d418a4fcf0de037f0b7e6fea`;
the streaming validator is 7,038 bytes, SHA-256
`da671a7d3140216b5a59ce139f6be1cadaa647ce1e9b75bcaa9c967a372b9598`.
Their root plan is 12,029 bytes, SHA-256
`2463b15c4dcfd53dcb3306e333adf98c0be8af85294ce9dd2e5a81f128b2852f`.
All frozen predecessor sources remain unchanged. A fresh rehash verified all
**50 protected objects / 394,047,041 bytes** and the clean article revision.

## Actual r03 admission and finite coordinator

The deployed source commit is
`0c7c9368d52280b752b14788eff175102da3c5e6`. The source-bound r03 controls were
saved through the unchanged guarded allocation, with no previous authority
rewritten. The independently observed prelaunch smoke is retained as local
preflight evidence, explicitly distinct from either runtime qualification.

| Evidence under `monitor/required_metadata_r03/` | Bytes | SHA-256 |
|---|---:|---|
| `plan.json` | 11,704 | `820e641550e99e4fc9b1168228bd92ae6a238392a267830ae42aaf7e440db281` |
| `authority.json` | 1,328 | `a79f53f078e34adefbf5917b6d1402c9d285c054bf5db3ddacc2ca5f177c5560` |
| `combined512.prelaunch.json` | 3,667 | `242a7d21c8efceb0dea31aaecec9cd53e9eb6a5b97c7415948b1c94bb0838a75` |
| `coordinator.intent.json` | 2,098 | `46399c0c8df6b3a42c7483eb5093fed2ba9669afa7a9a4db906c62979d7a8bd9` |
| `coordinator.launch.json` | 2,146 | `5bb24d59ff0cc82730c3c2ae52f09a84cc2fbdc16fdc11d2bb2c57edce99ab56` |
| `started.json` | 1,503 | `eef36ee07f2cf60ddfdb54f5bba9342448dec74f7b70dd1d31571c88bb2a8ce6` |
| `coordinator.acknowledged.json` | 1,544 | `1071d20349b0f45c4d3d6667ca4145b541490c193b755b00f3f48843640f8d92` |

The coordinator launched at **12:01:09 Pacific**, PID **1943359**, start ticks
**1935333778**. At 12:02:07 the independent read-only live review verified
14 source/plan/authority/certificate/retirement/resource bindings, the exact
kernel command, and soft/hard limits of **2 GiB address space / 64 MiB file
size**. No production output or metadata request ledger existed. Startup
acknowledgement and both actual 512 MiB qualification reports remained pending
at that snapshot; no service success is inferred from a live PID.

The single-use command is:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B \
/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/required_weather_20261211/scripts/continue_required_gefs_metadata_recovery.py \
--authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/required_metadata_r03/authority.json
```

This is the registered existing launch, **not a restart instruction**. The
coordinator must validate its own startup, run both local qualification children,
assess the actual one-parent pilot, then assess the next eight parents. Each
phase has a finite child boundary, exact ownership and bounded stderr; any
failure produces a preserved HOLD. The common sample remains at most **nine
parents / 18 new attempts**, and review/expiry remain **4/6 p.m. Pacific**.
No full-history source acquisition, common-release promotion, model fit or
article change follows automatically.

### Verified startup and first actual qualification

The self-written startup record reports **12:02:04 Pacific**. Its process
PID/start ticks/full command/source/authority agree with the durable launch;
the independent startup verification completed at **12:02:19** and its guarded
acknowledgement is saved. The initial root launcher exited successfully, leaving
the finite coordinator in its separate session.

At **12:03:12 Pacific**, the first actual qualification child was running:
PID **1945095**, start ticks **1935344031**, launched **12:02:52**. Its durable
launch is 1,213 bytes, SHA-256
`4d541a293661ea0ce5383adf2d745c58a7de76be87e1edb8a4f5dedbee1bae1b`.
The full command identifies `--qualification-phase pilot`, the qualified
interpreter, final r03 source and exact r03 authority. The real pilot
qualification report and terminal receipt were still pending at this snapshot.
No service sample is claimed complete.

The independent live child review at **12:03:43** verified the exact
qualification-only PID/start/command/source/authority, kernel soft/hard address
space of **536,870,912 bytes**, and the inherited 64 MiB file limit. At 12:04:23
its peak virtual memory was **494,228 KiB**, within the unchanged 524,288 KiB
cap; no qualification report or HOLD was yet present. All later stages remain
owned by the existing coordinator.

### First runtime qualification passed; second running

The actual pilot qualification **passed**, observed at **12:07:41 Pacific**;
the child exited. Its report, `qualification.pilot.json`, is **23,604 bytes**,
SHA-256 `35f4070b6cb1471e1a5783eb9e6d16a1b0294aa8c37ce786289eb91f09e36d67`.
The exact source/authority/plan and 512 MiB limit match. It records the full
210,974-key ancestry replay, eligibility for both exact requests, seven actual
guard callbacks, one private fixture parent, two simulated requests and zero
unsettled requests. Actual network requests and scientific outputs are **zero**.
Owned setup plus fixture took **214.21 seconds**, including **144.48 seconds**
of fixture work; cold authority validation and the final guarded report save
add wall time outside that trace. The highest independently observed kernel
virtual peak was 494,484 KiB; this is a live observation, not a retained final
peak measurement.

The frozen generic fixture retains its original
`fixture_timing_is_real_guard_timing=false` default. The new qualification's
explicit `production_guard_executed`, `real_resource_guard_callback_executed`
and `qualification_timing_basis` fields identify the actual source-bound
resource callbacks and their measured timing. Its responses remain synthetic;
no real service-latency or scientific-value validation is inferred.

The second, eight-parent local qualification launched at **12:07:51 Pacific**:
PID **1949572**, start ticks **1935373946**, using
`--qualification-phase inventory`. It must pass before either actual service
phase. The coordinator remains the sole stage owner; no duplicate or restart
was launched by the reviewers.

| Component at this checkpoint | Complete | Remaining / disposition |
|---|---:|---|
| Final recovery focused tests | 140 / 140 | Independent repeated run also passed |
| Combined read-only 512 MiB preflight | 1 / 1 | Passed; distinct from runtime qualifications |
| Actual offline qualification phases | 1 / 2 | Eight-parent phase running |
| Actual metadata service parents | 0 / 9 | Conditional one-parent pilot, then next eight |
| Metadata parents outside this sample | 0 / 951 | Need measured cost and a separate prospective admission |
| Native historical acquisition / accepted common release / fits | 0 new | Not enabled by this packet |

Using the measured approximately 21-second guarded callbacks, a clean sample
pipeline is provisionally expected around **1:00–1:30 p.m. Pacific today**.
This includes qualifications and the bounded nine-parent sample only; network
latency, failed checks or changed resources can extend it or cause a HOLD.
It is not an ETA for the full history or accepted common release. The retained
4 p.m. review/6 p.m. expiry and all phase boundaries still apply.

The sample also measures computational overhead, not just response bytes.
Price and schedule the other 951 parents from the actual eight-parent trace
and service results before extending the work. Do not extrapolate from raw
download bandwidth while ignoring the full resource guards, and do not start
the larger job under this nine-parent authority.

## Superseding role-format recovery

Both r03 runtime qualifications subsequently passed. The real pilot then
stopped on an older index-role spelling after its two successful HEAD/index
requests. The pipeline's terminal HOLD is dated December 11 at **12:23:12
Pacific**; no next-eight production launch occurred, and the earlier ETA is
withdrawn. The original source, records and spending remain unchanged.
Continue from the [role-format recovery execution record](gefs_role_compatibility_recovery_execution_20261211.md)
and its [prospective plan](gefs_role_compatibility_recovery_plan_20261211.md).

The existing article remains at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`; no article or reference fit
is changed. The main checkout's existing `.gitignore` modification and
`docs/environmetrics_rejection_audit_20261107/` directory are user-owned and
are excluded from these commits.
