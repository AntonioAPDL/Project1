# Completed Gaussian screen: results and next decisions

Checked December 18, 2026, **08:50 EST (Boston)**. The approved screen and its
saved-output closeout are finished. No fitting or closeout process remains alive;
the terminal receipts agree with the process-aware status readers. This is the
completion review of the existing finite batch, not a new diagnostic stage.

## Health and scope

| Component | Completed | Remaining | Result |
|---|---:|---:|---|
| Approved additional Gaussian M-T1 fits | 17/17 | 0 | All numerically qualified |
| Original matching case reused | 1/1 | 0 | Preserved original run ID and previous independent readback |
| Combined six-origin, three-lambda screen | 18/18 | 0 | Complete comparison grid; no failed or held case |
| Saved-output closeout | 18/18 | 0 | Input identities agree across lambdas within each origin; saved-forecast readback passed |
| Active / queued fits | 0 / 0 | 0 | Both controllers exited normally |
| Calibration scoring / candidate selection | Not started | Protocol agreement required | No verification outcomes read or performance ranking made |
| AL/exAL production comparisons and wider study | Not started | Separate approved batches required | Not part of this 18-case authorization |

Fitting finished **02:30:31 EST, December 18**; closeout finished **02:31:42 EST**.
There is no outstanding ETA for this batch. The fitting controller used about
**2.98 hours** for the 17 additional cases with at most four single-thread workers.
Individual wall times were **34.86–36.88 minutes** (median 36.37), and maximum
observed per-job RSS was **1.252 GiB**. Retention at completion was **13.89 MiB**
for the new-fit runtime and **0.475 MiB** for closeout; the separately preserved
original case is not included in the former. Available disk was about **233 GiB**
at this check. This is available filesystem space, not a new storage allocation.

The exact scope remains Gaussian **N-M-T1**, P0 precipitation/soil with direct
regression and transfer, history beginning January 1, 1993, and
lambda = {0.95, 0.97, 0.99}. Other settings are those of the approved first job.
The six origins are January 23, March 24, May 23, July 22, September 20 and
November 19, 2021. This does not establish production readiness of every variant.

## Numerical interpretation

All 18 fits completed 50 sweeps, meeting the approved minimum and stopping
criteria. Warnings were absent; forecast state covariances passed the positive
definiteness checks. The maximum relative residual after one additional undamped
observation-variance update was **3.84e-13**; the corresponding forecast-covariance
residual was **3.51e-6**, both below the **2.5e-4** review threshold. Exact saved
forecast replay was already checked within each job, with the original case's
independent readback reused. The closeout checked records and common inputs,
rather than refitting or drawing another forecast sample.

The saved logs show no covariance cap, floor or projection interventions in the
50 reported sweeps. The two logged stopping criteria became and remained
satisfied by iterations **14–21**, depending on the case. This is a descriptive
observation at the logs' precision: intermediate forecast equivalence and the
extra-update checks were not established at those earlier iterations. Keep the
approved 50-sweep policy for this release; do not repeat the completed screen to
investigate a shorter minimum now.

These checks establish numerical eligibility at the stated settings. They do not
establish global optimization, exact-posterior approximation accuracy or
out-of-sample predictive performance. No MCMC comparison was performed here.

## Important saved-forecast finding: dry-period zero mass

The approved support rule is **clip_zero**: negative inverse-transformed draws
are set to zero, before computing the seven reported quantiles. Each case has
2,000 marginal draws at each of 28 leads, giving 56,000 values. The following
percentages pool those values equally across leads; they are not percentages of
observed zero-discharge days or estimates of forecast accuracy.

| Origin | Zero draws, lambda .95 | Zero draws, lambda .97 | Zero draws, lambda .99 | Leads with zero median (.95 / .97 / .99) |
|---|---:|---:|---:|---:|
| 2021-01-23 | 0.009% | 0.013% | 0.002% | 0 / 0 / 0 |
| 2021-03-24 | 0.448% | 0.404% | 0.600% | 0 / 0 / 0 |
| 2021-05-23 | 6.91% | 8.29% | 12.30% | 0 / 0 / 0 |
| 2021-07-22 | 43.98% | 46.92% | 49.09% | 0 / 6 / 15 |
| 2021-09-20 | 42.20% | 43.83% | 45.46% | 0 / 2 / 6 |
| 2021-11-19 | 4.37% | 4.54% | 3.92% | 0 / 0 / 0 |

The dry-period behavior is substantial, not an isolated extreme draw. At
lambda .97, July's zero fraction is 41.36% at leads 1–8 and 49.14% at leads 9–28;
September's corresponding values are 47.86% and 42.22%. The saved Gaussian
log1p-scale location is below zero at eight July leads for .97 and fourteen for
.99. September has one and seven such leads, respectively. Thus the saved
locations near or below zero explain why the current rule creates a large atom
at zero; the finding does not require attributing it to a numerical failure.
Sampling explains why counts of zero medians and negative locations can differ.

