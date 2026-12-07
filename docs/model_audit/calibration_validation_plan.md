# Calibration and validation with compact model outputs

Date: 7 December 2026, America/Los_Angeles.

**Status: proposed study and output specification for agreement.** The common
1993 history start is selected and prepared for the existing 28 origins. The
15-day expansion, candidate settings, selection criterion and storage limits
below are recommendations. Writing this plan does not authorize model fits,
data retrieval, deletion of existing results, or replacement of article results.
Approve the fitting scope and resource budget before execution. Any full-data
run intended to replace current reference work requires the user's explicit
approval; an approved campaign may cover its listed runs together.

The study will select a small, interpretable specification using 2021 forecast
origins, freeze the selection, and assess it at later origins in 2022. It will
use actual issued discharge forecasts and mean GEFS precipitation and soil
forecast paths. Permanent outputs will contain forecasts, scores, numerical
evidence and the summaries needed for scientific interpretation, with fuller
fit states retained only for explicitly selected diagnostic or restart needs.

## 1 Current evidence and decisions

| Item | Current position | Consequence |
|---|---|---|
| Historical start | 1993-01-01, selected for every Gaussian and quantile variant | Use the same start in calibration and assessment; do not revert to older 2010 or 1987 plans |
| Qualified input sets | 28 origins on the existing 30-day grid plus original cases | Reuse their unchanged forecast files and the prepared 1993 history views |
| Proposed expansion | 47 regular 15-day origins plus four original off-grid cases, 51 unique dates | Add 23 origins; GEFS extraction and complete input qualification remain necessary |
| Forecast covariates | Qualified daily GEFS member data and arithmetic means exist for the current 28 origins | Read these directly; do not require future realized covariates or an unused climate component |
| Historical products | Cutoff-specific retrospective versions and documented NWM issued-forecast fills | Preserve source versions, dates, the four approved historical exceptions and their exact leads |
| Inference | Qualified Gaussian corrections and bounded quantile/optimization evidence exist | Freeze the chosen numerical methods before selection; decide explicitly whether to adopt the structured scale and skewness factor |
| Reference results | Existing fits and article remain the current references | New study outputs have separate identities and locations until an approved replacement |
| Storage | This plan specifies a smaller future output format | No existing file is selected for deletion |

The [1993 history decision](common_history_start_1993.md) and its
[release record](common_history_1993_release.json) identify the prepared views.
The [input preparation report](origin_input_bundles_execution.md) describes the
qualified 28-origin release. Its dated 2010-view discussion is preparation
history; the 1993 rule governs this study.

The [parameter interpretation register](quantile_parameter_semantics.md),
[Gaussian theory](gaussian_theory.tex), [quantile theory](quantile_theory.tex)
and [optimization report](all_model_optimization_report.md) supply the relevant
mathematical and computational background. Earlier production plans remain
historical records rather than authorization for this new campaign.

## 2 Forecast origins and chronological separation

Generate regular dates as 2021-01-23 plus successive multiples of 15 days, no
later than 2022-12-25. The last regular origin is 2022-12-14.

| Role | Number of regular origins | Dates | Permitted use |
|---|---:|---|---|
| Calibration | 21 | 2021-01-23 through 2021-11-19 | Select specifications and assess calibration stability |
| Separation | 3 | 2021-12-04, 2021-12-19, 2022-01-03 | Exclude from selection and headline assessment; no routine fit required |
| Assessment | 23 | 2022-01-18 through 2022-12-14 | Evaluate the frozen specification |

The four additional original cases are 2021-11-12, 2021-12-21, 2022-05-11 and
2022-12-25. Keep them as illustrations outside the equally weighted regular-grid
score summaries. The original 2021-01-23 case already belongs to the regular
grid; do not count it twice.

The last calibration origin has 28-day verification ending on 2021-12-17.
Finalize selection only after these outcomes are available and before the
first assessment decision time. If publication delays make that impossible,
move the boundary according to the declared availability rule.

Every fit uses history beginning in 1993 and ending at the latest genuinely
available historical observation. Later assessment fits may use observations
that have become available since earlier assessment origins. Hyperparameters,
feature definitions and the selection procedure remain frozen. Updating a
posterior with newly available observations is different from reselecting a
specification using assessment scores.

