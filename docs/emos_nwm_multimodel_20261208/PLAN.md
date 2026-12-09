# NWM and multimodel EMOS comparison

This addition evaluates two new statistical forecasting references against the
existing five-origin Corrected-3 results. It does not replace the nine Bayesian
fits, the 140 GloFAS EMOS fits, or the ongoing weather-input investigation.
The user explicitly authorized the comparison and its publication, and chose
to match the current article inputs while documenting their preprocessing.

## Fixed scientific decisions

Use the same five origins: 23 January, 12 November and 21 December 2021;
11 May and 25 December 2022. EMOS-NWM and EMOS-MULTI support leads 1--8.
Keep the existing 28-day comparisons for the methods that supply 28 days;
neither persistence nor removal of a product extends the new methods.

Let the predictive distribution for transformed discharge be a normal law
truncated below zero. For one product, its pre-truncation parameters are
`mu=a+b*m`, `variance=c+d*v`. For the two products they are
`mu=a+b_G*m_G+b_N*m_N` and `variance=c+d_G*v_G+d_N*v_N`.
Here `m` and `v` are each product's separate transformed-member mean and
unbiased sample variance. Mean and spread slopes are nonnegative; `c>0`.
These are regression coefficients, not mixture probabilities. Product moments
avoid giving the 51-member GloFAS ensemble an automatic count advantage over
the seven-member NWM ensemble. Hemri et al. (2015) motivates hydrological
multimodel EMOS, but its published spread specification is not represented as
identical to this product-specific variance extension.

For every origin and lead, train using the preceding 365 issue days, issues
strictly earlier than the origin, and target observations through the origin.
Require at least 100 eligible cases. NWM cases must match the evaluated
operational version; multimodel cases must match both version families and
share issue date, target date and lead. Missing issuances/members are excluded
with recorded reasons. They are not filled from another issue. The NWM v2.1
transition is 20 April 2021 at 12 UTC; the GloFAS v3.1 transition is 26 May 2021.
These dates agree with the official NWS and ECMWF release notices.

Parameters minimize analytic truncated-normal CRPS. Retain deterministic
multistart optimization, numerical scaling, projected-gradient checks and
boundary diagnostics. Multimodel starts include single-product reductions.
Use only training behavior to diagnose numerical problems; evaluation outcomes
cannot select the preprocessing, bounds, starting solution or model specification.

## Input qualification and the owner's decision

The source is the pinned local issued-forecast dictionary
`data/recovery_bootstrap/muscat_backup_20260406/results.pkl`, 166,592,726 bytes,
SHA256 `34bf8c085190afcde6afd71a70f2644eb904f923a42d48f624cf86b94159b947`.
It matches the quoted Muscat backup and contains 1,832,084 scalar records.
The operational extraction point is reach 17684066; the different retrospective
reach identifier must not be substituted. The source cycles for these five
origins are 12 UTC and the seven members extend through 240 h for the control
and 204 h for perturbed members.

All 280 current article NWM member values reproduce under the existing
date-only lead indexing and transformed daily averaging. Correct actual-cycle
UTC indexing and arithmetic averaging give different inputs. The eighth
date-only group has partial temporal coverage for perturbed members.
The user selected: **match current article inputs and document preprocessing**.
This is a controlled comparison with the saved Bayesian forecasts, not adoption
of that convention for the future UTC study.

The feature builder must declare the exact transformation, inversion, lead-day
sets, source cycle and actual bin counts. Partial bins are permitted only by the
explicit reference policy. It must retain all seven members, reproduce the
five frozen reference CSVs within `1e-10` cubic metres per second, exhaust the
restricted scalar parser, reject duplicate coordinates/nonfinite values and
verify the source hash before and after extraction. New actual-UTC extraction
must separately require complete temporal support and cannot be silently used
as the existing article input.

## Execution and publication stages

1. Preserve both Git repositories, current authority, article text, figures and
   user-owned files. Use isolated workflow/article branches and a fresh runtime.
2. Qualify the archive, point identity, all five forecast matrices and training
   availability. Save compact daily features and eligibility records.
3. Test the four- and six-parameter models against independent score arithmetic,
   single-product reductions, constant/spread-zero cases, temporal/version
   exclusions and future-outcome perturbations. Freeze source/configuration.
4. Fit 40 NWM and 40 multimodel distributions. Monitor counts, errors, objectives
   and diagnostic acceptance. Keep only parameter, training, attempt, quantile
   and score artifacts needed for deterministic reproduction.
5. Freeze forecasts before scoring. Compute the established quantile-grid CRPS,
   matched-case CRPSS, exact empirical score, discharge-scale scores, seven
   quantile losses, strict/weak reliability and central 95% interval coverage,
   width and score. Report lead and calendar-season breakdowns descriptively;
   the five origins do not become an expanded-origin experiment.
6. Preserve every existing method row. Add the new methods and supported
   horizons in a successor publication authority whose parent is the complete
   Gaussian revision. Parent numerical and Monte Carlo evidence remains checked.
   Preserve prior presentation snapshots; do not rewrite old reviewed bundles.
7. Generate comparable main/appendix tables and reliability graphics. Keep the
   existing 28-day quantile table and add an explicitly eight-day comparison.
   Define both EMOS models and preprocessing in self-contained statistical
   language, and update all performance claims from verified results.
8. Reproduce scores from compact saved grids, validate inherited rows and
   checksums, compile the complete article and appendices, inspect changed
   displays, run the live Overleaf ancestry check, then commit/push/merge both
   repositories normally. Preserve unrelated changes and Corrected-2.

The canonical runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/emos_nwm_multimodel_20261208_r01`.
The separately retained first alignment preflight is under
`emos_comparison_20261208_r01/nwm_preflight`; bind it without moving its evidence.
Use at most two fitting workers, one numerical-library thread per worker,
less than 2 GiB of new retained output and a 20 GiB free-space reserve.
No new historical download or full Bayesian refit is included.

## Primary references

- [Hemri et al. (2015)](https://doi.org/10.1002/2014WR016473).
- [NWS NWM v2.1 implementation notice](https://www.weather.gov/media/notification/pdf2/scn20-119nwm_v2.1_aad.pdf).
- [ECMWF GloFAS v3.1 release](https://confluence.ecmwf.int/spaces/CEMS/pages/265028625/GloFAS%2Bv3.1).
