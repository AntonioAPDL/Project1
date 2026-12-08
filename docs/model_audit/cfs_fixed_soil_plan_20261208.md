# Fixed soil support and complete UTC day qualification

Date: 8 December 2026. Baseline main `7957ac3`.

Qualify a fixed native soil location in each CFS grid, reassess the four small
probes and, if they pass, acquire the two complete UTC days. The original
[nearest-cell failure](cfs_point1_execution_20261208.md) remains reproducible.
This stage preserves the article, existing results and live GEFS collection.
It includes no statistical calibration or hydrological model fit.

## Prospective spatial decisions

Precipitation retains its valid geometric-nearest extraction. Soil uses a
separately declared fixed cell per native grid. The reference gauge remains
37.0443931 N, 122.072464 W. A usable neighboring soil value does not justify
changing the gauge location or moving precipitation.

The finite initial search radius is 25 km, declared before new weather
acquisition. This is a local investigation around the gauge on the coarse
native grids; it includes the already observed 18.239 km candidate and is not
a claim of basin representativeness. Enumerate all global Gaussian nodes in
this radius, verify that every closer candidate is represented and use a
deterministic tie rule. No discharge or predictive score enters selection.
If the retained box omits a required candidate, record the incomplete search
before a separately frozen, bounded spatial extension.

Prefer a source-native documented soil/land support mask. The selected-hourly
metadata does not currently advertise one. A narrower soil-supported definition
may use the retained native bitmaps, with its sampled temporal scope stated
explicitly. Two equal masks do not establish a static model mask. Zero soil
moisture is a valid value; selection uses availability, not moisture magnitude.

An official USGS upstream-basin polygon provides geographic corroboration.
Assess cell centers and approximate midpoint footprints against that polygon,
record elevation evidence where available, and produce a small map. Approximate
footprints are geometric diagnostics, not documented model-area averages.
Any accepted point is a regional predictor, not a basin-average soil quantity.
If geography contradicts that interpretation, stop this recipe and assess an
explicit alternative. Soil availability alone must not force acceptance.

## Execution and decision sequence

| Stage | Work | Required result |
|---|---|---|
| Preserve | New worktree/runtime; bind old evidence, article and user files; read-only GEFS health | Earlier bytes, closures and process sources unchanged |
| Geography | Official basin evidence, native geometry and exhaustive candidate table | Complete local search and explicit geographic assessment |
| Freeze | Dataset/grid cohort, native row/column, coordinates, rule, masks and input identities | One reproducible fixed spatial definition; no daily switching |
| Adapt | Explicit opt-in fixed-coordinate decoder; recipe bound through probes and daily checks | Original mode still reproduces its masked failure |
| Test | Mask alignment, valid zero, omitted nearer cells, grid/index changes, ties, time supports and incompatible reuse | Meaningful isolated cases and affected regressions pass |
| Reassess probes | Reuse retained native bytes when they contain the selected cells | Four required roles pass under the new definition |
| Acquire days | Four explicitly frozen daily jobs, after a passing probe gate | Actual complete native supports for both technical days |
| Replay | Offline coordinate, mask, time and arithmetic reproduction; final source review | Two reproducible numeric daily diagnostics with unresolved eligibility separated |

The technical days remain 1993-01-01 and 2020-09-30. Each requires four
nonoverlapping six-hour precipitation intervals and soil states at 06, 12,
18 and next-day 00 UTC. Preserve preceding/left-boundary records with explicit
exclusion reasons. Independently calculate rate times seconds and the four-state
mean using Decimal arithmetic; current absolute and relative arithmetic
tolerances are both 1e-12. All selected states must retain the fixed cell.

Daily requests require a separately frozen executor because the existing day
gate intentionally prepares review-only controls. The owner's instruction
authorizes this bounded diagnostic execution after the prerequisites pass;
it does not authorize source adoption or fitting.

## Resource and reproducibility controls

Geographic recovery has a separate maximum of 3 MB of response bodies and
eight requests, with exact URL, size, status and identity records. Prefer one
official upstream-basin response and reuse it. No credential is needed.

Fork the closed A/B/C capture without resetting any attempt, cost, registered
request, service closure or prior recovery. Preserve its entire journal.
New day setup, status, listing and raw responses are charged to existing
package B. Check remaining byte, attempt and logical-key limits before launch;
package C is not reset. The two-day campaign allows four POSTs, at most two
status observations per job, four file lists and at most sixteen native files.
Raw output is at most 8 MiB, each payload leaves room for an EOF sentinel, and
each decoded field is limited to 512 native points. One worker is sufficient.
Maintain the 20 GiB free-space reserve and a two-hour campaign deadline.

POSTs are not retried after uncertain outcomes. A provider refusal or an
unknown schema stops the stage with the original evidence retained. No
THREDDS recovery or hostname substitution is introduced. Frozen code,
manifests, environment, raw messages and interpretation identities support
isolated offline replay. Old receipts are never overwritten.

## Interpretation and later work

Report geographic suitability, native numerical construction and historical
eligibility separately. Successful current extraction cannot establish original
historical editions, publication by a cutoff or the soil phase exported by
the model. Those unresolved facts remain explicit in the diagnostic outputs.
The two-day result also cannot establish uninterrupted multidecadal support.
Later full-history qualification must detect mask/grid changes and gaps rather
than change cells or renormalize missing spatial weights silently.

The final record will contain the candidate table/map, spatial specification,
four-probe assessment, two-day result if reached, offline replay, test results,
measured resources, preservation checks and the next recommendation. A failed
prerequisite is reported as incomplete qualification rather than source adoption.
