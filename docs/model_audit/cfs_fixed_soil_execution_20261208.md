# Fixed soil support and complete UTC day results

Date: 8 December 2026. Baseline main `7957ac3`.

**The fixed-cell numerical procedure passes all four probes and both complete
UTC days. The early soil location remains a regional-proxy candidate with
unresolved suitability for production inputs.** Its center is outside the
available contextual upstream basin, and its approximate footprint covers
only 14.59% of that basin. No historical source is adopted.

This executes the [fixed soil plan](cfs_fixed_soil_plan_20261208.md), following
the [original nearest-cell failure](cfs_point1_execution_20261208.md). The
original raw records and failed interpretation remain unchanged and reproduce
offline. The article, reference fits and input bundles remain unchanged.

## Spatial definition and geographic assessment

The reference gauge remains USGS11160500 at 37.0443931 N, 122.072464 W.
Every analytic native Gaussian node within the prospectively declared 25 km
radius was enumerated and checked against the retained soil bitmaps. The old
subsets already contain the full candidate domain: two nodes in CFSR and five
in CFSv2. No new weather request was needed for candidate selection or probes.

| Stream and variable | Fixed native node | Distance from gauge | Decision |
|---|---|---:|---|
| Early precipitation | Row169, column761; 36.99911646 N, 122.1875 W | 11.386 km | Original geometric-nearest precipitation retained |
| Early soil | Row169, column762; 36.99911646 N, 121.875 W | 18.239 km | Nearest soil-supported node in the complete 25 km domain |
| Modern precipitation and soil | Row258, column1163; 37.10391124 N, 122.11363636 W | 7.559 km | Original node retained |

Rows/columns are zero-based global grid identifiers. Distances above use the
same spherical metric as the declared selection rule. Each native record is
matched by physical coordinates and global geometry, not its subset-array
position. Selection uses geometry and bitmap support, never moisture magnitude,
discharge or predictive scores. Zero soil moisture remains a valid value.

Both sampled soil records support the selected cells. This establishes sampled
availability, not a static land mask or uninterrupted historical support.
The selected-hourly metadata does not provide the required native mask selector.
The spatial definition therefore explicitly says soil-supported and leaves
native land class unknown. Fixed cells never change when a later value is
masked; that record must fail rather than select another neighbor.

Official USGS documentation, station metadata and basin geometry were acquired
within a separate bounded geographic allowance. The exact gauge-split basin
request failed with HTTP502, as did the explicitly documented split/simplified
alternative. A full-resolution unsplit basin request succeeded. The original
failures, request parameters and cumulative counts remain retained. The available
polygon includes the full local catchment at the outlet and is used as a
contextual geographic boundary, not an exact recovered gauge-split boundary.

That polygon has area 274.921 km² and contains the gauge. The early soil center
lies outside it, approximately 13.672 km from its boundary. The approximate
native midpoint footprint intersects 40.101 km²: 14.59% of the contextual basin
and 4.16% of the footprint. The modern center lies inside the polygon; its
approximate footprint overlaps 82.15% of it. Footprints use adjacent Gaussian
latitude and longitude midpoints; they are geometric diagnostics rather than
documented model cell areas or basin averages. An independent ellipsoidal
distance of 18.276 km to the early candidate is compatible with, but distinct
from, the declared spherical distance of 18.239 km.

These findings justify a limited diagnostic decision: test the extraction and
arithmetic for the fixed regional-proxy candidate. They do not establish that
its soil values represent the upstream catchment adequately. Production
geographic suitability remains unresolved. Precipitation retains its separate
declared support, and the running GEFS extraction is unchanged.

The geographic report, source receipts, environment and map are retained in
the runtime. In particular, `soil_geography.r01.png` shows the available
unsplit contextual polygon and approximate footprints. Elevation and a native
land classification have not been qualified, so no elevation-match or model
land-class claim is made.

## Native probes and complete UTC days

The new spatial definition was rebuilt from the six original raw files,
including all candidate bitmap evidence. A consistently edited bitmap flag,
selected cell and recipe hash cannot pass that raw-evidence rebuild. Under
the new definition all four numerical probe targets pass, and an isolated
offline replay reproduces all eight native records. A separate replay of
the old frozen interpretation still produces its original three passes and
masked early-soil failure.

The passing new gate produced review-only daily controls. A separately frozen,
explicitly authorized campaign then submitted exactly four requests, returned
as indices 1024539–1024542. All completed within the two permitted status
observations per job. Accepted job roles and indices are bound to the actual
safe POST response, exact control-body hash and length. File-list roles and
request indices are checked again before native acquisition.

Six native GRIB2 files, totaling 7,259 bytes, contain 20 records. Sixteen are
the required day supports; four are retained preceding/left-boundary records
with explicit exclusion reasons. Each day contains four nonoverlapping
six-hour precipitation intervals and soil states at 06, 12, 18 and next-day
00 UTC. Every selected field uses its declared fixed cell, native parameter,
depth, unit and encoded time role; no interpolation or missing-value substitution
is introduced.

