# Diagnostic health review and next-stage plan

This is the preserved pre-implementation review. Subsequent actions and live
progress are documented in the
[iteration qualification execution](quantile_iteration_execution_20261216.md).

Checked December 16, 2026, **12:26 p.m. Pacific Standard Time**. This reviews the
[bounded diagnostic campaign](real_data_diagnostic_execution_20261215.md).
It does not launch fits, select hyperparameters, change a source policy, or
modify the article. The review uses the one approved diagnostic origin,
January 23, 2021, with history beginning January 1, 2010.

## Current health and exact accounting

| Variant | Returned / planned constituents | Existing stopping checks met | Reached cap without meeting checks |
|---|---:|---:|---:|
| Gaussian U-T1, M-T0, M-T1 | 3 / 3 | 3 | 0 |
| AL U-T1 | 3 / 7 | 3 | 0 |
| exAL U-T1 | 3 / 7 | 2 | 1 |
| AL M-T0 | 3 / 7 | 1 | 2 |
| AL M-T1 | 3 / 7 | 1 | 2 |
| exAL M-T0 | 3 / 7 | 1 | 2 |
| exAL M-T1 | 3 / 7 | 1 | 2 |
| **Total** | **21 / 45** | **12** | **9** |

The 21 returned fits are 46.7% of the registered constituents; this is not a
qualification-completion percentage. **24 constituents have not run.** The
nine capped fits need numerical resolution and likely further diagnostic fits;
they must not be counted as qualified simply because they returned predictions.
The unrun set is probabilities 0.20, 0.35, 0.65 and 0.80 for each of the six
quantile variants. All six medians passed. Of twelve fitted tails, three
passed and nine were capped at 150 sweeps.

There are **zero active project diagnostic jobs**, zero worker crashes, zero
recorded warnings, and zero remaining input-collection jobs. The supervisor
stopped intentionally at the tail review at **11:52 p.m. PST, December 15**.
Waiting does not advance this held queue. Unrelated server processes were not
interrupted or treated as part of this campaign.

All 21 forecasts have finite values and finite inverse transformations. Their
endpoint covariance checks passed. All 18 quantile fits have accepted final
factor integration. Receipt, source, prepared-input and stage-output hashes
were rechecked. The separate four-sweep synthetic compatibility fit passed
with exactly zero forecast difference from its retained reference.

Three complete Gaussian compact forecasts are available. No complete
seven-quantile synthesis has yet been produced for any of the six quantile
variants: each currently has only the 0.05, 0.50 and 0.95 constituents. Single
constituent predictive plots do not establish the synthesized forecast's
performance. No verification outcomes or forecast-skill comparisons were used.

Resources are healthy: about 268 GB free on the data filesystem, approximately
0.30 GB retained by this campaign, and peak worker resident memory 1.55 GiB,
below the 8 GiB address-space limit. The 21 fitting calls consumed about
5.82 hours of elapsed solver time. The separate original campaign deadline is
**5:59 p.m. PST, December 16**; no continuation should silently extend it.

The 51-origin numerical input release remains complete. Scientific source
acceptance and calibration agreement remain separate, unchanged decisions.
This diagnostic does not imply that all 51 origins have been fitted.

## What the outputs establish, and what they do not

The common-input route, masks, direct regression plus transfer structure,
Gaussian variants, quantile medians, stable factor computations and compact
output route have useful real-data numerical evidence. There is no observed
memory, storage, covariance or factor-quadrature failure explaining this hold.
The evidence points to unresolved outer-iteration behavior in the tails.
It does not establish that every coordinate update or approximation is correct.

The capped cases differ materially:

- **exAL U-T1 at 0.05:** the final recorded objective change is 0.001057125 and
  the parameter-change contribution is about 2.03e-7. Their sum exceeds the
  legacy 0.001 threshold slightly. Its last 25 objective-change magnitudes
  decrease. A modest iteration extension may suffice, but this has not been
  tested and does not certify approximation accuracy.
