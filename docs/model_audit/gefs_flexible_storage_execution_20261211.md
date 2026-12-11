# GEFS flexible storage: execution record

This stage implements the [prospective storage policy](gefs_flexible_storage_plan_20261211.md)
under the user's explicit authorization to make the cap more flexible.
It supersedes the free-space criterion from PR #49; the preceding
[recovery execution](gefs_503_recovery_execution_20261210.md) remains historical
evidence. No original source or authority is rewritten.

## Audit and retirement

At 00:28 Pacific, approximately 74.09 GiB was available. The old static floor
was 74.3125 GiB before smaller ancillary obligations. The missing index bodies
were expected to total approximately 38 MB. The mismatch arose from full-cap
reservations that did not credit already occupied space.

A read-only scan found the older 40 GiB campaign retained 1,362,264,091 logical
bytes and 2,443,685,888 allocated bytes including directories. The new credit is
bounded by both logical and physical file occupancy, so this allocation pattern
cannot over-credit roughly another gigabyte of filesystem block rounding.

Root stopped the prior private waiting supervisor at 00:29:39 Pacific after
verifying its exact identity, no active children, no admission marker and no
acquisition runtime. Its immutable retirement receipt records zero scientific
requests. The stopped ledger prefix remains 178,672,028 bytes with SHA-256
`97aa9e3845013863c1ee3ab792e8c4a809fab85672624ecf4a23661f0b5a36eb`;
campaign and accounting ownership locks were independently verified free.

## Deployment gates

The new helper, supervisor and monitor require focused tests and independent
review before actual resource admission. The qualified collector remains
unchanged. Actual preflight measurements, test results, source identities and
launch evidence are recorded below once verified. No implementation fixture
or storage projection is a scientific collection result.

An initial read-only prospective admission, before deployment, passed with approximately
**70.498 GiB required, 73.993 GiB available and 3.495 GiB headroom**.
The calculation retained every unused allowance and all non-free constraints.
That initial full check took approximately 35 seconds. It established storage
readiness for the index continuation; metadata timing remained unqualified for
the pilot's 120-second limit.
Metadata execution is therefore held before acquisition, pending a faster
separately verified timing qualification. The index continuation does not depend on that pilot.

Review identified that the large campaign is actively written after launch,
including atomic cache-file renames. The final deployed policy therefore
retains its entire 40 GiB reservation and grants it no consumed-capacity credit.
It credits occupied candidate capacity only, which is sufficient to admit the
small index recovery. This conservative change avoids scanning a changing
archive and preserves the original collector's independent 40 GiB quota.
The earlier 3.495 GiB headroom is an initial assessment, not the final deployed
measurement. Final actual admission below supersedes that estimate.
Removing the large campaign scan also changes guard timing; the earlier
35-second measurement must not be attributed to the final deployed source.

## Final verification and deployment

The final combined affected suite passed **190 tests in 21.48 seconds**:
65 resource tests, 29 unchanged collector tests, and 96 monitor/supervisor tests.
Independent review approved the final source, including the conservative
no-campaign-credit branch, source/authority revalidation after lock waits,
transaction-only evidence reuse, fresh free-space and packet checks, explicit
metadata timing HOLD and stopped predecessor proof.

```sh
python3 -B -m pytest -q \
  tests/python/test_gefs_503_recovery_resources.py \
  tests/python/test_resume_gefs_503_indices.py \
  tests/python/test_monitor_gefs_503_continuation.py \
  tests/python/test_supervise_gefs_503_recovery.py
```

The final read-only preflight passed in **19.36 seconds**, with
77,058,965,742 bytes required, 79,437,778,944 bytes available and
**2,378,813,202 bytes (2.22 GiB) headroom**. Its report explicitly records
`campaign_occupancy_measured:false`, `campaign_credit_bytes:0` and
`full_campaign_reservation_preserved:true`.

| Bound source | SHA-256 |
|---|---|
| Resource helper | `651f2659b0c9876d81cc101c2eb524a3d20c9f1869aa34ed3db131f3d3930c0b` |
| Supervisor | `4457875482a3884e55479022489de6d305802e90a841fd4f36d183252b89f3e7` |
| Monitor | `2372e826d12f53bd1bd298797523a1df34e2971c32be73f2391f32c394e590c5` |
| Unchanged collector | `020c8eb9968513d794faa2409ac34ae78bf0337ee28c68ba25c820e7731615f5` |

Root launched the detached replacement supervisor at **00:49:17 Pacific on
December 11**: PID `1621383`, kernel start ticks `1931302535`.
Its private root is `/tmp/project1_gefs_flexible_space_20261211_r01/`;
the intent SHA-256 is
`5ae932c0a38ca99cea41777ac2180c7ed94881176b38d90ac6f30918caca5541`.
It uses the previous retained worktree's unchanged collector, the new helper and
monitor, and the new prospective plan. The original waiting intent remains
retired. Source-bound worktrees must remain present while these jobs run.

All 50 protected objects were rehashed successfully before launch, and the
article remained clean at `b4a0b1f073dfb8658160ca4d98b8d29644b5c701`.
User-owned working changes are preserved. No model fitting or reference-result
replacement is part of this stage.

The private `status.json`, `launch.root.json` and `supervisor.stderr.log` expose
startup and bootstrap outcome. After admission, actual retry, qualification and
collection receipts live under
`project1_ucsc_phd_runtime/gefs_503_index_recovery_20261210_r01/control/`.
The finite monitor records independent inventory reconciliation and the
metadata timing HOLD under that runtime's `monitor/` directory. Startup success
does not establish inventory completion or metadata qualification.

## Real retry verification

The exact retry produced `retry.receipt.json` with `STAGE_COMPLETED`, one new
network attempt, no error and zero uncertain application-read body bytes.
The successful index added **5,232 bytes**. Lifetime totals became 166,384
attempts, 879,212,494 application-read body bytes and 869,136,334 index bytes;
the five diagnostic attempts remain included once. The immutable failed
attempt remains in the preserved ledger prefix. This result qualifies the
single retry, not the remaining inventory or metadata sample.
