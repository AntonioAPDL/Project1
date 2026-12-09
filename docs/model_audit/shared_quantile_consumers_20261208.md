# Shared AL/exAL inputs: bounded fitting qualification, 8 December 2026

## Scope

This stage connects the named, source-neutral input arrays to the existing
AL/exAL univariate, multivariate forecast-transfer-removed (M-T0), and
multivariate forecast-transfer-retained (M-T1) programs. All observations in
this stage are deterministic synthetic values: 48 historical days, 28 future
days, 51 GloFAS members, seven NWM members through day eight, and the seven
probabilities 0.05, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95.

The manuscript, reference fits, real inputs and historical-source eligibility
are unchanged. Four complete variational coordinate sweeps are an execution
check, **not** evidence that the variational iteration converged or that its
posterior approximation is accurate. Internal numerical integration must meet
its declared refinement tolerance; unconverged factors are not accepted.

## Existing algorithms and the input boundary

The programs remain `OptimalModelSLexAL.r`,
`DISC_Optimal_Synth_Ranges_W.r`, and
`DISC_Optimal_Synth_Ranges_W_transfer_forecast.r`. Their native state kernels,
coordinate ordering, structured original-v scale/skewness factor engine,
forecast covariance updates, and model structure are reused. The existing
synthetic AST adapter changes the separate input-loading call and adds
read-only captures. The exact executed driver expression is retained for
each attempt.

The shared mapper explicitly maps `gauge, nwm, glofas` to the legacy
`USGS, GloFAS, NWS3.0` row order. Historical response values and masks follow
that same permutation. Features retain their historical scaling and column
identities; both direct regression and the current-input transfer mechanism
use the agreed common features. M-T0 retains direct regression after the
transfer states are removed from its forecast representation. The univariate
forecast uses the saved recursive historical-discount evolution.

The input RDS is included in the same hash-checked synthetic fixture manifest
as the legacy guard files. Inactive legacy climate CSVs exist solely to
satisfy the existing fixture-path guard; the executed shared-input branch does
not read them. Input preparation flags are not promoted to production fitting
authorization.

## Exact missing-observation extension

The historical kernels have a dense observation interface. For a missing
response, the opt-in wrapper replaces its state loading and offset by zero,
its response by zero, its observation-noise cross-covariances by zero and its
noise variance by one. The resulting independent auxiliary normal density is
constant in the state. Consequently its Kalman state update is exactly the
update obtained by deleting that observation row. This uses no fabricated
river-flow observation and no large-variance approximation. The original
arrays are retained outside the state-kernel call.

All other coordinates omit these auxiliary rows:

1. Source-specific latent updates receive only observed responses and retain
   NA entries at missing positions when returned to the common calendar.
2. Initial scale/skewness factors use each source's observed historical count.
   Subsequent factors use those observed historical rows plus that source's
   actual issued ensemble members at the supported forecast leads.
3. After historical row compression, forecast state moments are appended from
   their original `TT + lead` positions. Using compressed-history indexing on
   the original arrays would silently select the wrong future moments.
4. The observed augmentation objective uses source-specific counts and omits
   all missing-response latent, density and entropy contributions. Existing
   native historical and forecast state terms are retained.
5. When every channel is missing on a historical day, the state evolves under
   its full transition and discount covariance law without an observation
   update. Missing standardized residuals are returned as NA.

The initial scalar filter averages the available historical channels only to
construct starting coordinates; an entirely absent day skips its observation
update. It does not fill the actual response arrays. A complete-data call
delegates to the original initialization function unchanged.
The masked route supplies filtered starting locations, whereas the original
complete-data initializer returns smoothed starting locations. This is an
explicit arbitrary observed-only initialization choice, not a claim that the
two initializers are equivalent. The subsequent variational state coordinate
uses the actual production filter and smoother in both routes.

**Qualified scope requires at least one historical observation for every
consumed source.** An entirely absent source over the complete training
history is rejected. It would require a separately specified prior-only
scale/skewness initialization and is not silently treated as an observed
channel.
Sampling historical latent variables at absent-response positions is also
outside this forecast-only qualification and is refused explicitly. Forecast
marginal production uses the fitted joint state/scale factors and does not
require those omitted historical latent draws.

