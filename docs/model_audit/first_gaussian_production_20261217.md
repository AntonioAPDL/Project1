# First approved full-history Gaussian job

December 17, 2026 (Boston date). The owner instructed implementation after the
[complete one-job proposal](first_calibration_job_decision_20261217.md) and its
approval boundary were presented. The [approval record](../../config/first_gaussian_job_approval_20261217.json)
records that instruction and the restricted interpretation: **one** Gaussian M-T1
job, not a calibration grid, assessment or article replacement. It binds the exact
previous proposal; no scientific or numerical settings have been changed.

## Completed result and independent readback

The single approved job finished at **11:01:46 p.m. EST, December 17, 2026**,
with exit code zero and status `COMPLETE_QUALIFIED_UNSCORED`. **One fit is complete;
zero are active, queued or remaining under this approval.** The explicit subsequent
owner confirmation is preserved alongside the original execution approval.

| Quantity | Observed result |
|---|---|
| History / iterations | 10,250 state dates from 1993; 50 sweeps |
| Wall time / native fit time | 35.98 / 35.56 minutes |
| Peak child RSS | 1,284,596 KiB, approximately 1.23 GiB |
| Retained at execution completion | 837,415 bytes, approximately 0.80 MiB |
| Native stopping metrics | Objective-proxy change 1.41e−8; maximum relative parameter change 4.28e−11 |
| Extra undamped update residuals | Variance 9.36e−15; forecast covariance 3.21e−6; both below 2.5e−4 |
| R warnings / logged covariance interventions | Zero / zero |
| Forecast export | 2,000 draws × 28 targets; all seven type-7 quantiles preserved |
| Saved replay | Independent fresh-process regeneration reproduces the saved forecast exactly |
| Covariance readback | All retained forecast covariances positive definite; minimum eigenvalue 1.59e−7 |
| Nonnegative support | Seven of 56,000 values clipped, 0.0125%, under the declared policy |
| Scores / verification outcomes | Absent; no predictive skill assessed |

