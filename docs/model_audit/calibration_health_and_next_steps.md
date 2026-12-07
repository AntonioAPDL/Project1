# Calibration health and next steps

Checked 7 December 2026 at 8:57 a.m. PST, California time.

The preparation is complete. No input-retrieval, assembly or model-fitting
job remains active for this study. Calibration and assessment have not started.
The next work is to establish the observation/forecast timing rules and qualify
actual model fitting through compact forecast saving before measuring pilots.
Current fits and the article remain unchanged.

Decision update, 7 December 2026: the user selected T as the forecast issue
day, with the first daily target on T+1, and then selected 23:59 UTC on T as
the retrospective study's information cutoff. The user subsequently selected
reconstruction of historical publication availability. Source-specific release
evidence, usable historical endpoints and any necessary source changes or
missing-data treatment remain to be established. The user reports no known
original copies elsewhere. The [public recovery audit](historical_publication_recovery.md)
records completed metadata checks and dated registry evidence; input
reconstruction is not yet complete. The user is open to compatible alternatives
but requests investigation before selection. The [source recommendation](historical_forecast_source_recommendation.md)
proposes preserving issued GEFS future paths and comparing historical-source
compatibility before adopting any replacement.
The policy agreement does not authorize fitting or change the released input
records.
See the [timing decision record](calibration_validation_plan.md#3-inputs-available-at-a-forecast-decision).

The [live health snapshot](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/health_20261207/health.json)
records checksums, progress and calibration-only input diagnostics. Its adjacent
`check_release.py` reproduces the read-only calculations when copied into a
new health-check directory.
The [preparation release](calibration_preparation_release.json) and
[execution report](calibration_preparation_execution.md) supply the completed
implementation evidence.

## Health and progress

| Area | Completed | Remaining | Assessment |
|---|---:|---:|---|
| Additional GEFS extraction | 83,421 tasks; 23 additional origins | 0 | Zero recorded failures |
| Complete input bundles | 51 of 51 | 0 | All start in 1993; saved files verified again |
| Feature construction | 153 of 153 designs | 0 | Three recipes per origin; finite and complete |
| Software qualification | 754 R assertions, 23 Python cases, five default-equivalence checks | 0 unchanged checks | Passing; no warning, error or skip in the final qualification |
| Source and reference integrity | 724 source/configuration identities; 455 protected files | 0 mismatches | Release evidence and parent bundles still match |
| Compact forecast replay | Three existing Gaussian synthetic fits; six quantile helper paths | Production fitting and automatic saving | Forecast/score replay and predictive plotting qualified within that scope |
| New real-data fits | 0 | Approved run list not yet fixed | No selection, calibration or assessment fits launched |
| Resources | 94.4 GB free; 16.25 GB retrieval within 40 GB cap | No running preparation work | Disk exceeds the 20 GiB reserve; retained input runtime about 608 MB |

The 51 origins comprise 21 calibration, three separation, 23 assessment and
four off-grid illustration cases. Separation cases require no routine fits.
The two old P5 monitoring shells are observers, not active model workers;
other-project R jobs on the shared server are outside this campaign.

All actual feature designs retain pending interval/publication readiness and
no fitting authorization. This means the files are complete and reproducible,
while the information available at each historical decision still needs an
explicit scientific rule. There is no stalled model process to restart.

## Findings relevant to the next study

**The evidence establishes preparation correctness.** It does not supply new
real-data forecast scores or demonstrate which variant predicts best. The
three Gaussian replays use old 48-row synthetic fits; the two multivariate
examples remain capped diagnostics. Quantile helper checks are not six new
model fits. Their scores should not enter scientific rankings.

**The weather inputs have plausible physical ranges.** Calibration-only
issued ensemble means have precipitation from 0 to 48.28 mm/day and soil
moisture from 0.06656 to 0.31104 m³/m³. Calibration member values and existing
standardized features are complete and finite. No future verification values
were used for these diagnostics.

**The raw interaction needs review.** Historical precipitation and
precipitation × soil have correlation 0.996724–0.996741 across the 21
calibration prefixes. This does not establish a data error or make the
interaction scientifically useless, but it can make separate coefficient
interpretation and prior sensitivity difficult. Standardizing the existing
columns does not remove their correlation. Keep precipitation/soil as the
simple candidate and assess the antecedent recipe separately. Before freezing
the third candidate, decide whether to retain the raw interaction or use a
historically centered interaction with both main effects. Treat that choice
as a declared parameterization: centering changes the interpretation of
coefficient priors and may interact with their evolution. Do not assume
identical priors or expand the search automatically.

**The measured savings have narrow scopes.** Antecedent-feature computation
fell by 96.8–97.2% on the recorded origin, with bitwise identical feature
matrices. That excludes data reading and model fitting. Compact Gaussian
fixture records were about 97–98% smaller than their benchmark payloads.
Automatic full-fit saving still needs qualification; neither number is a
full-campaign speed or storage forecast.

**One capability label should be corrected before production.** The current
compact schema sets `endpoint_parameter_plots` when endpoint summaries exist.
Only summary retention/readback is demonstrated; a parameter plotting reader
has not been qualified. Preserve existing immutable records and their reader
semantics. The next schema should distinguish retained summaries from
implemented plotting capabilities, with explicit compatibility tests.
Predictive forecast plots and forecast/score replay already work.

The plan's former statement that observation-scale/skewness priors lack an
interface is superseded by the opt-in prior implementation. Scientific prior
choices, initial states, seasonal structure, approximation and support still
need agreement. Gaussian variance priors and AL/exAL scale priors remain
different specifications.

## The next stages

| Stage | Work | Completion criterion |
|---|---|---|
| 1. Establish the information available at each decision | Specify decision time, issue/publication time, daily observation intervals and last usable historical date for every consumed source. Determine whether an unobserved interval must bridge history to the forecast origin. Agree transforms, lags and the interaction parameterization. | A small complete origin-by-source decision table and a frozen input/feature rule; no unexplained timing readiness flags |
| 2. Qualify actual fitting and compact saving | Choose the approximation/support route. On small isolated fixtures, connect fitting to projected forecasts, synthesis, physical conversion and compact export for all nine variants. Preserve the original sampling traversal first. Verify all seven probabilities and the day-8/day-9 transition. | Correct effective settings; finite admissible forecasts; identical retained forecasts/scores on readback; truthful capabilities; bounded logs/storage; no reference writes or inherited broad cleanup |
| 3. Fix the selection rules and run list | Define candidates, family-specific priors, discounts, lambda, c/epsilon, initialization, numerical eligibility and retries. Agree WIS/lead weights, baselines, tolerances, chronological roles and candidate reuse. | A finite indexed run list with input/source/settings identities, no assessment-driven choices, and a resource ceiling |
| 4. Measure approved full-history pilots | One Gaussian M-T1 fit and one exAL M-T1 constituent using agreed 1993-start inputs; add a tail constituent when needed to characterize cost or numerical behavior. | Measured wall time, iterations, peak memory, scratch/retained bytes and outcome for each named pilot; approved concurrency and campaign size |
| 5. Select and confirm | Use the six calibration screening origins for the bounded Gaussian screen, then bounded quantile confirmation and all seven fitted probabilities. Confirm the selected specification on all 21 calibration origins. | Eligible settings fixed for each variant; identical origin sets for any challenger comparison; all failures retained |
| 6. Assess and review replacement | Evaluate frozen variants on the agreed later assessment grid. Add illustrations only for a declared purpose. Review the results before any reference replacement. | Common paired assessment, numerical outcomes and uncertainty summaries; separate approval for replacing article results |

Stage 2 begins with storage changes that preserve inference and the existing
draw sequence. Removing historical sampling is a separate optimization: either
retain exact random-number traversal or version the sampling phases and
qualify the resulting forecast distribution. Enforce one inverse transform
from the declared fitted scale and an explicit physical support rule. Do not
use an old exponential fallback for a new prediction already on the log1p
scale. The structured scale-factor guard currently permits bounded synthetic
fixtures; it must not be bypassed to launch a full-history fit.

Full restart, unrestricted resynthesis and full-history parameter plots can
remain optional. A scientifically interpretable forecast, its numerical
diagnostics and reliable compact saving are the required first release.

For Stage 3, the proposed primary score remains raw-scale seven-level WIS,
using final predictive quantiles and equal total weight on days 1–8 and 9–28.
Keep finite-forecast CRPS as a distinctly named companion and record its draw
count. Resolve this choice before using scores. Fifteen-day origins have
overlapping target windows; assess paired differences with dependence-aware
uncertainty and keep the embedded 30-day sensitivity within the same fixed
specification. Do not treat every target-day pair as independent.

The pilot list is a separate approval boundary. A pilot-only approval covers
its named cases, not the screen or assessment campaign. A failed or capped
pilot remains a diagnostic result and does not become an eligible calibration
fit merely because its forecast file exists.

## How many runs remain

There are **zero remaining runs in the completed preparation**. The fitting
campaign has completed zero new fits and has no approved final run count yet.

For budgeting, one specification of all nine variants at one origin needs
three Gaussian fits plus six quantile variants × seven probabilities, or
**45 individual fits**. It produces nine model/origin forecast records.

| One-finalist scenario | Model/origin records | Individual fits |
|---|---:|---:|
| 21 calibration origins | 189 | 945 |
| 23 assessment origins | 207 | 1,035 |
| Calibration plus full assessment | 396 | **1,980** |
| Four additional illustrations, if selected | +36 | +180 |
| Calibration plus 12-origin assessment fallback | 297 | **1,485** |

These are the base final-specification sets, excluding additional screening
candidates, baselines, challengers and retries. They are not an approved
launch list. The original 108 Gaussian screening fits are a nominal allowance
before duplicate removal. Quantile screening still needs a fixed candidate
budget. Pilot/screening cases that exactly match selected calibration cases
are reused; their counts must not be added twice. If the full 15-day assessment
is fitted, those same fits supply the embedded 30-day sensitivity without
additional fitting. Of the 1,980 base fits, 1,848 are quantile constituents;
bounded quantile candidate lists are therefore important for controlling cost.

If cost requires the 12-origin assessment fallback, decide it before inspecting
assessment results and use it for every variant. It reduces the base total
from 1,980 to 1,485 fits, a 25% reduction; it does not replace necessary
calibration confirmation or approximation checks.

## California completion times and estimates

The preparation release finished on **7 December 2026 at 1:36 a.m. PST**.
There is no running preparation queue and no future completion time to wait
for. The unchanged mechanical software/input checks take roughly 2–5 minutes
if a rerun is needed; the recorded full-calendar feature readback took 82.8
seconds. That duration is not an estimate for new development or fits.

A defensible date for completing calibration/refits is not yet available:
the start, method, configurations, distinct run list and full-history timing
have not been fixed. After the named pilots, estimate work by variant and
quantile, limit concurrency using measured peak memory and shared-server
load, and add setup, saving and the declared retry allowance. Convert the
approved start plus scheduled duration to `America/Los_Angeles`, with ranges
updated from early campaign measurements. A single median-quantile pilot is
not sufficient evidence for every tail's cost.

The immediate next action is to agree Stage 1's timing/input rule and method
choice, then implement only the bounded producer qualification. No retrieval
redo, broad refit or deletion of current fits is required to start that stage.