- **The four AL multivariate tails:** mean scale changes are small, and gamma
  is fixed at zero. They still fail both objective and scalar state criteria.
  Final objective changes are 2.50e-6 to 5.22e-6 against 1e-6; scalar state
  changes are 0.105 to 0.364. An exact conditional scale update does not imply
  convergence of the coupled state/latent/scale iteration.
- **The four exAL multivariate tails:** scale or skewness still changes as
  well as the state/objective criteria. At 0.05, mean skewness steps remain
  roughly 7.59e-4 to 1.15e-3. At 0.95, they are roughly 3.31e-5 to 4.61e-5.
  Accepted within-factor integration is distinct from convergence of the
  entire iteration.

Two implementation details require attention before prescribing a larger cap.
The multivariate state statistic is
`abs(sum(m_new^2) - sum(m_old^2))`, not `sum((m_new-m_old)^2)`. It depends on
state scale and history size and can hide changes by cancellation. For example,
(1, 0) and (0, 1) have the same squared norm but different states. Dividing
that statistic by state energy is descriptive, not a repair or acceptance rule.
Source-averaged sigma/gamma changes should likewise be supplemented by
per-source checks rather than allowing cancellation.

Also, the recorded quantity labelled ELBO decreases over the final 25 sweeps
in every capped case. We must verify its sign, terms and normalization under
missing observations, structured joint factors and discount covariance
updates before treating it as a common, fixed-objective ascent certificate.
This observation is not proof of a model error: discount-based covariance
recalculation and approximate updates may fall outside exact coordinate-ascent
conditions. It does rule out asserting exact ELBO ascent from these logs alone.
The U and M stopping quantities also have different normalizations and
thresholds; their pass rates are not direct measures of relative model quality.

