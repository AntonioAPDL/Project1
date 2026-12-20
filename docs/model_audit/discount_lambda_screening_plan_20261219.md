# Proposed component-discount and transfer-persistence screening

Prepared December 19, 2026 (Boston date). Updated after the owner explicitly
instructed implementation and launch of this finite schedule. Assessment and
manuscript changes remain excluded.
This extends the finite follow-up in parsimonious_followup_20261219.md; it does
not change the running, separately approved PI recovery. The execution scope
is now bounded by the frozen policy and explicit owner approval described below.

## Recommendation and reason

Use the proposed discount grid D={.9999,.9995,.999,.995}, retaining each block's
current value as a control even where it lies outside D. Allow different blocks
to have different discounts. Screen on the leading Gaussian M-T1 covariate
structure, preserve P0/.97 as an external reference, and confirm serious
candidates on all 21 calibration origins. Do not run the full factorial across
all structures, discounts, priors and lambda. Longer computation cannot resolve
selection uncertainty caused by a small number of overlapping forecast episodes.

The existing PAI/.99 result improves the registered objective over P0/.97 by
10.16%, but its .646791 WIS is worse than deterministic persistence (.633736).
PAI beats persistence at only six of 21 full-horizon origins. Its short-horizon
aggregate improvement over persistence is concentrated in four origins. These
are reasons to investigate adaptation and forecast uncertainty, not proof that
smaller discounts solve the weakness. Coverage is also relevant: the completed
PAI comparison had 81.4% coverage for nominal 90% intervals. Broadening every
interval indiscriminately can improve coverage while worsening the score.
Source: runtime/raw_baseline_comparison_20261219_r01/review.md (under the sibling
project1_ucsc_phd_runtime directory). EMOS and seasonal climatology remain required
comparisons; their absence must not be obscured by further tuning.

## What the actual implementation does

Authoritative Gaussian production paths inspected:
- R/unified/families/ndlm_main/07_state_registry.R:
  ndlm_exact_hist_discount_matrix and direct-regression registry extension.
- R/unified/families/ndlm_main/08_vb_cavi_exact.R:
  ndlm_exact_hist_forward_pass and ndlm_exact_forecast_prior_anchor.
- R/calibration/gaussian_screen_job.R: gs_configuration.
- R/calibration/gaussian_forecast_replay.R: retained forecast representation.

Historical innovation covariance uses the component discount matrix multiplied
entrywise by propagated covariance, plus existing numerical regularization.
The scalar diagonal-block interpretation is W/P=(1-delta)/delta. Actual off-diagonal
and multi-block covariances must be inspected in the native registry; do not
replace its construction with a generic scalar formula.

| Discount | W/P, excluding numerical floor | Relative to .9999 |
|---|---:|---:|
| .9999 | .0001000100 | 1.0000 |
| .9995 | .0005002501 | 5.0020 |
| .999 | .0010010010 | 10.0090 |
| .995 | .0050251256 | 50.2522 |

This is a near-one grid with substantial differences in innovation intensity,
not uniformly spaced precision. These ratios hold for the same propagated P;
refitted P, observation variance and terminal states will differ. A discount is
not lambda and these values do not imply an exact memory half-life in this
multivariate, time-varying observation design.

The discrepancy discount is a multiplier: effective discrepancy discounts equal
(df_t,df_s1,df_s2,df_s67)*df_discrep, clipped by the existing implementation.
Changing a common-state discount therefore also changes the corresponding
product-discrepancy discount. Report that coupling; never call such a contrast
an isolated change to the common state. Independent discrepancy tuning is
one-sided relative to the common-state discount under the current multiplier
parameterization. Do not redesign this model while tuning it.

The forecast prior is anchored to terminal historical innovation covariance.
Changing historical discounts can change that anchor even with c=1 and
epsilon=365 held fixed. Therefore the experiment assesses the complete existing
forecasting procedure; it is not merely a historical smoothing comparison.
The direct-coefficient discount is separately configurable. Saved forecast
replays contain marginal forecast quantities, not a restartable historical fit:
new discounts or lambda require refitting, not resampling an old replay.

## Components and controls

