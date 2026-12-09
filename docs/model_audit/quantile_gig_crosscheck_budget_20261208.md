# Conditional GIG crosscheck budget — 8 December 2026

## Diagnosis from the actual failed coordinate

The complete-data median `exAL-M-T0` probe failed at its first GloFAS
scale–skewness update. The effective observation count was 1,476: 48 historical
rows and `28 * 51` issued ensemble rows. All three history-only initialization
factors had already passed their numerical integration checks at order 16.
The failure was therefore neither missing-input routing nor failure of the
initial prior normalization.

The retained argument capture establishes that orders 8, 16, 32, 64 and 128
and tolerance `1e-7` reached the actual factor engine. Its global moments had
stabilized by order 32. The remaining rejection came from inconsistent
numerical requirements at two levels:

1. `qsc_gig()` allowed the scaled-Bessel log normalizer when its disagreement
   with the independently centered integral was below
   `max(10 * rel.tol, 64 * machine_epsilon * abs(log_mass))`.
2. `qsc_update()` required the maximum disagreement of the **selected**
   conditional backend with that centered calculation to be at most the
   absolute outer tolerance, `1e-7`.

Near the native gamma-support endpoints, conditional log masses had magnitude
approximately `1e8`–`1e9`. The first allowance could exceed the second. Increasing
the gamma-quadrature order introduced more extreme tail nodes and enlarged the
maximum disagreement, even while the integrated moments remained stable.

| Original order | Nodes | Global refinement error | Maximum conditional integration error | Maximum selected-backend log-mass disagreement |
|---:|---:|---:|---:|---:|
| 16 | 352 | `4.23e-6` | `3.78e-12` | `5.96e-8` |
| 32 | 704 | `3.46e-10` | `3.78e-12` | `2.38e-7` |
| 64 | 1,408 | `9.06e-10` | `3.78e-12` | `5.96e-7` |
| 128 | 2,816 | `9.84e-11` | `3.78e-12` | `7.15e-7` |

At order 128, the seven nodes exceeding `1e-7` had numerical posterior weights
of zero. This explained the stable integrated moments. It was **not** used to
discard nodes, grant an exception, or weaken the existing acceptance rule.

## Pointed correction

`qsc_gig()` now accepts an optional `absolute_crosscheck_tolerance`.
`qsc_update()` passes its unchanged outer tolerance to that argument. If the
scaled-Bessel calculation fails either its original check or the explicit
absolute agreement budget, the code selects the existing centered log-sigma
integration and its corresponding moments.

Both backends evaluate the same generalized inverse Gaussian conditional law,

\[
q(\sigma\mid\gamma) \propto
\sigma^{\nu-1}\exp\{-\tfrac12(\chi/\sigma+\psi\sigma)\},\qquad \sigma>0.
\]

This correction changes numerical backend selection. It changes no sufficient
statistic, prior, native support, variational family or target tolerance. All
positive quadrature nodes remain present. There is no unconverged-factor
override. When the optional argument is absent, the previous public
`qsc_gig()` behavior remains unchanged.

The agreement budget concerns comparison with the centered numerical reference;
it is not a claim of absolute ground-truth log-mass accuracy beyond floating
point precision. Stable conditional integration error, outer refinement and
integrated moment checks remain separate requirements. Conditional algebraic
entropy identities can suffer cancellation at extreme tail nodes; those
diagnostics remain reported rather than being relabelled as accurate to `1e-7`.

## Verification

The exact captured failed `qfe_update()` arguments were replayed once with the
correction. The factor passed the original strict gate at order 32 with 704
nodes:

- Maximum outer refinement error: `3.46e-10`.
- Maximum conditional integration error: `3.78e-12`.
- Maximum selected-backend log-mass disagreement: `2.98e-8`.
- One additional centered-backend selection; no removed node.
- Maximum scaled moment difference from the retained old order-128 diagnostic:
  `4.02e-12`.
- Log-normalizer difference: `-9.09e-13`.
- Prior parameters and both integration and prior support remained identical.

The old order-128 object was used only as a diagnostic reference for numerical
differences. It was never adapted or committed as an accepted inference factor.
The corrected replay took 7.50 s wall time, including startup and writing its
report, with peak resident memory 98,712 KiB. This is a single-factor resource
measurement, not a full-model timing comparison.

The isolated evidence is stored under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01/`:

```text
quantile_factor_math_review.r01.json
quantile_absolute_budget_verification.r01.json
quantile_absolute_budget_resources.r01.txt
quantile_failed_coordinate_corrected.rds
qsc_before_absolute_budget.R
verify_factor_absolute_budget.R
quantile/runs/exAL_M_T0_factor_diagnostic_r02/
    failed_factor_coordinate_arguments.rds
    unconverged_factor_diagnostic.rds
```

The regression tests in
`tests/testthat/test_quantile_gig_absolute_budget.R` cover invalid controls,
unchanged well-conditioned and inverse-gamma results, the actual problematic
large-log-mass node, and the frozen seven sufficient statistics from the failed
coordinate. They verify normalization, retained nodes, strict acceptance and
agreement with the former high-order moments. Complete model probes and the
seven-probability fitting campaign remain separately reported; this numerical
factor check does not establish CAVI convergence or forecast calibration.

The four new regression blocks passed 41 expectations without failures or
skips (`quantile_absolute_budget_tests.r01.xml`). Three affected existing test
files also passed: component/RNG contracts, quadrature-frame representation,
and validated-term equivalence. Their final report,
`quantile_math_regression.r02.xml`, records 85 expectations in ten distinct test
blocks, with no failures or skips; the command took 11.00 s wall time and
137,088 KiB peak resident memory. That command explicitly set
`QUANTILE_OPTIMIZATION_SOURCE_ROOT` to the worktree. An earlier attempt missing
that required environment setting failed during test-file sourcing and is
preserved separately; it exercised no numerical test.