For the general distinction between optimization convergence and approximation
quality, see [Blei, Kucukelbir and McAuliffe (2017)](https://www.cs.columbia.edu/~blei/papers/BleiKucukelbirMcAuliffe2017.pdf)
and [Yao et al. (2018)](https://proceedings.mlr.press/v80/yao18a.html).
Neither reference certifies this implementation or supplies its numerical
thresholds automatically. Predictive calibration requires separate validation.

## Recommended next sequence

### 1. Audit the stopping quantities and coupled update — before more long fits

Keep all existing receipts and outputs immutable. Trace the observed-data
objective against the implemented joint scale/skewness factor, latent moments,
state entropy/prior contributions, actual likelihood counts and discount
covariance updates. Retain unscaled contributions and the normalization
explicitly. Establish whether a fixed-objective ELBO interpretation applies;
otherwise label it as a numerical objective diagnostic and use appropriate
fixed-point residuals. Do not change update equations just to make a trace
monotone.

Add componentwise, scale-aware diagnostics for state means and covariances,
per-source scale/skewness moments and one additional undamped full-coordinate
update residual. Inspect historical and forecast states separately, including
the day-eight NWM boundary. Record maxima and RMS summaries and selected
forecast functionals, avoiding full historical draw arrays. Show algebraically
what each residual measures and select numerical thresholds from numerical
accuracy requirements, not observed forecast skill.

Verify the instrumentation on small Gaussian/exact-AL references and on the
existing small synthetic route. Observation masks and source counts must stay
unchanged. Check that recording a diagnostic does not alter the iteration,
random-number stream, forecast projection or future-data access. Preserve the
legacy stopping flags separately from any newly proposed diagnostic criterion.

**Decision:** distinguish a restrictive diagnostic, slow genuine convergence,
objective-accounting error, or coordinate implementation problem. The stored
scalar traces and endpoint moments cannot answer every one of these questions.

### 2. Three monitored diagnostic reruns, holding the statistical specification fixed

After that audit, first propose fresh diagnostic attempts for exAL U-T1 0.05,
AL M-T1 0.05 and exAL M-T1 0.05. These represent the three observed failure
patterns and avoid rerunning all nine capped cases before learning anything.
Keep the same 2010 history, origin, inputs, lambda, discounts, priors, c and
epsilon. A numerical budget extension is not hyperparameter selection.

An initial ceiling of **300 sweeps**, with lightweight comparisons at 150,
200 and 300 when reached, is a bounded proposal. It requires a newly versioned
configuration and guard review: the current route is deliberately restricted
to at most 200 sweeps and the current campaign uses 150. Do not edit its frozen
manifest or widen its guard in place. Keep the one-worker, memory, retained-size
and per-job limits; remeasure actual resource use.

Compare state/factor residuals and predictive functionals between iterations,
without using target outcomes. Control Monte Carlo variation explicitly when
comparing predictive quantiles; a changed sample is not evidence of changed
fitted uncertainty. Existing saved endpoint summaries are **not exact restart
states**, so the first new attempts should start afresh unless a separately
verified minimal continuation format is implemented.

**Decision:** expand only if the monitored trajectories justify it. If 300
sweeps leave material residuals, diagnose the conditioning/update rather than
starting an unrestricted series of larger caps or changing priors to obtain
a favorable forecast score.

### 3. Resolve affected tails, then finish the unrun grid

Apply the justified remedy to the remaining affected tail cases. A cap-only
change can reuse unaffected completed evidence; a changed stopping or objective
calculation needs reevaluation of affected numerical certifications. If an
actual coordinate update changes, repeat qualification for every affected
constituent, including previously passing cases where necessary. Preserve all
original classifications and source identities.

Then run the 24 unstarted constituents, reuse genuinely compatible outputs,
assemble all nine compact forecasts, and independently read them back. Check
full seven-level synthesis, support, calendar, masks, direct/transfer identity,
source-factor consistency and reproducibility. Keep the requested log1p plots.
There is no reason to discard or repeat all Gaussian fits merely because a
quantile diagnostic changes.

### 4. Close numerical qualification, then agree the calibration study

Summarize supported methods, numerical limits, failure handling, cost and
storage. Separate optimization evidence from approximation-quality studies,
using manageable simulations or a justified small posterior reference when
appropriate. Successful execution at this one wet-season origin does not
establish performance across seasons or full-1993 runtime.

Continue the source-evidence review and the pooled-versus-seasonal protocol
planning in parallel. Before the large study, agree the season/conditioning
rule and fallback, finite candidate menu, training/assessment chronology,
proper-score objective, common cases, numerical eligibility and compute budget.
No new calibration choices, full-data replacement fits or article changes are
launched by this health review.

## Timing and reproduction

**No running-job completion ETA exists now: the supervisor is held.** Once the
numerical audit is implemented and the next diagnostic package is authorized,
the three proposed reruns would take roughly **1.5–2.5 hours of solver time**
if they need comparable work per sweep. Preparation and diagnosis are additional.
The 24 currently unrun constituents would take roughly **6.5–9 hours serially**
if their iteration counts resemble those already measured; this estimate excludes
tail reruns, corrections and any increase beyond the old 150-sweep budget.
Recalculate after the three probes. No calendar finish time is promised before
that decision.

Read-only health and trace-analysis evidence:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/diagnostic_health_20261216_r01`.
It contains `analyze_traces.py`, `health.json`, `trace_summaries.json`,
`traces.csv`, `plot_traces.R`, and `tail_numerical_traces.pdf`.
The trace parser verifies the executed sweep counts; U logs print a zero-based
counter, which is converted to the executed sweep number. Printed objectives
are rounded, so precise terminal changes use the separately printed criterion
and retained result fields, rather than differences of rounded objective values.

Monitor the preserved campaign with:

```sh
python3 -B scripts/check_real_data_diagnostic.py
```

The audit does not change the fitting source, source decisions, article,
reference forecasts or held queue. Its recommended action is **numerical
investigation now, followed by a small controlled diagnostic package**, rather
than waiting or launching the remaining grid blindly.
