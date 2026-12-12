# Owned historical worker: actual offline qualification

December 11, 2026, Pacific. Baseline main:
`119a6c148ab1e9cce346bebdd5b7bdf66adbf71b` (PR 65).
Branch: `audit/nldas-owned-worker-20261211`.
This implements the [audited plan](nldas_owned_worker_plan_20261211.md), reusing
the [unchanged Session](nldas_session_execution_20261211.md). Git history and
the associated pull request record integration.

| Item | Actual result |
|---|---|
| New focused tests | **73 passed**: 43 implementation, 27 independent process/custody cases, 3 artifact-tampering cases |
| Actual owned child processes | **4**, each closed and its direct child reaped |
| Positive Session case | **3 fictional months / 9 fake HTTP operations / 3 fake credential reads** |
| Independent positive replay | **6 public native responses / 170 variable-day partitions / 4,065 hourly values** |
| Blocked credential / closeout callbacks | Both hit the real parent wall limit and required KILL after TERM |
| Arbitrary private stdout/stderr | Discarded; only a fixed nonprivate failure category retained |
| Actual held-source check | **No child, credential read or worker artifact; qualification callback 1, resource callback 0** |
| Retained fixture content | **149,061 bytes**, including four 102-byte private fake input files |
| Scientific effects | No real network request, real credential, source adoption, fit, article edit or reference-result replacement |

## What changed and why

The new [owned-worker module](../../scripts/nldas_owned_worker.py) supplies one
source-bound subprocess around the existing Session. It does not replace the
campaign, derivation, transport or independent auditors. Interpreter, entry and
dependency identities, selected months, public output scope, OS limits and finite
clocks are explicit. The child rechecks its request and source identities before
entry. The parent checks source/resource eligibility before publication or spawn.
An accepted child exit is process completion only; `child_outcome_qualified`
remains false until a separate reader evaluates its artifacts.

The worker owns a new POSIX process group and records PID/start ticks. It leaves
the leader unreaped until group cleanup, preventing its PID from being reused
before signalling. TERM/KILL and cleanup share a fixed budget; failed cleanup
cannot renew that budget. Missing ownership evidence permits only verified
direct-child cleanup, with group cleanup explicitly unproven. DEVNULL diagnostics
avoid private raw exception output and descendants holding diagnostic pipes open.

Independent review found and closed two material failure paths. A partly failed
initial file publication must retain its **16 KiB supervisor / 8 KiB request**
reservation and unknown actual content, rather than report zero. Also, ordinary
SIGTERM could terminate the parent without executing cleanup. A scoped main-thread
handler now defers interruption across Popen/ownership capture, performs bounded
cleanup and closeout, suppresses repeated TERM during cleanup, and restores the
previous handler. An actual nested-parent test verifies repeated termination.

Real review and closeout deadlines are translated once and passed to the child;
slow setup cannot reset them. Session deadlines in the fictional composition
take the earlier of those bounds and the fixture's own limits. Parent callbacks
remain trusted, bounded local operations. The child's wall limit cannot by
itself preempt an arbitrary blocking callback executed in the parent. SIGKILL,
host failure and escaped process groups are outside the cleanup guarantee.
The child audit hook denies ordinary socket creation/connect/DNS and subprocess,
exec and shell routes; this is not a general sandbox for hostile native code.

The explicit credential loader validates and parses one owned mode-0600,
single-link, no-follow descriptor snapshot. It refuses parent symlink aliases,
replacement/mutation, wrong ownership/mode, oversized or ambiguous content and
authentication environment overrides. Parsing is limited to ordinary machine
entries and the fixed Earthdata host. Private failures use one generic category;
no default HOME path is consulted. The unchanged Session calls the loader only
after its admission checks. All actual qualification credentials are fictional.

## Actual execution and output analysis

The [offline driver](../../scripts/qualify_nldas_owned_worker_offline.py) completed
with **exit 0 in 17.751 seconds**, **255,752 stdout bytes and zero stderr bytes**.
Stdout was saved verbatim as the
[qualification report](nldas_owned_worker_qualification_20261211.json), SHA-256
`e60d8daf84f013ebb47025b3cb76b5202101deec325f8f54ddd171623fc14ad0`.
It embeds the exact small public fixture artifacts and source identities;
the fake credential input files are excluded.

| Scenario | Process outcome | Public files / content bytes | Surviving published intents |
|---|---|---:|---:|
| Normal three-month Session | Exit 0; no termination required | 37 / 71,746 | 9, independently settled |
| Blocked credential callback | Wall deadline; TERM then KILL; exit -9 | 3 / 5,773 | 0 observed; selected-scope total unknown |
| Blocked Session closeout callback | Wall deadline; TERM then KILL; exit -9 | 36 / 65,430 | 9, independently settled |
| Private noisy failure | Exit 1; fixed `CHILD_EXIT_REFUSED` | 2 / 5,704 | 0 observed; selected-scope total unknown |

The four scenarios retain **78 public files / 148,653 bytes**. Adding the four
private fictional inputs gives 149,061 bytes. Parent and Session publication
checks enforce a shared 3 MiB temporary ceiling using current retained content
and declared incoming byte bounds; the final total is independently checked as
well. Raw and bounded decompressed gzip content, plus the final report, are
screened for known fictional username/password/Basic/token canaries. The three
tampering tests include a private reflection inside gzip and over-limit expansion.

