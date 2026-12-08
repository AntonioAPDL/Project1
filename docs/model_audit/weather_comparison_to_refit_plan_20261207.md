# Plan from weather comparison to model calibration and refitting

Date: 7 December 2026, America/Los_Angeles.
Repository baseline: 3215f83ca9a078372cac944d132c7121ee4c1968.
Status: broad staged plan; the initial bounded daily comparison is complete.
The [execution record](daily_weather_execution_20261207.md) distinguishes
completed work from pending scientific decisions and fitting approval.

The [historical weather recovery and forecast preparation plan](weather_archive_recovery_plan_20261207.md)
now refines the next source stages. Its parallel archive investigation and
bounded GEFS preparation proceed independently of the pending NASA response.
The [new execution report](weather_archive_recovery_execution_20261207.md)
records their results; this broader plan retains the later scientific and
fitting dependencies.

**Owner decision during implementation:** older NLDAS history requires recovered
original editions. The current NetCDF archive is a physical-comparison reference
and cannot be adopted under an assumed numerical equivalence. The
[recovery review](original_nldas_recovery_20261207.md) governs that next step.

Complete the daily weather comparison first, agree on the historical information
and observation policies, and then prepare versioned inputs alongside model
qualification. Parameter selection follows those prerequisites. Named
full-history pilots and the subsequent fitting campaign require explicit user
approval. Existing article results, reference fits and released input bundles
remain the references until a separately reviewed replacement.

## 1 Current position and scope

| Component | Established position | Remaining work |
|---|---|---|
| Earthdata access | Owner authorized NASA GESDISC DATA ARCHIVE; four native metadata responses and four small native subsets succeeded | No additional account setup is needed for the tested route |
| NLDAS physical definitions | Sampled precipitation amounts, total soil water, coordinates, time bounds and masks are decoded | Complete daily values, overlap comparison and historical edition eligibility |
| Previous day GEFS candidate | Archive inventory and sparse native probes support the proposed issue timing | Complete member and interval qualification, daily aggregation and coverage across the required study |
| Gauge observations | UTC daily construction was examined in five short windows; 12 of 15 days meet the strict fixture rule | Quality policy, missing boundaries, complete coverage and historical publication assumptions |
| Direct regression plus transfer | Opt-in implementation and bounded checks exist for all nine models | Qualification with new inputs, unavailable observations and the complete output producer |
| Compact outputs | Version 2 readers, finalizers, forecast plots, score replay and model identity checks exist | Actual fit through compact export; endpoint parameter plots and exact restart remain unqualified |
| Study calendar | 51 origins are registered; the common 1993 start is selected | A new qualified input release and agreement on statistical settings and fitting density |
| Calibration and new refits | The new campaign has not started | Scientific decisions, qualification, measured pilots and approval |

The primary evidence is the [authenticated NLDAS execution record](nldas_authenticated_access_execution_20261207.md),
[native comparison requirements](nldas_gefs_point_comparison_requirements_20261207.md),
[historical input qualification](historical_input_qualification_execution_20261207.md),
[direct regression execution record](direct_regression_transfer_execution.md)
and [compact capability record](compact_capability_update_20261207.md).
This plan organizes the next work; dated execution records retain their original
scope and results.

### Settled choices

- All nine variants use a common historical start of 1993-01-01.
- Origin T has an information deadline of T 23:59 UTC; targets are T+1 through
  T+28. This is the retrospective study clock.
- Historical inputs must reconstruct publication availability. Any necessary
  alternative source requires agreement. For older NLDAS, only recovered
  original editions are accepted.
- The approved GEFS candidate uses 00 UTC on T−1 and arithmetic means of all
  31 members on the physical scale. Future weather uses issued forecasts.
- Direct regression supplements transfer effects, with shared direct coefficients
  across gauge and product observations and configurable near-static evolution.
- M-T0 retains historical transfer through T and direct effects throughout;
  it removes transfer beginning at T+1. The new univariate quantile route uses
  recursive discount evolution.
- Changes in inputs and specification eventually require all nine variants,
  including the Gaussian models, to be fitted under the new study.
- Full-history pilots and reference replacement require named approval.

Numerical prior scales, discounts, lambda, feature definitions, c, epsilon and
their selection procedure remain decisions for the user. Earlier candidate
grids and fit budgets are proposals, rather than accepted settings.

