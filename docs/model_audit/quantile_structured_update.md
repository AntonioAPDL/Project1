# Audit-only structured scale–skewness adaptation

> Later preparation checkpoint, 6 December 2026: the component has now been
> integrated into all six native variants behind a synthetic-only opt-in. The
> [preparation report](quantile_preparation_report.md) records the completed
> lifecycle, sampling and serialization checks. This document preserves the
> original mathematical contract; production adoption still requires approval.

The proposed candidate computes the frozen variational block `q(gamma) q(sigma | gamma)` for this project's original scale-mixture augmentation. It changes neither the model priors nor the state/latent factorization. The three current monoliths remain Laplace–Delta (LD); the new `qsc_*` module is an isolated candidate until the component, consumer, factor-lifecycle, draw, and objective gates below pass. No substantive fit, article replacement, forecasting improvement, or full-posterior accuracy is established by this document. The standalone derivation is [quantile_structured_update.tex](quantile_structured_update.tex).

The existing LD factor also allows dependence between scale and skewness through
a bivariate transformed Gaussian. The proposed change retains the GIG
conditional and integrates a non-Gaussian skewness marginal with common coupled
moments; its advantage is not merely the introduction of dependence.

## Verified source identity

The attachment's named authority worktree was absent locally. The pinned blobs were read with `git show`, using `/data/jaguir26/local/src/Article-Q-DESN---Version-2` and `/data/jaguir26/local/src/exdqlm`; their working-tree contents and moving branches were not substituted.

