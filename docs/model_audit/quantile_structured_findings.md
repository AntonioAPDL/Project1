# Structured scale–skewness candidate: isolated findings

> Later preparation checkpoint, 6 December 2026: these are the original isolated
> candidate findings. Subsequent actual-driver integration is documented in the
> [preparation report](quantile_preparation_report.md). Statements below that
> describe integration as future work refer to the earlier checkpoint.

The audit-only `qsc_*` candidate accurately evaluates the frozen variational block `q(gamma) q(sigma | gamma)` for this project's **original `v` augmentation** on the cases tested. The current basic suite passed 53 checks, the joint/quadrature/consumer suite passed 17, and all seven attained synthetic blocks produced converged, measured factors. The combined near-boundary/high-order stress suite also passed all seven rows (manifest plus six conditionals). These four current suites recorded no warnings, failures or inconclusive rows.

This is component evidence for a possible replacement of the **scale–skewness update**. It is not a production implementation, a full-model refit, a comparison with a full posterior, or evidence of improved forecast calibration. The current U–T1, M–T0 and M–T1 monoliths retain their Laplace–Delta (LD) scale–skewness factors. The [derivation and adoption gates](quantile_structured_update.md), [standalone mathematical derivation](quantile_structured_update.tex), [candidate module](../../R/model_audit/quantile_structured_candidate.R) and [test harness](../../scripts/run_quantile_audit_structured.R) define the separate candidate scope.

## Evidence identities and numerical gates

The basic, quadrature and attained suites used module SHA256 `def324455ccd8bea01d6617593278d14a510cdb405f179961b3e6580f4118cd1` and harness SHA256 `128a9c114e1172576b5b251e23f5a06394bfec14e1f5b99042d6d4317c0a3269`. The subsequent harness-only extension, SHA256 `b2a9fb12a738d9d97e1d4d911e15a0c7c2927642d00cfa311755a464ab4621c5`, adds `--suite stress`; the completed basic, quadrature and attained suite bodies were left unchanged. The stress suite used that extended harness and the same candidate module. Each JSON manifest also retains the actual monolith and independent-reference hashes. The exact earlier harness is archived externally as [harness_before_stress.R](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/structured_source_corrections/harness_before_stress.R); its verified SHA256 is exactly the earlier `128a9c...` identity above, reconstructed solely by reversing the CLI/switch/new stress function extension.

| Evidence | JSON record | SHA256 |
| --- | --- | --- |
| basic (current, repeat) | [structured_basic_r02](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/structured_basic_r02/structured_basic_summary.json) | `b117916c65eb868077972a257b4774701ac62cfc022b9108ed0d29c5c0c7685c` |
| joint quadrature and consumers | [structured_quadrature](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/structured_quadrature/structured_quadrature_summary.json) | `3b42391ed7c75a203dbe7a83684aff9cc9ec595a25b6105934893802f83e3479` |
| attained frozen blocks | [structured_attained](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/structured_attained/structured_attained_summary.json) | `224c28427a9d6352b7980cb3d1df0fec90580ecf946045c385fda74250365125` |
| near-boundary/high-order conditionals | [structured_stress](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/structured_stress/structured_stress_summary.json) | `2ccbb40249d2c214615a2e99e4d6e94236296911054cb9b3e8623ebe3c6a1ba8` |

The joint candidate uses a predeclared refinement tolerance of `1e-8`; the primary conditional/joint comparison gate is `2e-7` after scaling by `1+abs(reference)`. Independent quadrature/width refinement must be at most `1e-9` to resolve a comparison; otherwise the row is inconclusive. Kernel and selected exact caller-expression comparisons use tighter declared tolerances. Integrator error estimates and finite-grid refinements are retained as numerical diagnostics, not uniform analytic error bounds. The attained rows are **measurements**, not seven passes asserting agreement between different variational families.

## What has been established