The 15-day grid offers more origins, not twice as many independent events.
Adjacent 28-day target windows share 13 days. Report a sensitivity analysis on
the embedded 30-day grid, retaining the same fitted specifications rather than
selecting a second winner there. Describe the study as retrospective
chronological assessment because some original case outcomes have already been
examined. Rolling-origin evaluation provides the temporal framework
([Hyndman and Athanasopoulos](https://otexts.com/fpp3/toolbox.html#time-series-cross-validation)).

## 3 Inputs available at a forecast decision

At each origin record the decision timestamp, product issue times, target
intervals, historical observation availability and source versions. An issue
timestamp alone does not establish that its files were already published.
GEFS uses the selected 00 UTC issue and NWM the selected 12 UTC issue. Check that
the chosen decision occurs after their availability and before the first target
day. Trim historical endpoints when a complete observation day was not yet
released. Where historical publication vintages cannot be verified, record the
scope of the retrospective reconstruction rather than asserting exact
operational availability.

Use the qualified GloFAS 51-member discharge ensemble through day 28 and the
NWM seven-member ensemble through day 8. Do not extend NWM by fabricated
members or future observations. Retain the recorded retrospective and
operational reach distinction and the version-matching recipe.

For GEFS, first construct each member's physical daily precipitation and soil
values using the existing common six-hour extraction convention. Then average
across all 31 members. The existing convention sums disjoint precipitation
accumulations and averages soil states. Forecast target labels denote UTC
interval starts; covering all 28 days requires native GEFS lead 696 hours.

Future covariate values come entirely from these issued forecast means.
Observed historical covariates provide lags only when their dates and release
times precede the decision. Later lag dates use the forecast path. Define
nonlinear features explicitly: a product of mean precipitation and mean soil
is not the mean of memberwise products; transforming an ensemble mean is not
averaging transformed members.

Learn scaling from the historical prefix and apply the same constants to
future values and corresponding model families. Document centering, units,
initial lag handling and the coefficient priors after scaling. Prefer an
explicit initial-lag rule to silently changing the common fitting start.
Historical PRISM/ERA5-Land and forecast GEFS products differ, including soil
depth. Any statistical adjustment between products must itself be estimated
using information permitted by the chronological design.

The initial study excludes the imported climate component. Keeping it would
require a separately specified, available future path and a comparison using
the same calibration rules. Forecast intervals in the initial study are
conditional on the mean weather paths; they do not integrate all GEFS member
uncertainty. Keep the small source member series for a later sensitivity
analysis. Altering c or epsilon does not establish that uncertainty propagation.

## 4 Candidate specifications and prior interpretation

Separate scientific choices from numerical controls. Fix numerical tolerances,
regularization rules, synthesis interpolation and tail treatment before
ranking candidates. Faster fitting must not be obtained by silently reducing
accuracy or changing the number of predictive values used for scoring.

### Variables and transfer persistence

Use three principal feature recipes: precipitation and soil; those variables
plus one prespecified short antecedent-precipitation summary; and that recipe
plus precipitation times soil. Retain main effects when adding the interaction.
Include an intercept-only transfer model as a structural diagnostic when
needed. Specify the antecedent window, units and transformations before
examining candidate scores. Avoid an unrestricted set of lags, powers and
products.

Screen lambda values 0.95, 0.97 and 0.99 jointly with the feature recipes.
Their approximate zero-input half-lives are 14, 23 and 69 days. Lambda controls
transfer-level mean persistence; it is not a covariance discount. Do not select
covariates solely because approximate variational Bayes (VB) 95% parameter
intervals exclude zero. Predictive validation is the selection criterion;
parameter summaries support interpretation.

### Discount profiles

Start with constant covariate coefficients if the route supports that model.
Otherwise quantify the near-static approximation. Compare a nearly static
profile with two modestly adaptive profiles for the remaining appropriate
state blocks. A provisional range for adaptive blocks is 0.995, 0.999 and
0.9999, to be finalized from numerical and prior predictive checks rather than
assessment outcomes. Do not tune every block independently.

High discounts do not guarantee better predictions. Setting every block to one
can eliminate the historical innovation covariance that anchors the forecast
prior. Values extremely close to one may also be dominated by covariance
floors. Check the attained innovation matrices, positive definiteness and
regularization activity; a nearly singular anchor is not a scientifically
meaningful static-model comparison.

### Covariance and other priors

Use c = 1 as the initial multiplier of the terminal historical innovation
covariance, with optional c values 0.5 and 2 in a bounded sensitivity study.
Compare a small concentration range, provisionally 30, 100 and 365, once its
route-specific interpretation is agreed. In the current quantile M update,

\[
 W_{\mathrm{new}} =
 \frac{\epsilon c W_T + U}{\epsilon+1}.
\]

Thus epsilon = 365 gives 365/366, approximately 99.73%, weight to the anchor
within this update. It does not mean that 365 actual daily innovations have
been observed, nor is it a probability that a forecast is reliable. Epsilon
also enters the native expected precision through a dimension-dependent
factor. The audit has not established the plug-in update as an exact
conjugate inverse-Wishart posterior.

The Gaussian M route instead uses an explicit inverse-Wishart distribution
with degrees of freedom d + a + epsilon and scale epsilon times c times W_T,
apart from its additional scale multiplier and numerical regularization.
Ignoring those additions, its prior mean is
epsilon c W_T / (epsilon + a - 1), with default a = 4.
The smoother uses expected precision, not simply the inverse of this mean.
Consequently, identical c and epsilon inputs do not specify identical priors
across routes. Record actual covariance and precision implications, and decide
whether to retain explicit family-specific settings or adopt a separately
justified common parameterization before selection.

Covariate and discount choices change W_T; preserve two or three structural
candidates while checking these prior settings. Scale priors, exAL skewness
priors, state initial distributions and quantile-dependent supports require
their own definitions. Do not copy Gaussian variance priors numerically to
AL/exAL scale priors. Distinguish prior hyperparameters from initialization.
Use small synthetic prior predictive checks to exclude implausible implied
variability or tails ([Gelman et al.](https://arxiv.org/abs/2011.01808)).

Origin-specific W_T, scaling and posterior updates may vary according to a
fixed rule. Initially select one configuration per model variant, rather than
independently optimizing every origin. Any later adaptive selection rule must
itself be defined using earlier origins only.

Here a distribution family means Gaussian (N), asymmetric Laplace (AL) or
extended asymmetric Laplace (exAL). Each has three structural variants:
univariate with transfer (U-T1), multivariate without forecast transfer (M-T0)
and multivariate with forecast transfer (M-T1). A model-origin record refers
to one of these nine variants. A quantile constituent is one fitted probability
within an AL/exAL variant.

Use the Gaussian structural screen to propose a common physical predictor
recipe and shortlist. Each of the nine variants then has an explicit rule for
inherited settings and its own bounded calibration of active controls.
In particular, c/epsilon apply to the M covariance updates, not to U routes.
Parameters removed by a structural variant are marked inapplicable rather
than tuned. For AL/exAL, choose a declared rule for any quantile-specific
priors and evaluate that rule through the synthesized distribution; avoid
seven independent unrestricted hyperparameter searches. Report common-setting
component comparisons separately when they are needed to isolate a component.

## 5 Staged selection and numerical eligibility

1. **Complete input and method specifications.** Agree on the calendar roles,
   release rules, predictors, parameter interpretations, inference method,
   scoring and storage profiles. Complete the extra GEFS preparation and
   qualify all required origins. The six screening dates below already have
   qualified source bundles, but the revised model consumers still need
   qualification.
2. **Qualify compact outputs before large fits.** Exercise the future exporter,
   reader, scorer and plotting summaries on synthetic fixtures and existing
   qualified small outputs. Check lossless serialization, required fields,
   score reproduction, marginal intervals and honest restart capability.
   This stage needs no new full-history fit.
3. **Measure one authorized workload.** After explicit approval, measure
   actual wall time, peak memory, scratch bytes and retained bytes on a
   representative fit. Revise campaign estimates from that measurement.
   Approval restricted to a pilot does not authorize the remaining campaign.
4. **Gaussian structural screen.** Use the complete Gaussian transfer model
   at 2021-01-23, 2021-03-24, 2021-05-23, 2021-07-22, 2021-09-20 and
   2021-11-19. Three feature recipes times three lambda values at six
   origins gives 54 fits. Keep two or three plausible configurations.
5. **Bounded discount and prior screen.** Allocate at most 54 additional
   Gaussian fits initially, with an explicit decision before expanding up to
   108. Compare selected profiles and concentration settings, including
   limited interaction checks across retained structures. Record the actual
   combinations; do not describe a staged search as an exhaustive optimum.
6. **Quantile confirmation and calibration finalists.** Screen retained
   structures at the actual fitted probabilities 0.05, 0.50 and 0.95.
   Give AL/exAL variants a bounded opportunity to select their relevant
   priors and discounts. Promote at most three configurations per variant
   to all seven probabilities and the 21 calibration origins. Full
   synthesis, not three-quantile performance, determines final ranking.
   Prefer a smaller shortlist when screening clearly separates candidates;
   approve the measured total before expanding to the three-candidate ceiling.
7. **Freeze selection.** Record the chosen settings, candidate scores,
   numerical outcomes, tie-break rule, source and input identities. Prefer
   fewer features and fewer independently varying controls when a small
   improvement is inconsistent across calibration origins. Define the
   numerical tie tolerance before ranking; do not import an independence
   assumption through an automatic one-standard-error rule.
8. **Assessment and approved replacement.** Run every agreed Gaussian,
   AL and exAL variant at the 23 assessment origins under the frozen
   protocol. Export paired results and prespecified sensitivities. Replacing
   current fits, tables or article figures is a separate approved step.

Before predictive ranking, require qualified dates and inputs, valid covariance
matrices and factor supports, finite admissible forecasts and the agreed
route-specific numerical diagnostics. Preserve objective/change summaries and
returned-factor checks without identifying a partial objective proxy as a full
evidence lower bound (ELBO). VB parameter intervals and predictive intervals
remain different quantities.

Define retry and failure rules before selection. A capped, interrupted or
unresolved fit is labelled accordingly. Do not drop its difficult origin
silently or average a candidate over an easier subset. Record all failures;
compare on the declared common set and report any resulting scope reduction.
A protocol change after inspecting assessment results requires a separately
labelled subsequent study. Restricted searches reduce selection overfitting
([Cawley and Talbot](https://www.jmlr.org/papers/v11/cawley10a.html)).

## 6 Forecast scoring and fair comparisons

The recommended selection objective is discharge-scale continuous ranked
probability score (CRPS), averaged equally across calibration origins and with
equal weight to two lead groups:

\[
 J = \frac{1}{|\mathcal V|}\sum_{T\in\mathcal V}
 \left\{\frac{1}{2}\overline{\mathrm{CRPS}}_{T,1:8}
       +\frac{1}{2}\overline{\mathrm{CRPS}}_{T,9:28}\right\}.
\]

This gives short and extended forecasts equal importance despite their
different numbers of days. Agree on this scientific weighting before fitting.
Report the two groups, full 28-day average and lead-specific results
separately. Compare NWM only where its eight-day forecast exists. Log-scale
scores are a sensitivity analysis; they cannot be converted into raw-scale
scores by a scalar transformation.

Choose and name the score estimator explicitly. The current postprocessor's
quantile approximation sorts the available predictive values and uses
probabilities k/(m+1). That is not automatically identical to exact empirical
CRPS. Preserve the old definition for reference comparisons, and separately
identify any adopted exact or fair estimator. Fair-CRPS adjustments require a
sampling interpretation appropriate to the ensemble; independent draws and
operational member collections are not automatically interchangeable
([scoringrules documentation](https://scoringrules.readthedocs.io/en/latest/crps_estimators.html)).

Fix quantile interpolation, tails, predictive sample size and seed policy
before selection. Quantify Monte Carlo variability on a small representative
subset if sampling could change close rankings. A seven-quantile score can be
reported as such, but must not be presented as an unchanged 2,000-value score.

Retain quantile coverage events and interval coverage, width and interval score
at prespecified levels, for example central 80% and 95%. Evaluate wet/dry
conditions and high flows using thresholds defined from historical or
calibration data, not optimized on assessment outcomes. Mean-path weather
conditioning should accompany the interpretation of coverage.

Include persistence, seasonal climatology and one established postprocessor.
Any postprocessor trained on 2021 issued forecast/verification pairs is frozen
for 2022. Its score on those same training pairs is not independent validation.
If it needs tuning, use chronological subdivisions within the calibration
pool. Each inner decision can use only training pairs whose verification
outcomes have already been released: ordering origins alone is insufficient
when their target windows overlap. Apply the same availability rule to any
adaptive reselection procedure. Probabilistic baselines need explicitly
specified distributions, not only point predictions.

Share histories, issued inputs, forecast targets and scoring across methods.
Distinguish common-specification component comparisons from comparisons of
separately calibrated methods; give each variant a declared tuning budget.
Analyze paired score differences by origin with temporal dependence accounted
for, using temporal blocks longer than the forecast-window overlap as a
starting consideration and checking sensitivity to block length. The short
assessment period limits precise uncertainty estimation; do not treat all
lead-day pairs as independent or infer broad climatic generality from one year.

## 7 Compact outputs to retain

The default is one small, self-contained forecast record per model and origin.
For a quantile variant, its total includes the constituent records and synthesis
outputs together. Inputs and raw member series are stored once and referenced
by identity. Do not save an entire R workspace as the routine deliverable.

### Permanent records

| Record | Essential contents | Purpose |
|---|---|---|
| Run identity | Source revision and hashes, loaded package/native identities, input references, origin/role, decision time, effective configuration, features/scaling, priors, dimensions, initialization and random-number settings | Reproduce the specification without copying histories into every result |
| Forecast representation | Exact float64 forecast-only matrix behind reported scores, target dates, model scale, transform/inverse, representation kind, actual size and probability or sampling rule | Recompute scores and predictive quantiles |
| Quantile synthesis | Seven anchor probabilities, fitted and rearranged anchor values, crossing summaries, interpolation/tail settings and fitted-quantile uncertainty summaries when used | Reproduce the synthesis and distinguish its stages |
| Per-target scores | Raw/log score values, estimator identity, effective sample counts, interval widths/scores/coverage and quantile coverage events; verification reference | Reaggregate horizons, compare pairs and estimate dependence-aware uncertainty |
| Numerical evidence | Status, iteration count, objective/change sequence, final residuals where available, warnings, support/boundary checks, covariance safeguards, time, memory and actual bytes | Assess eligibility and computational cost |
| Scientific summaries | Source scale/skewness summaries, coefficient summaries and requested state/component posterior summaries | Interpret methods without retaining full historical draw cubes |
| Completion record | File hashes, sizes, reader checks and completed capabilities | Distinguish complete forecasts from partial or diagnostic outputs |

Keep the actual forecast matrix used for scoring even for losing configurations
when it is small. At 2,000 values by 28 leads, one float64 matrix contains
448,000 bytes, about 0.45 MB or 0.427 MiB, before metadata and compression.
The count 2,000 is an illustration, not permission to change existing sampling
accuracy. Store only one scale if the inverse transformation is fully specified;
recompute raw and log scores from transformed predictive values. Do not keep
identical matrices under multiple legacy filenames.

Identify whether a matrix contains Monte Carlo marginal draws, a deterministic
quantile grid or valid joint trajectories. The existing synthesis may sort
columns separately; those columns are not joint trajectories. Retaining them
supports marginal forecast scores, not arbitrary sums or path probabilities.
Keep joint paths only if a prespecified scientific analysis needs them and
their construction actually provides the required dependence.

For scientific figures, save compact source scale/skewness and coefficient
summaries, including quantile, source/covariate, time or endpoint, center and
2.5%/97.5% endpoints. Save historical state/component summaries only for the
chosen cases and time spans needed for interpretation. For a component sum or
contrast, compute uncertainty from the joint posterior information before
discarding it; separate marginal interval endpoints cannot recover that
uncertainty. Label parameter/state intervals separately from predictive ones.

### Records that are temporary or exceptional

Do not routinely generate or serialize historical predictive draw cubes,
historical latent-variable draws, every iteration's state arrays, redundant
log/raw copies, repeated input histories or multiple versions of the same
figure. Avoid generation at the producer when its omission preserves inference
and the retained forecast law; deleting after writing does not avoid memory
or I/O cost. Verify random-number traversal when optional sampling is removed:
changing earlier draws can change later forecasts under the same seed.

Retain complete fitted factors only for a declared diagnostic subset, or when
they are actually necessary to reproduce a selected analysis. A forecast
record and terminal-state summary do not constitute an exact CAVI restart.
An exact restart may require historical factors, sufficient statistics,
algorithm position and random-number state. Label the capability honestly.
Complete production dynamic-fit restart has not yet been demonstrated;
successful scale/skewness-factor serialization alone does not establish it.
Until a save, reload and continuation comparison qualifies the full route,
describe a saved checkpoint as diagnostic state rather than a proven restart.

During an expensive active run, allow one latest complete restart checkpoint
and, if atomic replacement needs it, one preceding valid checkpoint. Write and
verify the replacement before retiring the older one. At completion, retain
only the checkpoints designated in the campaign plan. Preserve a bounded
failure record with the error and last diagnostics; keep a large failed state
only when required for a named unresolved investigation.

Use compact scalar iteration logs rather than console dumps of matrices or
workspaces. Preserve termination messages and enough iteration history to
assess numerical behavior without duplicating the same trace in many formats.

No cleanup applies to existing publication, reference, audit or package files.
Any removal policy applies only to newly created temporary files in the new
campaign directory after successful compact export and read-back checks.
Existing results require their own reviewed decision before deletion.

## 8 Storage targets and computational accounting

The primary savings come from avoiding history-by-draw arrays. For illustration,
a seven-by-2,000-by-11,000 float64 history cube needs 1.232 GB before metadata;
a 30-by-11,000-by-2,000 state cube needs 5.28 GB for one constituent. By contrast,
a seven-by-2,000-by-28 forecast cube needs only 3.136 MB. These are dimensional
calculations, not measured compressed sizes or promised peak-memory reductions.

Use lossless numeric storage. Compressed RDS and compressed tabular files fit
existing dependencies; benchmark a cheap compression setting against no
compression before choosing it. Avoid expensive compression per iteration,
float32 conversion, decimal rounding or a thinner probability grid merely to
save space. Save the same numeric object once; figure and table readers use
references. Store numerical tables permanently and render routine figures on
demand; retain final publication figures and selected diagnostics.

Proposed planning targets are at most 5 MiB of permanent routine output per
model-origin configuration, including all seven constituent records, their
diagnostics and the synthesis output for an AL/exAL variant. Checkpoints and
exceptional diagnostic factors require a separate explicit allowance and
case list. At 396 model-origin records, one specification
for nine variants at 44 calibration/assessment origins would target no more
than 1,980 MiB for these records. Measure real sizes before adopting this cap;
do not remove necessary fields to make a misleading budget pass. Stop new
launches and revise the written budget if measurements exceed it.

Maintain at least 20 GiB free disk. Before each launch account for retained
outputs, active checkpoints, temporary serialization copies, projected peak
scratch use and an operational margin. Start serially with one numerical
library thread. Set concurrency only after measuring peak resident memory,
CPU time and storage, and account for unrelated active jobs. There is no
unbounded overnight queue.

Count constituent fits explicitly:

| Workload with one final specification | Gaussian fits | Quantile constituent fits | Total solver fits |
|---|---:|---:|---:|
| One origin, all nine variants | 3 | 42 | 45 |
| 23 assessment origins | 69 | 966 | 1,035 |
| 21 calibration plus 23 assessment origins | 132 | 1,848 | 1,980 |
| Four additional illustrative origins | 12 | 168 | 180 |

There are six AL/exAL variants, each using probabilities
0.05, 0.20, 0.35, 0.50, 0.65, 0.80 and 0.95. A model-origin prediction is
therefore not one constituent fit. The table excludes search alternatives,
retries, external baselines and optional diagnostics; already completed
identical calibration fits can be referenced rather than repeated.

Budget at most three finalists per variant, not an unrestricted Cartesian
product. The upper ceiling of three finalists for all six quantile variants
over 21 calibration origins is 2,646 constituent fits, before the 966 quantile
assessment fits. It is not a default launch list. Confirm a smaller shortlist
where possible and approve its measured total before promotion.
Record wall time and bytes by route and constituent, then compute the
remaining campaign cost from the approved list. Do not infer full-history
timing from a synthetic component speedup.

Reuse immutable input extraction, fixed preprocessing/designs for an identical
origin and recipe, and compiled kernels. The current multivariate algorithms
smooth historical and issued-forecast observations jointly, so c/epsilon
changes can affect historical factors and global parameters. Fitting history
once and rerunning only forecast updates is not an equivalent shortcut.
Warm starts require checked numerical behavior and declared initialization;
they do not guarantee the same fitted solution.

## 9 Implementation work required before using this format

The compact policy is a future output mode, not a statement that existing
drivers and readers already implement it.

| Area | Current evidence | Required change and verification |
|---|---|---|
| Covariate input | The old materializer reads realized future covariates even when their mixing weight is zero | Consume qualified issued-forecast files directly; absence of future observations must not prevent fitting |
| Feature construction | Old defaults can require PCA and replace missing features with zero | Support the declared precipitation/soil recipe without unused components; reject missing required forecast dates |
| Quantile saving | Historical state and latent draw cubes are created/saved by legacy routes | Add a forecast-focused producer mode with verified forecasts, diagnostics and explicitly retained factors |
| Score replay | The current scorer uses all available forecast values with k/(m+1) | Retain the actual matrix and estimator metadata; reproduce raw/log results after reload |
| Output readiness | Existing univariate postprocessing requires historical cubes; Gaussian postprocessing saves duplicated forecast matrices | Add an explicit compact-output reader and completion profile; do not label missing legacy outputs complete under the old profile |
| Scientific figures | Several multivariate summaries already have compact tabular exports | Use the same quantities across routes, preserving joint information for component uncertainty |
| Restart | Terminal summaries are smaller than full fitted factors | Declare forecast replay, figure replay and exact restart as separate capabilities |
| Cleanup defaults | Existing wrappers can recursively delete RData files after postprocessing or failure | Disable inherited broad cleanup for the new campaign; retire only explicitly listed new scratch files after validated export or checkpoint replacement |

Relevant source locations are
[covariate construction](../../R/unified/deterministic_climate_covariates.R),
[feature construction](../../R/unified/covariate_feature_engineering.R),
[quantile state saving](../../R/disc_w/05_save_state.R),
[forecast scoring and summaries](../../R/environmetrics/02_helpers_core.R),
[Gaussian postprocessing](../../R/environmetrics/40_figures_ndlm_only.R),
[multivariate summaries](../../R/environmetrics/40_figures_multivar_only.R)
and [output readiness](../../R/unified/post_artifact_contract.R).
The [current run wrapper](../../scripts/unified_run.R) and queue cleanup settings
also need explicit review before any restartable or compact-output campaign.
Verify exact symbols against the frozen source revision before implementation.

The future completion record should state independently whether forecast
rescoring, predictive plots, state/component plots, resynthesis and exact
restart are supported. Losing the latter capabilities is an explicit
retention decision, not a claim that all discarded information is recoverable.

## 10 Decisions to agree and completion evidence

Before execution, settle the following in a versioned study specification:

1. The 15-day grid, calendar roles, availability rules and 1993 history views.
2. Exact feature recipes, transformations and historical/forecast alignment.
3. The lambda grid, discount profiles, c/epsilon interpretation, other priors,
   structured-factor adoption and family-specific tuning allowances.
4. The scoring estimator, sample/probability representation, lead weighting,
   baseline fitting rules, tie tolerance, eligibility and retry criteria.
5. The compact output fields, diagnostic cases, restart requirements, measured
   per-run costs, total storage allowance and approved execution scope.

The completed study should provide the origin/role register, input catalogue,
candidate and decision table, per-target scores and forecasts, numerical
outcomes for every attempted fit, measured time/storage totals and the frozen
assessment results. Keep scientific tables separate from computation
diagnostics. A main article can describe the selection design concisely and
place detailed grids and sensitivities in its referenced appendix; no
supplement or article changes are part of this planning task.

The immediate deliverable is this plan and its navigation link. Data expansion,
compact-output implementation, tests, pilot fitting, the selection study and
final refits remain subsequent work under their stated approval boundaries.
