# Quantile diagnostic health and decision plan

**Checked 16 December 2026, 13:42 PST.** The current campaign is healthy but
incomplete. It is testing numerical behavior on the approved 2010-01-01 to
2021-01-23 subset. This is not calibration or full-history replacement fitting.

| Component | Completed / planned | Running | Not started | Interpretation |
|---|---:|---:|---:|---|
| Gaussian results | 3 / 3 | 0 | 0 | Verified and reused without refitting |
| Difficult quantile pilots | 1 / 3 | 2 | 0 | AL-M-T1 q.05 passed at 222 iterations |
| All quantile constituents, including pilots | 1 / 42 | 2 | 39 | Remaining 39 require a passing pilot review |
| Small implementation fits | 9 / 9 | 0 | 0 | Exact forecast/end-state comparisons passed |
| Automated implementation checks | 92 / 92 | 0 | 0 | 20 Python tests and 72 R assertions |
| Input collection | Complete for 51 numerical origin views | 0 | 0 | Scientific source acceptance remains a separate decision |

The pilot row is included in the quantile row, not additional work. There are
**41 unfinished quantile fits: two running and 39 queued**. Including the reused
Gaussian results, four of 45 registered constituents have completed numerical
review under the current campaign. Counts are not percentages of elapsed time.
The earlier 21 results remain preserved under their original stopping rule;
they are not added to these counts.

## Results now available

AL-M-T1 at q.05 completed in approximately **18.8 minutes**. The declared
consecutive-sweep condition and the additional copied sweep both passed. Its
forecast and inverse transform are finite, the endpoint covariance is symmetric
with minimum eigenvalue about 1.27e-10, all final factors are accepted and zero
R warnings were recorded. The original legacy stopping condition remains
unsatisfied; the result explicitly records which numerical policy passed.

The two running cases have not passed the new criterion:

| Pilot | Completed iterations | Largest state-mean RMS change / allowed threshold | Assessment |
|---|---:|---:|---|
| AL-M-T1 q.05 | 222 | 0.82 | Passed, including the copied sweep |
| exAL-U-T1 q.05 | 233 | 5.88 | Improving; state changes remain above tolerance |
| exAL-M-T1 q.05 | 71 | 1,146 | Earlier in its slower iteration; several blocks still change |

A ratio above one fails this particular check. These residuals measure numerical
stability, not posterior error or comparative forecast quality. Over the preceding
25 sweeps, the largest state-mean RMS residual fell to about 57% of its previous
value for exAL-U and 36% for exAL-M. Improvement does not guarantee meeting the
fixed thresholds before the 300-iteration cap.

Two real-data 150-iteration checkpoints are now available: AL-M-T1 q.05 and
exAL-U-T1 q.05. Each exactly reproduces the earlier saved 256-by-28 forecast
matrix, with **maximum absolute difference zero**. The first 150 AL multivariate
health records also match exactly. This supports unchanged fitting and prediction
arithmetic through that checkpoint despite the new monitoring and stopping rule.
The running exAL-M trace likewise matched all available corresponding earlier
health records when compared during this audit.

The independently expanded objective at those checkpoints passed its arithmetic
check. Its classification remains a legacy augmented objective with a native
state proxy, not a certified full-model ELBO. A decreasing trace therefore is
not, by itself, evidence of a defective coordinate update or valid convergence.

## Health flags and resources

The AL case recorded inverse latent moments above the older diagnostic threshold
of 5,000; the maximum over its trace is about 14,181. The values remain finite,
the corresponding flags were already present in the earlier identical run, and
the numerical reviewer found no failed covariance or finite-value check. Large
inverse moments can arise for this latent distribution and are not automatically
an implementation error. Their appropriateness remains a targeted review item;
passing a local numerical rule does not establish posterior accuracy.

The 27 absent historical gauge observations are preserved by the observation
mask, not counted as a numerical failure. Observed likelihood counts remain
4,014 for the gauge, 5,469 for GloFAS including forecast members, and 4,097 for
NWM including forecast members. The two multivariate traces show zero
nonfinite-state flags and no scale–skewness freeze at their reviewed endpoint.

The detached supervisor and both remaining workers are alive, with no failure
in the current campaign. Resident memory is below 1 GiB per running worker;
the per-worker address-space limit is 8 GiB. About 266 GiB remains free on the
data filesystem, above its 30 GiB reserve. Retained campaign data are about
0.22 GiB, well below the 10 GiB cap. There is no storage or download blockage.

## California-time ETA

All times below are **PST on Wednesday, 16 December 2026**:

* exAL-U q.05: approximately **13:45–13:50** to return or reach its cap.
* Full three-pilot review: approximately **14:35–15:05**. The slower exAL-M
  case extrapolates to roughly 14:48 at 300 iterations using its observed mean
  speed, including setup. It may stop earlier if its declared checks pass.
* Each remaining pilot has a hard worker deadline at approximately **15:21**.
  That is a safety limit, not a convergence guarantee or an ETA.
* An ETA for all remaining 39 fits is conditional on a passing pilot review.
  Several further hours would be needed; a precise whole-campaign ETA is not
  justified before that decision and the first expansion timings.

## Next decisions

1. **Let the two active pilots continue under the frozen policy.** Do not
   restart the completed Gaussian or AL pilot fits. No new downloads or provider
   response is required for these approved numerical diagnostics.
2. **Review the pilot gate.** Require sustained residual checks, an actual
   additional state update, no scale–skewness freeze, accepted factor integration,
   finite predictions/inverse transforms and acceptable endpoint covariance.
   Keep legacy and new-policy outcomes distinct. Review the AL inverse-moment
   flag rather than silently suppressing it or treating it as a new crash.
3. **If all pass, allow the already configured expansion.** Run the remaining
   39 quantile constituents with at most six workers, reuse the three pilots and
   Gaussian results, and assemble all seven-quantile forecasts in compact form.
   Use the same numerical policy for every constituent. No future observations
   or forecast scores determine expansion.
4. **If a pilot caps or fails a check, hold the larger queue.** Identify the
   dominant residual and whether it is still decreasing, examine guards and
   checkpoint predictions, then propose a narrowly bounded continuation or an
   independently justified algorithm correction. Do not loosen tolerances merely
   to declare success or change statistical settings during this comparison.
5. **After numerical qualification, discuss the scientific handoff.** Review
   outstanding source decisions and approximation-validation needs before
   agreeing the seasonal validation/calibration design and approving larger fits.
   These numerical checks alone do not assess predictive coverage, posterior
   approximation accuracy or forecast skill.

**Recommendation:** wait for the monitored pilot decision before launching more
fits. The useful parallel audit is complete: input/source identities were
verified, returned AL output reviewed, real-data checkpoint parity checked and
residual behavior documented. The existing controller will expand or hold;
there is no unattended decision requiring the owner to act now.

## Evidence and reproduction

The [snapshot](quantile_iteration_health_20261216.json) binds the frozen trace
capture and independent returned-fit review. Reproduce the numerical summaries
without fitting or changing the controller:

```sh
python3 -B docs/model_audit/quantile_iteration_health_20261216_reproduce.py replay \
  --audit /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_iteration_health_20261216_r03
```

Use `python3 -B scripts/check_quantile_iteration_diagnostic.py` for live counts.
The [qualification plan](quantile_iteration_qualification_20261216.md) and
[execution record](quantile_iteration_execution_20261216.md) retain the original
policy and launch identities. This audit also corrects one documentation term:
the small fixtures contain **48 historical dates**, not 48 state coordinates;
the inspected multivariate fixture has 26 state coordinates. No fit, statistical
setting, source-acceptance decision or article file was changed by this review.