## 2 Stages and dependencies

| Stage | Work | Required result before advancing |
|---|---|---|
| 0 | Freeze the scope and protected references | Baseline, source evidence and separate output locations recorded |
| 1 | Complete a bounded daily weather comparison | Reproducible physical values with explicit member and source qualification |
| 2 | Agree source editions, candidate weather representation and UTC observation policy | Written policies and a candidate assembly recipe; final compatibility remains subject to stage 3 |
| 3 | Prepare versioned inputs | Complete calendar, qualified weather paths, source-specific observation masks and publication records |
| 4 | Qualify inference and compact production on declared fixtures | All nine models handle the new observation schedule and reproduce retained forecasts and scores under those methods/settings |
| 5 | Agree statistical selection and assessment protocol | Candidates, scoring, chronology and budgets fixed; the selected production method and effective-control interfaces qualified |
| 6 | Approve and measure named full-history pilots | Observed time, memory and storage costs support a campaign decision |
| 7 | Run approved calibration and freeze specifications | Common-origin comparisons, quantile confirmation and a signed selection record |
| 8 | Run later assessment and review replacements | Frozen settings assessed across approved origins; all required variants complete |
| 9 | Integrate reviewed results | Consistent article, appendix, figures and reproducible result release |

Stages 1 and 2 can be accompanied by gauge/source documentation, synthetic
availability-mask design and compact producer preparation. After the source
choices and retrieval budget are agreed, input preparation in stage 3 and
algorithm qualification in stage 4 can proceed in parallel. Full-history
fitting waits for both, as well as the stage 5 statistical agreement.

## 3 Stage 0 Preserve references and bound the work

Record the workflow revision, article revision, existing input manifest
identities and current reference-result identities before implementation.
Keep all new downloads, candidates and diagnostic results in new directories
outside the reference release. Preserve prior failed attempts and receipts.
No existing fits are selected for deletion.

Use one source inventory shared across origins. Deduplicate identical native
objects and historical weather days before retrieval; store shared histories
once and reference them from origin-specific views. Preserve source-version
differences rather than replacing all NWM history with a universal version.
Keep the four approved earlier-issued NWM historical-fill exceptions labelled.

Each execution stage needs a fixed request or run list, byte or compute limits,
source/configuration identities, a status receipt and an explicit stopping
condition. A source failure produces an incomplete qualification record; it
does not trigger a silent source substitution or a model run.

## 4 Stage 1 Complete the daily weather comparison

### First finite comparison

Start with two cached targets and two fresh targets, selected before inspecting
their daily precipitation:

| Target day | GEFS issue at 00 UTC | Initial use |
|---|---|---|
| 2020-10-03 | 2020-10-01 | Reproduce daily arithmetic from the existing cache; verify its provenance |
| 2020-10-22 | 2020-10-20 | Repeat at the later cached date |
| 2021-01-01 | 2020-12-30 | Obtain a complete native-qualified 31-member daily pair |
| 2021-01-02 | 2020-12-31 | Repeat over a contiguous winter and year-boundary interval |

All targets precede the first calibration origin, 2021-01-23. Do not label
them wet or dry until the reference values are available. Historical edition
eligibility remains a separate requirement.

The October cache contains the required member values but lacks complete
native accumulation and source metadata. Sparse native agreement validates
the sampled messages only. Either retain the October comparisons as provisional
or qualify every required field before calling their all-member means fully
qualified. January provides the first two fully qualified daily comparisons
if the October evidence cannot be recovered.

### Quantities to compare

For target day d, use the UTC interval from d 00 to d+1 00:

1. **NLDAS precipitation:** sum 24 FORA Rainf previous-hour amounts ending at
   d 01 UTC through d+1 00 UTC. The sampled units are kg/m², equal to mm;
   do not multiply these amounts by 3,600.
2. **NLDAS soil:** convert NOAH SoilM_0_10cm from kg/m² to volumetric fraction
   by dividing by 100. Average d 06, 12, 18 and d+1 00 UTC. A 24-hour mean,
   if later requested, is a separate sampling diagnostic.
3. **GEFS:** use issue d−2 at 00 UTC and endpoints f54/f60/f66/f72. Sum each
   member's four disjoint six-hour APCP increments and average its four
   instantaneous 0–0.1 m soil values; then average the 31 daily member values.