1. **The expected kernel matches the actual source.** Thirty-five cases cover all seven article probabilities, U history, and both M routes with history-only and history-plus-member blocks. At three transformed coordinate probes per case, the original-`v` candidate kernel plus exactly one actual coordinate Jacobian agrees with the lexically extracted source target to a maximum absolute error of `2.49e-14`. Unequal member blocks, nonzero state variance, fixed priors and source-specific count/statistics are included. The shape is `alpha=a0+3*N/2`; it is not the marginal AL shape.
2. **Scale conditionals have independent numerical support.** Exact inverse-gamma cases, both gamma branches, and aggregated synthetic counts `N=48,1000,13000` agree with separately normalized log-scale integration. The maximum scaled error among the nine current high-order cases is `3.87e-12`. A separate `nu=-0.6, chi=2, psi=1e-80` case checks log mass and first/inverse/second moments against finite Bessel normalizer ratios; its maximum error is `5.68e-14`. Its positive-power numerator masses are centered separately, so this reference does not reuse the base-density window that could miss them. Tiny positive `psi` remains GIG; only `psi=0` selects the exact IG branch. The additional six stress conditionals combine `N=13000` with `p=.05,.50,.95` and gamma at `0.99` times each negative/positive support endpoint. Log mass, all scale moments and entropy agree with the independent reference with a maximum scaled/absolute error of `1.94e-14`; maximum width-refinement error is `1.71e-15`. This weighted sufficient-statistic stress takes no full-history fit and does not test gamma integration or predictive tail calibration.
3. **One common factor supplies the coupled moments.** All seven target probabilities pass comparison with the existing independently coded collapsed reference. The largest scaled mean/log-normalizer discrepancy is `2.28e-15`; the gamma-refinement discrepancies are below `3.32e-15`. Separate two-dimensional references at `p=.2` and `.8` check every legacy mixed/log/prior field and joint entropy, with maximum scaled errors `1.14e-15` and `2.05e-15`. Deliberately omitting the gamma-dependent scale normalizer substantially changes the distribution; replacing mixed expectations by products of separate means also gives observable discrepancies. These negative controls demonstrate why the coupled representation is required.
4. **Selected actual consumers accept the candidate fields.** Extracted TN and GIG latent updates in all three routes agree with independent density integrations to `1.78e-15` on the declared fixture. Actual asymmetric M main-loop and seed pseudodata expressions use the correct source row `j+1` and agree with independently reconstructed values to `1.11e-16`. The adapter preserves all six coupled coefficients, log expectations, expected priors and joint entropy; it does not supply a Gaussian covariance or overwrite them through an LD recomputation. These are selected isolated consumers, not an integrated driver commit.
5. **Controls fail safely.** The harness checks missing/duplicate Jacobians, incoherent aggregate Gram statistics, unconverged-factor adaptation, conditional variance diagnostics, and incorrect removal of the shape-dependent scale mass. Default adaptation rejects an unconverged factor; an explicit exploratory override stays labeled inconclusive. Positive quadrature weights generate nonnegative normalized weights, with numerical zero allowed for negligible mass. No failed-node deletion, Bessel floor or small-positive-`psi` IG substitution is used.

The first basic run, retained in `structured_basic`, passed its declared gates but exposed an absolute entropy discrepancy of approximately `8.30e-7` in the `N=13000, gamma=0` IG case. The candidate was then improved before the current repeat: the first/inverse/second IG moments use rational formulas, IG entropy uses its closed expression, and positive-`psi` entropy uses the directly normalized log-scale density rather than cancellation of large terms. Separately centered power masses use centered anchor differences. The repeat above supersedes the initial candidate for current numerical conclusions; the original evidence remains available. This numerical improvement did not alter the production monoliths.

## Seven attained synthetic source blocks

These blocks come from hash-verified actual-source **48-row synthetic median (`p=.5`) audit captures**. M sources 2–3 also contain their own member/lead contributions, giving the larger `N` values below. All state and latent factors and priors were held fixed while the new scale–skewness factor was calculated. The old Gaussian was independently integrated to separate its actual moments from the saved Delta summaries.

