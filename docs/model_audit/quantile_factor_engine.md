# Complete AL/exAL scale-factor engine

`R/model_audit/quantile_factor_engine.R` supplies an explicit, opt-in factor
engine for the original `v` augmentation. It uses the independently checked
`qsc_*` structured calculation and the separate `qsm_*` stable-moment helper.
It does not install a package, select a production default, or launch a fit.
The driver hooks and their synthetic-only guard belong to the integration
layer; a successful component check does not authorize full-history fitting.

The exAL factor is `q(gamma) q(sigma | gamma)`. The AL option is a point mass at
gamma zero and a proper inverse-gamma scale factor. Its original-`v` augmented
shape is `a0 + 3*N/2`, with the rate/scale-kernel coefficient calculated from
the same historical and individual member observations. It has no continuous
gamma-prior-density contribution or unused half-normal factor. Neither route
uses a Gaussian covariance, a seed lognormal law, or a fitted scale point as a
replacement for its declared distribution.

## Hook interface

Source `quantile_stable_moments.R`, `quantile_structured_candidate.R`, then
`quantile_factor_engine.R` into the driver context. `qfe_update()` accepts the
legacy historical arguments `y,nn,prior_g,prior_s,exps,exps2,sts,sts2,uts,inv.uts`
plus `p0,bounds,prior_bounds,family,source_id`. Its optional forecast arguments
are `Climate_Center,ensembles_j,num_mem_j,k_forecast,sts_f,sts2_f,uts_f,inv.uts_f`.
Forecast matrices must be `[lead,member]`; state moments are repeated over
member columns explicitly. Every member contributes to the count and sufficient
statistics. State uncertainty is `exps2 - exps^2`; a materially negative value
fails rather than silently becoming zero.

The result contains the legacy mixed/log/prior fields, `entrop`, and a complete
`factor_metadata` candidate. At the actual assignment point, call
`qfe_commit_result(result, previous_factor, iteration, source_id)`, then copy its
fields and metadata together. `initialization=TRUE` creates a valid initial
factor with update count zero. A normal commit increases the source update
count, records parent identity and stamps the actual iteration. `factor_id`
identifies the immutable mathematical payload; `commit_id` additionally records
its lifecycle event. Two commits of an identical frozen coordinate may have the
same factor ID and different commit IDs.

`qfe_assert_result()` compares every consumer moment and entropy with that
payload. `qfe_as_legacy()` deliberately omits `E.theta`, `Hess.LD`, `Sigma.LD`
and Gaussian seed arrays. An LD overwrite, changed prior/support, altered payload
or altered commit metadata fails the identity checks.

The fixed truncated-t gamma prior retains its original location, scale,
degrees of freedom and native prior bounds. Integration bounds remain separate.
Its normalizer uses log-CDF differences when resolved and direct integration of
the same density for a very broad scale or a short remote interval. The chosen
normalization backend and error estimate are saved. Starting scale/skewness
values are absent from this prior specification.

## Lifecycle and persistence

`qfe_state()` is a value object containing the current complete factor, bounded
complete snapshots and event records. `qfe_commit()`, `qfe_hold()` and
`qfe_rollback()` return a new state. A hold preserves the current object exactly;
rollback restores the retained whole object, including grid, supports, priors,
conditional parameters, entropy and earlier commit/update metadata. The total
number of accepted commits and the active factor's update count are distinct.
Stopping eligibility requires a fresh committed update and the requested active
update/iteration counts; initialization, hold and rollback do not satisfy it.

The engine accepts direct complete-factor updates. Summary-only damping and a
terminal conditional refresh are explicitly unsupported. A future density
mixture or natural-parameter damping policy would require its own normalized
moments, entropy and draw law.

`qfe_save()` writes a fresh RDS envelope with a content hash. `qfe_load()` checks
the envelope, payloads and commit records before returning the saved value.
Existing paths are not overwritten. Replay assumes the pinned R/dependency
environment; no cross-version serialization identity is asserted.

