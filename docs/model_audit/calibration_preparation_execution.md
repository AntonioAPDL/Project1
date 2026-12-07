# Calibration preparation: implementation and qualification

7 December 2026. This implements the preparation part of the
[calibration plan](calibration_validation_plan.md), following its dependency
order. It does not run a parameter search, replace fits, or change the article.
The final [evidence index](calibration_preparation_release.json) records the
completed preparation; the separate
[input report](calibration_input_preparation.md) documents data assembly.

All **51 cutoff bundles** passed saved-file verification, and all **153
past-only feature designs** passed the full-calendar consumer check. The
additional weather retrieval completed 83,421 tasks with zero failures,
transferring 16.25 GB within the 40 GB cap. Its retained input runtime is about
608 MB, with existing parent sources referenced rather than copied. All 455
protected reference files retained their hashes, and the article checkout
remained clean at its original revision.

## Scope and current boundary

| Part | Implemented preparation | Remaining before an expensive campaign |
|---|---|---|
| Calendar and data | Strict 51-date registration, common 1993 history views, issued discharge members and GEFS physical ensemble means | Establish historical interval and publication-time evidence for each decision; data coverage alone is not evidence of historical availability |
| Predictors | Three declared precipitation/soil recipes, past-only scaling, explicit antecedent and initial-lag rules | Freeze transforms, lag convention and any history-to-decision bridge |
| Model inputs | Opt-in input branches for the nine Gaussian/AL/exAL variants; old branches remain the default | Production method/support qualification and agreed scientific controls |
| Controls and covariance | Requested/effective-control checks, explicit existing scale/skewness prior interfaces and small-matrix covariance interpretation checks | Select scientifically appropriate controls and prior rules for each family |
| Forecast output | Existing forecast helpers connected to lossless compact export and strict readback | Supply correctly projected forecast cubes from a qualified quantile producer |
| Scores and figures | Final predictive quantiles, WIS, finite-forecast CRPS, intervals and one common predictive figure format | Agree on the primary criterion, baseline conventions and numerical/practical tolerances |
| Selection | Explicit run lists, common origins and verification, calibration-role checks, lead-group objective and declared tie rules | Freeze candidate lists, diagnostic eligibility, retries and resource limits before using results |
| Storage and restart | Small forecast records without copying historical fit arrays | Qualify automatic forecast-focused saving/sampling in each producer; exact restart and unrestricted resynthesis remain unsupported |

The preparation does **not** make the old queue automatically save compact
outputs. In particular, the multivariate quantile saver still writes historical
state and latent arrays. The legacy univariate postprocessor uses historical
draws before generating forecasts, so simply removing those draws changes the
random-number sequence. The new finalizer accepts an already projected
forecast-only cube and preserves the existing synthesis. Replacing the old
save/sampling path requires the next focused producer qualification, after the
inference method is fixed. No inference loop, fitting update, sampling schedule,
structured-method support guard or broad cleanup policy was changed here.
Signed log1p-scale draws are synthesized before applying the explicitly
declared physical support policy. Intermediate anchors may consequently be
negative even when final discharge forecasts are nonnegative. The producer
must establish the fitted scale; it must not exponentiate a new log1p-scale
prediction merely because an older postprocessor expected a different internal
scale. The signed-draw path has its own six-variant helper-equivalence check.

## Inputs and numerical meaning

The calendar contains 47 regular origins spaced 15 days apart and four
off-grid illustrations. Their roles are fixed by date: 21 calibration,
three separation, 23 assessment and four illustration origins. Separation
dates are prepared as data; they do not imply three additional fits.

Each origin references version-matched history beginning on 1993-01-01 and
the actual issued product files. The discharge sources retain their different
member counts and horizons: 51 GloFAS members for 28 days, seven NWM members
for eight days. GEFS uses all 31 members. Daily physical precipitation is
aggregated before averaging members; soil moisture uses the declared daily
state statistic. Feature construction follows that physical averaging.
The original 28 views and four approved historical NWM exceptions are preserved.

