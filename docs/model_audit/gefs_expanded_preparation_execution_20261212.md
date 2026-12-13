# Expanded GEFS preparation: execution and handoff

**Later status:** collection stopped at **18:37 PST December 12** on a
storage-reserve HOLD. The [evening health check](gefs_expanded_health_20261212_evening.md)
replays the completed evidence and defines the exact recovery. Thirteen monthly
batches passed; 4,689 metadata queries remain. The running-state observations
and ETA below are preserved as their original dated record.

This implements the [audited preparation plan](gefs_expanded_preparation_plan_20261212.md)
from baseline main `c1f25bcc9c04d5af2014be04b1e429bd76990f8f`.
The accompanying [machine report](gefs_expanded_preparation_execution_20261212.json)
binds the actual source, input, test and process records. All times below are
California Pacific standard time, 12 December 2026, unless stated otherwise.

## Completed evidence and remaining work

The preceding 120-day historical packet closed at **11:18:29 PST**. Fresh
offline replay subsequently verified all 51 retained future origins together
with that packet. It rehashed and decoded **24,768 native fields**, representing
**12,384 distinct parent files and 1,548 daily source definitions**. Retained
native bodies total **2,382,423,657 bytes**. No copies or HTTP requests were
needed for this reuse assessment.

The complete required weather union has 17,592 parents, 35,184 native fields
and 2,199 distinct daily source definitions. Exactly **5,208 parents / 10,416
fields / 651 historical dates** remain outside the verified retained union.
Those dates lie between 25 January 2021 and 25 December 2022. The declared
eight-store cache search and complete recorded request ancestry found no
reusable residual candidate or previous attempt for the 10,416 proposed
HEAD/index queries. The scope of that negative search is explicitly recorded.

The reuse assessment completed at **13:18:07 PST**, taking 300.67 wall seconds,
278.08 CPU seconds and 1,433,812 KiB peak resident memory. Its 7,629,536-byte
compressed manifest shares references to original files. The initial failed
BLAS launch remains preserved separately; the successful run fixed numerical
library thread counts before loading NumPy. Neither execution modified the
original future campaign's HOLD or its successful supplemental evidence.

## Actual metadata execution

The controller is
[`run_gefs_expanded_metadata.py`](../../scripts/run_gefs_expanded_metadata.py).
The pilot freezes its source and helper bytes into a separate runtime before
launch. The authority permits only exact HEAD requests and index GETs, once
per recorded query. It does not permit native GRIB downloads or model fitting.

The four fixed pilot dates are 25–26 January 2021, 1 July 2021 and 25 December
2022. Their 32 parents require 64 queries. The continuation excludes those
dates, leaving 5,176 parents and 10,352 queries in 24 sequential monthly groups.
Each completed group undergoes literal-index and durable-ledger replay before
its tree becomes immutable. A different process replays the phase after its
worker physically closes. A saved PASS file alone cannot establish closure.

At **13:48:02 PST**, the actual outcomes were:

| Component | Complete | Remaining | Status |
|---|---:|---:|---|
| Fresh retained native replay | 24,768 fields | 0 reuse checks | PASS |
| New metadata pilot | 64 settled queries / 32 parents | 0 pilot queries | Independently accepted; both processes closed |
| New metadata continuation | 52 settled queries | **10,300 queries; 24 monthly groups** | Running; no accepted monthly group yet |
| Missing historical native fields | 0 newly downloaded | 10,416 fields to price and qualify | Await metadata and separate native admission |
| Complete scientifically accepted bundles | 0 / 51 | 51 joint acceptances | Separate evidence and input gates |

The pilot consumed **176,284 body bytes and 26,240 header bytes**, with zero
uncertain or unsettled requests. It took **235.07 wall seconds** and closed
independently at **13:44:44 PST**. Its literal ranges quote 5,953,019 native
bytes for those 32 parents; none of those GRIB bytes was downloaded here.
The continuation launched at **13:45:30 PST**. At observation its two exact
process identities were live, its error log was empty, and its 52 settled
requests had consumed 142,629 body / 20,836 header bytes with zero uncertainty.
The latest full pilot-closeout resource check retained 19,942,215 bytes above
the complete required reserve; intervening request/write checks remain active.

**Provisional metadata completion/replay ETA: 22:00 PST December 12 to 01:45 PST
December 13.** This uses the measured pilot, sequential boundary checks and a
broad allowance for growing inventories. Revise it after completed months.
The collection's hard wall deadline is **01:45:30 PST December 13**, followed
by at most ten minutes of supervised closure/replay. A deadline or validation
HOLD is possible; the ETA is not a promise to finish all inputs by that time.
The dated observation is not a later completion claim: inspect the runtime
finals, acceptance and process identities before advancing.

