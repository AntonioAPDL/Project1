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

The existing article remains at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`; no article or reference fit
is changed. The main checkout's existing `.gitignore` modification and
`docs/environmetrics_rejection_audit_20261107/` directory are user-owned and
are excluded from these commits.