## Numerical controls and comparisons

Synthetic diagnostic settings use transfer persistence 0.97, near-static
source-specific discount vectors, direct prior variance 0.7 and direct
coefficient discount 0.9999, forecast innovation multiplier 1 and forecast
covariance concentration 365. The actual multivariate base discounts include
values around 0.999899/0.9999 and discrepancy discount 0.9998; the complete
effective vectors and priors are retained in the numerical captures and compact
handoff metadata. These settings are explicit fixtures; they are not calibrated
choices or guarantees of predictive performance.

The complete-data shared input path is compared with the actual original
driver path at each family/structure median under identical settings and
seeds. State means/covariances, scale-factor bundles and objective sequences
must agree at zero tolerance. Complete-data wrapper branches call the
original functions and objective directly.

The first exAL multivariate diagnostic prompted an explicitly declared
refinement ceiling of 128 instead of the earlier default 32. The actual
failure persisted through order 128. Inspection established that insufficient
quadrature resolution was **not** its cause: negligible-posterior-mass tail
nodes retained a Bessel log-normalizer under a scale-dependent rounding
criterion, while the outer check required absolute agreement of 1e-7. The
[conditional-GIG numerical correction](quantile_gig_crosscheck_budget_20261208.md)
passes that same absolute budget to the existing centered fallback. The exact
failed factor then passes at order 32, with maximum relative moment change
4.02e-12 against the retained order-128 calculation. No node is excluded and
no convergence tolerance is relaxed.

Final shared-route controls allow orders 8, 16, 32, 64, 128 at tolerance 1e-7,
identically for the original-control and masked paths. The factor, prior and
integration method are unchanged. No exploratory override accepts an
unconverged factor.

Checks include an independent observed-row Gaussian conditional with
nonzero observation-noise cross-covariances, an independent dense Gaussian
precision posterior for the actual native state function, all-missing-day
propagation, source-specific latent/count checks, preservation of forecast
state moments after historical compression, and the objective's agreement
with the independent existing source-level reference.

## Forecasts and compact handoff

For each fitted probability, full fitted state covariance matrices produce
forecast location draws through the saved complete gauge loading. The
univariate route samples the joint historical endpoint and recursively
propagates the saved forecast state law. The multivariate route uses its
actual fitted forecast-state marginals, with the retained direct loading and
the M-T0/M-T1 transfer distinction.

Predictive draws additionally use the actual committed scale/skewness factor
and the established `exdqlm::rexal` observation law. They are distinct from
posterior draws of the fitted quantile location. The latter are retained as
`location_draws_model`; the compact synthesis handoff uses the predictive
draws as `forecast_log1p`, in agreement with the existing predictive
synthesis. Marginal forecast records do not claim joint trajectory sampling
or exact restart support.

Every constituent records probability, variant, fitted factor/commit IDs,
shared input identity, actual mathematical model specification, source/input
references and the separate fitting, state-projection and predictive-residual
RNG controls. The scale-factor draws follow state projection on the recorded
R RNG stream. Root-level checks perform synthesis, compact export, reload and
scoring from these actual constituent records.

## Recorded checks

| Check | Result | Interpretation |
|---|---|---|
| Original/shared complete-input median, all six variants | Exact equality of state arrays, factor bundles and objective sequences | The opt-in complete-data wrappers preserve the existing numerical iteration. |
| Actual masked median, all six variants | Four capped sweeps and finite 28-day location forecasts | Calendar gaps reach the actual model coordinates; this is not convergence or predictive-accuracy evidence. |
| Source-specific masked factor counts | Gauge 44; GloFAS 46 + 28 × 51; NWM 45 + 8 × 7 | Missing historical values are omitted while actual issued members retain their existing contributions. |
| Actual native smoother versus independent dense posterior | Mean error 3.04e-14; covariance error 1.68e-14 | Exact missing-row state conditioning agrees within the declared 1e-10 tolerance. |
| All-missing-day state propagation | Error 1.11e-16 | No observation update is introduced on an absent day. |
| Targeted masked exAL M-T1 diagnostic rerun | Passed with no false nonfinite-history events | Explicit absence is separated from genuine observed-cell numerical failures. |
| Quantile consumer unit suite | 39 JUnit cases passed | Includes retained genuine diagnostic failures, forecast-moment indexing, latent counts and objective normalization. |
| Final seven-probability campaign | 42/42 fits; six predictive arrays of dimension 7 × 64 × 28; 56/56 evidence rows passed | All six structures complete the declared bounded experiment; no convergence claim follows. |
| Final execution source identity | All 43 relevant source files unchanged | The recorded constituent groups bind the exact executed code. |

