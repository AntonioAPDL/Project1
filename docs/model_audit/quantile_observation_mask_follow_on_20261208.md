# Quantile historical-observation masks: audit and proposed follow-on

Date: 2026-12-08. Status: **read-only source audit and implementation proposal**.
No model was fitted, no numerical test was run for this document, and no data
were downloaded. The line anchors below describe the inspected source; use the
named function as the primary locator if subsequent edits move an anchor.

## Finding and scope

The source-neutral input preparation can represent missing historical gauge or
product observations without losing daily dates. It does **not** establish that
the six AL/exAL consumers can fit those arrays. The current active native
filters, local latent updates, scale/skewness updates, starting values,
objectives and historical sampling paths assume complete responses. These
parts must agree on one explicit historical observation mask before quantile
mask readiness can be claimed.

The proposed change is limited to **historical responses**. Weather covariates
remain finite on the complete daily calendar. Issued product ensembles remain
complete and retain their existing 28-day GloFAS and 8-day NWM segmentation.
This first change does not add arbitrary missing future members, change the
likelihood, select controls, promote the structured factor candidate, or
authorize calibration or full-history fitting. Historical direct regression,
transfer evolution, the M-T0 removal of forecast transfer, and the retained
forecast direct-regression states keep their declared meanings.

All-nine readiness remains unqualified until the three Gaussian routes and six
quantile routes each have actual bounded producer evidence. Improvements to a
Gaussian consumer do not qualify an AL/exAL consumer. The existing shared-input
flags in `R/calibration/shared_inputs_v2.R:47` correctly preserve that boundary.

## Actual active paths and required changes

| Inspected component | Concrete current behavior | Required follow-on |
| --- | --- | --- |
| `R/calibration/quantile_inputs.R:4`, `calibration_quantile_load_inputs()` | Builds the U or three-source legacy frame through the older issued-input loader; it advertises input preparation, not production fitting | Add an explicit adapter from the source-neutral prepared object, preserve source-specific masks and dates, and keep old behavior unchanged unless the new adapter is selected |
| `OptimalModelSLexAL.r:1205`, `:1489`, `objective_deltas()` | Empirical initial mean/scale and `dlm_df(colMeans(y), ...)`; the latter propagates NA | Use observed-only empirical summaries when defined and an explicit proper initialization when they are not; use a daily masked initialization filter, without fabricated response values |
| `OptimalModelSLexAL.r:1511`, `:1554`, `:1589` | `update_sts()`, `update_uts()` and `update_gamma_sigma()` consume whole response vectors | Update observed coordinates only; preserve calendar-shaped reporting and separate observed counts from the history length |
| `kalman.cpp:155`, `update_theta_cpp()` | Initial and subsequent measurement updates use every row of `y`; returned historical and k-step residuals also assume observations | Select observed rows in each day's measurement system; predict without measurement when all are missing; mask diagnostics at their target dates |
| `DISC_Optimal_Synth_Ranges_W.r:1990`, `:2012`, `:2060`, `:2103` | `dlm_df(colMeans(y), ...)`, local latent updates and scale/skewness updates assume complete historical arrays | Apply the same explicit calendar/mask/initialization semantics to M-T0 |
| `DISC_Optimal_Synth_Ranges_W_transfer_forecast.r:2082`, `:2136`, `:2182`, `:2372` | Corresponding M-T1 initializer and coordinate updates make the same assumption | Apply the same semantics while retaining its transfer-state forecast projection |
| `DISC_kalman_synth.cpp:984`, `DISC_kalman_synth_transfer_forecast.cpp:1054`, `DISC_update_theta_synth_cpp_W()` | Both **active `_W` entry points** update all historical source rows; forecast branches then project and assimilate product members | Change the historical measurement block only, preserving the existing forecast state projection, product/member ordering and segment transitions |
| `R/model_audit/quantile_factor_engine.R:144`, `qfe_update()` | `nn` indexes all historical rows **and** locates the first forecast state at `nn + 1` | Keep `nn` as calendar length; add a separate historical mask and observed sufficient-statistic count |
| `R/model_audit/quantile_structured_candidate.R:11`, `:40`, `:89` | Statistics require positive observation length, positive `N` and positive `sum_v`; weights must be strictly positive | Add a deliberately defined empty statistic identity and prior-only handling; do not use zero weights to disguise NA values |
| `R/model_audit/quantile_factor_initialization.R:27`, `qph_initialize_bundle()` | Requires every historical array finite and records `rep(nn, sources)` as historical counts | Validate observations and latent moments on observed coordinates; record calendar length and source-specific observed counts separately |
| `R/model_audit/quantile_driver_hooks.R:55`, `:94`, `:134` | Driver handoff and recorded latent sampling parameters have no historical masks; `qph_sample_scope()` draws local latents for every historical date | Pass masks explicitly and retain their identity with the factors; distinguish observed local augmentation from future or replicated-observation draws |
| U objective near `OptimalModelSLexAL.r:2335`; M objectives near `DISC_Optimal_Synth_Ranges_W.r:4074` and transfer variant `:6161` | Whole-array likelihood, local latent prior/entropy and calendar-based count terms | Restrict observation/local-latent sums and counts to observed coordinates; retain global priors and state contributions on their correct scopes |
| M `T_size` at `DISC_Optimal_Synth_Ranges_W.r:2778` and transfer variant `:3549` | `c(TT, TT + ranges * num_mem)` is valid as a likelihood count only for complete history | Derive counts as observed history plus actual complete future member rows, while keeping all state-calendar lengths unchanged |
| Historical draw sections U `:2389` onward; M-T0 `:4615` onward; M-T1 `:6742` onward | Recompute historical local factors and draw entire history before legacy saving | Wire masks through these actual callers too, or introduce an explicit forecast-only producer that does not require absent historical local latents |

