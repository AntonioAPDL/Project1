# From source qualification to a common model-input release

**Plan only — 10 December 2026, Pacific.** Baseline: main commit
`34f16ffee1db4db5da581fea1e6f46aa704f253d`, merged through PR #42.
This is the forward plan for the next preparation phase. It reuses the
[completed execution record](physical_input_readiness_execution_20261210.md)
and existing source register; it does not replace frozen launch documents,
start requests, adopt sources, select statistical parameters or authorize fits.

The intended result is **a source-qualified, version-aware physical input
release, checked through all nine model input readers**. Within each origin,
all methods use the same eligible physical release and feature definitions,
while consuming their declared response channels: gauge alone for U, and gauge
plus products for M. Across origins, historical product editions may legitimately differ according to the
model version and information available at that origin. A common release does
not mean using the latest retrospective edition at every earlier cutoff.

## 1. Current evidence and what remains

| Input or component | Completed evidence to reuse | Remaining requirement |
|---|---|---|
| Future precipitation and soil | All 51 GEFS mean/control candidates; 22,848 unique native fields; independent numerical composition proof | Physical/source cohort, numerical edition and publication eligibility; accepted real-data reader release |
| Gauge verification | 729 distinct UTC dates, 721 numerical days, 1,414/1,428 numerical origin-target pairs; independent Decimal replay | Adopt an observation-quality rule and common comparison masks; retain unavailable dates |
| Gauge training history | Three diagnostic months, native quality encodings and UTC integration checks | Accepted historical editions, publication endpoints, quality policy and complete costed history |
| Older precipitation/soil | NLDAS conversion evidence and scoped owner amendment; separate CFS physical/edition investigation | Fixed spatial interpretation, correct quantities, candidate membership, edition and publication evidence |
| Recent historical weather | Defined rolling GEFS d−2 recipe and metadata dependencies | Source-qualified metadata/native preparation and complete required daily support |
| River geography | Retained 81-cell atlas and independently verified indexed gauge point | Full upstream basin; physically justified GloFAS support and actual production static-grid correspondence |
| NWM | Version chronology, retained scalar/native evidence and small version-specific metadata candidates | Production-network reach association, scalar-archive attribution and edition/publication evidence |
| Nine model readers | Existing preparation interfaces and three day-T no-fit fixtures | One actual qualified origin, then incremental qualification across all 51 |

The current handoff is
`physical_input_readiness_20261210_r01/preparation_handoff_r01/readiness.json`
under `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`.
Its status remains `PREPARATION_PROGRESS_SOURCE_RELEASE_HELD`.

At **14:24 Pacific on December 10**, the independent older full-member index
inventory was running: **143,360/173,600 tasks**, 40 complete-origin inventories,
one quarantine and 30,240 remaining tasks. Its metadata continuation was waiting,
with zero new requests. These are dated observations, not current guarantees.
The completed 51-origin mean/control numerical proof does not depend on finishing
that older all-member inventory. Its historical metadata continuation does retain
the already agreed dependency and ownership rules.

## 2. Requirements that remain fixed

- History starts **1993-01-01**; retain all **51 origins** and their roles:
  **21 calibration / 3 separation / 23 assessment / 4 illustration**.
- The information deadline is **T23:59 UTC**; forecast targets are T+1…T+28.
  Keep initialization, valid interval, publication bound and local retrieval
  time as separate fields. Forecast versions follow the issue cycle, not a
  later target date that crosses a model implementation date.
- Keep calendar states through T. Mask each unavailable response by source;
  do not move an older value onto T. A complete observed UTC gauge day T closes
  after the agreed deadline. Weather needed at T also requires its own eligible
  source; an already issued weather forecast and a later observation differ.
- Future weather uses the agreed previous-day 00 UTC GEFS representation,
  `(30 * perturbed_mean + control) / 31`, through f720. It does not reconstruct
  member paths or certify every member's participation.
- Preserve the fixed regional weather definition. A previously tested NLDAS
  point-access query is not proof that its spatial support matches that rule.
  A substantive change of physical spatial definition needs an explicit decision.
- Preserve version-matched NWM histories and actual issue/version/lead labels
  for historical forecast fills, including the four approved earlier-issued
  exceptions. Do not substitute a convenient uniform retrospective version.
