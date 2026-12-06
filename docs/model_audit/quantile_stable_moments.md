# Stable TN moments and the explicit AL scale-factor choice

This preparation adds definitions and a bounded independent-reference harness. It does not select production inputs or hyperparameters. The three model routes retain their existing scale-factor choice unless the opt-in engine selector is enabled and its integration gates pass. This document makes no posterior or forecast superiority claim.

## Positive truncated-normal factor

`R/model_audit/quantile_stable_moments.R` exposes `qsm_tn_moments(mu, variance)`. Here `variance` is the **untruncated normal variance**, and the returned factor is the normal distribution conditioned on the original variable being positive. The returned `mean`, `second`, and `variance` are respectively its first raw moment, second raw moment, and central variance. `entropy` is per observation, in nats against the original variable's measure; a route that stores total entropy must sum it. `log_normalizer` is `log(Phi(mu/sqrt(variance)))`. Scalar arguments broadcast; other lengths must agree.

Write `z=mu/sd`. For `z>-5`, the helper uses the log-CDF Mills ratio `r=phi(z)/Phi(z)` and

\[
 E[X]/sd=z+r,\quad E[X^2]/sd^2=1+z(z+r),\quad
 \operatorname{Var}(X)/sd^2=1-r(z+r).
\]

For `z<=-5`, set `a=-z` and let `x=X/sd>0`. Its density is proportional to `exp(-a*x-x^2/2)`. With

\[
 J_j(a)=\int_0^\infty x^j e^{-ax-x^2/2}\,dx,
 \qquad \frac{J_j}{J_{j-1}}=
 \frac{j}{a+J_{j+1}/J_j},
\]

integration by parts gives the positive continued fraction

\[
 m=\frac{J_1}{J_0}=\frac{1}{a+\frac{2}{a+\frac{3}{a+\cdots}}},\qquad
 s=\frac{J_2}{J_0}=m\frac{J_2}{J_1}.
\]

The implementation computes both positive quantities directly. Consecutive truncations bracket their limits; refinement stops on the relative first/second bracket width. The reported bracket measures truncation error and does not certify floating-point rounding. The central variance `s-m^2` is well conditioned in this tail: asymptotically `s` is twice `m^2`, rather than nearly equal to it. This avoids the cancellations in `z+r` and `1+z*(z+r)`.

Normalization gives `J_0=1/(a+m)` and integration by parts gives `a*m+s=1`. Hence the entropy can be evaluated as

\[
 H(X)=\log(sd)+1-\log(a+m)-s/2.
\]

This expression removes cancellation of terms of order `a^2`. No moment floors or silent clipping are introduced. A factor outside the finite representable numerical domain fails explicitly. The intended bounded reference grid includes `z=-40`, as well as `-1000`, the branch boundary, zero and positive tails, at three variances; it is not a claim of uniform accuracy over all representable doubles.

The independent TN reference integrates positive normalized kernels. For negative `z`, substitute `t=a*x` and integrate `t^j*exp(-t-t^2/(2a^2))`; for nonnegative `z`, integrate the centered normal kernel on `[-z,infinity)`, split at zero. It obtains entropy from the normalized log density. Coarse/fine quadrature refinement is recorded separately from helper error. Thus the reference does not reuse the continued fraction or the Mills moment formulas.

## Proper inverse-gamma AL scale factor

`qsm_ig_factor(shape, scale, prior_shape=NULL, prior_scale=NULL)` represents the **proper** inverse-gamma density

\[
 q(\sigma)=\frac{\beta^\alpha}{\Gamma(\alpha)}
 \sigma^{-\alpha-1}\exp(-\beta/\sigma),\qquad\sigma>0.
\]

For the current **original-v** AL augmentation, gamma is fixed at zero and

\[
 \alpha=a_0+\tfrac32N,\qquad
 \beta=b_0+\sum E[v]+
 \frac{\sum E[(y-\eta)^2]E[v^{-1}]-2A\sum E[y-\eta]+A^2\sum E[v]}{2B},
\]

