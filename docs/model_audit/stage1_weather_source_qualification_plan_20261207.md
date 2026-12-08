# Stage 1 historical weather source qualification plan

Date: 7 December 2026, America/Los_Angeles.
Repository baseline: 0df4d16da47966f08c62a6712fd82998bc89766e.
Status: implemented bounded investigation; no source adoption. The
[execution and assessment](stage1_weather_source_qualification_execution_20261207.md)
records complete GEFS qualification and replay, completed CFS metadata review,
390 passing tests, and the blocked real-data ERA5 checks.

## 1 Purpose and decision

Determine which historical precipitation and soil-moisture representation can
support the proposed hydrological study, with traceable editions, information
available by each forecast origin, correct daily quantities and a defensible
relationship to issued GEFS predictors. The immediate outcome is a source
recommendation and a measured proposal for further acquisition. It is not a
claim that the complete input release is ready.

The investigation compares the prepared ERA5 candidate with one targeted
CFSR/CFSv2 alternative. Original NLDAS remains eligible for consideration if
specific recoverable copies become available. NASA's pending response is not a
prerequisite for these tasks. Do not restart a broad search across additional
weather products.

This plan refines the source stages of the
[weather preparation plan](weather_archive_recovery_plan_20261207.md), using the
[completed preparation report](weather_archive_recovery_execution_20261207.md)
and [earlier physical comparison](daily_weather_physical_comparison_20261207.md).
The common historical start, study calendar, reference results and later
calibration sequence remain unchanged.

Two decisions must stay separate:

1. **Select a candidate for complete qualification.** Sample checks, an adequate
   edition trail, a plausible coverage register and measured access costs may
   justify a further acquisition package.
2. **Adopt a production input release.** This additionally requires complete
   numerical coverage, availability checks, accepted scientific assumptions
   and explicit agreement on the final recipe. Stage 1 samples cannot certify
   every day from 1993 onward.

No hydrological fitting, feature selection, lambda/discount/prior selection,
replacement of reference inputs or article editing belongs to this stage.

## 2 Established evidence and changes to the earlier outline

| Established evidence | Consequence for this investigation |
|---|---|
| All 51 revised GEFS forecast inventories exist; one January 23, 2021 origin has a complete, independently replayed 28-day path | Reuse those identities. Another complete forecast origin is unnecessary for the initial historical-source check. |
| The pilot contains 6,944 native records, 868 member-days and 28 means | Its numerical pipeline is a reference; its later leads are not a daily sequence of new two-day-ahead initializations. |
| ERA5 has 999 covered month-variable combinations for the proposed older prefix | Reuse the inventory. Numerical extraction, original-edition identity and scientific adoption are separate questions. |
| ERA5 MTPR metadata identifies initialization and forecast-hour dimensions but does not provide time bounds or cell methods | Prove the averaging interval before deriving daily precipitation. Valid timestamps alone are insufficient. |
| ERA5 latitude attributes and grid-description text are not fully consistent | Read coordinate arrays, orientation and masks. Do not choose a cell from a descriptive grid label alone. |
| September 2020 MTPR is listed as archived January 5, 2021; October MTPR is listed January 31 | October precipitation cannot pass the retained dated-copy screen at the earliest January 23 origin. Earlier upstream availability remains UNKNOWN without further evidence. Soil and precipitation need independent records. |
| October 2020 soil files are listed January 5, 2021 | October 1 00 UTC can potentially supply the final soil endpoint for September 30, subject to edition qualification. |
| The existing inventory therefore supports at most September 26–30 as a candidate paired ERA5/GEFSv12 overlap before the earliest origin | Do not promise a seasonal comparison or an empirical correction from these few days. An additional eligible archive could change this bound, but must be demonstrated. |
| Two original FORA hourly samples were verified; no original Noah sample or complete original historical pair was recovered | Preserve the original-editions-only NLDAS decision. Current NLDAS comparisons remain diagnostic. |
| CFS catalogues offer relevant precipitation and native 0–10 cm soil variables | Inspect its editions, stream, calendar and grids before treating the depth match as a scientific advantage. |
| The previous package is complete: 829,893,452 source-response bytes and 393 passing tests | Retain it intact. A new numerical package requires a new fixed scope and allowance. |

The ERA5 archive dates above come from the retained inventory, not an assumed
generic release delay. They establish a date screen, not unchanged numerical
identity. The underlying records are in
weather_archive_recovery_20261207_r01/era5_inventory/analysis_final_r01/inventory.json
beneath the runtime root.

The main refinements are therefore: compute eligible overlap before planning
statistics; verify intervals before converting rates; distinguish extraction
tests from source comparisons; and make every extension finite and conditional.

## 3 Questions the investigation must answer