| Block | Native parameter(s) | Current control | Proposed values |
|---|---|---|---|
| T: common level/trend | df_t | .9999 | D |
| S: seasonal harmonics | df_s1,df_s2,df_s67 together | .9999 each | D |
| D: discrepancy multiplier | df_discrep | 1-1e-8 | D plus control |
| Z: transfer latent-state innovation | df_trans | 1-1e-8 | D plus control |
| P: transfer regression coefficients | df_covs | 1-1e-8 | D plus control |
| B: direct regression coefficients | direct_regression.discount | 1-1e-8 | D plus control |

Verify these controls against the actual finalized PI/PAI manifests before
materializing candidates. Do not inherit defaults from generic fixture helpers.
Seasonal harmonics share one candidate value in this first screen: their distinct
frequencies do not justify estimating three more discount dimensions from these
origins. Direct and transfer coefficients remain separate blocks; their similar
predictors make compensation and weak identification plausible.

## Stage 1: complete the current comparison and freeze the amendment

Finish the existing 15-case PI recovery and its 63-forecast review. An execution
hold blocks dependent work; do not expand to escape an unresolved failure.
Choose between PI/.99 and PAI/.99 for this discount screen using their full
21-origin primary WIS, with exact ties resolved by fewer predictors. This is a
proposed new calibration amendment, not a retroactive change to the original
nomination. Preserve both existing records and P0/.97. Report horizon/season
contrasts, single-origin influence, interval width, coverage and persistence
skill before selecting. If neither is satisfactory, a discount comparison may
still be useful, but call it model development, not a qualified superiority claim.

Freeze one input release, all 21 eligible calibration origins, the existing six
screening origins, gauge masks, priors, c/epsilon, support treatment, numerical
acceptance and score definition. Screening origins are January 23, March 24,
May 23, July 22, September 20 and November 19, 2021. They are already explored
calibration cases, not new independent validation. No new feature transformations,
season-specific discounts or residual-prior search in this amendment.

## Stage 2: component screening, targeted combinations and calendar confirmation

2A. Evaluate one-block changes at lambda=.99 on the six fixed screening origins.
Start with T/S/D (eleven profiles including baseline: ten new profiles, 60 fits).
Only after that review, decide whether Z/P/B coefficient/transfer adaptation is
worth its cost. Evaluating all six blocks gives 23 profiles total: baseline plus
3+3+4+4+4+4 changes. Six saved baseline cases are reused: at most 132 new fits.
This staging is optional scientific economy, not permission to expand the menu.

For each block rank its noncontrol settings by the existing primary WIS, with
exact ties favoring the largest discount. Present every score, not only winners.
A whole-block failure is a hold for that block; never let a candidate win on fewer
or easier cases. Numerical failures cannot be silently dropped or retried.

2B. To avoid relying entirely on one-at-a-time effects, evaluate at most four
predeclared joint profiles: T+D, T+S, Z+P, and P+B, using each participating block's
best noncontrol setting from 2A. Other blocks stay at control. These pairs reflect
native coupling, common seasonal/level adaptation, and the two covariate channels.
They cost at most 24 fits, with exact duplicates reused. If optional Z/P/B work
is not activated, omit its associated pairs. This is a limited interaction check;
it does not identify every possible higher-order interaction or global optimum.

2C. Promote at most two nonbaseline profiles, ranked by the same primary score
across 2A/2B, to the other 15 calibration origins (at most 30 fits). Complete their
21-origin comparisons with the saved control. Do not select a production discount
from the six-origin screen alone. Retain baseline if no candidate improves the
full-calendar objective; avoid extrapolating a single wet-origin gain as general
improvement. Diagnose January influence and wet/dry/horizon heterogeneity without
retrospectively changing the primary objective. No threshold invented after
viewing scores should be described as an equivalence test.

## Stage 3: a bounded joint confirmation with lambda

The currently preferred .99 was an edge of the original lambda menu. Discount
and lambda choices need a limited joint check rather than a fixed-lambda optimum
being treated as final. Proposed lambda menu: {.97,.99,.995,.999}; do not add
.9995 or .9999 automatically. Lambda governs deterministic transfer persistence,
whereas discounts govern state innovation uncertainty. For constant forcing,
equilibrium transfer gain scales as 1/(1-lambda), so moving .99 to .999 increases
that gain tenfold before coefficient refitting. Review that interpretation and
the unchanged coefficient priors before approving these candidates. A constant
prior is a controlled comparison but not an invariant prior on equilibrium gain.

