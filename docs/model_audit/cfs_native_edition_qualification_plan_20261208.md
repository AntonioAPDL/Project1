# CFS native data and historical edition qualification plan

Date: 8 December 2026, America/Los_Angeles.
Repository baseline: 1c776fcd0bf43089c7c3e3324dc1fadee3954ee7.
Status: implemented and investigated to the finite access stops described in
the [execution and assessment](cfs_native_qualification_execution_20261208.md).
The user authorized execution of this qualification stage and its documented
bounded decisions. No hydrological model fitting or article replacement is
included. Real CFS numerical qualification remains incomplete.

## 1 Decision and scope

Determine whether Climate Forecast System (CFS) historical precipitation and
soil moisture can support the proposed study with defensible physical
definitions, identifiable numerical editions, information available at the
study origins and an efficient reproducible acquisition route. The immediate
decision is whether to invest in complete historical qualification. Production
adoption requires a separate complete input release and agreement on its
remaining assumptions.

The recommended sequence is access and edition investigation, four native
field probes, two complete UTC days, and then only the transition or winter
checks that resolve a specific question. This reduces unnecessary acquisition
and exposes an unsuitable route before multidecadal retrieval.

The plan follows the completed
[Stage 1 execution and assessment](stage1_weather_source_qualification_execution_20261207.md)
and connects to the later
[input qualification and fitting sequence](weather_comparison_to_refit_plan_20261207.md).
It does not select features, lambda, discounts, priors, c or epsilon; fit
hydrological models; replace reference inputs/results; or edit the article.

## 2 Established results and changes to the previous plan

| Established result | Consequence |
|---|---|
| The previous investigation and publication checks passed 400 distinct tests across their suites | Reuse the verified components; new CFS behavior needs its own tests |
| Two GEFS days have complete native extraction and independent offline replay | Reuse their retained data and identities, without another GEFS download |
| Both GEFS examples have zero precipitation in every member | They cannot establish wet-event compatibility or positive-rate conversion |
| CFS institutional metadata advertises native 0–0.1 m volumetric soil moisture and suitable precipitation families in both historical streams | Physical feasibility is promising; actual field/product/grid mapping and values remain unqualified |
| All nine CFS parameter, level and product tables were recovered | Reuse them rather than repeat their 21 requests over 17 distinct URLs |
| No working CFS point subset, message index or native file route has been demonstrated | Establish actual access before promising a two-day extraction or full-history cost |
| ERA5 metadata access returned HTTP429 twice on the NCAR THREDDS host | A CFS label must not reset that host's service history or bypass its throttling |
| Current transport identity hashes the entire task, including labels and caps | Add stable transport identities for the new CFS policy; cap amendments must retain earlier attempts |
| A published closeout can reproduce its results while verifying saved originals of two named planning documents | Preserve this narrow distinction without relaxing data, source or article checks |

