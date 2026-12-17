# Quantile cap extension: execution and handoff

## Final closeout: December 17, 10:18:58 PST

Both targeted workers returned normally and passed the specified numerical
checks. The controller closed with no active jobs or recorded failures. This
closeout supersedes the running counts and estimates in the **08:30 historical
capture below**. The current forward sequence is the
[consolidated planning revision](current_calibration_planning.md).

| Case | Final sweeps | Worker time | Extra-sweep check | Result |
|---|---:|---:|---|---|
| exAL-U q.05 | 316 | 1,769.792 s | Sweep 317, updating and unfrozen | Numerical checks passed |
| exAL-M-T1 q.05 | 469 | 7,627.972 s | Sweep 470, updating and unfrozen | Numerical checks passed |

The returned covariances and forecasts passed the recorded checks, both factor
integrations were accepted, and neither worker recorded R warnings. Both
first-300-sweep traces and all six 150/200/300 predictive checkpoint comparisons
were exact. Including the three reused Gaussian cases and AL-M-T1 q.05, **six
registered cases have passed numerical checks, zero are running, and 39 remain
held and unstarted**. Those 39 are not an automatically required next campaign.
The quantile passes concern q.05 at one cutoff with diagnostic settings and a
2010-start history. They do not settle the covariance derivation, posterior
approximation accuracy, predictive calibration or scientific source acceptance.

