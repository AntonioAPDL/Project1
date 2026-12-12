# Native GEFS preparation: actual execution and continuation

**Closeout update, December 12:** the complete first historical packet passed
independent raw and daily replay at **11:18:29 PST**, qualifying **1,920 native
fields / 120 complete daily records**. Its worker, watcher and closeout processes
have physically closed; no run remains for this packet. The retained
`gefs_native_qualification_20261212_r01/packet.closed.json` and
`packet.monitor.final.json` record the final result. This is technical numerical
qualification, with scientific source adoption and fitting still separate.

The subsequent [expanded preparation plan](gefs_expanded_preparation_plan_20261212.md)
and [execution record](gefs_expanded_preparation_execution_20261212.md) cover
retained-data reuse and the remaining historical metadata domain. The dated
observation, tables and conditional ETA below are preserved as the original
launch record; they describe the earlier running state, not current progress.

Observation: **December 12, 2026, 10:42:56 PST**. Baseline main
`a04881c91da32443322f25cdaa16cb4561bb7848`.
The [bound execution report](gefs_native_execution_20261212.json) records exact
runtime/source identities, actual receipts, process witnesses, test output and
the user's preserved local files. This implements the
[audited native-stage plan](gefs_native_qualification_plan_20261212.md).

| Component | Complete at observation | Remaining | Status |
|---|---:|---:|---|
| Earlier metadata stage | 960 parents / 1,920 ranges | 0 metadata runs | Independently accepted |
| Native cache partition | 32 retained fields; all 1,888 missing tuples have zero prior attempts | 0 offline partition tasks | PASS; exact generations, hashes, native decode and ancestry |
| Four-day native pilot | 64 fields / 4 days; 40 new GETs | 0 pilot runs | Independently accepted; closed 10:28:36 PST |
| Remaining collection | 570 / 1,856 fields | **1,286 fields; one run** | Running, latest field heartbeat 10:42:55 PST |
| Whole native packet | 634 / 1,920 fields collected | Joint 120-day acceptance | Deferred until producer closure and replay |
| Independent closeout monitor | Launched 10:41:03 PST | One finite observation/replay task | Running; no acquisition interface |
| Scientific common-input release | **0 / 51 accepted bundles** | Source evidence, other inputs and shared readers | Separate later gates |

The remaining-stage heartbeat records 562 completed new requests, 52,522,335
body bytes and 2,532,072 conservative header bytes, with zero unsettled requests
in that completed-field sample. A subsequent request may be in flight. Worker,
watcher and closeout-observer PID/start-time/command/source checks all pass;
both current stderr logs are empty. The dated table is not a later completion
claim: consult the runtime final/closeout files for subsequent outcomes.

## Actual pilot results and decision

The pilot reused 24 fields and retrieved exactly 40 new fields, consuming
**3,831,517 body bytes** and 180,211 conservative header bytes. All requests
returned the exact generation/range and settled. Its 64 native fields produce
the four fixed complete UTC days below. Values are descriptive input checks,
not a forecast-skill assessment.

| UTC target | Precipitation (mm/day) | Top-layer soil water (m³/m³) |
|---|---:|---:|
| 2020-09-26 | 0 | 0.0545000 |
| 2020-09-27 | 0 | 0.0540000 |
| 2021-01-01 | 0 | 0.2182419 |
| 2021-01-02 | 0.2887097 | 0.2172419 |

Native decoding verified the fixed 37 N, 122 W point, supported grid/roles,
nominal ensemble counts, depth, units, finite physical values and exact
six-hour intervals. Four accumulation sums and four soil right-endpoint means
commute with the prescribed physical mean/control weighting. Separate rational
arithmetic and fresh raw-payload decoding reproduce the saved daily results.
Physical values are combined before `log1p`; per-role values and encoding bounds
are retained. This pilot contains three zero-precipitation days and one small
positive day; it does not establish performance in heavy precipitation or at
another model/grid version.

