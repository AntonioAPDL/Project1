# Gaussian core: independent references and confirmed corrections

Date: 2026-12-05. Work took place only in the isolated model-audit worktree.
The article and its reported numerical results were not edited. These tests
establish the particular identities below, not the global adequacy of all model
assumptions or the size of changes to previously reported scores.

## Independent mathematical reference

`R/model_audit/gaussian_reference.R` assembles a small fixed-covariance Gaussian
joint posterior directly from its block precision and information vector. It
does not call production smoothing, covariance stabilization or VB updates.
Its innovation reference uses a selection matrix applied to the full joint
posterior, independently of the production lag-covariance expansion.

The tests compare the active R and C++ time-varying smoothers with this reference
for state means, marginal covariances and adjacent-time covariances, including a
rectangular transition from a two-dimensional to a one-dimensional state.
Expected observation residual sums and forecast innovation scatter agree with
the full joint-posterior calculation. IG means/precisions and IW expected
precisions are checked analytically. In particular, IW `S/nu` is the inverse
expected precision; it is not the mean covariance `S/(nu-d-1)`.

The dense reference is for small diagnostic problems. It must not be used on
the complete historical dataset.

## Confirmed corrections

### C1. Forecast-member observation loadings

In `08_vb_cavi_exact.R`, both forecast sources used
`matrix(rep(h, each=M), nrow=M, byrow=TRUE)`. This repeats individual coordinates
rather than repeating the complete loading vector for each member. It has been
changed to `rep(h, times=M)`.

Before correction, the T1 fixture's first GloFAS lead, evaluated at distinct
squared-coordinate state values, should give 838 for both members but gave
2919 and 138. The NWS rows should each give 1776 but gave 2914, 0 and 2063.
The regression covers both sources, both T0/T1 modes and the source-availability
boundary. This changes a fitted likelihood, not merely a plotting convention.
The impact on historical publication scores remains unquantified.

### C2. Cholesky orientation in Gaussian state draws

The shared `ndlm_theory_safe_chol` returned R's upper factor U, satisfying
`t(U) %*% U = C`, but all its sampling callers use `L %*% Z`. The helper now
returns the lower factor `t(U)`, including its stabilized fallback branches.

For `C = [[4,1.2],[1.2,1]]`, the old sampler's covariance was
`U %*% t(U) = [[4.36,0.48],[0.48,0.64]]`, rather than C. Exact root reconstruction
and deterministic retrospective and forecast-segment draw tests now verify
the requested covariance without Monte Carlo tolerance.

### C3. Inverse-gamma mean

The mean helper used `rate / max(shape-1,1.01)`. This modifies a defined IG
moment. It now uses `rate/(shape-1)`, reports infinite mean for valid
`0 < shape <= 1`, and marks invalid parameters as missing. The corresponding
damped rate reconstruction uses the same exact identity.

Examples: `(shape,rate)=(1.5,3)` has mean 6, whereas the old helper returned
approximately 2.9703; `(2,4)` has mean 4, versus approximately 3.9604. For the
large posterior shapes common in long histories this particular correction
does not imply a large practical difference.

### C4. Returned state under returned variance factors

Each fitting sweep updates the variance factors after updating the state
factor. Previously, returned means and covariances therefore reflected the
previous variance factors, especially visibly at an iteration limit.

The fit now refreshes the state once under the factors actually returned,
including recomputation of the working historical discount covariances. It
does not perform an additional variance update, change the convergence rule,
or relabel an incomplete fit as converged. One further undamped variance-update
residual is retained in `state_factor_consistency`.

The one-iteration T0/T1 tests independently reconstruct the sequence using the
returned sigma shape/rate and forecast `S/nu`, then compare all exported means
and forecast covariance blocks. Both fits remain explicitly unconverged.

### C5. Historical diagnostic conditioning labels

The fields named one-step prediction and filtering previously duplicated
smoothed means and variances. They now project the actual prediction and filter
states from the final smoother. Independent complete gauge projections verify
each prediction/filter/smoother mean and observation variance separately.

### C6. Output provenance and diagnostic objective

The raw multivariate fit now records `internal_scale="log1p_cms"`,
`forecast_covariance_type="gaussian_covariance"` and the complete per-lead gauge
loading. These explicitly describe the current Gaussian input route and state
projection; legacy field names alone must not determine a transformation.

The existing `seq_elbo` compatibility field is retained, with the explicit
alias `seq_objective_proxy` and `objective_type="partial_objective_proxy"`.
Progress logs also identify that type. The sigma-prior part now uses configured
prior parameters rather than hard-coded values.

This proxy is not a complete ELBO: state entropy and transition/prior terms are
absent and the IW contribution is not a complete normalized objective.
Historical discount covariances also change between iterations. No fixed-model
ELBO monotonicity, global CAVI optimum or complete posterior accuracy has been
established by these tests.

### C7. Index preservation and unnecessary work

The first unused G/Q placeholders are now assigned with `[t] <- list(NULL)`
rather than deleting list elements with `[[t]] <- NULL`. Later assignments
restored ordinary multi-step lengths in the previous implementation; this is a
robustness correction rather than evidence of a systematic historical shift.

A nested quadratic traversal of all sequence metadata was removed. It returned
zero and its result was immediately overwritten by the actual state-norm sum.
Removing it does not alter the computed state norm or fitting mathematics.

## Retained quantities

- `variational_factors$observation_variance`: source-specific shape and rate.
- `variational_factors$forecast_covariance`: per-lead `nu0`, `S0`, `nu`, `S`.
- `state_factor_consistency`: final-state refresh flag, maximum relative
  sigma-mean and forecast-covariance update residuals, final-state SSE and an
  explicit interpretation.
- Existing compact state registry, forecast covariance diagnostics and
  prediction/filter/smoother diagnostics.

No claim that a single final refresh reaches a joint fixed point is intended.

## Verification

All commands used single-threaded numerical libraries:

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 Rscript -e 'x <- testthat::test_file("tests/testthat/test_model_audit_gaussian_core.R", reporter="summary", stop_on_failure=TRUE); print(colSums(as.data.frame(x)[,c("failed","error","warning","skipped","passed")]))'
```

Final core result: **8 test blocks, 149 assertions, zero failures, errors,
warnings or skips**, including actual C++ compilation and execution.

Adjacent regression files also passed:

| File | Assertions |
|---|---:|
| `test_ndlm_fitloop_contract.R` | 41 |
| `test_ndlm_ragged_horizon_builder.R` | 44 |
| `test_ndlm_kalman_backend.R` | 33 |

The ragged-horizon member fixture was updated to initialize complete current
constants before applying its overrides; its previous partial constants lacked
the required seasonal period and harmonics. This was a test-fixture issue.
The focused verification total is **267 assertions**. The last three files were
run with the same numerical algorithm changes; the final core run additionally
verified subsequently added raw-fit scale/projection metadata.

For a fresh aggregate rerun:

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 Rscript -e 'files <- c("test_model_audit_gaussian_core.R", "test_ndlm_fitloop_contract.R", "test_ndlm_ragged_horizon_builder.R", "test_ndlm_kalman_backend.R"); totals <- c(failed=0,error=0,warning=0,skipped=0,passed=0); for(f in files) { x <- testthat::test_file(file.path("tests/testthat",f), reporter="summary", stop_on_failure=TRUE); totals <- totals+colSums(as.data.frame(x)[,names(totals)]); }; print(totals)'
```

`git diff --check` passed. Broader simulation, bounded real-data diagnosis and
publication-refit impact belong to the root audit's separate recorded stages.
