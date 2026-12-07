# Readiness audit for calibration and validation

Date: 7 December 2026, America/Los_Angeles.

Scope: read-only investigation of the initial plan at revision a41217c,
followed by documentation refinements. No model implementation, downloads,
tests, fits, cleanup or article changes form part of this audit. The
[refined plan](calibration_validation_plan.md) is the single proposed execution
specification; this record explains the evidence and changes.

The chronological design and compact retention policy remain appropriate.
The study is not ready to fit: effective parameter controls, the intended
scale/skewness route, target intervals, score interpretation and compact
producer/consumer behavior still require decisions or implementation.
No bounded search can be certified globally optimal from the present evidence;
the aim is a defensible, reproducible allocation of a limited fitting budget.

## 1 Verified state

The source worktree was clean at a41217c before documentation edits. Its
scientific implementation descends from the qualified optimization work.
The common-history release and catalogue both contain 28 origins starting
in 1993. No 51-origin release or calibration output directory was present.
The main checkout retained its pre-existing local changes; the Corrected-3
article checkout was clean at 3ca8700. Neither was edited.

A process and disk snapshot at 2026-12-07 08:14:52 UTC identified no project
R/Python fitting process and eight R fits belonging to another research
project. Legacy monitor shells were present but are not evidence of an active
calibration fit. Available /data space was approximately 88.58 GiB. These are
transient observations, not a reserved resource allocation; unrelated jobs
and monitors were left alone.

The audit inspected source and existing release evidence rather than
rerunning the earlier 118 input tests or numerical qualification studies.
Current input status is established by
[the 1993 release](common_history_1993_release.json) and
[the original input closeout](origin_input_bundles_execution.md).

## 2 Decisions retained and refinements

| Subject | Audit conclusion | Refinement |
|---|---|---|
| Historical start | Retain 1993 for every variant | Keep observation endpoint availability separate from the common start |
| Calendar split | Retain 21 calibration, three separation and 23 assessment origins | Enforce release-complete labels inside any inner chronological selection |
| Forecast inputs | Retain issued discharge members and mean issued GEFS weather paths | Verify actual daily intervals as well as dates and release times |
| Grid density | The 15-day design is valid, but expensive and dependent | Keep 51 as the input proposal; choose full versus 30-day assessment by measured cost before scores are inspected |
| Gaussian proxy | Useful for reducing alternatives, insufficient for quantile selection | Protect a simple physical candidate and confirm full synthesis before promotion |
| Discount rules | Nearly static coefficients are reasonable candidates | Reject silently altered controls; exact constancy is not currently established |
| Persistence prior | Lambda has a clear decay interpretation | Also declare whether the coefficient prior describes immediate or long-run gain |
| Covariance shrinkage | Preserve route-specific c/epsilon semantics | Record dimensions and precision; the suggested epsilon grid mostly covers strong anchor weights |
| Scale/skewness method | Bounded structured-factor evidence is relevant | A qualified production route is still needed; the synthetic restriction remains |
| Prior selection | Observation, state and skewness priors matter | Expose and record actual controls before claiming hardcoded defaults were tuned |
| Scoring | Raw-scale predictive evaluation remains important | Resolve continuous-tail versus finite-forecast targets; propose fixed-grid WIS before calibration |
| Quantile diagnostics | Retain coverage and width | Add final predictive 90% coverage; distinguish anchor coverage and outside-anchor 95% synthesis coverage |
| Compact outputs | Strongly justified by existing array sizes | Qualify readers before producer reductions; retain exact scoring representations |
| Random sampling | Omission of unwanted draws can save resources | Separate storage-only equivalence from changed sampling streams |
| Restart and cleanup | Terminal summaries are not full restart states | Bind and qualify checkpoints; disable inherited broad deletion |
| Cost control | Existing fit counts are correct | Use an explicit run ledger and smaller default promotion list |

### Data intervals and version regimes

The [bundle builder](../../scripts/prepare_origin_input_bundles.py) joins
verification observations by daily date and explicitly preserves their
source-reported calendar convention. That verifies date coverage; it does
not prove equality with UTC forecast bins. Establish timezone, interval
boundaries and daylight-saving treatment before claiming exact target
alignment. A reaggregation, if necessary, requires its own documented
data preparation. The audit has not established that the existing dates
are wrong.

