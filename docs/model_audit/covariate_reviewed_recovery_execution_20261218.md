# Approved recovery of the covariate comparison

December 18, 2026. **Launched at 2:43 p.m. Boston / 11:43 a.m. Pacific.**
The [current execution pointer](../../config/current_covariate_screen_execution.json)
binds the approved recovery, live runtime and preserved source revision. Initial
snapshot: 30 qualified cases reused, four reviewed restarts active, 38 queued,
and no holds. Consult the live status for current counts.

The owner explicitly approved the
[reviewed 42-case recovery](covariate_controller_hold_and_recovery_20261218.md).
This authorizes exactly four one-time restarts of controller-interrupted cases
and continuation of 38 never-started cases. All 12 qualified new forecasts and
18 original P0 forecasts are reused at their original locations. No scientific
candidate, numerical threshold, prior, input or scoring rule changes.

The new controller uses the corrected retained-byte snapshot and creates a fresh
execution directory, case manifests and duplicate-start claims. Original stopped
claims, logs, receipts and proposals remain immutable. Recovery proposals reuse
the original case-proposal references byte for byte. Each case binds its original
manifest; the four restarted cases additionally bind their stopped receipt. No
other case may be retried automatically.

## Verification and execution boundary

Python validation checks the exact 12/4/38 partition, original approval and hold,
completed forecast/review hashes, stop reasons, absence of prior claims for the
38 continuations, resource limits and native numerical-code equality. Only four
orchestration files differ from the held checkout: the retained-byte helper,
recovery-aware R approval validation, mixed-attempt saved-output collection and
the optional validation hook in the existing finalization routine. The new
recovery controller is separate from the original controller.

R independently checks all 42 case bindings against the original 54-case proposal,
including the unchanged feature names, constants, lambda, history and expected
state dimensions. The original 54-case path remains supported. Targeted tests
verify rejection of widened recovery/retry scopes, preservation of completed
cases, zero fit claims during validation, duplicate-launch refusal, four-worker
dispatch and stopping after a new hold. The atomic-rename regression tests remain
required. These are execution-boundary tests; no additional diagnostic model fits
are introduced.

## Same finite comparison

At most four local workers run with one numerical thread each. The existing
eight-hour, 8 GiB, 64 MiB per-case limits, 4 GiB batch retention limit, 20 GiB disk
reserve and zero automatic retries remain in force. A further numerical or
resource hold stops dispatch and preserves evidence for review.

Successful recovery contributes 42 cases to the 30 already qualified cases,
giving the original 72 unique scientific cases. The final collector reads the
12 preserved new cases against their original batch manifest, the 42 recovery
cases against the recovery manifest and the 18 P0 cases against their preserved
registry. It checks common physical inputs and matching features before running
the original WIS comparison. No saved forecast is regenerated. Final scoring
still uses all six calibration origins, identical masks and support conventions,
the original reference and nomination rule, and at most two provisional nominees.

## Next decisions and storage

Inspect first recovered completions and measured costs, then allow the finite
queue and saved-output comparison to finish. At the observed 36–40 minutes per
case, 42 cases with four workers suggest approximately seven to nine hours after
restart, conditional on qualification near 50 sweeps and no further holds. The
actual restart time and live status govern any Boston-time ETA.

The [post-selection retention policy](covariate_controller_hold_and_recovery_20261218.md)
remains planned: preserve the comparison until verified, then keep full outputs
for the reference and selected finalist and minimal quantile/score/provenance
records for other candidates. No output is deleted as part of recovery. Broader
calibration, AL/exAL fitting, assessment and article/reference replacement remain
outside this approval.

## Live status and timing

Run from the preserved recovery checkout:

```sh
python3 -B scripts/covariate_recovery.py status \
  --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariate_screen_recovery_20261218_r01
```

The source checkout is committed at `6892eae70937922982bbf4774622620b75950585`
and remains unchanged while the batch runs. These pointer/documentation updates
are maintained in a separate checkout. Initial conditional completion range is
**9:45–11:45 p.m. Boston time on December 18**, based on the actual 2:43 p.m.
restart and the seven-to-nine-hour remaining workload estimate. Numerical
qualification or resource holds supersede that range. Update from recovered
case completions; the eight-hour per-case limit is not a batch ETA.