- All nine N/AL/exAL × U–T1/M–T0/M–T1 mappings retain direct regression plus
  transfer, direct regression in M–T0, separately configurable near-static
  direct coefficients and recursive quantile forecast evolution.
- Keep the article, reference fits, original bundles and protected objects
  unchanged. Parameter selection and replacement fitting are later stages;
  full-data replacement fits still require the owner's separate approval.

Use distinct conclusions for **numerical extraction**, **physical support**,
**consumed edition**, **publication eligibility**, **input mapping**, and
**production-method readiness**. Passing one does not imply the others.

## 3. Recommended order and dependencies

| Stage | Work | Exit criterion |
|---|---|---|
| A | Freeze the evidence index and prepare the next finite requests | Exact missing facts, reused evidence, bounds, authority and stopping dispositions are reviewable |
| B | Obtain the indexed-point full basin; investigate NWM production mapping in parallel | Supported current basin/river interpretation and explicitly scoped product correspondence |
| C | Adjudicate historical weather/gauge cohorts and their availability | An accepted source recipe, or a finite documented unresolved choice |
| D | Fix verification masks and qualify an efficient history acquisition route | Observation rule and actual request/storage cost are known before scale-up |
| E | Acquire shared source/version chunks for the earliest origin | Complete eligible physical history and future inputs, with independent replay |
| F | Map that origin through all nine readers without inference | Nine matching, source-qualified input mappings; production fitting remains disabled |
| G | Add boundary origins, then all 51 origin views | 459 input mappings, not 459 fits; qualified origins and held origins remain distinct |
| H | Independent release review and calibration-protocol handoff | Accepted input release, reproducible manifests and a concrete later decision package |

B, C, mask research and offline preparation can proceed while the old inventory
runs. Native history expansion waits for its own accepted recipe and cost, not
automatically for every other origin. Release one origin only when that origin's
dependencies pass; do not wait unnecessarily for the entire 821-day bridge.

## 4. Stage A: one evidence register and finite work packages

Extend the existing **22-group** source/cohort register and 102 hydrological
source-origin rows. The 408 hydrological edition/publication requirements are
cohort instances, not 408 independent provider investigations. Record:

`source/product → quantity → spatial rule → native interval/operator → edition
→ processing/revisions → candidate object membership → publication upper bound
→ origins covered → evidence identity → disposition/reason`.

Preserve earlier PASS/HOLD conclusions with their original scope and date.
Read the verified NLDAS amendment as a versioned policy overlay; do not rewrite
the original contract or present its legacy rejection counts as an evaluation
under the amended criterion. Introduce a narrow versioned consumer when building
the production input gate, reusing existing rules rather than another generic
readiness framework. Test both permitted and out-of-scope cases.

For every new acquisition, bind exact request bytes/selectors, source and plan
hashes, expiry, output location, attempts, response/retained limits and independent
replay. Include asynchronous submission, polls and returned files if applicable.
Old failed attempts remain spent. A further attempt needs a reviewed disposition
explaining a new question or changed evidence, preconditions or method; preserve
all prior attempts and cumulative costs.
Keep software/document research separate from scientific-data acquisitions.

## 5. Stage B: full basin, GloFAS support and NWM mapping

### B1. One indexed-point split request

Reuse the verified point `[-122.07206598651383, 37.04449687040729]`, COMID
`17682474`, reachcode `18060015000026`, station linkage, old unsplit basin,
local-only split response and retained process schema. Preserve the 37.233 m
provided-to-indexed displacement and measure discrepancy as diagnostics.

The justified next request is one POST to:
`https://api.water.usgs.gov/nldi/pygeoapi/processes/nldi-splitcatchment/execution?f=json`

```json
{"inputs":[
  {"id":"lat","type":"text/plain","value":"37.04449687040729"},
  {"id":"lon","type":"text/plain","value":"-122.07206598651383"},
  {"id":"upstream","type":"text/plain","value":"true"},
  {"id":"simplified","type":"text/plain","value":"false"}
]}
```

