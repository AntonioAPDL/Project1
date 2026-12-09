# Actual model-consumer qualification: execution record

This implements the [bounded preparation plan](model_consumer_qualification_plan_20261208.md)
from baseline `988113f00530cdb7e00d99f3c91b01ac2cc61739` (PR #25).
The owner authorized the bounded implementation, execution and monitoring.
Every model fit in this stage uses synthetic data, with at most 48 historical
days and 28 future days. The article and existing reference fits are preserved.

## Implemented boundaries

The [common mapper](../../R/calibration/shared_model_inputs.R) connects the
existing normalized observations, physical product members and historically
scaled features to the actual Gaussian and quantile programs. It checks source
names, observation masks, calendars, transformations and input identities.
Named source permutations preserve the mapped values; unsupported NWM leads
remain absent. Numerical controls are explicit, separate from input preparation.
Verification observations enter only after forecasting, for scoring.

The [Gaussian qualification](shared_gaussian_consumers_20261208.md) uses the
existing native missing-response algorithms without changing them. The
[quantile qualification](shared_quantile_consumers_20261208.md) adds an explicit
opt-in observed-response route around the actual legacy coordinate routines.
Missing rows contribute no observation, latent, scale or skewness term. The
native state calculation uses independent unit-variance auxiliaries with zero
loadings, which are constant in the state and match observed-row deletion.
All calendar days continue to evolve.

The supported quantile route includes source-specific gaps, an all-source
absent day and a trailing gauge gap, with at least one historical observation
per consumed source. A wholly absent source history and historical latent
sampling at absent observations are refused. Initialization of a masked history
uses arbitrary observed-only filtered coordinates; its subsequent state
coordinate uses the actual filter and smoother. This does not claim equality
between filtered and smoothed starting coordinates.

Both direct regression and transfer are retained. M-T0 removes forecast
transfer alone, and univariate quantile forecast innovations use recursive
discount evolution. Full state covariance enters forecast locations; actual
observation noise additionally enters predictive samples. The two sample types
remain distinct. Compact synthesis uses predictive constituents, consistent
with the established adapter, with each RNG stage and fitted specification
recorded explicitly. The output represents marginal distributions rather than
joint forecast trajectories.

## Findings and corrections

An actual first-sweep exAL GloFAS coordinate, containing 1,476 observations,
exposed inconsistent nested numerical budgets. The conditional GIG backend
could pass its relative roundoff check while failing the outer absolute
log-mass tolerance at extreme tail nodes. Increasing the refinement ceiling to
128 did not resolve this issue.

The [targeted correction](quantile_gig_crosscheck_budget_20261208.md) selects
the existing centered conditional-GIG calculation when its Bessel alternative
fails the explicit absolute budget. The failed coordinate now passes at order
32; its moments differ from the retained order-128 diagnostic by at most
`4.0244e-12`. The prior, support, factor, nodes and `1e-7` acceptance tolerance
remain unchanged. This is a numerical consistency check for that coordinate,
not validation of the full variational posterior against MCMC.

The missing-history extension also fixes three boundary problems: preserving
original forecast-state indices after compressing historical rows; excluding
missing-response terms from latent/factor/objective counts; and excluding
explicitly absent cells from historical diagnostic summaries. Genuine
observed-cell and forecast diagnostic failures remain active. The missingness
extension leaves complete-data branches unchanged. The separately documented
GIG correction changes numerical backend selection as described above.

## Execution and evidence

Final selected evidence is recorded by
[`check_model_consumer_qualification.py`](../../scripts/check_model_consumer_qualification.py).
It checks protected identities, exact variant coverage, source snapshots,
selected test results, actual fit counts, strict GIG acceptance and compact
forecast/score readback. It does not launch work or infer production approval.
The [machine execution manifest](model_consumer_qualification_execution_20261208.json)
binds the selected runtime assessment, preservation baseline, resources,
health snapshot and diagnostic inventory.

| Check | Final selected result |
|---|---|
| Shared mapping | 134 expectations in 13 blocks passed |
| Gaussian components | 470 expectations in six blocks passed; complete-input parity exact in all three variants |
| Quantile components | 39 expectations in ten blocks passed; six complete-input parities exact and six actual masked medians passed |
| GIG fix and previous numerical contracts | 41 new expectations in four blocks and 85 existing expectations in ten blocks passed |
| Source transport/provenance | 155 Python cases passed; attempted original-archive route returned 404, eligibility unresolved |
| Final constituent campaign | All 42 fits and six forecast cubes passed; 56/56 stage records passed |
| Actual compact production | All nine variants passed exact forecast/score readback; common physical input hashes and target dates matched |

The total is 769 R expectations in 43 distinct test blocks, plus 155 Python
cases. These counts exclude superseded failed reports; they are not a count
of independent statistical validation studies.

The final qualification counts are 70 small fit executions: nine Gaussian
(three baseline, three matched parity, three masked) and 61 quantile (18
representative parity/masked probes, one post-correction masked diagnostic fit,
42 seven-probability constituents). The main forecast set consists of 45
constituents: three Gaussian and 42 quantile fits. Controls are additional
executions, not additional model configurations or assessment origins.

Earlier failed or superseded diagnostic attempts are retained. In particular,
six earlier Gaussian executions precede the final nine, and unsuccessful
quantile refinement attempts precede the final selected stages. They are not
silently substituted for passing evidence. Earlier source snapshots remain
valid evidence of their own executed versions; the final guard and campaign
must match the current mathematical source bytes.

Two compact-checker attempts stopped on bookkeeping checks: the first assumed
that `.Random.seed` existed despite the adapter correctly restoring its prior
absence; the second compared named and unnamed probability vectors with
`identical`. The checker now captures RNG presence as well as its value and
compares the unnamed probability grid. The final all-nine export is attempt
`compact_all9_r03`; no fit was repeated for these export-only corrections.

The actual M-T1 guard recorded four live initialization warnings at AL
probabilities 0.05 and 0.95 (historical and forecast pseudo-data variances above
the diagnostic threshold). Those values were positive and finite; the
excursions resolved by sweep two. All 14 final M-T1 health summaries were
clear. No threshold or prior was changed to suppress a warning. The separate
post-correction masked exAL-M-T1 fit matched its earlier state, factor, latent
and objective results exactly, confirming that the guard change was diagnostic.
The full read-only inventory retains the observed phases and applicable scope;
an M-T1-specific guard is not claimed to exist in the other legacy programs.

The Gaussian multivariate runs use three capped sweeps (one in the masked
smoke checks); quantile runs use four. Their actual capped status is retained.
Only the Gaussian univariate recursion is closed form. No capped iteration is
described as a converged approximation or used to infer forecast skill.

The 42-constituent quantile campaign took 13m34.23s wall time and peaked at
776,000 KiB resident memory. Final compact production took 24.47s and peaked
at 462,688 KiB. The nine final compact directories total 877,160 bytes,
including saved forecasts and actual numerical-control summaries. Complete
small audit captures, failures, compilation caches and evidence were retained
separately: about 0.638 GiB at closeout. These are fixture measurements, not
full-history cost predictions.

Runtime root:

`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01`

The source and numerical reports name the exact commands and selected attempts.
For a read-only closeout replay, use a new output filename:

```sh
python3 -B scripts/check_model_consumer_qualification.py \
  --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01 \
  --main-repository /data/muscat_data/jaguir26/project1_ucsc_phd \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_consumer_20261208_r01/execution_replay.NEW.json
```

## Source and storage disposition

The [finite original-parent investigation](source_parent_recovery_20261208.md)
exhausted four official discovery searches and one prospectively authorized
literal NCEI archive request. That request returned HTTP 404. No response body
was read, no automatic retry or child request followed, and the inherited
capture history remains intact: 140 total attempts, zero active or reserved
requests, no new uncertain bytes. This closes that exact route; it does not
prove that the archive or original data do not exist elsewhere.

No substantive provider response has closed the six cohort-variable
edition/publication cells or exact early soil-phase ancestry. Original NLDAS
editions remain required under the owner's earlier decision. No historical
source is adopted or full-history preparation launched by this stage.

The [storage assessment](model_consumer_storage_20261208.md) separates retained
output, temporary preparation, fitting RAM and original evidence. Tiny
synthetic compact files do not establish full-history fitting costs. The
existing forecast collector's 40 GiB retention ceiling and 30 GiB free reserve
remain protected. A historical acquisition needs separately measured retained,
scratch and final-shared-asset caps; serial execution alone cannot resolve
insufficient permanent capacity.

The existing readiness checker continues to report HOLD (expected exit 2),
because its source, numerical-choice and named-run decisions are not complete.
The new evidence qualifies the tested synthetic capabilities; it does not
manufacture source-policy receipts or a final production-method approval.

Next, close the applicable edition/publication and soil-definition evidence,
choose a feasible full-history storage allocation, and assemble independently
replayable shared origin views. Then settle the numerical/selection protocol
and seek approval of named real-data pilot or replacement runs. No article
forecast or reference result has been replaced here.
