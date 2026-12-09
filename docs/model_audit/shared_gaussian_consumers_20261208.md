# Actual Gaussian consumption of shared inputs — 8 December 2026

This bounded qualification connects the normalized shared arrays to the actual
Gaussian fitting routines for `N-U-T1`, `N-M-T0` and `N-M-T1`. It does not adopt
a weather source, change the article, replace a saved reference fit, choose a
calibration specification or authorize full-history fitting.

## Audit and implementation decision

The existing native routines already have observation-mask support. Their
univariate filter performs a prediction-only update when gauge discharge is
absent; its normal–inverse-gamma degrees of freedom and scale change only after
an observed gauge value. The multivariate sequence builder constructs only the
observed historical rows, retains the daily state calendar, and removes the
unissued NWM ensemble after day eight. Its inverse-gamma updates use the number
of actually consumed rows and the corresponding expected residual sums of
squares. Existing kernel tests also compare the R and C++ routines.

The appropriate next change is therefore an explicit input adapter and an
execution qualification, rather than another Gaussian statistical engine.
No native Gaussian source or numerical update was changed in this stage.

`R/calibration/shared_gaussian_consumer.R` sources the existing native modules
into an isolated owner, takes the common named mapper as its input boundary,
and calls `ndlm_univar_run_closed_form()` or `ndlm_exact_fit()`. It accepts only
explicit synthetic fixtures with at most 64 historical states. Fixture
constructors cannot inherit another job's numerical settings, calibration
specification or output directories; the original environment is restored
even after an error.

The mapper routes gauge, NWM and GloFAS by name. Historical Gaussian channels
are `usgs`, `nws` and `glofas`; their order is not inferred from the quantile
data frame. Issued discharge ensembles are transformed member by member before
their model-scale means are computed. Twenty unavailable NWM days remain `NA`
and contribute no likelihood rows.

## Predeclared checks

The deterministic physical fixture has distinct gauge, NWM and GloFAS signals,
two weather predictors, all 31 weather members, 51 GloFAS members through day
28 and seven NWM members through day eight. The complete baseline has 48
historical states. A separate 16-state masked fixture includes source-specific
gaps, a day when all historical channels are absent, and two trailing days
without gauge observations.

All standard discounts are 0.999; direct-coefficient discount is 0.9999 with
zero-centered prior variance 0.7; transfer persistence is 0.98. The multivariate
forecast covariance prior uses `c=1`, `epsilon=8`, with proper observation
variance priors. These are controlled numerical fixture settings. They are not
selected study parameters and do not guarantee predictive performance.

| Check | Calculation and acceptance criterion |
|---|---|
| Univariate filtering | Complete, masked and wholly absent gauge histories agree with an independently coded full-covariance normal–inverse-gamma recursion; absolute error below `1e-8`. |
| Univariate forecasting | All 28 future mean and covariance recursions agree with an independent discount-based prediction from the final filtered state; absolute error below `1e-8`. |
| Multivariate smoothing | Complete, masked and all-source-absent histories, for both forecast transfer settings, agree with an independent joint-precision posterior. Maximum error divided by `1 + max(abs(reference))` is below `3e-7`. The component oracle uses 16 historical and four future states; actual fits retain 28 future states. |
| Observation-variance update | Counts, inverse-gamma shapes and rates agree with independent observed-only counts and posterior residual sums of squares. |
| Empty historical day | Filtering equals the full daily prediction, with no fabricated observation or likelihood contribution. |
| Model structure | Both modes retain transfer in history and direct regression throughout. `M-T0` removes only future transfer. Day eight has 58 product-member rows; day nine has 51 and no NWM row. |
| Complete-data parity | Each actual baseline fit is compared with a second native fit whose historical channels and issued ensembles are specified independently by name; fitted scientific arrays and sampled draws must be bitwise identical. |
| Actual masked fitting | A separate actual fit for each variant accepts the ragged fixture, yields finite predictive outputs, and has the exact observed-only likelihood counts. |
| Prediction | Existing `calibration_gaussian_forecast()` generates the predictive scale-mixture or Student-t marginals from the actual fitted object. Mean-state draws are never substituted for predictive draws. |

The tests are in `tests/testthat/test_shared_gaussian_consumer.R`. Their six
distinct test blocks contain multiple numerical expectations. JUnit assertion
counts must not be reported as six distinct model experiments.

