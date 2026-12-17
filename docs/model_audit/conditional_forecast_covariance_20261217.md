# Conditional inverse-Wishart forecast coordinate

This implements the covariance part of the [current plan](current_calibration_planning.md).
It is an explicit, bounded synthetic candidate; existing reference fits and the
default legacy calculation remain unchanged. The candidate applies to **AL and
exAL multivariate models, with or without forecast transfer**. Their observation
factors differ, but this Gaussian state/covariance coordinate is shared. The
univariate routes do not have this covariance factor.

## Statistical definition

Condition on an origin anchor A (the appropriate active-state projection of
`c W_T`) and on the current other variational coordinates. With state dimension
d, use the manuscript's inverse-Wishart convention:

    W_h ~ IW(nu0, S0),  nu0 = d + 1 + epsilon,  S0 = epsilon A.

For one transition residual r_h = theta_h - G_h theta_(h-1), its coordinate is

    q(W_h) = IW(nu0 + 1, S0 + E_q[r_h r_h']).

Consequently, writing kappa = epsilon+1 and M = E_q[W_h],

    M = (epsilon A + E_q[r_h r_h']) / (epsilon+1),
    nu = d+1+kappa,  S = kappa M,
    E_q[W_h^-1] = nu S^-1,
    Q_h = (E_q[W_h^-1])^-1 = S/nu.

The **Gaussian state coordinate uses Q_h**, not M. Its state prediction adds
`G C_filtered G' + Q_h`. The same q(W_h) supplies the expected precision and
expected log determinant in the forecast transition objective. Before the
first covariance update, an arbitrary proper initial IW factor has concentration
epsilon; after one update, the concentration is epsilon+1. There is no repeated
increment of degrees of freedom across coordinate sweeps: each lead has one
transition, not another observation for every algorithm iteration.

For IW(nu,S),

    E[log|W|] = log|S| - d log(2) - sum_i digamma((nu+1-i)/2).

The implementation also calculates `E_q[log p(W)] + H(q(W))`, the negative
KL divergence to the conditional prior, for the updated factor. It records
that contribution and its phase separately. It does not relabel the existing
whole-model diagnostic as a complete ELBO.

## Exact state-innovation moments

Let C_h^s denote a smoothed marginal covariance and B_(h-1) the RTS gain formed
from the **filtered** previous covariance and the actual Q_h used in filtering.
Then L = Cov(theta_(h-1),theta_h | all conditioning data) = B_(h-1) C_h^s.
The innovation scatter is

    S_h = C_h^s + G_h C_(h-1)^s G_h' - G_h L - L' G_h'
          + (m_h^s-G_h m_(h-1)^s)(m_h^s-G_h m_(h-1)^s)'.

At a dimension reduction, replace G_h by the rectangular transition including
its explicit projection. M-T0 removes transfer at forecast entry and removes a
product's discrepancy when its horizon ends. M-T1 retains the transfer tail
while removing only the departing discrepancy. Direct coefficients remain in
the common leading block. Recomputing a gain from the previous **smoothed**
marginal is the old local closure and is not this formula.

The candidate uses the native filtered/smoothed moments and the same state
innovation covariance to reconstruct these lag moments. Dense joint-precision
tests independently check the result, including the day-eight/day-nine boundary.
Positive definiteness is checked explicitly; the candidate does not silently
change priors or add covariance jitter to pass its algebraic checks.

## Scope of the claim and historical adaptation

These are coherent **conditional forecast coordinates** given the anchor and
historical discount covariance path. The existing historical discount mechanism
adapts its covariance path and origin anchor across iterations. That mechanism
is not thereby a variational factor from a single fixed joint prior. Additional
observation approximations and guarded updates likewise retain their own scope.
The result is not a new proof of a full-model ELBO, global optimality or posterior
accuracy. Making that stronger claim would require a different derivation.

Gaussian M models already use inverse expected precision and exact lag moments
in `R/unified/families/ndlm_main/08_vb_cavi_exact.R`; their prior convention is
separately configurable and is not silently changed here. Equal numerical
epsilon across families need not imply equal prior information.

## Wiring and safety boundary

* `QUANTILE_FORECAST_COVARIANCE_METHOD=legacy_plugin` remains the default.
* The explicit `iw_coordinate` candidate is connected to both multivariate
  R drivers and both native state kernels. It currently requires a fresh,
  bounded offline structured/exact synthetic fit of at most 512 historical rows.
  An existing real-data diagnostic manifest cannot activate it.
* Candidate state/covariance damping must be one. A held state coordinate cannot
  be used to claim a fresh covariance coordinate. Other policies need their own
  coherent moment/precision treatment before support is extended.
* Covariance concentration is restored with the covariance matrices on an
  existing state-guard rollback. Native arguments, returned-coordinate metadata
  and retained captures identify the effective method and factor phase.
* New candidate results do not inherit numerical passes from changed legacy
  multivariate fits. Unchanged Gaussian, univariate, density and factor evidence
  remains reusable within its original scope.

No source, hyperparameter grid, calibration protocol or full-data replacement
is selected by this change. The article is unchanged.

## Focused reproduction

From the repository root, with one numerical-library thread:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 Rscript --vanilla -e \
  'testthat::test_file("tests/testthat/test_quantile_forecast_covariance.R", stop_on_failure=TRUE)'
Rscript --vanilla scripts/check_quantile_covariance_candidate.R "$PWD" drop NEW_NATIVE_DROP
Rscript --vanilla scripts/check_quantile_covariance_candidate.R "$PWD" keep NEW_NATIVE_KEEP
Rscript --vanilla scripts/check_quantile_covariance_driver.R "$PWD" drop NEW_DRIVER_DROP
Rscript --vanilla scripts/check_quantile_covariance_driver.R "$PWD" keep NEW_DRIVER_KEEP
```

Output directories must be new. The actual driver checks reuse the retained
48-row shared fixture release; they do not download observations or read
assessment outcomes. Native compilation and short integration runs can use
two independent workers with finite time/RAM bounds. Actual results and source
identities are recorded in the associated execution closeout.