The old non-`_W` DISC exports and the generic `kalman_synth.cpp` are not the
selected active `_W` backends above. Tests of a different export cannot establish
that the production call works.

There is a separate theory-aligned U diagnostic in
`R/unified/families/exdqlm_univar/`. Its `01_inputs.R:34` drops nonfinite responses
and subsets dates, and `03_updates_vb_or_fitloop.R:101` refuses nonfinite `y`.
The theory-aligned diagnostic also explicitly refuses direct-plus-transfer use.
Swapping to it would change the model and would not repair the selected U
consumer. Dropping missing dates is invalid here: the seasonal phase, lagged
covariates, transfer persistence, discount evolution and forecast endpoint would
all use a compressed rather than daily calendar.

## Mathematical contract

Let `T` be the number of daily historical dates, and let `O[j,t]` be the externally
supplied logical mask for source `j` on date `t`. Require a finite transformed
response when `O[j,t]` is true and `NA_real_` when it is false. Reject an unknown
mask, an infinite response, a finite value hidden behind a false mask, or an
observed negative physical discharge. Missingness is treated as an externally
defined observation/availability pattern; an informative missingness mechanism
would be a separate statistical model.

Define `N_history[j] = sum(O[j,])`. Neither `T` nor `TT_sub` is replaced by this
number. For an M product, `N_total[j] = N_history[j] + h[j] * members[j]` under
the first change's complete-ensemble contract. For the gauge there are no
observed future gauge values in this likelihood. Product future states still
start at historical state index `T + 1`, including when `N_history[j] = 0`.

The state evolves on **every** day. With observation subset `I[t]`, the usual
Gaussian conditional measurement update uses `y[I[t],t]`, the corresponding
columns of `F[t]`, the matching latent offset, and the matching principal
submatrix of the observation covariance. If `I[t]` is empty, set filtered
`m[t] = a[t]` and `C[t] = R[t]`. Keep transition propagation, discount evolution,
backward smoothing, direct and transfer states, and the state prior/entropy
terms. Standardized residuals for absent observations are missing diagnostics,
not zero residuals. A covariance inverse that replaces nonfinite entries by
zeros is not an observation-mask implementation.

For the original-v augmentation, each source's scale/skewness sufficient
statistics are sums over its observed coordinates only. With residual mean
`r = y - E(eta)` and residual second moment `r2 = r^2 + Var(eta)`, the seven
statistics remain

```
N, sum(r2 * E(1/v)), sum(r), sum(E(v)),
sum(E(s) * r * E(1/v)), sum(E(s)), sum(E(s^2) * E(1/v)).
```

The existing positive-v and moment-coherence checks still apply to every
observed coordinate. Empty history contributes the explicit all-zero statistic
identity. Combining it with product-member statistics must reproduce the
member-only update exactly. A source with no likelihood observations at all
has its original fixed prior as its posterior; it does not receive one dummy
observation or an arbitrary updated scale. In the AL case this gives
`sigma ~ IG(a_sigma, b_sigma)` and `gamma = 0`. The existing ordinary AL update
remains `alpha = a_sigma + 1.5 * N` with its original-v scale expression.

For exAL, a claimed exact prior-only branch must preserve the declared gamma
prior and its support, including at each of the seven probabilities. Restricting
integration to an interior numerical interval is not the original full-support
prior. If a required prior moment does not exist or cannot be resolved on the
declared support, report the source/coordinate as unsupported with that reason.
Do not strengthen a prior, shrink its support, truncate a moment to a finite
number, or manufacture observations to force completion. For example an
inverse-gamma prior may be proper while its mean or variance does not exist;
`qsm_ig_factor()` already records these existence conditions. Supporting proper
prior-only laws with fewer required summaries would need a separately checked
consumer interface, not removal of the finite-moment check alone.

