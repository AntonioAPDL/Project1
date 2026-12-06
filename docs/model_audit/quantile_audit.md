# AL/exAL mathematical and implementation audit

Date: 2026-12-05. Scope: the six AL/exAL variants, tested through the three actual
legacy scripts plus shared conditional-state and synthesis helpers. No full fit
was run and no article result or manuscript file was changed.

## Confirmed corrections

### Positive-truncated-normal latent entropy

`OptimalModelSLexAL.r::update_sts` and
`DISC_Optimal_Synth_Ranges_W.r::update_sts` previously used
`0.5*log2(2*pi*exp(1)*variance)-1`. This mixed base-two entropy with natural-log
objectives and was not the entropy of the general positive-truncated normal.
For untruncated mean mu, variance s2, z=mu/sqrt(s2), and Mills ratio
r=phi(z)/Phi(z), the corrected entropy in nats is

`0.5*log(2*pi*exp(1)*s2) + log(Phi(z)) - 0.5*z*r`.

The update retains its existing first and second moments. Independent numerical
integration of the normalized truncated density verifies those moments and entropy
on positive and negative mean fixtures for all three scripts. The gamma-zero AL
branch continues to remove the unused latent factor, with zero entropy contribution.
The keep implementation already uses the canonical entropy on these fixtures.

This correction changes a reported variational objective term. It does not by
itself establish how many iterations or predictions of a particular historical
fit would change; that requires rerunning the relevant procedure.

### Half-order GIG moments

The latent variable factor is GIG(lambda=1/2, chi, psi) with density proportional
to `v^(lambda-1)*exp(-0.5*(chi/v+psi*v))`. Its exact moments are

- `E[v] = sqrt(chi/psi) + 1/psi`.
- `E[1/v] = sqrt(psi/chi)`.

The multivariate drop branch previously caught any failure of an optional
`HyperbolicDist::besselRatio` call by substituting ratio=1. On this environment,
where that package is absent, this produced incorrect expectations. For the first
fixed fixture, the old E[v] was approximately 0.805 instead of 1.361, and old
E[1/v] was approximately 0.385 instead of 1.242. It could therefore alter actual
latent and state updates, not only the displayed objective.

The drop and univariate scripts now use the exact half-order identities, as the
keep script already did. This removes the optional-package dependence for these
two expectations and avoids subtractive cancellation in the inverse moment.
Generic non-half-order GIG functions were not changed. Independent log-coordinate
quadrature verifies E[v], E[1/v] and E[log(v)] on moderate fixed fixtures.

### Transformed-block entropy and objective bookkeeping

The univariate scale/skewness routine also subtracted the expected log absolute
Jacobian from Gaussian-coordinate entropy. Under an invertible transformation,
`H(sigma,gamma)=H(theta)+E[log|Jacobian|]`; the sign is now corrected to plus,
consistent with both multivariate branches. A regression compares the actual
returned entropy with the independent transformed-normal identity using the
same second-order expectation convention. The benchmark also records the exact
Gaussian expectation of that Jacobian separately from its Delta approximation.

The univariate recorded objective previously requested `E.tot.entrop` and
`E.sig.gam.entrop`, while the updated factors actually return `tot.entrop` and
`entrop`. Its active sum now uses those actual fields. An extracted-expression
regression verifies that all three entropy arrays contribute. These local
corrections do not certify the entire legacy objective as a complete ELBO.

### Forecast covariate boundary padding

The transfer-preserving multivariate script pads a short future-covariate segment
by carrying its last row forward. Its row-wise matrix construction previously
repeated individual entries (`each=pad_n`), which scrambles the covariates when
more than one row is padded and more than one covariate is present. It now repeats
the complete last row (`times=pad_n`). A regression extracts the actual matrix
expression from the script and checks two padded rows with three distinct
covariates; it does not source the fitting script.

This correction concerns the truncated-future-covariate boundary only. The audit
experiments with complete forecast covariate paths do not exercise it, and no
claim is made that it affected an article run or the complete-path diagnostic fits.

## Transformation conventions are deliberately distinguished

The univariate legacy algorithm uses
`gamma=LL+(UU-LL)*exp(-exp(x))` and sigma=exp(u). Its log absolute Jacobian is
`u+log(UU-LL)+x-exp(x)`. The implementation omits the constant `log(UU-LL)`
in optimization, which does not change the mode or Hessian at fixed support.
LL/UU contract the feasible L/U support; this is a substantive approximation
convention that must remain visible in the mathematical map.

The multivariate drop/keep algorithms use
`gamma=L+(U-L)*plogis(x)` and log Jacobian
`u+log(U-L)+log(plogis(x))+log(1-plogis(x))`.
The different bijections are not themselves errors. Tests compare their actual
historical-source transformed targets with an independently expanded expected
augmented likelihood and numerical Jacobian. Additional tests verify every
forecast-member contribution and likelihood count on a two-lead/two-member
fixture for both multivariate branches.

The actual nested functions are extracted, not reimplemented for the tests.
The gamma prior is set to a constant on the fixed support in these fixtures to
isolate the likelihood and Jacobian. This does not test the truncated-t prior
normalizing constant or optimizer behavior.

## Theory sources and what the tests establish

Canonical sources inspected:

- `/data/muscat_data/jaguir26/univ-exDQLM---Ensemble/main.tex`: Model A,
  augmentation, CAVI, Laplace–Delta and ELBO. Its stated scope has known evolution
  covariances; the production legacy procedure is not automatically covered in
  every numerical detail.