where `A=(1-2*p0)/(p0*(1-p0))`, `B=2/(p0*(1-p0))`, and each augmented observation contributes to `N`. In M routes, this includes **every member and lead row** represented by the coordinate, alongside the applicable historical/source observations. State uncertainty enters `E[(y-eta)^2]` through its variance. The factor engine owns aggregation and the legacy moment-field mapping; this helper accepts the final positive `alpha,beta`.

The power `3N/2` follows from the normal likelihood's `sigma^(-N/2)` and the original exponential augmentation density's `sigma^(-N)`. The marginal AL likelihood would give a different conditional problem with power `N`; changing augmentation or variational factorization cannot be hidden in a moment helper.

The factor returns

\[
 E\sigma=\frac\beta{\alpha-1},\quad E\sigma^{-1}=\frac\alpha\beta,
 \quad E\sigma^2=\frac{\beta^2}{(\alpha-1)(\alpha-2)},\quad
 E\log\sigma=\log\beta-\psi(\alpha),
\]

with explicit existence flags. A nonexistent positive moment is `Inf`, not a finite floor. Its entropy is

\[
 H=\alpha+\log\beta+\log\Gamma(\alpha)-(\alpha+1)\psi(\alpha).
\]

For large shape, the helper evaluates the combined Stirling/digamma series to avoid cancellation; the independent reference integrates a centered log-Gamma density and includes the transformation Jacobian once. When prior arguments are supplied, `E_log_prior_sigma` includes the normalized prior constant `a0*log(b0)-lgamma(a0)`. For AL, there is no continuous gamma-prior density contribution or gamma differential entropy: gamma is a fixed point with its own measure. The half-normal latent factor is absent from this AL branch.

The legacy AL update `beta/alpha` is a point-factor choice. It equals the reciprocal of `E[1/sigma]` under the proper IG law and the mode in log-sigma coordinates; it is **not** `E[sigma]`, nor the mode `beta/(alpha+1)` in native sigma coordinates. The opt-in proper IG factor is therefore an explicit algorithmic change, not a correction achieved by renaming a variance argument. In particular, this work does not silently rename or reinterpret `V.sig`, which remains a separate unresolved native-kernel contract in the legacy audit.

`qsm_ig_draw(factor,n)` draws `1/Gamma(shape,rate=scale)`. The caller owns the RNG stream. Proper factor draws must replace the old lognormal surrogate deliberately and retain factor identity through save/reload; no Gaussian seed covariance is invented by this helper.

## Bounded acceptance and integration gates

Run only through the central numerical supervisor:

```sh
/usr/bin/Rscript scripts/run_quantile_stable_moments_audit.R \
  --repo-root /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/quantile_audit_20261206 \
  --output-dir NEW_EXTERNAL_OUTPUT_DIRECTORY
```

Dependencies are base R and the already installed `jsonlite`. The harness writes `stable_moments_evidence.jsonl` and `stable_moments_summary.json`; exit 0 requires no failed or unresolved reference rows. It checks 36 TN configurations, 14 IG configurations (including shape 19502, corresponding to `a0=2,N=13000` in the original-v coordinate), the draw distribution, broadcasting/domain behavior and the distinct AL point/proper means. Accuracy gates are per quantity with independently recorded quadrature refinement. The draw check uses a fixed seed, the proper IG CDF and a stated DKW allowance; it does not test scientific calibration.

Before an opt-in native route is qualified, check each actual consumer's variance units and factor fields, TN raw second and entropy use, all-member counts, normalized scale prior, gamma point measure, complete moment/objective identity, draw/save/reload identity, iteration commit/hold/blend policy and compatible stopping objective. Passing the bounded helpers alone does not qualify a fit or forecast. Production choices remain pending discussion.

The central runner executed this bounded harness at `quantile_preparation_20261206_r01/stable_moments_r01`: **54 PASS, 0 FAIL, 0 INCONCLUSIVE**, in 2.23 seconds. The evidence is the external runtime's `stable_moments_summary.json` and `stable_moments_evidence.jsonl`, including TN `z=-40` at all three variances and IG shape 19502 at both scales. This receipt concerns the helper/reference comparison only; the route integration and scientific validation gates above remain separate.
