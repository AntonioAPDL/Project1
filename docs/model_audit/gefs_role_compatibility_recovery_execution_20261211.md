# GEFS role compatibility: execution and evidence

This record implements the
[prospective recovery plan](gefs_role_compatibility_recovery_plan_20261211.md).
Actual results below supersede earlier provisional completion estimates in the
[required-weather execution record](required_weather_continuation_execution_20261211.md).

**Final status, December 11 at 1:20:43 p.m. Pacific: COMPLETE.** All nine
registered sample parents passed; eight new requests plus the two inherited
requests are settled. The actual offline 512 MiB qualification and independent
sample audit passed. All three new processes have exited. The 136 focused
tests passed on the unchanged final sources; fifty protected files and the
article remain unchanged. The first 960-parent packet still has 951 parents
to prepare under a separate, prospectively qualified continuation.

## Closed r03 outcome and observed diagnosis

At the December 11 **12:23:32 Pacific** read-only health check, both actual
512 MiB local qualifications and their aggregate were PASS. The first real
pilot and its coordinator had exited. The coordinator's terminal detail was
`HOLD_INDEPENDENT_REVIEW`, finished **12:23:12**, and the real pilot receipt
was HOLD for `Index ensemble role differs from exact parent`. No next-eight
production launch occurred. The earlier 1–1:30 p.m. ETA is withdrawn.

The eight-parent qualification recorded **23 actual guard callbacks**, eight
simulated local requests and **582.32 seconds** of owned setup plus fixture
work. It made no network request. The real pilot then made exactly two
successful, settled requests: parent HEAD and index GET, each HTTP 200. Its
ledger records **5,209 body bytes / 796 header bytes**, uncertain charges zero.
The parent is **12,931,906 bytes**; its native body was not downloaded.

The retained index is
`rolling_gefs_metadata/run=required_weather_pilot_r02/indexes/bfc23323505af94873320cec141af32d584893227a4a2c717ce1ffa5c1ff6803.idx`.
SOILW line 59 and APCP line 69 end in exact `:ens mean`; the frozen worker's
range validator demands `:ENS=ens mean`. The registered initialization, soil
depth, 54-hour soil forecast and 48–54-hour precipitation accumulation match.
The error therefore identifies a textual role-format incompatibility. It does
not establish scientific source adoption or authorize relaxed member checks.

All original failures, authorities and request counts remain preserved. The
new worktree is `project1_ucsc_phd_worktrees/gefs_role_recovery_20261211`, based
on main merge `b1abf9c8705f5359104c30ad3f86bcbcef15abcc`. No model or article
change is part of this correction.

## Admission observations before implementation

Independent read-only checks at **12:27:53 Pacific** found all four recorded r03
processes inactive and the inventory output absent. Charged monitor occupancy
was **315,392 / 4,194,304 bytes**; the complete service packet was
**466,944 / 33,554,432 bytes**. Shared metadata logical occupancy was
**2,132,495 / 25,165,824 bytes**. Free disk was **78,654,935,040 bytes**
(approximately 73.25 GiB). The existing reserve and caps remain mandatory
fresh checks, rather than these historical measurements being reused as an
admission decision.

The two settled pilot requests leave **16** of the shared maximum **18**.
No old allowance has reset. There was about 3.5 hours before the unchanged
4 p.m. review; actual launch must independently recheck the required runway.

## Retained-data dialect audit and focused corrections

The reproducible census covers **47 physical retained index payloads**, rather
than 47 independent forecast cases. Both roles span **September 24, 2020–
December 24, 2022**:

| Exact parent role | Physical files | Index lines | Observed exact terminal label |
|---|---:|---:|---|
| Provider mean, `geavg` | 28 | 2,380 | `ens mean` |
| Control, `gec00` | 19 | 1,615 | `ENS=low-res ctl` |

The new parser also preserves the already accepted exact `ENS=ens mean`
spelling. It rejects an unaudited plain control alias, extra or ambiguous
tokens, wrong task/date/role/lead, changed soil layer or accumulation interval,
and invalid scientific selections. All frozen selector and interval/range
checks execute on temporary normalized selected-row copies. Returned raw rows,
offsets and saved index bytes remain original. The actual failed pilot and all
16 cached early control indices are included in the tests. Eight control
indices with retained parent-size evidence reproduce the original result;
the other eight remain blocked by missing parent-size evidence.

