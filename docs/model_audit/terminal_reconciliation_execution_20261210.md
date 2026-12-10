# Terminal reconciliation and preparation execution

December 10, 2026, Pacific. This implements the
[revised plan](terminal_reconciliation_plan_20261210.md) from baseline
`1e6207bc5cdd94a7f4b95c5c63c86c06f567d538` in the isolated
`audit/terminal-reconciliation-20261210` worktree. Runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/terminal_reconciliation_20261210_r01`.
Dated observations below do not supersede live receipts.

## Accepted numerical reconciliation

The corrected audit compares exact hash-checked completion identities by origin,
with duplicate, relabelling, changed-reference and missing-origin refusals. The
only changed audit definitions are `completed_origin_scope_proof` and
`terminal_receipts`; an independent AST comparison verifies the remaining code.
The original failed r01 authority, assessment, source, clock and ledger remain
unchanged. The new audit inherits the original finalization deadline and qualified
interpreter, and narrows its own output ceiling from 16 MiB to 2 MiB.

Actual r02 completion passed at **11:50:58 Pacific**. Its assessment is 161,111
bytes, SHA-256 `38bb3455cd2f6c240e36d02ce0abcdfcb052de415480460174c6cc1e8b706df0`.
The offline native replay checked **22,776 fields** and the compact proof checked
**50 completed origins**. December 25, 2022 remains held; registered scope is
explicitly incomplete. All 30,397 lifetime attempts remain charged. The closed
37,250,696-byte request ledger retains SHA-256
`7acdd60ff4c5f097517b5ad937ad9bf064d9afc49f48cef8b99717e31bede0e5`,
with zero unsettled requests or uncertain bytes. This accepts numerical evidence
for the retained scope, without accepting source editions or publication timing.

The [bridge](terminal_acceptance_bridge_20261210.md) independently checks that
result, both old/new authorities, the exact origin map and the unchanged ledger.
Its generic JSON limit remains 2 MiB. The already bound 3,778,233-byte generation
receipt has a narrowly scoped 8 MiB read bound; a first unlaunched bridge candidate
that correctly refused this size is retained alongside the revised source.
`acceptance_bridge.r01.json` binds the actual evidence. All four preparation
roots count toward the unchanged global storage limits.

## Ownership and implementation corrections

The old waiting supervisor was still blocked on the preserved r01 HOLD. Root
verified its exact PID/command, source, authority, waiting-only status, empty
packet outputs and absence of request markers, then retired that single redundant
observer at 11:44:46 Pacific. Its owner lock was verified free. The original
collectors were not signalled. Initial zero-acquisition evidence is immutable;
subsequent validation checks the retired owner and its unchanged authority/status
without incorrectly requiring newly approved pilot outputs to remain empty.

The old metadata waiter had already closed with a zero-acquisition HOLD. The new
[metadata continuation](qualified_metadata_continuation_20261210.md) acknowledges
that observed closure without rewriting the old expiry. It preserves the original
metadata worker and its resource auditor. Derived child authorities count all four
preparation roots. Local control reports have a separate 128 KiB cap, so the new
2 MiB terminal-audit allocation is not incorrectly charged against the inherited
512 KiB control-report ceiling.

The [serial runner](../../scripts/run_terminal_reconciliation.py) binds packet
receipts to their actual plan, authority and output. It records execution closure,
scoped preparation and scientific acceptance separately. Each new packet owns a
single-use marker and bounded child; metadata acquisition uses the same serial
packet lock. No request allowance is reset.

The [GloFAS follow-on](glofas_ldd_completion_20261210.md) uses a new packet lock,
leaving the original packet's closure lock free for the unchanged resource proof.
Its tested container policy covers CDF1/2 and in-memory HDF5 through h5py and
netCDF4. Decoded HDF5 subsets are not described as native compressed byte offsets.
An isolated decoder fixture alone underestimated whole-worker memory: the actual
shared guard measured 142,233,600 bytes in a fresh process. A combined guard and
global HDF5 fixture measured 139,034,624 bytes. The explicit new worker peak-RSS
threshold is therefore 256 MiB, within the reserved scratch envelope; existing
body, header, output and shared-storage caps are unchanged. Observed-peak checks
refuse further requests/acceptance after an exceedance, without claiming to prevent
operating-system allocation.

## Finite packets and live work

- NWM: both exact HEAD requests completed, HTTP 200; zero archive-body bytes and
  760 header bytes charged, with no uncertainty. Both URLs advertise the same
  4,485,467,589-byte object, ETag and modification date. This is useful access
  evidence, not independent model-edition or historical-publication evidence.
  The closed raw headers and ledger were replayed.
- Gauge: the first runner child refused before acquisition because its old
  qualified helper directory was missing from the new launcher's import path.
  The failed log, marker and outcome remain. The separately documented
  [zero-attempt import continuation](usgs_import_qualification_20261210.md) preserved
  the original allowance and sources. It completed at **12:03:50 Pacific**:
  2,977 native observations produce all **31 complete UTC days**, including
  28 newly observed days; all pass the unadopted approved/no-other-flag candidate.
  Overlapping modern and legacy values agree numerically. Legacy qualifier 91
  remains unresolved; modern omission of that flag is not a decoding of it.
  One GET charged 1,473,416 body and 1,085 header bytes, with zero uncertainty.
  Lossless native retention is 91,558 gzip bytes; the unchanged analyzer's
  archived-data and daily-table replay passed. The full history and original
  publication vintage remain unqualified.
- GloFAS: the unique attachment selector and complete 5,451,169-byte HDF5
  response were captured within the two new requests. Whole-entity SHA-256 is
  `4a25b6c43e7e95708a80c13605585e7d5414c7c8773cd70e6be14a88e9a4725f`.
  Cumulative costs are six attempts, 27,099,395 body bytes and 5,270 header
  bytes, with zero uncertainty. The coordinate guard correctly prevented an
  unsupported result from being accepted: `Full HDF5 coordinate vector is not
  regular/monotone`. Only the whole-response hash and 64-byte signature survive
  for that failed decode; they cannot diagnose the coordinate values. A
  promoted-float32 precision issue is an offline-testable hypothesis, not a
  confirmed explanation at that point. The separately authorized
  evidence-first phase then recaptured the exact same entity once, within the
  unchanged 32 MiB cumulative body cap. It passed at **12:19:59 Pacific**.
  Actual coordinates confirm binary64 construction error: maximum absolute
  differences from the nominal axes are 8.53e-12 and 2.05e-11 degrees;
  fixed-point differences are approximately 3e-12 degrees. Full coordinates,
  raw 9-by-9 integers and metadata were preserved before interpretation, and
  both readers agree. Final cumulative costs are seven attempts, 32,550,564
  body and 6,294 header bytes, with zero uncertainty. Observed worker peak was
  191,614,976 bytes; its entire packet retains 56,566 bytes.
  Independent offline replay reproduced the coordinate assessments, native
  field, nominal support and ledger exactly. Fixed-cell LDD code is 2. Known
  local contributors include only the centre, while adjacent missing cells
  prevent closure. The approximately one-cell upstream area remains 98.72 km²
  against the gauge's approximately 274.54 km² context: physical catchment
  correspondence is **not accepted**. See the
  [coordinate investigation](glofas_ldd_coordinate_diagnosis_20261210.md).
- Current reader: the conversion completed, then the diagnostic's strict R
  list comparison refused the ancestry reference. Independent checks established
  equality of all six saved reference dictionaries. The separate
  [existing-object reconciliation](current_weather_readback_reconciliation_20261210.md)
  passed at **12:08:03 Pacific** without another conversion or native decode.
  Actual diagnosis confirms fresh `file.info` byte counts are R `double`, while
  the same saved JSON byte counts are `integer`; exact path/size/SHA values agree.
  The readback revalidated the current reader and full 27-file closure, all
  28 dates, 17 daily columns, 56 physical means, 56 numerical-bound entries,
  448 native references, fixed point and typed RDS identity. The original
  diagnostic HOLD remains. The repository diagnostic comparator is corrected
  for future use, with an actual R scalar-reference regression fixture;
  scientific data comparisons remain strict. This is weather-only diagnostic
  evidence, not all-nine-model common-bundle acceptance.
- Metadata continuation PID **1266041** launched at **11:54:54 Pacific**, with no
  request started at launch. It waits locally for verified closure of the existing
  older forecast-index inventory, then may run at most nine historical-metadata
  parents / 18 new attempts. Its original worker source remains unchanged.
  The 173,600 older forecast-index tasks and the separately proposed 960 historical
  metadata parents are different inventories. Native historical extraction is not
  authorized by this sample. Friday December 11 **08:00 Pacific review / noon
  Pacific final closure** remain finite limits; existing collectors are not stopped
  automatically at review.

## Validation and preservation

The first complete targeted command passed **189 tests**: 68 terminal-audit,
30 bridge, 18 serial-runner, 19 current-reader, 42 LDD and 12 metadata-continuation
cases. `software_qualification.r01.json` records the actual command result,
individual code/test identities and execution-tool session. These tests used
local fixtures and subprocesses, with no HTTP or model fits. Independent peer
reviews checked the current reader, serial runner, bridge, LDD and metadata code.
The earlier unchanged 150-test overnight qualification is inherited evidence,
not added to this new test count. After the justified follow-ons, the final
nine-file command passed **266 tests**, recorded with exact current source/test
identities and the actual captured log in `software_qualification.r02.json`.
The additional cases cover the gauge import repair, existing-object readback,
R reference-type regression and evidence-first coordinate recapture. One
NumPy/netCDF extension-import warning is preserved in the test log; independent
coordinate and scalar decoder comparisons pass. No warning is silently suppressed.

Root separately rehashed **all 50 protected objects, 394,047,041 bytes**, against
the existing preservation proof; every identity agreed. This includes the six
protected user files. The article remains at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701` with no edits. New preparation outputs are
separate from reference fits and inputs. No calibration, source adoption,
replacement fitting, full-history acquisition or external correspondence was
started by this stage.

## Remaining scientific gates

Numerical replay does not establish the missing forecast origin, physical river
correspondence, source-edition/publication history, complete 1993-based histories,
or an accepted common input bundle for all nine models. Retain these distinctions
when costing the next preparation stage. Calibration choices and full-data
replacement fits retain their separate owner decisions.

## Handoff and next action

`health_snapshot.r01.json` records the actual closed packet outcomes, the active
older index count, the exact metadata-watch process and fresh four-root resource
admission. `deployment.receipt.r01.json` records the pushed branch and merged main
commit after deployment. The isolated worktree and frozen runtime sources remain
available for the live watcher's bound evidence.

The next automatic action is the finite post-settlement metadata cost sample.
Before full-history preparation, resolve river-to-gauge physical correspondence
and numerical-edition/publication evidence. Use the observed January gauge
compression/cadence and metadata sample costs to price the shared historical
archive once, with version/availability references per origin. Do not create 51
copies of common history or infer whole-history feasibility from one month.
Admit a complete allocation before acquisition. Preserve the 1993 start,
actual forecast inputs and held-source gates. Only after those source questions
are resolved should a common bundle be promoted and all nine model consumers
qualified; calibration and full-data replacement fits retain separate decisions.
