# State-prior and covariance objective: independent derivation review

This is a read-only follow-up to the numerical continuation plan. It changes no
inference expressions, fitted results, convergence thresholds or article text.
The existing fixed-covariance Gaussian state references remain useful. They do
not establish a full-model evidence lower bound for an adaptive covariance path.

## Three distinct quantities

For transition residual r_t = theta_t - G_t theta_(t-1), the Gaussian expected
log transition includes

    -1/2 E[log|W_t|] - 1/2 tr(E[W_t^-1] S_t),
    S_t = E[r_t r_t'].

If W is fixed, these terms use log|W| and W^-1. If q(W) is inverse Wishart with
degrees of freedom nu and scale Psi, they instead use nu Psi^-1 and the
inverse-Wishart expected log determinant. The degrees-of-freedom and scale convention is the one in the
[official Stan inverse-Wishart density](https://mc-stan.org/docs/functions-reference/covariance_matrix_distributions.html#inverse-wishart-distribution).
The moment and conjugacy calculations here are derived under that convention.
Substituting the mean matrix Wbar
into a Gaussian filter uses Wbar^-1; it does not generally use E[W^-1].

The forecast state kernels in `DISC_kalman_synth.cpp` and
`DISC_kalman_synth_transfer_forecast.cpp` propagate `R = P + W_list_ens_mat`.
Their objective helpers `iw_expected_precision_from_mean` and
`iw_expected_logdet_from_mean` set nu = d+1+epsilon and Psi = epsilon Wbar.
Thus the precision in these objective terms is (nu/epsilon) Wbar^-1, whereas
the plug-in state solve uses Wbar^-1. The two calculations should not be called
coordinates of one certified fixed-model ELBO without a further derivation.
Positive epsilon makes these moments defined; it does not make the two equal.

## Covariance mean update and conditioning convention

The R forecast loop shrinks its innovation-scatter estimate as

    Wnew = [epsilon c W_T + S] / (epsilon+1).

Under the usual inverse-Wishart conjugate interpretation, a prior with
nu0=d+1+epsilon and Psi0=epsilon c W_T gives a posterior nu=nu0+1 after one
transition, and this posterior has that mean. An objective reconstructed from
the updated mean must use the matching posterior concentration epsilon+1.
The current helper reconstructs a distribution using epsilon itself. An
alternative convention can be specified, but the prior, posterior and mean
update must all agree. The shrinkage formula alone does not supply that choice.

There is a second issue to keep separate. Exact Gaussian innovation scatter is

    S_t = C_t + G C_(t-1) G' - C_(t,t-1) G'
          - G C_(t-1,t) + (m_t-G m_(t-1))(m_t-G m_(t-1))'.

The R covariance loop currently constructs a local closure from smoothed
marginal covariances and `P(P+W)^-1 C_t`, using P=G C_(t-1) G'. Its expression
with `-2` cross terms is symmetrized by `disc_w_force_spd`. Symmetrization accounts
for transposition of that local cross term, but does not recover the exact lag
covariance from the Gaussian smoothing distribution. The C++ objective now uses
both explicit smoothing cross terms; a state solve and its covariance update
therefore need separate scatter checks.

The independent dense Gaussian example below provides a counterexample to
identifying this local closure with exact smoothing scatter. It is an algebraic
diagnostic, not a hydrological fit or a numerical-impact estimate for the study.

## Decision for the current stage

Keep the legacy objective explicitly labelled a diagnostic. Keep numerical
stopping based on changes in every consumed state/factor block and a copied
extra sweep. A pass establishes local stability of the implemented map; it does
not resolve these derivation questions or posterior approximation accuracy.

Before a full joint-variational claim or replacement fitting, choose and derive
one coherent formulation: a conditional Gaussian calculation with a declared
plug-in covariance rule, or a proper covariance variational factor with matching
expected precision, expected log determinant, prior/entropy terms, conditioning
degrees of freedom and exact residual cross moments. Reconcile historical
discount reconstruction and forecast segment projections in that same derivation.
Then check a small dense joint reference and, separately, simulation coverage.
Changing updates to make the present objective monotone would skip this decision.

## Reproduction

```sh
Rscript --vanilla scripts/review_quantile_covariance_objective.R "$PWD" \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariance_objective_review_20261217_r01
```

Use a fresh output directory when repeating. The JSON records the exact source
identities, dense-reference scatter matrices, their difference and the two
precision conventions. No fitted result or forecast verification is loaded.