The final role adapter is
[`gefs_index_role_compatibility.py`](../../scripts/gefs_index_role_compatibility.py),
**4,562 bytes**, SHA-256
`4e5d7c37976464680e58a8775d669b900598fcbfa867cdee7ed614dea24e8c71`.
Its **43 focused tests** passed in 0.56 seconds. The census is itself tested,
with individual retained source/role identities checked against the actual
frozen selector and worker.

The new owner bridge is
[`gefs_role_owned_resources.py`](../../scripts/gefs_role_owned_resources.py),
**14,620 bytes**, SHA-256
`89db92c6f18bfda6c37a1d8f554594b54738e3ee72e559f1ac7554b19f4c5268`.
Its **37 tests** passed. An exact-source parity test permits only its new
purpose text and binding to `continue_gefs_role_recovery.py` to differ from
the frozen bridge. Resource mathematics, physical-source pins, retained-FD
kernel checks and cap decisions are unchanged. The old entrypoint's source
identity is refused as the new worker's identity.

The root independently ran both suites together before the final census test:
79 passed in 0.78 seconds. The final additional parser census test passed in
the 43-test suite above. Thus all **80 checks** have passed on their final
corresponding sources; the complete final-source combined run follows the
coordinator's focused tests before launch. None of these checks creates a
service request, scientific output or runtime authority.

## Independent cache-only pilot reconstruction

An independent read-only replay verified the original 602,568-byte metadata
plan and the exact frozen worker/selector identities. The retained pilot index
is **5,209 bytes**, SHA-256
`9539f55aea3d71edb39054b8c7c7c929f7ce45057105ea581f75eeba88d220a4`.
Its computed MD5, `4d584649decf9cb1fa9524e50466c704`, equals the recorded GET
ETag. This is an observed additional consistency check for this response,
not an assumption that all S3 ETags are MD5 digests.

The recorded HEAD metadata identifies **12,931,906 bytes**, ETag
`edb98e7fa79c214e2a1f7a9bc10b4fb6`, and Last-Modified
`Thu, 24 Sep 2020 04:27:19 GMT`. The index response has the same Last-Modified.
These are current-or-retained object descriptors; no historical publication
or numerical source-eligibility claim follows from them alone.

The strict adapter reproduces these selections from the original raw text:

| Variable / exact operator | Inclusive byte range | Selected bytes |
|---|---|---:|
| SOILW, 0–0.1 m, 54-hour forecast | 9,783,954–9,880,111 | 96,158 |
| APCP, surface, 48–54-hour accumulation | 11,156,722–11,238,418 | 81,697 |
| Total | Two original GRIB records | **177,855** |

The original closed ledger is **5,266 bytes**, SHA-256
`3c54674f2bf4b3ec241b849a940c1c1a676ed51a717ac6811c182c480d6ec450`.
Its exact parent HEAD and corresponding index GET both returned 200 and
settled, with costs matching the old HOLD. The independent reconstruction
created no output and made no request. It establishes that the saved evidence
can be revalidated; it is not yet the new source-bound runtime qualification
or a published cache-derived pilot assessment.

## Exact remaining request need

Independent readback of the immutable task plan gives the following eight
selected parents; their membership is unchanged from the earlier authority:

| Issue date | Role / leads (hours) | Current preparation need |
|---|---|---|
| 2020-09-24 | Mean: 60, 66, 72 | Three HEADs and three index GETs |
| 2020-09-24 | Control: 54, 60, 66, 72 | Fully retained; no request |
| 2020-09-25 | Mean: 54 | One HEAD and one index GET |

Thus the new source-bound phase will be restricted to **eight missing exact
queries**, within the sixteen remaining shared attempts. The four retained
controls still undergo the full scientific metadata/range validation. The
pilot's two requests remain charged, so a clean sample would finish at ten
actual shared attempts. This narrows prospective permission and avoids
unnecessary requests; no old authority, limit or spent counter is rewritten.

## Final implementation, review and pre-admission checks

The new finite coordinator is
[`continue_gefs_role_recovery.py`](../../scripts/continue_gefs_role_recovery.py),
**56,335 bytes**, SHA-256
`ca8d1e031eb5dcc30f7bbdd6920c508adb6b3d186f1f70cdc3c52a81ce29ba51`.
Its frozen predecessor remains at its original worktree path and hash. The
prospective root plan is **12,063 bytes**, SHA-256
`2a53ce6074117d21f1523fc1e6dd9b7cb6f9382b2b5e0dfec349b667fc258e22`.
Those files and both adapters are held stable before admission.