Do not repeat the broken NWIS wrapper GET or the earlier raw-coordinate POST.
The USGS process documentation describes full upstream output, while the
official client example supplies the complete input array. The shorter overview
example omits `simplified`; the retained process schema takes precedence.
([Process semantics](https://api.water.usgs.gov/docs/nldi-pygeoapi/splitcatchment/),
[client payload and geometric caveats](https://doi-usgs.github.io/hydrogeofetch/reference/get_split_catchment.html).)

Propose one attempt, 1 MiB response body, 16 KiB headers and 120 seconds,
subject to fresh admission. A possible retained sublimit is 448 KiB, including
a complete gzip, ledger and final receipt, inside the existing remaining
geography allocation. Check actual remaining bytes before choosing the gzip
limit. Do not duplicate a large geometry export when it can be read from the
immutable compressed response. No redirects, retries, asynchronous follow-up
or alternative endpoint are implicit.

**Qualification:** preserve the full native response before interpretation.
Identify semantic `catchment`, `splitCatchment` and `drainageBasin` outputs
from native IDs/schema, never their feature order;
HTTP 200 or a local split alone is insufficient. Verify coordinate reference,
finite valid geometry, expected local `catchmentID = 17682474` and upstream support beyond it.
Allow valid multipolygons; component count alone is not a scientific rejection.

For compatible same-edition geometry, independently check
`D = (U minus C) union S`, where U is unsplit upstream support, C the local
catchment, S its upstream split and D the full basin. Check S within C and D;
report both directional differences, holes, parts, outlet association and
geodesic versus gauge-centred projected areas. Establish precision tolerances
from the actual coordinate encodings. If editions cannot be matched, label the
decomposition comparison diagnostic rather than asserting exact identity.
Do not repair polygons automatically or invent area/distance acceptance cutoffs.

Test wrong coordinate order, raw-point substitution, omitted inputs, wrong
native types, duplicate/missing roles, local-only responses, wrong catchment,
invalid geometry, legitimate multipart output, inconsistent decomposition,
HTTP/framing/expiry/retention failures and unsettled accounting. The actual
response replay must not call the producer's geometry assessment.

**Stop:** a local-only or failed response is retained and held. Investigate the
specific new discrepancy before another request; do not create a retry loop or
send a provider message without the separate instruction to contact them.

### B2. Reassess GloFAS using retained fields

Overlay the qualified basin/current mainstem on all retained candidates, their
routing, upstream areas and missing support. Preserve the frozen candidate rule
and any justified search extent. The 98.72 km² frozen cell and 295.90 km² west
cell are evidence, not a selection rule. Compare omitted/extra drainage and
mainstem/confluence consistency; unresolved native missing cells must not become
assumed ocean or noncontributing land. Obtain only specifically missing static
context if the retained 9×9 window cannot answer a documented routing question.

Separately bind the static-map numerical edition to the actual production
forecast/retrospective cohort. Reuse documentary pre-v4 applicability, but do
not mistake it for proof of the exact consumed map. Resolve the December 14,
2022, 00 UTC release-cycle ambiguity using actual provider evidence; a date-only
release notice cannot choose that cycle.

### B3. Small NWM metadata before national archives

Start with the published v2.1.6 gauge crosswalk and pinned extraction code in the
[targeted metadata review](nwm_targeted_metadata_options_20261210.md). Retrieve
only a prospectively bounded exact artifact after confirming its file identity.
Check USGS ID formatting, unique gauge mapping, coordinate/units, model patch,
parent lineage and the code's exclusion of blank-gauge reaches.

The approximately 1.1 MB crosswalk may answer the gauged-reach question; it
cannot alone identify the nongauged forecast reach or certify earlier patches.
Establish both `17682474` and `17684066`, their relevant connecting links and
the native feature selection used for the scalar archive. Reuse original
download selectors/notebooks and bounded Feather/native reads; do not unpickle
an entire archive for a small metadata question. Use qualified standalone
variables, indexed subsets or a provider-supplied extract before a 4.49 GB file.

Qualify v2.0, v2.1 and patch applicability separately; one later v2.1.6 mapping
must not promote all six v2.0 and 45 v2.1 origins. The contextual v3 geometry and
the OPeNDAP dataset with conflicting provenance remain contextual. Source
edition/publication and archive reach attribution are distinct exit criteria.

For both hydrological products, qualify the native statistic and complete UTC
support on the physical discharge scale before applying the declared model
transformation. Do not inherit date-only or partial-day bins automatically.
Verify full UTC coverage for all common days 1–8 before promising an eight-day
comparison. Independently document the actual maximum complete NWM horizon;
distinguish structural horizon limits from missing archive records.

## 6. Stage C: decide historical sources with proportionate evidence

### C1. Weather source decision

Evaluate NLDAS and CFS as distinct candidates against the fixed physical rule.
Reuse all qualified units, time operators and retained samples:

| Candidate | Exact physical requirement | Principal remaining evidence |
|---|---|---|
| NLDAS hourly FORA `Rainf` | Confirmed hourly amounts: kg/m² = mm; sum nonoverlapping intervals, without a 3,600 rate multiplier | Appropriate fixed spatial support, corresponding historical numerical cohort and publication bound |
| NLDAS hourly NOAH `SoilM_0_10cm` | Total 0–10 cm layer water; confirmed kg/m² divided by 100; four stated UTC endpoints | Same spatial/cohort requirements; distinguish total from liquid-only water |
| CFS PRATE | Native statistical intervals and cumulative-average conventions determine the four six-hour integrals | Source/export membership, corrections, numerical cohort and release bound |
| CFS SOILM1 | Qualified depth, water phase, units, spatial support and four endpoints | Early-field definition and parent/export lineage, plus edition/release evidence |

Conversions above apply to the confirmed fields, not every similarly named
variable. Preserve native values and bounds. Four soil endpoints are a defined
sampling operator, not a continuously observed daily mean. Never relabel monthly
or climatological products as hourly inputs.

The NLDAS amendment permits provider-supported equivalence for the fixed older
prefix **1993-01-01–2020-09-25** and these two hourly quantities only. Original
GRIB recovery is closed, not an outstanding dependency. Existing point-access
success does not establish regional equivalence. For CFS, close the existing
three-cohort × two-variable cells, including the January–March 2011 transition
and exact parent/export processing. Reuse earlier transition messages rather
than downloading them again without a new question.

The relevant publication test for an old cohort is whether its consumed edition
was available before the earliest origin using it—potentially January 23, 2021—
not whether every 1993 value had been published in 1993. A provider-backed
cohort statement, processing/revision record and candidate-file membership may
qualify thousands of dates. Daily historical checksums or an old executable are
not universal requirements. Current timestamps or absence of one known rerun
are useful observations, but insufficient alone to identify the edition.

Represent target days and supporting native timestamps explicitly. September
25 requires precipitation ending and soil sampled at **September 26, 00 UTC**.
The proposed recipe treats this as closing support for the final daily target,
not another historical target day. Verify and state that interpretation in the
versioned policy consumer before acquisition; resolve any actual native-time
scope conflict instead of silently omitting the endpoint or extending a day.

**Decision:** if one route passes, qualify its small complete-day and source-seam
pilot. If both pass, prefer stronger physical/provenance support and simpler
processing before examining discharge-model performance. Examine an eligible
overlap, if available, for timing, seasonal levels, variability and soil wetting/
drying. Different products need not be numerically identical. An overlap outside
the approved prefix needs its own declared diagnostic role; it is not an implicit
extension of training adoption. Any learned adjustment belongs to a separately
specified earlier-data-only calibration rule.

If neither route passes after a finite evidence review, report the exact missing
cohort claim and stop that branch. Present concrete options: a qualified narrower
scope with remaining origins visibly held; a physically compatible archive; or
an explicitly different retrospective-edition assumption requiring an owner
decision. Do not repeat unavailable recovery requests or silently weaken the
agreed historical-availability requirement. Reuse pending provider requests;
new external messages still need explicit instruction.

### C2. Gauge training and verification are separate

Later approved/revised observations can be candidate verification outcomes.
They do not prove the gauge values available to an earlier training fit. Seek
cohort-level release/revision/approval evidence for settled history and a
defensible source-specific endpoint for recent observations. Preserve states
through T with unavailable response masks; do not substitute finalized recent
values merely because they can be downloaded now.

Qualify the quantity and publication policy of each hydrological historical
segment as well. Preserve actual model versions and labelled forecast-derived
gap fills. A new network mapping does not close these edition/publication cells.

## 7. Stage D: observation masks and efficient acquisition pilots

### D1. Fix outcome eligibility before model comparisons

Keep the existing strict numerical rule as the preparation baseline: actual UTC
midnight endpoints and no interval longer than one hour. Eight unavailable days
remain masked; recovering all eight is not a prerequisite for useful evaluation.
Three missing-midnight brackets are 30 minutes; the October bracket is 75 minutes.
An interpolation sensitivity would require its own prospective operator and
checks; it must not overwrite the current results.

Resolve official meanings of the opaque `REVISED` and `ESTIMATED` labels before
adopting a primary quality policy. Revision is not automatically poor quality.
Retain numerical and quality masks separately. The present conservative candidate
has 718 dates/1,408 pairs and is not yet adopted. Produce one common mask per
comparison, origin, lead and target date, including required native forecast
support. Report denominators by study role, horizon and predeclared season.
Model-specific failures must be reported separately, not hidden by favourable
model-specific observation subsets.

The fixed role calendar places the last calibration origin at November 19, 2021
(targets through December 17), and first assessment origin at January 18, 2022
(targets from January 19). Verify this separation mechanically. Separation and
illustration are scoring roles, not instructions to delete otherwise eligible
historical observations from later training. Overlapping 28-day forecasts at
roughly 15-day origins are dependent; 1,428 pairs are not independent replicates.
Defer dependence-aware uncertainty comparisons to the calibration/evaluation
protocol rather than invent an independent-sample precision claim now.

### D2. Qualify batching before committing to 30 years

Tiny final tables do not imply cheap retrieval. The current NLDAS per-granule
route needs **28 requests/day**. The 10,130-day older prefix would need **283,640
native GETs** before metadata or carry-in; four retained subsets imply a naive
body estimate around 10.07 GB. This is a feasibility warning, not an ETA.

First qualify a documented multi-time point/regional representation, such as
the identified Giovanni route: one complete UTC day against the per-granule
reference, then one bounded month only if exact hourly/end-point values,
missingness, support, units and source lineage agree. Actual Giovanni extraction
is unproven. For 333 months, two successful variable-month queries would imply
about 666 primary queries, plus actual service operations. Do not replace hourly
values with monthly means to obtain that reduction.

CFS already supports small time-range/regional GDEX subset jobs. Qualify one
month before larger chunks, preserving all interval metadata and source cohorts.
The older prefix requires about 81,040 selected target messages before extra
support records. Existing tiny exports do not establish year-sized job limits
or whole-history throughput. Price submissions, finite polls, file lists, all
outputs and any processing/regridding, not just the final point CSV. Do not
reopen the closed THREDDS route as an automatic fallback.

For gauge history, reuse the 361-month/10,979-day union proposal and actual
compression scenarios. Store existing native chunks once. A partial month needs
an explicit subwindow extraction, not a redundant full-month download. Test
bounded splitting if the 10,000-feature page limit is exceeded; do not add
unbounded pagination. Compare shared midnight values and metadata before
joining chunks. Keep verification and historical-training vintage roles separate.

### D3. Resolve feature support before declaring recipes available

The maximum current antecedent recipe needs **December 4–31, 1992 precipitation**.
The NLDAS amendment does not cover that carry-in. Acquire only the dependency of
a selected/qualified recipe; do not infer an equal soil requirement. Preferred
routes are separately qualified carry-in, or marking that recipe unavailable
until resolved. An explicit warm-up/initial-state alternative is a separate
model-support decision, not silent zero filling or a shorter initial window.
Keep the January 1993 state calendar and document any changed likelihood support.
The existing configurable `zero_before_start` option is not permission to select
that scientific assumption automatically.

## 8. Stage E: one complete source-qualified origin

Use **2021-01-23** first: it is the earliest registered origin, exercises the
full 1993 prefix and has the smaller recent-weather dependency. If another
origin is technically prepared first, label it an additional pilot; do not
claim the earliest origin or all 51 are qualified.

Prepare the first-origin rolling-weather dependency: **120 target/issue pairs,
960 mean/control parents**, before reuse. Historical weather day d uses the
agreed d−2 issue and actual intervals/endpoints. Future day T+h uses the agreed
T−1 issue, with lead increasing with h. Preserve that difference explicitly.
The full later bridge is **821 pairs / 6,568 parents / 13,136 fields** before
reuse, not the older 173,600 index tasks. The maximum-nine-parent metadata
continuation is a cost/interface sample, not completion of the 960 parents.

After the accepted recipe and actual acquisition pilot, issue a complete budget
and acquire immutable shared source/version chunks incrementally. Store physical
daily values once per numerical cohort, not once per origin or model. Preserve
multiple legitimate editions as separate keyed rows/chunks. Each origin view
selects its eligible versions and exact native support by reference.

Minimum manifest: origin/role/deadline, source and edition IDs, native interval,
publication upper bound, original units, conversion/operator, spatial rule,
quality/missingness masks, exact source identities, transformations and feature
dependencies. Never use the verification table to populate the training view.

Independently replay dates, units, interval partition, native missing values,
soil endpoints, mean/control arithmetic, historical/future seam and an actual
current-reader readback. Physical input gaps must be held or handled by an
explicitly qualified rule; finite weather values must not be invented. A
complete metadata index or successful RDS write is not source qualification.

## 9. Stages F–G: nine no-fit mappings, then 51 origin views

Use existing [shared inputs](../../R/calibration/shared_inputs_v2.R),
[model-input mapping](../../R/calibration/shared_model_inputs.R) and qualified
mean/product readers. Preserve `preparation_only`, `fit_inputs_ready = FALSE`
and `fitting_authorized = FALSE` until their distinct later gates pass. Existing
synthetic-only fitting wrappers must not be repurposed as real-data validation
by flipping a flag. No filter optimization, posterior iteration or predictive
simulation is needed to qualify input mapping.

| Check | Required evidence |
|---|---|
| Calendar | Exact 1993…T states and T+1…T+28 targets; no shifted source dates or silently removed T |
| Physical identities | Same source, edition, units, spatial support and source ordering across all nine mappings |
| Missing responses | Source-specific NA values and matching masks; unavailable data never replaced by another source |
| Forecast support | Complete native interval support; documented complete NWM horizon, with structural absence distinguished from missing archive records |
| Features | Physical mean before nonlinear transformation; historical-only scaling; exact lag/interaction/carry-in definitions |
| State layout | Dimensions derived from the declared layout; correctly named direct and transfer blocks in readout/evolution matrices |
| Variants | Direct regression retained in M–T0 while only forecast transfer is removed; agreed timing and recursive quantile innovations preserved |
| Refusal cases | Changed source hash, unsupported edition, invalid units, unavailable required date, wrong role or unresolved qualification causes a scoped refusal |
| Reproduction | Independent readback and explicitly bound source environment; relocation to main tested without editing historical receipts |

If a mapper requires numerical configuration fields, use labelled unselected
probe values from existing fixtures; do not treat them as selected λ, discounts,
c or epsilon. Verify the feature catalogue's available recipes and dependencies
without choosing the best predictive specification.

Measure runtime and peak memory for the first real mapping. Process models and
origins serially initially, release temporary objects and save compact checks;
do not serialize 459 full design/state arrays. Cache by physical cohort identity,
origin information view, masks, feature recipe, carry-in and scaling period.

Next add existing origins around the NWM and GloFAS issue-version boundaries,
including the unresolved December 14 cycle, plus contrasting seasons and the
latest origin. Only then expand to all **51 × 9 = 459 no-fit mappings**. Every
origin remains individually PASS or held; no automatic role reassignment,
omission, interpolation or source substitution. Reuse prior tests and rerun
only checks affected by new code, data or assumptions; do not repeat the earlier
small model-fitting suites for an input-only change.

## 10. Resources, monitoring and safe recovery

The old four-root 64 MiB allocation and separate 32 MiB preparation allocation
remain a counted 96 MiB aggregate, with the unchanged 4 GiB candidate cap and
physical reserve. They are not full-history authority. Before any new work,
remeasure logical bytes, allocated blocks, free space and outstanding writer
obligations. Preserve the older inventory's full reserved obligation until
actual settlement, not merely its reported percentage.

Every package needs request counts, native/metadata bytes, worst-case failure
charges, retained and temporary peak bytes, compression, logs/receipts, wall
time, worker count, and—after the first pilot—an empirically based ETA range.
Use one new HTTP worker and the existing shared lock by default. Any changed
allocation/authority must be prospective and versioned; do not reset counters,
expiry or source hashes in an executed packet. Group many small native records
into immutable indexed archives only if per-response identities and exact raw
bytes remain recoverable. Do not retain only lossy derived point values.

Keep existing controllers and frozen worktrees. The metadata continuation has
**December 11, 08:00 Pacific review** and **12:00 Pacific expiry**; it must not
start another child at or after review. If older settlement has not occurred,
record the finite held result rather than reset its clock. The older inventory
has its own structural/service/resource stops; do not assign it the waiter's
deadline. Quarantined tasks remain individually identified at settlement.

While those jobs run, perform offline geometry tests, source-cohort adjudication,
quality research, release-schema work and cost design. Newly admitted independent
diagnostics may run only within actual service/resource/ownership constraints.
Do not silently bypass the historical metadata waiter's agreed priority.

Before an overnight package: qualify its finite scope; start only admitted tasks;
save settled costs and progress durably; stop on errors, unexpected schema,
resource refusal or deadline. The next review reports accepted/held scopes,
completed/remaining counts and a conditional Pacific-time ETA. A future resume
requires a new concrete disposition, not an automatic restart. No new generic
supervisor is needed.

## 11. Release record, decisions and completion criteria

Keep one versioned release manifest linked to native chunk indices, compact
physical tables, 51 per-origin views and one nine-model check table. Extend
the existing handoff/register; do not create competing status systems. Include
source/environment identities, quantitative tolerances, exact masks, actual
costs, independent replay, protected-object preservation and unresolved items.
Keep private credentials, raw mail and tokenized links outside Git.

| Decision | Recommended treatment | When it becomes necessary |
|---|---|---|
| Gauge quality rule | Retain strict numerical availability; interpret official qualifiers before adopting a primary quality mask | Before comparative scoring or calibration |
| NLDAS versus CFS | Choose the physically supported, historically eligible and feasible recipe before discharge-model scores | After cohort and small service pilots |
| Changed spatial rule or retrospective assumption | Preserve current requirements; present the concrete scientific alternative | Only if evidence shows the agreed recipe cannot be supported |
| Pre-1993 carry-in/initialization | Qualify the actual selected dependency or leave that recipe unavailable | Before declaring antecedent designs ready |
| λ, variables, discounts, c, epsilon | Keep configurable; prepare the calibration protocol separately | After accepted inputs and production-method checks |
| Full-data replacement fits | Separate named owner approval remains required | Final step before the expensive launch |

This phase is complete when the required source cohorts are accepted, the
observation policy is recorded, actual acquisition costs are settled, all
registered origin views are individually accounted for and nine input mappings
and replays pass per released origin. All-51 readiness requires all 459 mappings
to pass; remaining held origins prevent that claim. Input acceptance still does
not establish VB posterior
accuracy, convergence or comparative forecasting skill; those belong to the
separate method/calibration/evaluation stages.

Integrate implementation later through an isolated worktree: review only the
affected changes, preserve the article/reference objects and user-owned dirty
files, commit/push, inspect the exact PR head and merge normally. Keep execution
results separate from prospective plans and retain frozen paths used by live
or reproducible authorities.

## 12. Statistical rationale and source references

Chronologically valid input views and multi-step rolling-origin assessment are
consistent with [Hyndman and Athanasopoulos, *Forecasting: Principles and Practice*,
section 5.10](https://otexts.com/fpp3/toolbox.html).
Shared observations, declared denominators and later proper-score/calibration
diagnostics support fair comparison. Distributional calibration and sharpness
remain empirical properties to examine after fitting, rather than conclusions
from data-ingestion tests; see [Gneiting, Balabdaoui and Raftery (2007)](https://doi.org/10.1111/j.1467-9868.2007.00587.x).
These principles motivate the separation of preparation, selection and final
assessment; they do not prescribe arbitrary geography or publication thresholds.

Primary and repository references:

- [USGS split semantics](https://api.water.usgs.gov/docs/nldi-pygeoapi/splitcatchment/)
  and [USGS client examples](https://doi-usgs.github.io/hydrogeofetch/reference/get_split_catchment.html).
- [NASA NLDAS README](https://hydro1.gesdisc.eosdis.nasa.gov/data/NLDAS/NLDAS2_README.pdf),
  [scoped provider/owner decision](nldas_provider_response_assessment_20261210.md)
  and [physical operator requirements](nldas_gefs_point_comparison_requirements_20261207.md).
- [CFS cohort assessment](cfs_historical_edition_assessment_20261208.md),
  [source edition register](source_edition_evidence_20261209.md) and
  [NWM targeted metadata options](nwm_targeted_metadata_options_20261210.md).
- [Verification masks and exact gaps](verification_gauge_qualification_notes_20261210.md),
  [nine-model mean-weather reader](shared_mean_weather_20261209.md) and
  [feature preflight](feature_preflight_guide_20261209.md).

This plan's read-only audit and primary-document review were performed on
December 10, 2026. No scientific source request, new collection job, fit or
article modification was launched while preparing it.
