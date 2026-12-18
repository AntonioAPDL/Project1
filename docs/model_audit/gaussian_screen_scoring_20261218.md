# Final finite plan: compare the completed Gaussian screen

**Subsequent planning revision:** the [covariate/lambda competition](covariate_calibration_plan_20261218.md)
now precedes the proposed 30-fit P0-only completion. The scores, registered
comparison and findings below remain unchanged; that unapproved follow-on batch
is deferred while the covariate menu is prepared.

December 18, 2026. The [completed review](completed_gaussian_screen_20261218.md)
closed all 18 Gaussian cases. No fitting, download, provider response or general
diagnostic queue is needed before comparing these saved forecasts. The owner's
subsequent instruction to implement that plan authorizes the recommended
saved-forecast comparison under the explicit scoped
[authorization record](../../config/gaussian_screen_scoring_approval_20261218.json).
The earlier requirement for explicit approval of additional full-history fits
remains in force. The global study protocol and family-specific priors are not
thereby selected.

## Audit decisions and boundaries

| Topic | Decision and reason |
|---|---|
| Numerical eligibility | Reuse the completed 18-case closeout and its source/review hashes. Do not repeat fitting, covariance diagnostics or forecast generation. |
| Inputs | Use the adopted gauge observation operator, quality mask and revision exclusions from the existing input release. Extract only the six declared calibration windows. No new retrievals or hand-picked outcome filters. |
| Forecast support | Retain the existing clipped forecasts exactly. Do not truncate, shift or otherwise modify them after seeing scores. Document their dry-period atom at zero. |
| Primary score | Discharge-scale WIS of the seven final predictive quantiles, computed after inverse transformation with type-7 interpolation. Log1p WIS is a companion, not an alternative selection objective. |
| Weighting | For each origin, average eligible days 1–8 and days 9–28 separately, then give these two means equal weight. Average the six resulting origin objectives equally. |
| Missing observations | Preserve all requested leads and explicit exclusion reasons. Require identical masks across candidates and at least one eligible target in each horizon group at every origin. Otherwise hold the comparison; do not silently drop origins or redistribute group weight. |
| Reference and threshold | Reference lambda .97. Nominate a challenger only when its overall absolute gain exceeds 1e-10 cubic metres/second in WIS units and its relative gain is at least 2%. The absolute tolerance is arithmetic resolution, not a Monte Carlo error bound or a practically meaningful discharge difference. |
| Tie rule | Among qualifying challengers within 1e-10 of the lowest score, use the declared order .97, .95, .99. This is a tie preference, not a claim that one lambda has fewer parameters. Always retain .97; retain at most one challenger. |
| Seasons | Describe issue-month wet (November–April) and dry behavior. Do not select separate wet/dry lambdas from three origins per season. Later seasonal uncertainty rules remain a different comparison on a common physical structure. |
| Sensitivity | Recalculate nominations leaving out one origin at a time and using each fixed 1,000-draw half of the existing 2,000 draws. Add no candidates or draws. Treat disagreement as provisional evidence of sensitivity; agreement does not prove a small error bound. |
| Scientific scope | This is a six-origin nomination screen. No significance test, confidence interval, assessment selection or claim of optimality is made. The larger calibration protocol and AL/exAL confirmation remain separate. |

