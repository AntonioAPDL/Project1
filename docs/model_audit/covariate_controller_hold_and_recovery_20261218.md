# Controller hold: diagnosis, reviewed recovery and retention

December 18, 2026. **Recovery update:** the owner subsequently approved the
reviewed restarts and the corrected queue launched at 2:43 p.m. Boston time.
See the [recovery execution record](covariate_reviewed_recovery_execution_20261218.md)
for current status; the hold diagnosis below is preserved as history.

This superseded the running/ETA status in the
[launch record](covariate_screen_execution_20261218.md). At 1:37 p.m. Boston time
the controller stopped on a retained-byte accounting error. No river-model fits
are currently running. The original batch and frozen checkout are preserved.

| Structure | Qualified/reused | Interrupted | Not started |
|---|---:|---:|---:|
| P0 | 18 | 0 | 0 |
| PA: antecedent rainfall | 6 | 0 | 12 |
| PI: PPT×soil | 3 | 3 | 12 |
| PAI: both | 3 | 1 | 14 |
| Total | 30 | 4 | 38 |

Twelve of 54 new scientific cases qualified. The 42 unfinished cases consist of
four controller-interrupted attempts and 38 never-started cases. The interrupted
workers received SIGTERM from controller cleanup; these are not recorded model
convergence failures. No automatic retry has been performed.

## Cause and correction

The retained-byte walker called `is_file()` and then `stat()` on an atomic status
writer's temporary file. That entry could disappear between the calls, raising
FileNotFoundError. The batch controller treated this accounting exception as a
hold and terminated the four active workers. The error identifies
`N-M-T1-PI-L97-2021-03-24/controller_status.json.tmp`.

The correction uses one stat per entry and ignores only FileNotFoundError for an
entry that disappeared during the snapshot. Other filesystem errors still
propagate to the controller; directories and scratch files remain excluded.
Three targeted regression tests cover the exact disappearance window, concurrent
atomic replacements, scratch exclusion and permission-error propagation. The
six existing controller tests also pass. No native statistical code, prior,
feature, convergence threshold, score or support rule was changed. The fix is in
a separate checkout; the original immutable execution code remains unchanged.

## Completed output and scientific interpretation

All 12 completed fits qualified at 50 iterations, with positive-definite forecast
covariances, no warnings, finite forecasts, exact forecast replay and passing
extra-sweep factor residuals. The full-history path works for all three new
recipes, including the 30/23-state combined-feature route. Completed wall times
are 36–40 minutes, with a median about 38 minutes.

Every completed case contains 2,000 marginal forecast draws for 28 target days,
plus seven final quantiles on discharge and log1p-discharge scales. They are
forecast-window outputs, not just historical fitted values. The common eight-day
and longer 28-day comparisons can therefore be made from the retained draws.

The [January forecast comparison](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_screen_execution_20261218_r01/health_checks/20261218T184358Z/completed_january_forecasts_log1p.pdf)
uses matching axes for all four recipes and three lambdas. January is selected
because it is the first complete structure/lambda grid, not because of a score.
It includes medians and central 90% intervals, with the corresponding P0 median
as a dashed comparison. No observations or new verification scores were read.
Antecedent rainfall changes the early response and mid-window shape; interactions
also lower later forecast levels in this example. These changes cannot establish
predictive improvement without the agreed comparison.

The only scored provisional leader remains P0/lambda .99, with 5.4% lower WIS than
P0/.97 in the earlier six-origin screen; that gain is concentrated in January.
There is no defensible ranking yet of the augmented recipes. Do not use the
partial VB objective or interval width alone to nominate a winner.

## Exact reviewed recovery

The [machine-readable recovery proposal](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_screen_execution_20261218_r01/health_checks/20261218T184358Z/recovery_proposal.json)
lists every preserved, interrupted and never-started case with its original
proposal and receipt bindings. It proposes:

1. Preserve and reuse all 12 qualified new cases and all 18 original P0 cases.
2. Correct the accounting race and create a separate recovery attempt/manifest.
3. Restart exactly the four named controller-interrupted cases once and continue
   the 38 originally approved, unstarted cases. Bind both attempts in the audit
   record; never erase the original claim, receipt or stopped logs.
4. Keep the same four-worker limits, original case settings, numerical acceptance
   policy, zero automatic retries and existing WIS/nomination rules.
5. Require 72 unique qualified saved forecasts before the unchanged common-origin
   comparison. Do not score an incomplete favorable subset.

The original approval explicitly excludes automatic retries. The four reviewed
restarts therefore require explicit owner agreement. No additional scientific
candidate, AL/exAL fit, assessment score or article replacement is requested.
Further recovery execution must also verify the exact case register and unchanged
native model files before launching; it must not loosen scientific qualification.

No active ETA applies while paused. After a reviewed restart, the remaining 42
cases imply approximately seven to nine hours at observed costs and four workers,
conditional on qualification near 50 sweeps and no new holds. For illustration,
a 2:30 p.m. Boston restart would imply roughly 9:30–11:30 p.m. completion. Update
from the actual restart and completed costs, rather than retaining the old ETA.

## Storage policy for the next stages

The held batch currently retains about 12 MiB. Completed new cases retain roughly
0.85 MiB each; comparable outputs for all 54 new cases would be about 50 MiB,
well below the 4 GiB cap. Historical draw cubes are not saved. This hold is not a
disk-exhaustion event, and no current output should be removed before comparison.

After the comparison and selection protocol are frozen, keep full replay and
endpoint outputs for the reference and selected finalists. For other candidates,
retain a small comparison archive: ordered quantiles, per-target scores,
configuration, source/code identities, seeds, numerical summaries, masks and the
selection decision. Verify that the common WIS comparison can be reconstructed
from that archive before pruning losing draw matrices or redundant intermediates.
Retain draw-based companion scores and partition results explicitly; quantiles
alone do not reproduce empirical-distribution CRPS or new Monte Carlo analyses.
If losing draws are removed, record that such recomputation requires restoration.
Preserve the original output hashes and a deletion/archive ledger in a new release,
rather than presenting a thin archive as a complete original forecast record.

No deletion is performed by this health check. The next useful computational
work is the reviewed recovery; unrelated additional fits or repeated numerical
audits would not resolve this controller fault.
