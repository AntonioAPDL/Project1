# Direct regression with transfer: implementation and verification

Date: 7 December 2026, America/Los_Angeles.

This report implements the [refined plan](direct_regression_transfer_extension_plan.md)
within the pre-fit scope. The direct-plus-transfer capability is opt-in across
all nine active variants. The user accepted a common direct coefficient block,
the existing transfer timing, direct regression retained in M-T0 forecasts,
configurable near-static coefficient evolution, and recursive discount-based
future innovations in the new univariate quantile model. Numerical settings
remain for calibration. No real-data fits, replacement reference fits, input
archive changes or article edits were made.

## Specification and implementation

The common observation location is

\[
\eta_{t0}=f_t^\top\theta_t+z_t^\top\beta_t+\zeta_t,
\qquad
\eta_{tj}=\eta_{t0}+f_t^\top\delta_t^j.
\]

Direct coefficients beta and transfer coefficients psi are distinct joint
state coordinates. The transfer remains
\(\zeta_t=\lambda\zeta_{t-1}+x_t^\top\psi_{t-1}+w_{\zeta,t}\).
Source discrepancies retain the original base dimension. Current transfer
inputs already contribute contemporaneously; separate direct and transfer
coefficients need not be well identified. Total effects and their joint
uncertainty remain the main interpretation.

| Area | Completed work |
|---|---|
| Shared construction | Named canonical blocks, direct-feature selection/order, explicit projections and complete observation loadings; direct priors and discount must be supplied explicitly |
| Gaussian U | Conjugate common-variance scaling retained; historical/future direct loadings, priors, evolution and Student-t predictions use the enlarged state |
| Gaussian M-T0/M-T1 | Both historical observation builders and residual/summary calculations use daily loadings; rectangular projections preserve direct states and cross-covariances when transfer or a product is removed |
| AL/exAL U | Actual legacy bridge, native state dimensions, sampling, saved state and future propagation extended; full residual moments and joint endpoint propagation checked |
| AL/exAL M-T0/M-T1 | One native direct prefix, explicit canonical permutation, per-lead observation cubes, enlarged native dimensions, residual moments, forecast/smoothing bridges and saved readouts |
| Saving and orchestration | New files use `_direct_v1.RData`; internal compatibility names remain; disabled defaults retain old paths; incompatible warm starts are rejected |
| Run identity | Explicit config controls and a successful-fit identity receipt bind the declared direct specification and executed code; source hashes are checked at fit start/end |
| Compact outputs | Small direct-setting identities, optional probability-specific constituent identities, immutable export/readback and separate verification; no historical loading cubes enter these metadata summaries |
| Readers and diagnostics | Saved full loadings replace positional forecast projections; historical/forecast component summaries use named coordinates and full joint covariance |
| Theory | Both [Gaussian](gaussian_theory.tex) and [quantile](quantile_theory.tex) references now state the extension, priors, projections and complete location moments |

For two direct and two transfer features with a seven-dimensional base, the
multivariate historical state has 26 coordinates. M-T1 has 26 forecast
coordinates through day 8 and 19 afterward; M-T0 has 23 and 16 respectively.
The direct block occurs once, rather than once per observation source.

Near-static beta discounts govern their declared historical innovation block.
The existing multivariate forecast covariance construction and numerical floors
remain explicit; near-static does not imply exactly static future coefficients.
N-U's conditional covariance scale differs from the other families. No common
numerical prior variance is claimed to have the same unconditional meaning in
all families.

## Audit-driven refinements

1. **Univariate quantile future covariance:** the previous reader anchored each
   future innovation to the terminal historical covariance. The user selected
   recursive discount propagation for the new model. Both rules are named
   explicitly; the unified new-model path requires `historical_discount`.
   Old/new comparisons therefore include this forecast-variance correction as
   well as the direct term.
2. **Multivariate final-segment sampling:** the existing R sampler placed a
   draw-by-state matrix into a state-by-draw array without transposing it. The
   new direct path corrects the orientation; the disabled compatibility path is
   preserved. Independent identifiable matrix and Gaussian moment checks
   verify this correction. Corrected derived captures retain the original
   random variates and fitting evidence; the sampler-only source change is
   documented rather than presenting these as fresh fits.
3. **Source-only compatibility:** the previous legacy-default test compared an
   entire driver AST to a pre-extension revision. It now checks the unchanged
   default input/data-loading expressions precisely. Independent numerical
   checks establish disabled state/native parity; the test no longer claims
   that intentional new model construction is absent.
4. **Alternative univariate diagnostic:** the existing `theory_aligned` route
   has a different regression-only specification. It rejects a request for
   this extension explicitly. The actual AL/exAL U-T1 legacy bridges are the
   supported routes; no additional model was silently introduced.
5. **Component displays:** named component summaries provide base, direct,
   transfer, combined covariate, gauge and source contributions with joint
   covariance intervals. Optional older positional transfer/debug displays
   decline the new order explicitly. These intervals describe state locations,
   not posterior predictive observations; component interval endpoints are
   never added to construct total intervals.

## Evidence and reproducibility

