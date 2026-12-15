# Calibration recommendation for discussion

December 15, 2026. **Discussion only: no protocol agreed, configuration selected,
fit authorized or queue created.** The [preparation review](precalibration_decision_review_20261215.md)
states the current source and method prerequisites. The [detailed existing plan](calibration_validation_plan.md)
remains the mathematical and retention reference. This note narrows the
recommendation without activating it.

## Recommended design

Use one modest, interpretable selection procedure per model variant, shared
across cutoffs. Keep the registered 21 calibration origins in 2021, three
separation dates, 23 assessment origins in 2022 and four additional illustrations.
Use expanding histories from 1993 after source acceptance. Newly available
observations may update each fit, while the selection rule remains fixed.
This follows the rolling-origin forecasting principle described by
[Hyndman and Athanasopoulos](https://otexts.com/fpp3/toolbox.html#time-series-cross-validation).

The last calibration origin, November 19, 2021, has targets through December
17; assessment starts January 18, 2022. Freeze selection only after the required
calibration outcomes were available and before the first assessment decision.
That publication check is not established by calendar separation alone. If it
fails, move the boundary before execution and recalculate the complete design.
Existing inspected cases mean this is a retrospective chronological assessment;
do not describe it as a newly untouched prospective experiment.

Initially avoid separate tuning at every origin. With this small calendar it
would be unstable and expensive. A future adaptive rule could be legitimate,
but must itself be specified and evaluated using only earlier information.

## Economical selection without treating Gaussian fits as proof

1. **Choose a very small physical menu.** Start from precipitation and soil,
   with direct and transfer effects retained. Contrast a basic recipe with
   one prespecified antecedent/interaction recipe. The older plan permits a
   third recipe; use it only for a specific physical reason. Define scaling,
   lags and interactions using permitted training information. Do not eliminate
   a variable solely because a Gaussian 95% credible interval includes zero;
   direct and transfer terms can be correlated, and tail relevance can differ.
2. **Use Gaussian M-T1 to nominate structures.** The six existing proposed
   screening origins span January, March, May, July, September and November
   2021. A grid such as λ ∈ {0.95, 0.97, 0.99} is an illustration for agreement,
   not a selected grid. For an isolated transfer impulse these correspond to
   roughly 13.5, 22.8 and 69.0 days of half-life; continuing forcing changes the
   actual response. Two recipes × three λ values × six origins require 36
   Gaussian fits. Use a bounded subsequent discount/prior comparison, without
   an unrestricted Cartesian product. The existing 108-fit envelope is a
   ceiling for discussion, not a target to exhaust.
3. **Protect a simple physical candidate.** Carry it into the quantile stage
   regardless of Gaussian ranking. Gaussian screening nominates candidates;
   it cannot establish AL/exAL tail performance or determine their scale and
   skewness priors. Preserve at most two serious structural candidates unless
   a declared diagnostic justifies another.
4. **Check actual quantile models.** Median and two tails provide a cheap
   diagnostic stage, followed by all seven probabilities and the final
   synthesis at the same screening origins. Partial-quantile scores cannot
   choose a winner for the seven-level objective. Give each active family and
   structural variant a bounded opportunity to refine applicable controls.
   Do not tune seven unrelated hyperparameter grids.
5. **Prefer paired confirmation on the full calibration calendar.** If two
   candidates remain scientifically plausible, compare both on the same 21
   origins. Then freeze one specification per variant. This is more persuasive
   than selecting a close winner from only six origins. If cost requires the
   older one-finalist design, declare that the six origins select it and the
   remaining calibration origins assess its stability; they do not retroactively
   establish a 21-origin comparison. Never compare a six-origin candidate
   average against a 21-origin incumbent average.

Use the same input release, physical predictors and comparison calendar across
methods. Family-specific priors remain legitimate. Report separately whether
comparisons target the best reasonably calibrated method or the isolated
effect of one component under common settings. Equal numeric hyperparameters
need not mean equal prior information. Restricting the search and separating
selection from evaluation address selection variability described by
[Cawley and Talbot](https://jmlr.org/papers/v11/cawley10a.html); this does not
guarantee that a finite search finds a global optimum.

## Discounts, c and ε

Use a documented near-static coefficient baseline and a small alternative for
structural adaptation. Near-one discounts are defensible hypotheses, not a
guarantee of good forecasts. Verify effective values: the Gaussian controls
currently cap at 1−10⁻⁸, so requesting 1−10⁻¹⁰ does not implement that request.
Changes in covariates and discounts also change the historical covariance
anchor; retain a limited joint structure/prior check.

In the quantile multivariate implementation,

\[
 W_{\mathrm{new}}=\frac{\epsilon c W_T+U}{\epsilon+1}.
\]

With c = 1 and ε = 365, the map gives 365/366, about 99.73%, weight to the
historical anchor. This is a strong-anchoring candidate. It is not 365 observed
innovations, a calibrated forecast-confidence probability or automatically an
exact conjugate posterior. The proposed 30, 100 and 365 values all strongly
anchor this map; their dimension-dependent expected-precision effects also
need review. If they imply almost identical behavior, compare fewer values
and reserve one weaker-anchor sensitivity for a clear scientific question.

The Gaussian inverse-Wishart route has different degrees of freedom and
expected precision. Translate choices through their actual covariance and
precision implications rather than copying numeric ε between families.
Univariate routes do not have the same multivariate c/ε controls. Use proper
family-specific scale/skewness and state priors; distinguish them from
initialization and numerical jitter. Small prior predictive checks should
exclude implausible variability before costly selection, consistent with
[Gelman et al.'s Bayesian workflow](https://arxiv.org/abs/2011.01808).

## Selection score and verification

I recommend discharge-scale WIS at the existing seven probabilities as the
primary objective. With the standard interval weights,

\[
 \mathrm{WIS}=\frac{2}{7}\sum_{\tau\in
 \{.05,.20,.35,.50,.65,.80,.95\}}\rho_\tau(y-Q(\tau)),
\]

exactly corresponding to the median and central 90%, 60% and 30% intervals.
It is a proper score for these reported quantiles and a finite-grid CRPS
approximation, not an identical full-distribution score. The seven-level
example is directly discussed by [Bracher et al.](https://doi.org/10.1371/journal.pcbi.1008618).

This choice also addresses the existing mathematical finding: inverse-log
Student-t predictions in Gaussian U can have divergent continuous raw-scale
CRPS. Finite-matrix CRPS is still calculable but does not resolve that tail
question. Retain clearly named finite-forecast CRPS and log-scale scores as
companions; do not clip extremes or silently change a predictive law for a
convenient score. Keep the exact final quantile source, estimator and transform
order fixed and saved.

Equal weights to mean WIS at days 1–8 and days 9–28 are a reasonable proposal
if both horizons matter scientifically. This makes each short-range day count
2.5 times as much as each extended-range day; equal daily weights are another
defensible objective. Choose that tradeoff before fitting. Compare raw NWM and
NWM-only postprocessing only through day eight; report full-horizon comparisons
only for methods that support them.

Use the already qualified verification masks. Score every method on the same
eligible cases, preserve exclusion reasons and denominators, and never let a
numerical failure create an easier candidate-specific sample. If an entire
origin/lead group has no eligible observations, apply a prespecified common
exclusion/renormalization rule or stop the comparison; a missing group is not
a zero score. Fix numerical tolerances, retry rules and practical ties before
ranking; prefer the simpler eligible candidate when gains are smaller than
the declared practical/numerical tolerance.

Assess calibration, coverage and width as well as scores. Include persistence,
seasonal climatology, raw products and the established single-product and
multimodel EMOS comparisons where their own input/training qualification
permits. Give baselines the same information deadline and common verification
cases. Fit any adaptive postprocessor chronologically; do not evaluate its
calibration training pairs as if they were independent forecasts.

Keep three questions separate: whether the numerical iteration is sufficiently
stable, whether VB approximates the intended posterior adequately, and whether
issued predictive intervals have useful empirical coverage. Implementation
parity establishes none of the latter two. A bounded simulated-data study,
with known truth and a tractable posterior reference where feasible, can assess
approximation error before an expensive campaign. VB parameter intervals do
not become predictive intervals, and finite simulation evidence cannot guarantee
their equivalence or exact coverage on the river series.

Keep wet/dry and version-regime summaries descriptive, with thresholds defined
from permitted historical/calibration information. Adjacent 28-day windows
overlap; use paired origin-level comparisons with temporal dependence accounted
for, and the embedded 30-day grid as a prespecified sensitivity. Block lengths
and uncertainty method need agreement; 23 origins provide limited evidence for
precise tail or subgroup claims. Verification should cover reliability,
sharpness and usefulness alongside accuracy, as recommended by the
[WMO hydrological verification guidance](https://wmo.int/media/news/wmo-issues-guidelines-verification-of-hydrological-forecasts).

## Cost and stopping point

| Unlaunched scenario | Actual solver constituents |
|---|---:|
| One specification, all nine variants, one origin | 45 |
| One specification, all 21 calibration origins | 945 |
| Two candidates for all six quantile variants, three probabilities, six origins | 216 |
| Same quantile candidates, all seven probabilities, same six origins | 504 total; 288 additional if identical earlier fits are reusable |
| Same quantile candidates, all seven probabilities, all 21 origins | 1,764 total; 1,260 additional after the six-origin full-grid stage |
| Final one specification, all nine variants, 23 assessment origins | 1,035 |
| Lower-cost common assessment, 12 origins at 30-day spacing | 540 |

These are alternative/nested scenarios, not additive launch authorization.
Reuse a completed fit only when inputs, numerical method, effective controls,
initialization and required predictive RNG/representation agree. Count every
attempt, including failures; baseline and diagnostic costs are additional.
Choose assessment density using measured cost before assessment scores.

Retain compact forecasts, final quantiles, per-case scores, diagnostics,
endpoint summaries and reproducibility identities. Reference shared histories
once, cache compilation, and retain full factors only for named diagnostics.
The existing 5 MiB routine-output target and fixture runtime are not qualified
full-history resource limits. Production limits and concurrency follow measured
real-data costs, not all available CPUs by default.

The immediate next step is source/method closeout, then the diagnostic pilot;
calibration choices follow that evidence. This design addresses the main
statistical concerns a reviewer could raise, but neither a plan nor a small
validation calendar can promise reviewer acceptance or good predictive results.
