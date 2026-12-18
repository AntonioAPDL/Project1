# Close the production handoff; then agree one finite Gaussian screen

December 17, 2026, Boston date. This refines the completed first-job plan. It
implements the missing numerical-status handoff and prepares an exact next-batch
proposal. It does not approve that batch, select parameters or change the article.
The owner's explicit full-history approval covered one job, which is complete.

## Audit findings and decisions

| Subject | Finding | Decision |
|---|---|---|
| First full-history fit | One N-M-T1 fit completed in 35.98 minutes, 50 sweeps; saved-forecast reproduction passed | Preserve it and reuse it under identical scientific and numerical settings. Do not rerun it. |
| Numerical-status handoff | Its immutable record says `NUMERICALLY_QUALIFIED_UNSCORED`; the ranker accepted `converged` plus a separate qualification flag | Add an explicit hash-bound native-review path. A successful label alone never establishes eligibility. |
| Unscored forecasts | No verification observations or scores are in that record | Numerical eligibility does not make it rankable. Keep verification in its existing separate, explicitly supplied sidecar. |
| Seasonal metadata | The one-job record uses a string profile and includes execution-specific authorization with its constants | It can support the physical/persistence screen, but must not be relabelled as a matched seasonal uncertainty profile. Future producers must separate scientific settings from execution authorization and retain structured profiles. |
| Sources and numerical checks | The adopted release and completed diagnostics remain usable | No additional download, provider wait, arbitrary pilot or general diagnostic queue. |
| Next model allocation | Six calibration origins × three persistence settings = 18 Gaussian cases | Propose 17 new fits and one exact reuse. Do not activate the optional antecedent recipe or all nine variants now. |
| Minimum sweeps | Thresholds first passed at 19; the approved minimum was 50 | Preserve 50 for this proposed screen so reuse and all comparisons share the same policy. Keep minimum 20 as a later, explicitly separate numerical-policy option. |
| Available capacity | Observed 64 logical CPUs, approximately 382 GiB available RAM and 256 GiB free on `/data`; unrelated jobs also run | Propose four local single-thread workers. Hummingbird adds transfer/queue dependencies without an immediate need. Check capacity again at launch. |

The earlier staged plan remains the scientific framework. This proposal narrows
the next execution step; it does not substitute a Gaussian winner for quantile
calibration or preselect all production priors. The inherited settings are one
conditional comparison, not evidence that the residual width or covariance prior
is optimal. The same immediate transfer-coefficient prior has different induced
long-run effects at different lambda values; describe the comparison accordingly.

## Implemented handoff

`calibration_record_eligibility()` in `R/calibration/selection.R` can consume an
explicit numerical-review reference. It checks the review's content hash, its
exact forecast path/hash, bound proposal and approval, recorded constants and
iteration count, all required native checks, warning absence, positive-definite
covariance check, forecast replay and extra-update residuals against the bound
limits. It never rewrites the forecast or changes its saved status. The ordinary
`converged`/`conjugate_complete` path retains its existing behavior.

An index may now include the list column `numerical_review_ref`, with a file
reference for this reviewed first job and `NULL` for ordinary records. Without
explicit evidence the new status remains ineligible. Without verification the
reviewed record still has no ranked score or winner. Existing identical-mask,
lead-group and calibration-only restrictions remain in effect. Numerical
qualification does not establish posterior approximation accuracy or skill.

`scripts/check_completed_gaussian_handoff.R` exercised this interface on the
actual saved result, retaining a small reusable index and report separately. It
performed zero fits, forecast regenerations, verification reads or rankings.
The original forecast's hash is unchanged.

## Exact proposed next batch

| Control | Proposed value |
|---|---|
| Model / history | Gaussian N-M-T1; history starts January 1, 1993 |
| Origins | January 23, March 24, May 23, July 22, September 20 and November 19, 2021 |
| Inputs | Adopted common P0 precipitation/soil; actual issued weather summary; history-only scaling; direct regression and transfer retained |
| Lambda | 0.95, 0.97, 0.99; only this numerical model control varies |
| Residual prior | Conditional log1p-discharge IQR reference 0.5; Gaussian variance IG(3, 0.36736730917628785) |
| State / coefficient discounts | Existing 0.9999 base profile; existing 1−1e−8 direct/transfer coefficient controls and discrepancy multiplier |
| Forecast covariance | c=1, epsilon=365; existing Gaussian degrees, scale and stabilization settings |
| Numerical rule | Existing native tolerances; minimum 50, maximum 500; same extra-update checks and warning hold |
| Forecast retention | 2,000 regenerated draws × 28 days, final seven quantiles, compact replay, endpoints and numerical traces; no historical state/draw cubes |
| Reuse | Existing January 23 / lambda 0.97 result, original run ID and numerical-review reference |
| Computation | At most four local workers, one numerical thread each; 8 GiB address space and eight-hour ceiling per job; 64 MiB retained per job, 1,280 MiB aggregate; 20 GiB disk reserve |
| Failures | No automatic retry or tolerance relaxation. Stop dispatch on a held/failed case; allow unaffected in-flight jobs to finish and review the evidence. |
| Scope | 17 proposed new fits; no assessment, AL/exAL fits, ranking, article changes or reference replacement |