The complete final three-suite run passed **136 tests** in **144.43 seconds**:
56 coordinator, 43 role-compatibility and 37 owner-bridge checks. An independent
repeat of the final coordinator/bridge suites passed **93 tests** in 118.51
seconds. Independent source reviews approved the frozen-library/cache lineage,
request-domain restriction, resource parity and lifecycle handling.

The tests include the original HTTP response parser and byte accounting with
eight local fixture queries, an independently audited eight-parent result,
mutations of receipt/parent permission flags and cumulative costs, switched
request IDs, selected/native-cache byte totals, and the refusal of cached
control queries before any guard or event. A subprocess test verifies that
the qualification's permanent audit hook refuses DNS, connect and connect_ex
before execution. Synthetic fixture values remain separate from scientific
evidence. No original worker or transport global is patched in production.

Reproduce the final suite from the worktree or repository root:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B -m pytest -q \
tests/python/test_continue_gefs_role_recovery.py \
tests/python/test_gefs_index_role_compatibility.py \
tests/python/test_gefs_role_owned_resources.py
```

The root's actual read-only `prepare` passed under **536,870,912 bytes** of
address space in **54.86 seconds**. It verified the closed preceding packet,
four inactive owners, original two-request ledger and cached range proof,
unchanged scope certificate and the eight-query grant. Peak virtual memory
was **436,516 KiB** and peak RSS **127,644 KiB**. The new control namespace and
production inventory remained absent: zero runtime output, network requests
or fits. This was **pure evidence preparation**, not the full resource-guard
qualification; the actual source-bound 512 MiB qualification remains the
mandatory gate before any new HTTP.

The order is intentionally cache derivation, then new qualification, then
actual inventory. The provisional derivative lets the unchanged frozen prior
reader replay the original two requests; it remains insufficient to authorize
HTTP until the new qualification and fresh cache audit pass. An exact-source
comparison found all twelve reviewed resource/FD/diagnostic primitives equal
to the frozen implementation. Only the new entrypoint identity and the narrow
role-format adapter extend the composed behavior.

A fresh preservation check rehashed **50 protected objects** and confirmed
the article clean at `b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. The main
checkout's existing `.gitignore` edit and audit directory remain excluded.

## Guarded admission and actual launch

The deployed source commit is
`c59d3939a053e5c9455efcc291e4e827510cee9e`. The new authority and controls
were saved through the original service helper's counted monitor allocation.
No old source, authority, failed receipt or request allowance was rewritten.

| Evidence under `monitor/required_metadata_role_r01/` | Bytes | SHA-256 |
|---|---:|---|
| `plan.json` | 24,529 | `3a47ac2cb5258765c5e96ca4182ed2e2dbf52b5dee9d2d4a257d7c27c5571aee` |
| `authority.json` | 1,350 | `2aa6b76d8a9f352ece3e6cfb2a611ac433be017c43aa1cd0642ffadeff269806` |
| `readonly.prepare.json` | 1,438 | `104ebe15f3ac654f82a70f364137891fdb17a2b542710eb74d1814867562222b` |
| `coordinator.launch.json` | 1,922 | `69effd56978db9b192e9854c07b98df7dc250fa1ce7bc9f91e37be0cf7a3ea5f` |
| `started.json` | 1,478 | `682ef812065f7c5742687ded7f5b974b50ff2f4d5a657c917f7a0dae80821b70` |
| `coordinator.acknowledged.json` | 1,544 | `034c20547cb54e7c4d403d15470f5cf40521d7a1fefaaf45938958681aa3ddb7` |

The coordinator launched **12:55:53 Pacific**, PID **1980855**, start ticks
**1935662139**. Its self-written startup reports **12:56:48** and matches the
exact live kernel command, source and authority; an independent guarded
acknowledgement is saved. Kernel soft/hard limits are **2 GiB address space /
64 MiB file size**. A bounded parent-stderr observer retains diagnostic output
until the finite coordinator exits; it does not acquire family locks or issue
requests. The coordinator alone owns subsequent phase launches.

