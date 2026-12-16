# Bounded real-data diagnostics and conditional reporting

Updated December 15, 2026, Pacific time. This is the implementation of the
numerical preparation stages in the [seasonal planning discussion](current_calibration_planning.md).
The diagnostic queue is running. It is not a calibration search, source
acceptance decision, article update or replacement of reference fits.

## Decisions and changes to the earlier plan

The owner explicitly approved (1) diagnostic-only use of current candidate
archives from **2010-01-01 through 2021-01-23**, without adopting their
historical-availability claims, and (2) qualification of the structured joint
scale–skewness candidate for exAL and exact inverse-gamma scale updates for AL,
with explicitly labelled near-static fixture settings. This resolves the first
two diagnostic decisions in the earlier discussion. It does not resolve the
season definition, feature menu, prior interpretation, objective or parameter
selection protocol.

We reuse the completed 51-origin numerical input release, 918 input mappings,
45 main synthetic constituent fits, six capture-parity fits, nine synthetic
compact forecasts and 18 masked-verification sidecars. Repeating the entire
synthetic campaign or collecting the inputs again is unnecessary.

The principal refinement is to **review increasing numerical coverage before
launching every constituent**. A single 48-state fixture fit will additionally
verify that the newly scoped adapter preserves the old synthetic branch
exactly. A returned iteration-capped fit remains capped, irrespective of
whether its predictive draws look reasonable. No forecast score is used to
change the diagnostic settings or to permit expansion.

## Final finite sequence and acceptance conditions

| Stage | Cumulative distinct fits | Work and decision |
|---|---:|---|
| Input preparation | 0 | Bind the existing numerical release, select the approved 4,041-state calendar, prepare one shared input and identity-checked views for all nine variants. Preserve missing-source observations. |
| Sentinels | 2 | Gaussian M-T1, then exAL M-T1 at probability 0.50. Measure actual numerical status, finite predictions, covariance, factor acceptance, time, memory and output. |
| Compatibility | 2 real + 1 small synthetic | Reuse the old exAL M-T1 median fixture; run four sweeps and require exact forecast, endpoint and effective-control parity with its retained result. No new real input or parameter choice. |
| Median coverage | 9 | Reuse both sentinels; add the remaining Gaussian variants and AL/exAL medians. Cover U-T1, M-T0 and M-T1. |
| Tail coverage | 21 | Add probabilities 0.05 and 0.95 for all six AL/exAL variants. Review tail-factor support and numerical behavior before filling the grid. |
| Complete synthesis | 45 | Add 0.20, 0.35, 0.65 and 0.80 for each quantile variant. Export each complete seven-quantile synthesis and the three Gaussian forecasts through the existing compact finalizers. |
| Closeout | 45 maximum | Review the numerical evidence and limitations. Preserve a held stage rather than automatically retrying, retuning or calling it qualified. Stop before calibration agreement. |

Each expansion requires all preceding registered receipts, their hashes and a
numerical review. The supervisor requires finite forecast matrices, finite
inverse transformations, acceptable endpoint covariance, the existing stopping
criteria, accepted quantile-factor integration, and no unresolved warnings.
It stops on a solver failure, a cap, a failed check, an incomplete attempt,
changed evidence or a resource limit. Successful checks authorize only the
next diagnostic stage. They never set source acceptance or production
qualification to true. The existing stopping rules are not a guarantee of a
unique optimum, correct posterior approximation or predictive calibration.

If a stage stops, inspect its log, factor evidence, requested/effective controls
and forecast-only result first. A justified software correction requires a new
frozen attempt; keep the original failure. A different numerical cap, method,
prior or model specification must be named explicitly. Do not manufacture
convergence by relabelling a cap or by selecting settings using future scores.

## Common diagnostic specification

All nine variants use the same prepared calendar, observations, PPT/SOIL
features and issued product forecasts. Direct regression and the transfer
function remain active under their declared model definitions. M-T0 removes
only the forecast transfer mechanism; it retains direct regression. U quantile
prediction uses the agreed recursive discount evolution. NWM is absent after
its available eight-day horizon, while GloFAS and the forecast weather inputs
retain the full 28-day target calendar.

The fixture uses lambda 0.97, discounts 0.9999, c = 1, epsilon = 365, and direct
coefficient prior variance 0.7. Quantile fits have at most 150 sweeps, at least
10 sweeps/updates, and 256 forecast draws. Structured integration uses orders
8, 16, 32, 64, 128 and 256 with tolerance 1e-7. AL uses its exact scale factor.
Gaussian fits use the existing native filter/smoother and prior conventions;
the univariate closed-form route records its own proper variance prior.
Actual controls and prior values accompany every result. These numbers are
**diagnostic constants**, not selected or recommended calibration settings.
Near-static discounts cannot by themselves guarantee good forecasts. Epsilon
365 is not asserted here to equal 365 independent historical observations.

No fabricated climate-index files or synthetic observations are supplied as
real input. The old synthetic guard remains intact. A separate manifest-bound
real-data guard checks the approved dates, source disposition, identity,
cold-start rule and integration scope. State updates, missing-observation
handling and forecast projection use the previously checked implementations;
this change does not substitute a new mathematical algorithm.

## Resource limits and background operation

Runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/real_data_diagnostic_20261215_r01`.

The campaign uses one solver process and one BLAS thread at a time, with an
8 GiB address-space limit, 4 GiB retained-data cap, 30 GiB free-space reserve,
two-hour limit per fit, and a 24-hour deadline measured from the original
snapshot creation. The supervisor polls the original sentinel controller
before acquiring the model-worker lock. It never starts a duplicate fitter.
Its separate frozen source records orchestration/report improvements; fit
workers continue using their original immutable source snapshot.

The detached supervisor has a durable launch record, log and lock. It checks
and reports each completed stage, then either continues under the fixed
conditions above or writes `supervisor_result.json` with its hold reason.
A successful process exit or factor quadrature flag is not substituted for
whole-fit numerical status. No repeated automatic restarts are configured.
The 24-hour limit may stop an unfinished queue; 45 is the maximum registered
coverage, not a completion promise.

## Retained outputs and checks

Keep only forecast draws, actual controls and input bindings, small endpoint
moments, numerical/factor diagnostics, receipts, source identities and resource
logs. No historical draw arrays or full fit workspaces are written by these
workers. The Gaussian fitter can still create historical draws in memory;
this preparation does not claim to have removed that computation. Endpoints
are moment summaries, not an exact restart file or a posterior trajectory.

The read-only reviewer validates receipts, common prepared-input identity,
forecast dimensions/calendar, finite values, covariance and numerical status.
A complete model forecast is exported only with all its required constituents.
It is read back using the existing compact validation code. No future gauge
observations, scores, rankings or selection results are attached. The PDF uses
**log(1 + discharge)** throughout and distinguishes a single fitted quantile
model's predictive distribution from the complete seven-quantile synthesis.

An early exploratory Gaussian report exposed a PDF-font substitution for an
em dash; the frozen reporting implementation uses a plain dash. That report
is not the subsequent stage-review authority.

## Seasonal/conditional reporting implemented in parallel

[R/calibration/conditional_verification.R](../../R/calibration/conditional_verification.R)
requires an explicit season definition, definition identity, study role and
minimum-origin display threshold. It has no adopted season or selection rule.
It reports issue-season and, separately, target-season diagnostics in leads
1–8 and 9–28. Forecasts crossing a calendar boundary are tested explicitly.

The reporter requires the same observations, eligibility masks and case
identities across methods. It keeps requested and excluded counts, eligible
origins and distinct target dates. WIS on discharge and log1p scales, interval
coverage/width/score, quantile reliability and check loss are averaged within
origins before being averaged across origins. Empty groups remain unavailable;
sparse groups are labelled descriptive. It assumes neither independence nor
precise interval coverage from a small group and performs no selection.

A replay harness uses all nine existing synthetic forecasts at both horizons
and both calendar bases without refitting. Its first attempt correctly refused
a source-path provenance mismatch when using a different reader location. The
successful replay uses the exact immutable reader named by the older evidence;
that correction changes neither the forecasts nor verification values. The
successful receipt is in
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/conditional_reporting_20261215_r02/receipt.json`.

## Observed results and remaining work

At the recorded launch review, Gaussian M-T1 returned in **390 seconds**, with
22 iterations, no warnings and about **722 MiB** peak resident memory. Its
status was `parameter_change_and_objective_stabilized`; final state refresh was
recorded. One extra factor-update consistency check gave maximum relative
residuals 9.37e-10 for the variance mean and 1.05e-6 for forecast covariance.
Those residuals remain visible and are not a claim of exact fixed-point
convergence. Historical observed counts were 4,014 gauge, 4,041 NWM and 4,041
GloFAS; the missing gauge days were not imputed as observations.

The exAL median sentinel is running; later stages are conditional, not yet
completed. Live counts supersede this dated launch snapshot. Focused checks
passed 31 Python cases and 152 R assertions across the new checks and the
existing verification/handoff checks; the retained full synthetic campaign is
reused separately. The compatibility solver check remains queued until the
active real-data worker releases its lock.

Before the large calibration study, still resolve scientific source acceptance,
review the real-data numerical evidence, specify the bounded seasonal/pooled
candidate rules and fallback, priors/features/lambda/discount menu, common
objective and weighting, eligibility/failed-fit treatment, stability checks,
chronological freeze and finite compute/storage budget. A wet-season pilot at
one origin does not validate seasonal adaptation, full-1993 runtime, all
product regimes or posterior approximation accuracy. Further diagnostic scope
and any full-history replacement fits require their relevant explicit decision.
No article files or reference forecasts are changed here.

## Reproduce and monitor

From the repository:

```sh
python3 -B scripts/check_real_data_diagnostic.py
python3 -B scripts/qualify_real_diagnostic.py status --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/real_data_diagnostic_20261215_r01
python3 -B -m pytest -q tests/python/test_real_diagnostic_controller.py tests/python/test_real_diagnostic_supervisor.py tests/python/test_precalibration_controller.py
Rscript --vanilla -e 'for(f in c("tests/testthat/test_real_diagnostic.R","tests/testthat/test_real_diagnostic_report.R","tests/testthat/test_conditional_verification.R","tests/testthat/test_calibration_verification_scores.R","tests/testthat/test_calibration_producer_handoff.R"))testthat::test_file(f,reporter="summary",stop_on_failure=TRUE)'
```

Use a new runtime for an independent rerun. `init` creates the input/source
manifest; `run --stage sentinel` executes the first two fits. The supervisor's
`prepare` freezes the separate review/control code and its `run` command waits
for an already active sentinel, verifies compatibility, then advances only
through the finite checkpoints. Do not run another controller beside the
existing supervisor. Its launch identity is in `supervisor_launch.json` and
its current activity is in `supervisor.log`.