The [execution pointer](../../config/current_first_gaussian_execution.json) now
binds the final receipt, numerical review and independent readback. The latter
rechecks every bound code/input identity, reads the compact record, regenerates
forecasts from the saved marginals/factor, recomputes both raw and log1p quantiles,
and checks retained covariance positivity. It starts **no new fit** and saves no
duplicate input bundles or forecast matrices. The reproducible review script,
small summary CSV and report are in
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/first_gaussian_completed_review_20261217_r01/`.

Across the 28 leads, forecast medians range from 1.22 to 4.88 cubic metres per
second and 95th percentiles from 2.58 to 8.67. These describe a finite saved
forecast, not evidence of accuracy, coverage or superiority to other methods.
This result qualifies this **one Gaussian M-T1 specification/origin** numerically;
it does not qualify all model families, cutoffs, posterior intervals or priors.

## Recommended next decision after completion

The [subsequent handoff review and exact batch proposal](gaussian_screen_handoff_20261217.md)
now implement the missing numerical-review/status link and make the next
Gaussian-only allocation concrete. The original completed fit remains unchanged;
17 additional fits remain proposed, not approved or queued.

There is nothing to wait for in this batch, and no reason to repeat it. Do not
launch a replacement diagnostic queue. Use the completed result and the existing
finite prior/protocol packet to settle the candidate allocation, scoring/support
rules, chronology, failure rules and computation budget before wider calibration.

1. **Review the Gaussian minimum-iteration policy before multiplying its cost.**
   Both native thresholds first passed at sweep 19 and remained satisfied through
   sweep 50. The approved minimum required 31 additional sweeps. A proposed
   minimum of 20, retaining all native tolerances and the extra-update acceptance
   checks, is an efficiency option for future Gaussian jobs; it is not applied
   retrospectively or established as safe for every likelihood/candidate. Do not
   tune numerical stopping by forecast scores. This is a protocol decision, not
   a reason to refit this completed job as another benchmark.
2. **Keep reuse honest.** Under the unchanged specification and numerical policy,
   this job can supply the lambda-.97/first-origin entry of the proposed Gaussian
   screen. If a changed policy prevents exact reuse, retain it as qualification
   evidence. Do not relabel it as a minimum-20 run or assume forecast equivalence
   at sweep 19: those intermediate forecasts were not retained.
3. **Budget the next finite batch from measurements.** At this one job's cost,
   17 additional comparable Gaussian jobs would use about 10.2 serial hours.
   This is a conditional planning estimate, not a measured screen or an ETA for
   AL/exAL. Other origins/settings can require more sweeps. Agree a small worker
   count against actual server capacity when approving that batch; do not queue
   all variants merely because one Gaussian case passed.
4. **Complete protocol decisions rather than more generic numerical checks.**
   Retain the 21/20 proposed calibration/assessment scope, finite candidate menu,
   pooled baseline and restrained seasonal challenger. Gaussian nominations still
   need confirmation in AL/exAL. Qualify each remaining production route within
   its first approved actual candidate job; reuse completed mathematical/component
   tests rather than reopening them.
5. **Parallel work should address a real dependency.** Correct-reach/UTC EMOS
   training-input preparation and protocol review can proceed independently under
   defined scopes. Neither requires another Gaussian fit or opening assessment
   outcomes. The wider fit batch and quantitative baseline fits remain pending
   agreement and explicit authorization.

The supervisor exited normally and removed only its disposable scratch directory.
All compact results, frozen inputs and previous article references are preserved.
No new fitting job was launched by this health check.

## Final execution plan

| Stage | Action | Exit |
|---|---|---|
| Approval and code | Verify the bound proposal, source chain, approval scope and unchanged native code | Exact one-job identity; refuse another origin, candidate or increased budget |
| Inputs and controls | Use the adopted reader for January 23, 2021, map only N-M-T1, reconstruct native constants | 10,250 states from 1993; gauge ends T−1; actual features, masks and all controls agree |
| Backend | Compile the existing C++ source under one compilation worker; record package and source identities | Both native exported functions loaded; no silent R fallback |
| Fit once | Atomically claim the approved fit, then call the unchanged Gaussian fitter | Maximum 500 sweeps under the existing numerical tolerances |
| Numerical review | Check native stopping, covariance positivity, warnings and extra undamped update residuals | Qualified or held for review; no automatic retry or tolerance relaxation |
| Compact export | Preserve forecast replay, traces, endpoint and the unscored 2,000-draw forecast; reload and compare | Exact forecast reproduction; no historical state or draw cubes retained |
| Monitor and stop | Detached supervisor enforces bounds and writes live/final receipts | One returned fit or explicit stopped/failed state; no next job launched |

The candidate remains P0 precipitation/soil with direct regression and transfer,
lambda .97, log1p residual-IQR reference .5, native Gaussian M variance IG(3,
0.36736730917628785), the stated near-static discount profile, direct variance .7,
c=1 and epsilon=365. The exact seasonal, stabilization, seed and IW settings are
in the unchanged proposal. They are authorized **for this one job**, not selected
as winners for all cutoffs or model families.

## Resources and persistence

The detached local supervisor retains its own log and launches the R worker in a
separate process group. It runs independently of the chat connection. One thread
is enforced for numerical libraries and compilation; the worker inherits an
8 GiB address-space limit. The supervisor enforces the eight-hour wall ceiling,
64 MiB retained-output limit and 20 GiB free-space reserve. The first local job
measures serial production cost; Hummingbird is not needed for this single job.
No unmeasured independent-fit queue is launched.

The R temporary directory is a job-owned scratch folder. Transient compiler files
are not retained evidence and are removed by the supervisor after the worker exits.
All shared input archives and frozen evidence directories are preserved. An
immutable, atomically created fit claim prevents duplicate numerical fits even
when the controller is launched twice. A failure before the claim may be repaired
with a new runtime; once the actual fit is claimed, this approval permits no retry.

Current status is read from the runtime rather than inferred from an old planning
flag. It includes controller liveness, completed native sweeps and the worker's
phase. A missing live controller cannot be reported as a healthy running job.
No exact iterative restart is promised. Resource limits are ceilings, not an ETA.

## Scientific and output boundaries

The accepted source manifests and original preparation flags remain immutable.
A separate approval context authorizes this particular execution; it does not
retroactively promote all preparation views or weaken the synthetic/quantile
diagnostic guards. The existing native statistical updates and covariance formulas
are unchanged. The active dimensions are checked from the fitted registry: 26
through forecast day eight, then 19.

Qualification requires the native convergence flag, finite forecasts,
positive-definite forecast state covariances and IW scales, no R warnings, and
extra-sweep relative residuals no larger than 2.5e−4 for variance and forecast
covariance. Warnings and unmet criteria yield a held result. The partial objective
proxy retains its actual meaning; this does not assess posterior approximation
accuracy or predictive skill.

The native fitter generates only four diagnostic state draws. The established
forecast adapter separately regenerates 2,000 draws from the fitted forecast
marginals and gauge variance factor. Those predictions must equal predictions
from the serialized small replay exactly at the same seed. This saves storage
without replacing the predictive distribution by a four-point cache. Retained
records include actual effective constants, source/code/input identities, endpoints,
native numerical traces and stabilization summaries; no complete fitted workspace
is written. Export/readback failure is not mistaken for successful qualification.

No future gauge outcomes are used for scoring, no candidate ranking is performed,
and no article or reference result is changed. Subsequent calibration reuse is
conditional on matching inputs, code, model, prediction and numerical settings.
If the first fit is held or fails, review its compact diagnostics before proposing
another job; do not reopen unrelated completed investigations.

## Verification and reproduction

Focused tests cover exact proposal-to-native constants, rejection of numerical
failures and warnings, positive-definite covariance requirements, source checksum
changes, progress parsing, environment isolation, scratch accounting and refusal
of unapproved launches. These use constructors and analytic fixtures, with no new
model fits. Earlier 469 control/replay assertions and complete input checks are
reused because their dependencies did not change.

```sh
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_first_gaussian_job.R",stop_on_failure=TRUE)'
python3 -B -m unittest discover -s tests/python -p test_first_gaussian_job.py -v
python3 -B scripts/first_gaussian_job.py status --runtime /absolute/job/runtime
```

The [execution pointer](../../config/current_first_gaussian_execution.json) binds
the approval and runtime. Launch uses that approval once, creates a fresh runtime,
and freezes the executed code and direct input references. Final receipts report
the actual exit status, fit count, maximum child RSS, elapsed time and retained
bytes. The next scientific decision follows that result; it is not an automatic
expansion to the remaining cutoffs.