The normal case loads the fake file once per month and verifies actual Basic
authentication, parsed monthly token and two Bearer requests. Independent replay
confirms rainfall **12.0 mm/day** and soil water **0.2 m3/m3** in the fictional
responses. Both the normal and interrupted-closeout cases retain nine settled
attempts: **95,148 body / 585 header bytes each**, zero uncertainty. Thus the
interrupted child does not erase already spent fixture costs. No published intent
in the other cases means zero observed intents, not proof of a zero complete
scope cost; those totals remain null. The supervisor itself does not infer HTTP
costs from the child exit code.

The positive child reports actual kernel limits of **512 MiB address space,
30 CPU seconds and 256 KiB per file**. Its parent wall allowance is 45 seconds;
the blocked callbacks use 5 seconds, TERM 0.2 seconds and KILL 1 second. The noisy
case has a 2-second wall allowance. The ordinary subprocess tests also exercise
CPU/file/wall refusal, leader/descendant cleanup and a frozen injected clock.
An initial independent fixture's 128 MiB address-space setting was below this
Python installation's existing virtual mappings; the test was corrected to the
planned 512 MiB. This was a fixture correction, not a model or algorithm change.

The actual source canary reads only the bound 50,956-byte two-profile evidence
view. Both NLDAS edition/publication statuses remain UNKNOWN. It refuses the
worker before source-file hashing, resource callback, root creation, credentials
or spawn. This is acquisition eligibility for the two prefix products, not a
circular requirement for an already complete eleven-profile input bundle.
Positive fixture callbacks confer no source acceptance or live authority.

A separate reader verified all fifteen source identities and the interpreter,
reconstructed only the absent exact temporary fixture root, and checked all
78 public artifact identities plus twelve bounded decompressed gzip members.
It independently reproduced the normal physical replay and both nine-attempt
accounting totals, checked all four supervisor self/outer receipt identities,
and confirmed that all four recorded child PID/start/group witnesses were
absent. The reconstructed fixture root was removed. A second review checked
the producer's deadline, storage and readiness claims without duplicating that
artifact replay; neither review found a blocking issue.

## Verification and reproduction

The final 43 implementation plus 27 independent tests passed in **14.15 seconds**:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_nldas_owned_worker.py \
  tests/python/test_nldas_owned_worker_independent.py -q -p no:cacheprovider
```

The three artifact-tampering cases passed in **0.32 seconds**:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_qualify_nldas_owned_worker_offline.py -q -p no:cacheprovider
```

The previous 136 monthly and 44 Session cases were not rerun or included in 73.
The complete actual driver can be reproduced from the repository root:

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  PYTHONDONTWRITEBYTECODE=1 timeout --kill-after=5s 180s python3 -B - <<'PY'
import resource, runpy, sys
resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
resource.setrlimit(resource.RLIMIT_CPU, (120,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
sys.path.insert(0, 'scripts')
runpy.run_path('scripts/qualify_nldas_owned_worker_offline.py', run_name='__main__')
PY
```

The actual coordinator used the same limits and a 180-second outer timeout,
with bounded TERM/KILL on outer expiry and a minimal nonprivate environment.
New temporary paths, monotonic timestamps and process identities change report
bytes on reproduction. Compare numerical/accounting outcomes and the new bound
identities rather than expecting the old report hash. Native archives, real
credentials and all runtime files except the one named source view are refused.
Temporary fixture roots are removed after reporting.

| Frozen source | Bytes | SHA-256 |
|---|---:|---|
| `scripts/nldas_owned_worker.py` | 22,489 | `88f46a3e0c2a4442cc4ebe3621b4631d6d9f2610718ee81cdf7e3e8f2e26662f` |
| `scripts/qualify_nldas_owned_worker_offline.py` | 15,731 | `3675ab2f66d957b01e4a823040fc91b0b18ee47675e372d8862bf9c703126a4b` |

## Preservation and next scientific milestone

The independent baseline check confirmed thirteen old sources against the saved
receipt and baseline Git bytes, all six pre-existing user files against their
preservation record, and clean Corrected-3 at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. These are separate preservation
checks; the driver records current identities but does not itself make those
historical Git comparisons. No existing source, original result or article was
modified. The existing sparse worktree was reused.

The GEFS collector continues under its existing controller. At **23:31:49 PST**,
batch 3 had 251 requests; batches 1 and 2 were closed. Accepted parent count was
still 393/960 until the active batch's actual closure. This is a dated progress
observation, not acceptance of provisional data. No controller, limit, source,
inventory, grant or reservation was changed by this worker qualification.

This closes the **offline owned-worker and credential-interface** task.
`production_executor_ready`, live acquisition and scientific source acceptance
remain false. The next work is GEFS metadata closeout/residual native pricing,
scoped source evidence, independently verified reuse, fresh joint storage
admission and a finite source-bound live transport package. Then complete one
January 23, 2021 input bundle and nine no-fit mappings before expanding across
all 51 origins. Calibration and replacement model fitting remain later stages;
replacement full-data fits still require separate approval.