| Question | Required answer or evidence |
|---|---|
| What is the intended precipitation quantity? | Total surface precipitation, including liquid and frozen contributions, in mm water equivalent over a specified UTC day. |
| What is the soil quantity? | Depth interval, total/liquid-water convention, volumetric or mass units, spatial support and daily sampling statistic. |
| Which numerical edition is being examined? | Identified parent data, version/stream, immutable locator where available, checksum and transformation history. |
| Was that edition available by the relevant origin? | Source-specific availability bounds supported by dated evidence; valid date is not publication date. |
| Does the source cover the common history? | Variable-specific coverage and known gaps from January 1993 through the proposed source boundary, with required boundary records. |
| Is extraction feasible at the intended point? | A verified small subset or indexed-message route with measured cost and no silent global-download fallback. |
| Are daily conversions correct? | Independent reference calculations, complete interval/instant coverage and successful native-data replay. |
| Is the spatial representation defensible? | Coordinates, grid footprint, land mask, distance/elevation information where available and a fixed selection rule. |
| Are product transitions material? | Identified changes in grid, stream, model, processing or release; diagnostics on both sides where eligible data exist. |
| Can older reference values and issued GEFS predictors be combined? | Comparable physical definitions, actual overlap, described differences and explicit unresolved assumptions. Equal product names or institutions do not answer this. |
| Is a proposed adjustment estimable? | Sufficient eligible development data for its complexity. A few paired days cannot support seasonal or distributional calibration. |
| What decision follows if evidence is incomplete? | Select a candidate conditionally, propose one specific additional check, or retain an unresolved result. Do not force a winner. |

Precipitation and soil should preferably form a coherent source pair, but a
common institution alone does not guarantee common physical definitions.
Conversely, different institutions do not make a combination invalid if its
quantities, availability and transformation assumptions are defensible.

## 4 Study rules and scope boundaries

Keep the historical model start at January 1, 1993. The registered 51 origins
retain their existing roles: 21 calibration, three separation, 23 assessment
and four illustrations. The earliest origin is January 23, 2021. Its declared
information deadline is 23:59 UTC.

Future weather retains the proposed previous-day 00 UTC GEFS issue and
physical-scale arithmetic means of all 31 members for targets T+1 through
T+28. The older-history endpoint September 25, 2020, and historical issue rule
d−2 at 00 UTC remain candidates. Their scientific acceptance is a later
explicit decision.

The original-editions-only decision for older NLDAS remains in force. A
faithful extraction from an identified eligible parent edition can preserve
that numerical edition. Generic conversion documentation plus an assumption
that current values remained unchanged does not meet the selected rule.
Alternative-source acceptance must be recorded under its own contract.

A historical reanalysis can legitimately represent 1993 if the relevant
edition was released before the study origin. It need not have existed in
1993. A corrected edition released before January 2021 can be preferable to
an older flawed edition; “original” does not mean “oldest ever published.”

Technical tests may inspect metadata or synthetic examples without selecting
scientific settings. Assessment discharge outcomes and assessment weather
realizations must not determine source transformations, cell choice, historical
boundaries or empirical adjustment coefficients.

## 5 Investigation sequence

| Phase | Work | Deliverable and stopping condition |
|---|---|---|
| A. Preserve and preregister | Record the baseline and protected references; declare questions, sample dates, source roles, quantities and resource limits | Fixed scope; existing captures and results remain untouched |
| B. Establish editions and overlap | Reuse existing metadata; investigate the specific CFS lead; build per-variable availability and coverage records | Separate eligible, diagnostic-only and unresolved data; stop unsupported production claims |
| C. Establish small numerical access | Read actual coordinates and time/lead values; prove a constrained subset and physical definitions | Verified route and temporal interpretation; stop on ignored constraints or ambiguous intervals |
| D. Qualify processing on fixtures | Test conversion, calendar, masks, member arithmetic, accounting and replay against independent expectations | All relevant deterministic checks pass before using derived real-data totals |
| E. Execute the first numerical package | Four ERA5 target days and two paired GEFS days, subject to the gates and approved cap below | Complete qualified sample rows or a precise incomplete result |
| F. Examine conditional extensions | CFS native samples, declared older wet/dry windows, or further eligible overlap only when they resolve a named question | A separately bounded extension; no automatic archive expansion |
| G. Assess and recommend | Compare candidates using the decision rules; measure complete-history access costs | Decision report, unresolved conditions and exact next approval |

Metadata eligibility and diagnostic numerical feasibility can be examined in
parallel. Current values with unproven historical identity may demonstrate an
extractor, but must remain diagnostic-only. They cannot contribute to an
eligible historical comparison or become production inputs by passing a unit
test.

## 6 Edition identity and historical availability

### 6.1 Separate evidence dimensions

For every source variable and relevant file or partition, record PASS, FAIL or
UNKNOWN for:

| Criterion | PASS | FAIL | UNKNOWN |
|---|---|---|---|
| Numerical edition | Identified eligible parent edition with adequate identity and transformation evidence | Proven later/reprocessed edition substituted for the required earlier one | Filename, format, version label or present hash without the historical link |
| Availability | Evidence bounds availability before the origin deadline | Established release after the deadline | Present access or ambiguous release timing |
| Physical definition | Quantity, support and necessary transformation are established | Wrong quantity or unsupported conversion | Layer, phase, interval or support unresolved |
| Numerical integrity | Required extraction, arithmetic, mask and replay tests pass | A deterministic check fails | Metadata only, or required tests not completed |
| Sample completeness | Every required sample interval, field and member is present | Confirmed missing required records | Retrieval or coverage unresolved |
| Full-history coverage | Complete numerical calendar is qualified at the later release stage | Confirmed unresolved gaps under the proposed recipe | Sample or catalogue coverage only |
| Scientific adoption | Owner approves the concrete recipe and its assumptions | Owner rejects it | Investigation alone does not imply adoption |