Clipping and truncating are different predictive distributions: clipping retains
the negative-tail probability as an atom at zero, whereas truncation conditions
on the allowed support. Neither a silent switch nor an automatic refit is
justified by this table. Keep the saved baseline, agree the support treatment
before scoring, and report its dry-period calibration. The mathematical
location on the log1p scale is not an expectation on the discharge scale. The
descriptive export's state standard deviation excludes observation variance and
must not be presented as the total predictive standard deviation.

Larger lambda increases the dry-period zero mass in this particular screen, but
the table cannot identify an optimal lambda. Lambda changes the transfer
response; keeping the immediate-coefficient prior fixed also changes the induced
long-run-gain prior. Avoid attributing the comparison solely to persistence.

## Finite next plan

| Order | Decision or work | Completion condition |
|---|---|---|
| 1 | Agree the scoring protocol and support treatment. Recommend retaining this explicit clipped baseline, discharge-scale seven-quantile WIS, matched observations/quality masks, and the proposed equal weighting of mean scores at leads 1–8 and 9–28. Define missing-group, failure, practical-gain and tie rules before examining scores. | One approved protocol; no new model fits. The proposed 2% practical improvement and any numerical tie tolerance remain decisions, not adopted facts. |
| 2 | Score the existing 18 forecasts on their six calibration origins only, once authorized. Report paired WIS, quantile loss, coverage and width, with wet/dry and horizon summaries. Check the consequences of zero mass against observed calibration outcomes. | A complete paired comparison including difficult cases, with at most two serious nominees or a documented tie retaining the .97 baseline. Do not select from clipping rates or the fitted objective. |
| 3 | Agree the applicable AL/exAL residual-width priors, skewness treatment and a finite confirmation budget. Carry over the proposed physical structure as a nominee, rather than assuming Gaussian rankings transfer to quantile models. | An explicit bounded production proposal. Two nominees across six origins and seven quantiles in AL and exAL would require at most 168 constituents for M-T1, not an authorized queue. |
| 4 | After approval, confirm nominees, then complete the agreed calibration comparison across model variants and all eligible calibration origins. Retain a pooled rule; consider only one restrained seasonal uncertainty challenger with a pooled fallback. | Selection frozen before assessment outcomes are used; no expansion driven by assessment results. |
| 5 | Assess the frozen specifications on the separate eligible assessment origins and review the resulting release before replacing article/reference results. | Separate fitting/release approval, complete comparison and preserved previous release. |

The six-origin screen is an economical nomination stage, not the final calibration
or assessment sample. The adopted input release remains **47 origins**: 21
calibration, two separation, 20 assessment and four illustrations. Overlapping
28-day forecast windows preclude treating all origin-lead pairs as independent
replications. The final protocol should retain paired comparisons and account
for temporal dependence in uncertainty summaries. The small, partly
version-confounded seasonal sample does not support independent large parameter
grids for wet and dry periods.

**Recommendation: do not wait for a computation or provider response, and do not
launch another diagnostic batch.** Resolve item 1 next. Useful independent work
is specifying the correct-reach, UTC-aggregated EMOS calibration archive and its
eligibility requirements. Existing article-era EMOS inputs do not automatically
match the new NWM reach/time convention. Do not use that separate preparation
as a prerequisite for scoring these already saved calibration forecasts, or
launch an additional acquisition/fitting campaign merely to occupy hardware.

## Evidence and reproduction

The [execution pointer](../../config/current_gaussian_screen_execution.json) and
[closeout pointer](../../config/current_gaussian_screen_closeout.json) now include
terminal receipt references; their original launch and approval bindings remain.
The [decision pointer](../../config/current_calibration_decision_packet.json)
binds this review's health snapshot and descriptive report. Frozen execution and
closeout checkouts, input manifests and all fitted outputs remain unchanged.

Runtime readouts are in
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/completed_gaussian_screen_20261218_r02/`:

- `health.json`: checked time, process-aware terminal states, completion counts,
  final receipt hashes, disk snapshot and the owner's supplemental confirmation.
- `report.json`: descriptive script/input/output hashes and explicit absence of
  scoring, forecast regeneration, selection and new fitting.
- `case_descriptions.csv`: all 18 cases, zero fractions, zero-median counts,
  log1p-scale interval widths, cost and logged stabilization summaries.
- `lead_descriptions.csv`: 504 lead records, with zero fraction, saved log1p
  quantiles and Gaussian state location/standard deviation. No gauge outcomes.

The descriptive reader used existing forecasts/replay marginals and progress
logs only. All 18 fractions agree with their recorded clipped-value counts;
the 18 unique cases and 504 leads are present. Forecast/replay hashes were
checked against the existing references where available; the reused case's
replay is separately bound in this descriptive report. The script passed its
finite-value, shape, scope, count and metadata assertions. No native numerical
test suite was repeated because the model implementation did not change.

Reproduce into a **new** output directory (the reader refuses an existing one):

```sh
Rscript --vanilla scripts/summarize_completed_gaussian_screen.R \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gaussian_screen_closeout_20261217_r01 \
  /absolute/new/descriptive-output
```

No manuscript, model setting, fit, verification score or reference release was
changed by this review. Numerical completion closes the approved batch; broader
calibration agreement remains pending.