The registered single-use command is:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B \
/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/gefs_role_recovery_20261211/scripts/continue_gefs_role_recovery.py \
--authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/monitor/required_metadata_role_r01/authority.json
```

This is the existing launch, not a restart instruction. Pure materialization
uses `prepare(root_plan, role_source=None)`, guarded immutable saves through
`resources(plan)`, and `make_authority(plan_path)`. The actual saved authority
is validated before starting that command. Source, plan and bound worktrees
must remain unchanged throughout the finite run.

At **12:57:54**, the new provisional cached receipt was present:
`cached_pilot.receipt.json`, **4,505 bytes**, SHA-256
`245d4098ec8b19f8ac5cfd0c8b9babd9588db433c505efc2a2896a56d7242b26`.
Its phase-complete status describes the new cache derivation; it explicitly
retains original status HOLD, two original ledger attempts and **zero new
recovery requests**. It remains insufficient for inventory HTTP until the
new qualification passes.

The actual qualification child launched **12:58:28 Pacific**, PID **1981747**,
start ticks **1935677631**, with `--qualification-phase inventory`.
Independent live verification at **12:58:56** confirmed exact source,
authority, full command and kernel limits of **512 MiB / 64 MiB**, soft and
hard. The original 5,266-byte pilot ledger still matched its closed hash and
remained the only shared metadata ledger: no additional HTTP had occurred.
The qualification result and real inventory remained pending at that snapshot.

## Actual new qualification passed

At the independent **1:09:50 p.m. Pacific** observation, the new qualification
report was present and its exact child had exited. Its status is
`PASS_REAL_GUARDS_AND_ROLE_COMPATIBILITY`. The source-bound report is
`qualification.inventory.json`, **20,009 bytes**, SHA-256
`d53003bdc2a94cf8a5136b941c34018bae3688cc97d8c4eb80b6afff0df2e0fe`.

The actual qualification took **592.57 seconds** for setup plus fixture work,
including **544.01 seconds** in the eight-parent fixture. It executed **23
actual resource-guard callbacks**, eight simulated queries (four HEAD/four
GET), zero unsettled requests and **zero real network requests**. The permanent
DNS/socket audit prohibition and typed permission flags passed. All 210,976
replayed ancestry keys were verified before projection to the eight permitted
queries; the original two attempts and 5,209/796-byte costs remained inherited.
The report records seventeen retained real-data regressions, with complete
ranges required only where parent-size evidence exists.

The highest independently observed live virtual peak was **492,724 KiB** under
the actual **524,288 KiB** address-space ceiling; this is a live observation,
not a reconstructed final process peak. Resource rules and physical-source
bindings remained unchanged. The fixture's local response values are not
scientific data, and the fixture does not measure network latency.

The coordinator then launched the single real inventory child at **1:09:47
p.m. Pacific**, PID **1987292**, start ticks **1935745561**, with the exact
`--phase inventory` command. This is the authorized eight-query continuation;
it does not restart the original pilot or launch the remaining 951 parents.
Independent verification at **1:10:56 p.m.** matched the exact live command,
source and authority and confirmed soft/hard kernel limits of **512 MiB
address space / 64 MiB file size**. The original pilot ledger was still
unchanged. At **1:16:36**, three new parent records were present and all six
settled new responses were HTTP 200; no phase-completion claim follows from
that intermediate observation.

## Completed real sample and independent closeout

The real inventory completed all **eight registered parents**. Its receipt
records **1:19:54 p.m. Pacific** before guarded publication. The coordinator's
subsequent independent audit passed and its final receipt records **1:20:43
p.m.** with status `CACHED_PILOT_AND_REMAINING_SAMPLE_FINISHED`. The independent
stderr observer recorded coordinator exit **0** at **1:20:59 p.m.** with no
reported failure. All three new process identities are inactive; no background
producer remains from this finite packet.

| Closed evidence | Bytes | SHA-256 |
|---|---:|---|
| `inventory.launch.json` | 1,196 | `fa31d34038a47f2168224f1b35f465c83792328e6a5be043337fbbea096083f9` |
| Inventory `requests.jsonl` | 21,064 | `691c536c34c1c7d49171b023497813e66b703860dacb8e2f86ef6af8065e85f0` |
| Inventory `receipt.json` | 8,812 | `6f0777503199b8432d4c79484ec968c888813cc6c558e8c9ec2938a840542e3d` |
| Coordinator `receipt.json` | 5,405 | `a1fe4890ea43e2e0cec0da192bff639de643e2d4d809ec9bd7249fd82ae330e9` |
| `coordinator.exit.json` | 4,540 | `f172ac5f29dfee9b96fa8b71d3e715a7b487297ca68f196e57382e3a8454b8de` |

The inventory references remain under the registered
`rolling_gefs_metadata/run=required_weather_inventory_r02/`; coordinator
evidence remains in `monitor/required_metadata_role_r01/`.

| Real stage | Parents verified | Requests | Body bytes | Header bytes |
|---|---:|---:|---:|---:|
| Cached original pilot, newly requalified | 1 | 0 | 0 | 0 |
| Remaining inventory | 8 | 8 | 20,824 | 3,184 |
| Cumulative actual spending, including original pilot | 9 | **10** | **26,033** | **3,980** |

The original two requests remain charged exactly once. All eight new responses
were HTTP 200 and settled; uncertain body/header charges and pending requests
are zero. No retry, native GRIB request, source adoption, accepted input release,
article edit or model fit occurred. The four controls used their original
retained parent/index evidence and made no request. The five mean indices keep
the exact `ens mean` terminal text; controls keep `ENS=low-res ctl`.

The nine exact registered parents contain eighteen verified selected records:

| Issue date | Role | Lead, hours | Selected native bytes | Previously cached native bytes |
|---|---|---:|---:|---:|
| 2020-09-24 | Mean, original pilot | 54 | 177,855 | 0 |
| 2020-09-24 | Mean | 60 | 180,617 | 0 |
| 2020-09-24 | Mean | 66 | 179,579 | 0 |
| 2020-09-24 | Mean | 72 | 180,169 | 0 |
| 2020-09-24 | Control | 54 | 187,160 | 187,160 |
| 2020-09-24 | Control | 60 | 188,389 | 188,389 |
| 2020-09-24 | Control | 66 | 188,543 | 188,543 |
| 2020-09-24 | Control | 72 | 188,667 | 188,667 |
| 2020-09-25 | Mean | 54 | 249,936 | 0 |
| Total | Nine parents | | **1,720,915** | **752,759** |

The remaining **968,156 selected native bytes** in these nine parents were not
downloaded. Selected record sizes establish byte-range preparation, not
numerical validation or historical publication eligibility.

Actual inventory launch to its pre-publication receipt timestamp was **607.02
seconds**. Across eight requests, the sum of request-event-to-settlement times
was **21.89 seconds** (median **2.50**, range **0.80–5.19**); this includes
parsing, byte charging and durability work and is not pure network latency.
The highest independently observed live inventory virtual peak was **499,072
KiB**, below its **524,288 KiB** limit. The completed inventory has sixteen
files, **107,888 logical bytes / 143,360 allocated bytes**, including its
32,768-byte cleanup reserve. Only four new index payloads were retained.

The root independently rehashed **50 protected objects / 394,047,041 bytes**
after completion, verified all twelve bound source/root-plan identities, and
confirmed all unchanged. The article remains clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`; the user's main-checkout changes
remain preserved. Original sources, HOLD receipts, allowances and bound
worktrees remain intact.