The pilot took **77.08 wall seconds / 42.14 CPU seconds**, with peak resident
memory 121,516 KiB. The actual inherited limits match the frozen specification:
2 GiB address space, 1,800/1,860 CPU seconds, 32 MiB per file, 128 descriptors.
Its worker and watcher physically closed; watcher signals are zero. The
independent 64-field replay passed before the remaining authority was prepared.

Fresh resource admission then passed for the exact complement: **1,856 fields,
116 days, eight reused fields and 1,848 new GETs / 172,491,943 bytes**. Admission
retained all older reservations and logical caps; initial headroom above the
required reserve was 31,727,669 bytes. This is a narrow resource margin, not an
absence of free disk. Fresh per-request/write and complete-day checks remain
active; unrelated growth can legitimately cause HOLD without deleting evidence.

## Bounded launch and automatic closeout

Remaining collection launched **10:29:55 PST**, with a two-hour wall limit and
one attempt per exact missing field. Worker PID 2577435/start 1943426311 and
watcher PID 2577436/start 1943426336 are bound to the frozen source and command.
The separate observer PID 2580847/start 1943493218 has an 8,100-second finite
wall bound, 300/360 CPU seconds, 2 GiB address space, 8 MiB per file and 128
descriptors. Its run mode blocks network access, child launches and external
signals. Actual 64-field pilot replay under that restriction passed in 1.35 s.
The observer does not restart a failed worker or renew any permission.

The observer waits for exact worker/watcher closure and zero watcher signals,
takes the three original shared weather locks, replays both stages from raw
bytes and reconciles the complete 1,920-field / 120-day domain. It writes
`remaining.accepted.json`, `packet.daily.csv`, `packet.closed.json` and
`packet.monitor.final.json`. The CSV contains physical and `log1p` values,
per-role daily values and provenance. A HOLD or absent complete packet is not
a successful scientific release. The observer's final receipt establishes its
own outcome; later health checks should also verify its physical closure.

**Conditional collection/closeout ETA: 11:10–11:30 AM PST, December 12.** This
uses the actual pilot and early continuation throughput, with replay allowance.
Network delays, storage refusal or a native validation failure can change it.
Provider replies and completion of all 51 accepted bundles have no defensible
fixed ETA yet.

## Verification, preservation and next work

**260 focused tests pass**; the exact JUnit report is bound in the execution
JSON. Tests cover malformed/changing generations and ranges, HTTP framing and
failure charging, cache/ancestry identity, native units/layers/grids/times,
actual retained GRIB decoding, exact daily and physical/`log1p` arithmetic,
resource boundaries and real kernel locks, exact pilot/complement domains,
startup timing, disposable child limit inheritance, expired-authority offline
replay and strict observer restrictions. The actual successful pilot and live
bounded launch provide separate integration evidence. Original failed
attempts, spent requests, cached bytes and source copies are preserved.

The article remains at `b4a0b1f073dfb8658160ca4d98b8d29644b5c701`, clean and
unchanged. The six pre-existing local files retain their exact hashes. No model
fit, calibration, input release or scientific source adoption occurred.
The targeted NASA/NCAR/NOAA mailbox check after 10:00 PST found no new relevant
message; no external message was sent.

After successful technical closeout, perform the
[expanded offline cache/ancestry partition](gefs_expansion_scope_review_20261212.md).
That audit identifies retained numerical GEFS forecast coverage at all 51
origins, including its separately verified supplement. Preserve that evidence;
do not redownload those forecasts to change their record layout. The residual
historical packet domain is 5,208 parents / 10,416 fields across 651 dates;
actual new requests/bytes require the offline partition and new finite resource
admission. The current native namespace is not an expanded download allowance.

In parallel, retain the accepted provider-supported NLDAS equivalence policy
while resolving actual cohort/publication evidence; preserve the prepared
331-month/993-request residual. Complete UTC gauge history/availability,
version-specific NWM correspondence and GloFAS routing/edition qualification.
Then prepare one complete physical origin and all nine no-fit reader mappings,
before extending the common bundles through all 51 origins. Preserve 1993
history, UTC dates, T23:59 information limits, the prescribed horizons and
21/3/23/4 origin roles. Main calibration and replacement fitting remain later
decisions requiring their separate fitting approval.