The final constituent-production evidence is
`quantile/campaign_evidence.r01.json`, including passing source-identity and
stage-completion records. The six-group handoff is
`quantile/actual_constituents.rds`. The final 42-fit campaign completed in
13 minutes 34.23 seconds with peak resident memory 776,000 KiB (about 758 MiB),
one R worker and no swaps. These timings describe the synthetic qualification,
not full-data fitting costs.

### Preserved diagnostic warnings

The final campaign retained four existing pseudo-data warning events: the
AL M-T1 fits at probabilities 0.05 and 0.95 each exceeded the declared
10,000 variance cap in both their historical and forecast initial pseudo-data.
Their initial historical maxima were 19,866.32 and 19,794.66; the forecast
maxima were 14,498.32 and 14,558.07. Every affected variance was positive and
finite. The live guard labels this initial phase `iter=0`; the first
`fit_main` sweep summary records the same pseudo-data at `iter=1`.

The historical and forecast maxima were below the cap by sweep two and
remained below it through loop exit. The maximum at the final recorded sweep
was 72.53 for probability 0.05 and 74.18 for probability 0.95. No threshold,
prior or numerical control was changed to remove these warnings. All 14 M-T1
four-sweep health summaries were inspected. The existing guard is specific to
M-T1; its absence from U/M-T0 is not presented as equivalent guard coverage.
The read-only inventory, source-specific loop-exit values, capture hashes and
diagnostic-only numerical comparison are retained in
`quantile/guard_inventory.r01.json`.

The masked diagnostic follow-up is also numerically identical to its frozen
representative predecessor: state arrays, source-factor bundles, historical
and forecast latent moments, and objective sequences agree at zero tolerance.
Its change affects reporting of explicitly absent observations only. Finite
short-run execution and resolution of these variance-cap warnings do not
establish variational convergence or predictive accuracy.

## Reproduction

Run from the repository worktree under the common one-worker lock. Relevant
source identities are checked at the beginning and end of each final stage.
Use a new attempt identifier and output paths; unsuccessful diagnostics are
retained rather than overwritten.

```sh
flock /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01/model_worker.lock \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  SHARED_QUANTILE_ATTEMPT=r05 \
  Rscript scripts/check_shared_quantile_consumers.R \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01 probe
```

Use a fresh attempt identifier; the final authoritative representative probe
was `r04`, whose exact executed sources are preserved by
`quantile/probe_source_mapping.r04.json`. The subsequent diagnostic correction
omits explicitly absent historical cells from the existing finite/cap health
summaries, while preserving observed-cell and forecast failures. A targeted
masked exAL M-T1 rerun (`guard`, attempt `r01`) verifies that correction.

After the representative probes and independent native component check pass,
run the finite `campaign` stage. Its baseline is 42 constituent fits. It binds
the six completed masked-median checks rather than repeating them. The final
qualifying quantile runs are 18 representative probe fits, one targeted
diagnostic verification fit and 42 constituent-production fits: 61 in total.
Earlier unsuccessful or superseded diagnostics remain separate. These small
qualification runs do not authorize real-data calibration or replacement fits.

Runtime evidence is retained under
`project1_ucsc_phd_runtime/model_consumer_20261208_r01/quantile/`, including
all attempt evidence, executed AST expressions, fit captures, source
identities, constituent forecast records and failure records. The final
execution report identifies which attempts passed; a plan or a completed
transport step alone is not treated as scientific qualification.
