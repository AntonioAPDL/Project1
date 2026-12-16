# Quantile numerical qualification execution — 16 December 2026

Implements the [final qualification plan](quantile_iteration_qualification_20261216.md).
This record covers implementation, small-case verification and monitored launch;
the real-data numerical conclusions remain pending. Live counts take precedence
over the timestamped [execution snapshot](quantile_iteration_execution_20261216.json).

## What changed

Added an explicit diagnostic stopping policy based on consecutive changes in
state means, state/innovation covariances, each source's scale and skewness,
consumed factor moments and latent moments. The legacy objective and stopping
flags remain recorded. An independent observed-cell expansion checks objective
arithmetic without claiming a certified full-model ELBO. One further sweep on a
deep copy checks numerical stability and proves that the returned fit and RNG
stream remain unchanged.

The opt-in adapter changes only numerical termination and observation. Existing
callers retain the legacy stopping condition. No statistical update, lambda,
discount, predictor or prior setting was selected or modified in this stage.
The new campaign retains the approved near-static diagnostic constants and
the same 4,041-day input, from 2010-01-01 through 2021-01-23.

## Verification completed

* **20 Python tests** passed across the new campaign and existing diagnostic
  controller/supervisor suites. These cover scope restrictions, numerical holds,
  modified receipts, missing evidence, warnings and qualified Gaussian reuse.
* **72 R assertions** passed across the iteration monitor, real diagnostic and
  report suites. Checks include equal-norm movement, source cancellation,
  covariance changes, unchanged RNG sequences, objective arithmetic, explicit
  policy opt-in, consecutive-sweep reset and the copied-sweep requirement.
* **Six actual small fits** passed: exAL-U-T1, AL-M-T1 and exAL-M-T1, each at
  four and five sweeps. All four-sweep forecasts, endpoints and controls were
  exactly identical to retained references; the copied fifth sweep exactly
  matched the separately executed fifth sweep in all three cases.
* **Three further route fixtures** passed for AL-U-T1, AL-M-T0 and exAL-M-T0.
  Their four-sweep forecasts/endpoints/controls also exactly matched the saved
  references. Together the fixtures exercise all six quantile variants and all
  three driver routes without changing statistical equations.
* The new prepared real-data input is **byte-identical** to the previous
  diagnostic input. All three Gaussian results passed the new startup review
  and were re-exported without refitting. Their original results and receipts
  remain unchanged.

The small comparisons establish implementation parity at their declared settings;
they do not establish posterior accuracy, predictive coverage or forecast skill.

## Preserved attempts and corrections

No failed or obsolete attempt was deleted or overwritten:

1. `iteration_fixture_20261216_r01` exposed an observer assumption that initial
   and completed-sweep state dimensions match. The observer now starts its
   comparison between two completed sweeps. No model equation changed.
2. `iteration_fixture_20261216_r02` passed the first six comparisons. The final
   `iteration_fixture_20261216_r03` repeats them with innovation-covariance
   observation and source-bound receipts. Additional route checks are in
   `iteration_route_fixtures_20261216_r01`.
3. `quantile_iteration_20261216_r01` stopped during Gaussian receipt loading:
   the controller passed a reference object where a file path was required.
   No fit started. The correction has a dedicated regression test, and the
   successor also runs a complete Gaussian reuse/export review before fitting.

All runtime names above are under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`.

## Active bounded campaign

Current runtime: `quantile_iteration_20261216_r02`.
The frozen detached supervisor started three pilots at **13:21:31 PST**:
exAL-U-T1 q.05, AL-M-T1 q.05 and exAL-M-T1 q.05. Each has at most 300 retained
sweeps plus one copied witness, an 8 GiB address-space limit and a two-hour
worker deadline. The controller will hold if the declared checks fail. Passing
all three permits at most six concurrent workers for the remaining 39 quantile
constituents. All 42 quantile constituents will then use the same stopping rule;
the three unchanged Gaussian results are reused separately.

The 48 GiB memory reservation, 30 GiB disk reserve, 10 GiB retained-data cap and
24-hour campaign limit are checked automatically. One BLAS/OpenMP thread per
fit and isolated native caches avoid oversubscription and compilation conflicts.
Only compact forecasts, numerical traces, checkpoint draws, endpoint summaries,
factor summaries and receipts are retained; historical draw arrays and exact
restart workspaces are not saved.

Hummingbird batch access worked, but local spare capacity is sufficient for
these independent diagnostics. Remote environment replication would add work
without improving this pilot's critical path. No cluster job or download was
launched during this stage.

## Reading progress and deciding what follows

```sh
python3 -B scripts/check_quantile_iteration_diagnostic.py
```

The checker verifies immutable campaign/source identities, reports returned,
active and remaining constituents, current sweeps, process liveness, memory and
Pacific worker deadlines. A hard deadline is not an ETA. The pilot review is
written to `pilot_decision.json`; final coverage, if reached, is recorded in
`completion_decision.json`. Both gates depend on numerical evidence, not future
forecast outcomes. Forecast plots and compact seven-quantile exports are written
by the read-only report stage when the corresponding constituents exist.

If held, inspect the largest residuals, guards and independently decomposed
objective terms before proposing another numerical change. If all checks pass,
review the actual diagnostics and outstanding source decisions before agreeing
calibration. No calibration protocol, scientific input acceptance, full-history
fit or reference replacement is automatically authorized by completion.

The earlier 21 returned fits and their 24 unstarted jobs remain historical
evidence under the old rule; they are not mixed into the new quantile counts.
The article repository remains unchanged. Existing unrelated main-worktree
edits and storage-cleanup materials are outside this implementation.
