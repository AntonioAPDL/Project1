# One concrete decision before full-history fitting

Subsequent status: the owner instructed implementation of this presented plan.
The [one-job execution record](first_gaussian_production_20261217.md) now governs
its approval and runtime. The proposal below remains the exact frozen specification.

December 17, 2026 (Boston date). The [current plan](current_calibration_planning.md)
closes source adoption, targeted covariance diagnostics, component-prior review,
the adopted-input consumer and width-menu preparation. Reuse those results.
This document completes the control translation and proposes **one job** for
explicit approval. It does not adopt the broader calibration protocol.

## Completed preparation

**Constructor controls.** Gaussian M consumes inverse-gamma shape/rate, Gaussian
U consumes `n0,S0`, and the quantile constructors consume the **mean and variance
of sigma's inverse-gamma prior**, not shape/rate. The new
`calibration_width_prior_controls()` translates an explicitly requested menu entry
to these existing controls without changing the environment, choosing a prior or
fitting. exAL requires its skewness prior explicitly; AL refuses continuous
skewness tuning. Apply requests in an isolated, clean worker: the returned controls
do not themselves neutralize unrelated ambient settings.

All three widths, nine variants and seven probabilities where applicable passed
through the existing constructor controls: **135 cases**, including all existing
multivariate source rows. Reconstructed shape/rate agree to floating-point
tolerance. Reuse the previously verified routed call sites; no filtering,
smoothing or VB update was invoked or changed.

**Forecast retention.** Gaussian M can regenerate predictions from forecast-state
means/covariances, complete gauge loadings and the gauge inverse-gamma factor.
A new helper retains these fields and the model specification while omitting
historical states and draws. Its prediction wrapper requires regeneration.
After serialization, both M variants reproduce exactly the same seeded
2,000-draw forecasts in analytic fixtures. This is forecast reproduction,
**not** an iterative-fit restart or joint trajectory representation. Gaussian U
and quantile restart mechanisms are unchanged.

The focused suite passes **469 assertions**. Four initial test failures came
from R partial `$` matching in absence checks (`sm` matched `sm_ens`); exact-name
checks fixed the test. Compact forecast parity already passed. Logs are preserved.
No new source collection, numerical-fit campaign or historical-input reread was
needed.

## Proposed first job

| Item | Proposed setting |
|---|---|
| Work | One Gaussian M-T1 fit; stop after its result and qualification report |
| Origin/history | January 23, 2021; 10,250 daily states from January 1, 1993; observed gauge through January 22 |
| Inputs | Adopted release, P0 precipitation/soil; common direct regression **and** existing transfer; no climate PC1 |
| Features | Existing log1p precipitation, physical soil, history-only zscore; ordered PPT/SOIL |
| Persistence | lambda .97, unchanged immediate-coefficient parameterization |
| Residual prior | Reference conditional likelihood IQR .5 in log1p units; observation variance IG(3, 0.36736730917628785), for each source |
| Base-state discounts | .9999 for level and the three seasonal blocks |
| Direct/transfer discounts | `1−1e−8` for direct coefficients, transfer coefficients and transfer-response state |
| Discrepancy multiplier | `1−1e−8`; effective base discrepancy discount .999899990001 |
| Direct prior | Zero mean, variance .7 in Gaussian M state units; native remaining state-prior constructors retained |
| Forecast covariance | c=1, epsilon=365; existing Gaussian IW offset 4, scale multiplier 1, jitter 1e−8 |
| Seasonality | Existing period 363.5854 and exact harmonics `(1,2,1/6.8068493)` |
| Solver | Existing C++ backend; maximum 500 sweeps, minimum 50; native tolerances 1e−6 and 2.5e−4; undamped variance update |
| Forecast | 28 days; 2,000 regenerated draws; `expm1`, clip at zero, then type-7 physical-scale quantiles |
| Retention | Four native diagnostic draws; retain small forecast replay, final forecasts, settings, endpoint summaries and numerical traces; no historical draw cubes |
| Resources | One worker/thread; 8-hour wall limit, 8 GiB address space, 64 MiB retained, 20 GiB disk reserve |
| Failure | Preserve compact diagnostics and stop; no automatic retry, tolerance relaxation, added origin or expanded grid |