Retain the original discount control and the best full-calendar discount profile
(maximum two profiles), and compare all four lambdas on the same six origins.
Reuse their lambda=.99 fits; at most 36 new fits. Promote at most two new
profile/lambda combinations by the primary objective, with exact ties favoring
fewer deviations from the original control, then smaller lambda. Complete their
other 15 origins: at most 30 new fits. If no new combination improves on controls,
stop without further calendar fits. This tests some interaction with lambda;
it cannot prove all discarded discount profiles would remain inferior at .999.
Describe the search as staged and finite, not globally optimal.

If the covariate structures PI and PAI were practically close or trade short and
long horizons strongly, report that uncertainty and propose a separate, small
structure sensitivity at the final settings. Do not silently multiply this
entire discount search across both structures. Gaussian tuning nominates
settings; later AL/exAL confirmation is essential and separately scoped.

## Scoring and interpretation

Retain seven-quantile raw-discharge WIS and the registered equal weighting of
mean days 1-8 and mean days 9-28, followed by equal origin weights. Use identical
eligible targets for paired comparisons. Keep raw NWM only on days 1-8, and raw
GloFAS/persistence over their supported horizons. Report quantile reliability,
90% coverage and width, lower/upper miss rates, zero mass and lead-specific bias.
Use saved marginal predictive means/medians for location-error summaries;
state these are companion diagnostics, not new selection objectives.

Use paired origin differences and leave-one-origin-out influence descriptively.
Overlapping 28-day windows at 15-day spacing and adaptive reuse of the six cases
preclude treating origins as independent trials. Wet/dry summaries are descriptive;
no per-cutoff or seasonal discount selection in this stage. The protected
assessment set remains untouched. Selection uncertainty is not resolved by
running more combinations. Final superiority requires assessment against
persistence, frozen seasonal climatology and properly trained EMOS baselines.

## Cost and proposed unattended execution

| Component | Maximum NEW Gaussian fits |
|---|---:|
| All six one-block screens | 132 |
| Four targeted joint profiles | 24 |
| Calendar confirmation of two profiles | 30 |
| Two-profile, four-lambda screening | 36 |
| Calendar confirmation of two new combinations | 30 |
| Total ceiling, including optional work | 252 |

The smaller T/S/D-only initial screen costs 60 new fits. Do not schedule 252
unconditionally. Exact deduplication, no improvement and review gates can reduce
that ceiling substantially. Four values on six independent blocks alone would
mean 4^6=4096 profiles or 86016 origin-fits, before adding lambda or structures;
the proposed control-inclusive factorial would be larger still.

Observed Gaussian cases have taken about 35-45 minutes. At four workers, 252
fits imply roughly 37-47 hours of fit wall time before scoring/overheads if that
speed persists; 60 fits imply roughly 9-12 hours. These are planning estimates,
not ETAs or a guarantee that adaptive settings converge equally fast. Keep the
existing eight-hour per-fit ceiling, one thread per worker, 8 GiB per fit,
64 MiB per fit and 20 GiB free-space reserve. At the maximum per-fit retention,
252 cases require 15.8 GiB; propose a 20 GiB batch cap before approval. Actual
compact outputs should be much smaller. Do not retain full historical states
for every trial or delete failed/losing audit evidence during the search.

After approval, reuse one existing controller with finite stage dependencies:
current PI closeout -> approved component batch -> score/review -> approved
conditional promotions -> approved lambda batch -> final calibration report ->
stop. No autonomous new candidates or numerical retries. Persist stage manifests,
source/code hashes, exact scientific and effective discounts, approval, claims,
numerical reviews, compact forecasts and per-origin scores. Include separate
summary files with active/queued/completed/held counts and measured remaining
runtime. Status reads must not modify fits. Resume verifies completed records
and never dispatches duplicate claims.

Do not increase local concurrency until measured RAM/CPU/I/O headroom supports
it. Hummingbird is optional only after scheduler, network, dependency and exact
code/metadata checks; qualification must serve an actual scheduled job, not
another unrelated pilot. Do not copy source archives or credentials unnecessarily.
Respect its announced December 23 queue draining and December 28 shutdown.
No promise of unlimited or uninterrupted background resources.