The [validation register](direct_regression_execution/validation_summary.json)
records **1,653 passing assertions across 20 R test files**, six Python checks,
five exact input-expression comparisons and frozen source identities for 135
code files. There were no failures, errors, warnings or skipped tests in that
R check run. The independent frozen native rerun passed 100 numerical
comparisons; the earlier combined 128-comparison run additionally checked
bitwise archived-source parity. Larger
immutable receipts, captures, compiler products and logs are outside git:

- Main evidence: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/direct_regression_extension_20261207_r01/`.
- Univariate actual-driver evidence: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/direct_univ_extension_20261207_r02/`.

| Check | Evidence and interpretation |
|---|---|
| Independent state algebra | Hand-built dimensions/loadings, unequal direct/transfer dimensions, covariance projections, Gaussian batch-precision mean/covariance/lag references and impulse timing |
| Disabled native parity | 128 multivariate numerical comparisons include bitwise agreement with revision `d691d64` when the direct dimension is zero |
| Actual U fitting/saving | Six bounded synthetic cases: median AL/exAL with both scale methods, plus structured exAL at .05/.95; 48 history rows, 12 future days, 64 draws, four-iteration caps |
| Actual M fitting/saving | Six bounded synthetic cases: all four median M variants plus exAL M-T1 at .05 and AL M-T0 at .95; 24 history rows, 12/8-day horizons, 64 draws, four-iteration caps |
| Observation moments | Complete historical and future means/second moments, daily direct inputs, day-8/day-9 source changes and covariance cross terms; U residual-variance reconstruction error at most 3.22e-15 |
| Prediction/output | Complete saved loadings, sample layout, named component intervals, compact export/readback, scoring and explicit old/new identity separation |
| Gaussian bounded fits | Closed-form U and capped small M keep/drop cases; exact conditional-scaling and observation projection witnesses |
| Existing regression checks | Gaussian recursions, history retention, issued inputs, controls, forecast adapters, compact output/plots and selected-support projections |
| Theory compilation | Both standalone theory documents compiled successfully; typesetting is not an inference-accuracy test |

All capped quantile runs are diagnostic checks. Four sweeps do not establish
convergence, posterior accuracy, calibrated predictive coverage or improved
forecast performance. The existing structured-factor real-data guard remains.

The source-expression diagnostic register was also rerun against its pinned
pre-extension baseline. All 17 statuses are unchanged: 12 pass, three historical
variance-dispatch witnesses fail, one is not applicable, and one control
register remains unsupported. These findings are retained, not recast as
extension regression-test passes. The comparison is recorded in
`source_contract_comparison.json` in the main evidence directory. This extension
does not certify every older scale-update branch or unsupported control.

From the repository root, with the existing R dependencies installed and one
BLAS/OpenMP thread, use fresh directories outside the source tree:

```bash
Rscript scripts/check_direct_regression_extension.R NEW_CHECK_DIRECTORY
Rscript tests/R/test_direct_multivar_native.R
Rscript tests/R/test_direct_multivar_sampling.R
Rscript scripts/run_direct_univar_extension_checks.R NEW_U_DIRECTORY
Rscript tests/R/run_direct_multivar_driver_checks.R NEW_M_DIRECTORY
Rscript tests/R/run_direct_multivar_tail_checks.R NEW_M_DIRECTORY
```

The tail command consumes the median command's verified fixture directory and
creates two fresh case directories there. The last three commands launch only
the declared small synthetic cases. They
do not accept arbitrary real-data fitting inputs or authorize a production
campaign. The check runner writes a compact receipt and fails on changed code
during qualification. Published source/data references and original fits are
not removed by any of these commands.

The unified configuration now accepts `models.direct_regression` with
`enabled`, `feature_names`, `prior_variance`, `discount`, and (when U quantile
models are enabled) `univariate_quantile_forecast_rule: historical_discount`.
There are no selected numerical defaults when enabled. Direct driver controls
are `DIRECT_REGRESSION_ENABLED`, `DIRECT_REGRESSION_FEATURES`,
`DIRECT_REGRESSION_PRIOR_VARIANCE`, `DIRECT_REGRESSION_DISCOUNT`, and
`DIRECT_REGRESSION_U_FORECAST_RULE`. Conflicting ambient and configured controls
are rejected. A zero prior mean alone is not the old-model limit; the disabled
branch removes the added state block.

## Remaining stages

| Stage | Status and next decision |
|---|---|
| Mathematical extension and implementation | Completed within the explicit opt-in scope |
| Bounded synthetic qualification | Completed; receipts distinguish tested routes, caps, compatibility branches and remaining older diagnostics |
| Historical weather availability/compatibility | Separate source qualification remains necessary before the new real-data study |
| Parameter/candidate selection | Lambda, feature sets, numerical priors, direct/transfer discounts, c/epsilon, selection rules and budgets remain to be agreed |
| Full-history timing pilots | Not launched; require an agreed eligible input recipe, settings and explicit named-run approval |
| Chronological calibration/assessment | Not launched; the earlier split remains the plan, with compact output retention and frozen assessment choices |
| Reference/article replacement | Not performed; all nine models will need new fits under the accepted final specification, with approval before replacing current references |

The final specimen run count remains 45 constituent fits per origin for three
Gaussian variants and six seven-probability quantile variants. Larger states
increase work per fit; previous speedups do not supply an ETA for the enlarged
models. Measured approved pilots precede a campaign estimate.