The [remaining-metadata cost plan](gefs_remaining_metadata_cost_plan_20261211.md)
records the exact **951-parent / 1,886-query** remainder in the first 960-task
packet, actual storage/timing basis, wider-scope distinction and the mandatory
next accounting boundary. It does not launch the bulk continuation. Scientific
source/edition/publication and numerical acceptance remain separate gates.

An independent read-only transport review returned **GO** for all nine parents.
It reran the exact frozen scientific selections with the strict adapter,
bound every new retrieval ID to its method/URL/headers/payload size and
independently invoked the frozen prior reader: **ten distinct queries, nine
parents, 26,033 body bytes and 3,980 header bytes**, with original spending
inherited once. All four new index payload MD5s matched their recorded GET
ETags as additional response-specific checks. Native range totals independently
matched the table above. The review made no writes, locks or requests.

The remaining-cost plan also received independent review. Its reproduction
snippet was executed successfully and printed 951 parents, 947 HEADs, 939
index GETs and 3,779 modeled guard callbacks. All **32 local Markdown links**
in the current README and recovery/cost documents resolve; `git diff --check`
passed. Only documentation changed after the already tested source commit.
Code and closeout documentation are submitted together in
[PR 52](https://github.com/AntonioAPDL/Project1/pull/52), using an expected-head
merge and preserving the main checkout's preexisting user changes.