Full-history coverage and adoption normally remain UNKNOWN at the end of this
sample stage. That does not prevent recommending a candidate for further
qualification. It does prevent describing the input release as complete.

### 6.2 Evidence hierarchy

Prefer an original granule or institutional snapshot, identifiable before the
cutoff and linked to checksums/release records. An original parent's verified
extraction or faithful conversion can provide a useful chain of custody.
Dated catalogue rows, conversion attributes and present hashes are supporting
evidence; they do not independently establish unchanged values.

A GRIB file is a format, not a historical-edition guarantee. A git author date
alone is not proof of public dissemination. Agreement between two present-day
mirrors does not recover an earlier edition. Absence of a known replacement
notice is not a checksum.

Retain separate original locator, present locator, parent identity, subset
identity, numerical edition, model version, stream, issue/valid interval,
release evidence, applicable revision notices and processing identities.
Record parameter-table and local-table versions where they determine native
GRIB meanings. A current parameter table does not by itself establish the
meaning of every historical local code.
Do not represent unknown provenance as extra measurement-error variance.

### 6.3 Availability intervals

Represent uncertain availability as an interval [a_lower, a_upper]. Eligibility
requires an evidence-supported upper bound no later than the origin deadline.
If a source supplies a date without a time or timezone, retain that precision;
do not invent an exact UTC release time. Resolve or conservatively bound
borderline dates.

For a coupled precipitation/soil predictor, intersect eligible dates across
all necessary variables and boundary dependencies. Soil available earlier than
precipitation does not make the pair available.

Distinguish:

- Old reanalysis values released before T: potentially eligible historical inputs.
- An analysis at next-day 00 UTC that was not published by T: not an observed
  input available at T merely because it contributes to a day labelled T.
- A forecast issued before T for a later validity time: potentially eligible
  forecast information; future validity is expected.
- A current archive edition released after T: diagnostic-only unless the
  required earlier numerical edition is independently recovered.