The machine proposal stores the complete inherited template by immutable
reference and all 18 explicit origin/lambda cases. Its materializer changes only
the declared case fields; tests check the remaining effective constants,
forecast and numerical controls are identical. It remains non-executable and
unapproved. A batch implementation must bind each origin's actual source files,
exact batch approval and numerical identity before launching; the old one-job
controller must not be bypassed or fed fabricated single-job approvals.

At the measured first-job cost, the remaining fits represent **10.2 serial
hours**, or **about three hours in five four-worker waves**. A practical initial
planning range is 3–5 hours after launch if other cases have comparable cost;
longer convergence can exceed it. The eight-hour per-job ceiling is a resource
limit, not a finish prediction. There is no scheduled completion time while the
batch is unapproved and unlaunched.

## Finite route to the main study

| Stage | Deliverable and stop condition |
|---|---|
| 1. Completed now | Preserve the existing fit; validate the exact numerical-status handoff; generate the 18-case/17-new-fit proposal. No repeated model checks. |
| 2. Next agreement | Approve or revise this bounded batch. In parallel settle the existing score/mask, support, practical-gain, numerical-tolerance and failure rules before opening calibration scores. Do not infer wider approval from the first-job confirmation. |
| 3. Implement approved execution | Reuse the existing fit/export/supervision logic, add case-scoped authorization, exact input bindings, duplicate claims, the finite four-worker dispatcher and held-case behavior. Fixture-test only these changed paths; freeze and launch the approved cases. No fresh diagnostic fit is needed first. |
| 4. Score and nominate | After protocol agreement, attach calibration-only common-mask sidecars. Compare on the same six origins, report both lead groups, retain the lambda-0.97 reference unless the agreed criterion supports a change, and preserve at most two serious nominees. A held fit cannot disappear from its candidate's denominator. |
| 5. Confirm in quantile models | Agree exact AL/exAL width/concentration/skewness controls; qualify each production route within its first actual approved job. Confirm nominees at all seven quantiles; do not transfer Gaussian rankings automatically. Existing guards remain until the explicit production handoff is implemented. |
| 6. Complete calibration and assessment | Allocate at most two complete finalists per variant on the 21 calibration origins. Use two structures OR two uncertainty profiles within that budget. Freeze selection before the accepted 20-origin assessment, with the anchored 30-day sensitivity. Prepare correct-reach/UTC EMOS training features independently before the new baseline comparison. |
| 7. Review publication release | Review numerical eligibility, paired scores, dependence and seasonal/version limitations; obtain the reserved reference-replacement approval before changing article results. |

No idle watcher is needed now: there are no river-model jobs active or queued.
After an approved launch the detached controller must keep current counts,
worker liveness, progress, resource consumption and terminal receipts, so a chat
disconnection does not stop or misreport the batch. ETA updates should use
observed throughput in Boston time, not a guessed completion timestamp.

## Focused verification and reproduction

The new handoff tests passed **24 assertions**; the changed selection path's
existing **46 selection and 37 verification assertions** also passed. Three
Python tests check the finite proposal, exact inheritance, no assessment cases,
no approval promotion and no silent resource/numerical-policy changes. The real
unscored result passed the new handoff. Native update tests were reused because
their dependencies did not change.

```sh
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_calibration_numerical_handoff.R",stop_on_failure=TRUE)'
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_calibration_selection.R",stop_on_failure=TRUE); testthat::test_file("tests/testthat/test_calibration_verification_scores.R",stop_on_failure=TRUE)'
python3 -B -m unittest discover -s tests/python -p test_gaussian_screen_proposal.py -v
python3 -B scripts/prepare_gaussian_screen.py --output /absolute/new/proposal.json
Rscript --vanilla scripts/check_completed_gaussian_handoff.R /absolute/new/handoff-directory
```

Use a fresh output path for reproduction; existing evidence is preserved. The
[current proposal pointer](../../config/current_gaussian_screen_proposal.json)
binds the generated proposal and actual numerical handoff report. This document
supersedes generic next-step queues, while the original frozen proposals,
approvals and completed numerical evidence remain unchanged.