The next plan adds the linked CFSR selected-hourly collection as an access
candidate. Its parent page describes hourly combinations of analyses and short
forecasts, but its exact required variable/level combinations and extraction
route still need qualification.
[NCAR CFSR selected hourly series](https://gdex.ucar.edu/datasets/d093001/).

Neither matching an institution nor matching a nominal soil depth establishes
equivalent weather values. Conversely, a well-defined combination of CFS
history and issued GEFS covariates can be investigated without assuming their
land physics or biases are identical.

## 3 Study definitions to preserve

The common historical start remains 1993-01-01. The registered 51 origins keep
their current roles: 21 calibration, three separation, 23 assessment and four
illustrations. The earliest origin is 2021-01-23, with an information deadline
of 23:59 UTC. Original-NLDAS recovery requirements remain unchanged; qualifying
CFS does not mean original NLDAS has been recovered.

For finite coverage accounting, investigate the candidate older prefix
1993-01-01 through 2020-09-25: 10,130 daily targets, comprising 6,574 through
2010-12-31 and 3,556 thereafter. These counts do not approve September 25 as the
final CFS-to-GEFS boundary. Include any required preceding precipitation
initializations and the September 26 midnight soil dependency.

Daily-construction dependencies are separate from the antecedent covariates
that later lagged features may require. Record available pre-1993 coverage
without choosing lags or filling missing values. The later input release must
support the agreed lags while preserving the common model start.

Historical GEFS retains the candidate d−2 00 UTC initialization for target
day d. Future targets T+1 through T+28 retain one fixed T−1 00 UTC issue and
arithmetic means of all 31 members. Later leads from one 28-day issue cannot
replace a history of rolling short-lead forecasts.

Source-qualification examples are not extra hydrological calibration origins.
Do not use assessment discharge outcomes or assessment weather realizations
to select cells, source transformations, historical boundaries or empirical
adjustments. Technical examples deliberately selected for calendar boundaries
or nonzero values cannot be presented as representative forecast evaluation.

## 4 Questions and evidence required

| Question | Required evidence | Decision affected |
|---|---|---|
| Which product supplies each variable? | Collection, stream, parent object, parameter/local tables, layer, model/process and analysis/forecast identity | Product admissibility |
| Can a small extraction be made? | Actual linked service or index, exact constraints/ranges, expected dimensions and measured response | Access feasibility |
| Which numerical edition is retained? | Identifiable parent/version or institutional cohort, revision trail, checksum where available and transformations | Historical eligibility |
| Was that edition available by the origin? | Evidence-supported availability upper bound, preserving time precision and timezone uncertainty | Origin eligibility |
| What does precipitation represent? | Total surface water-equivalent amount or mean rate, exact statistical interval and accumulation reference | Daily integration |
| What does soil moisture represent? | Total versus liquid-only water, native 0–0.1 m layer, units, instantaneous or averaged state | Physical compatibility |
| Are the spatial supports consistent? | Separate actual grids, coordinates, masks and geometric cell rules for precipitation and soil | Covariate interpretation |
| Are both streams processed consistently? | Analysis/short-forecast choices, leads, product operator and grid mappings on each side | Historical recipe |
| What happens at transitions? | January 2011, March/April 2011 and relevant July 2013 native mappings, not labels alone | Seam qualification |
| Does extraction reproduce native values? | Independent selected-value checks, known-answer arithmetic and full offline replay | Numerical integrity |
| Is positive precipitation validated? | At least one real nonzero interval through each selected stream/processing path, or an explicit unresolved result | Converter qualification |
| Is CFS comparable with GEFS? | Matched quantities, dates and known lead/support differences, with eligible editions identified | Scientific assumptions |
| What would complete history cost? | Measured request sizes, native field frequency, deduplicated objects and calendar inventory | Acquisition decision |
| What cannot yet be concluded? | Separate sample, full-history and adoption states | Honest next action |

## 5 Stages and advancement rules

| Stage | Work | Required outcome before advancing |
|---|---|---|
| A Preserve and specify | Record revisions, working-tree changes, protected identities, question list and proposed source contract | Fixed baseline; existing work remains intact |
| B Qualify access and editions | Reuse source tables; inspect a bounded set of linked catalogues, parent objects and release evidence | A specific route and interpretation, or a documented stop |
| C Prepare and test | Build the new CFS field crosswalk, transport policy, decoder and independent fixtures | Mandatory offline tests pass before derived real daily values |
| D Probe four native fields | One precipitation and one soil field from each selected stream | Actual headers, cell, masks, interval and extraction cost checked |
| E Qualify two complete UTC days | Expand only after D to the fixed two-day manifest | Complete interval/endpoint coverage and offline reproduction |
| F Resolve conditional questions | Positive precipitation, leap day, transitions or a specific edition record | One finite extension per named question; no automatic archive expansion |
| G Compare and assess | Examine eligible/diagnostic values separately and assess source assumptions | A reviewable candidate recommendation, alternative and limits |
| H Cost complete qualification | Inventory the proposed history and its dependencies; estimate complete retrieval/retention | A separately reviewable acquisition plan, not a full-history download |

Edition and numerical work are related but distinct. If current native bytes
have unresolved historical identity, a small diagnostic extraction can still
test the decoder. Those values cannot enter an eligible historical comparison
or production release merely because the numerical tests pass.

## 6 Finite source and access investigation

### 6.1 Reuse before requesting

Bind the previous execution JSON, the eight institutional-page captures, the
nine parameter/level/product fragments and the native GEFS receipts by their
retained hashes. Treat the final linked-table review as the refinement of the
earlier HTML-shell review; do not repeat its superseded unknown-depth finding.

The previous runtime root is
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/stage1_weather_qualification_20261207_r01.
Its evidence_analysis/cfs_review.json and cfs_fragment_review.json identify
the exact sources and retained responses. These remain immutable evidence.

### 6.2 Registered candidate routes

| Route | Why investigate | What remains unknown |
|---|---|---|
| [NCEI CFSR time-series catalogue](https://www.ncei.noaa.gov/thredds/catalog/model-cfs_reanl_ts/catalog.html) | Previously linked institutional holdings for the early stream | Current availability, child files, subset/index services and editions |
| [NCEI operational-analysis time-series catalogue](https://www.ncei.noaa.gov/thredds/catalog/model-cfs_v2_anl_ts/catalog.html) | Previously linked modern historical analysis holdings | Exact parameter/level coverage, service behavior and publication evidence |
| [NCAR CFSR selected hourly series](https://gdex.ucar.edu/datasets/d093001/) and [continuation](https://gdex.ucar.edu/datasets/d094001/) | Potentially economical parameter/time-organized histories | Required field combinations, parent relationship, grids and constrained access |
| [NCAR full early products](https://gdex.ucar.edu/datasets/d093000/) and [continuation](https://gdex.ucar.edu/datasets/d094000/) | Native analyses and short forecasts may support direct six-hour construction | Field-specific coverage, available indexes and exact intervals |

Start with the two already identified NCEI catalogue links. Use NCAR's
previously retained links if the first route is unavailable or lacks a
defensible bounded extraction. This is a finite comparison of named archives,
not a search across more weather products.

Register descendants before requesting them: at most three catalogue levels,
no more than ten descendant URLs per early/modern archive family, and the
overall package ceiling in Section15. Reuse siblings when an individual file
listing establishes both variable locations. Do not traverse unrelated years,
variables, forecast lengths or monthly means.

Possible methods, in preference to unbounded retrieval, are a documented
point/subregion subset tied to its parent, explicit DAP constraints, or an
actual message index permitting exact GRIB ranges. An index is not established
by appending an assumed suffix. A separate bounded header-scan method would
need its own size/request proof; it is not permission to scan a global archive.

For DAP or NetCDF Subset Service (NCSS), verify whether the service preserves
initialization and forecast lead, selects a forecast automatically, changes
coordinates, or regrids values. An apparently convenient valid-time series is
insufficient if it loses the product identity needed for interval selection.

Record parent URL, original/present locators, size, ETag where supplied,
modification/release evidence, version, format, source tables and intended
response. Reject ignored constraints, excessive dimensions, login/HTML
responses masquerading as data and undocumented representations. A single
indexed global GRIB field message may be retained within its cap; an entire
multifield object or global monthly variable is not a fallback.

### 6.3 Service failures and authentication

The earlier ERA5 failures occurred on tds.gdex.ucar.edu. CFS may use that same
service. Link its prior failures and cooldown; a different dataset label,
endpoint, user agent or runtime directory does not authorize another attempt.
Any later recovery probe must be explicitly registered with its cumulative
attempt allowance. A genuinely independent archive has its own declared route.

Respect Retry-After when present. After HTTP429, stop that service's requests;
permit no automatic endpoint rotation. A 404, retired catalogue, migration
notice or access failure is evidence about the route, not proof that the
historical weather never existed.

If a route requires an account, establish its actual requirements before use.
Do not send Earthdata credentials to a CFS host or expose credentials in
manifests, URLs or logs. No provider outreach is included in this plan.

## 7 Historical edition and availability evidence

Record PASS, FAIL and UNKNOWN independently for physical definition,
numerical edition, availability, sample integrity, complete-history coverage
and scientific adoption. Unknown evidence cannot be compensated by lower
download cost or stronger correlation.

An identifiable edition demonstrably available before 2021-01-23 23:59 UTC
can support the older history for every later origin. There is no requirement
that the edition existed in 1993. First publication to the exact minute is
unnecessary when a sufficiently early availability upper bound is established.

Prefer institutional version/release records linked to identifiable parent
files, retained snapshots or a well-defined file cohort. Checksums and dated
mirrors strengthen the chain when they bind the relevant edition. A dataset
DOI, GRIB2 label, present hash, old-looking filename or two agreeing current
mirrors does not independently establish historical numerical identity.
Requiring a separately published old checksum for every daily value would
unnecessarily prejudge recovery; evaluate the actual cohort evidence.

Represent uncertain publication times as intervals. Eligibility needs an
evidence-supported upper bound before the origin. Preserve date-only
precision and unknown timezones. A later mirror ingestion date does not prove
first publication was later. Classify a proven later release as ineligible;
retain ambiguous availability as UNKNOWN.

Faithful conversion or extraction can preserve an eligible numerical edition
if the parent and transformations are demonstrated. Record packing, rounding,
coordinate changes and missing-value treatment. Generic conversion statements
plus assumed stability do not recover an unidentified original parent.

### 7.1 Specific correction and stream questions

The February 2010 notice concerns affected CFSR time-series copies downloaded
before 2010-02-18 22:00 UTC, including precipitation-rate metadata. It does not
invalidate every physical value with a 2010 valid date. Identify the selected
copy and applicable corrected metadata; prefer a corrected eligible edition.
No guessed repair from filenames is acceptable.
[NOAA CFS usage notice](https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system).

NCAR's January 2011 collection boundary and the later March/April operational
transition are separate questions. Identify the actual early-2011 stream from
native/release evidence. Monthly selected-hourly publication also differs from
valid time; the archive describes publication after a month closes.
[NCAR continuation documentation](https://gdex.ucar.edu/datasets/d094001/).

If the investigation cannot establish the required edition trail, report
diagnostic numerical success separately and stop the production claim. The
remaining options are a specific recovery record, another qualified source,
or a deliberate change in the study's source contract.

## 8 Native field and spatial contract

Create one crosswalk row per selected variable, stream, grid and processing
operator. Required fields are collection and DOI, parent identity, file
partition rule, GRIB edition, center/subcenter, model/process, parameter and
local-table versions, level codes/scales, units, time operator, initialization,
lead/start/end step, grid definition, mask, packing and edition evidence.

CFS is not the 31-member GEFS contract. Do not inherit GEFS's fixed grid,
process identifier, ensemble templates or hardcoded field codes. Validate CFS
headers against its own authoritative parameter/product definitions.

For soil, match total water on the verified liquid-plus-frozen convention,
native 0–0.1 m depth and volumetric units. The separately listed liquid-only
quantity is not interchangeable even if a warm sample gives the same value.
Check whether selected soil states are analyses or short forecasts. A
consistent +6 h state may be usable, but it must be labelled and justified as
such rather than called an analysis.

For precipitation, require total surface water equivalent, including frozen
precipitation. Rainfall alone, convective precipitation alone and precipitable
water are different quantities. A mass-based alternative soil variable would
require an explicit source-supported conversion, not an inherited NLDAS rule.

Use the existing site reference, approximately 37.0443931 N, −122.072464 E,
after checking the gauge metadata. Record native and normalized longitudes.
Choose cells by a declared geometric rule before examining values or scores.

Precipitation and soil may have different grids even when both say 0.5°.
Retained tables include grids with origins at 0°/90° and 0.25°/89.75°.
Read actual coordinates, grid hashes, orientation, cell support and masks for
each variable. Record distance from the site and differences between supports.
Equal nominal resolution does not imply equal cells.

Prefer a documented field-specific grid supported throughout the required
years, without requiring it to equal GEFS. Where native supports differ,
present the resulting interpretation. Regridding, basin averaging, nearest
land substitution and interpolation are alternative covariate definitions,
not silent corrections. A masked nearest cell requires a documented stop or
an explicitly specified replacement policy.

## 9 Daily construction and analytical checks

Define target day D_d as [d 00 UTC, d+1 00 UTC). Select intervals by their
actual support, not by the calendar date of their ending timestamp.

For nonoverlapping native amounts A_i in kg m−2, the daily precipitation in
mm is their sum. For verified mean rates r_i in kg m−2 s−1:

$$
P_d=\sum_i A_i\qquad\text{or}\qquad P_d=\sum_i r_i\Delta t_i.
$$

Their intervals must partition D_d exactly. An ordered interval sweep must
reject gaps and overlaps; a total duration of 86,400 seconds alone can hide
both. Include the interval ending at next-day midnight in the preceding day.

A verified average over initialization +0–6 h uses 21,600 seconds. An average
over +5–6 h uses 3,600 seconds. Four isolated one-hour averages at six-hour
endpoints leave twenty hours uncovered.

For cumulative amounts within one initialization, difference successive
amounts. For cumulative mean rates, first recover the amounts:

$$
A_{0:h}=3600h\,r_{0:h},\qquad
A_{h_1:h_2}=A_{0:h_2}-A_{0:h_1}.
$$

Differencing cumulative mean rates directly is wrong. Never difference across
independent initializations or sum overlapping cumulative products.

The preferred economical candidate, if natively present in both streams, is
four cycles at 00/06/12/18 UTC, each supplying a +0–6 h amount/mean rate and a
soil state valid at +6 h. It would need four precipitation and four soil
fields per day. This is a proposal to verify, not an observed field inventory.
If unavailable, define a consistent hourly recipe from actual products; do not
fill missing intervals by interpolation or assume every hourly series is an
analysis.

Preserve the agreed soil statistic:

$$
S_d=\tfrac14\{S(d+6h)+S(d+12h)+S(d+18h)+S(d+24h)\}.
$$

A continuous daily mean, a 24-hour sample average and this four-instant mean
are different quantities. Any hourly-mean comparison is a separately labelled
sensitivity check.

Check dependency files using their actual initialization/valid-time grouping.
Do not import ERA5's December carry-in assumptions into CFS. A verified +0–6 h
recipe may construct January 1 from that day's four initializations, while
next-day soil validity may reside in the previous initialization file.

## 10 Small numerical samples and conditional extensions

### 10.1 Initial four fields and two UTC days

Use 1993-01-01 and 2020-09-30 as the proposed technical pair. The first tests
the required start and early stream; the second tests the modern continuation
and reuses the already qualified GEFS comparison. Both exercise useful calendar
dependencies. Their availability remains a gate, not an assumption.

September 30 is a diagnostic overlap day outside the candidate September 25
historical endpoint. Its use here does not extend the production history.
Freeze any necessary replacement date after metadata review and before
inspecting numerical values; record the reason.

First retrieve one selected precipitation and one soil field for each stream,
preferably initialization00/lead6 where that product is established. Verify
headers, depth, support, cell, masks and cost. Only then expand to complete
days. Reuse those four fields when they belong to the final recipe.

If direct six-hour construction is proven, two days need 16 distinct selected
fields before optional independent checks. If hourly precipitation is needed,
24 rates plus four soil states per day would mean 56 fields. Exact counts of
objects, indexes, responses and attempts depend on the archive representation;
do not describe either provisional count as an executed manifest.

### 10.2 Positive precipitation and calendar checks

If a selected stream/path has no nonzero native precipitation, preregister
one short winter search window before additional retrieval: 1993-01-01 through
January 3 for the early stream, and 2020-02-28 through March 1 for the modern
stream. Reuse existing sample fields. Select the first qualifying positive
interval in chronological order for converter validation, retaining all
examined records.

These are finite technical searches, not representative wet-weather samples.
If still dry, report positive-value validation as unresolved and stop that
extension. A successful amount path does not automatically validate an unused
rate path, or vice versa. Require native positive evidence for the recipe that
would actually be adopted.

February 29, 2000 or 2020 supplies a real leap-day check; prefer sharing it with
an already necessary sample. A synthetic non-leap century remains a useful
calendar fixture. Every extension has a separate fixed manifest and uses only
the allocated resources; it is not added automatically to the first two days.

### 10.3 Transition checks

| Question | Metadata/header dates to examine | Conditional numerical extension |
|---|---|---|
| January 2011 collection boundary | 2010-12-31 and 2011-01-01 | Two complete days if the selected mapping differs or the seam needs verification |
| Operational transition | 2011-03-29 through 2011-04-02 | Two days bracketing the actual selected-field change; investigate a second change only if demonstrated |
| Potential July 2013 grid/metadata seam | June 30, July 1, July 25 and July 26 | Two days around a demonstrated native change, not an automatic 25-day acquisition |
| Older-prefix endpoint | September 25 and its midnight dependency | Confirm boundary bookkeeping when the final source boundary is agreed |

The retained July tables have overlapping Gaussian descriptions during part
of July 2013, and different forecast families can retain different descriptions.
They do not prove one universal July 1 remeshing. Compare native coordinate
arrays/GDS hashes for the actual variable/product; a descriptor rounding change
must not be reported as a proven physical grid change.

Two days can establish a seam's bookkeeping and detect a conspicuous jump.
They cannot establish long-term homogeneity. If scientific acceptance needs a
continuity study, propose a separately justified contiguous window, with its
sampling and uncertainty analysis fixed before interpretation.

## 11 Mandatory tests and failure behavior

The following tests are proposed work, not newly passed tests. Use independent
known-answer fixtures and selected real records. Existing GEFS/ERA successes
do not certify CFS-specific fields or intervals.

| Area | Required cases and expected result |
|---|---|
| Fixed scope | Wrong date, collection, parameter, layer or changed parent/manifest rejected |
| Native product | CFS headers checked against its own tables; GEFS ensemble/process assumptions rejected |
| Soil phase | Total and liquid-only parameters distinguishable even for equal numerical values |
| Depth/units | 0–0.1 m accepted only with demonstrated codes/scales; reversed bounds, 0–1 m, mass/fraction confusion rejected |
| Initialization and validity | Reference time plus lead equals validity; duplicate validity with different issue remains distinct |
| Interval support | Missing, duplicate, overlapping and unequal-duration intervals checked by coverage sweep |
| Cumulative fields | Amount differences within one cycle; cumulative means converted to amounts first; resets rejected |
| Midnight | Ending timestamp assigned to the interval-defined day; following soil endpoint retained |
| Calendar | Year/month boundaries, leap day, non-leap century and initialization/validity file partitions |
| Packing/masks | Fill values masked before scaling; scale/offset exactly once; valid zero preserved |
| Physical values | Finite values; precipitation nonnegative; volumetric soil within physical fraction bounds; no silent clipping |
| Spatial identity | Reversed axes, wrapped longitudes, distinct half-degree origins, changed GDS and masked nearest cell |
| 2010 editions | Incorrect instantaneous metadata remains unresolved; corrected/applicable documented semantics required |
| Historical evidence | Proven late edition fails; ambiguous date remains UNKNOWN; exact first-publication time not required when a valid upper bound exists |
| Service response | HTML/login, unexpected variables, ignored subsets, global dimensions, encoded body and excessive decoded elements rejected |
| Exact range | Required206, exact start/end/total size, length and GRIB boundaries; full-object fallback rejected |
| Bounded reads | Known/unknown Content-Length, truncation, oversized declaration, partial read and conservative uncertainty accounting |
| Stable requests | Changed id/cap/category/phase cannot reset attempt count; representation changes explicitly distinguished |
| Caches | Actual successful-attempt path, hashes and scientific binding verified; stale/corrupt cache rejected |
| Concurrency | Global and per-host locks, duplicate request races, reservations and service cooldown enforced across processes |
| Interruption | Abandoned reservations reconciled once with proof no writer remains; no silent counter clearing |
| Replay | Frozen executing modules and bodies reconstruct all fields and daily values with network disabled and evidence unchanged |
| Exit codes | Complete0; documented blocked/incomplete2; unexpected failure nonzero; no downstream promotion from incomplete receipts |
| Publication | Original stage-owned notes can use only registered exact backups; no exception for data, source, article or private work |
| Reporting | Diagnostic-only, eligible sample, complete history and adopted source remain separate states |

Minimum analytical examples:

1. Constant rate 1/3600 kg m−2 s−1 over a complete day gives 24 mm.
2. Four +0–6 h mean rates of 1/21600 give 4 mm in total.
3. Four +5–6 h means must fail daily coverage, even when all four endpoints exist.
4. Unequal disjoint durations covering a day integrate correctly; one overlap
   plus an equal-duration gap fails despite an 86,400-second duration sum.
5. Cumulative means r_0:1 = 1/3600 and r_0:2 = 3/7200 give a second-hour
   amount of 2 mm, not the difference between the two rates.
6. A midnight-ending precipitation pulse belongs to its preceding daily interval.
7. Soil values 0.1, 0.2, 0.3 and 0.4 at the four endpoints average to 0.25.
8. A wrong phase/depth field with those same values still fails product identity.

Set comparison tolerances from native packing, conversion and floating-point
precision before comparisons. Preserve suspicious or negative selected values
and their raw evidence; tolerances are not permission to clip, zero-fill,
delete outliers or silently change physical values. Review unusually high but
physically possible precipitation against native metadata rather than impose
an arbitrary upper rejection threshold. Source-specific soil porosity, where
established, is an additional diagnostic.

## 12 Independent native verification and replay

For the four probes, cross-check selected values and metadata through an
independent decoder or bounded second representation where feasible. A GRIB
array extraction versus its single-element extraction can diagnose indexing,
but uses one library and must not be called two independent decoders.
Similarly, two service routes to one current parent check extraction, not its
historical edition.

Separate the production converter from a reference calculation of interval
coverage, rate integration, amount differences and four-endpoint means. Retain
its simple formulas and expected values. Do not validate the converter by
calling it twice under different wrappers.

After a complete sample, replay every selected record offline, not only the
four probes. Verify actual frozen runner, collector/decoder dependencies,
configuration, native headers, body hashes, coordinates, decoded values,
daily counts and canonical output. Disable networking before importing the
frozen modules. Check source/native/result identities before and after.

If a second decoding implementation is unavailable, record that limitation and
the independent structural/arithmetic checks actually performed. It must not
be disguised as additional validation. Decide whether that evidence is
sufficient for further qualification before adopting the recipe.

## 13 Scientific comparison and decision limits

The two initial days answer extraction and interpretation questions. September 30
can be compared with the retained GEFS members/mean without another retrieval,
but only an eligible CFS edition can contribute to an eligible comparison.
Current diagnostic copies remain in a separately labelled table.

Report daily precipitation, total and layer-specific soil definitions, units,
target support, cells, source edition class, leads and differences. The known
zero GEFS precipitation on September 30 cannot establish rain-event agreement.
Large CFS/GEFS differences require checking definitions and support; they are
not automatically coding errors or justification for rescaling.

CFS history may use analyses or short forecasts, while historical GEFS uses
54–72 h endpoints and future GEFS has increasing leads. Different variability,
soil persistence and wet-day frequencies may follow from those distinctions.
The GEFS ensemble mean also differs from a realization. Neither CFS nor the
GEFS cell is station truth at the gauge.

Do not calculate seasonal correlations, formal equivalence, uncertainty from
a two-day bootstrap, or empirical distributional adjustments from these
samples. If later source acceptance depends on a wet/dry or seasonal study,
preregister eligible development windows covering the relevant conditions,
scientific margins, sample-size rationale and serial dependence. A failure to
reject a difference is not evidence of equivalence.

The default comparison uses physical units without fitted adjustment.
Standardization, bias correction, feature interactions and any origin-dependent
transformation require a later development-only procedure. These predictors
will eventually enter both direct regression and transfer effects, so an
unexplained source shift cannot be assumed harmless.

## 14 Proposed implementation and integration

| Existing component | Reuse | New CFS work |
|---|---|---|
| [Historical evidence](../../scripts/stage1_weather_evidence.py) | Separate evidence dimensions and retained-source bindings | Field/stream/edition crosswalk and release cohorts |
| [Manifest preparation](../../scripts/prepare_stage1_era5.py) | Complete-dependency gates, immutability and frozen execution | Actual CFS catalogues, parent/index/coordinate planning |
| [Bounded capture](../../scripts/stage1_weather_capture.py) | Exact bounded reads, successful response paths, interruption charging and locks | Versioned CFS allocations, hosts and stable request accounting |
| [GEFS native checks](../../scripts/stage1_gefs_overlap.py) | Pattern of independent parameter/grid/time validation | CFS-specific templates, grids, parameters and processing operators |
| [ERA DAP decoder](../../scripts/stage1_era5_weather.py) | Tested bounded parsing where the actual CFS response matches supported types | Additional format support only if the chosen route needs it |
| [GEFS replay](../../scripts/replay_stage1_gefs.py) | Isolated captured-source imports, hash binding and network denial | CFS interval reconstruction and exact daily reproduction |
| [Closeout assessment](../../scripts/analyze_stage1_weather.py) | Evidence matrices and strict preservation with narrow note backups | Complete/blocked CFS findings, measured costs and decision |

Possible new entry points are prepare_cfs_qualification.py,
cfs_native_weather.py and replay_cfs_qualification.py with a versioned
capture-policy adapter. These names describe proposed work, not existing
capabilities. Default commands should print plans or verify retained evidence
offline; network execution must be explicit.

Keep completed Stage1 collectors and executed snapshots intact. Their
hardcoded GEFS/ERA allocations are not a generic CFS policy. Physical CFS data
cannot be charged as metadata to avoid implementing the new contract.

### 14.1 Request identity and restart accounting

Use a stable transport key from HTTP method, exact approved URL/constraint,
Range, representation-affecting headers and request-body identity. Exclude
display names, phase, category, caps and timeouts. Preserve query semantics;
do not normalize URLs in a way that changes the requested data.

Separate that key from scientific-task identity and the immutable policy
manifest. Repeated access to a parent through another route remains under the
same scientific scope, package totals and applicable host cooldown. A cap
amendment must retain earlier attempts and charges. Source-version changes
need explicit identities and history, not silent cache replacement.

Import prior request history and compatible successful responses when used.
Keep lifetime/service attempt history distinct from the new package's
additional-byte allowance, so old costs are neither erased nor double charged.
The four previous metadata cap amendments count as second attempts on their
original transport requests, not four fresh two-attempt allowances.

Persist reservations before opening a response. Resume only with verified
cache identities. If a process is hard-killed, reconcile offline after proving
no writer remains; conservatively charge unsettled reads once, retain partial
evidence, and record the abandoned attempt. Never simply clear active/reserved
counters. Test reconciliation for idempotence and concurrent-writer refusal.

## 15 Proposed resource packages

These are new proposed allowances. The completed Stage1 allowance is not an
open balance for further retrieval. Future implementation authorization may
cover both packages conditionally, but package B cannot launch until its exact
parents, intervals, requests and expected sizes have been qualified.

| Resource | A Metadata and access | B Four probes then two UTC days |
|---|---:|---:|
| Additional source-response bodies | 10,000,000 bytes | Provisional 64,000,000 bytes |
| Planned logical requests | At most40 | Actual count derived before launch |
| Total attempts including HEADs/retries/refusals | At most80 | At most160 |
| Attempts per stable transport request | At most2, including linked prior history | At most2, including amendments |
| New retained output | At most256 MiB | At most512 MiB |
| Concurrent source workers | One paced worker | At most2 overall and one per host |
| Free-space reserve | At least20 GiB | At least20 GiB |

If both packages run within these proposed ceilings, their additional bodies
total at most 74,000,000 bytes and 240 attempts. This does not establish that
the unknown CFS representation will fit. Use native subset bounds or actual
index-message sizes to cost B; refuse an oversized plan before acquisition.

Use finite response limits, normally at most 1 MiB for metadata and a
source-specific bound for a selected field/subset. A larger legitimate
metadata response can receive a recorded cap amendment within the same totals
and attempt count; an unwanted global data object cannot. No automatic third
attempt or additional date/window is permitted.

Record a wall-clock deadline and progress-stall timeout from the frozen
request list. A proposed two-hour maximum for each small package is a stopping
bound, not an ETA. Bound retries/backoff; do not wait indefinitely overnight.
Publish source-specific progress, bytes, attempts, current block and remaining
tasks, with user-facing times in America/Los_Angeles.

Winter/transition extensions are not included in B unless their exact requests
are explicitly incorporated within its fixed scope and limits before launch.
Otherwise propose one additional finite manifest after the initial result.
Do not promise all conditional extensions under an unmeasured budget.

## 16 Preservation and compact outputs

Use a separate worktree and new runtime namespace for implementation. Preserve
the modified .gitignore and untracked
docs/environmetrics_rejection_audit_20261107/ exactly. Do not stage or reorganize
them. Record main and article revisions, working-tree identities, prior input
manifests, fit/reference identities and capture source freezes before work.
No existing fit needs deletion.

Freeze each executed runner, its helper/decoder dependencies, package versions,
configuration and exact manifest before its requests. Derived numerical
manifests are frozen only after their metadata dependencies exist and verify.
Any implementation amendment receives a new explicit version and tests;
completed capture sources are never edited.

Keep compact outputs linked by identities rather than repeat long metadata
in every row:

- A source crosswalk, parent/edition register and availability intervals.
- Exact request manifests, stable transport identities and append-only attempts.
- Small retained native subsets/messages, source headers and coordinates.
- Native point records with packing/masks, initialization, validity and interval.
- Daily precipitation and soil tables with completeness and eligibility class.
- Independent reference results, test logs and actual execution/replay receipts.
- A coverage register, measured cost proposal and source decision report.

Keep large/native artifacts outside git and store shared parents once. Retain
all failed, dry, diagnostic-only and unresolved results. Do not retain unrelated
global variables, duplicate raw responses or full model-state arrays.

Any postpublication preservation exception is limited to declared stage-owned
planning documents whose exact original bytes remain in a registered backup.
There is no exception for article, code, data, .gitignore or private audit files.

## 17 Assessment and decision rules

Evaluate historical eligibility and physical definitions first, then numerical
integrity, actual coverage, scientific assumptions and cost. Do not use a
weighted score that allows inexpensive access to compensate for an ineligible
edition.

| Finding | Decision |
|---|---|
| Physical mapping, edition evidence, bounded access and complete samples are satisfactory | Recommend a separately costed complete-prefix qualification, subject to transition/calendar conditions |
| Numerical extraction passes but historical identity/publication remains unresolved | Retain diagnostic-only results and name the exact evidence needed |
| One specific recoverable record could resolve the issue | Propose one bounded follow-up, with a finite stop |
| Metadata is interpretable but native access fails | Keep a qualified access block; do not claim the historical source absent |
| A physical quantity, interval, cell or edition is demonstrably unsuitable | Reject that recipe and explain the specific failure |
| CFS remains unsuitable or unresolved | Compare the prepared ERA5 alternative after a legitimate access recovery; do not infer ERA superiority automatically |
| Both candidates remain unresolved | Close with no forced winner and a concrete choice about further evidence or the source contract |

Before recommending complete acquisition, answer explicitly: which two fields,
which streams/grids, which daily recipe, which eligible edition, which release
bounds, what sample checks passed, what remains unknown, what history is
covered, what transformations are proposed, and what the acquisition costs.

Native depth matching is a useful advantage over the proposed ERA5 layer
approximation. It is not a reason to waive edition, availability, interval,
spatial or continuity requirements, or to claim stronger hydrological forecasts.

## 18 Completion and later work

This stage closes when its finite investigations either succeed or reach their
documented stops and produce a reviewable source recommendation. A blocked
native route is not numerical completion. Required closeout items are:

1. Exact crosswalk and physical/edition/availability status for each stream.
2. Actual access and sample results, or the requests/dependencies not executed.
3. Mandatory test outcomes and native/reference checks actually performed.
4. Complete numerical replay where a sample completed, with zero requests.
5. Actual bytes, attempts, time, retention and zero unsettled reservations.
6. Source comparison limited to its evidence, with dry/positive cases explicit.
7. Preserved article, fits, input bundles and pre-existing workspace changes.
8. A candidate decision, alternative, unresolved assumptions and next package.

If the candidate passes, the next acquisition proposal must qualify all 10,130
candidate prefix days and their dependencies rather than extrapolate coverage
from two examples. Identify shared files, variable-specific gaps, revisions
and any origin-dependent eligibility. Add recent GEFS history and remaining
forecast paths as separate components with separate costs. The earlier 33.1GB
estimate covers only 50 remaining complete forecast paths.

After a source recipe and complete inputs are agreed, bounded all-nine-model
checks and calibration planning can proceed. Real-data model checks retain
the 2010-to-cutoff restriction; full-history1993-to-cutoff replacement fits need
their own named approval. Source qualification does not select statistical
settings or guarantee forecast performance.

## 19 Execution decisions and limits

The execution report is the current status; the conditional stages above remain
requirements for later numerical qualification. Three bounded decisions were
made from actual captures:

1. NCAR's interface introduced collection, access and search wrappers before
   the actual THREDDS directory catalogues. Exact HTTP301 targets were
   registered separately; redirects were never automatic. A recorded navigation
   amendment permits six navigation edges, four actual catalogue levels and
   at most 16 catalogue-discovery descendant requests per historical stream,
   excluding named root pages. Actual discovery counts are 13 early and 15
   modern. The four fixed indicator probes were separately registered in the
   next amendment. Package A retains its
   overall 40 logical requests, 80 attempts and 10,000,000-byte ceiling.
2. A modern catalogue reached the 1 MiB response limit. Its final prospective
   cap amendment used the existing stable request identity and last remaining
   lifetime attempt, with a 4 MiB ceiling. Comparable early-year metadata used
   that ceiling prospectively. Both complete catalogues were recovered; whole
   monthly numerical parents were never fetched.
3. Four advertised GRIB2 parents permitted a proposed fixed-first-record
   diagnostic: inspect exactly bytes 0–15, then request exactly the encoded
   first-message length only if valid and at most 4 MiB, with the parent size
   and version guarded. No sidecar index or byte offset was guessed. The
   decoded date would be diagnostic and could differ from the two daily
   targets; this would not qualify September 30 daily values or historical
   editions. The first indicator request returned HTTP429. No complete native
   record or package-B request was launched.

One explicit metadata recovery probe followed the earlier service failures
after more than ten quiet hours and succeeded. The later HTTP429 closed that
service again. Its consumed recovery allowance was not reset. The six finite
metadata tasks left without outcomes, all numerical dependencies and the
conditional winter/transition checks are retained as unexecuted scope rather
than successful checks. There is no current scientific source adoption or
complete-prefix acquisition recommendation.
