# Hummingbird qualification and supervised continuation

Observation: **December 13, 2026, 00:28 PST**. Baseline
`26a3d473c453b5950be0acaedc34618b45c4040b` (the first acceleration packet,
PR #75). The [reviewed continuation plan](gefs_hummingbird_continuation_plan_20261213.md)
and [bound machine observation](gefs_hummingbird_continuation_execution_20261213.json)
record the decisions, exact sources, tests, evidence and process identities.
Later runtime receipts govern subsequent progress.

**Hummingbird's retained-data qualification passed, and the new dual-site
coordinator and independent watcher are running.** They wait for the existing
metadata recovery to finish and close before granting any native request.
There is no measured live-download speedup yet.

| Component | Actual result at observation | Remaining |
|---|---|---|
| SSH | Intended public key installed; all previous keys preserved; fresh direct authentication passed | No further private terminal step needed |
| Hummingbird software | Exact isolated venv passed in Slurm: CPython 3.9.25, requests 2.32.3, ecCodes Python/native 2.43.0 | Use this invocation for native jobs |
| Storage protocol | Job 1064225 wrote, synchronized and verified all 32 MiB and created 265 file inodes in the production parent; exact scratch removed | Repeat exact byte/inode proof before each native batch; administrative quota remains unknown |
| Actual extraction equivalence | Original 32 retained fields / two days passed with 1 and 4 workers in Slurm; both returned outputs independently replayed locally | First native pilot still tests live compute-node NOAA access and throughput |
| Final integration checks | **539 passed**, zero failures/errors, 85.79 seconds | No unresolved implementation-test failure |
| Original r01 numerical coordinator | Worker and watcher physically closed at 00:18 PST; zero native requests or remote jobs | All files preserved in a sealed handoff |
| New r02 coordinator | Launched **00:26:47 PST**; worker 2864557 and watcher 2864560 live; empty stderr; `WAITING_METADATA` | Final metadata acceptance, exact quote/admission, pilots and production |
| Metadata recovery | Original worker and watcher live; eight of eleven groups accepted; active group 2022-10; empty stderr | Three groups and final independent closeout |
| Numerical union | Previously verified 24,768 fields preserved | Acquire/replay 10,416 fields / 651 daily definitions, yielding 35,184 fields / 2,199 daily definitions |
| Scientific release, fits and article | Zero common bundles newly accepted; no fits or article edits | Separate source/history/release and later calibration requirements remain |

## Actual remote qualification

The user-established private SSH master allowed us to inspect the real account.
The intended public key was absent remotely. The already requested installation
backed up `authorized_keys`, added only that public key, preserved every existing
key and verified a new direct connection. No password or private-key content
was copied. The original user connection remains untouched. A separate private
connection has a 13-hour **idle** persistence period for the 12-hour campaign;
that is not a guaranteed connection lifetime or a cluster computation.

The original software job **1064221** correctly returned HOLD for missing
ecCodes. Offline installation in job **1064222** then succeeded, and its exact
venv software probe passed. The overall job remained FAILED/HOLD because its
next storage probe could not demonstrate allocated blocks from BeeGFS's
`st_blocks`. That was not a quota-denied result. The original reports, failed
scratch and separately accepted software phase remain preserved. Its first
monitor also refused an incorrect job-name literal; a new monitor reconciled
the same script-proven job without resubmission or cancellation.

The compatibility correction accepts either demonstrated POSIX allocation or
complete writes, fsync and exact full readback. Its actual acceptance in job
**1064225**, `gefs-fixture-q-r01`, used the latter method: 33,554,432 bytes
written and verified, 265 inodes, 1.66 seconds, successful scratch removal.
The literal allocated-block observation is retained rather than replaced by a
fabricated allocation. Quota-limit, future-reservation and campaign-capacity
claims remain false.

The same job then ran the unchanged original 41-member fixture package through
the qualified venv. It completed `0:0`; 139 output files were returned with a
closed exact inventory. Both local replays accepted all 32 fields and the two
original daily values exactly. These were retained-data reads: the simulated
request rows in the offline replay are not new archive requests. The actual
weather HTTP count was **zero**. The five qualified numerical source files
remain identical to the original local qualification.

See the [access and job record](gefs_hummingbird_access_20261212.md) for precise
software scope, wheel provenance, job limits, physical home and endpoint
decisions. Direct SFTP uses the verified current `hb.ucsc.edu` endpoint.

## Findings resolved before launch

The strict first handoff refused generated `sources/__pycache__` files. An
inspection import had produced these files while the original coordinator was
waiting. They were **preserved**, not deleted or silently ignored. The revised
bounded validator accepts only timestamp caches for the eight pinned source
files. It checks headers, original source identities, complete marshal
consumption and exact compilation structure, including nested filenames,
typed constants and line metadata, without executing cached code. All six
actual caches passed. Their hashes and directory/file inventory are included
in the sealed predecessor evidence. Diagnostic invocations use `-B` to avoid
generating additional frozen-source caches.

A real process regression exposed another important edge: cleanup commands
inherit the independent watcher's lower CPU hard limit. The command wrapper
previously tried to raise that hard limit to the coordinator's value. It now
clamps to inherited limits. The new regression executes the actual wrapper,
verifies successful command execution under the 1,260-second inherited ceiling,
checks its durable launch receipt and confirms physical child closure.

The final 539-test integration run includes those corrections, literal SFTP
membership and path checks, incomplete capacity-evidence rejection, source/job
binding, concurrency, timing, preservation, deadlines and owned cleanup. The
earlier successful 510-test run is retained separately. Two local orchestration
refusals also remain recorded: an SSH capture waited after its master forked,
and an early preflight read preceded completion of its preparation command.
The exact existing master was verified without launching a duplicate; preflight
was repeated only after preparation completed. Neither attempt issued weather
requests, changed a scientific result or resumed a spent authority.

## Preserved handoff and new resources

The original worker received SIGTERM only after its exact process identity,
reviewed waiting phase, absent post-wait checkpoints and empty numerical store
were checked. Its own watcher then closed cleanly without signals, children or
remote jobs. The new handoff helper was frozen outside both old namespaces.
The handoff preserves **3,831,186 logical bytes / 4,001,792 allocated bytes**, all
67 files and seven directories. Later reads revalidate that inventory; it is
not a grant to repeat any request.

The new authority freezes **11 source files**, the accepted local qualification,
the actual Hummingbird evidence and this zero-issuance handoff. Its independent
offline preflight passed with a **44-member** portable fixture package, distinct
filesystem devices and exact hashes. It also priced the entire permitted
2 GiB native body, all derived/padding costs, up to 89 initial component
packets, control growth and incoming reservation before launch. Remaining
headroom above that conservative proof was **512,712,704 bytes on `/home`** and
**686,657,536 bytes on `/data`**.

The prospective joint logical ceiling is 6 GiB, with 320 MiB incoming reserve.
The closed predecessor's logical bytes are counted once; physical free-space
observations already contain its allocation. The previous 4 GiB closed check,
5 GiB r01 authority, all spent allowances, 30 GiB volume floors, 40 GiB
uncredited `/data` obligation and scratch reservations are unchanged. The
768 MiB isolated software scope remains separately accounted. No fits or old
data were deleted.

Control/frozen sources and native output:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_dual_site_native_20261213_r02
/home/jaguir26/project1_ucsc_phd_gefs_native_20261213_r02
```

Remote production parent:

```text
/mnt/beegfs/home/jaguir26/gefs_dual_site_native_20261213_r02
```

Review, test, preflight, connection and handoff evidence:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_hummingbird_continuation_20261213_r01
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_hummingbird_qualification_20261212_r01
```

## Background sequence and remaining work

The r02 authority expires **12:25:42 PST on December 13**. The coordinator
stops granting work five minutes earlier; its independent watcher owns physical
closeout. The existing metadata authority retains its separate deadline and
supervision. Source changes, missing acceptance, inadequate fresh reserves,
uncertain spending or failed owned closure result in HOLD.

After metadata acceptance and physical closure, the coordinator reconstructs
the exact remaining domain and spent ancestry, derives the literal byte quote
and performs fresh resource admission. It runs ten disjoint pilot trials:
local and Hummingbird worker counts 1, 2, 4 and 8, followed by combined 4- and
8-worker trials. Pilot fields count toward the required data. Fully accepted
trial time includes queue, capacity, transfer and independent replay; mixed
component timing is excluded from single-site baselines. The smallest
near-best worker count is preferred. Production uses both sites only if the
measured completion benefit exceeds the stated threshold.

Every remote native batch receives a source/batch/job-bound capacity proof
before HTTP. Small capacity and return inventories are checked before body
transfer; every returned native message is independently replayed locally.
The final union must contain all 10,416 new fields exactly once and all 651 new
daily definitions. Existing physical units, UTC intervals and physical plus
`log(1+x)` values remain unchanged. Speed and finish-time estimates require the
live pilots; offline fixture time does not establish download throughput.

This is an actual supervised launch, not numerical collection completion or
acceptance of 51 complete scientific input bundles. NLDAS/gauge history,
source-edition/publication and hydrological correspondence requirements remain
in the [broader input plan](input_preparation_continuation_plan_20261212.md).
The machine observation verifies preserved user-file hashes and the clean,
unchanged Corrected-3 checkout at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`.
