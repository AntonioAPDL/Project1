# Prepared quantile constituent handoff: 7 December 2026

## Result and limits

The new opt-in module
[`producer_handoff.R`](../../R/calibration/producer_handoff.R) connects seven
already projected quantile constituent matrices to the existing compact
finalizer. It validates their common identity before synthesis, orders them by
their declared probability, and retains their individual provenance and
diagnostic status in the final compact record. It performs no fitting or state
projection and installs no hook in the unified fitting queue.

This prepares a worker-to-finalizer boundary. It does **not** qualify the
automatic nine-model fit-to-compact procedure, reduce the active fitting queue's
disk usage, select numerical settings, or authorize a full-data run. The
previous 342-assertion finalizer/reader qualification remains separate; those
unchanged checks were not rerun for this addition.

## Audit of the actual producer

The active Gaussian wrappers in `R/unified/families/ndlm_main/zz_run.R` and
`ndlm_univar/zz_run.R` still fit, pack compatibility objects and save full
`RData`. Their in-memory fitted result is a potential future call site for
the existing `calibration_finalize_gaussian()`; no additional Gaussian wrapper
is needed here.

Quantile wrappers and drivers still save historical sampled states and latent
variables. The multivariate drivers create `result_retro` and
`result_forecast` before `disc_w_save_state()`. These are state samples,
**not** already projected observation forecasts. The univariate compatibility
packer also samples historical states. Consequently, neither a saved state
segment nor a historical last-day slice can be passed as a constituent
observation forecast.

The post-processing stage later constructs observation forecasts and performs
synthesis. In `univar_legacy_post_rebuild_outputs()` in
`R/environmetrics/30_univariate_and_misc.R`, future observations and historical
replicates are generated inside the same draw loop. Removing historical
replicates would change the random stream used by later forecast draws.
This addition neither extracts nor reorders those loops.

The earliest justified integration point for this handoff is **after an actual
forecast-only observation matrix has been projected on the declared
`log1p_cms` scale**, with its actual constituent specification and projection
provenance available. It is not the end of coordinate updates or an arbitrary
state-save boundary. Future integration must verify the specific native
projection path, active-product changes, forecast transfer handling, day 8/day
9 boundary and random stream against the approved reference procedure.

## Interface and invariants

`calibration_quantile_constituent()` accepts one finite numeric `[draw, target]`
matrix, one of the seven fitted probabilities, explicit consecutive target
dates, standard compact metadata, a cohort group identifier, an explicit
`log1p_cms` scale declaration, and a small projection description. That
description names the method, its referenced source files and its actual RNG
convention or stream description. The function does not infer scale from the
values or infer a projection from a filename.

The actual direct-regression specification comes from the matrix's
`model_specification` attribute or the explicit argument supplied by the
projection producer. When both exist, they must agree. Requested metadata
cannot supply a missing actual identity. A legacy matrix can remain legacy;
legacy and direct constituents cannot be mixed. Per-quantile direct prior
variances and discounts can differ, while the common direct feature names,
coefficient scope and declared forecast rule must agree.

The returned constituent is a small metadata record plus its forecast-only
matrix. It contains no fitted history, latent arrays, forecast-state samples
or executable objects. Its SHA-256 checksum covers its R serialization
(version 2), including matrix values, metadata, actual direct specification
and projection description. This detects accidental alteration; it does not
prove that a caller executed the declared projection or scientifically
qualify it. No new persistent constituent-file format or reader is installed.

`calibration_assemble_quantile_constituents()` accepts exactly seven such
objects and validates them again, including their referenced file hashes.
It requires:

- all seven probabilities exactly once and distinct worker run identifiers;
- the same cohort identifier as the final run identifier;
- matching origin, variant, role, decision timestamp, source revision,
  representation and effective configuration;
- identical target dates, draw/target dimensions and input file identities;
- one common projection method and compatible direct-regression layout/rule.

The effective configuration is the **whole cohort configuration**, including
any prespecified per-quantile settings where relevant. Each worker must carry
that same record. The handoff does not derive or select those settings. Actual
per-constituent direct identities, seeds and projection descriptions are
retained separately. Projection source references and worker source references
are merged into the final provenance without allowing conflicting identities
for the same source path.

Assembly neither truncates draws nor pads targets. It does not transform,
clip, reorder within a matrix, or resample constituent values. Final metadata
retains ordered constituent checksums, worker identifiers, direct
specifications, seeds, projection descriptions, statuses and iteration counts;
the constituent matrices themselves are not duplicated in that metadata.

A common constituent status must remain the final status. Mixed statuses
require `constituent_statuses_differ`; assembly cannot promote them to
`converged`. Final iterations report the largest constituent iteration count.
Final `diagnostics_qualified = TRUE` requires that flag from every constituent.
These are conservative propagation checks, not new diagnostic qualifications
or a guarantee that a self-reported status is correct.

`calibration_finalize_quantile_constituents()` defaults to `enabled = FALSE`.
When disabled, it returns before evaluating constituent, metadata, seed or
output arguments, performs no I/O and leaves the RNG untouched. When explicitly
enabled, it assembles the constituents and calls the existing full quantile
finalizer once. Synthesis uses the supplied forecast seed, existing support
policy and existing marginal-quantile interpretation. The handoff adds no RNG
draws or restoration; its post-call RNG state agrees with a direct call to the
existing finalizer. The default finalizer support policy is retained for
compatibility, not selected for a future campaign by this preparation.

The existing immutable export, strict readback, final physical-scale quantile
convention, optional explicit scoring and capability flags remain in force.
The handoff does not add joint trajectory, exact restart, unrestricted
resynthesis or parameter-plot support.

## Verification and next gate

The focused synthetic tests in
[`test_calibration_producer_handoff.R`](../../tests/testthat/test_calibration_producer_handoff.R)
passed 66 assertions with no failures, warnings or skips. No fitter, real
observations, network request or expensive computation was invoked. They check
independent matrix assembly, named and shuffled worker completion, RNG behavior,
direct and legacy identity, content alteration, scale/shape failures, cohort
and input mismatches, diagnostic propagation, immutable exports and strict
readback. Enabled handoffs for a univariate AL and multivariate exAL route
agree exactly with direct calls to the existing finalizer in forecast values,
final quantiles, anchors and post-call RNG state. Existing tests separately
cover all six quantile finalizer variants.

The qualification was recorded in five tests with frozen copies and before/after
hash checks of the seven executed source/test files. The machine-readable
[receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_handoff_qualification_20261207_r01/receipt.json),
[test log](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_handoff_qualification_20261207_r01/test_output.log),
per-test CSV results and R session details are retained under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_handoff_qualification_20261207_r01/`.
All source identities were unchanged after testing. The receipt explicitly
leaves automatic fit-to-compact and nine-model production qualification false.

Reproduce only the new checks from the repository root:

```sh
Rscript -e 'testthat::test_file("tests/testthat/test_calibration_producer_handoff.R", reporter="summary", stop_on_failure=TRUE, stop_on_warning=TRUE)'
```

Before automatic production can be claimed, the next implementation must wire
an explicitly approved worker/projection boundary to this interface, compare
actual native projections and stream traversal on bounded fixtures, and verify
the automatic save/read/plot/score consumers. The production method, support
policy, input recipe and numerical configuration remain explicit decisions.
No full-history campaign or replacement of reference results follows from
this handoff qualification.