4. Preserve native missing values and reject duplicates, shifted intervals,
   incomplete members, wrong depths or unqualified conversions.

Keep the selected supports explicit: NLDAS 37.0625 N, −122.0625 and GEFS
37 N, −122. No silent neighboring-cell replacement, area averaging or
interpolation. The comparison is in physical units before standardization,
products or antecedent features.

### Retrieval and storage budget

The four days require 112 nominated NLDAS field/granule point subsets
(24 precipitation plus four soil endpoints per day). Two fresh GEFS days need
248 native object tasks containing 496 selected field records. Measured sparse
probe costs suggest approximately 49 MB for those two GEFS days and about
4 MB for the NLDAS subset package; exact costs depend on encoded messages.

Recommend a first package capped at **75 MB of additional source-response
bodies**, including cache checks. With the existing known total of 22,231,497
bytes, that would remain below the earlier 100 MB total ceiling under the same
accounting. Freeze and review the request list before execution; this plan
does not spend that allowance. Authentication and HTTP/TLS overhead are outside
that source-body accounting.

Fully re-extracting all four days would instead cost approximately 103 MB
before reserve. A proposed 120 MB package would require a separate budget
decision and a revised cumulative allowance. Do not silently use that larger
scope when the October cache fails qualification.

Use at most two retrieval workers, bounded reads and retries, and explicit
scratch/retention limits. GEFS byte ranges contain encoded global field
messages from which one cell is retained; they are not server-side point
subsets. Avoid complete multifield objects and bulk archive downloads.
NLDAS constrained NetCDF is the already qualified subset route. A time-series
service is worth qualifying later for efficient long-history retrieval only
after exact units, cells and time intervals agree with native subsets.

### Required output and escalation

Produce one compact daily comparison table with physical values, each source's
cell and identity, UTC bounds, transformations, all-member counts, masks and
qualification status. Retain native evidence and receipts separately. Plot
daily precipitation and soil levels/changes on common scales; report
differences, precipitation occurrence and soil wetting/drying descriptively.
These samples establish daily extraction and initial compatibility.

If broader source continuity remains unclear, propose fixed blocks
2020-10-03–24 and 2020-12-20–2021-01-02, a total of 36 days. This is a
separate retrieval decision. First inventory the cache and estimate the complete
request cost. Neither block guarantees useful wet-event coverage. If events
remain sparse, agree on an additional date-selection rule using eligible
reference information before looking at hydrological model performance.

Do not require an ensemble mean to reproduce realized-weather variability.
Do not fit a source adjustment from these four days. Any later adjustment
needs adequate eligible overlap, a stated physical interpretation and
calibration-only estimation.

## 5 Stage 2 Agree sources and observation policies

### Historical weather and editions

The leading candidate remains older NLDAS history followed by issued GEFS
history and issued GEFS forecasts. Adoption depends on the physical comparison
and edition evidence, as detailed in the
[historical weather recommendation](historical_weather_recipe_recommendation_20261207.md).
Matching institution and soil depth helps, but does not remove differences
between land models, cells or forecast leads.

Prepare a source-by-origin register distinguishing:

1. Recovered earlier numerical editions with publication evidence.
2. Documented equivalent reconstructions with explicit remaining stability
   assumptions.
3. Current retrospective products with unestablished original equivalence.
4. Unresolved or unavailable components.

The accepted historical-publication rule remains in force. The user has
declined class 2's unverified stability assumption for older NLDAS and requires
recovered original editions. Keep that release unqualified until eligible
originals are recovered or a different source is separately agreed. Do not
label class 3 as verified historical information.

For the fixed GEFS history boundary, examine the first eligible issue after
the model-version change. With the proposed d−2 rule, 2020-09-26 is the first
candidate target from the 2020-09-24 issue; coverage is not yet established.
Freeze the boundary from source evidence rather than hydrological scores.
The d−2 historical lead rule itself still requires agreement. The later
forecast leads remain different even when the first-target lead matches.

Current NLDAS for 2022-08-01–2024-03-01 includes a documented later rerun.
Do not use those editions as original operational releases. Older-container
conversion evidence also does not prove unchanged numerical values everywhere.
Bound further archive recovery attempts by the prospect of obtaining new
evidence rather than repeatedly retrying an obsolete endpoint.

### UTC gauge and discharge observations

