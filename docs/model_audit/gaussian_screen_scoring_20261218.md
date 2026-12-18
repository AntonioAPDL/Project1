# Final finite plan: compare the completed Gaussian screen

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
