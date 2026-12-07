# Quantile native state calculations: findings and corrections

Date: 2026-12-06. The independent conditional Gaussian references exposed two
defects in both multivariate quantile kernels: a wrong next-segment evolution
covariance in backward smoothing, and incomplete innovation second moments in
the forecast objective. The scoped corrections pass the same paired fixtures.
The univariate conditional state kernel passed its reference without a native
change. These are conditional state and objective results, not validation of the
complete dynamic variational posterior or of publication forecasts.

`U`, `drop`, and `keep` denote U-T1, M-T0, and M-T1. The active multivariate
export is `DISC_update_theta_synth_cpp_W` in
[DISC_kalman_synth.cpp](../../DISC_kalman_synth.cpp) and
[DISC_kalman_synth_transfer_forecast.cpp](../../DISC_kalman_synth_transfer_forecast.cpp).
AL and exAL use these same state kernels with different augmented observation
moments; this suite freezes those moments rather than fitting each distribution.

## Recorded evidence

All evidence below was produced through the central audit ledger in the isolated
audit worktree. Writing this report did not execute another numerical command.
Each directory contains `evidence.json`, `native_manifest.json`, the exact
instrumented source, and a retained payload. Counts are evidence rows, not counts
of full model fits or posterior accuracy tests.

| Route and attempt | Pass | Fail | Evidence |
| --- | ---: | ---: | --- |
| U, `U_r02` | 8 | 0 | [Conditional reference](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/native/U_r02/evidence.json) |
| M-T0 baseline, `drop_r02` | 17 | 6 | [Paired baseline](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/native/drop_r02/evidence.json) |
| M-T0 corrected, `corrected_drop` | 23 | 0 | [Corrected reference](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/native/corrected_drop/evidence.json) |
| M-T1 baseline, `keep` | 17 | 6 | [Paired baseline](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/native/keep/evidence.json) |
| M-T1 corrected, `corrected_keep` | 23 | 0 | [Corrected reference](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/native/corrected_keep/evidence.json) |

The multivariate fixture has five historical observations, two products with
horizons 12 and 8, and two and three members. Its forecast segments have eight
and four leads. State dimension falls from four in history to three then two for
M-T0, and remains four then falls to three for M-T1. The latter reduction retains
the transfer coordinate by an explicit head/tail projection. The fixture includes
nonzero transfer effects, unequal member precisions and offsets, and non-diagonal
state covariances. Constant and changing forecast covariance sequences are
tested separately. Nine second-segment covariance slices are supplied in the
paired fixture so the old incorrect slice remains in bounds and produces a
numerical counterexample, rather than failing only on insufficient capacity.
Only the first four of those slices are used in the next segment's forward pass.

## Independent references and their limits

[quantile_native_v3.R](../../R/model_audit/quantile_native_v3.R) constructs a dense
joint precision matrix from the initial state, each transition, and all augmented
observations. It includes the pre-observation state explicitly and supports
rectangular transition projections. This reference does not call a production
filter or smoother. Direct inversion and a Cholesky calculation provide separate
linear-algebra comparisons. The largest recorded precision-inverse residual or
solve/Cholesky discrepancy across the final route suites is `2.303e-14`, below
the declared `1e-10` reference gate.

The fitted historical discount covariance path is captured from the actual
native prediction/filter outputs, then independently checked against the
prefix-conditioned covariance calculation, including the applied ridge. The
dense comparison therefore concerns the conditional Gaussian law for that
frozen path. It does not turn an adaptive covariance update into an exact
posterior integration over unknown evolution covariances. Forecast covariance
matrices are supplied explicitly and checked under both constant and changing
paths.

The eight U rows cover smoothed means and marginal covariances, adjacent-time
covariances, innovation scatter, prefix filters and predictions, historical
discount covariances, and expected observation residual squares. Each
multivariate path adds a comparison between expanded unequal-precision members
and their weighted sufficient pseudo-observations. Its remaining rows check
inverse-Wishart identities, epsilon contrasts, and explicit reduction coverage.
Returned native gains and covariance operands are captured through insertions
into a copied C++ source. The insertions preserve the selected statistical
expressions; exact source bytes, insertion anchors, package identities and loaded
library hashes are recorded in each manifest.

## Correct segment indexing

Let the last state of one segment be `x_t`, and let the first transition in the
next segment be `x_(t+1) = G_1 P x_t + e_(t+1)`, with covariance `W_1`. The
projection `P` removes the discontinued source coordinates and retains the
transfer coordinate for M-T1. The backward gain is

`B_t = C_t P' G_1' (G_1 P C_t P' G_1' + W_1)^(-1)`.

The gain must use the same next-state transition and covariance as the forward
prediction it reverses. Arrays in each segment use local lead indices. The
first next-segment transition is consequently slice zero in C++ and slice one in
R, regardless of how many leads preceded the boundary. The old carry read the
next segment's covariance at `k_j` in C++; M-T1 also selected that index from
time-varying transition cubes. Both kernels now request one required covariance
slice and use its first slice. M-T1 also requests the first transition slice.
Ordinary within-segment backsteps continue to use the next local lead.

