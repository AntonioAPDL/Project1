The optional direct-plus-transfer state extension is now implemented; see its
[plan](direct_regression_transfer_extension_plan.md) and
[execution report](direct_regression_transfer_execution.md). Both theory
references include the new state, priors, projections and observation moments.
The existing univariate theory-aligned diagnostic has a different specification;
it rejects this extension explicitly. Actual U-T1 fitting uses the qualified
legacy bridge. Historical implementation descriptions below retain their dated
scope.

# Mathematical sources and implementations

The [direct regression extension plan](direct_regression_transfer_extension_plan.md)
now has a separately recorded implementation. The dated table below describes
the preceding specification; use the execution report for the enlarged states,
time-varying loadings and additional bounded qualification.

The subsequent [quantile audit](quantile_execution_report.md) supplies the
[route-complete AL/exAL specification](quantile_theory.tex), actual native
kernel/caller checks and scoped integrated evidence. The entries below preserve
the earlier source inventory and should be read with that later evidence.

Audit date: 2026-12-05. This map distinguishes mathematical coverage, source
inspection, small numerical verification and full-fit evidence. A passing local
identity test does not certify an entire model or the article's historical run.

## Nine variants and actual routes

Code paths below are relative to this repository. Mathematical source paths
beginning with `../` identify sibling repositories under
`/data/muscat_data/jaguir26/`, relative to the original project checkout rather
than this isolated worktree.

| Variant | Mathematical source | Active implementation and dispatch | Coverage and qualification |
|---|---|---|---|
| N-U-T1 | `gaussian_theory.tex`, common-scale sections | `R/unified/families/ndlm_univar/02_model_spec.R`: `ndlm_univar_filter_step_r`, `ndlm_univar_filter_forward`, `ndlm_univar_backward_smoother`, `ndlm_univar_forecast_h`; `03_filter_forecast_fit.R`: `ndlm_univar_run_closed_form` | Dedicated derivation supplied here. Normal–inverse-gamma sequential analysis; not multivariate VB. |
| N-M-T0 | `gaussian_theory.tex`, multivariate sections; `../NDLM---Ensemble/docs/derivations/main.tex` | `R/unified/families/ndlm_main/07_state_registry.R`, `08_vb_cavi_exact.R`: `ndlm_exact_fit`; `05_fitloop.R` dispatch | Fixed-covariance CAVI derivation exists. Adaptive discount covariance recalculation requires a distinct interpretation. |
| N-M-T1 | Same, augmented forecast transfer specification | Same active files with transfer retained | Gauge forecast must include transfer loading and its covariance. |
| AL-U-T1 | `../DQLM-and-BQR---Theory/main.tex`, dynamic AL; gamma-zero specialization of univariate exAL | `OptimalModelSLexAL.r` via `scripts/run_OptimalModelSLexAL.R`; unified family uses `legacy_bridge` for the recorded article route | Legacy gamma-zero branch is tested locally. Its scale optimization is not by itself an exact closed-form posterior for scale. |
| exAL-U-T1 | `../univ-exDQLM---Ensemble/main.tex` | Same legacy univariate script | Shared model/augmentation theory; production gamma transform uses complementary log-log coordinates and contracted support, unlike the theory-aligned logistic implementation. |
| AL-M-T0 | Dynamic AL specialization plus `../exDQLM---Ensemble/main.tex`, Model C | `DISC_Optimal_Synth_Ranges_W.r`; `scripts/run_DISC_Optimal_Synth_Ranges_W.R` with `DISC_W_FORECAST_TRANSFER_MODE=drop` | Gamma-zero latent specialization; active moment and entropy functions tested by source extraction. |
| exAL-M-T0 | `../exDQLM---Ensemble/main.tex`, Models A/B/C and CAVI/LD | Same drop script | Logistic gamma transform. Active source objective ingredients are checked; historical and forecast member kernels verified locally; full fitting not certified by these tests. |
| AL-M-T1 | AL specialization plus Model C-T | `DISC_Optimal_Synth_Ranges_W_transfer_forecast.r`; same runner with `keep` | Retained forecast transfer; active latent functions tested. |
| exAL-M-T1 | `../exDQLM---Ensemble/main.tex`, Model C-T, trans-dimensional smoother, CAVI/LD | Same keep script | Broadest multivariate derivation. Full Hessian optimization, member forecast objective and complete fit remain separate evidence requirements. |

The source documents are sibling repositories under
`/data/muscat_data/jaguir26/`. They are not assumed to be installed dependencies of
this checkout. The publication manuscript is intentionally not modified.

## Gaussian equation-to-function correspondence