| UTC day | Native PRATE integral, mm | Native 0–0.1 m SOILW endpoint mean | Numerical checks |
|---|---:|---:|---|
| 1993-01-01 | 17.4096 | 0.3076 | Pass |
| 2020-09-30 | 0 | 0.14215 | Pass |

The precipitation check independently multiplies each rate by its encoded
duration in seconds and sums the four amounts. The soil check independently
averages the four instantaneous endpoint states. Fifty-digit Decimal
arithmetic agrees with the implementation at absolute and relative tolerances
of 1e-12. The positive early day and dry modern day both exercise actual data;
they are technical checks, not hydrological forecast evaluations.

The complete daily analysis reproduces in a fresh interpreter with network
connections disabled before project imports and no credential reads. Its
source and input identities remain unchanged. This is independent arithmetic,
geometry and replay using EcCodes, not a claim of validation by a second
independent GRIB decoder.

SOILW export phase, exact parent-export lineage, historical numerical editions
and publication by a study cutoff remain unknown. The existing aggregate
helper that requires approved total-water phase is deliberately not invoked.
The reported soil means remain native-parameter numerical diagnostics.

## Implementation and verification

The fixed-cell option is explicit and preserves the original nearest-cell
default. The recipe binds the full candidate set, raw bitmap evidence, cohort,
global node and coordinates. Probe, day-gate and analysis interfaces require
matching recipe, job and observation identities. The separate actual-analysis
draft records that the daily controls were authorized and issued; it does not
overwrite the original review-only gate.

The wire executor verifies frozen sources before importing project modules,
uses the private token only inside the existing bounded request helpers and
requires exact source/dependency locations. No token value enters Git or the
evidence records. The offline analysis also verifies its exact source set and
binds both submission and capture receipts to the same campaign and spatial
definition. Independent review prompted these identity and pre-import checks
before actual execution.

Final frozen verification passed **708 tests with no failures, errors or
skips**: 687 native/access/campaign cases, 14 geographic cases and seven
additional actual-analysis binding cases. All 522 distinct frozen source/test
files match their checkout copies. The native suite uses the recorded EcCodes
environment; the geographic suite uses the separately recorded Shapely/pyproj
environment. An initial combined collection failure from missing Shapely in
the native environment is preserved and resolved by the two explicit environment
records; geographic tests were not skipped.

Regressions cover omitted closer candidates, mask/grid alignment, tied distance
ordering, valid zeros, nonfinite values, changed subset positions, missing fixed
cells, inconsistent and consistently forged recipe claims, shifted/duplicate
daily supports, unrelated campaign receipts, source mutation before imports,
closed ledgers, unchanged original behavior and uncertain POST outcomes.

## Resources and preservation

The new geographic recovery used five requests and 44,569 response bytes within
its 3 MB/eight-request allowance. The CFS day campaign used 22 new controlled
source attempts and 18,123 charged/observed response bytes: four POSTs, eight
status observations, four file lists and six native downloads. Optional provider
download scripts were neither downloaded nor executed. Native data acquisition
was serial, and there was no automatic retry.

The closed A/B/C ledger was forked with its entire journal, all lifetime
attempts, previous costs, registrations, policy amendment and host closure
history preserved. New daily operations were charged to B. Cumulative capture
ends at 80 attempts, 4,982,365 charged bytes and 4,720,221 observed bytes, with
zero active or reserved requests. The earlier conservative charge is unchanged.
The THREDDS closure and consumed recovery remain intact. All four new CFS jobs
are complete; no CFS polling process remains active.

Preservation checks confirm all six user-owned files, ten selected prior files,
the previous point1 evidence/capture, the clean article revision and six live
GEFS source bindings remain unchanged. The existing GEFS controller and child
remain alive in their original namespace. No hydrological model, calibration
search, full-history download or article/result replacement started.

## Next decision

The extraction, fixed-cell interfaces and UTC-day arithmetic are ready for
further source qualification. Production adoption of the early soil proxy is
not justified by these checks alone. Assess a more upstream spatial definition
or a consistently defined basin summary before committing to multidecadal
acquisition; any expanded candidate domain or changed forecast support needs
its own explicit prospective definition. Preserve this candidate as a tested
comparison rather than silently replacing it.

Historical-edition/publication eligibility and soil physical-export lineage
remain separate requirements. Additional calendar, cohort and missing-support
checks should follow the spatial decision, with measured acquisition costs.
Neither the two days nor the test count resolves those scientific questions.

The [machine-readable execution record](cfs_fixed_soil_execution_20261208.json)
binds the raw receipts, frozen sources, spatial/geographic decisions, test
qualification, all three offline replays, accounting and preservation checks.
Runtime: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_fixed_soil_20261208_r01`.
The reproducible entry points are `qualify_cfs_fixed_probes.py`,
`run_cfs_fixed_day_campaign.py`, `analyze_cfs_fixed_campaign.py` and
`replay_cfs_fixed_evidence.py`. Replays require the named environment and
retained inputs; sealed wire stages must not be rerun or their receipts overwritten.