## Finite execution and preservation

The pilot has a 30-minute wall bound. The continuation has a 12-hour wall bound,
with at most one active monthly group and a one-hour limit per group. Both use
2 GiB address space, 14,400/14,520 CPU seconds, a 32 MiB per-file limit and 128
file descriptors. Each independent watcher has 2 GiB address space, 600/660
CPU seconds, a 4 MiB per-file limit and 128 descriptors. A watcher may spend up
to ten further minutes on closure and offline replay. Actual inherited limits
are recorded and checked; the reported limits are not inferred from intended
configuration alone.

The new metadata phases jointly allow at most **64 MiB response bodies and
16 MiB conservative response headers**. Per-response limits are 128 KiB for
an index body and 16 KiB for headers. Pending reads reserve their complete
bounded exposure before transmission. Failures preserve their spent query and
uncertain exposure; there is no automatic retry or resumption. The pilot's
actual costs carry into continuation admission rather than receiving a reset.

The [resource policy](../../scripts/gefs_expanded_resources.py) preserves the
30 GiB free-space floor, full uncredited 40 GiB campaign obligation, 320 MiB
scratch reserve, aggregate 4 GiB candidate limit and all previous logical caps.
It retires only 27,131,904 bytes of obsolete *future allocation padding* after
physical closure and immutable evidence checks. Actual retained data remain
counted and unchanged. The separate root is limited to 160 MiB logical /
192 MiB allocated, with 112 MiB metadata and 48 MiB controls. Space is checked
freshly before requests and bounded writes; unrelated growth may cause HOLD.

Full boundary guards check the older immutable trees and source bindings.
Intervening guards require all three actual original owner locks and fresh
measurements of the expanded tree. A final profile may extend only its closed
chunk registry; it cannot change inherited caps, sources, locks or witnesses.
Launch failure closes both owned children, and a finite watcher can signal only
its exact authorized worker identity. The closeout auditor blocks network
connections and child launches.

## Tests and reproducibility

The prelaunch focused suite passed **182 tests**; the final combined suite
passed **189 tests**, including the additional lifecycle cases. It covers retained native
reuse and altered values; exact scope and request ancestry; resource boundaries;
the real bounded HTTP reader with simulated responses; failed/truncated bodies,
headers, framing and durable ledgers; shifted index dates, roles, layers and
ranges; exact native quoting; inherited profile chains and actual worker
commands/limits. Further lifecycle results are bound in the machine report.
These checks are technical verification, not hydrological forecast validation.

Sources, authorities and output namespaces are immutable once spent. The actual
runtime is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_preparation_20261212_r01/
  scope/{scope.json,metadata_plan.json}
  reuse_r02/{completion.json,parents.jsonl.gz,sources.json}
  sources/
  pilot.{authority,launch,final,accepted,watch.final}.json
  remaining.{authority,launch,final,accepted,watch.final}.json
  metadata/chunk=pilot/
  metadata/chunk=YYYY-MM/
  native.quote.json
```

Only records actually created are outcomes. Future closeout paths above describe
the controller's intended outputs, not assertions that they already exist.
Inspect the phase final and watcher final together, their exact process
identities and immutable acceptance before advancing. Do not rerun `--prepare`,
`--launch` or a writer into these namespaces. The original plan describes how
to reproduce offline work in a separate output directory.

On successful remaining-phase closure,
[`audit_gefs_expanded_phase.py`](../../scripts/audit_gefs_expanded_phase.py)
replays all 5,208 parent records, counts both metadata phases without resetting
spend, and saves an exact generation/range-bound native-byte quote. That quote
has no acquisition interface. A subsequent finite native manifest, resource
admission and extraction pilot are needed before any missing GRIB field can be
retrieved. This separation avoids inventing native-byte estimates from earlier
31-member calculations or extending an expired allowance.

## Subsequent scientific decisions

All 51 future GEFS views now have verified retained numerical coverage. The
historical extension still needs metadata, then native qualification and daily
aggregation before its numerical coverage is complete. Physical precipitation
and soil values must be aggregated using the fixed 31-member mean/control and
UTC daily operators before applying `log(1+x)`.

This technical work does not resolve historical publication/scientific-edition
evidence, NWM gauge/reach/version correspondence, GloFAS source support, gauge
availability or complete no-fit reader compatibility. Accepted common input
bundles remain **0/51** until their joint gates pass. The article and saved
reference fits remain unchanged; replacement full-data model fits are a later
stage requiring the user's explicit approval.
