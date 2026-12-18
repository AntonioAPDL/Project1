# Finish the Gaussian screen without repeating fitting or diagnostics

**Completed December 18 at 02:31:42 EST:** all 18 cases passed. The reader exited
normally. See the [completed review](completed_gaussian_screen_20261218.md) for
the current health check, findings and next decisions. The text below records
the implemented closeout plan; its launch-time ETA is superseded.

December 17, 2026, Boston date. The [approved batch](gaussian_screen_execution_20261217.md)
is running. This audit found no reason to alter its model settings, repeat its
first fit, increase its worker count or open another diagnostic queue. The useful
remaining implementation is the planned saved-output closeout. It runs separately
from the frozen fitting checkout and cannot launch, stop, restart or modify fits.

## Final stages and completion conditions

| Stage | Action | Completion condition |
|---|---|---|
| Running batch | Retain the exact 17 new cases, four workers and existing numerical/resource policies | The existing controller writes its final receipt, or a dead controller is explicitly reported for review. |
| Complete register | Bind all six origins × three lambda values, including the original run ID for the reused case | Exactly 18 unique cases; no missing, held or unstarted case disappears. |
| Saved-output readback | Read each returned, numerically qualified record; check receipt/forecast/configuration/source identities, finite stored quantiles and the required native review | A case is passed at this saved-output scope or explicitly held. Reuse the first case's previous independent readback; do not regenerate it. |
| Common inputs | Compare recorded history lengths, observation counts and feature/product/gauge identities across lambda cases within each origin | Mismatches hold the entire affected origin's comparison, rather than selecting a favorable subset. |
| Compact closeout | Write the case table, raw/log1p predictive quantiles, lookup registry and evidence report | Output remains small, references originals, contains no copied forecasts or historical arrays, and does not compute scores. |
| Next scientific decision | Review numerical eligibility and agree scoring, mask, practical-gain/tie rules and remaining family-specific priors | Only then prepare calibration verification/ranking and an explicitly bounded AL/exAL confirmation proposal. |

The closeout is aggregation and integrity checking, not another posterior
validation experiment. The numerical fit, final state refresh, covariance checks
and forecast replay already occur inside each approved worker. Their native
formulas and unchanged tests are reused. The new reader does not fit a model,
redraw a forecast, evaluate predictive skill or certify approximation accuracy.

## Concrete implementation

`scripts/gaussian_screen_closeout.py` binds the approved batch manifest and its
18-case register. A detached reader checks the small batch status once per minute,
then executes `scripts/close_gaussian_screen.R` **once** after termination. It
also closes with an explicit hold if the fitting controller dies without a final
receipt. It never treats an old `RUNNING` label as evidence of a live process.

The waiting limit is 42 hours, allowing the existing worst-case five waves of
eight-hour jobs plus margin; this is not an ETA. Waiting uses no numerical
worker. The final R readback uses one thread, at most 2 GiB address space and ten
minutes. Retained closeout output is capped at 16 MiB, with a 20 GiB disk reserve.
A timeout or readback failure reports a hold and leaves the fitting batch alone.
There is no automatic closeout retry or recurring watcher after completion.

`R/calibration/gaussian_screen_closeout.R` preserves the original forecast and
review references. Returned records must match their exact case and constants;
the compact reader checks the stored final quantiles. The first record's existing
independent readback is reused, and its already saved quantiles are collected
without another forecast regeneration. The output files are:

- `case_registry.csv`: every case, its original run ID, numerical/readback state,
  iterations, wall time, memory, extra-update residuals and clipped-value count.
- `predictive_quantiles.csv`: seven saved quantiles by lead on both raw discharge
  and log(1+x) scales, with each case's eligibility state. No observations or scores.
- `forecast_registry.rds`: lookup rows and the reused fit's explicit numerical
  review reference. It deliberately omits `complexity_rank`, so it is not an
  approved ranking index; future selection policy must be supplied explicitly.
- `report.json`: all 18 case dispositions, original output hashes and the final
  status. Missing/held cases remain in the register; their absent quantiles are
  not replaced by zeros or inferred values.

`READY_FOR_PROTOCOL_AGREEMENT_UNSCORED` requires both a successfully completed
batch and all 18 cases passing the saved-output checks. Any other terminal state
is `HOLD_REQUIRES_REVIEW`. Neither status authorizes scoring or publication.

## Verification and current authority

Focused tests cover the actual prior readback, a synthetic saved record, mismatched
identities, residual/iteration failures, preservation of an incomplete 18-case
grid, original run-ID reuse, one-time processing, dead-controller detection and
the wait-limit exit. They start no model fits. The frozen fitting code and its
completed tests are unchanged and are not rerun.

The [closeout pointer](../../config/current_gaussian_screen_closeout.json) binds
the reader plan, code and runtime. The [fit execution pointer](../../config/current_gaussian_screen_execution.json)
continues to govern fitting. Use the runtime status rather than this dated
document for live counts. The two processes have distinct responsibilities;
there is no second fitting queue or extra source-download campaign.

```sh
python3 -B scripts/gaussian_screen_closeout.py status --output /absolute/closeout/runtime
python3 -B -m unittest discover -s tests/python -p test_gaussian_screen_closeout.py -v
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_gaussian_screen_closeout.R",stop_on_failure=TRUE)'
```

The current initial finish estimate remains approximately **2:30–4:30 a.m.
Boston time, December 18**, conditional on comparable convergence costs. Update
that estimate from returned jobs. No further fitting should be launched merely
to occupy otherwise available hardware while this finite batch runs.