Missing observations have no fitted local augmentation factors in the
observed-data variational problem. Remove their observation, local prior and
local entropy contributions together. Global sigma/gamma priors and entropies
remain once per source; state terms remain on the daily calendar. Do not
compute `0 * NA` or rely on `sum(..., na.rm=TRUE)` to hide an inconsistent factor.
Preserve objective normalization for complete data; specify a finite,
predeclared convention for a zero-observation diagnostic. An objective proxy
does not become a full ELBO merely by making it finite.

## Dependency-ordered implementation proposal

1. **Freeze the complete-data reference and declare the supported method.**
   Record actual driver, native source and dependency identities, explicit
   controls, initial factors and RNG state for deterministic small fixtures.
   Qualify `legacy` and `structured_ig` as separate method variants if both will
   be supported; otherwise explicitly refuse masks for the unqualified method.
   Preserve `qph_guard()`'s deterministic-synthetic manifest, fresh-start and
   2–512 historical-row restrictions. This work does not relax those guards.

2. **Add one strict observation contract and explicit input wiring.**
   Reuse the source-neutral prepared arrays. Carry calendar dates, source order,
   logical masks, observed indices and counts with a content identity. U consumes
   gauge only; M consumes gauge/GloFAS/NWM in the declared order. Do not infer a
   mask silently from a finite imputed number. Preserve the full daily weather
   design and the common feature identity across routes. First expose the new
   path under an explicit opt-in; keep old complete-data entry points stable.

3. **Make each active native historical measurement update mask-aware.**
   Add validated mask arguments to `update_theta_cpp()` and the two actual
   `_W` exports, with their current complete-data path retained. Test partial,
   first-day, final-day and all-source gaps. The M forecast projection/segment
   code is unchanged. Independently check its boundary after a historical gap.
   U k-step diagnostic masks refer to the target date, not the issuing date;
   avoid allowing an unrelated diagnostic to block a valid small filter fixture.

4. **Repair initialization, local factors and the scale/skewness interface
   together.** Use observed-only local updates and scatter only explicitly
   represented outputs. Do not send missing rows through the existing `u.chi`
   floor or nonfinite fallback. Add the empty statistic identity and a derived
   prior-only branch before allowing sources with zero history. Keep `nn = T`
   for forecast indexing and pass `observed_history` separately. Retain fixed
   prior/support identifiers, complete-factor commit/rollback rules and actual
   update counts. A valid no-data coordinate may be identical to its prior;
   that fact must be distinguishable from an unexecuted initialization.

5. **Integrate counts, objective, stopping diagnostics and terminal paths.**
   Replace historical likelihood counts with source-specific `N_history`, and
   combine with actual product-member rows where applicable. Mask all local
   expected-log-density and entropy terms consistently. Recheck the seed
   materialization, held-state iterations, rollback, post-loop recomputation,
   sampling and diagnostic callers, not just function definitions. Historical
   fitted latent draws exist only at observed coordinates. If replicated data
   at missing dates are requested later, draw fresh observation augmentation
   from its generative law conditional on the global parameters/state; do not
   relabel missing fitted latents as observations. A forecast-only producer can
   avoid optional historical draw storage, but must actually bypass those old
   callers and preserve the required endpoint uncertainty.

6. **Qualify an actual bounded fit-to-compact producer.** Run the selected
   AL/exAL method through the real U/M-T0/M-T1 callers, future projection,
   seven-constituent assembly, synthesis, immutable export, reload and score.
   All checks here use deterministic synthetic fixtures. Begin with one middle
   probability to expose wiring errors; advance to all seven only after the
   prerequisites pass. A later real-data diagnostic, if separately authorized,
   starts in 2010 and ends at its named cutoff. No 1993 full-history fit follows
   from this document.

The first safe deliverable can be a tested native mask update plus a strict
unsupported quantile-driver error. That is useful progress, but it is not full
quantile readiness. The coherent minimum for claiming readiness includes all
six steps for the named method and all required routes.

## Proposed tests and exit evidence — none performed in this audit