The shared builder supports precipitation/soil, their three-day antecedent
precipitation mean, and an additional precipitation-by-soil interaction.
Antecedents exclude the current day. Scaling uses the consumed historical
prefix only. Missing dates or values, inconsistent member means, changed
source hashes, and undeclared lag rules fail explicitly. Neither fitting input
resolver opens verification observations. The full-calendar consumer check
uses `zero_before_start` only as an explicitly labelled diagnostic convention;
it does not select that rule for the scientific study.

Readiness and permission are separate. A declared decision must satisfy
interval and source-publication checks, including the known NWM/GloFAS issue
times on routes that consume them. Unknown timing evidence stays pending.
Data qualification never supplies fitting authorization. The input branches
also preserve the structured scale-factor production guard.

The covariance checks keep transfer persistence separate from state discounting.
They distinguish family-specific covariance constructions and the day-8/day-9
dimension change. They do not interpret epsilon as a count of daily observations
or promise good predictions from discounts close to one. Requested values and
values actually used by readers must agree or have an explicit accepted mapping.

The opt-in prior interfaces preserve the existing defaults. Gaussian
multivariate observation **variance** uses inverse-gamma shape/rate controls;
Gaussian univariate inference retains its existing degrees-of-freedom/scale
controls. AL/exAL observation **scale** uses the original inverse-gamma
mean/variance specification, with exAL skewness using the original truncated-t
location, scale and degrees of freedom. These are different quantities and
must not be transferred numerically between families. Explicit invalid or
ineffective requests fail; AL skewness remains fixed at zero. The interface
records requested and effective values; it does not choose new priors.

## Compact forecasts, scoring and selection

Each compact record contains one lossless float64 forecast matrix, final
predictive quantiles, provenance, numerical status and optional explicitly
supplied endpoint summaries. A separate manifest binds hashes, sizes and
capabilities. Export is followed by readback and score replay. Final raw-scale
quantiles use type-7 interpolation **after** inverse transformation. For
quantile synthesis, rearranged intermediate anchors have a separate field;
they are not used as final predictive quantiles. The adapters expose the other
intermediate curves in memory; the common finalizer retains the rearranged
anchor stage without claiming full resynthesis.

The seven probabilities are .05, .20, .35, .50, .65, .80 and .95. Their mean
quantile score is the specified WIS. Raw/log finite-empirical-distribution CRPS
and the older k/(m+1) score are saved under distinct estimator names. These
preparation choices do not change the article's reported scores. Predictive
figures use the same median and 90%/60% bands across all variants; external
observations are added only by an explicit aligned argument.

The ranker reads only an explicit candidate/run index. It rejects assessment
records and incomplete or unequal origin sets, checks identical verification
values and provenance at each origin, and preserves failed candidates as
ineligible instead of averaging an easier subset. Its proposed objective gives
equal total weight to days 1–8 and days 9–28. Practical and numerical tolerances
are separate required arguments; tied eligible candidates follow declared
complexity rank and candidate ID. No real candidate has been ranked here.
Numerical eligibility must come from route-specific diagnostics; a compact
record or low predictive score does not establish convergence.

## Qualification and reproducibility

The evidence index records exact test commands, source identities and results.
The final combined check passed **754 R expectations in 56 blocks, 23 Python
cases and five parsed-source default-equivalence checks**, with no failures,
warnings, errors or skipped checks. All 724 recorded source/configuration file
identities were unchanged during that qualification.
The initial combined attempt exposed a relative-path assumption in the prior
test. That assumption was corrected and the complete suite rerun; the failed
preliminary receipt remains alongside the successful `final_checks_r02` record.
The checks cover malformed or missing inputs, role swaps, failed catalogue
publication, declared/effective controls, model-construction dimensions,
forecast helper equivalence, raw/log transformations, final versus intermediate
quantiles, immutable readback, verification separation, failed candidate handling
and common predictive plots. They reuse unchanged earlier component evidence
instead of rerunning expensive model fits.

