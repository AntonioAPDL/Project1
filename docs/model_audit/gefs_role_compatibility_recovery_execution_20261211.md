# GEFS role compatibility: execution and evidence

This record implements the
[prospective recovery plan](gefs_role_compatibility_recovery_plan_20261211.md).
Actual results below supersede earlier provisional completion estimates in the
[required-weather execution record](required_weather_continuation_execution_20261211.md).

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