For observed discharge y and reported quantiles q at probabilities
{.05,.20,.35,.50,.65,.80,.95}, the score is
`WIS = (2/7) sum_p rho_p(y-q_p)`. Its interval form uses the central 90%, 60%
and 30% intervals with weights alpha/2, the median absolute error with weight
1/2, and normalization 3.5. The implementation checks that identity separately
on raw and log1p scales. WIS is appropriate for the finite reported quantile
grid; it is not the exact continuous-distribution CRPS.
See [Bracher et al. (2021)](https://doi.org/10.1371/journal.pcbi.1008618).
The existing empirical-ensemble CRPS and 80/90/95% interval diagnostics remain
clearly labelled companion summaries, separate from the WIS-defining intervals.

## Implementation and completion conditions

1. Freeze the authorization, completed case register, source/gauge references,
   protocol and code hashes before extracting calibration outcomes. Reject an
   incomplete grid, a changed source or an altered plan.
2. Stream the existing gauge archive no later than the final calibration target;
   export the requested windows and their original eligibility flags. Keep
   verification in separate sidecars, leaving every forecast record unchanged.
3. Reuse `verification_scores.R`, `selection.R` and `conditional_verification.R`.
   Independently verify WIS normalization, retain all per-origin denominators,
   and save scores, paired differences, quantile checks and interval diagnostics.
4. Apply the frozen nomination rule, then report both sensitivity analyses.
   Their results cannot silently change the primary objective or create a new
   candidate grid. If no challenger clears the threshold, retain only .97.
5. Produce a compact completed comparison and a concrete next-stage decision
   note. Keep all AL/exAL and further Gaussian fitting closed until an exact
   batch and its prior settings receive the separately required approval.

The controller runs once in the background with one thread, a 2 GiB address
space limit, a ten-minute scoring limit, 16 MiB retention cap and 20 GiB free-space
reserve. Additional workers or Hummingbird would add coordination cost to this
small saved-output computation. Failure produces a visible hold, with no retry,
substitute observations or model execution. Completed tasks exit; there is no
permanent polling job.

The new tests address the actual remaining risks: missing target calendars,
quality exclusions, altered sources/plans, reading later outcomes, WIS
normalization, paired zero-reference gains and origin-sensitive nominations.
Native model tests are unchanged and are not rerun. The runtime keeps only
small verification sidecars and tables; it does not copy fitted state arrays.

## Subsequent work, without restarting the preparation loop

The useful successor is a finite AL/exAL M-T1 confirmation of the nominated
physical specification, with the reference retained where necessary. The
existing width-based prior menu supplies candidate parameter translations, not
adopted priors. Width .5 is a conditional residual IQR reference; for exAL its
interpretation depends on skewness, so it must not be called an equal predictive
width across all families. Structured scale–skewness updates for exAL and exact
AL scale updates remain the qualified candidate methods.

Prepare a first-origin approval packet before any full-history quantile fit:
all seven probabilities in both families require 14 constituents per nominee.
First inspect measured time/memory and the actual returned numerical status,
then use those valid runs toward the remaining calibration comparison. Do not
rerun the first origin as an extra pilot. The previous six-origin, two-nominee
ceiling is 168 M-T1 constituents, not a requirement to spend that entire budget.

After confirmation, compare the agreed finalists across all eligible calibration
origins and model variants, then freeze selection before assessment. Correct-reach,
UTC-aggregated EMOS input preparation can proceed independently. It is needed
for the eventual comparative study, not for this saved Gaussian screen. No
article or reference release is replaced at this stage.

## Reproduction

```sh
python3 -B -m unittest discover -s tests/python -p test_gaussian_screen_scoring.py -v
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_gaussian_screen_scores.R",stop_on_failure=TRUE)'
python3 -B scripts/score_gaussian_screen.py launch --output /absolute/new/scoring-runtime
python3 -B scripts/score_gaussian_screen.py status --output /absolute/new/scoring-runtime
```

The output must be new. `plan.json` and `launch.json` bind the protocol and exact
code; `observations.json` binds the six verification tables. `results/report.json`
and `execution_receipt.json` record completion, scores and provisional nominees.
The existing global protocol proposal and completed fit manifests are preserved.

## Completed result and revised next step

The comparison completed **December 18 at 09:04:05 EST (Boston)**, approximately
30 seconds after the corrected worker started. All **18/18** cases were scored.
There were **167 eligible target pairs out of 168 requested**, shared by all three
candidates: December 13, 2021 in the November 19 window retains the original
`APPROVAL_OR_QUALIFIER` exclusion. No group was empty. Sidecars and summaries
retained about **0.74 MiB** at completion. No job remains running.

| Lambda | Mean raw-discharge WIS | Gain relative to .97 | Companion log1p WIS | Disposition |
|---|---:|---:|---:|---|
| .95 | 1.18055 | -3.92% | .22647 | Not nominated |
| .97 | 1.13605 | Reference | .21495 | Retained reference |
| .99 | 1.07466 | +5.40% | .20499 | Provisional challenger |

Lower WIS is better. These are equal-origin, equal-horizon-group objectives,
not the unweighted average of all daily scores or continuous CRPS estimates.
Lambda .99 improves three origins and worsens three relative to .97. January
accounts for about **94.6% of its net absolute gain**. Omitting January leaves
a positive **0.512%** relative gain, below the registered 2% threshold: the
reference is then retained. The other five leave-one-origin-out comparisons and
both fixed draw partitions nominate .99. This is meaningful evidence for
retaining two candidates, not for treating .99 as a final optimum.
Do not remove January, switch the primary score to log1p WIS, or invent a
seasonal lambda rule to change this result. Large-discharge episodes can dominate
absolute discharge-scale loss even with equal origin weights; the primary target
was frozen before these scores were opened. Lambda .95 remains preserved and
was better in July/September, but does not enter a third finalist slot after
failing the predeclared pooled nomination rule.

Descriptive wet-period 90% interval coverage is **68.57% at .97** and **74.41% at
.99**, versus **100% for both in dry periods**, using equal origin and horizon-group
weights. There are only three origins per season. All 167 observed target values
are positive. The substantial dry-period zero mass documented in the completed
screen is therefore a feature of these forecasts, not a replication of zero
events in these verification windows. Quantile checks and width summaries must
accompany WIS; neither the WIS gain nor these sparse coverage summaries establish
satisfactory calibration in other periods.

**Justified change to the ordering:** before a large AL/exAL expansion, propose
completing the same Gaussian comparison for .97 and .99 across **all 21 calibration
origins**, retaining .97 and the provisional challenger. This adds **30 fits**
for the remaining 15 origins and reuses the 12 matching completed cases, for a
42-case paired grid. It directly addresses the January concentration using the
cheaper, already qualified production route; it is calibration work, not another
diagnostic pilot or a new search grid. It does not establish transferability to
AL/exAL or select the eventual uncertainty profile.

The [finite next-batch proposal](../../config/gaussian_calibration_completion_proposal_20261218.json)
specifies unchanged model settings and numerical policy, at most four single-thread
workers, eight hours and 8 GiB address space per job, 64 MiB retained per job,
2 GiB batch retention and a 20 GiB disk reserve. The measured screen costs suggest
about **4.7–6 hours after launch**, conditional on similar convergence; the
eight-wave worst-case fitting cap is 64 hours plus orchestration. No launch-time
ETA exists because this proposal is **not approved or executable**. Generalize
and test the existing finite controller's origin register before a separately
approved launch; do not introduce another worker implementation.

In parallel, the [14-row prior candidate table](quantile_prior_candidate_20261218.csv)
extracts the existing width-.5 AL/exAL menu and the actual sigma prior moments
consumed by constructors. It proposes IG shape 3, probability-specific scales,
and for exAL the previously reviewed location-zero, scale-one t(5) skewness prior
truncated to its admissible probability-specific support. Every row remains
unselected. For exAL, .5 refers to conditional IQR **at gamma zero**, not a common
predictive width. Route-specific state and covariance conventions remain part
of the later handoff; this table cannot be pasted as common numeric priors into
all model constructors.

After the Gaussian completion and quantile prior agreement, prepare the first
actual AL/exAL M-T1 confirmation. One origin, two nominees, two families and seven
probabilities is **28 constituents**; a single nominee would require 14. Successful
cases count toward the later comparison, without repeating a pilot. Measure that
production cost before expanding to the six-origin ceiling. Eventually all model
variants still require their agreed calibration and chronological assessment;
the Gaussian screen does not replace those comparisons.

## Verification and preserved first attempt

Four Python tests and twelve R assertions passed. The first scoring attempt
stopped before scoring because R inferred an all-blank exclusion-reason column
as logical missing values. The corrected reader supplies explicit column types;
its regression test covers both complete and excluded windows. The original
held runtime and code checkout are preserved. The second attempt uses the same
scientific protocol and observations, with no fit repeated or forecast changed.

An independent Python readback recomputed all **501 candidate-target raw and
log1p WIS pairs** from the earlier frozen quantile CSV and explicit verification
tables. Maximum absolute difference was **5.16e-14**, consistent with CSV rounding.
The source plan, forecast files, emitted score files and code hashes passed their
checks. The reader produced no new forecasts, fits or assessment scores.

The [current scoring pointer](../../config/current_gaussian_screen_scoring.json)
binds the completed protocol, receipt, score report, independent review and first
attempt's hold. These results supersede the previous request to agree scoring
for the six-origin screen. The broader study protocol, all additional fits,
AL/exAL numeric prior adoption and article/reference replacement remain separate.

```sh
python3 -B scripts/review_gaussian_screen_scores.py --runtime /absolute/completed/scoring-runtime
```

This writes a new `independent_review.json` and refuses to overwrite an existing
review. The registered first readback is retained; repeated readback is unnecessary
unless a new dependency or discrepancy warrants it.
