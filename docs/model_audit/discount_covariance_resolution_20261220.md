# Reviewed discount-screen continuation after numerical covariance saturation

December 20, 2026. The owner explicitly instructed implementation of the health
check's finite recovery plan. This amendment changes numerical eligibility and
execution handoff, not model equations, priors, inputs, covariance bounds,
forecast simulation, WIS or assessment access. The original held batch is preserved.

## Diagnosis and its limits

The original core screen produced 54 qualified fits at all six screening origins
for nine complete profiles. Four attempted D=.995 cases repeatedly saturated
covariance bounds; two cases for that profile never started. An operator-reviewed
stop ended the stage at 11:15 a.m. Boston on December 20. The stage's SIGTERM
receipts describe that reviewed interruption, not six naturally completed failures.

Two deterministic initial-history filter replays on the original January 23,
2021 input bundle reproduced the difference without any variational fit:

| Discrepancy multiplier | Initial-history cap events | Terminal history innovation trace |
|---|---:|---:|
| .999 | 0 | .000126135 |
| .995 | 12,644 | 3,015,152.39 |

The first .995 cap occurred on October 1, 2008, in covariance propagation. Its
largest eigenvalue was approximately 100,239,168, exceeding the unchanged
100,000,000 cap; its leading eigenvector mass lay in the GloFAS discrepancy block.
All product histories begin in 1993, so missing entire early product histories
do not explain this observation. The same native code and initial source-scale
construction were used in both replays. The passes took 34 and 39 seconds.

This establishes an initialization/history-recursion problem for this candidate
under these fixed settings. It does not prove a general implementation error,
identify every cause of poor conditioning, or show that .995 is invalid for every
state block or model family. Trend and seasonal .995 candidates completed without
reported cap events. No native equation is changed as a speculative remedy.

Evidence: sibling runtime `discount_covariance_diagnosis_20261220_r01/report.json`;
source stage `discount_screen_execution_20261219_r01/01_core`; reviewed safety-stop
record in its `health_checks/20261220T161515Z` directory. The diagnostic script is
`scripts/diagnose_discount_covariance.R`. It runs only the initial historical
filter and prior-anchor mapping, not VB or forecast draws, and saves compact JSON.

## Exact numerical disposition

Set aside the entire D0p995 profile for this Gaussian screening amendment. Retain
four attempted stopped cases, two never-started cases, logs, claims and source
manifests. Do not relabel the predecessor batch as successful. Do not remove an
origin based on observed forecasting performance or retry either kind of case.
No other profile is excluded by this amendment.

All 54 remaining records must pass individual saved-output readback and preserve
the same six origins per profile. The original baseline contributes six saved
forecasts, producing a 60-record comparison of ten complete profiles. WIS, masks,
seven final quantiles, equal short/long horizon weighting, seeds, source release,
priors, discounts within each retained candidate and numerical acceptance remain
unchanged. Exclusion is based on numerical evidence before scoring the screen.
The exclusion is specific to this configuration, not a new universal prior rule.

## Finite execution sequence

| Step | Work | New fits |
|---|---|---:|
| Individual source readback | Validate the original 54 passed cases against their original manifests and receipts; preserve the whole-batch hold | 0 |
| Resolved core comparison | Reuse those 54 plus six baseline forecasts; score all ten profiles on the same origins | 0 |
| Conditional transfer/coefficient screen | Only if core WIS improves over baseline, execute the existing Z/P/B menu | At most 72 |
| Targeted joint settings | Existing four pair combinations, choosing D only from its retained menu | At most 24 |
| Calendar confirmation | Existing top-two rule over the remaining 15 calibration origins | At most 30 |
| Lambda screen | Existing {.97,.99,.995,.999} menu on up to two profiles | At most 36 |
| Lambda calendar confirmation | Only qualifying new combinations, at most two | At most 30 |

The continuation adds at most 192 fits. Including 58 attempted predecessor fits
(54 completed and four stopped), its cumulative ceiling is 250 attempts, below
the original 252-fit ceiling. The two unstarted D=.995 jobs remain unstarted.
A strict score improvement is a finite screening decision, not statistical
significance or a guarantee of generalization. If no core candidate improves,
finish after saved-output scoring. The protected assessment set stays untouched.

## Monitoring and resource use

Use the existing four-worker, single-thread supervisor with eight hours, 8 GiB
and 64 MiB per fit, a 20 GiB free-space reserve and the existing batch-retention
limits. Do not add jobs merely to keep hardware busy. The existing local route
is qualified; another remote setup is unnecessary for this finite continuation.

A new operator-safety guard checks recent native progress. Three distinct
successive logged iterations at or after iteration three with positive covariance
cap counts hold the entire batch for review. It does not rewrite convergence,
change a forecast, automatically declare a candidate invalid, or trigger retries.
It distinguishes upper-cap saturation from ordinary lower-floor regularization.
The previous .995 pattern would have been held after a few sweeps instead of
consuming many further iterations. The guard and reviewed exclusion are explicit,
data-informed amendments to operational monitoring, not an original preregistration.

After any hold, preserve all returned outputs and inspect evidence before another
continuation. Finite batches stop on failure; no setting adjustment, automatic
restart, further feature search, AL/exAL fitting, assessment scoring or manuscript
replacement follows implicitly.

## Reproducibility and checks

The isolated continuation checkout leaves the predecessor's code and runtime
unchanged. The policy binds the original batch, terminal hold, exactly 54 qualified
records, the six excluded case dispositions, the covariance diagnosis, amended
candidate menu, source inputs, Git revision, controller code and owner instruction.
A separate source registry records individual qualification without asserting
whole-batch success. Existing duplicate-claim protection and predecessor-ID
rejection prevent repeating completed or stopped fits.

Only checks relevant to the changed handoff are required: exact 54/6 disposition,
complete common-origin coverage, source hash/readback, Python/R scope binding,
rejected restored/widened profiles, guard behavior, and unchanged numerical kernels
and scoring calculations. Native constructor tests are reused; no fitting pilot
or repeated broad mathematical audit is introduced. Actual resolved readback and
scoring count as the deliverable, rather than being rerun as a separate pilot.

## Interpretation and remaining scientific work

PI/.99 is the current completed full-calendar Gaussian leader. Its aggregate WIS
.619208 improves over PAI .646791 and P0 .719938, but only six of 21 origins beat
persistence despite a 2.29% aggregate gain. Nominal 90% coverage remains 85.3%.
These remain adaptive calibration results with overlapping forecast windows.
Numerical qualification cannot establish predictive superiority or VB posterior
accuracy. Do not add model complexity until this finite screen is reviewed.

After full-calendar confirmation, serious candidates need AL/exAL confirmation,
comparable EMOS and seasonal-climatology baselines, and protected assessment.
Nothing here changes the authoritative article results. The final continuation
report must state the excluded profile and numerical limits, not silently present
the amended search as the original complete grid.
