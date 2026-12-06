# Corrected Gaussian full-history replacement campaign

Authorized 2026-12-05. This extends the completed bounded audit; it does not reuse
the diagnostic experiment's 2010 start or its alternative statistical settings.

## Scope and fixed comparison

Replace N-U-T1, N-M-T0 and N-M-T1 at five article origins, for 15 new fits. The
univariate model uses conjugate normal–inverse-gamma filtering and integrated
Student-t prediction. The two multivariate models use the corrected variational
implementation. Historical transfer is retained in both multivariate models;
T0 removes the transfer block only during the forecast window.

| Origin | First historical day | Historical rows | Verification end |
|---|---|---:|---|
| 2021-01-23 | 1987-05-29 | 12294 | 2021-02-20 |
| 2021-11-12 | 1987-05-29 | 12587 | 2021-12-10 |
| 2021-12-21 | 1987-05-29 | 12626 | 2022-01-18 |
| 2022-05-11 | 1987-05-29 | 12767 | 2022-06-08 |
| 2022-12-25 | 1987-05-29 | 12995 | 2023-01-22 |

Current authorities are the 45 rows in the article repository's
`artifacts/he2_publication_freeze/he2_bayesian_publication_manifest.csv`.
Preserve the recorded per-Gaussian effective priors, discounts, seasonality,
transfer settings and cutoff-specific prepared inputs. Resolve sample-size
dependent defaults explicitly. Changes to numerical iteration budgets and
forecast Monte Carlo counts are recorded separately from statistical settings.
Quantile rows and external ensembles remain fixed in this campaign.

## Stages and acceptance

1. **Freeze historical evidence.** Record the current article commit and source
   manifest, all selected configurations and inputs, and existing output hashes.
   The 15 old run roots remain intact. Full historical `.RData` fits have already
   been removed by the old workflow; do not pretend their small prediction
   caches are recoverable full posteriors.
2. **Prepare corrected execution.** Use a committed corrected worktree and new
   campaign identifiers; require the pinned source and configuration hashes at
   each launch. Cold starts only, no stale-output skipping, no automatic suffix
   on collision, and no overwriting previous campaigns.
3. **Validate loaded inputs.** `scripts/validate_gaussian_refit_inputs.R` compares
   all nine authorities' snapshots per origin and the actual Gaussian input
   constructors against the multivariate quantile construction. Require matching
   dates, 12 ordered covariates, response values and historical-SD-scaled designs.
   Record byte hashes; numerical tolerance `1e-12` accommodates CSV roundoff.
   Retain the established initial-lag fill convention. NWS has seven members for
   eight days; GloFAS has 51 for 28 days. Preserve each model's intended likelihood
   representation. Separately freeze a complete gauge verification series through
   each origin plus 28 days and exercise the actual postprocessing truth resolver:
   a historical cache ending at the origin is sufficient for fitting but cannot
   supply the forecast scoring observations.
4. **Separate predictive sampling and retain fits.** Keep historical plotting
   sample counts modest. Generate 4096 forecast-only draws with explicit scale,
   method, sample count and random seed. NU uses its integrated Student-t;
   multivariate models use full gauge projections and saved variational factors.
   Explicitly bypass old caches when resampling. Disable cleanup both after post
   and on failure; test the added controls before launching full fits.
5. **Pilot the longest history.** Run the three December 25, 2022 fits serially
   with one numerical-library thread each. Require all workflow stages, finite
   moments, valid covariance matrices, correct scale/loadings, full data and
   forecast dates. Multivariate fits must satisfy their recorded stopping rule
   and a final undamped factor-update residual below `0.001`; hitting the
   iteration limit is not acceptance. Check observed memory, time and disk use.
   Accepted pilot fits are final campaign cells, not disposable duplicate fits.
6. **Complete remaining fits.** Run the remaining 12 cells with at most three
   workers, subject to measured memory and at least 20 GiB free disk. A durable
   controller records process ownership, per-run logs, resource usage, status
   and failures. Resume only from verified matching evidence. Do not stop or
   modify unrelated research processes. Failures remain visible and retained.
7. **Regenerate comparisons.** Export full saved factors and portable forecast
   distributions, score both 8/28-day windows and both reported response scales,
   rebuild quantile-grid and empirical-distribution scores plus interval
   diagnostics. Check Monte Carlo sensitivity by resampling the saved fitted
   distribution, without refitting. Preserve quantile/external inputs and rows.
8. **Promote as a complete set.** Import exactly 15 accepted replacements into
   an isolated article branch, update every dependent comparison dataset, table,
   figure and quantitative statement, and compile/validate the article. Preserve
   historical archives and provide a complete new authority record. Archive full
   fits with hashes and pointers before publication packaging; retain rollback.
   Merge only validated source and article changes, incorporating any intervening
   remote/Overleaf changes without overwriting them.

## Runtime and reproducibility

Campaign root:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01`.

Code base: audit branch `audit/model-theory-20261205`, starting at `6d662eb`;
the final preparation commit is pinned by the controller after added controls
pass their focused tests. Article staging branch:
`audit/gaussian-article-refit-20261205`.

The bounded audit's 659 assertions and experiments establish the identities
described in `execution_summary.md`. They do not prove full dynamic posterior
accuracy, guarantee improved scores, or replace this campaign's numerical
acceptance. The multivariate objective remains an identified partial proxy.

Changes from the proposed plan are limited to justified production details:
pilot the longest cutoff rather than performing duplicate early/late pilots;
separate forecast samples from expensive historical samples; retain new full
fits through all validation; and preserve the old result directories rather
than deleting comparison evidence.

Execution state, exact commands, completion evidence and any further deviations
belong in the campaign control records and final closeout document.
