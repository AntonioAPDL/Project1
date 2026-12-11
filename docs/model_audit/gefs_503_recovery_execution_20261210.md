# GEFS service-failure recovery: execution record

This preparation stage follows the [final staged plan](gefs_503_recovery_plan_20261210.md).
The working baseline is main `3b546042158a780b201f807f4b18fd08900868cf`
(PR #48). All new code lives in the isolated
`gefs_503_recovery_20261210` worktree; previously bound sources are unchanged.
The retained worktree must remain present while any authority names its files.

## Audit and current scientific status

| Item | Verified finding | Consequence |
|---|---|---|
| Original index collector | Stopped on one HTTP 503 at December 10, 22:57:59 Pacific. The exact URL has one prior lifetime attempt. | One explicitly authorized second attempt is available; the original failure is preserved. |
| Index inventory | 166,369 of 173,600 tasks visited: 166,368 qualified and the same one quarantine. | 7,231 indices remain absent; 46 origins have complete plans. |
| Old waiter and observer | Both closed on HOLD; neither acquired new metadata. | Fresh continuation proof and an explicit metadata adapter are required. |
| Original numerical GEFS acceptance | The earlier corrected `r02` numerical acceptance remains a separate required parent. | Index completion cannot replace numerical or historical-source qualification. |
| Models and article | No model fits, reference forecasts, manuscript assets or source-adoption decisions changed. | Preparation is distinct from replacement fitting or publication refresh. |

The remaining expected successful index bodies total 37,765,207 bytes. This is
an inventory estimate, not a new budget. The original two-attempt ceiling,
cumulative source/body limits, one-worker rule and exact source generation still
apply. The five diagnostic attempts and 10,076,160 bytes are counted once.
Old counters measure application-read bodies, not all raw network transmission.

## Implementation and verification

The new collector supports the exact retry, a maximum 63-request qualification
window, cache-preserving continuation and independently checked terminal handoff.
It refuses to repeat previously successful requests, even if their valid cache
has disappeared. A second failure produces HOLD rather than another retry or a
new quarantine. See the [collector component record](gefs_503_index_continuation_20261210.md).

The finite monitor checks the old failure lineage, actual continuation ledger,
diagnostic accounting, original numerical acceptance and exact inventory scope
before a new one-parent metadata pilot. Only a verified pilot permits eight
additional parents. The combined allowance remains nine parents / eighteen
requests, with no native GRIB-field acquisition. See the
[monitor component record](gefs_503_continuation_monitor_20261210.md).

The resource helper preserves all previous reservations and requires admission for one new
32 MiB sibling allocation, split 4 MiB control, 24 MiB index plans and 4 MiB
monitor control. It charges physical allocation as well as logical size and
does not release physical reservations merely because a file is sparse.

Independent review approved the resource helper, collector and monitor. The
final combined affected suite passed **131 tests in 19.19 seconds**: 23 resource
tests, 29 collector tests, 43 monitor tests and 36 supervisor tests. These are offline tests, including
actual retained-schema readback and synthetic request/ledger checks; they are
not evidence that new scientific downloads have succeeded.

Reproduce the affected suite from this worktree:

```sh
python3 -B -m pytest -q \
  tests/python/test_gefs_503_recovery_resources.py \
  tests/python/test_resume_gefs_503_indices.py \
  tests/python/test_monitor_gefs_503_continuation.py \
  tests/python/test_supervise_gefs_503_recovery.py
```

The source hashes frozen before admission are:

| Component | SHA-256 |
|---|---|
| Resource helper | `25081e4c2bf70667af93a283b637d5b3d8bd311f94a11b344580ae58a48223a5` |
| Collector | `020c8eb9968513d794faa2409ac34ae78bf0337ee28c68ba25c820e7731615f5` |
| Monitor | `83f246894c2b23eed2c1c2a5406964a87753383eeb075ecbf5dc0472a20ab961` |
| Supervisor | `57e413e8eaa1c3a41b52b185836beeb351a8f4d8f115188fc4ec9f33f479f966` |
| Final root plan | `66e3a67576ee74556481989fcb6011b777a61f28cbb811fe51d1929be5b4ee32` |

## Actual admission hold and response

The first full admission failed before creating the new resource authority or
starting HTTP. An independent read-only audit at **00:00:56 Pacific on
December 11** found no resource-evidence errors and only
`HOLD_FREE_SPACE_RESERVE`: available space 79,587,237,888 bytes was below the
original 79,792,439,296-byte floor by 205,201,408 bytes. The full admission also
preserves all supplemental reservations. Other active project workers share the
filesystem; no such worker was interrupted and no output was removed.

The controlled response is a private finite supervisor on the separate system
temporary filesystem. While held, it creates no acquisition authority, writes
no acquisition output on `/data` and makes no scientific request. It polls the
unchanged guard every 300 seconds. It may admit the reviewed stages once only,
and only before **04:00 Pacific on December 11**, leaving time before the
unchanged **08:00 Pacific review** and **noon expiry**. It cannot relax reserves,
substitute another filesystem's free space, renew budgets or restart a failed
stage. Subsequent scientific, source, accounting or deadline failures end on
HOLD.

The collector's conditional duration is approximately three hours after a
successful qualified resume. There is no fixed completion ETA while the
filesystem remains held; external-provider evidence also has no reliable ETA.

## Background supervisor deployment

After all four components passed independent review and the final combined
suite, root launched the detached supervisor at **00:15:19 Pacific on
December 11**. PID `1584395`, kernel start ticks `1931098767`, was read back and
matched the launch record. Its private root is
`/tmp/project1_gefs_503_recovery_20261211_r01/`; `launch.root.json`, `intent.json`,
`started.json`, `status.json` and `events.jsonl` provide the live evidence.
The intent SHA-256 is
`0e5daec9ec571177e6865db1c44f43420e375ff0ba479eb63bbb190378a74b76`.
Its first completed assessment at **00:15:54 Pacific** returned
`WAIT_RESOURCE_CAPACITY`. Readback verified the exact process was sleeping,
stderr was empty, new authorities and HTTP requests were zero, and no new
acquisition runtime existed. It will poll again after 300 seconds.

The supervisor is limited to 1 GiB address space, 1 MiB private retention and
256 KiB per private file. Its bounded preparation children have 2 GiB address
space and a 256 MiB file-size limit so they can append to the pre-existing
178,672,028-byte campaign ledger. All processes disable bytecode writes and use one
BLAS/OpenMP thread. The monitor applies its own narrower 512 MiB bound.
The supervisor verifies the exact retry and qualification receipts and starts
the finite monitor before the collecting owner; it then requires PID/start,
source and authority acknowledgements from both. Failed startup does not
authorize a restart. Every bootstrap child launch must precede 04:00 Pacific;
therefore a chain admitted too late may safely close on HOLD after retaining its
completed small-stage receipts.

For a read-only status check:

```sh
cat /tmp/project1_gefs_503_recovery_20261211_r01/status.json
cat /tmp/project1_gefs_503_recovery_20261211_r01/launch.root.json
```

Verify the PID's start ticks against the launch record before interpreting a
live PID. After admission, the authoritative collector and monitor receipts
are under `gefs_503_index_recovery_20261210_r01/control/` and `monitor/` in the
runtime tree. A private supervisor's `LAUNCHED_ONCE` status reports successful
startup, not completion of the inventory or metadata work. Do not rerun its
consumed intent or the older failed controller.

## Preservation and integration

Before execution, all **50 protected objects** (394,047,041 bytes) matched the
previous integration's SHA-256 identities. These include six user-owned files,
reference inputs/results, prior scientific receipts and retained origin plans.
The article checkout remains clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`.
The read-only verification is retained privately as
`/tmp/project1_gefs_503_preservation_20261211_r01.json`.

The original stopped ledger prefix remains 178,672,028 bytes, SHA-256
`97aa9e3845013863c1ee3ab792e8c4a809fab85672624ecf4a23661f0b5a36eb`.
Continuation appends to that ledger; it does not replace its failure history.
Git integration and the final readback are recorded after merge. They must
verify the bound source hashes and protected identities again; background
execution does not depend on moving the retained worktree to main.