Agree whether to adopt UTC gauge targets and the deterministic daily-averaging
rule. Resolve native qualifiers, including the unmapped [91] code, and choose
the maximum internal gap and treatment of missing midnight boundaries.
If interpolation is permitted, define a bounded bracket, prohibit extrapolation
and qualify it separately. Preserve the existing strict 12/15 result.

Current approved USGS values do not by themselves recover the provisional
values available at historical deadlines. Record the accepted numerical-edition
assumption. A completed UTC day T ends after T 23:59, so interval completion
alone cannot make that whole measured day available at the selected deadline.

For NWM and GloFAS, retain native interval definitions, model-version matches,
member/source identities and source-specific publication evidence. Preserve
the distinction between measured completed days and earlier-issued forecasts
used as historical fills. The NWM v2.1 June 2021 public-route/edition question
remains unresolved; an object timestamp alone does not close it.

### Weather conditioning decision

Recommend qualifying a complete deterministic weather path as the smallest
extension of the current conditional state model. Direct effects and transfer
evolution both need finite weather features on every daily transition.
Predictive uncertainty would remain conditional on that path; using an
ensemble mean does not integrate weather uncertainty.

A latent-weather model or scenario integration would be a separate scientific
extension. An unavailable response can be masked; an unavailable covariate
cannot be repaired by that response mask. Agree this distinction before input
release.

Stage 2 ends with a short decision record covering source support, editions,
historical lead rule, source boundary, UTC gauge construction, quality/missingness
and weather conditioning. This permits candidate assembly; four daily pairs
do not establish long-history compatibility. Final source adoption requires
the stage 3 diagnostics, with a broader overlap comparison if needed.
Unresolved sources stay unqualified.

## 6 Stage 3 Prepare versioned inputs

Keep the full daily state calendar from 1993-01-01 through T, with any explicitly
needed earlier weather carry-in for lagged or antecedent features. Do not
confuse that calendar start with the first actually observed likelihood row.

Each origin release must contain or reference:

- Issue, valid-interval and publication/availability times, source version,
  edition evidence and quality status for every observation component.
- Separate observed/available masks for gauge and each product. Preserve
  later available products even when the gauge is unavailable.
- Complete finite historical, bridge and forecast weather paths, with historical
  versus forecast-derived rows distinguished and their actual issues retained.
- Feature names/order, physical units, lags, products, transformations, scaling
  period and direct/transfer assignment. Estimate preprocessing only from
  eligible historical information.
- All forecast member counts and targets, and an identity linking each view
  to the shared source data.

Qualify first one calibration origin and the difficult source-version/day-boundary
cases. Expand only after these pass. The previous-day 28-day GEFS path ends
at f720, not the f696 used by the older same-day specification. It requires
112 six-hour endpoints per member: 3,472 paired-field native objects and
their 3,472 indexes per origin. Deduplicate shared requests before budgeting;
the sparse existing probes are not complete paths.

Before final source adoption, examine long-history coverage, missingness,
seasonal ranges, physical outliers and behavior around the source boundary
and documented reference-method changes. Use eligible paired overlap to assess
source differences; separated historical periods alone do not identify a
source effect. Any source adjustment must be separately agreed and estimated
from permitted earlier information. If the evidence remains inadequate, keep
the input release provisional and expand the bounded comparison before fitting.

The shared issued-input loader currently requires complete finite historical
responses and the older weather-source identities. Add a new schema and
source policy rather than relabelling the new inputs to satisfy that guard.
Use publication masks, not a blanket lag applied to every source.

Accept a release only when target intervals, masks, features and source identities
agree across all nine model variants. Preserve the 51 existing releases.

## 7 Stage 4 Qualify inference and compact production on fixtures

First qualify the changed algorithms and output path using explicitly declared
fixture methods and settings. Stage 5 then closes the scientific method/support
decision and verifies its actual effective-control interface. If that decision
changes a tested route, complete the affected production qualification before
any stage 6 pilot; fixture success does not certify an untested method.

### Unavailable observation inference

Extend the theory/source map before modifying each affected coordinate.
Gaussian multivariate row selection is useful existing machinery, but the
complete loaders, fit, sampler and export still require qualification.