## Frozen-factor draws

`qfe_draw(factor,n)` requires an initialized or committed complete factor. For
exAL it first selects a gamma node with the saved positive quadrature weights,
then draws sigma from that node's conditional GIG distribution. The gamma part
is explicitly a **discrete nodal approximation** to the continuous variational
density. Its discrete Shannon entropy is not used as differential entropy.
The saved quadrature refinement and conditional-integration diagnostics remain
part of the factor. The AL option draws exactly by reciprocal Gamma.

Positive-`psi` GIG draws use rejection from a global tangent envelope on
`t=log(sigma)`. The log density is

`nu*t - (chi*exp(-t) + psi*exp(t))/2`.

Its second derivative is strictly negative. Ordered tangents therefore bound
the density globally; the first/last positive/negative slopes cover both
infinite tails. Segment integrals and inverse exponential draws define the
proposal; accepting the target/envelope ratio gives the conditional target
without a Bessel normalizer or finite inverse-CDF window. Rejected proposals can
add tangents. An invalid envelope, unrepresentable positive draw or exhausted
proposal budget fails explicitly. The checked implementation is exact rejection
up to floating-point arithmetic; Monte Carlo tests validate its implementation
on the declared cases, rather than proving every parameter combination.

Draws retain factor ID, commit ID, source update count, node index, conditional
parameters, RNG states and proposal diagnostics. They never recompute a scale
factor conditional on a sampled state. The default consumes and advances R's
RNG. An explicit `seed` provides local replay while restoring the caller's RNG
state. Native state/latent RNG streams remain a separate integration concern.

## Objective and bounded verification

`qfe_objective()` evaluates the frozen coordinate kernel under the supplied
complete factor and adds that factor's native-measure entropy. For the factor's
own sufficient statistics it also reports `E[kernel]+H-logZ`. It can evaluate an
old factor on a proposed target's statistics for a coordinate comparison, but
does not label that value a full dynamic ELBO. The optional proper sigma-prior
normalizing constant is restored consistently to kernel and log normalizer.
The AL measure has point gamma and native sigma; exAL has native sigma/gamma.

The central check command is:

```sh
Rscript --vanilla scripts/run_quantile_factor_engine_checks.R \
  --repo-root /absolute/audit/worktree \
  --output-dir /absolute/new/external/evidence --suite all
```

`basic` exercises fixed priors, complete initialization/commits/holds/rollback,
overwrite refusals, persistence, frozen-coordinate objective and proper AL IG.
`draws` adds independent conditional density-integration/CDF checks, large
negative orders through approximately `-19503`, positive-order stress, joint
mixed moments, RNG advancement/replay and proper AL draws. Monte Carlo gates
use six stated standard errors plus numerical tolerances. Reference widths and
integration error estimates are recorded. The output is
`factor_engine_summary.json`, a JSONL ledger, and bounded persistence/draw
witnesses. Source and harness hashes identify the exact implementation tested.

Driver commit/consumer identity, returned-factor residuals, objective assembly,
saved-fit replay and sampling-phase identity still require the separate actual
integration receipts. No component outcome establishes full posterior accuracy,
forecast calibration, historical equivalence or improved scores.

The centrally supervised first complete run,
[factor_engine_r01](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_preparation_20261206_r01/factor_engine_r01/factor_engine_summary.json),
passed all 16 rows in 29.42 seconds with no warnings, failures or inconclusive
rows. It includes seven conditional draw cases with 6,000 draws each and one
8,000-draw frozen structured joint witness. The positive-`psi` cases accepted
6,000 draws in 6,027–6,036 proposals and recorded no tangent upper-bound
violation. The `nu=-19503.2` case used 6,028 proposals. RNG reset replay,
advancement without reset, changed seeds, explicit local seeds, unchanged
factor identity, persistence and overwrite controls all passed. These counts
describe the bounded component harness; native driver qualification is separate.
