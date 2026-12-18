# Four-structure calibration comparison: implementation and decision

December 18, 2026. **Execution update:** the owner has now approved the exact
54-fit batch and it is running; see the [execution record](covariate_screen_execution_20261218.md).
The preparation and proposal below are preserved as the pre-launch decision record.

This document supersedes the preparation status in the
[covariate plan](covariate_calibration_plan_20261218.md). Preparation is complete;
the exact additional full-history fitting decision remains pending. The exhausted
17-fit approval does not authorize this batch. The article, reference forecasts,
assessment outcomes and accepted 47-origin source scope are unchanged.

## Purpose and finite comparison

Determine whether a physically interpretable antecedent or interaction term adds
predictive value beyond precipitation and soil entering both direct regression
and the transfer function. A strong Gaussian result only nominates a structure;
AL and exAL still need their own confirmation at all seven quantiles.

Let R_t=log(1+P_t), S_t be physical volumetric soil moisture,
A_t=log(1+(P_(t-1)+P_(t-2)+P_(t-3))/3), and I_t=R_t S_t.
Center and scale each resulting column using the history through the issue date.
Keep the main effects in every row. No separate lag search or new climate factor
is included.

| Label | Ordered columns | Gaussian M-T1 states, leads 1–8 / 9–28 | Cases |
|---|---|---:|---:|
| P0 | PPT, SOIL | 26 / 19 | 18 reused |
| PA | PPT, SOIL, PPT_antecedent3 | 28 / 21 | 18 proposed new |
| PI | PPT, SOIL, PPT_x_SOIL | 28 / 21 | 18 proposed new |
| PAI | PPT, SOIL, PPT_antecedent3, PPT_x_SOIL | 30 / 23 | 18 proposed new |

Each row uses lambda {.95,.97,.99} at January 23, March 24, May 23, July 22,
September 20 and November 19, 2021. Total: **72 cases, 18 saved P0 fits and 54 new
fits**. This is a calibration refinement made after examining P0 results; it is
not a selection design declared before those results were seen. The deferred
30-fit P0-only proposal stays deferred.

## Completed preparation and findings

The original source response supplies 144 exact hourly precipitation endpoints
at the existing NLDAS point (37.0625, -122.0625). Daily precipitation is the sum
of the 24 hourly accumulations ending at 01:00–24:00 UTC. December 29–31, 1992
values are 17.0155, 3.1823 and 9.9162 mm. January 1–3 overlap totals match the
existing history exactly. Only the three preceding days initialize antecedent
features; fitting histories still begin January 1, 1993. These days use the
already accepted retrospective-archive interpretation, not a claim of recovered
historical releases. Their inclusion is named in the proposed fitting approval.

Two bounded HTTP requests were made, one private authentication response and one
public data response. Authentication material was discarded. The first parser
rejected the service's blank metadata separator; the native response was retained
and processed offline after that specific parser correction. No repeat request
was made. The successful receipt binds the original response and held attempt.

All **216 model mappings** passed: four recipes, six origins, nine variants.
Independent checks cover formulas, preceding-day timing, historical scaling,
feature ordering, shared physical histories, masks, observations and issued
hydrological forecasts. P0 feature arrays and identities match the frozen P0
consumer exactly. Future antecedent values use permitted history and earlier
values of the same issued weather forecast, never later observed weather. The
interaction uses the product of the available physical mean forecasts; it is
not interpreted as the mean of unretained memberwise products.

The first handoff report had an ineffective product-field assertion. It is
preserved; the authoritative r02 report checks the actual non-null product arrays
and their identities. The repeat was restricted to correcting that verification
gap. No model fitting or generic new diagnostic campaign was needed.

The actual Gaussian state constructors passed 105 assertions for two, three and
four predictors, including direct loadings, transfer transitions, coefficient
priors, and retention of direct regression when forecast transfer is removed.
The worker now derives its expected feature names and state dimensions from the
explicit case specification. Native Gaussian fitting/forecasting files remain
byte-identical to those used for P0. AL/exAL mappings were checked; this step does
not establish full-history numerical behavior or posterior accuracy for them.

PPT and PPT_x_SOIL correlations are 0.98934–0.98944 across these histories.
Historical design condition numbers are about 1.94 for P0, 2.51 for PA, 15.0–15.1
for PI and 17.6–17.7 for PAI. This is substantial redundancy, not evidence of a
failed computation or proof that the interaction is useless. Keep the proper
priors; judge predictive benefit using the agreed scores rather than individual
coefficient significance. Do not change the interaction centering or prior
parameterization silently if a fit holds.

## Settings and execution rules