| Route/source | Augmented count `N` | Saved LD `E[sigma]` | Integrated attained Gaussian `E[sigma]` | Structured `E[sigma]` | Minimum structured coefficient-Gram eigenvalue |
| --- | ---: | ---: | ---: | ---: | ---: |
| U–T1, source 1 | 48 | 0.028649299 | 0.028649950 | 0.028692900 | 1.102e-06 |
| M–T0, source 1 | 48 | 0.026929649 | 0.026930261 | 0.026966411 | 8.804e-07 |
| M–T0, source 2 | 84 | 0.027821528 | 0.027821742 | 0.027865318 | 1.054e-06 |
| M–T0, source 3 | 64 | 0.030443236 | 0.030443632 | 0.030488263 | 1.050e-06 |
| M–T1, source 1 | 48 | 0.026871179 | 0.026871179 | 0.026907569 | 8.901e-07 |
| M–T1, source 2 | 84 | 0.027761409 | 0.027761409 | 0.027803991 | 1.007e-06 |
| M–T1, source 3 | 64 | 0.030560937 | 0.030560937 | 0.030607229 | 1.108e-06 |

All seven structured coefficient-Gram matrices are positive definite on these fixtures; their smallest eigenvalues range from `8.80e-7` to `1.11e-6`. Every candidate reached its declared quadrature refinement gate. The structured scale means are about `0.134%–0.157%` larger than the integrated attained-Gaussian means here. The Gaussian-reference refinement is at most `1.42e-14`. These are descriptive differences under frozen inputs; neither their small size nor positive Gram matrices establish full-posterior equivalence or predictive superiority. The captured Gaussian is not asserted to optimize the exact simultaneous frozen tuple used for this calculation.

The declared prior bounds are approximately `(-1.087640920684, 1.087640920684)`. U retains its source's contracted factor bounds `(-1.077640920684, 1.077640920684)` while retaining the original prior normalization. M retains the declared prior/factor bounds. The candidate's more precise mathematical median support is approximately `(-1.087643042782, 1.087643042782)`. Every declared factor interval already lies within that precise support: **all seven recorded endpoint adjustments are exactly zero**. Thus the bounds are not silently treated as identical, and no measured difference in this table is caused by clipping an attained interval to the candidate's support.

## Next adoption pilot

The mathematical and selected-consumer evidence supports a small, explicitly separate integrated pilot. Full driver integration still requires the following work:

1. Add an opt-in candidate route with complete factor identities and fixed prior/support records. First use a bounded U median synthetic run, then asymmetric M blocks and tail probabilities. Verify that the proposed factor is actually committed and consumed on the next iteration, and that no LD refresh overwrites its mixed/log/prior/entropy fields.
2. Implement and test the whole factor lifecycle: initialization, holds, rollback, damping policy, sequence recording, save/reload and factor identity. Summary-only damping cannot stand in for a probability density. A hold or rollback must retain the complete factor/grid/support metadata.
3. Add a declared structured joint draw law and test its conditional/coupled moments with Monte Carlo uncertainty and quadrature/discretization error. The current adapter deliberately omits `E.theta`, `Hess.LD` and Gaussian seed arrays; it does not provide this draw engine. Match the post-refresh sampled factor to saved summaries and the intended state-draw law.
4. Connect compatible expected priors and joint entropy to objective/stopping consumers, and check committed-factor residuals. Then run small isolated end-to-end comparisons and prepare the separate substantive refit campaign.

Adopting the structured block would change inference for the three exAL variants:
five origins and seven probabilities give **105 exAL constituents**. Those fits
cannot be obtained by resynthesizing the existing predictive cubes. The broader
source-correction recommendation remains a consistent **210-constituent** AL/exAL
replacement set after the AL and transfer conventions are settled. Preserve the
current reference set throughout that campaign.

A successful frozen coordinate update does not settle other model-family conventions, state approximations, evolution-covariance treatment or full-joint approximation quality. No candidate adoption, article change or substantive refit has occurred in this extension.