- `/data/muscat_data/jaguir26/exDQLM---Ensemble/main.tex`: Models A/B/C/C-T,
  source/member indexing, latent moments, trans-dimensional Gaussian smoothing,
  Laplace–Delta and complete ELBO.
- `/data/muscat_data/jaguir26/DQLM-and-BQR---Theory/main.tex`: AL regression and
  dynamic AL CAVI, the gamma-zero special case and ELBO.
- `/data/muscat_data/jaguir26/NDLM---Ensemble/docs/derivations/`: Gaussian
  conditional-state and covariance-factor reference; dedicated NU theory is now
  in `gaussian_theory.tex`.

`tests/testthat/test_model_audit_quantile.R` has eleven blocks and **172 passing
expectations**, with no skips, failures or errors in the recorded targeted run:

1. Actual support maps, feasibility endpoints and gamma-zero AL coefficients in
   all three scripts.
2. Actual TN first/second moments, canonical entropy and AL removal against
   quadrature.
3. Actual half-order GIG first, inverse and log moments against integration.
4. Actual transformed historical-source target and Jacobians for all three routes.
5. The modular conditionally Gaussian state smoother against an independently
   assembled joint precision posterior, including adjacent-time covariances.
6. The active synthesis wrapper on intentionally crossed anchors: isotonic
   reference anchors, output orientation, finiteness and seed reproducibility.
7. Active exact lognormal sigma moments against Gaussian integration.
8. Actual multivariate forecast-source target and every member contribution.
9. Actual non-conjugate univariate scale/skewness coordinate update against an
   independently integrated frozen target; mode and curvature checked separately
   from approximation error.
10. Actual legacy objective entropy bookkeeping with all three returned fields.
11. Actual forecast-covariate padding expression with multiple rows and covariates.

Run from the repository root:

```sh
Rscript -e 'testthat::test_file("tests/testthat/test_model_audit_quantile.R", reporter="summary", stop_on_failure=TRUE)'
```

The tests parse monolithic scripts and evaluate only requested function
assignments in isolated environments. They never execute their enclosing script
bodies, input loading, C++ compilation, top-level source calls or fit loops.
The sole small helper/reference file is `R/model_audit/quantile_reference.R`.
All fixtures are synthetic. The synthesis test calls the installed `exdqlm`
export through the actual production wrapper; package identity must be included
in the audit's execution manifest. `truncnorm` and `expint` supply production
functions needed by the legacy latent routines; tests explicitly skip applicable
blocks if those dependencies are unavailable.

## Bounded non-conjugate approximation benchmark

A further benchmark calls the actual extracted `update_gamma_sigma` in the
univariate legacy script with 20 synthetic observations and fixed coherent
moments for the other variational factors. This is one frozen 2D coordinate
posterior, not a complete VB fit. Its probability is p0=0.25, gamma prior is a
truncated t with location 0.7, scale 0.15, df=8, and sigma prior is IG(12,3.3).
The deterministic fixture and every other moment are in
`model_audit_quantile_ld_benchmark`.

The production transformed mode is approximately (-1.45886988, 0.08740028).
Independent BFGS optimization agrees to less than 1e-6 per coordinate, and
independent numerical curvature agrees with the returned Laplace covariance.
For quadrature, an independently expanded sufficient-statistic likelihood is
used rather than evaluating the production formula at each integration point;
selected target values agree to numerical precision.

| Moment | Independent target quadrature | Returned Laplace–Delta | Relative error |
|---|---:|---:|---:|
| E[sigma] | 0.23776464 | 0.2351364 | -1.1054% |
| E[1/sigma] | 4.30267219 | 4.3498879 | +1.0974% |
| E[gamma] | 0.71859720 | 0.7169573 | -0.2282% |

Product-trapezoid grids of 81 by 81 and 161 by 161 points, combined with expansion
from 9 to 10 marginal Laplace standard deviations, change the recorded moments
by less than 3e-8. This establishes numerical stability for this fixture; it does
not bound arbitrary remote posterior modes. The transformed-Gaussian entropy is -2.56256990 nats using the exact Gaussian
Jacobian expectation; the returned Delta value is -2.56255116 nats. This small
difference concerns the Delta approximation, not the posterior-target entropy.
The mode/curvature check tests local
implementation agreement. The moment discrepancies measure approximation error,
and are not required to vanish or satisfy a claimed universal accuracy threshold.
The evidence does not transfer automatically to the multivariate guarded LD
algorithm, the joint dynamic posterior, parameter-interval coverage or predictions.

## Remaining limits and refit implications

The selected equations and corrected functions pass independent checks. This is
not a completed posterior-equivalence assessment of all six complete algorithms.
In particular, the targeted suite does not independently establish:

- Accuracy of the optimized joint scale/skewness Laplace approximation, including
  Hessian regularization, damping, branch splitting and local multimodality.
- Full legacy Gaussian-state update equivalence across the entire trans-dimensional
  fitting procedure; the independent state test covers the modular helper.
- Tail accuracy of every old GIG entropy/Bessel expression or every clipped
  near-boundary approximation.
- Complete ELBO equality or monotonicity under adaptive evolution covariances and
  guarded/damped updates.
- MCMC posterior agreement, repeated-simulation coverage, complete-quantile-grid
  behavior, or forecasting superiority on real observations.

Parameter intervals and predictive intervals remain different targets. Small
simulation or quadrature agreement cannot guarantee their universal calibration.
The discovered corrections justify new targeted fit comparisons before deciding
which expensive production fits must be replaced. Existing reported publication
numbers remain untouched in this audit.