Under the [documented version chronology](../../repro/tools/cutoff_version_pairing.py),
six regular calibration origins use NWM 2.0 and fifteen use 2.1; assessment
origins use 2.1. GloFAS calibration primarily covers 2.2/3.1, with only two
regular calibration origins under 3.2. Assessment includes later regimes.
Summarize calibration scores by these recorded regimes to expose sensitivity.
Do not fit separate rules from tiny regime groups. The release's limitations
on independently certifying numeric versions and historical vintages remain.

Only 21 of the 23 additional proposed input dates are needed if the two new
separation-only dates are deferred. Completing the coherent 51-date catalogue
and fitting its 48 non-separation dates are distinct expenditure decisions.

### Active controls and mathematical interpretation

| Structural route, for each distribution family | Predictors and lambda | Forecast covariance prior |
|---|---|---|
| U-T1 | Historical and future transfer | No M-route c/epsilon |
| M-T0 | Historical transfer remains active | M c/epsilon; dimensions change after NWM ends |
| M-T1 | Historical and future transfer | M c/epsilon including retained transfer dimensions |

The [Gaussian state registry](../../R/unified/families/ndlm_main/07_state_registry.R)
and [quantile theory](quantile_theory.tex) establish these distinctions.
M-T0 does not make historical lambda or covariates irrelevant.

The [Gaussian M constants](../../R/unified/families/ndlm_main/00_constants.R)
and [Gaussian U constants](../../R/unified/families/ndlm_univar/00_constants.R)
cap probability controls at 1-1e-8. The
[quantile M reader](../../DISC_Optimal_Synth_Ranges_W.r) returns a default
for an input of exactly one. A configuration requesting 1 or 1-1e-10 is
therefore not sufficient evidence of a static model. Future configuration
qualification must show requested and effective values, block dimensions,
attained innovation covariance and regularization activity.

With constant covariates, the transfer equilibrium x'psi/(1-lambda) changes
fivefold between lambda 0.95 and 0.99 at fixed immediate coefficients.
An optional long-run-effect prior would scale coefficient covariance by
(1-lambda)^2; adopting it is a substantive prior decision. Keep this separate
from equivalent numerical optimization.

The [parameter register](quantile_parameter_semantics.md) gives the different
Gaussian and quantile covariance formulas. In the quantile update, epsilon
values 30, 100 and 365 imply 96.77%, 99.01% and 99.73% anchor weight, but
expected precision also depends on state dimension. For example, with common
component size seven, M-T0 changes dimension from 21 to 14 across day 8;
at epsilon 30 the corresponding precision multipliers are about 1.73 and 1.50.
Do not treat these choices as a dimension-free broad prior comparison.

Gaussian M observation-prior shapes/rates and several legacy quantile prior
defaults are fixed in code. Future selection needs a validated prior interface.
The [structured-factor guard](../../R/model_audit/quantile_driver_hooks.R)
requires hashed deterministic synthetic inputs, at most 512 history rows and
fresh initialization. No production promotion option is currently supplied
by that hook. Retain the restriction while a separately authorized production
route and its support choices are qualified.

## 3 Scoring target and predictive tails

The [Gaussian U predictor](../../R/unified/families/ndlm_univar/03_filter_forecast_fit.R)
explicitly samples a finite-degree Student-t distribution on log1p discharge.
For positive scale, if Z has Student-t degrees of freedom nu and
Y = exp(Z)-1, then

\[
  \Pr(Y>x)\asymp(\log x)^{-\nu},\qquad
  \int_y^\infty [1-F_Y(x)]^2\,dx=\infty.
\]

The latter follows by substituting u = log(x): the tail integral is
proportional asymptotically to an integral of exp(u)/u^(2 nu), which diverges.
A large finite nu makes the extreme tail remote but does not make this
continuous-distribution CRPS finite. Clipping negative transformed flows
does not alter the right-tail argument. A fully integrated Gaussian M
inverse-gamma observation-variance mixture requires the same distinction
from its finite conditional/sample representation.

