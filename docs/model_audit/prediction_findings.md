# Gaussian prediction audit, 2026-12-05

This audit changes current code and bounded diagnostic experiments. It does not
replace article results or modify manuscript files. Simulation and predictive
comparisons here concern marginal distributions at each lead, not joint paths.

## Confirmed findings and corrections

1. **Univariate distribution:** the closed-form fit already generates integrated
   Student-t predictive draws. Full and smoke scoring previously ignored these
   and rebuilt Gaussian state draws independently of observation-variance draws.
   New fits retain the distribution's degrees of freedom, location, squared
   scale and direct draws inside `new_theta`. All three scoring routes select
   this target without adding noise a second time. Older bundles' existing
   `y.fore.draws_50_NDLM_univar_synth_DISC` are accepted explicitly.

2. **Independent innovations:** latent-state reconstruction and observation-noise
   generation both reset the generator to seed 777. For a scalar state of variance
   v and noise variance s, the repeated standardized innovations yield variance
   `(sqrt(v) + sqrt(s))^2` rather than `v + s`. The noise stream now has a fixed,
   distinct seed offset. Both generators preserve the caller's RNG state.
   The regression uses 100,000 draws and checks independence and variance sums
   against six Monte Carlo standard-error bounds.

3. **Observation units:** current Gaussian input loaders retain log1p discharge.
   Names ending in `_loglog1p` did not establish that their values had that scale.
   The previous scoring helper exponentiated these predictions. Modern fitted
   objects now explicitly declare `internal_scale = "log1p_cms"`; the new helper
   preserves that scale, and raw discharge is subsequently `expm1(log1p_value)`.
   Compatibility names remain aliases for fitted-scale arrays; consumers should
   use `internal_scale` and `predictive_internal` to establish their meaning.
   Historical objects lacking scale metadata retain the old transformation only
   as an explicit, once-warned `internal_scale_source = "legacy_default"`.

4. **Complete gauge projection:** fallback reconstruction truncated loadings to
   the base state. Modern objects export each lead's complete gauge loading.
   Reconstructed means/variances use `h' m` and `h' C h`, including transfer and
   cross-covariance terms. A three-lead test changes state dimension and loading
   to verify this independently. Legacy base-state fallback remains labelled.

5. **Student-t state sampler:** R's `chol(C)` returns upper U satisfying
   `t(U) %*% U = C`. Both univariate samplers multiplied `U %*% Z`, which has
   covariance `U %*% t(U)`. They now multiply `t(U) %*% Z`. Non-diagonal t-scale
   and projected-CDF tests cover both samplers. The multivariate helper's
   corresponding correction is recorded in the core audit.

6. **One-lead extraction:** a single forecast column was dropped to a vector,
   then transposed into the wrong orientation. Explicit matrix dimensions now
   preserve `[sample x horizon]` for a one-lead forecast.

7. **Export consistency:** main model exports retain full loadings, scale
   metadata, objective classification, returned-factor diagnostics and complete
   variational-factor parameters. The fit-stage export helper invalidates cached
   gauge draws when forecast covariances change; the prediction helper then uses
   exported moments. The root audit owns the separate export regression tests.

## Additional specification correction: seasonal observation loadings

The univariate builder populated only the local-level coordinate 1 and transfer
coordinate 8 in both historical and forecast observation rows. Coordinates
2/4/6, the observable coordinates of the three harmonic pairs, were zero.
The initial covariance, transition and discount construction are block-diagonal
between these pairs and the observed states. Consequently all six seasonal
coordinates were completely unobservable and could not affect gauge predictions.
Changing their discounts could not remedy the omission.

This is a model-specification defect, not an intended distinction between U and M.
The article's Seasonal Rotations appendix explicitly gives
`F = (1,1,0,1,0,1,0)'`; its comparison specifications vary likelihood, information
sources and forecast transfer. The legacy univariate model builds
`polytrendMod + seasMod`, whose seasonal constructor loads the first coordinate
of every pair. The earlier publication plan also specifies the same harmonics
for the univariate and multivariate Gaussian variants. The omission was already
present at the univariate family's introduction in commit `3232524`.

The minimal correction populates historical and future coordinates 1/2/4/6,
leaving the forecast transfer keep/drop rule unchanged. A deterministic 16-step
fixture uses period 16 and frequencies 1/2/3. The old base-state observation
matrix has rank 1 and Gram eigenvalues `(16,0,0,0,0,0,0)`; the correct loading has
rank 7 and eigenvalues `(16,8,8,8,8,8,8)`. The regression independently checks
cosine and sine responses from every pair through the actual forecast matrices,
under both transfer settings. It does not compare posteriors of different models.

**Affected N-U-T1 fits require refitting.** Rescoring or regenerating predictions
from the old posterior cannot supply seasonal learning that never occurred.
The interrupted r01 bounded study remains preserved; the corrected source must
pass the complete deterministic and synthetic stages before a new bounded study.

## Implemented route

`post_ndlm_fitted_predictive_draws` in `R/environmetrics/02_helpers_core.R` is the
common entry point for full, smoke-fast and NDLM-only forecast scoring. It prefers
saved integrated predictions, can regenerate a declared Student-t distribution,
and otherwise combines Gaussian variational gauge draws with the gauge source's
observation-variance draws. Missing historical metadata never silently claims
complete mathematical equivalence.

The results identify predictive method, internal scale, scale provenance, gauge
projection and marginal sampling interpretation. The Gaussian helper also records
the observation-noise seed and variance source.

## Verification

`tests/testthat/test_model_audit_prediction.R` executes independent analytical
checks, Student-t CDF comparisons, a tiny closed-form fit and save/reload aliases,
and actual scoring expressions extracted from full/smoke modules plus the
NDLM-only script prefix. Fixtures with `log1p(12)` verify unchanged fitted-scale
values and raw discharge 12, rather than relying on historical variable names.

Command:

```sh
Rscript -e 'testthat::test_file("tests/testthat/test_model_audit_prediction.R", reporter="summary")'
```

The current prediction suite contains **14 blocks and 81 passing assertions**,
including the seasonal-loading regression. The post-correction targeted run is
listed below. Separately recorded neighboring checks cover postcorrection
(7 assertions), CRPS tables (64), and univariate R/C++ recursions (40); these
counts are not added twice to the complete-suite total. The authoritative full
run counts come from the latest matching runtime manifests and execution summary.
No conclusions about numerical changes in the article follow from these
artificial examples; that requires the separately recorded bounded experiments
or subsequent refits.

### Seasonal-loading correction verification

With single-threaded OMP/OpenBLAS/MKL settings, the post-correction targeted run
passed **142 assertions across 25 blocks**, with no failures, errors, warnings
or skips:

| File | Blocks | Passing assertions |
|---|---:|---:|
| `test_model_audit_prediction.R` | 14 | 81 |
| `test_ndlm_univar_wh_recursions.R` | 6 | 40 |
| `test_ndlm_save_state.R` | 1 | 9 |
| `test_ndlm_horizon_contract.R` | 4 | 12 |

These include the independent seasonal observability/response fixture and actual
R/C++ conjugate-recursion comparisons. No full model was fitted for this targeted
verification. The interrupted r01 and r02 artifacts remain preserved. The final
r03 study repeats the complete deterministic and simulation stages on its frozen
source; its execution manifest records the observed full-suite counts.