Inherit all P0 numerical controls: Gaussian residual reference IQR .5,
IG(3,.36736730917628785), state discounts .9999, coefficient discounts 1-1e-8,
zero-centered direct-coefficient marginal variance .7, c=1, epsilon=365,
minimum 50 / maximum 500 sweeps, and the same convergence and extra-sweep
acceptance checks. Retain the existing seasonal harmonics, transfer timing,
forecast covariance rule, 2,000 marginal draws, seeds and clipping policy.
New features receive the same marginal prior conventions; this does not make the
joint predictive prior identical across different-dimensional structures.
The corresponding long-run transfer multiplier 1/(1-lambda) is 20, 33.33 or 100;
interpret transfer coefficients under their actual lambda and feature scales.

Use at most four local workers, each one numerical thread, with 8 GiB address
space, eight hours and 64 MiB retained per case. The batch retention ceiling is
4 GiB, with a 20 GiB free-space reserve and zero automatic retries. Local capacity
is sufficient; adding a remote queue would add dependencies without an established
benefit for these small retained outputs. Preserve only compact forecasts,
quantiles, endpoint/trace/replay summaries, input/code identities and receipts.
Never retain complete historical draw cubes.

The reused finite controller enforces exact approval, atomic duplicate-fit claims,
source/code hashes, numerical holds and resource stops. A numerical hold prevents
further dispatch; unaffected in-flight fits may finish. It never silently changes
settings, drops a failed candidate or launches AL/exAL. All 72 saved records must
pass readback before ranking; preserve every original P0 record/run ID and its
numerical review. No forecast is regenerated for scoring.

After successful readback, apply the existing discharge-scale seven-quantile WIS,
equal weights for lead groups 1–8 and 9–28, then equal origin weights, identical
gauge masks, P0/.97 reference, 2% practical nomination threshold and absolute
1e-10 numerical tolerance. At most two provisional nominees: reference and the
winner. Ties prefer fewer features; for equally sized PA/PI the declared order
is PI then PA, and lambda preference is .97, .95, .99. That equal-size tie order
is a convention, not a scientific superiority claim. Report wet/dry and
origin/horizon behavior, zero mass, leave-one-origin-out and saved-draw partition
sensitivity descriptively. Do not alter the objective after viewing new scores.

## Evidence and reproduction

- [Successful carry-in receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_carry_in_20261218_r02/receipt.json).
- [Authoritative handoff report](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_handoff_20261218_r02/report.json).
- [Completed preparation review](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_preparation_review_20261218_r01/preparation_review.json).
- [Exact proposed comparison](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_screen_proposal_20261218_r01/proposal.json).
- [Controller](../../scripts/covariate_screen.py), [R worker validation](../../R/calibration/covariate_screen_job.R),
  [feature source](../../R/calibration/covariate_study_inputs.R).
- [Execution and approval tests](../../tests/python/test_covariate_screen.py),
  [saved-score boundary test](../../tests/python/test_covariate_saved_scoring.py),
  [state construction tests](../../tests/testthat/test_covariate_structure_registry.R).

The saved-score integration test passed on 72 explicitly labelled temporary
fixture records, preserving the existing P0 ranking and all 167 eligible target
pairs. It fitted no models and discarded its temporary exports. The six existing
Python controller tests and four new scope/dispatch/carry tests passed; all 54
proposed cases also passed Python/R setting and native-constructor constant checks.
The original 18 forecast and numerical-review hashes remain unchanged.

Run the targeted tests with `python3 -m unittest discover -s tests/python -p
 'test_covariate*.py'`; run R tests using `testthat::test_file`, including
`tests/testthat/test_covariate_structure_features.R`,
`tests/testthat/test_covariate_structure_registry.R`,
`tests/R/test_feature_preflight.R` and `tests/R/test_calibration_input_contract.R`.
The controller's `prepare` action writes a proposal and an **unauthorized**
approval template; it cannot launch fits. Its `launch` action requires a separate
owner approval bound to that exact proposal. `status` reports fitting and
comparison states separately. `finish` is a one-time saved-output closeout;
existing comparison directories prevent accidental repeats.

If approved, launch from the preserved, committed checkout and keep that checkout
unchanged until the batch finishes. The controller runs detached, writes status
and receipts, and performs the saved-output comparison after all fits qualify.
Successful jobs count toward calibration. The P0 cost suggests approximately
8–9 hours at four workers before allowing for larger state dimensions; update
this conditional estimate from actual candidate completions. Eight hours is a
per-job stopping limit, not a guaranteed completion time.

After this bounded comparison, discuss paired finalists over all 21 calibration
origins, family-specific residual/skewness priors and one restrained seasonal
uncertainty challenger. Approve that separate scope before extending fitting.
Then freeze selection, assess the independent eligible origins and review the
comparison before any article/reference replacement. No step here authorizes
those later actions.