| Source | Exact commit and relevant content |
| --- | --- |
| [Current Q–DESN structured derivation](https://github.com/AntonioAPDL/Article-Q-DESN---Version-2/blob/ce54c280153723f97a2ad46dce33cedefbd8a505/qdesn-supplement.tex#L417-L497) | `ce54c280153723f97a2ad46dce33cedefbd8a505`; expected kernel, conditional GIG, scale mass and mixed expectations. TeX blob `a2d4013e79b5b99c84b2768c39321a8b27144357`. |
| [Expanded derivation](https://github.com/AntonioAPDL/Article-Q-DESN---Version-2/blob/1b249255018715dd3bdc3c95389c80702d26c8c9/qdesn-supplement.tex#L657-L787) | `1b249255018715dd3bdc3c95389c80702d26c8c9`; log-scale moments, entropy and objective/Jacobian qualifications. TeX blob `e4771275129d7c141a9839daa6f0218e819e6a47`. |
| [Article implementation](https://github.com/AntonioAPDL/Article-Q-DESN---Version-2/blob/ce54c280153723f97a2ad46dce33cedefbd8a505/application/R/joint_exqdesn_exact_structured_inference.R#L874-L1185) | Same `ce54c280` commit; `app_joint_exqdesn_structured_terms_grid()` and `app_joint_exqdesn_structured_scale_shape_update()`, specifically `augmentation="v"`. Source blob `a1639a521d6d8a875e5ee9964ac6590103167ba7`. |
| [Shared package helper](https://github.com/AntonioAPDL/exdqlm/blob/e51045a4324901cced27ca2aaa22569afbc8e0e6/R/exal_sigmagam_structured.R) | `e51045a4324901cced27ca2aaa22569afbc8e0e6`; matching sufficient statistics, moment-field names, conditional entropy and approximate conditional-grid draws. Source blob `696977653a5ab02e04ae52190d66e53398ce9b56`. |
| [Method-selection note](https://github.com/AntonioAPDL/Article-Q-DESN---Version-2/blob/ce54c280153723f97a2ad46dce33cedefbd8a505/docs/implementation_notes/joint_exqdesn_phase167_169_mcmc_method_selection_20260807.md#L17-L44) | Selects `VB1_structured_v` specifically for subsequent exact-MCMC initialization in that study. It does not establish superiority for this project's forecasts. |
| [Documented engine correction](https://github.com/AntonioAPDL/Article-Q-DESN---Version-2/blob/ce54c280153723f97a2ad46dce33cedefbd8a505/docs/implementation_notes/pricefm_stage_r65_early_stop_r66_corrected_structured_exal_vb_20260829.md#L56-L103) | Records structured moments overwritten by Gaussian–Delta moments, incompatible entropy/damping, ignored continuation and stopping before a structured commit. This motivates explicit consumer/lifecycle gates; a package version label does not prove those gates. |

The dynamic-article section at
[commit `98cec593d11bf32715a690ae168086f16160e7f0`](https://github.com/AntonioAPDL/exdqlm---Article/blob/98cec593d11bf32715a690ae168086f16160e7f0/exdqlm-jss.tex#L1992-L2140)
was verified through the connected GitHub source, lines 1985–2150, after that
object was unavailable locally. Its file blob is
`61ee17ec46da2a314b3f723194cd66b0edba30fa`. It confirms the matching dynamic
augmentation, six coupled expectations, state/latent updates and joint entropy.
The pinned sources and attachment hashes are retained in the external
`structured_reference_sources/source_manifest.json`.

## Mapping to this project

Our source variable `uts` is the reference's original `v ~ Exp(rate=1/sigma)`. The alternative reference variable `u=B_gamma*v` is not our augmentation. The article code's signed `lambda` is our `k=C(gamma)*abs(gamma)`; its variable `k=A/B=0.5-p_gamma` has a different meaning. The package helper also uses `k` for the GIG order. These names must be mapped explicitly.

For one source, set `rbar=y-E[eta]`, `r2=y^2-2*y*E[eta]+E[eta^2]`, with `E[eta^2]=E[eta]^2+Var(eta)`. State/loading uncertainty includes the complete quadratic `h' C h`. Then

```
alpha = a0 + 3*N/2
beta(gamma) = b0 + sum(E[v])
  + [sum(r2*E[1/v]) - 2*A*sum(rbar) + A^2*sum(E[v])] / (2*B)
delta(gamma) = k^2 * sum(E[s^2]*E[1/v]) / (2*B)
h(gamma) = k * [sum(rbar*E[s]*E[1/v]) - A*sum(E[s])] / B
c(gamma) = log pi_gamma(gamma) - N*log(B)/2 + h(gamma)
nu = -alpha; chi(gamma) = 2*beta(gamma); psi(gamma) = 2*delta(gamma)
```

The conditional scale factor is `GIG(nu,chi,psi)` and the gamma density is proportional to `exp(c(gamma))*Z_sigma(gamma)`. The gamma-dependent scale mass `Z_sigma` must be retained. At `gamma=0`, `psi=0` and the conditional becomes `IG(alpha,beta)`. The augmented shape `a0+3*N/2` is distinct from the marginal AL conditional shape `a0+N`. A proper IG factor has `E[sigma]=beta/(alpha-1)` when it exists, while the current AL point update is approximately `beta/alpha` and its legacy seed draw law is different. This candidate must not use that point summary as an exact IG mean.

`N` is source-specific. Each historical row and each available member/lead contributes once. The member residual variance is replicated over member columns for the same source/lead, while its latent moments remain individual. Compressing members for the Gaussian state information update does not compress their scale-block count or latent sufficient statistics. Candidate nonunit observation weights power the augmented Gaussian-plus-`v`-prior contribution; native comparisons use weights one. Weighting only the Gaussian likelihood while leaving the latent prior unweighted would instead give log-scale count `sum(weights)/2+n` and an unweighted `sum(E[v])`, a different kernel.

The existing [qm3_frozen_stats() and collapsed reference](../../R/model_audit/quantile_math_v3.R) already supply this kernel, the analytic scale elimination, split native-gamma integration and three summaries (`E[sigma]`, `E[1/sigma]`, `E[gamma]`). That is most of the required mathematics. They do not provide the full consumer vector, joint entropy, a committed structured factor, or its posterior draw law, and their moderate-fixture results do not qualify large-history Bessel calculations.

## Complete output and factor contract

All following expectations must use one common normalized gamma-weight representation and the conditional GIG moments at the same nodes. Quadrature weights are positive; normalized weights may have numerical zeros for negligible mass. Products of separately averaged scale and shape functions are not substitutes.

| Legacy output | Structured quantity |
| --- | --- |
| `E.sigma`, `E.inv.sigma`, `E.gam` | `E[sigma]`, `E[1/sigma]`, `E[gamma]` |
| `E.invb.inv.sigma` | `E[1/(sigma*B)]` |
| `E.a.invb.inv.sigma` | `E[A/(sigma*B)]` |
| `E.a2.invb.inv.sigma` | `E[A^2/(sigma*B)]` |
| `E.c.invb.absgam` | `E[k/B]` |
| `E.c.a.invb.absgam` | `E[A*k/B]` |
| `E.c2.invb.absgam2.sigma` | `E[sigma*k^2/B]` |
| `E.log.sig`, `E.log.sig.b` | `E[log(sigma)]`, `E[log(sigma)+log(B)]` |
| `E.prior.sig.gam` | Expected normalized log scale prior plus expected normalized log gamma prior |
| `entrop` | Joint continuous entropy `H(gamma)+E_gamma[H(sigma|gamma)]` on the declared factor support |
| `Hess.LD`, `Sigma.LD`, `E.theta`, Gaussian seed arrays | Not a representation of this structured factor; the candidate adapter omits Gaussian covariance/seed claims. Descriptive transformed moments, if later added, must be labeled and must not select the Gaussian draw path. |
| `V.sigma`, `V.gam`, if needed by a consumer | Marginal variances from this factor, with IG moment-existence checks; they are not log-coordinate seed variances. No implicit resolution of the existing `V.sig`/`V.sigma` law question. |

The scale-prior expectation includes `a0*log(b0)-lgamma(a0)`. The normalized truncated-t prior retains its normalizing mass on the original `(L,U)`. For U, its actual bounded gamma family is contracted to `(LL,UU)`; same-family candidate comparisons integrate over that contraction while keeping the original prior normalization. Full-native-support candidate comparisons are separate, explicitly larger-family comparisons. Renormalizing a prior on the contraction must not happen as an initialization shortcut.

For `M_log=E[log(sigma)|gamma]`, the conditional entropy is `log Z_sigma-(nu-1)*M_log+0.5*(chi*M_-1+psi*M_1)`. Joint entropy can independently be checked as `log Z-E[c]-(nu-1)*E[log(sigma)]+0.5*E[chi/sigma+psi*sigma]`. Gamma quadrature on the native scale needs no Jacobian; transformed gamma quadrature includes its derivative once. A direct oracle in `log(sigma)` includes the scale Jacobian once. Native conditional-GIG entropy must not receive another scale Jacobian. The AL point-gamma model omits continuous gamma entropy and the unused half-normal factor.

The intended audit API is `qsc_make_stats()`, `qsc_member_stats()`, `qsc_combine_stats()`, `qsc_terms()`, `qsc_joint_log_kernel()`, `qsc_gig()`, `qsc_update()` and `qsc_as_legacy()`. Statistics are `N,sum_r2_inv,sum_r,sum_v,sum_sr_inv,sum_s,sum_s2_inv`; combine source history and its members before adding its fixed prior exactly once. `qsc_update()` carries moments, grid, branch masses, log normalizer, entropy and diagnostics. Its integration support and prior support are separate arguments. The kernel may omit the IG prior constant and other parameter-independent constants; returned normalized prior expectations restore the relevant constants. `qsc_as_legacy()` supplies compatible moments, not a Gaussian factor. No monolith selector is installed by this API.

## Required staged gates

1. **Kernel and statistics.** Across all seven project probabilities, both gamma branches and zero, compare candidate expected kernels against a direct expected normalized Gaussian/exponential/prior calculation. Use coherent finite-distribution latent/state fixtures so the reference does not call candidate sufficient-statistic algebra. Include nonzero state variance, unequal source parameters, unequal member counts/horizons, replicated lead variances, and prior addition exactly once. Verify the `3*N/2` power, `k^2/B` divisor, signed cross term and gamma-dependent scale mass. Kernel differences may be parameter-independent constants only when explicitly recorded. Same-support comparisons precede full-support extensions.
2. **Conditional integration and numerical precision.** Compare `Z_sigma`, first/inverse/second/log scale moments and entropy with separately normalized, concentration-scaled log-sigma integration. Check the exact IG boundary, valid near-zero limits from each gamma branch, moment existence, and large negative order. A second reference is `Z_sigma=Gamma(alpha)*beta^(-alpha)*E_IG(alpha,beta)[exp(-delta*sigma)]`. The recently fixed half-order E1 latent helper is not a generic scale-factor normalizer. Require explicit backend/fallback reporting, no silent failed-node deletion, and support/width/node/panel refinements for every consumed quantity. The initial component comparison tolerance is `1e-7` after scaling by `1+abs(reference)`; the independent reference refinement/error estimates must be below `1e-9` on those fixtures. Use absolute differences for near-zero entropy/log moments and retain inconclusive status if the reference cannot resolve the comparison. These are numerical gates, not rigorous uniform error bounds.
3. **Joint factor and coupled moments.** Compare normalization, both branch masses, all fields in the table, normalized prior expectations, and joint entropy against a separate two-dimensional native-gamma/log-sigma reference. Reconstruct the six-coefficient Gram matrix and `E[sigma]*E[1/sigma]` from common positive weights. Investigate violations against numerical error and scale; finite positive individual entries are insufficient. Do not accept a Gaussian-Hessian inverse as the structured posterior. Retain the current collapsed reference as a separate moderate-case cross-check rather than merely making candidate and reference call the same helper.
4. **Actual consumption and commit.** In an isolated adapter, inject asymmetric structured factors into the actual selected U/M state pseudodata and latent-update call sites. Independently rebuild expected precision/information, TN and GIG targets, including source row `j+1` and all members. Trace every returned log/prior/entropy field to its objective consumer. Capture candidate and committed factor IDs and verify all committed fields and the next iteration's `cur.gamsig.out` come from that same factor. Explicitly test an LD overwrite sentinel. A source update counter advances only when the declared structured update is committed; a finite process or unchanged means is not this gate.
5. **Lifecycle, holds and policy.** Priors and their supports are fixed inputs, independent of starting `sig0/gam0`. Initialization must create a valid declared factor or be labeled initialization-only, never fabricate a Gaussian covariance that selects a fallback law. A hold/skip retains the entire prior committed factor, including grid, support, entropy and draw metadata; a rollback restores that same complete object. Current state/latent holds and scale holds must retain their distinct meanings. A summary-only blend does not define a structured density. A convex density mixture needs mixture-aware entropy and conditional draws; a geometric/natural-parameter blend needs renormalization and complete moment recomputation. Until such a policy is implemented and tested it remains unsupported, rather than silently borrowing Gaussian mean damping. Required update-count/hold rules must prevent stopping before an actual structured commit.
6. **Sequences, saving and posterior draws.** `seq.gamma` and `seq.sigma` must record the committed factor's expectations, not a proposal mode or transformed Gaussian mean. Save source/probability, factorization/augmentation, fixed-prior identity, original prior support, integration support, sufficient-statistic identity, grid/conditional parameters/weights, branch masses, quadrature/backend diagnostics, iteration/update IDs, hold/rollback decisions and the actual draw-factor ID. Save/reload must preserve that representation. Approximate grid draws select gamma by the normalized representation and then conditional GIG sigma; AL uses the proper declared IG law. They must not pass through old Gaussian seed arrays, `E.theta/Hess.LD`, or a lognormal surrogate. Test conditional and coupled moments/CDFs against the factor with Monte Carlo uncertainty plus quantified quadrature/discretization error. Nodal gamma sampling is a discrete approximation to a continuous density; its discrete Shannon entropy is not the differential entropy used above. Any continuous interpolation/inverse-CDF draw implementation needs its own normalization and conditional check.
7. **Sampling-phase factor identity and objective/stopping.** The current keep sampling call sites update scale/skewness once per source from state and latent moment arrays, commit that refresh, then draw `n.samp` Gaussian pairs; those call sites do not condition each pair on a realized state sample. Thus loop-exit and post-refresh factors may differ. A structured adapter must explicitly choose and record the factor being sampled, verify that saved summaries match it, and audit the later state-draw generators' joint law. If claiming fixed mean-field factor draws, it must not silently recompute a scale factor for every realized theta/latent draw. Such conditional sampling would define another algorithm requiring its own target and validation. For a frozen coordinate use the same kernel constants to check `E[ell]+H=log Z`; for a full monitor restore all required constants and match the factor family. Compare LD and structured objectives with compatible support and measures, and evaluate each on its own actual factor. Track every consumed moment plus entropy/normalization refinement and returned-factor residuals. No full-ELBO monotonicity claim follows while the overall procedure retains plug-in W updates, state approximations, holds or damping.

Each gate needs machine-readable status, input/source identity, reference precision and a stated scope. Gate 1–3 successes authorize a component comparison, not a production replacement. Gates 4–7 require isolated actual-consumer/save/draw/objective evidence before even a candidate integrated route can be described as structured. Substantive fitting and changing the scientific method remain outside this extension.

## Numerical and interpretation risks

The article implementation and package helper share algebra but differ numerically. The pinned article uses branchwise probability-logit, mode-centered composite quadrature and an approximate dimensionless IG-limit criterion. Its finite transformed tail windows need checks in addition to node refinement. The pinned package helper uses a bounded-logit mode window/grid, an absolute `psi<=1e-12` IG switch, Bessel-value floors and filtering/renormalization of invalid nodes. At that pin, a finite coarse global initializer takes precedence over the supplied continuation start. These behaviors are not automatically transferred to `qsc_*`, nor are the two implementations numerical oracles for each other.

Large `N` makes `nu=-(a0+1.5*N)` a large-order Bessel problem. Exponential argument scaling alone does not prevent large-order overflow; first/inverse/log moments and entropy can fail differently. Large-order fixtures can be constructed from sufficient statistics without any long native fit. Small positive `psi` is still GIG; a limiting shortcut must report its numerical approximation and a scale-aware error check. Wide truncated-t priors need stable normalization; stable moderate-prior examples do not certify the native extreme-prior regime. Gamma endpoint concentration, branch mass imbalance and near-zero knots require independent quadrature/limit checks, not only median tests.

Accurate structured coefficients should satisfy common-moment coherence and can remove the LD moment-evaluation mechanism behind a Gram violation. That expectation is a mathematical property to test, not evidence that the whole approximation becomes exact or its forecasts improve. The state/latent mean-field restriction, plug-in evolution covariance, prior choice, support restriction and stopping still affect the result. Neither a small coordinate residual nor a more flexible scale–shape block establishes full-joint dynamic posterior accuracy or calibration.
