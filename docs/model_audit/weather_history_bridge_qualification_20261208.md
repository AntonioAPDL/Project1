# Qualification of the proposed CFS–rolling-GEFS history

8 December 2026. This is a bounded local-evidence audit, not adoption of a
historical input recipe. The original study roles, article, reference fits,
and running GEFS controller are preserved. No new source requests or model
fits were made by this audit.

## Decision and scope

**The rolling historical sequence is not yet prepared.** Five complete daily
native extractions are reproducible, including both sides of the first
proposed GEFS issue period. They establish access and daily arithmetic for
those examples, not continuity of an 821-day series or the physical adequacy
of the CFS–GEFS splice.

Continue the existing 51-origin forecast preparation without interruption.
Prepare a separate rolling-history acquisition only after the fixed physical
support, historical CFS edition/publication evidence, and source-transition
interpretation are resolved. Do not reuse increasing leads from one forecast
issue as if they were daily rolling forecasts.

The proposed historical rule is day `d` from the `d−2` 00 UTC issue. Each member
uses the four APCP accumulations ending at f54/f60/f66/f72, covering the
nonoverlapping intervals 48–54, 54–60, 60–66 and 66–72 h, and the four SOILW
0–0.1 m right endpoints at the same times. Sum precipitation and average soil
within member; then take arithmetic means of all 31 members on the physical
scales. The point remains GEFS (37.0 N, 122.0 W). This is the first-target
representation of the agreed future rule; later future targets still have
longer leads. It does not imply that all lead-dependent errors or spatial
supports match.

The future 28-day path at study origin T uses a single T−1 00 UTC issue, with
endpoints f54 through f720. The historical rule instead uses a different
issue for every day. Historical d−2 is still a qualification candidate, not a
production-approved input rule. The user's authorization permits this bounded
qualification, without overriding the earlier original-edition requirement.

## Exact requirements

| Requirement | Count or interval |
|---|---|
| Common model start | 1993-01-01 |
| Proposed CFS prefix | 1993-01-01–2020-09-25: 10,130 daily targets |
| Proposed GEFS historical targets | 2020-09-26–2022-12-25: 821 days |
| Required rolling 00 UTC issues | 2020-09-24–2022-12-23: 821 distinct issues |
| Required member/endpoint GRIB objects | 821 × 31 × 4 = 101,804 |
| Required selected native fields | 203,608: one precipitation and one soil field per object |
| Member-day rows after aggregation | 25,451 |
| Essential common historical weather rows after aggregation | 10,951 across both sources |
| Study origins and roles | 51: 21 calibration, 3 separation, 23 assessment, 4 illustration |

Each origin receives a view of the common historical prefix through its own
T, with source-availability evidence checked against 23:59 UTC on T. The
earliest origin needs 120 GEFS historical days; the latest needs 821. There
is no reason to retain 51 copies of the shared history. Antecedent feature
carry-in before 1993 is a separate requirement to be finalized when the
lag specification is agreed; it is not silently supplied by this count.

For an old historical target d, the consumed edition need only have been
available before the applicable study origin T; it need not have been
available on d. The five retained examples satisfy the stronger object-time
check against 23:59 on d−1. A retained object modification time establishes
an availability upper bound for those retained bytes; it does not prove
the first publication time or alone establish an institutional version.
Auxiliary index times are recorded separately from native numerical data.

## Existing local evidence and gaps

The executable audit distinguishes object inventory, retained index field
definitions, native message identities, independent decoding and complete
daily arithmetic. **Not inventoried** means unknown; it never means absent
from NOAA.

| Layer at the bounded snapshot | Result |
|---|---:|
| Required native objects with existing inventory or native evidence | 6,696 / 101,804 |
| Required objects without an archive inventory | 95,108 |
| Objects demonstrated absent from the archive | 0 |
| Fully validated native fields | 1,240 / 203,608 |
| Fully qualified native rolling days | 5 / 821 |
| Rolling days requiring native qualification | 816 |

The 6,696 object records correspond to 54 complete issue days: 50 study-issue
overlaps plus four additional older diagnostic issues. The 51st future issue,
2022-12-24, supplies history for 2022-12-26, after the latest historical
endpoint, and therefore does not count. This audit does not count the other
27 future targets at a study issue as additional rolling history.

Retained indexes cover 12 complete rolling days at the snapshot, with
additional partially completed index records. The other controller is
actively acquiring immutable receipts; its progress files and locks are
not used or modified. The exact index-object count is in the machine
assessment rather than treated as a permanent completion total.

All 1,240 reused native messages and their indexes were checked against their
retained SHA-256 identities and exact byte ranges. ecCodes independently
redecoded physical values, native provider/ensemble/valid times, land-layer
depth, units and point validity. Daily summaries were recomputed with a
second summation order, averaging members at each endpoint before forming
the daily quantity. All checks passed.

| Historical target | Rolling issue | Precipitation (mm) | Soil (m³/m³) |
|---|---|---:|---:|
| 2020-09-26 | 2020-09-24 | 0 | 0.0544838691 |
| 2020-09-30 | 2020-09-28 | 0 | 0.0518790304 |
| 2021-01-01 | 2020-12-30 | 0 | 0.2182499981 |
| 2021-01-02 | 2020-12-31 | 0.3345161290 | 0.2171209660 |
| 2021-01-24 | 2021-01-22 | 6.3177419355 | 0.2299919336 |