On a date without an observation, preserve state prediction and its uncertainty.
Do not insert a predicted gauge value as a measurement. Gaussian univariate
observation-variance counts and sufficient statistics must remain unchanged.
For AL/exAL, mask observation-linked latent factors, likelihood terms, scale
and skewness updates, counts, initialization and diagnostics consistently.
State-transition, state-prior and state-entropy terms remain on unobserved dates.

Retain joint conditioning on available issued product members in multivariate
synthesis. Propagate full covariance through any pre-T bridge and date the
forecast covariance anchor at the actual T endpoint. Keep Gaussian univariate
common-variance units and the accepted recursive univariate quantile evolution.

Independent small checks must cover complete-input parity; missing gauge with
products present; one missing product; all missing observations; internal gaps;
and contiguous unavailable tails. Verify full covariance, observation counts,
calendar dates and R/native agreement. Check direct effects throughout,
historical transfer through T, M-T0 removal at T+1, and NWM's day-8/day-9
boundary anchored to T rather than the latest measured gauge date.

### Numerical method and effective priors

Reuse completed optimization evidence and qualify the newly changed paths.
Separate numerical equivalence from any statistical-method change.
The structured joint scale/skewness candidate remains guarded to synthetic
inputs of at most 512 history rows. Do not bypass that restriction for a
real-data pilot; promotion requires separate derivation, support decisions and
production qualification.

Record requested and effective discounts and covariance priors. Existing
clamps/defaults can prevent a request of 1−1e−10 from becoming that effective
discount. Different Gaussian and quantile c/epsilon formulas need their own
interpretations, especially when state dimension changes.

If a real-data code diagnostic is necessary, use a named bounded subset
within 2010-01-01 through the chosen cutoff, such as 2022-12-25. It is a
diagnostic specification and does not select parameters or substitute for
the later common 1993-start study.

### Compact production

Qualify the complete fit → forecast → synthesis where applicable → export →
reload → score/figure path for all nine models, with all seven quantile
constituents for each AL/exAL variant. Current reader/finalizer fixtures alone
do not demonstrate this complete production path.

Retain exact final forecast values, seven predictive quantiles, target/scale
definitions, per-target scores, numerical status, effective settings, feature
and input identities, source/build identities, seeds, resource measurements
and the prespecified scientific summaries.

For companion empirical scores, retain the forecast-only matrix actually
scored. A 2,000-by-28 float64 matrix is 448,000 bytes before compression;
2,000 is an illustration, not an adopted new sample count. Quantiles alone
cannot reproduce empirical CRPS. Distinguish marginal samples or grids from
joint trajectories.

Avoid routine full historical draw cubes and duplicated histories/scales.
Keep selected historical component summaries and joint contrast uncertainty
needed for figures. Preserve random-number traversal during a storage-only
equivalence check; skipping draws is a separate sampling change if it alters
the stream. Retention changes must not change inference.

Predictive plotting, endpoint summary retention, parameter plotting, exact
restart and unrestricted resynthesis are separate capabilities. The minimum
release needs score replay, predictive plots, truthful summaries/status and
a bounded cold-retry policy. Exact restart is optional and must not be claimed
without a save/reload/continue comparison. Parameter VB intervals remain
distinct from predictive intervals.

## 8 Stage 5 Agree the statistical protocol

The user will specify or approve the parameter-selection procedure after
source and algorithm preparation. Prepare the following decisions together,
since features, lambda and priors interact.

| Decision | Recommended basis for the discussion |
|---|---|
| Covariates and direct/transfer allocation | A small physical basis of precipitation, soil, justified lags/products; check direct/transfer identifiability and scaling |
| Climate component | Omit from the candidate issued-input study unless an eligible future-path rule is explicitly adopted |
| Lambda | A small interpretable range around the user's suggested 0.97; consider persistence and coefficient-prior scaling jointly |
| State discounts | Separate named blocks, with configurable near-static direct effects; verify effective values and attained innovation covariances |
| c and epsilon | Route-specific covariance-anchor and concentration interpretations; c=1 and epsilon=365 remain proposals |
| Remaining priors | Proper direct coefficient priors and explicit observation/scale/skewness/support settings |
| Numerical approximation | One production-qualified method held fixed during a scientific comparison |
| Candidate budget | Staged finite candidates and equal declared comparison opportunities; no unrestricted Cartesian search |