| Mathematical component | Function or file | Required convention |
|---|---|---|
| Common-scale prior, `n0`, `S0`, initial normalized covariance | NU `00_constants.R`, `02_model_spec.R` | `v ~ IG(n0/2,n0*S0/2)`; normalized covariance multiplies v |
| NU scalar update and variance sufficient statistic | `ndlm_univar_filter_step_r` | Observation variance v; `Q_star=1+F'R_star F`; n increments by one |
| NU conditional smoothing | `ndlm_univar_backward_smoother` | Terminal n and S, not changing historical marginal S values |
| NU marginal prediction | `ndlm_univar_forecast_h`, `ndlm_univar_run_closed_form` | Student-t scale is not its variance; shared variance mixing |
| Historical source/model matrices | NM `07_state_registry.R` | Explicit source rank, transfer and discrepancy coordinates |
| Source-member observation collection | `ndlm_exact_build_unified_sequence` | Every declared independent member adds one likelihood contribution |
| Fixed-sequence Gaussian factor | `ndlm_exact_state_sequence_smoother` | Expected observation/innovation precision, lag covariance orientation |
| Observation IG factors | `ndlm_exact_sigma_update` | State uncertainty enters expected residual square; shape counts likelihood terms |
| Expected IG precision | `ndlm_exact_sigma_precision` | a/b, distinct from inverse covariance mean |
| IW pseudo-transition covariance | `ndlm_exact_iw_pseudo_cov` | S/nu, inverse expected precision |
| Lead IW scatter | `ndlm_exact_forecast_scatter` | One transition per lead plus both adjacent-time cross terms |
| Historical discount sequence | `ndlm_exact_hist_forward_pass` | Conditional fixed-sequence theory versus adaptive refitting |
| Objective record | `ndlm_exact_objective_proxy` | Proxy must not be identified with a proven complete ELBO |
| Output projection and predicted gauge | `R/environmetrics/02_helpers_core.R`, `R/environmetrics/40_figures.R` | Complete gauge loading; coherent variance and latent draws |

## AL/exAL equation-to-function correspondence

For probability p0, the common support map is
`g(gamma)=2*Phi(-abs(gamma))*exp(gamma^2/2)`, with negative and positive roots of
`g(L)=1-p0` and `g(U)=p0`. Set `p=1(gamma<0)+(p0-1(gamma<0))/g(gamma)`,
`A=(1-2p)/(p(1-p))`, `B=2/(p(1-p))`, `C=(1(gamma>0)-p)^(-1)`.

| Derivation or identity | Active function(s) | Verification boundary |
|---|---|---|
| Support and AL limit | All three legacy scripts: `log.g`, `L.fn`, `U.fn`, `p.fn`, `A.fn`, `B.fn`, `C.fn` | Actual function expressions extracted and evaluated; p0 grid and gamma-zero coefficients checked |
| Positive TN latent factor | `update_sts` | First/second moments and entropy checked against numerical integration, and AL factor removed |
| GIG latent v factor | `update_uts`, `Kprime`, `Kprime_over_K_half`, `gig_entrop` | E[v], E[1/v], E[log v] compared with independent log-coordinate integration |
| Scale/skewness transformed expected joint | Nested `dq_transf` in `update_gamma_sigma` | Historical source branch checked against independent expected augmented likelihood and numerical Jacobian |
| Univariate gamma transform | Nested `gamma_from_theta`, `theta_from_gamma` | `gamma=LL+(UU-LL)*exp(-exp(x))`; log absolute Jacobian `log(UU-LL)+x-exp(x)` |
| Multivariate gamma transform | `dq_transf`; `R/disc_w/10_gamsig_laplace.R` | `gamma=L+(U-L)*plogis(x)`; log Jacobian `log(U-L)+log(pi)+log(1-pi)` |
| Scale transform | All routes, `sigma=exp(u)` | Log Jacobian u; sigma is exAL scale, not Gaussian variance |
| Conditional state factor | `R/unified/families/exdqlm_univar/02_model_spec.R`: `univar_theory_kalman_smoother` | Modular route checked against an independently assembled joint Gaussian precision; does not substitute for legacy-state-route testing |
| Laplace/Delta moments | `update_gamma_sigma`, `disc_w_build_laplace_covariance`, `disc_w_exact_sigma_moments` | Actual univariate frozen-coordinate mode, Hessian and moment accuracy tested; complete dynamic posterior accuracy needs further evidence |
| Predictive synthesis | `post_exdqlm_synthesize_from_sample_cube` in `R/environmetrics/02_helpers_core.R`, installed exdqlm synthesis API | Crossed anchors, output orientation, finite output and deterministic seed behavior checked |

Univariate omission of `log(UU-LL)` from its transformed objective is a constant
for its fixed support and therefore does not change mode/Hessian. Different valid
bijections are not defects when Jacobians and downstream inverse maps agree.
Contracting support to LL/UU is a substantive model/approximation convention and
must be distinguished from the canonical L/U support.

## Source inspection must not be confused with full verification

The legacy univariate, drop and keep implementations are not identical numerical
algorithms. The modular `theory_aligned` univariate family is another implementation;
it is not interchangeable with the article's legacy route simply because equations
look similar. Tests never source monolithic fitting scripts: they parse requested
function assignments and evaluate those alone in isolated environments.

The new tests establish selected independent identities and regressions. The
legacy TN entropy, GIG half-order moments, univariate transformed entropy sign
and univariate entropy-field bookkeeping have targeted corrections; see
`quantile_audit.md` for the evidence and limitations. They do
not establish global VB convergence, exact posterior equivalence, arbitrary member-array likelihood correctness, arbitrary-tail stability, cross-lead trajectory
validity, or forecasting superiority. Those statuses must remain explicit in the
experiment report and refit decision.