These are interpretable starting settings, **not an optimum found from data**.
Width .5 is the central menu entry, not an estimated observation-error scale.
Epsilon is a concentration parameter, not 365 independent daily observations.
Clipping creates an atom at zero and differs from truncation. Comparisons must
apply the eventually registered support rule consistently.

The [machine proposal](../../config/current_first_calibration_job.json) binds the
requested controls, actual constructor values, source/code identities, seeds,
resource limits and acceptance rules. Its generator runs constructors only and
cannot fit. Preparation does not select these values. Your earlier requirement,
“Any full data run to substitute the current reference work needs my approval,”
and the later explicit-approval boundary in the staged plan remain in force.
No full-history job has been launched.

## What approval would enable

Implement the bounded production entry point using this exact proposal and an
approval record tied to its hash. Reuse the adopted reader and native Gaussian
fitter; preserve the synthetic-only and quantile diagnostic entry points. Before
execution, check history, masks, direct/transfer specification, effective settings,
source identities and dimensions. Record the actual C++ backend/compilation receipt;
do not silently fall back to another route if a dependency is missing.
Read active dimensions from the constructed registry, not legacy descriptive
dimension fields in the constants list.

Require native numerical convergence, finite forecasts and positive-definite
forecast covariance matrices. Inspect existing extra undamped factor-update
residuals, with proposed relative limits 2.5e−4 for variance and forecast covariance;
hold warnings for review. Preserve stabilization counts and the **partial objective
proxy** label. Numerical stabilization does not establish a global ELBO, posterior
accuracy or predictive calibration. A timeout or unmet criterion is a stopped
qualification, not a forecast whose difficult cases can disappear from ranking.

Regenerate forecasts from the small replay and compare exactly with prediction
from the full fit before accepting export. Do not save the whole fit. Measure
required retained bytes against the cap; stop for a retention decision if essential
evidence exceeds it rather than silently dropping fields. Preserve compact failure
traces without large sampled-state cubes.

This one job does **not** score future gauge outcomes, rank candidates, approve
the entire study protocol, open assessment scores or replace article references.
It can count toward calibration only if the eventual specification, inputs,
code, predictive representation and numerical policy match; otherwise retain it
as qualification evidence without claiming fit reuse.

This narrows the earlier ordering: a specifically approved, unscored first job
could precede agreement on the entire calibration protocol. It provides the missing
actual-size cost measurement without opening evaluation outcomes or launching a
grid. The tradeoff is possible loss of reuse if its specification later changes.
If avoiding even that one potentially unused fit is the priority, agree the full
protocol first; no additional numerical preparation is required for that choice.

## Finite sequence from here

1. Approve this one complete proposal or revise its explicit settings.
2. Execute one bounded background job, measure runtime/memory/storage and stop.
   Use the measurements to determine affordable concurrency; a serial iteration
   does not benefit automatically from additional cluster cores.
3. Agree the finite candidate/protocol allocation in the existing staged plan.
   Confirm serious Gaussian nominees in AL/exAL; compare eligible finalists on
   the common calibration dates. Reuse successful matching jobs.
4. Prepare the correct-reach/time EMOS baseline before its assessment comparison.
   Then freeze selection and assess. Reference replacement remains separate.

No provider reply, generic diagnostic campaign or repetition of the width-menu
calculations is needed before the one-job decision. The eight-hour ceiling is
**not an ETA**. Nothing is currently running to wait for.

## Reproduce preparation

```sh
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_width_controls_first_job.R",stop_on_failure=TRUE)'
Rscript --vanilla scripts/prepare_first_calibration_job.R /absolute/repo /absolute/new/proposal.json
```

The first command uses constructors and analytic forecasts only. The second
validates the adopted source chain and emits an unapproved proposal, refusing to
overwrite a file. The pointer binds the checks and preparation resource receipt.
Existing numerical archives and article results are unchanged.