The first two dates reuse the completed Stage 1 overlap extraction; the next
two reuse the bounded January comparison; the last reuses only the first day
of the complete prior-cycle forecast pilot. All 31 members are present on
every listed day. These deliberately chosen technical examples are not an
estimate of hydrological forecast performance or a representative seasonal
sample.

## Acquisition and retention implications

Observed selected two-field ranges and indexes give a remaining source-body
estimate of approximately **18.90–27.53 GB**, with a median-based extrapolation
of **19.51 GB** (decimal units). It excludes retry charges, response receipts,
native-record CSVs and other retained metadata. The extrapolation uses actual
retained range lengths, not global GRIB file sizes or a hypothetical point
subset service. It is a feasibility estimate, not a new acquisition budget.

Without any reuse, the complete sequence would involve 305,412 requests:
one index and two exact-message ranges for each of 101,804 objects. The
read-only inventory identifies which existing index/native records can be
reused before allocating requests. Do not copy or lock the running campaign's
output, reset its counters, or make it acquire historical days under its
forecast-only configuration. A later historical collector needs its own
configuration, output, cumulative retry/byte ledger and immutable source
binding, while referring to already qualified immutable objects.

Retain one common physical daily series and compact source/coverage records.
Keep native response identities and enough retained source material to
reproduce the accepted numerical editions. Do not discard the source
evidence merely to reduce the much smaller model output. The source-storage
policy must distinguish reproducibility material from disposable inference
objects. Full-history acquisition should reserve the documented free-space
margin in addition to both this collector and the running forecast collector's
remaining retention needs. No timing promise follows from the body estimate.

## Finite next pilot and acceptance criteria

The extraction machinery already has five successful days. Another broad
download would add little until physical-support and source-edition decisions
are available. The prepared `finite_pilot.json` instead declares nine possible
additional targets: 2020-09-25, September 27–29, 2021-02-28, March 1, July 15,
December 31, and 2022-01-01. These cover the proposed splice, seasonal examples
and calendar boundaries. September 25 is pre-splice overlap only; it does not
move the proposed production boundary. Reuse matching immutable index
receipts from the existing controller if they arrive before pilot launch.

Before a pilot launch, record the fixed CFS/GEFS physical supports, accepted
edition/publication evidence, explicit historical d−2 interpretation and a
finite source-response/retention budget. Finalize the pilot dates by physical
and calendar reasons before examining any hydrological forecast scores.

For each day require all 31 members, both variables, four exact six-hour
precipitation intervals and the four soil right endpoints; correct issue,
cycle, native valid times and layer; finite physical values and a valid land
point; exact ranges and immutable parent/index identities; permitted
publication evidence; independent offline redecoding and arithmetic. Partial
days, interpolation, member replacement, nearest-date substitution and
unrecorded issue changes fail the declared recipe. Missing archive support
is a specific unresolved issue to investigate, not permission to alter the
predictor.

Compatibility analysis should describe precipitation occurrence/amount,
soil range and wetting/drying behavior, model or cohort changes, spatial
differences and discrepancies at the fixed splice. Five dry-biased examples
cannot establish seasonal compatibility. Do not force forecast means to
have the variance of realized weather or select a transformation using
assessment outcomes. Any correction relationship needs an eligible,
sufficiently broad pre-assessment sample and a separately specified rule.

The historical series passes only when every required day satisfies the
declared contract and source gates. The current result is **feasible access,
successful finite arithmetic, incomplete continuity and unresolved adoption**.

## Reproduction and retained outputs

The implementation is
[`qualify_weather_history_bridge.py`](../../scripts/qualify_weather_history_bridge.py),
with calendar, retained-source and independent arithmetic tests in
[`test_qualify_weather_history_bridge.py`](../../tests/python/test_qualify_weather_history_bridge.py).
It imports the established daily/native validators rather than introducing
a new physical aggregation rule. It has no network or fitting operation.

Run using the existing ecCodes environment, with a fresh external-runtime
output name:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python \
  scripts/qualify_weather_history_bridge.py \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/history_bridge_REPLAY \
  --redecode
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python \
  scripts/qualify_weather_history_bridge.py \
  --verify-snapshot /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/history_bridge_r03 \
  --redecode
python3 -m pytest -q tests/python/test_qualify_weather_history_bridge.py
```

Outputs include an exact compressed object/member/endpoint inventory,
per-day coverage, per-origin history requirements preserving study roles,
five reproduced daily summaries, measured range-cost extrapolation,
the finite follow-up pilot, and hashes binding configurations, all original
inventories, retained input tables, executed sources and produced reports.
The compressed index bindings retain the precise immutable receipt/payload
identities inspected during the snapshot. The `--verify-snapshot` mode checks
those fixed bindings and reproduces all five daily results without consuming
later controller outputs. A later inventory can legitimately
show more indexes as the separate controller progresses; it should be saved
as a new snapshot, preserving the preceding assessment.

Relevant preceding documents are the
[historical recipe recommendation](historical_weather_recipe_recommendation_20261207.md),
[native edition plan](cfs_native_edition_qualification_plan_20261208.md),
[prior-cycle qualification](gefs_prior_cycle_qualification_20261207.md), and
[recent-history model requirements](recent_history_bridge_requirements_20261207.md).
No loader, missing-observation algorithm, calibration protocol or article
results are modified by this source-preparation audit.
