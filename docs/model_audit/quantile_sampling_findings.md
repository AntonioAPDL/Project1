# Quantile native sampling findings

Date: 2026-12-06. The central runner reproduced a joint-draw RNG defect:
[baseline sampling evidence](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/sampling_baseline/sampling_contracts.json)
contains 36 passing and eight failing rows. The
[corrected evidence](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/sampling_corrected/sampling_contracts.json)
contains 49 passing rows and no failures. These are scoped component checks,
not 49 independent demonstrations of posterior or predictive calibration.

## Confirmed defect and correction

Seven Boost-backed APIs recreated their engines from the same base seed,
function stream ID and OpenMP thread ID on every call. Consecutive calls without
a seed reset therefore returned exactly identical draws. In two source fixtures,
changing only a location left the underlying random sequence unchanged: the
truncated-normal probability-transform correlation was 1 and the centered
multivariate-normal correlation was effectively 1. The six-standard-error cutoff
was 0.07746 for 6,000 draws. Marginal moment and fixed-parameter CDF checks passed
already; they did not detect this dependence across calls.

Each Boost function stream now consumes one invocation counter before entering
OpenMP. Counter zero retains the historical first-call seed mapping; subsequent
calls derive distinct substreams under `splitmix64_call_stream_v1`. Existing
seed setters reset their module's counters. Sampling formulas, covariance-root
orientation, arguments and the truncated-normal alias are unchanged. The
[baseline archive](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/source_corrections/sampling_baseline_sources/archive_manifest.json)
and [correction record](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/source_corrections/sampling_correction_record.json)
preserve source hashes, receipt identity and the declared new stream law.

The corrected source correlations are -0.00394 for the truncated-normal
transforms and 0.01199 for centered multivariate normals, within the same cutoff.
This supports the tested joint-draw contract; it is not a general proof of
independence for every possible call sequence.

## Verification scope and replay

The passing checks cover lower-truncated normal moments, including standardized
truncation at 8; moderate rejection-sampler moments; production `lambda=0.5` GIG
moments against independent quadrature; and both state-draw APIs with a
non-diagonal covariance. Fixed-parameter AL and positive/negative-gamma exAL
draws cover all seven authority probabilities. Direct convolution and native
Normal/Exponential augmentation agree with independently integrated CDFs at
three probes within six binomial standard errors. The augmentation uses fresh
generative half-normal and exponential auxiliaries, rather than fitted latent
factors.

Reset replay, changed seeds, consecutive calls, source dependence, aliases,
wrapper counter use and interleaving all pass. The new
`get/set_sampling_exal_state` and `get/set_sampling_truncnorm_state` APIs preserve
base seeds and counters as unsigned-decimal strings, including values above
R's exact-double integer range. Malformed restores are rejected before state
changes. Checkpoint replay reproduces both draws and terminal states exactly.

The GIG sampler uses R's RNG and is unchanged. Its `.Random.seed` must be captured
separately from the two native module states. Compilation uses pinned checkout
sources, recorded legacy flags and source-hashed caches. This audit pins one
thread; replay requires the same thread count and schedule. It does not establish
invariance under a different parallel configuration.

## Implications for retained results

Confirmed sampler exposure requires reconsidering affected joint draws and
downstream summaries, even when their marginal distributions appeared plausible.
If a valid fitted factorization survives, draw regeneration and rescoring may be
possible. Ordinary prediction caches do not establish that capability. The RNG
correction alone does not establish that deterministic inference must be rerun;
inference defects and historical source exposure require their own assessment,
described in [the source findings](quantile_source_findings.md).

These checks do not certify every production prediction route, fitted latent
conditioning, article score or full-model calibration. Historical results and
publication authority remain unchanged pending the slot-specific replacement
decision.