For the quantile multivariate update
W_new = (epsilon c W_T + U)/(epsilon+1), epsilon=365 gives 365/366 anchor
weight in that update. It does not mean that 365 independent daily innovations
were observed, nor does the same number give the same Gaussian prior.
The [parameter semantics register](quantile_parameter_semantics.md) governs
these distinctions. c and epsilon are multivariate forecast-covariance controls
and do not apply to U routes. Gaussian variance priors and AL/exAL scale priors
also require distinct interpretations. A 95% coefficient credible interval
alone should not determine feature selection when coefficients, products and
transfer effects are dependent.

A Gaussian M-T1 structural screen can reduce cost. Treat it as a proposal
generator: confirm the retained structure, discount behavior and quantile
priors in actual AL/exAL models. Initially examining lower, central and upper
quantiles can screen feasibility, but final synthesis and ranking require
the full seven-quantile grid at common origins.

### Chronology and comparison

Retain the proposed origin roles from the [detailed statistical plan](calibration_validation_plan.md):

| Role | Regular origins | Use |
|---|---|---|
| Calibration | 21, 2021-01-23–2021-11-19 | Select and confirm specifications |
| Separation | 3, 2021-12-04 / 2021-12-19 / 2022-01-03 | No routine fitting or selection |
| Assessment | 23, 2022-01-18–2022-12-14 | Evaluate the frozen procedure |
| Optional illustrations | 2021-11-12, 2021-12-21, 2022-05-11, 2022-12-25 | Separate from regular-grid aggregate scores |

The original 2021-01-23 case is already on the regular grid. The 51 registered
origins are not 51 mandatory fitting origins.

The last calibration verification ends on 2021-12-17. Freeze selection only
after eligible verification is available and before the first assessment
decision time. If the agreed publication rule prevents that, adjust the
boundary before analysis. Describe the exercise as retrospective; do not claim
that previously examined cases are an untouched prospective test.

Fifteen-day origins share 13 days of their 28-day target windows. Use paired
comparisons and dependence-aware uncertainty, with prespecified temporal-block
sensitivity. An embedded 30-day assessment subset can reduce cost or check
sensitivity, but its density must be chosen before reviewing assessment results.

### Scores and selection rules

Recommend discussing discharge-scale weighted interval score (WIS) on the
seven probabilities 0.05, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95 as the
primary finite-quantile objective:

S = (2/7) sum over tau of rho_tau(y − Q_tau).