On the changing-covariance baseline, the maximum smoothed covariance errors were
`0.007334` for M-T0 and `0.013821` for M-T1; adjacent covariance errors were
`0.010388` and `0.019834`. Mean, innovation-scatter and observation-residual
checks also failed. The corrected changing-path state and residual comparisons
are all below `1.80e-10`, against their `1e-8` tolerance. Prefix filtering and
prediction were already correct and their numerical results remain unchanged.

The dense fixture supplies fixed forecast transition matrices and changing
covariances. It therefore directly witnesses the covariance indexing correction;
the matching time-varying transition-cube index follows the same forward/backward
identity. The existing separate recursive fixture
[run_exdqlm_keep_kalman_fixture.R](../../repro/audits/run_exdqlm_keep_kalman_fixture.R)
uses nonconstant transition cubes. Its boundary reference previously repeated
the incorrect later-slice convention. That reference now uses the first
next-segment G/W slices, with a local explanation. This source correction is not
an additional executed test; a separate ledger receipt is required to claim the
updated recursive fixture passed. The dense reference remains the independent
mathematical basis for the correction.

## Complete innovation second moments

Write `A = G P`, smoothed means as `m_t`, marginal covariances as `S_t`, and
`L_t = Cov(x_t, x_(t+1) | data) = B_t S_(t+1)`. The expected innovation outer
product is

`D_t = S_(t+1) + A S_t A' - A L_t - L_t' A'`
`      + (m_(t+1) - A m_t)(m_(t+1) - A m_t)'`.

Both cross terms, the smoothed previous covariance, and the updated smoothed
mean are needed. The old forecast objective used a filtered prediction
covariance in place of the complete expression and used a stale local mean
after committing the smoothed mean. The correction refreshes that local mean
and evaluates the displayed identity at both ordinary backsteps and segment
carries, with the correct head/tail projection for M-T1.

Even with constant forecast covariance, the baseline objective quadratic
disagreed with the dense posterior innovation scatter by `0.210458` for M-T0
and `0.290287` for M-T1. Corrected discrepancies are `3.309e-11` and
`6.152e-11`, below `1e-8`. State filtering and the declared covariance update
schedule were not redesigned to repair this objective calculation.

## Forecast covariance convention

The native state pass uses the supplied covariance mean in `P + W`. Its
forecast objective uses inverse-Wishart expected precision and expected log
determinant computed from that mean. For dimension `d`, the checked convention
is `nu = d + 1 + epsilon`, scale matrix `epsilon*W`, and
`E[W^(-1)] = (nu/epsilon)*W^(-1)`. The log-determinant reference uses the
corresponding digamma identity.

Changing epsilon from 5 to 37 with the same fixed covariance matrices changes
none of the returned state means or covariances in either corrected route. The
independent precision/log-determinant comparisons have error below `1.405e-10`
on these well-conditioned fixtures. All 12 forecast innovation terms are
included in the objective contrast. The returned versus independently evaluated
contrast errors are `8.227e-10` for M-T0 and `1.528e-9` for M-T1. The separate
quadratic check above ensures this is not merely agreement after conditioning
on incorrect native operands.

These results verify the implemented plug-in state pass and its selected
inverse-Wishart objective contrast. They do not derive a single unrestricted
variational covariance factor for the entire adaptive procedure or certify an
absolute evidence lower bound. That distinction is retained in
[quantile_theory.tex](quantile_theory.tex).

## Provenance and replacement implications

The unchanged U source hash is
`7163c18f38b639e769ee1bcde7947e072397a09ca4da5d0ff078ee144dda0699`.
The archived and corrected M-T0 hashes are
`f665da438745b4bdb0fb974a93b4bbbc18fb8d0598ad540ab9f426ae964ca227` and
`3ba879736c7cee84c2ffa98c3400a08dab84d2923b7ae5a438a7bb49fe3e000a`.
The corresponding M-T1 hashes are
`5e978aee68a5eb39ffd628a115403e920e060d48c5fb6687f3d7a7d35e1db984` and
`cc80faacf2509b0ff61bce52f65ae3759cc51d095f55f1664bf9fb73dfc7f871`.
The external `native/baseline_sources/correction_source_receipt.json` records the
archived files and scoped modifications. Earlier failed harness attempts remain
in the ledger; their R metadata serialization and dropped singleton array
dimensions were reference-harness problems, not additional production findings.

The conditional state correction can change attained multivariate factors when
the evolution covariance varies across the affected boundary. The objective
correction can change stopping decisions even if a particular coordinate
sequence is otherwise unchanged. Historical exposure requires the actual native
source identity and branch, not only a current-source reproducer or declared Git
commit. Historical dirty sources and absolute compile paths limit attribution.
No historical result was overwritten or reassigned by these component suites.

The supported audit adapter pins compilation to the isolated worktree. Future
production executions must likewise resolve the corrected native files from the
intended checkout; an absolute path to another checkout would bypass the
correction. Shared conditional-kernel passes do not establish all seven
probability-specific coordinate updates, draw independence, saved-factor
consistency, full-loop convergence, unknown-covariance posterior accuracy or
predictive calibration. Those conclusions require their separate evidence.
