# Direct regression and transfer effects: implementation plan

Date: 7 December 2026, America/Los_Angeles.

**Status: approved structure implemented as an explicit opt-in capability.**
The user confirmed common direct effects alongside transfer, configurable
near-static beta dynamics, and recursive discount-based univariate quantile
forecast innovations. The [execution report](direct_regression_transfer_execution.md)
records actual coverage, bounded checks, departures justified by the audit,
reproduction commands and remaining calibration/availability gates. No real-data
fit or article/reference replacement has been made. Numerical calibration
settings remain unselected.

This request supersedes the previous recommendation to keep the statistical
specification unchanged while resolving sources. The source-compatibility work
still applies; it can proceed alongside mathematical specification and small
synthetic implementation checks. Parameter selection follows both.

## 1 Proposed common specification

For a gauge, use the observation location

\[
\eta_{t0}=f_t^\top\theta_t+z_t^\top\beta_t+\zeta_t.
\]

For hydrologic product j, use

\[
\eta_{tj}=\eta_{t0}+f_t^\top\delta_t^j.
\]

Here theta contains the existing level/seasonal states, beta contains r direct
regression coefficients, and delta contains the existing source discrepancies.
The location is the Gaussian mean or the probability-specific AL/exAL location;
do not substitute the AL/exAL augmented conditional mean for this definition.
Preserve the current transfer convention:

\[
\begin{aligned}
\zeta_t&=\lambda\zeta_{t-1}+x_t^\top\psi_{t-1}+w_{\zeta,t},\\
\psi_t&=\psi_{t-1}+w_{\psi,t},\\
\beta_t&=\beta_{t-1}+w_{\beta,t}.
\end{aligned}
\]

The m transfer coefficients psi and the r direct coefficients beta are
different states with separate priors and evolution controls. Start with the
same small qualified precipitation/soil feature set in both mechanisms;
support explicitly named subsets for later declared candidates. Do not add a
new intercept to the covariate matrix beside the existing level. Do not expand
lags, interactions and coefficient flexibility simultaneously for the first
qualification.

The recommended direct term is **shared by the common component** in the gauge
and every source channel. Source-specific direct regression coefficients would
be another model extension and are not included. They must not appear
accidentally by copying an enlarged common state into every discrepancy block.

For a canonical new-model ordering

\[
\alpha_t=(\theta_t^\top,\beta_t^\top,\zeta_t,
\psi_t^\top,\delta_t^{1\top},\ldots,\delta_t^{J\top})^\top,
\]

the gauge loading and transition are

\[
h_{t0}^\top=(f_t^\top,z_t^\top,1,0_m^\top,0_{Jp}^\top),
\qquad
G_t=\operatorname{blockdiag}\left(
G_t^\theta,I_r,
\begin{pmatrix}\lambda&x_t^\top\\0&I_m\end{pmatrix},
I_J\otimes G_t^\theta\right).
\]

