# Half-order GIG tail calculation findings, 2026-12-06

The actual U and M-T0 helpers formed an unscaled exponential integral and an exponential separately. At sufficiently large arguments this lost finite log-moment corrections and could produce nonfinite entropy. M-T0 then replaced a nonfinite total entropy with zero. M-T1 used the leading large-argument approximation instead. These are numerical evaluations of the same half-order GIG target; the correction preserves its first and inverse moment formulas and the existing parameter/moment guards.

For `V ~ GIG(lambda=1/2, chi, psi)`, put `x=sqrt(chi*psi)` and `eta=sqrt(chi/psi)`. The needed order derivative is

```
D(x) = exp(2*x) E1(2*x) = integral_0^Inf exp(-t)/(2*x+t) dt
E[log V] = log(eta) + D(x)
H(V) = 0.5 * [1 + log(2*pi) + log(chi) - log(psi) - log(x) + D(x)]
```

The three routes now evaluate `D` with the installed, supported `expint::expint_E1(2*x, scale=TRUE)` API. Active log moments use that ratio directly and subtract logarithms instead of taking a logarithm of a potentially overflowing ratio. Entropy uses the displayed expression, avoiding cancellation between separately evaluated `+x` and `-x`. The retained `Kprime` API may still underflow when its unscaled value is unrepresentable; active log moments and entropy do not divide that value by an underflowing Bessel function.

The [baseline receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/gig_extremes_baseline/gig_extremes_summary.json) records **56 passes and 24 failures** on 80 rows: 72 actual lexical-helper cases and eight installed-API checks. The helper cases cover all three routes, `x = 0.01, 1, 20, 50, 51, 350, 750, 1500`, and `eta = 0.02, 1, 35`. U fails the log/entropy checks at 750 and 1500 with nonfinite values. M-T0 fails there with nonfinite raw entropy and incorrect finite active summaries; an active entropy error reaches about 6.15 nats on this fixture. M-T1 fails at 51, 350, 750, and 1500 because of its approximation: at 51 the log-moment error is approximately `9.43e-5`, with half that entropy error. The tested first and inverse moments remain correct in these failing cases.

The [corrected receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/gig_extremes_corrected/gig_extremes_summary.json) records **100 passes, zero failures, and zero inconclusive rows**. It retains the original 80 paired rows and adds 20 rows at `x=400,600`, where separate evaluation can lose the exponential-integral correction before the Bessel denominator vanishes. The largest observed helper-versus-reference error is `8.88e-16`; the scaled API differs from the independent positive integral by at most `4.44e-16` on this grid. These are observed discrepancies, not a uniform mathematical error bound. The stated helper gate is `1e-8`, and the separate installed-API gate is `1e-10`.

The independent reference does not call the scaled API. It integrates the positive integral for `D` and separately normalizes the GIG density in the concentration-scaled log coordinate `w=sqrt(x)*(log(v)-log(eta))`. The two routes agree in the log moment and entropy to at most `2.22e-15` on the tested grid. Changing integration width and tolerance changes those quantities by at most `1.78e-15`; the largest reported normalized GIG integration-error estimate is `1.39e-12`. The recorded estimates and refinements qualify numerical reference precision; they do not establish a rigorous bound over every positive parameter pair.

The exact before-source hashes, archives, correction-only patch, and after-source hashes are retained in [the correction record](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/source_corrections/gig_scaled_E1_baseline/correction_record.json). The explicit lexical extraction and earlier regression dependency lists now retain the ratio helper for all routes. The extreme suite executes those actual selected lexical definitions without fitting a model or initializing a native driver.

An error in `D` alone cancels algebraically in the combined latent contribution `H(V)-0.5*E[log V]` when both summaries use the same correction consistently. Separate log-moment and entropy errors therefore do not automatically imply an equal objective error. Nonfinite-to-zero fallback can break that cancellation. The read-only [retained-fit diagnostic](../../scripts/run_quantile_audit_gig_retained.R) measures these three quantities separately from already saved first/inverse moments, and excludes floor-valued or ill-conditioned reconstructions. Such a measurement concerns the saved latent contribution, not a full independent ELBO or full-joint posterior reference. Fresh native fits and downstream checks have separate receipts because the corrected objective calculation can affect stopping.

**Retained terminal factors do not show a tail error.** The [read-only retained-capture receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/gig_retained_baseline/gig_retained_summary.json) contains 27 measurements and zero inconclusive rows for the pre-correction R1/R2/R3 policy fits. Each final factor has 196 valid reconstructed coordinates, with no excluded floors or ill-conditioned inversions. The largest final `x` is only 4.1014, and no final coordinate exceeds either diagnostic threshold 350 or 709. The table gives aggregate stored-minus-reference values; displayed zeros are observed floating-point results, not exact-error guarantees.

| Retained case | Iterations | Maximum final x | Elog sum difference | Entropy sum difference | Difference in H-0.5 Elog |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 | 100 | 2.48882 | `0` | `0` | `0` |
| R2 | 220 | 1.87872 | `-2.84e-14` | `0` | `1.42e-14` |
| R3 | 100 | 4.10143 | `4.97e-14` | `5.33e-14` | `2.84e-14` |

The warnings that motivated the tail grid therefore concern earlier states of these runs, not their retained terminal factors. These captures do not preserve the full sequence of latent parameters and entropy contributions, so the diagnostic does not quantify an earlier objective error, its effect on stopping, or any historical fit impact. The isolated baseline grid establishes the numerical failure and the corrected grid verifies its replacement; the terminal-factor measurement prevents an unsupported claim that these three final factors had corrupted log moments or entropy.