Three existing **48-row synthetic Gaussian fits** are also replayed through the
new finalizers. Their old receipt, fixture identity and saved payload hashes
are checked before use. Forecasts and scores reload identically. The retained
records are about 97–98% smaller than those benchmark payloads; this is not a
production storage estimate or a fitting speedup. The multivariate fixtures
remain iteration-capped diagnostics. The six AL/exAL finalizer paths use
controlled seven-anchor synthetic cubes; they are not six newly fitted models.

A measured feature-construction improvement removes repeated date formatting
and scalar lag lookups. All four tested historical/future feature matrices at
one 10,250-row real-data origin were bitwise identical to the preceding
implementation, and 36 synthetic combinations match an independent loop.
The antecedent feature stage took about 0.11–0.14 seconds instead of
4.0–4.35 seconds, a 96.8–97.2% reduction for that stage. This excludes input I/O
and does not estimate a model-fitting speedup.

Run from this checkout with the recorded R/Python environment:

```sh
python3 -m pytest tests/python/test_prepare_calibration_inputs.py tests/python/test_calibration_preparation_status.py -q
Rscript -e 'testthat::test_dir("tests/testthat", filter="^calibration_", stop_on_failure=TRUE, stop_on_warning=TRUE)'
Rscript -e 'for (f in c("input_contract", "gaussian_inputs", "quantile_inputs", "prior_controls")) testthat::test_file(paste0("tests/R/test_calibration_", f, ".R"), stop_on_failure=TRUE)'
Rscript tests/R/test_calibration_legacy_defaults.R
python3 scripts/qualify_calibration_preparation.py --output NEW_QUALIFICATION_DIRECTORY
```

The CLI help describes explicit export and plotting arguments:

```sh
Rscript scripts/export_calibration_compact.R --help
Rscript scripts/plot_calibration_compact.R --help
Rscript scripts/qualify_calibration_forecast_replay.R --help
Rscript scripts/qualify_calibration_input_consumers.R --help
python3 scripts/calibration_preparation_status.py --help
```

Use a fresh output directory/file for every qualification. Input, source and
verification references are strict by default. Preserve the frozen executing
checkout for a campaign: a later source edit intentionally causes a hash
mismatch. `verify_refs=FALSE` is an explicit diagnostic read, not a qualified
selection path. A future production release must retain its frozen source
checkout or existing source archive, without duplicating it for every fit.

The monitor reports cumulative metadata and payload charges, GEFS progress,
disk reserve, assembly status and optional protected-file checks. Retrieval
has a cumulative 40 GB budget and a 20 GiB free-space reserve. A partially
assembled catalogue is not published as complete. Downloads, preparation and
qualification receipts remain in the isolated runtime directory; no broad
cleanup or deletion of reference outputs is part of this work.

## Next decisions and execution order

1. Agree on decision times, historical interval/publication evidence and any
   required history-to-decision bridge. Freeze predictor transforms and lags.
2. Fix the inference method/support and effective prior/control interfaces,
   then qualify the narrow automatic compact-producer path, preserving or
   explicitly versioning random-number traversal. Keep restart unsupported
   unless separately demonstrated.
3. Freeze candidate IDs, numerical eligibility/retry rules, score and baseline
   conventions, and practical/numerical tolerances. Parameter values in the
   study plan remain proposals.
4. Approve and measure the explicit Gaussian/exAL full-history pilot list.
   Use those measured costs to agree on campaign size and assessment density.
5. Run the bounded screens, quantile confirmation and calibration confirmation
   in the plan's order. Freeze selection before assessing later origins.
6. Review and separately approve any replacement of current reference fits or
   article results. No existing fit should be deleted to start the new study.

This sequencing preserves the earlier approval requirement for full-data
reference replacements. The article and current reference fits remain unchanged.