Use the historical release record rather than today's typical latency.
ERA5 and preliminary ERA5T editions need explicit identification where relevant.
[ECMWF documentation from March 2021](https://confluence.ecmwf.int/pages/viewpage.action?pageId=216495524)
distinguishes these products.
Record the selected experiment and stream; do not silently substitute
ERA5.1, ERA5T or ERA5-Land for the specified ERA5 product.

### 6.4 Consequence for overlap

Under the retained NCAR listings and candidate GEFSv12 start, the first
possible historical d−2 target is September 26, 2020. The paired ERA5 date
screen reaches September 30, with October soil supplying the final midnight
endpoint. This gives at most five candidate overlap days before the earliest
study origin, before original-edition and numerical checks.

The January 31 mirror archive date does not prove that October precipitation
was first published after January 23. It means the retained listing cannot
establish an eligible dated copy for that origin. Earlier upstream availability
remains UNKNOWN unless independently resolved; a recovered earlier edition
could expand the overlap.

The existing October 2020 and January 2021 NLDAS/GEFS examples remain valuable
extraction diagnostics. They do not establish an eligible ERA5 comparison or
a seasonal ERA5-to-GEFS adjustment. Later-origin eligibility may differ, but
later values cannot retrospectively estimate an adjustment for the earliest
origin.

## 7 Physical quantities and reference calculations

### 7.1 Precipitation

Define the target day as D_d = [d 00 UTC, d+1 00 UTC). Use total surface
precipitation in mm water equivalent, including frozen precipitation.
Rainfall alone, convective precipitation alone and precipitable water are
different variables.

For verified non-overlapping mean-rate intervals I_i covering D_d, with
r_i in kg m−2 s−1:

$$
P_d = \sum_i r_i\,\Delta t_i \quad \text{mm}.
$$

If all 24 intervals are exactly one hour, this reduces to 3600 times the sum
of the 24 rates. Equivalently, multiply the daily mean rate by 86400.
Do not multiply each of 24 hourly rates by 86400. Native interval amounts
already expressed in kg m−2 equal mm and require no seconds multiplier.

Only difference cumulative amounts when native metadata establishes a common
initialization and cumulative reference. Detect cycle resets; never difference
across independent initializations.

### 7.2 ERA5 precipitation processing

The retained candidate is ERA5 MTPR, parameter 235/055, in the surface
mean-flux forecast family. The sampled dimensions are initialization time,
forecast hour, latitude and longitude. Read their actual coordinate values.
Check reference time plus lead against valid time, and establish the processing
interval using matching native bounds or an authoritative source-specific
definition.

ERA5 short forecasts begin at 06 and 18 UTC. The verified HRES mean-rate
interpretation must select the hourly intervals ending at 01 through 24 UTC,
including next-day midnight. Grouping every record by its valid-time calendar
date displaces the target day. Do not include overlapping alternative
initializations or an invalid zero-step interval.
[ECMWF time and step documentation](https://confluence.ecmwf.int/pages/viewpage.action?pageId=133264711)
supports the temporal interpretation; the selected NCAR representation must
still match it.

The retained DAS alone has neither time bounds nor cell methods. If its
temporal support cannot be resolved, emit an unresolved result rather than a
derived daily total. January 1, 1993 may require December 1992 initializations;
filename endpoints do not determine those valid intervals.

### 7.3 Soil water and daily sampling

The primary matched statistic is the arithmetic mean of instantaneous soil
states at d 06, 12, 18 and d+1 00 UTC:

$$
S_d = \frac{S(d+6h)+S(d+12h)+S(d+18h)+S(d+24h)}{4}.
$$

This matches the prepared GEFS convention. It is a four-instant daily
statistic, not a continuous daily integral. A mean of 24 hourly states is a
separate sensitivity diagnostic.

Establish depth boundaries, total versus liquid water, ice convention, units,
land mask and model soil definitions. NOAA distinguishes volumetric SOILW
from liquid-water quantities; do not substitute by a similar variable name.
[NOAA land-surface parameter definitions](https://www.nco.ncep.noaa.gov/pmb/docs/grib2/grib2_doc/grib2_table4-2-2-0.shtml)
identify relevant codes and units.
The intended matched quantity is total soil water, liquid plus frozen, on the
verified GEFS SOILW convention. Verify each candidate's phase and volume or
water-equivalent convention from its own documentation and native metadata;
a matching name is insufficient.

For the NLDAS diagnostic reference, a verified total water mass M in kg m−2
over depth z = 0.1 m converts to volumetric water-equivalent fraction as
M/(1000 z) = M/100. This is not a conversion to apply to values already in
m3 m−3.

### 7.4 ERA5 depth alternatives

Retain SWVL1 and SWVL2 individually. Their layer means represent 0–7 and
7–28 cm. A proposed 0–10 cm approximation is

$$
\widetilde S_{0:10}=0.7\,S_{0:7}+0.3\,S_{7:28}.
$$

This assumes that the 7–10 cm segment has the mean water content of the full
second layer. It preserves water under that piecewise-constant profile, but
does not recover a native ERA5 0–10 cm measurement. Compare it with layer 1
alone as a sensitivity analysis; neither becomes the accepted predictor during
qualification. Its result should lie between its two components.
The physical layer interpretation follows the
[IFS physical documentation, chapter 8](https://www.ecmwf.int/sites/default/files/elibrary/2016/79697-ifs-documentation-cy41r2-part-iv-physical-processes_1.pdf).

If native 0–10 cm CFS is eligible, it removes this particular interpolation
assumption. It does not establish identical soil physics, saturation levels or
forecast biases across CFS and GEFS.

### 7.5 GEFS arithmetic and lead identity

For historical target d, the candidate issue is d−2 at 00 UTC. Endpoints
54, 60, 66 and 72 hours provide four disjoint six-hour precipitation amounts
and four instantaneous soil values. Form each member's daily quantity, then
average equally across all 31 members.

All required member/field/endpoint combinations must be present. Do not
renormalize over an incomplete ensemble. With identical masks and weights,
linear temporal aggregation and ensemble averaging should commute; test this
as an independent arithmetic identity.

The completed January 23 pilot uses one fixed initialization for 28 targets.
Only its first target follows that day's d−2 historical rule. Its remaining
27 targets have longer leads and cannot stand in for a daily history of new
first-target forecasts.

Preserve physical means before later feature construction. Transforming an
ensemble mean is generally different from averaging transformed members.
Likewise, a product of mean precipitation and mean soil differs from the mean
of member-wise products. Feature choices remain for the later selection plan.

## 8 Spatial and product identity

Use the established study location, approximately 37.0443931 N,
−122.072464, as the declared point reference, subject to confirmation against
the existing gauge metadata. Retain the existing source cells: NLDAS
37.0625 N, −122.0625 and GEFS 37 N, −122.

For each new source, record actual coordinate arrays, indexing direction,
longitude convention, selected indices, distance to the reference, native grid
and cell support. Check land mask and, where available without substantial
acquisition, land fraction, elevation and soil class. Actual coordinates resolve
the retained ERA5 “Gaussian” versus regular-grid descriptor inconsistency.

Use a predefined geometric cell-selection rule. A masked chosen point is an
explicit failure or decision, not permission to select whichever neighbor
agrees best with another source or discharge. A small neighborhood can diagnose
coastal/mountain sensitivity if its cells and purpose are declared in advance.
Equal cell centers do not imply equal cell footprints.

Basin averages, interpolation, neighboring-cell replacement and regridding
are possible alternative covariate definitions, requiring separate agreement.
Do not introduce them during this point-qualification stage.

## 9 CFSR and CFSv2 investigation

Use the specific NCAR
[CFSR six-hourly collection](https://gdex.ucar.edu/datasets/d093000/),
[CFSv2 continuation](https://gdex.ucar.edu/datasets/d094000/) and
[selected hourly metadata](https://gdex.ucar.edu/datasets/d094001/detailed_metadata/)
as leads. Prefer analysis and short-forecast products suitable for historical
weather. Seasonal reforecasts and long seasonal forecasts are separate
products, not interchangeable substitutes.

Establish, for precipitation and soil separately:

- Exact collection, variable code, layer, phase convention, grid and stream.
- Whether a field is analyzed, instantaneous forecast output, mean rate or
  accumulation, with its reference time and statistical interval.
- Actual 1993 coverage and complete paired-variable coverage around transitions.
- Original numerical edition, revision history and release evidence.
- Efficient point/subregion access or an index enabling exact bounded GRIB
  messages; no complete global monthly download to obtain one point.

There are two transition questions: the NCAR collection boundary at January
2011 and the operational implementation around March 30–April 1, 2011. Inspect
both. Determine which files, grids and leads actually overlap; an abstract's
general record range is not a per-variable coverage guarantee.
[NOAA product documentation](https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system)
distinguishes the operational and historical streams.

The same NOAA page records a February 2010 GRIB-conversion error that made
some statistically processed CFSR fields, including precipitation rate, appear
instantaneous. Check the selected edition against that correction. Prefer the
documented corrected edition available before the study cutoff. Any
provider-supported metadata repair must preserve original bytes, identify its
applicable files and retain its exact justification; no guessed repair.

Stop the CFS branch after one targeted metadata pass if neither a credible
edition trail nor a bounded numerical route emerges. A new concrete lead can
justify a separately scoped follow-up. Do not turn this branch into another
open-ended search.

## 10 Sampling design

### 10.1 First finite numerical sample

| Target UTC day | Sources and purpose | Required boundary information |
|---|---|---|
| 1993-01-01 | ERA5 precipitation and both soil layers; historical start and year boundary | December 1992 forecast carry-in; next-day soil endpoint |
| 2000-02-29 | ERA5 fields; leap day in a century divisible by 400 | Correct calendar and March 1 midnight soil endpoint |
| 2020-09-26 | ERA5 fields and complete GEFS ensemble; first candidate historical GEFSv12 target | GEFS 2020-09-24 00 UTC issue, endpoints 54–72 |
| 2020-09-30 | ERA5 fields and complete GEFS ensemble; month boundary and end of candidate eligible overlap | GEFS 2020-09-28 00 UTC issue; October 1 00 UTC soil in the October ERA5 file |

Do not label these dates wet, dry or representative before retrieving their
values. Their primary purpose is extraction and boundary qualification.
The two September examples are weather qualification dates, not additional
registered hydrological fitting origins.
If all sampled native precipitation values are zero, positive-value real-data
conversion remains untested even when synthetic tests pass. Report that gap
and propose the separately bounded winter fallback below; do not enlarge the
sample automatically.

Two complete GEFS days require 248 native object tasks, 496 selected fields,
62 member-day rows and two ensemble means. The measured pilot implies about
47.3 MB transferred for two days, with date-dependent compression and retries
still to be measured.

### 10.2 Conditional additions

Choose additions only to answer a named unresolved question, with dates and
cost frozen before retrieval:

| Question | Conditional sample | What it can establish |
|---|---|---|
| Is the CFS variable/stream mapping correct? | One identified native example per required parameter and stream, followed by complete UTC days if worthwhile | Field identity and temporal conversion, not multidecadal completeness |
| Is the CFS continuation continuous? | Windows straddling the identified January 2011 and March/April 2011 boundaries | Gaps, overlaps, grid/stream changes and conspicuous discontinuities |
| Does precipitation integration work on nonzero values? | A predeclared older winter window, with a fixed fallback window if all values are zero | Positive-value numerical validation, not representative forecast skill |
| Does soil sampling alter the statistic? | A short contiguous window with hourly values and the four matched endpoints | Differences between sampling conventions |
| Are wet/dry or frozen conditions relevant? | Declared older calendar windows, using eligible products; assess local relevance first | Descriptive behavior within those windows |
| Is more eligible ERA5/GEFS overlap recoverable? | Check a specific additional archival route before acquiring values | A revised availability intersection, not an assumed release date |
| Do later origins permit a different historical prefix? | Metadata checks for declared representative later origins | Feasibility of a separately specified origin-dependent availability rule |

Any later-origin rule must be defined reproducibly before it is applied.
Do not revise the first origin's source conversion using later realizations.
An expanded seasonal adjustment would require appropriate eligible seasonal
data; the initial sample does not supply it.

GEFS reforecasts could be considered only in a separate proposal establishing
their editions, release, members, initialization, grid and time convention.
They are not an automatic extension of the operational 31-member overlap.

### 10.3 Two different kinds of boundary records

Physical daily construction needs preceding precipitation intervals and
next-day soil endpoints. Later covariate lags may require additional days
before January 1993. Keep these requirements separate. Stage 1 records the
available antecedent coverage; it does not select the eventual lag structure
or fill its missing values.

## 11 Deterministic tests and independent checks

Use synthetic fixtures with analytically known answers, an independent
reference calculation and selected real native examples. Do not validate the
same conversion by calling it twice under different names.

| Test group | Required cases and expected behavior |
|---|---|
| Scope | Only declared dates, variables, URLs and point indices; a changed source/configuration identity is rejected |
| Historical evidence | A later edition fails its cutoff; unknown identity remains UNKNOWN; a date-only release retains its precision |
| Per-variable availability | September precipitation plus October soil can satisfy September 30 dependencies; October precipitation is not made eligible by earlier soil |
| Subset response | Correct status but HTML/login content, ignored constraints, extra variables or global dimensions must fail |
| Transport | Unexpected redirect, compression, oversized/truncated response, wrong range, changed ETag and transient errors preserve evidence and allowance charges |
| Packed values | Fill masks applied correctly; scale/offset applied exactly once; valid zero is not a missing-value sentinel |
| Physical values | Finite nonmissing values; precipitation nonnegative within declared packing tolerance; volumetric soil fraction within 0–1 within declared precision; source-specific porosity used as an additional diagnostic where established |
| Coordinate orientation | Ascending/descending latitude, −180–180 versus 0–360 longitude, reversed axes, wrong cell and deterministic tie handling |
| Grid and mask | Selected native center and layer verified; a masked point cannot silently change to another cell |
| Native identity | Parameter code, total/liquid convention, level, grid, model, experiment and analysis/forecast stream checked |
| Calendar | January carry-in, month/half-month boundaries, leap day 2000, synthetic non-leap century and explicitly rejected noleap substitutions |
| Initialization and validity | Reference time plus lead equals validity; equal validity with different initialization remains distinct |
| Rate intervals | Missing, duplicated, overlapping, unequal-duration and zero-step intervals; every UTC-day duration covered exactly once |
| Midnight pulse | An amount over 23–24 UTC belongs to the day that interval covers, despite its next-day endpoint |
| Known CFS metadata issue | A rate falsely labelled instantaneous remains unresolved until the selected corrected edition or a documented applicable repair is established |
| Soil endpoints | Exactly 06, 12, 18 and next-day 00 UTC; shifted or missing instants cannot yield a complete daily statistic |
| Soil depth | Native layers retained separately; approximate weights sum to one and output stays between components; approximation is never labelled native |
| GEFS completeness | Missing member/field/endpoint, duplicate member, mixed issue or wrong depth prevents a complete ensemble mean |
| Arithmetic | Independent rate integration, amount summation, four-point soil mean and 31-member mean; linear aggregation commutation when supports match |
| Resume | Verified cache makes no new request; stale hashes or changed scope fail; prior bytes and failed reads remain charged |
| Concurrency | One writer per output; at most two source workers in aggregate, not two independently in each source process |
| Replay | Re-decode retained native values offline; reproduce canonical columns, values, ordering and status without changing original receipts |
| Reporting | Metadata-only, diagnostic-only, partial and qualified rows cannot be collapsed into a complete/adopted result |

Minimum analytical fixtures:

1. A constant rate of 1/3600 kg m−2 s−1 over 24 hours gives 24 mm.
2. The same rate over unequal disjoint intervals covering 24 hours still gives
   24 mm; a fixed multiplier per record must fail.
3. A single midnight-ending pulse goes to the correct interval-defined day.
4. Four soil values 0.1, 0.2, 0.3 and 0.4 give 0.25.
5. ERA layer values 0.2 and 0.4 give an approximate depth-weighted value 0.26.
6. A verified 0–10 cm water mass of 20 kg m−2 gives fraction 0.2.
7. Member daily precipitation values 0 through 30 mm average to 15 mm; removing
   one member fails completeness rather than changing the denominator.

Set numerical tolerances from native packing, source precision and conversion
rounding before comparison. Exact deterministic replay can require byte or
value identity. Two different weather products must not be required to agree
to machine precision.

Preserve and flag invalid or suspect values; do not silently clip, zero-fill,
delete outliers or winsorize. Review an unusually large but physically possible
precipitation amount against native records rather than imposing an arbitrary
upper rejection threshold. A physically invalid required value prevents a
qualified complete daily result until resolved.

For real subsets, cross-check selected point/time values through an independent
decoder or bounded second access route when feasible. Two access routes to one
current parent validate extraction; they do not prove that parent's historical
edition. Preserve this distinction in the report.

## 12 Scientific comparison and limits

### 12.1 Descriptive quantities

Compare only rows with matched target intervals and explicitly recorded source
support. Report sample size, dates, eligibility class, lead, grid and missingness.

For precipitation, report daily amounts and differences, period totals,
mean/median difference and MAE. With adequate nonconstant samples, also report
RMSE and correlation. Wet-day frequency, event totals and event timing require
predeclared physical thresholds and suitable contiguous data. A possible
proposal is 1 mm/day for an event summary with 0.1 mm/day as sensitivity; those
thresholds must be fixed before values are inspected.

For soil, compare native layers, any proposed depth approximation, matched
four-instant means and the separate hourly-mean sensitivity. With sufficient
contiguous data, examine distributions, persistence, increments, precipitation
wetting response and drying behavior. Distinguish paired-source differences
from changes between independent GEFS initializations.

Examine precipitation and soil jointly, since later regressors may use both.
Check aligned dates and plausible wetting responses without imposing a
deterministic relationship between different land models.

### 12.2 Interpretation

NLDAS, ERA5 and CFS are gridded model-based references, not direct truth at the
GEFS cell. A GEFS ensemble mean is a forecast expectation with smoothing and
lead-dependent errors. Lower variance, weaker extremes or a different wet-day
frequency can be scientifically expected. Do not force it to match realized
weather variance by rescaling.

An ensemble wet-event probability and a threshold applied to its mean are
different statistics. State which is being compared.

The first four ERA5 dates and two eligible-overlap candidates support
conversion checks and initial physical comparisons. They do not support
seasonal correlations, formal equivalence claims or empirical distributional
correction. If precipitation is constant or every day is dry, correlation and
wet-event metrics are not estimable; report that instead of zero or a favorable
score.

Do not use nonsignificance as evidence of equivalence. A later equivalence
analysis would require scientifically justified margins, adequate eligible
coverage, a sample-size rationale and treatment of serial dependence. A
bootstrap on two or five days does not solve those requirements.

Inspect source-transition differences without assuming that z-scoring,
dynamic coefficients or prior choices will repair them. The covariates enter
both the direct regression and transfer mechanism, so an unexplained shift
can affect both. Model response and performance remain for later calibration.

### 12.3 Rules for any proposed adjustment

The default Stage 1 comparison is in physical units without empirical
adjustment. If an adjustment appears necessary:

1. State the physical/statistical purpose and which source is mapped to which.
2. Establish adequate eligible development overlap at the relevant origin.
3. Specify the transformation and fitting procedure before using it.
4. Separate fitting and evaluation information under the later calibration
   design.
5. Propagate the transformed definition consistently through historical and
   forecast predictors and document its remaining uncertainty.

If overlap is insufficient, do not estimate the adjustment. The next decision
may be an unadjusted prototype under an explicitly accepted assumption, a
different source/boundary, or further specific recovery. Such a prototype is
not proof of broad empirical compatibility.

## 13 Reuse and new implementation required for a later execution

| Existing component | Reusable part | Restriction |
|---|---|---|
| [ERA5 inventory](../../scripts/qualify_era5_historical_archive.py) | Listing identities, dates, replacement review, frozen-specification checks | Metadata only; it does not decode daily weather |
| [NLDAS daily qualification](../../scripts/qualify_nldas_daily_comparison.py) | Design patterns for masks, explicit units and boundary checks | Its mass conversion and variable definitions are NLDAS-specific |
| [GEFS daily qualification](../../scripts/qualify_gefs_daily_comparison.py) | Exact fetch, native decoding and daily member arithmetic | Its existing task planner authorizes January 1–2 only |
| [GEFS pilot preparation](../../scripts/prepare_gefs_prior_cycle_release.py) | Cumulative allowance, cache identities, schema checks and replay | Its current execution scope is the completed January 23 pilot |
| [Four-day comparison](../../scripts/summarize_daily_weather_comparison.py) | Receipt binding and physical-unit summaries | Dates and source definitions are fixed to that earlier comparison |
| [Existing ERA5-Land downloader](../../scripts/build_era5_soil_moisture_point_series.py) | Limited request-construction reference | Different product; drops missing rows and normally removes monthly originals; unsuitable unchanged |

A later implementation should add a separately scoped ERA5 numerical decoder
and UTC aggregator, a fixed two-date GEFS overlap specification, and a
source-neutral comparison reader. Preserve the old executed sources and
receipts. Future captures use the corrected canonical CSV serialization.
Replay of the completed pilot must use its preserved capture checkout and
recorded source identities, not the new qualification implementation.

Use a new worktree and runtime directory; freeze executed code, helper
dependencies, configuration, request list and expected dimensions before
network execution. Default commands should print the plan offline. Explicit
execution must not expand dates, sources or budgets.

Direct remote dataset opening can make hidden lazy requests. Prefer explicitly
bounded responses decoded from retained bytes, or a client whose complete
requests and byte reads are recorded. A successful HTTP status does not prove
that a constraint was honored. Apply fill values before physical conversion,
and retain actual coordinate/time arrays needed to reproduce point selection.

## 14 Proposed first execution package

This is a new proposal, not a continuation of the completed 1.5 GB allowance.
Before execution, freeze exact URLs/constraints or native indexed tasks,
expected sizes, date dependencies and permitted source roles.

| Resource | Proposed limit |
|---|---:|
| Additional source-response bodies | 100,000,000 bytes |
| Metadata and route checks | 10,000,000 bytes within the total |
| ERA5 point/subregion subsets | 10,000,000 bytes within the total |
| Two complete GEFS daily examples | 65,000,000 bytes within the total |
| Unallocated reserve | 15,000,000 bytes within the total |
| Concurrent source workers | At most two overall; one paced collector per source |
| Request attempts | At most two per planned request; retries count against all limits |
| Retained new runtime output | At most 1 GiB |
| Free-space reserve | At least 20 GiB |
| Source requests | At most 1,200, including metadata, HEADs, attempts and retries |

The 248 GEFS object tasks normally require 744 GET requests: one index and
two selected messages per task. Freeze the remaining metadata/subset request
count within the package limit. This leaves 456 request attempts for all other
metadata, subsets, HEADs and retries. The two-attempt rule never overrides the
1,200 total ceiling. Exceeding a request limit yields an incomplete receipt,
not an automatic extension.

Within the metadata allocation, CFS receives one targeted availability,
edition and route pass. A CFS numerical package is conditional on a useful
route and a separately explicit manifest/allowance; the reserve is not implicit
permission to start it. The same applies to extra wet/dry windows or all five
September overlap days.

Use per-response caps, finite timeouts, a finite request list and documented
backoff for a permitted transient retry. Count partial/error reads and retain
conservative charges where their size is unknown. An interrupted run resumes
the same scope and cumulative allowance. Verify cache identity before reuse.

Stop on an ignored subset, unbounded response, unexpected authentication,
unapproved redirect, unresolved interval, source mismatch, exhausted allowance
or free-space breach. Keep negative evidence. Do not substitute full monthly
global downloads, fewer GEFS members, interpolation or a different issue.

Use one bounded metadata pass and one numerical package. The execution window
and a progress-stall limit should be set from the frozen request list before
launch; a proposed two-hour wall-clock allowance for this small package can be
reviewed against the measured per-request costs. Do not promise a finish time
from body size alone.

No new institutional messages are included. A useful specific recovery request
would require separate explicit instruction.

## 15 Outputs and reproducibility

Retain compact daily tables and source metadata by reference rather than
repeating every long URL and attribute in every row.

| Output | Required content |
|---|---|
| Request manifest | Exact scope, sources, dates, constraints, expected shape/size and caps |
| Source manifest | Parent/edition identities, original/current locators, grid, variables, release and revision evidence |
| Availability register | Per-variable dependency, availability interval, cutoff, PASS/FAIL/UNKNOWN and reason |
| Qualification matrix | Separate historical, physical, numerical, sample/full-coverage and adoption statuses |
| Native point table | Values, units, coordinates, layer, initialization, valid time and interval; masks retained |
| UTC daily table | Defined quantity, date, aggregation rule, native count and supporting identities |
| GEFS member table | Both complete 31-member daily sets and member identities |
| Paired comparison | Matched dates, source-specific support, lead, edition eligibility and explicit diagnostic status |
| Request ledger | Attempts, timestamps, outcomes, observed/conservative bytes and cached reuse |
| Execution receipt | Actual commands, environments, versions, completion counts, failures, resources and unchanged references |
| Offline replay receipt | Native re-decoding and independent daily/member/mean reproduction with zero network requests |
| Decision report | Evidence matrix, plots, remaining assumptions, recommendation and next acquisition proposal |

Keep the small native subsets and indexed GRIB messages for this qualification.
No deletion of existing evidence, fits or reference inputs is needed. Store
large or private artifacts outside git; repository documentation links to
compact manifests and the runtime evidence.

Suggested figures are a native-time/UTC-interval example, paired precipitation
and soil panels for comparable dates, and contiguous transition/sampling
diagnostics when acquired. Do not connect isolated dates across years as a
time trajectory or imply seasonal evidence from four examples.

The report must reproduce source values, daily arithmetic and comparison
tables offline. Compare independent reference calculations using declared
precision tolerances. Confirm that current tested code and captured source
identities remain unchanged and that all negative results are still visible.

## 16 Decision rules

Use a hierarchy of criteria rather than a weighted score that can compensate
for an ineligible edition with a low download cost.

1. **Historical eligibility and physical definition.** A production candidate
   needs adequate edition/availability evidence and a known quantity. A known
   later edition or incompatible variable fails; unknown evidence remains
   unresolved.
2. **Numerical integrity and feasibility.** Require passed processing tests,
   complete sample coverage, a reproducible route and a credible path to
   complete history.
3. **Scientific consequences.** Compare depth approximation, support, source
   transitions, phase, lead and empirical overlap. Prefer fewer unsupported
   assumptions, without treating similar institution names or correlation
   as proof of equivalence.
4. **Acquisition and retention cost.** Compare measured bytes, requests,
   processing and storage only among scientifically admissible options.
5. **Owner decision.** Present the preferred candidate, alternative, remaining
   conditions and what a further package would actually establish.

Possible outcomes:

| Outcome | Next action |
|---|---|
| Candidate has sufficient evidence for further qualification | Propose its complete-history acquisition and one prototype input bundle, conditional on full-calendar verification |
| Candidate is physically interpretable but an approximation or limited-overlap assumption remains | Present that assumption explicitly for agreement; do not relabel it empirical equivalence |
| A specific recoverable record would resolve the remaining question | Propose one finite follow-up with exact requests and resources |
| Required historical identity or availability cannot be established | Keep the candidate diagnostic-only under the current rule; owner may choose another source or explicitly revise the study contract |
| Deterministic processing fails | Correct and recheck the isolated implementation before interpreting source differences |
| No candidate meets the requirements | Close Stage 1 with the precise unresolved conditions and a reviewable decision; do not fabricate a complete release |

Never mark original NLDAS recovery complete to admit ERA5 or CFS. A revised
source-specific contract preserves the previous requirement and decision trail.

## 17 Completion and connection to later work

Stage 1 is complete when its finite investigations and relevant tests have
either passed or produced a documented stop, and the source decision is
reviewable. Required closeout items are:

- Original-edition and cutoff-availability results for each candidate variable.
- Verified or explicitly unresolved native intervals, units, layers and point.
- The fixed sample's exact values and completeness, with diagnostic-only rows
  separated from eligible comparisons.
- Deterministic test results and actual offline replay evidence.
- The overlap calculation and limits on any empirical compatibility claim.
- A recommendation, alternative, assumptions and named owner decisions.
- A measured plan for older history, recent history and remaining forecast
  paths, with separate costs and a compact retention policy.
- Preservation checks for the article, reference fits, existing input bundles
  and pre-existing workspace changes.

The earlier 33.1 GB estimate covers only the remaining 50 revised forecast
paths. It does not include the common older historical series, the proposed
recent historical GEFS series, retries or any new CFS investigation. Cost
those components separately and deduplicate exact issue/field/time identities.

After the scientific source decision, input qualification and bounded all-nine
model checks can proceed alongside the later calibration discussion. Real-data
model checks retain the agreed 2010-to-cutoff restriction; a full-history
1993-to-cutoff fit still requires named approval. Stage 1 neither chooses
statistical settings nor guarantees hydrological forecast performance.

## 18 Review status of this plan

Three independent read-only reviews examined scientific definitions and
sampling, provenance and decision rules, and implementation reuse and resource
arithmetic. Their clarifications are incorporated above. This is a reviewed
plan, not an execution report: no new source values were retrieved, no proposed
tests were run and no source was adopted while preparing it. The 393 passing
tests in Section 2 belong to the completed earlier preparation package.