| Test group | Independent expected result / acceptance condition |
| --- | --- |
| Contract and dates | Explicit true/false masks accepted only with matching finite/NA values; unknown masks, hidden finite data, infinite values, duplicate/missing dates and missing weather rejected; daily calendar and endpoint unchanged |
| Complete-data equivalence | Old entry point and new all-true-mask route agree on filtered/smoothed means, covariances, local moments, seven sufficient statistics, global factors and objective components under predeclared absolute/relative tolerances; RNG/draw equivalence checked only for paths whose call sequence is unchanged |
| Native filtering oracle | An independent short R implementation selects observation rows explicitly; compare all three active native exports with it, including correlated observation covariance, source permutation, direct+transfer states, first/last-day gaps, alternating source gaps and consecutive all-source gaps |
| Calendar identity | A gap still applies that day's transition and discount step; a deliberately nonidentity transition detects accidental date deletion; the first future state remains at `T + 1` even if `N_history` is much smaller |
| Local factors | Observed-coordinate updates equal direct finite-subset calculations; no absent response reaches a floor/fallback; local entropy equals the subset sum and missing local contributions are exactly absent |
| All seven sufficient statistics | Hand-computed small examples and a separately written subset reduction agree for each statistic; empty history is the exact additive identity; no invalid zero-weight or `0 * NA` workaround is accepted |
| Priors and zero-history sources | Across `.05, .20, .35, .50, .65, .80, .95`, preserve the actual p-dependent gamma support/prior identity; gauge-only, product-only, zero-history-product with future members, and entirely zero-likelihood-source cases have the derived posterior or an explicit moment/support refusal; a proper IG with nonexisting mean/variance is not silently made finite |
| Future member likelihood | With history empty, the product factor equals independently computed member-only statistics; counts remain `h * members`, and source ordering/horizon segmentation survive the 8/9 and 28-day boundaries; malformed/incomplete future members remain rejected |
| Objective components | Compare term-by-term with an independently reduced observed-data expression; remove missing local prior and entropy terms together; retain one global prior/entropy per source and all calendar state terms; complete-data normalization unchanged and zero-data behavior explicit |
| Lifecycle and terminal callers | Fresh initialization, one real coordinate update, held factors, rollback, loop exit and terminal sampling retain the correct factor/mask/prior identities; no terminal refresh silently restores an unmasked update or changes the committed method |
| Actual producer | All six routes, each with seven actual bounded constituent fits (42 constituent cases), use the declared direct+transfer specification and masked input identity; one group with a missing constituent, duplicate probability or changed mask/input identity is rejected |
| Compact replay | Final forecast-only output reloads unchanged; predictive quantiles and scores independently replay, seeds/methods/feature/mask/source hashes survive, and no historical paths are required for advertised forecast-only capabilities |

Use short explicit synthetic fixtures large enough for the selected diagnostic
lags and the 28-day forecast projection; do not inherit a too-short calendar
that fails an unrelated `k`-step array access. Fixture scale/skewness priors must
be explicit and have the moments required by the consumer. They do not select
later scientific hyperparameters. Stopping after a fixed small iteration budget
is a wiring diagnostic, not a convergence or posterior-accuracy claim.

The existing downstream interfaces can be reused:
`calibration_quantile_constituent()` and
`calibration_assemble_quantile_constituents()` in
`R/calibration/producer_handoff.R:13` and `:80`;
`calibration_finalize_quantile_constituents()` at `:156`;
`calibration_quantile_forecast()` in `R/calibration/driver_adapters.R:163`;
`calibration_finalize_quantile()` in `R/calibration/finalize_forecast.R:64`;
and `cco_export()` / `cco_read()` in `R/calibration/compact_outputs.R:314` / `:384`.
They consume already projected forecast matrices. Their content hashes and
synthetic matrix tests do not prove that a model fit or projection actually ran.
Attach the actual upstream bounded producer receipt rather than inventing one.
The historical masks belong to fit provenance, not to the future verification
data or a changed score definition.

## Completion record to produce in the follow-on

Retain outside Git a bounded execution manifest, source/dependency hashes,
fixture and mask identities, explicit effective controls, per-route/probability
results, independent reference errors, actual exit codes, timing, memory and
failure reasons. Keep the compact forecast, its manifest and replay evidence;
retain only the small endpoint/factor summaries needed to explain the tested
capabilities. A compact tracked report should map each route, family and method
to `not_started`, `blocked`, `failed` or `qualified_bounded_synthetic`, with links
to the actual evidence. Never collapse a blocked method into a family-wide pass.

Source qualification, source-recipe choice, model-method qualification and the
later calibration/evaluation protocol remain separate gates. No missing-value
implementation resolves the original-edition requirement, qualifies every
origin's physical data, or authorizes replacement of current article fits.

Related preparation boundaries:
[shared-input preparation](shared_input_preparation_20261208.md),
[precalibration execution](precalibration_execution_20261208.md), and
[weather-to-refit readiness](weather_to_refit_readiness_20261207.md).