Source j adds its existing f loading in its discrepancy coordinates. Known
covariates make h time dependent while the state remains conditionally linear.
No additional latent augmentation variable is required for the direct term.
The [Gaussian](gaussian_theory.tex) and [quantile](quantile_theory.tex) derivations
are the local starting references; [Laine (2019)](https://arxiv.org/abs/1903.11309)
provides background on dynamic regression within linear state-space models.

### Dimensions and forecast variants

Let p denote the base level/seasonal dimension, not its enlargement by beta.
Then

\[
d_H=(J+1)p+r+1+m,\qquad
d_{T1,h}=(J_h+1)p+r+1+m,\qquad
d_{T0,h}=(J_h+1)p+r.
\]

J_h is the number of active discharge products at lead h. The recommended
revised **M-T0 retains direct regression throughout forecasting**, while
removing only the transfer coordinates (zeta, psi). Historical transfer remains
in both M variants. T0 therefore no longer means absence of future weather
effects; it means absence of the future transfer contribution. Record this
scientific interpretation explicitly in the specification and output labels.

For p=7, r=m=2, two sources through day 8 and GloFAS alone afterward:

| Route | History | Leads 1–8 | Leads 9–28 |
|---|---:|---:|---:|
| U-T1 | 12 | 12 | 12 |
| M-T1 | 26 | 26 | 19 |
| M-T0 | 26 | 23 | 16 |

All nine likelihood/structure combinations receive the direct term. Existing
variant names can remain, but a new specification version and identity must
distinguish their fits from the old models. Source discrepancies remain p
dimensional; do not redefine p as p+r or put beta in the transfer tail dropped
by T0.

## 2 Interpretation, identification and priors

The existing transfer already uses current x_t. With static coefficients and
identical direct/transfer features, a unit pulse has impact beta+psi and later
impact lambda^h psi. The proposed extension does not automatically separate a
pure immediate effect from a purely delayed effect. Changing the transfer to
x_(t-1) would impose a delay and is a separate scientific choice, not part of
this initial extension.

At lambda=0 the likelihood identifies beta+psi in that static limiting case.
Under constant inputs, the steady response is beta+psi/(1-lambda), which can
also be confounded with the level. Persistent soil, seasonal predictors and
flexible coefficient paths can weaken separation even with lambda near 0.97.
Proper priors can regularize but cannot establish information absent from the
data. Examine total covariate effects, impulse responses and beta/psi posterior
dependence before interpreting individual coefficients. Do not describe these
contributions as identified causal mechanisms.

Accepted structural choices, with numerical values still to be selected before calibration:

- Zero-centered proper direct-coefficient priors on a declared historical
  feature scale; no automatically copied diffuse 1e10 variance.
- A separate direct-coefficient evolution control, distinct from `df_covs`,
  which currently governs transfer coefficients. Begin with a simple
  near-static proposal, subject to the existing requested/effective control
  checks. Exact numerical discounts remain a later decision.
- Preserve N-U's common-variance normal–inverse-gamma scaling: its added prior
  covariance and evolution are conditional on the same variance. Gaussian M
  and quantile priors have their own existing meanings and cannot be copied
  into N-U without changing its conjugate model.
- Keep beta and psi in the joint Gaussian state factor rather than introducing
  independent variational coefficient factors. Initially independent priors
  do not imply independent posterior coefficients.
- Consider comparable prior scales for the long-run transfer gain
  kappa=psi/(1-lambda). If this parameterization is selected, qualify the full
  state/covariance transformation; do not change prior variances alone while
  calling the state parameterization equivalent. The existing plan already
  leaves this mapping unqualified.

Exact-static beta with zero process variance needs a distinct covariance
construction. Appending beta to an unrestricted full-rank inverse-Wishart
innovation covariance, or applying a numerical floor, does not keep it static.
Do not claim exact static behavior before qualifying that construction.

Forecast uncertainty uses the complete time-specific loading:

\[
\operatorname{Var}(\eta_{t0}\mid\mathcal D)=h_{t0}^\top C_t h_{t0}.
\]

This includes theta–beta, zeta–beta and theta–zeta cross terms. Expected squared
residuals in Gaussian/VB and augmented AL/exAL updates must also use the full
loading and appropriate latent offsets. Component intervals cannot simply be
added. Direct coefficient states remain probability specific across the seven
quantile fits; this plan does not introduce cross-probability pooling.

## 3 Actual implementation impact

| Area and current files | Required change |
|---|---|
| Gaussian U: `R/unified/families/ndlm_univar/{00_constants,03_filter_forecast_fit}.R` | Replace assumptions such as transfer starting at coordinate 8 with named blocks; extend F_hist/F_future, transitions, initial covariance and discount structure. Preserve common-variance conjugacy. Its existing generic filter already accepts a time-specific F row. |
| Gaussian M: `R/unified/families/ndlm_main/{00_constants,07_state_registry,08_vb_cavi_exact}.R` | Make historical and forecast observation loadings time/lead specific; update both historical observation builders, state-path updates, covariance anchors, residual moments and exports. Current historical loading vectors are constant. |
| AL/exAL U: `OptimalModelSLexAL.r`, `kalman.cpp`, and `R/unified/families/exdqlm_univar/` | Extend the actual legacy route and the explicitly supported theory route through their own adapters; update historical/forecast arrays, latent residual expectations, initialization and sampling. Passing one route does not qualify the other. |
| AL/exAL M: `DISC_Optimal_Synth_Ranges_W.r`, `DISC_Optimal_Synth_Ranges_W_transfer_forecast.r` | Build common direct effects once; extend history, initialization, forecast segments, latent updates, objectives and prediction consistently. A direct regressor makes forecast loading lead dependent within each segment. |
| Quantile native code: `DISC_kalman_synth.cpp`, `DISC_kalman_synth_transfer_forecast.cpp` | Generalize the active `DISC_update_theta_synth_cpp_W` entry points and their callers beyond equal-sized p blocks plus one transfer tail. Pass per-lead loadings and explicit projections through forward/backward steps, covariance calculations and member updates. Preserve the corrected keep-route rectangular projections; older unsuffixed exports are not these drivers' fitting entry points. |
| Shared controls and inputs: `R/calibration/{input_contract,gaussian_inputs,quantile_inputs,prior_controls}.R` | Declare direct and transfer feature names/order separately; validate dimensions, finite future values and effective direct controls. Do not duplicate scaling or alter source availability rules. |
| Forecast readers and exports: `R/calibration/{driver_adapters,compact_outputs,compact_plots}.R`, `R/environmetrics/02_helpers_core.R`, family save modules | Retain per-lead complete gauge loadings, direct/transfer metadata and joint endpoint summaries; prevent old positional fallback from omitting beta. Version the extended specification and compact semantics without rewriting old records. |
| Theory, orchestration and performance evidence; `R/model_audit/quantile_native_v3.R` and `quantile_source_contracts.R` | Extend Gaussian/quantile derivations and the equation-to-code map; update exact-source audit captures together with their native entry points; rebuild compiled/checkpoint identities, run manifests, qualification records and cost measurements. Earlier speedups and fixtures qualify their original specification only. |

The implementation uses one semantic block specification in
`R/unified/covariate_state_spec.R`, with dimensions, names and index maps for
theta, beta, zeta, psi and each discrepancy. Adapters may permute this
ordering for a native route, but must export that permutation and use it
consistently for means, covariances and lag covariances. Refactor only the
dimension/loading/projection code required for this extension; avoid a rewrite
of the likelihood or scale/skewness methods at the same time.

Use explicit mappings for history-to-forecast and the day-8/day-9 transition.
Carry beta and all retained cross-covariances through both transitions.
Forecast innovation prior degrees of freedom, scales and mean/expected-precision
interpretations must follow the enlarged dimensions. Gaussian and AL/exAL
c/epsilon constructions are distinct; do not silently equate them. Keeping the
same numerical c/epsilon does not waive these checks.

## 4 Staged execution and completion criteria

The implementation completes the structural work in Stages 1, 3 and 4 and the
bounded construction/prediction/output checks in Stage 5. Stage 2 retains the
separate source-availability qualification. Candidate-grid closure and Stages
6–8 require those inputs, numerical choices and the applicable run approvals;
passing synthetic checks does not waive them.

| Stage | Work | Required result |
|---|---|---|
| 1. Specify the extension | Finalize common beta, current transfer timing, T0 behavior, small feature allocation, named state order and prior/dynamics alternatives. Extend both theory documents. | One reviewed mathematical specification for all nine variants; unresolved scientific choices are explicit. |
| 2. Resolve weather compatibility, in parallel | Follow the source-recovery comparison, maintaining T as issue day, 23:59 UTC cutoff, 1993 start and issued future GEFS paths. | Eligible physical feature definitions and recent-history treatment; no hidden source splice or skipped day. This need not delay synthetic structural work. |
| 3. Implement the common state contract and Gaussian routes | Add opt-in new specification; preserve the old disabled branch; generalize Gaussian builders, time-varying loadings and projections. | Independent small Gaussian calculations pass before extending expensive quantile routes. |
| 4. Extend all six quantile routes | Update actual R/native interfaces, state calculations, residual moments, sampling and exports using the same semantic contract. Retain the selected scale/skewness method. | Route-specific component checks and bounded synthetic fits pass; structured-factor guards remain enforced. |
| 5. Qualify end-to-end outputs and freeze candidates | Complete the checks below, compact saving/readback and component summaries. Freeze source/feature definitions, numerical method, allowed beta/psi prior and discount candidates, selection rules and the finite run list. | All nine routes produce correct complete forecasts and reproducible compact records. Candidate grids are fixed here; selected settings are fixed at Stage 7. No parameter ranking precedes the structural/source gates. |
| 6. Measure explicitly approved full-history pilots | Use the enlarged Gaussian M-T1 and an exAL M-T1 constituent with an agreed specification; add a tail pilot if needed. | Measured time, peak memory, numerical outcome and output size; approval covers named pilots rather than the whole campaign. |
| 7. Calibrate and confirm | Use the existing chronological calibration design and bounded Gaussian screening, followed by quantile confirmation. Keep any old-model comparison small and prespecified. | One frozen eligible specification per variant, with retained failures and no assessment-driven choices. |
| 8. Assess, review and replace only when approved | Fit the common frozen variants on the chosen later assessment grid. Review results, interpretation and article implications before replacement. | Paired assessment with dependence-aware uncertainty; separately approved integration of new reference results. |

The source plan and state extension are separate dependencies. Weather
availability remains necessary for real-data fitting, but all builder,
indexing, algebra and synthetic distribution checks can use small constructed
inputs first. No new full-data run is needed to start that qualification.

## 5 Focused verification before costly fitting

1. **Independent construction:** compare hand-built small F/G sequences with
   emitted matrices, using unequal direct/transfer dimensions, named feature
   permutations and source permutations. Check gauge/source common effects
   and absence of unintended source-specific beta states.
2. **Legacy structural limit:** disabling direct regression removes its state
   block and reproduces the original route with unchanged controls. A beta
   prior mean of zero is not the old model: its uncertainty remains. Even zero
   loadings do not establish old-model equivalence if a larger inverse-Wishart
   prior couples the appended block. Use the genuine r=0/disabled branch.
3. **Independent direct-only reference:** on a small static Gaussian example,
   compare with a closed-form joint regression posterior. For dynamic
   fixed-covariance cases compare means, covariances and lag covariances with
   an independently assembled joint precision calculation. Distinguish an
   intentionally transfer-free diagnostic from M-T0, whose historical transfer
   is still present.
4. **Timing and identification witnesses:** verify a unit input gives the
   specified beta+psi impact and lambda-powered tail; explicitly demonstrate
   rank deficiency at lambda=0 under constant coefficients. Check persistent
   soil and seasonal inputs for weak separation rather than declaring a
   numerical failure merely because the data cannot identify both effects.
5. **Time-varying observation checks:** vary direct future inputs across
   consecutive leads while holding other components fixed. Verify the changed
   loading in filtering, VB residual updates, objectives, sampling and export.
   A shape-only check would miss use of a constant segment matrix.
6. **Forecast boundaries and covariance:** verify T0 retains beta and drops only
   zeta/psi; check the history boundary and day 8/9 with unequal source member
   counts, missing observations and nonzero cross-covariances. Compare full
   predictive variance with an independent matrix calculation.
7. **AL/exAL calculations:** check the Gaussian augmented state factor and
   expected residuals with fixed latent moments, the AL gamma-zero limit,
   and central/tail exAL scale/skewness inputs. No new parameter-update formula
   is assumed correct simply because its original version passed.
8. **Bounded integrated fits:** use one small synthetic case across all nine
   routes. Qualify middle-probability quantile cases first, then both tails;
   exercise all seven probabilities through cheap construction/export
   fixtures. Keep time/iteration caps explicit; a capped diagnostic is not
   labelled converged or promoted as an eligible fit.
9. **Optional real-data subset:** only after synthetic gates, use a declared
   subset beginning in 2010 and ending at an eligible calibration origin.
   Respect current availability decisions and keep assessment performance out
   of selection. The earlier 2022-12-25 reference is retained only as a possible
   separately scoped code-check endpoint, not a default tuning origin. These
   checks do not replace later common 1993-start fits.
10. **Compact output:** verify saved/read-back total forecasts and scores,
    component metadata and source/specification identities. Retain endpoint
    joint covariance or paired component draws needed for total uncertainty;
    keep historical arrays optional. Component predictive plots must use the
    full loading and joint draws, with no new claim of restart capability.

Validate existing unmodified defaults once; broaden testing only for new
failures or changed code. Source/native/library identities, effective
settings, seeds, dimensions, elapsed time and unsuccessful outcomes belong in
each qualification receipt. Do not start the production queues from tests.

## 6 Cost, run identities and subsequent article work

The core set remains nine variants. With seven probabilities in each of six
quantile variants, one finalist specification still means 45 solver fits per
origin, not a doubling simply because direct states were added. The base
21-calibration plus 23-assessment scenario remains 1,980 fits, excluding
screening, optional old-model controls, baselines and retries. A new full
old-versus-extended campaign would add cost and needs its own explicit scope.

State enlargement increases work per fit. For p=7, J=2 and two features in each
mechanism, multivariate historical dimension grows from 24 to 26. Dense
covariance storage scales roughly with dimension squared and some matrix
operations with its cube; these are planning relationships, not measured
runtime forecasts. Re-estimate cost and concurrency from enlarged-model
pilots, preserving compact outputs and resource reserves.

New fits must carry a distinct specification version, direct/transfer feature
lists, block names, route, source identities, effective priors/discounts and
method. Existing reference fits remain associated with their original model;
they are not converted by padding their saved arrays or relabelling them.

After implementation is qualified and new results are reviewed, revise the
article's model description, dimension formula, T0 interpretation, algorithms,
figures and contribution statements together. Until then this versioned plan
and audit documentation carry the proposed extension, while the current
article continues to describe its existing results.