## Necessary checks before launch, without another fitting pilot

1. Materialize the exact conditional candidate and origin register; verify counts,
   duplicates, priors, inherited controls and approval scope automatically.
2. Using the native state registry, inspect state indices, effective component
   discounts, positive semidefinite innovation blocks and forecast terminal
   anchoring for every unique candidate. These are algebraic small checks,
   not full-data fitting or another broad model audit.
3. Confirm both direct and transfer settings reach the native constants; label
   the T/S-to-discrepancy coupling and clipping/floors in manifests.
4. Exercise existing checkpoint/export and duplicate-claim tests only where the
   new dispatch binding changes them. Do not repeat unrelated diagnostic queues.
5. Freeze scoring, conditional promotion/tie rules, limits, stop conditions and
   source revision before an exact full-history execution approval.
6. Keep the active recovery checkout unchanged. This document alone authorizes
   no new full-history fits, retries, assessment use or result replacement.

## Literature

Petris, Petrone and Campagnoli (2009), Dynamic Linear Models with R, section
4.3.2: covariance discounting and component-specific extensions.
https://civil.colorado.edu/~balajir/CVEN6833/bayes-resources/BDLM/dynamics-linear-models.petris_et_al.pdf
Bracher et al. (2021), Evaluating epidemic forecasts in an interval format:
https://doi.org/10.1371/journal.pcbi.1008618
These support the modelling/scoring framework, not this particular candidate
grid or a claim that this finite search must improve performance.

## Execution amendment and concrete schedule

The owner subsequently instructed implementation and unattended launch of the
whole finite plan. This authorizes the conditional maximum of 252 new Gaussian
fits, not a new unlimited search. Numeric priors, c/epsilon and algorithms remain
inherited. The new implementation lives on an isolated discount-screen checkout;
the running PI checkout is preserved.

Executable sequence:
1. Wait for the successful scored 63-case PI completion; stop on a hold/dead controller.
2. Select PI/.99 or PAI/.99 by full-calendar WIS, exact tie fewer predictors.
3. Run 60 new T/S/D cases and score them with six saved baseline forecasts.
4. Only if at least one core candidate strictly improves six-origin primary WIS,
   run the additional 72 Z/P/B cases, reusing all 66 existing comparison records.
   Otherwise finish with an explicit no-improvement report. This economy rule
   can miss coefficient adaptation that would help when core changes do not;
   it is a deliberate finite stopping decision, not evidence those blocks cannot help.
5. Run at most 24 targeted pair cases; complete the two leading nonbaseline
   profiles on all 21 calibration origins (at most 30 new cases).
6. Retain original discounts plus the leading full-calendar profile if it beats
   control; screen the four specified lambdas (at most 36 new cases).
7. Only new combinations beating the best .99 control on the six-origin score
   may advance, at most two and 30 further fits. Publish a final report and stop.

Strict score improvement is a screening rule, not a significance claim or an
estimated Monte Carlo error bound. All candidates and failures remain recorded.
A numerical failure stops dispatch; active siblings finish unless a resource
problem requires termination. No automatic retries. A host/process failure is
reported as a hold requiring inspection rather than silently duplicating jobs.

Entry point: scripts/discount_screen.py. It uses the existing gaussian_screen
worker supervisor and the unchanged first_gaussian_job.R/native fitter. Separate
scope binding lives in R/calibration/discount_screen_job.R. New closeout/scoring
entry points accommodate variable comparison sizes and candidate labels; their
numerical scoring body is unchanged from score_gaussian_screen.R.

Before scheduling, checks cover all 184 structure/profile/lambda constructor
combinations, native covariance-discount matrices and terminal prior anchoring,
Python/R scope agreement, rejected missing revisions and undeclared cases,
rejected widened approval and duplicate scheduling, and six saved-forecast
readback/scoring with relabelled candidates. These perform zero model fits.
The existing six-origin PAI WIS is reproduced as .97130532329129.

Hummingbird's earlier SSH control socket is absent at this check. Use the
qualified local four-worker route; do not delay the schedule for new cluster
setup. Local free space is approximately 199 GiB and available RAM approximately
380 GiB at preparation, well above the enforced reserves. Observed worker speed,
rather than available RAM alone, motivates retaining the known four-worker layout.