Final evidence is retained under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_extension_20261217_r01`:

* `targeted_decision.json`: numerical checks passed; expansion remains false.
* `reviews/targeted/report.json`: SHA256
  `07aa1a7849771e22867650f2cfa52b7820e6067c0da939cf79935ef1810f2c97`.
* `prediction_parity.json`: SHA256
  `b941a0617bc4da08211baf9112acadf814f9033078bafc98c93bb3143043fd47`.
* U and M-T1 `jobs/*/receipt.json`: respectively
  `6700793b576be2cacdbfe2d21b04e42c0e23f76bfd533c1f69cbbb343e8346fb`
  and `d05c03291e6b4f81eac1c73e5b74333800516901d893a709a15a1b39f7ea097c`.

The existing execution JSON and replay preserve the earlier 08:30 snapshot;
they were not rewritten to represent the later result. No solver rerun,
calibration selection, source adoption or reference replacement accompanied
this documentation closeout.

## Historical execution capture: December 17, 08:30 PST

**Checked 17 December 2026, 08:30 PST.** The
[refined plan](quantile_cap_extension_20261217.md) is implemented. Two targeted
diagnostic workers started concurrently at **08:11:43 PST**, using frozen
revision `585db2b`. Checkpoint research was completed in a separate worktree;
those later changes cannot affect the frozen workers. The old 300-iteration
campaign and its capped results remain unchanged.

| Component | Qualified and reused | New real-data work | Status at capture |
|---|---:|---|---|
| Three Gaussian variants | 3 | None | Prior numerical checks passed |
| AL-M-T1 q.05 | 1 | None | Prior pass at 222 iterations |
| exAL-U q.05 | 0 | Cold rerun, cap 400 | Running, 195 sweeps; common prefix exact |
| exAL-M-T1 q.05 | 0 | Cold rerun, cap 600 | Running, 61 sweeps; common prefix exact |
| Other quantile constituents | 0 | None | 39 held, unstarted |

Thus **four qualified fits are preserved, two diagnostics are running, and 39
constituents remain held**. Capped old outputs and their new reruns are not
counted as separate constituents. No calibration selection, full-history
reference fit or manuscript replacement was launched.

## Completed verification

* **24 Python tests and 92 R assertions passed**, with no test failures or
  warnings in the final check. Scope guards reject extra constituents, altered
  settings, policy promotion and changed bounds. Existing capped-result gates
  still reject finite but unconverged outputs.
* **Four actual preflight fits** exercised four/five sweeps for exAL U and
  M-T1. Prior forecasts/endpoints match exactly; copied fifth sweeps match
  independent fifth sweeps. Their code fingerprints were independently matched
  to the frozen running snapshot, not to later worktree contents.
* The new common prepared input is **byte-identical** to the prior campaign.
  The running controller checks every common trace row through iteration 300
  and will stop both workers on a discrepancy. The U predictive checkpoint at
  150 has also been independently read and found exactly identical. Both routes'
  150/200/300 predictive checkpoint objects are checked automatically at closure.
* **All six AL/exAL restart fixtures passed**: U, M-T0 and M-T1, each comparing
  saved/restored 4+2 sweeps with an uninterrupted six-sweep fit. Complete consumed
  moments, persistent numeric/list bindings, factors, guard counters, stopping
  monitor, R/native RNG and predictive draws/RNG match exactly. Fourth-sweep
  outputs also reproduce the earlier fixtures.
* Restart files range from **264,309 to 3,393,686 bytes** (about 0.25–3.24 MiB),
  totaling **11,964,983 bytes** across six fixtures. Each stays within its 16 MiB
  limit. Atomic-size rejection and checksum/identity rejection were tested.
  See the [restart contract and limits](quantile_restart_candidate_20261217.md).
  This is an in-process synthetic qualification, not a production restart claim.
* The [covariance/objective derivation review](quantile_covariance_objective_review_20261217.md)
  independently demonstrates why a plug-in covariance state calculation,
  inverse-Wishart objective moments and an exact smoothing innovation scatter
  cannot be identified without further derivation. A small dense Gaussian
  counterexample and exact source fingerprints are retained. It reads no fitted
  forecasts or verification outcomes and estimates no impact on study results.

Failed development attempts remain recorded separately; none is counted as a
qualified fixture. The final restart candidate restores the numerical environment
as well as state/RNG, and checks raw serialized bytes. It is disabled for the
running real-data package and explicitly excludes production authorization.

## Monitoring, ETA and decision boundary

```sh
python3 -B scripts/check_quantile_extension.py
```

The current pointer is
[`config/current_quantile_extension_diagnostic.json`](../../config/current_quantile_extension_diagnostic.json).
The earlier iteration pointer/checker remain historical and report the old hold.
The detached new controller owns the model-worker lock, monitors resources and
prefix identity, enforces finite per-route/package deadlines, and writes the
returned-fit numerical review automatically. It always stops for review, even
if both fits pass; it has no path that launches the other 39.

Using prior measured timings, the U cap would finish around **08:47 PST**, and
the M cap around **10:51 PST**; stopping near the projected thresholds could
finish around **08:40** and **10:15–10:25**, respectively. These are estimates.
The safety deadlines are **09:11:43 U**, **11:11:43 M**, and **12:11:39 package**.
A deadline is not a promised completion time. Read live status before relying
on this dated capture. Waiting is appropriate for these two now-running cases;
additional real-data fits remain held for the returned-fit review.

After both return, inspect `targeted_decision.json`, the exact-prefix/prediction
checks and `reviews/targeted/report.json`. A numerical pass supports planning
broader diagnostic coverage. It does not resolve the covariance derivation,
posterior approximation assessment, scientific source acceptance or the seasonal
calibration protocol. A new cap, plateau, warning, factor or copied-sweep failure
requires focused diagnosis; thresholds are not silently weakened.

## Reproduction

The [execution identities](quantile_extension_execution_20261217.json) bind the
campaign, frozen sources, preflight proof, captured health/traces and independent
restart/covariance reviews. Replay this saved evidence without fitting:

```sh
python3 -B docs/model_audit/quantile_extension_20261217_replay.py
```

Re-run the synthetic restart review without fitting, using a new report path:

```sh
Rscript --vanilla scripts/review_quantile_restart_fixtures.R "$PWD" \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/restart_fixture_20261217_r06 \
  /tmp/NEW_restart_review.json
```

The active Corrected-3 article remains clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. Existing unrelated main-worktree
changes and historical data/results are preserved.