This is a derivation from the implemented predictive law and the CRPS
cumulative distribution function tail integral, not an observed numerical fit failure. A finite saved
empirical forecast remains a finite scoring object. Neither a finite
2,000-value score nor apparent Monte Carlo stability proves that its
underlying continuous raw-scale CRPS exists. The
[scoringrules documentation](https://scoringrules.readthedocs.io/en/latest/crps_estimators.html)
distinguishes empirical-forecast and underlying-distribution targets.

The refined proposal uses raw-scale WIS on the existing seven common
probabilities for primary selection, with the old approximation and
explicit finite-forecast CRPS retained as labelled companion measures.
This WIS equals twice the mean pinball loss at those probabilities and
uses central 90%, 60% and 30% intervals. It does not claim to equal a
full continuous CRPS or the 2,000-value approximation. The exact normalization
and those interval levels agree with
[Bracher et al.](https://doi.org/10.1371/journal.pcbi.1008618) and their
[correction](https://doi.org/10.1371/journal.pcbi.1010592).
Acceptance of this new selection target remains a decision before fitting.
No current article score is recalculated or relabelled.

An alternative is a justified predictive tail specification with a finite
continuous raw-scale score. Such a choice changes the statistical forecast
and must be declared. Do not hide it inside clipping, storage or scoring code.

## 4 Minimal implementation sequence after agreement

| Order | Later work | Required evidence before moving on |
|---|---|---|
| 1 | Resolve source, interval, method, prior and score choices | Explicit study specification; each choice separated from inherited defaults |
| 2 | Define role-aware inputs and compact record schema | No old-run fallback; independent capabilities for rescoring, figures, resynthesis and restart |
| 3 | Qualify compact consumers on small existing outputs | Exact score replay on both scales and correct parameter/predictive interval interpretation |
| 4 | Add compact producer without changing inference or sampling order | Changed-path parity for retained predictions and fitted factors |
| 5 | Qualify any sampling omission and checkpoint management separately | R/native stream policy, bounded scratch, unchanged inference and truthful restart capability |
| 6 | Run changed-path synthetic checks across nine routes | Seven quantile probabilities, dimension transitions, prior/precision checks, missing dates and source mismatch failures |
| 7 | Run approved representative Gaussian and exAL pilots | Measured route-specific time, iterations, memory and retained/scratch bytes |
| 8 | Approve and execute bounded calibration | Exact candidate/origin/probability list and complete attempt records |
| 9 | Freeze and assess | No hyperparameter reselection from assessment outcomes; paired common-origin summaries |

The existing component qualifications should be reused where sources and
contracts are unchanged. Full-data fits are not needed to design the checks
or validate a compact schema. The existing synthetic guard must not be
weakened as a shortcut to stage 7.

Sampling needs particular care: the
[quantile hook](../../R/model_audit/quantile_driver_hooks.R) draws R-based
scale/skewness factors and historical/future latent variables in an
interleaved order. Native samplers have additional states/counters. Skipping
historical draws can therefore change future draws. Storage-only mode
first preserves traversal; later independent sampling phases need their own
law and numerical qualification.

The [factor serializer](../../R/model_audit/quantile_factor_engine.R)
checks a content hash and engine identity, not the entire dynamic fit's
executing source, design or RNG state. Exact restart remains unqualified.
The [run wrapper](../../scripts/unified_run.R) can recursively remove RData
files on failure or after postprocessing. No new campaign should inherit
that cleanup behavior. Existing files are outside this proposed policy.

## 5 Cost and storage decisions

Retain the initial Gaussian screen of 54 fits. Make its additional 54-fit
allocation explicit: six joint discount/prior profiles at six origins,
then three structural back-checks at six origins. Keep a protected simple
candidate for quantile confirmation. Default to one full-calendar finalist
per variant, adding a challenger only for a predeclared reason.

Use a run ledger keyed by variant, configuration, origin, probability,
replicate/seed and attempt. Deduplicate only exact matching completed work.
Count solver constituents, not just model names. All nine variants need
45 solver fits per origin. The 23-origin assessment requires 1,035, versus
540 on the embedded 12-origin assessment. Three calibration finalists for
all six quantile variants alone require 2,646 constituents; that remains an
exceptional ceiling rather than an approved queue.

The 5 MiB routine storage goal includes seven constituent records plus
synthesis, diagnostics and metadata. If all seven constituent forecast matrices
are retained, their 2,000-by-28 values plus one synthesis matrix occupy
3,584,000 raw bytes, leaving 1,658,880
bytes under 5 MiB before compression. Feasibility therefore depends on
actual draw counts, diagnostics and interpretation requirements.
Historical state/component tables and complete checkpoints need listed cases,
time spans and a separate measured allowance; they cannot be an unlimited
exception to the budget. Measure both logical and physical bytes across the
whole campaign root, accounting for shared files and temporary copies.

The final selection rule separates numerical tolerance from a practical
improvement threshold and then applies a declared complexity ordering.
The 50:50 lead-group objective weights each day 1-8 by 2.5 times each day
9-28; its scientific purpose needs agreement. Version and seasonal
stability summaries are diagnostics unless a decision rule is specified
before calibration.

## 6 What this audit completes

The plan now distinguishes prepared data from ready model consumers,
available numerical methods from proposed production adoption, small
forecast records from restart states, and finite-forecast scores from
continuous-distribution scores. The chronological split and all fit counts
remain intact. The added alternatives depend on measured resource cost,
not assessment performance.

Only planning documentation and its navigation are changed. Decisions on
the score target, effective controls and priors, structured-method adoption,
daily interval treatment, grid density and fitting/storage budgets remain
to be agreed before implementation or fitting.

## 7 Follow up review of revision 4aed974

The follow-up snapshot at 2026-12-07 08:33:09 UTC again showed 28 qualified
origins, no identified project fitting process, eight unrelated R processes
and approximately 88.58 GiB available. The source worktree was clean before
the planning edits. No implementation of the expansion or compact output
policy had appeared. The prior mathematical findings, fit counts and
chronological design remain sound.

The useful refinements are decision closure and a smaller first release:

- **Selection and confirmation:** with one finalist, the six screening
  origins select settings and all 21 check the chosen configuration.
  A challenger must be compared with the incumbent on the same 21 origins;
  unequal-origin averages do not select a winner. State this scope rather
  than claiming a 21-origin optimization.
- **Final predictive quantiles:** WIS and predictive coverage use the declared
  final predictive quantities. The existing helper exports distinct raw
  curves, synthesis anchors and empirical synthesized quantiles. Anchor
  coverage is not automatically predictive coverage. Save the final seven
  values, estimation scale/type and transformation order explicitly.
- **Minimal retention:** forecast/score replay, predictive plots, numerical
  evidence and endpoint parameter summaries are required. Exact restart and
  unrestricted resynthesis can remain unsupported. Do not make a generic
  resume engine or full-history plotting redesign prerequisites.
- **Input expansion:** the frozen assembler enforces 28 origins, 30-day
  spacing and 2010 historical views. The archived 1993 builder also assumes
  28 origins and parent bundles. A small new registration/view resolver is
  needed; changing a configuration alone cannot qualify the proposed release.
- **Fallback and baselines:** a 30-day fallback is the primary common
  assessment if chosen. Do not promise an unfitted 15-day sensitivity.
  Specify simple baselines, postprocessor lead pooling and raw-ensemble
  quantile/member-count treatment in the existing decision register.

Source inspection supporting these refinements:

| Existing source | Finding and focused later work |
|---|---|
| [Frozen assembler](../../scripts/prepare_origin_input_bundles.py), configuration and history assembly | Preserve this release; add a new versioned study registration/1993-view consumer and qualify dates, lineage and no 2010 fallback |
| Archived 1993 preparation script pinned in [the release](common_history_1993_release.json) | Reuse the documented history reader and identity checks, without claiming its 28-origin assumptions support new dates |
| [Synthesis helpers](../../R/environmetrics/02_helpers_core.R) | Preserve distinct anchor and empirical quantile stages; qualify primary-score replay from final quantities |
| [Quantile utilities](../../R/environmetrics/utils_data.R) | Current estimator defaults to type 7; freeze scale and inverse-transform order rather than treating interpolation as transformation-invariant |
| [Univariate exports](../../R/environmetrics/40_figures_univar_only.R) and [Gaussian exports](../../R/environmetrics/40_figures_ndlm_only.R) | Reuse existing small quantile tables and available parameter/numerical summaries; add only missing fields |
| [Readiness checks](../../R/unified/post_artifact_contract.R) | Define a compact profile with required score/plot capabilities and honest false values for optional capabilities |

Future checks should target those changed paths: historical bounds and source
identities, small hand-calculated WIS cases, saved-file replay, quantile-stage
distinctions, unchanged fitted factors/retained forecasts, missing fields and
scoped cleanup. Existing unchanged numerical qualifications remain reusable.
No such checks, fits or code changes were performed during this review.

The main plan's decision register is the place to record agreement. This
follow-up does not introduce another plan, new candidate grid, scoring
decision, mathematical model change or execution authorization.
