# Stage 1 historical weather qualification: execution and assessment

Date: 7 December 2026, America/Los_Angeles; capture finished at 23:50 Pacific.
Baseline: 0df4d16da47966f08c62a6712fd82998bc89766e.
Scope: the [reviewed qualification plan](stage1_weather_source_qualification_plan_20261207.md).

The bounded investigation is implemented and its available numerical work is
complete. The GEFS sample passed native qualification. The four real ERA5 days
remain blocked by HTTP429 at the archive service. No production historical
source was adopted, no model was fitted, and the article and reference results
were preserved. Passing synthetic ERA5 tests does not complete that real-data
qualification.

## Progress and actual resource use

| Work | Result | Remaining qualification |
|---|---|---|
| Source specification and preservation | Complete; 60 prior reference identities and 13 additional protected identities checked | No reference replacement |
| Connected Python validation | 390 tests passed in 57.70 seconds; three additional CLI-status and seven postpublication checks passed | This is implementation evidence, not complete historical coverage |
| GEFS native extraction | 248/248 objects; 496 fields; 62 member-days; two all-member means | Two dry dates do not establish seasonal compatibility |
| GEFS offline replay | Passed in 9.31 seconds; all 744 responses and all numerical outputs reproduced | Zero network requests; captured sources and results unchanged |
| ERA5 algorithms | 75 focused decoder/preparation tests passed; retained real metadata parsed | Four real daily aggregates, actual coordinate selection and native positive rates remain unexecuted |
| ERA5 access | First DDS request returned HTTP429 twice, separated by more than ten quiet minutes | Remaining 27 metadata requests, coordinates and fields were not attempted |
| CFS investigation | 17 distinct metadata URLs, 21 attempts; all nine parameter/level/product tables recovered | Native values, exact edition, publication availability, field/grid/interval mapping and full calendar |
| Source adoption and model fitting | Neither performed | Historical source decision and complete input qualification precede calibration and later fits |

The unified collector made 769 request attempts and read/charged 52,129,230
source-response bytes: 48,470,339 GEFS bytes and 3,658,891 metadata bytes.
ERA5 numerical-field bytes were zero. There were no failed GEFS requests.
Four CFS metadata bodies were initially refused before reading because their
declared sizes exceeded the first cap; their exact-size follow-ups succeeded.
The two ERA5 HTTP429 responses were not read. The run closed with zero active
requests and zero outstanding reservations. All use remained within the
100,000,000-byte and 1,200-request limits.

## Numerical findings

| Target UTC day | GEFS precipitation mean, mm | GEFS soil mean, m³/m³ | Soil range across 31 member-day values |
|---|---:|---:|---:|
| 2020-09-26 | 0 | 0.0544838691 | 0.0539999981–0.0549999981 |
| 2020-09-30 | 0 | 0.0518790304 | 0.0517499981–0.0519999981 |

Every member has zero daily precipitation on both selected days. These samples
verify native identities, complete ensembles, timestamps, accumulation support,
soil endpoints and arithmetic. They supply no wet-event comparison. Positive
ERA5 rate integration remains untested on native values; known-answer fixtures
cannot replace that check. The earlier, independently replayed January GEFS
pilot remains separate evidence, with different leads and source dates.

The two daily GEFS sequences use separate d−2 00 UTC initializations and leads
54, 60, 66 and 72. They are not two selected later leads from one 28-day issue.
Soil statistics average the four right endpoints; precipitation sums the four
non-overlapping six-hour amounts. All 31 members are required.

No ERA5–GEFS score, correlation or equivalence statistic is reported because
the real ERA5 comparison values are absent. The retained edition-date screen
supports at most five conditional September overlap days at the earliest
January2021 origin. That is not adequate seasonal calibration evidence.

## What the CFS audit establishes

The recovered NCAR tables advertise native volumetric 0–0.1 m soil moisture
for the CFSR collection and its CFSv2 continuation. They separately list
liquid-only soil moisture, so name matching alone would select the wrong
quantity in some cases. Suitable surface precipitation rates and amounts are
also listed. These are source-bound metadata findings, not qualified daily
input values:

- [CFSR parameter table](https://gdex.ucar.edu/datasets/d093000/metadata/parameter-detail.html)
  and [level table](https://gdex.ucar.edu/datasets/d093000/metadata/level-detail.html).
- [CFSv2 parameter table](https://gdex.ucar.edu/datasets/d094000/metadata/parameter-detail.html)
  and [level table](https://gdex.ucar.edu/datasets/d094000/metadata/level-detail.html).
- [Hourly continuation](https://gdex.ucar.edu/datasets/d094001/) and its
  [product table](https://gdex.ucar.edu/datasets/d094001/metadata/product-detail.html).

The collections contain both cumulative and moving statistical intervals.
A variable must be linked to its native product, initialization, interval and
grid before daily integration. Collection boundaries in January2011 and the
March/April2011 operational transition need separate treatment. The metadata
also advertises grid-dependent starts and a Gaussian-grid change in July2013;
a constant grid cannot be inferred from a collection title.

[NOAA's CFS documentation](https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system)
records a February2010 conversion problem affecting time-statistic metadata,
including precipitation rate, and identifies corrected versions. This is a
specific edition check for any later native acquisition, not a reason to
invent an interval correction.

The matched native depth makes CFS a useful alternative to ERA5's proposed
layer approximation. It does not establish equal land physics, equal biases,
historical publication timing or unchanged numerical editions.

## ERA5 implementation and unexecuted checks

The new implementation plans 14 parent files, 28 DDS/DAS requests, 14
coordinate responses and 24 one-cell field requests: 12 rate and 12 soil
requests. The field count includes both February-to-March and
September-to-October midnight soil dependencies. December1992 initializations
support the first January1993 precipitation day.

Its independent fixtures cover the four declared dates, initialization plus
lead mapping, complete hourly intervals, daily integration, masks/packing,
soil endpoints, depth weighting, calendar boundaries and failure conditions.
The preparation utility verifies retained source identities and the historical
[ECMWF time/step definition](https://confluence.ecmwf.int/pages/viewpage.action?pageId=133264711)
before producing field manifests. It requires complete receipts and rejects
changed bodies, mismatched tasks, path escapes and partial dependencies.

The real coordinate-manifest attempt correctly exited2 with an explicit
incomplete-metadata reason. It made no network request and produced no
coordinate/field manifest or daily input. No cell, masked value, precipitation
interval or real soil-depth conversion is claimed qualified from that stop.

## Decisions and justified changes to execution

1. **Preserve the agreed scope.** Keep the January1993 common start, the 51
   origin roles and the agreed UTC information cutoff. The two weather
   qualification dates do not become extra hydrological fitting origins.
2. **Stop the throttled service.** The first ERA5 HTTP429 stopped that branch.
   One exact retry followed more than ten quiet minutes; a second HTTP429
   exhausted its two-attempt allowance. There was no endpoint rotation,
   archive expansion or substitution of current values for original editions.
3. **Continue independent evidence work.** CFS and historical ECMWF documents
   use other services and were collected while GEFS proceeded.
4. **Recover actual CFS tables.** The initial detailed-metadata pages were
   HTML shells. Nine explicitly linked fragments completed the same finite
   investigation. Four required exact-size amendments after their response
   headers demonstrated larger bodies. All requests and refusals remain in
   the cumulative ledger; no native CFS acquisition was added.
5. **Correct two collector edge cases.** Read-only review identified successful
   retry-path binding and interruption accounting improvements. Regression
   tests verified both fixes in the checkout. The healthy running GEFS capture
   continued from its immutable earlier source snapshot; it experienced no
   failed reads or retries. Its executed sources remain available for replay.
   The manifest entry point was also updated to exit2 for incomplete captures;
   three additional tests cover successful completion, throttling and a
   non-throttling failure. Earlier capture snapshots and their explicit
   incomplete-receipt flags remain unchanged.
6. **Prioritize the next finite CFS qualification.** Native depth and suitable
   precipitation fields are now documented for both historical streams. This
   makes a bounded CFS numerical/edition qualification a concrete next task
   while ERA5 service access remains unresolved. This is a priority decision,
   not production adoption or a claim that CFS will forecast better.

The original-NLDAS requirement remains unchanged. Current-format conversions
have not been substituted for recovered original numerical editions. No new
institutional messages were sent.

## Reproduction and retained evidence

Runtime root:
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/stage1_weather_qualification_20261207_r01.
Large responses and private/runtime evidence remain outside git.

| Component | Repository entry point | Evidence/output |
|---|---|---|
| Initial preparation | [prepare_stage1_weather_campaign.py](../../scripts/prepare_stage1_weather_campaign.py) | Reproduces the fixed initial manifests offline and rejects different existing manifests |
| Shared transport | [stage1_weather_capture.py](../../scripts/stage1_weather_capture.py) | Cumulative state, immutable response identities and request ledger |
| Finite manifest execution | [execute_stage1_manifest.py](../../scripts/execute_stage1_manifest.py) | Frozen code, frozen request list and phase receipt; explicit execution only |
| GEFS execution | [execute_stage1_gefs.py](../../scripts/execute_stage1_gefs.py) | Frozen seven-file source snapshot and complete result |
| GEFS native replay | [replay_stage1_gefs.py](../../scripts/replay_stage1_gefs.py) | Isolated worker denies network before importing captured code |
| ERA5 decoding and calculations | [stage1_era5_weather.py](../../scripts/stage1_era5_weather.py) | Pure, bounded DDS/DAS/DODS decoding and UTC arithmetic |
| ERA5 preparation and replay | [prepare_stage1_era5.py](../../scripts/prepare_stage1_era5.py) | Frozen calculations; complete-receipt gates; no network client |
| Historical evidence | [stage1_weather_evidence.py](../../scripts/stage1_weather_evidence.py) | Separate dated-copy screen, original identity, availability, physical and adoption gates |
| Final assessment | [analyze_stage1_weather.py](../../scripts/analyze_stage1_weather.py) | Response-integrity checks, preservation, numerical summary and source decision |

The exact commands, interpreter, test-file identities and log hash are in
final_validation.json. The native replay has separate replay and execution
receipts. The complete analysis, source manifests and request ledger preserve
all unsuccessful and diagnostic-only results. Cache reuse verifies retained
hashes and preserves cumulative allowances. A hard-killed inflight request
requires explicit reconciliation; automatic recovery is not claimed.

The closeout can be recomputed after publication. Its preservation check
verifies the saved original versions of this stage's two planning documents
when publication deliberately updates them. Only those two named documents
have this exception; data, source and other reference identities remain strict.
The actual postpublication replay reproduced the numerical and source-decision
fields, verified all 13 protected identities and made zero network requests.

## Next work and stopping conditions

The next CFS package must first identify actual native files, their historical
edition evidence and a bounded point/message route. A small pre2011/post2011
pair can then verify parameters, soil phase/depth, interval mapping, masks,
calendar dependencies and independent daily arithmetic. A promising result
would justify specifically declared transition samples and complete-history
costing. A catalogue range alone does not complete these checks.

Retain the ERA5 implementation for a separately registered access attempt
after the service becomes available; do not reset the exhausted request
counter inside this completed capture. Native positive precipitation and the
four real daily rows remain required before its numerical qualification.

Production source selection still requires adequate edition/availability
evidence and agreement on any remaining physical assumptions. Complete
history, recent GEFS history and remaining forecast paths must be qualified
and costed separately. The earlier 33.1GB estimate covers only the remaining
50 complete GEFS forecast paths, not those historical components.

Input qualification precedes bounded all-nine-model checks and calibration.
Any real-data model checks retain the 2010-to-cutoff restriction. Full-history
1993-to-cutoff replacement fits remain a later, separately approved campaign.