With standard weights this is WIS for the median and central 90%, 60% and
30% intervals. Fix quantile estimation, transformation order and the final
predictive object. Keep explicitly labelled finite-forecast CRPS and log-scale
scores as possible companions. The existing scoring audit explains why
continuous raw-scale CRPS is problematic for an unbounded log-Student-t law;
finite saved-forecast scores are a different object. See the
[scoring derivation](calibration_validation_readiness_audit.md) and
[WIS source](https://doi.org/10.1371/journal.pcbi.1008618).

Agree on equal weighting of origins and either equal target days or the
previously proposed 50:50 weighting of leads 1–8 and 9–28. Fix numerical
eligibility, warning handling, retries, practical and numerical tie thresholds
and failure reporting before ranking. Use common origins and declared missing-run
rules; difficult cases must not disappear from a method's comparison set.

Keep a small fixed baseline set, such as eligible gauge persistence, seasonal
climatology, raw products over their supported horizons and one agreed
postprocessor. Do not consume a large second tuning budget on baselines.

Close this stage with the agreed method/support, candidate definitions and
effective settings resolved by the actual interfaces. Complete any resulting
changed-path checks from stage 4 before approving a full-history pilot.

## 9 Stage 6 Approve timing pilots and campaign resources

Prepare named pilot requests only after inputs, algorithms, compact production
and initial settings are qualified. Recommend one Gaussian M-T1 case and one
exAL M-T1 constituent at a representative calibration origin, followed by
additional routes only where their cost or memory behavior is not represented.
Each request states history, input identities, method, quantile where relevant,
iteration/time limits, workers, memory, scratch and retained-output limits.

These are full-history fits and therefore require approval. A single quantile
constituent does not time the complete seven-quantile synthesis; measure its
sampling/export overhead separately and retain uncertainty in projections.

Measure fit, sampling, synthesis and serialization time; peak memory; scratch;
retained bytes; numerical outcome; and successful independent reload. Set
concurrency from measured memory and available capacity, with numerical-library
threads controlled. A limit reached is a capped attempt, not a completed fit.
No defensible campaign ETA is available before these measurements.

Report later ETAs in America/Los_Angeles, with a range and the number of
pending, running, completed, capped and failed constituent fits.

## 10 Stages 7 and 8 Calibrate then assess

Run only the agreed finite candidate schedule. Use common calibration origins
for paired comparisons; confirm the full quantile grid and component behavior
before promotion. If a challenger is promoted, compare it with the finalist on
the same confirmation origins. Broader confirmation of a single selected
candidate is not a new competitive search.

Record the selected settings, alternative comparisons, source versions,
effective values and reasons for any deviation. Freeze feature/parameter
rules before assessment. Later posterior updates may use information that
has become eligible; assessment outcomes must not retune those rules.
Report stability by recorded season and product regime without selecting new
assessment-specific rules.

Run counts for one final configuration per variant are:

| Scope | Gaussian fits | Quantile constituent fits | Total solver fits |
|---|---:|---:|---:|
| One origin | 3 | 6 × 7 = 42 | 45 |
| 21 calibration origins | 63 | 882 | 945 |
| 23 assessment origins | 69 | 966 | 1,035 |
| Calibration plus full assessment | 132 | 1,848 | 1,980 |
| Optional four illustrations | 12 | 168 | 180 |
| Alternative 12-origin assessment subset | 36 | 504 | 540 |

These counts exclude search candidates, retries, pilots, baselines and
diagnostics. Already completed calibration finalists need not be fitted twice.
Choose the campaign size after pilot measurements; the 51-date catalogue does
not itself authorize 1,980 or more fits.

The four off-grid illustrations are optional for the benchmark budget. If the
replacement article retains results at those dates, all nine updated variants
must also be fitted there, adding 180 constituent fits. Alternatively, agree
to illustrate completed common study origins. Keep that decision separate
from choosing favorable forecast results.

Complete all approved variants, preserve unsuccessful attempts and summarize
scores, interval coverage/width, numerical outcomes and cost on aligned cases.
Review the new results against the retained references before selecting a
replacement release.

## 11 Stage 9 Integrate reviewed results

Create one result manifest binding selected fits, compact forecasts, score
tables, figure data, source inputs and effective settings. Regenerate main
and appendix outputs from that manifest; keep figure formats comparable.
Check model labels, common dates, quantile/interval definitions, minima
formatting, references and table/figure values together.

Reference replacement and article updating are separate review decisions.
After approval, update Corrected-3 and its linked project consistently.
Keep the appendix in the same article, with complete cross-references.
Do not alter the older submitted project or delete archived fits.

Use an isolated branch, review the resulting diff and required checks, merge
once, and synchronize the manuscript remote before further edits. If an
Overleaf branch exists, inspect and merge its actual changes rather than
overwriting or force-pushing its history.

## 12 Decision order and immediate next action

Take decisions in this order, with evidence prepared for each:

1. **Daily comparison scope:** the bounded two-fresh-day plus two-cached-day
   package, its cache qualification labels and measured retrieval allowance.
2. **Input policy:** weather sources/support, fixed boundary/historical lead,
   acceptable edition assumptions, UTC gauge quality/availability and
   deterministic weather conditioning.
3. **Statistical procedure:** user-specified selection rule, finite candidates,
   effective priors/discounts, approximation, score and chronological roles.
4. **Pilot resources:** named full-history cases and limits.
5. **Campaign scope:** measured fitting density, concurrency and approved runs.
6. **Replacement:** reviewed results and article integration.

Stage 1's finite daily comparison is the current bounded execution task,
accompanied by source/gauge decision preparation and independent compact
interface work. Original-edition recovery now precedes adopting older NLDAS
history. Calibration is not yet ready to launch; the execution record reports
the actual downloads, checks and remaining gates.

## 13 Reproducibility and completion record

For each implemented stage, retain the approved scope, actual requests/runs,
immutable source and configuration identities, input/output hashes, timings,
byte counts, status and scientific decision. Record deviations before advancing
to dependent work, with an explanation of why they are necessary.

Advance only when the stage's required result is demonstrated. A complete
receipt distinguishes successful qualification, incomplete evidence, failed
attempts and work deferred by decision. Documentation and compact scientific
outputs belong in version control; private credentials and heavy native/fit
artifacts remain outside git with stable references.