## Executions and artifacts

Runtime root:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01/
├── gaussian_actual_r01/       # preserved initial six-fit execution
├── gaussian_actual_r02/       # final-source six-fit complete-data qualification
│   ├── assessment.json
│   ├── actual_fits.rds
│   ├── N-U-T1.rds
│   ├── N-M-T0.rds
│   └── N-M-T1.rds
├── gaussian_masked_r01/       # three separate masked actual-fit smoke checks
└── gaussian_checks/          # JUnit, logs and /usr/bin/time resource records
```

The first execution was preserved when the common mapper acquired stricter
validation guards. The final complete-data execution repeats its six small
fits and binds the final mapper, fixture, native modules, wrapper, prediction
helpers and command source. The runner checks those source identities again
after fitting. There are **15 actual Gaussian executions** across the preserved
and final runs: six initial, six final baseline/parity, and three final masked
checks. The final qualification consists of three baseline outputs, three
parity controls and three masked checks; it does not represent 15 distinct
scientific configurations.

The finalizer should read `gaussian_actual_r02/actual_fits.rds`. It is a named
list of three variants; each element contains `$fit` (the native fitted result),
`$inputs`, `$constants`, `$controls`, `$elapsed_seconds` and source identities.
Iteration status is in `$fit$iterations_completed`, `$fit$converged` and
`$fit$convergence_reason`. The existing compact finalizer operates on `$fit`.
The masked outputs are separate diagnostic fixtures, not replacements for the
complete baseline outputs.

| Final execution | Actual fits | Elapsed wall time | Peak resident memory | Retained directory bytes |
|---|---:|---:|---:|---:|
| Complete baseline and parity, `gaussian_actual_r02` | 6 | 25.66 s | 162,236 KiB | 3,821,412 |
| Masked smoke checks, `gaussian_masked_r01` | 3 | 10.15 s | 136,712 KiB | 1,119,190 |

Baseline fitting times were 0.698 s (`N-U-T1`), 5.801 s (`N-M-T0`) and
4.702 s (`N-M-T1`); paired control times are recorded separately. The masked
multivariate likelihood counts were exactly 12 gauge, 69 NWM and 1,442 GloFAS
rows, including issued members. The masked univariate degrees of freedom were
`20 + 12`. Both executions reported no warnings and no covariance projections,
eigenvalue floor/cap clipping, observation-variance caps or latent-variance
clipping. These are finite-fixture checks, not full-data resource estimates.

## Interpretation

Complete-data input parity is bitwise exact for all three variants, and the
independent component calculations pass their declared tolerances. This
supports correct routing, observed-only Gaussian updates and preservation of
the audited complete-data arithmetic under the shared input adapter.

The multivariate runs deliberately stop after three baseline sweeps or one
masked sweep. Their iteration-limit status is retained. This bounded exercise
does not establish variational convergence or real-data forecast quality.
The univariate filter is closed form.

Physical prediction uses the existing explicitly declared `clip_zero` support
policy. In the final complete-data fixture, 40 of 896 univariate draws and one
of 896 draws from each multivariate variant require clipping. These counts are
reported, rather than being hidden or interpreted as a calibration study.

Historical numerical-edition, publication-time, spatial and soil-variable
qualification remain separate gates. None becomes satisfied because a
synthetic model test passed. Full-history replacement fits still require the
user's later approval.

## Reproduction

Use the shared global worker lock and one BLAS thread for every fitting or
compilation command. Both output directories must be new:

```sh
TASK_ROOT=/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/model_consumer_20261208
TASK_RUNTIME=/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01
flock "$TASK_RUNTIME/model_worker.lock" env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  Rscript "$TASK_ROOT/scripts/check_shared_gaussian_consumers.R" "$TASK_ROOT" "$TASK_RUNTIME/gaussian_reproduction_complete"
flock "$TASK_RUNTIME/model_worker.lock" env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  Rscript "$TASK_ROOT/scripts/check_shared_gaussian_consumers.R" "$TASK_ROOT" "$TASK_RUNTIME/gaussian_reproduction_masked" masked
```

For tests from the repository root, use
`testthat::test_file("tests/testthat/test_shared_gaussian_consumer.R", stop_on_failure=TRUE)`
under the same lock and thread controls. The reported resource measurements
include actual fitting, predictive generation and saved native fixture files;
they are not production speed or full-history memory estimates.
