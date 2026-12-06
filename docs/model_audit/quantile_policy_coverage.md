# Quantile numerical-policy coverage

Date: 2026-12-06. The policy register contains 210 probability slots and 22
family/route-specific normalized setting signatures. A signature describes the
actual legacy environment readers. It is not evidence that a conditional
guard fired, that a fit converged, or that every exported setting has a consumer.
This register separates exact replay representatives, common branch witnesses,
and numerical settings whose combined execution is not repeated.

There are 20 distinct normalized-setting hashes: the two U likelihoods share
one reader signature, and one M-T1 signature is shared across likelihoods. The
22 groups retain those family distinctions because AL and exAL execute
different likelihood-specific updates.

The source register is the external
`quantile_model_audit_20261206_r01/policy_contracts/policy_register.json`, SHA256
`6b3df6eec0714a2efb09fd7fec2642247df28e93d0a0a1dd4c1916f520b3264b`.
It records the exact resolver, stage export, effective-reader settings, unsupported
keys, and precedence for each slot. Seven-probability mathematical/source checks
are separate from the nine representative driver replays listed here.

## Representatives and evidence scope

The six base representatives use each model's registered 20221225 q50 exported
environment. Their actual tiny fit/sample/save evidence is under
`integration/integration_{route}_{family}_policy_sample_final`, where routes are `U`,
`drop`, and `keep`, and families are `al` and `exal`. These paths refer to
synthetic diagnostic data, controlled discount factors and a fixed seed; the
date identifies the selected policy, not a fit to that historical episode.
Completion and stationarity must be read from their separate receipts and
returned-factor diagnostics. The `_final` runs are the fresh current-source
replays after the scaled exponential-integral correction; the earlier unsuffixed
runs remain historical audit attempts.

| ID | Model/policy slot | Role |
| --- | --- | --- |
| B1 | AL-U-T1/20221225/q50 | Actual U reader/stopping settings with AL |
| B2 | AL-M-T0/20221225/q50 | Gamma/scale warmup; median AL state path |
| B3 | AL-M-T1/20221225/q50 | Transfer-retaining AL driver and policy |
| B4 | exAL-U-T1/20221225/q50 | Actual U reader/stopping settings with exAL |
| B5 | exAL-M-T0/20221225/q50 | State-freeze seed and median exAL policy |
| B6 | exAL-M-T1/20221225/q50 | Transfer-retaining exAL driver and policy |
| R1 | exAL-M-T0/20220511/q35 | Additional state-freeze, state blend 0.25, covariance blend 0.5, hold/refreeze and ratio-floor setting |
| R2 | AL-M-T0/20221225/q65 | Additional gamma/scale warmup, state blend 0.15, covariance blend 0.5, short refreeze and zero-hold setting |
| R3 | exAL-M-T0/20221225/q05 | Additional nonmedian exAL gamma/scale warmup and robust initialization setting |

R1--R3 completed the bounded actual-fit replays recorded below. Environment
creation alone is not passing evidence. Exact stage-export environments and
hashes are retained under external `policy_contracts/extra_environments`, with
`manifest.json` linking each file to its slot and normalized signature. The
integration adapter must receive the matching probability and likelihood along
with the environment. Keep the registered thresholds unchanged when describing
an exact policy replay. A four-iteration shortened run can exercise expressions
but cannot be relabeled as the registered schedule.

## All 22 signatures

The ten-character prefixes below identify the normalized-setting hashes; a
shared prefix across models denotes shared reader settings. Counts sum to 210.
“Exact” means that the representative has the same
normalized reader signature; it does not imply an identical full fit or an
executed guard branch. “Related” identifies useful existing code-path coverage
while retaining the unexecuted combination or numerical difference explicitly.

| Model | Signature prefix | Slots | Representative | Remaining difference/scope |
| --- | --- | ---: | --- | --- |
| AL-U-T1 | `cda10751d0` | 35 | B1 exact | Same normalized U settings at all slots; native probabilities beyond the exercised subset remain separate |
| AL-M-T0 | `bb040f055c` | 9 | B2 related | Warmup 5 instead of 40; numerical duration not independently replayed |
| AL-M-T0 | `54cc8d27d8` | 3 | B2/R2 related | Warmup 5 and robust scale initialization 0.01/0.5; exact combination not replayed |
| AL-M-T0 | `09512898f8` | 3 | B2/R1/R2 related | Explicit guard and hold 10 without blending, warmup 5; direct guard fixtures cover restoration, not this attained fit |
| AL-M-T0 | `c65a6384cc` | 5 | R2 exact, executed | Blending 0.15/0.5, warmup 40, refreeze 2, hold 0, cap 220; tail terminal rejection is inactive |
| AL-M-T0 | `a15b88d385` | 7 | B2/R2 related | Robust scale initialization 0.01/0.5 without blending; exact combination not replayed |
| AL-M-T0 | `724cbcd9e0` | 6 | B2 exact | Exact normalized base representative |
| AL-M-T0 | `6eebf2718f` | 2 | B2/R1 related | Gamma/scale freezing with AL and blend 0.25/0.5 plus floor 0.1; R1 covers common blend/floor statements with exAL state freezing, not this exact combination |
| AL-M-T1 | `8d86b7614e` | 28 | B3 exact | Exact normalized base representative |
| AL-M-T1 | `33fe0f97da` | 7 | B3 related | Warmup 40 instead of 10; same branches, different duration |
| exAL-U-T1 | `cda10751d0` | 35 | B4 exact | Same normalized U settings at all slots; exAL likelihood remains distinct from B1 |
| exAL-M-T0 | `1bb39c9f81` | 8 | R3 related | Gamma/scale warmup 40 instead of 5; same nonmedian branch, different duration |
| exAL-M-T0 | `00c802259c` | 12 | B5/R3 related | Gamma/scale warmup 40 and initialization 0.01/0.5; exact combined initialization/schedule not replayed |
| exAL-M-T0 | `2e35e28025` | 3 | R1 related | State freeze/guard/hold without blending or ratio floor; exact no-blend combination not replayed |
| exAL-M-T0 | `7eedfd6dcf` | 4 | B5 related | Median state warmup 40 instead of 5; same branches, different duration |
| exAL-M-T0 | `5cfbf0fb2f` | 1 | R1 exact, executed | State freezing, blend 0.25/0.5 and ratio floor 0.1; no natural guard activation recorded |
| exAL-M-T0 | `fa121b7578` | 2 | R3 exact, executed | Nonmedian gamma/scale warmup 5 and initialization 0.001/1 |
| exAL-M-T0 | `d6b3a8cf38` | 3 | B5/R3 related | Nonmedian gamma/scale warmup 5 with initialization 0.01/0.5; exact combined setting not replayed |
| exAL-M-T0 | `72df0d9502` | 1 | R1 related | State warmup 8 without blending/floor; numerical and combined setting not replayed |
| exAL-M-T0 | `a7e9666a35` | 1 | B5 exact | Exact normalized base representative |
| exAL-M-T1 | `8d86b7614e` | 14 | B6 related | Cap 100 instead of 120; same branch, different stopping horizon |
| exAL-M-T1 | `79191c4d44` | 21 | B6 exact | Exact normalized base representative |

No claim of 22 executed fits follows from this mapping. It deliberately avoids
repeating fits whose distinguishing control is a numerical threshold while
retaining probability/family and combined-policy limitations. The extra
representatives address substantive warmup and blend branches; helper and
selected-source witnesses address deterministic guard logic more directly than
waiting for a stable small fit to become numerically pathological.

## Guards, restoration and terminal sampling

[run_quantile_audit_guard_paths.R](../../scripts/run_quantile_audit_guard_paths.R)
extracts the actual main-loop guard decision and complete restoration conditional
from the lexical owner `objective_deltas` in both multivariate source files. It
also extracts the actual post-loop terminal activation/admission/rejection block.
The production driver is never evaluated. Independent fixture expectations
distinguish every proposed factor tuple from its accepted predecessor and from
the state-compatible scale tuple. Checks concern restoration of historical and
forecast state/latent/covariance factors together, compatible scales and update
counts, last history columns, objective rollback, invalidated convergence
statistics, guard counters, backoff and hold/refreeze windows. Acceptance without
a guard is tested separately. This is a finite-state/source witness, not a
posterior calculation or an attained-fit stability claim.

The terminal gate requires both `fail_fast` and the median probability. Some
tail settings export `fail_fast`; those settings do not activate terminal
rejection at q35/q65. Selected-source cases distinguish disabled gating,
no previous guard, old admitted guards, recent/frozen rejected guards, the
recent-only alternative, and nonmedian admission. A rejection passes only when
the actual source raises its expected terminal-guard error; arbitrary execution
errors are failures. Diagnostic emission and console flushing are the only
replaced I/O operations. Source expressions and the stop condition are retained.

Existing testthat files cover the guard decision helper, ratio floors, delayed
growth checks, deterministic backoff, hold-window scaling, Laplace split
decisions, ridge repair, coherence checks, state blending and refresh-schedule
helper logic. Passing helper checks is not counted as proof of a natural driver
rollback or of a full candidate fallback chain. In particular, median exAL
zero-anchor recovery, every possible candidate fallback/rollback composition,
and all historical extreme-prior trajectories remain separate limitations unless
an explicit execution artifact establishes them.

All retained M-T1 configurations disable the periodic state-refresh schedule;
M-T0 has no direct current consumer for its exported schedule settings. No
additional enabled-schedule fit is needed to replay this authority inventory.
Likewise, the 19 unsupported U exports and 22 unsupported M-T0 exports remain
documented nonconsumers; the audit does not silently implement new policies to
make the exports effective. The actual registered U stopping reader also
shadows `ELBO_REL_TOL` when the higher-precedence convergence tolerance is set.

Guard-path script creation, exact environment preparation, and this mapping alone
are preparation artifacts. Their executed statuses below are taken from the
immutable central ledger and evidence files; this document does not infer passes
from file existence.

## Executed selected-source guard evidence

The final guard-fixture ledger attempt `0063_guard_paths_final` completed in 4.71 seconds:
26 passing rows, zero failures and zero inconclusive rows. Its evidence is
[guard_paths_final/guard_paths_summary.json](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/guard_paths_final/guard_paths_summary.json).
Both multivariate routes passed five main-loop decision/restoration cases and
eight terminal cases each. These are executed source fixtures; they are not
26 fits, natural numerical failures, or posterior-accuracy tests. This attempt
preceded the GIG numerical correction; the selected guard/terminal statements
were unchanged by that correction. Its original whole-file fingerprints remain
recorded rather than being reassigned to the later files.

The first attempt `0058_guard_paths` recorded 18 passes and eight failures. Each
failure concerned the checker demanding identical storage types in earlier
sequence columns. The fixture initialized its scale sequence as an integer
matrix; assigning double-valued compatible scales to the final column coerced
the entire matrix to double without changing earlier values. The corrected
assertion requires exact numeric values, dimensions and dimension labels, while
recording the storage types separately. The final evidence confirms maximum
earlier-column value changes of zero for all three sequences. Factor restoration,
guard decisions and all terminal checks already passed in the first attempt;
this was a fixture assertion error, not a production rollback defect.

The admitted and rejected terminal states establish the median-only activation
condition, count/recency logic and frozen-state policy in both actual source
blocks. Rejection is witnessed by the source's expected error message. The
fixtures do not execute the median exAL zero-gamma anchor recovery branch:
its moment repair helper has separate tests, but its complete interaction with
an attained driver state remains unassessed. Natural guard occurrence under the
three additional tiny policies must likewise be read from those fit logs and
captured factors.

## Executed additional policy replays

The three exact extra environments were rerun after the scaled exponential-
integral correction under ledger attempts `0083_policy_extra_R1_final`,
`0084_policy_extra_R2_final` and `0085_policy_extra_R3_final`. Each
produced two passing evidence rows, zero failures and zero inconclusive rows:
adapter qualification and finite actual-loop completion. Each used 48 synthetic
historical rows and retained a 34-by-48 historical state-mean matrix. These are
fit-only replays; they do not add a saved-object, native-sampling or postprocessing
witness to those supplied by the separate base runs. All three receipts report
unchanged sources and protected artifacts. Their recorded M-T0 source SHA256 is
`939cb80a90a8bfe0cd298b7299249b2c4721d132310f771694e1c79c06a1464e`,
which matches the current file at this review.

| Representative | Elapsed seconds | Iterations / scale updates | Direct log evidence | Evidence |
| --- | ---: | ---: | --- | --- |
| R1 | 74.06 | 100 / 100 | 40 state-freeze steps; then 60 state blends at 0.25 and covariance blends at 0.5 | [Recorded rows](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/integration/policy_extra_R1_final/evidence.json) |
| R2 | 51.86 | 220 / 180 | 40 gamma/scale-freeze steps; 220 state blends at 0.15 and covariance blends at 0.5 | [Recorded rows](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/integration/policy_extra_R2_final/evidence.json) |
| R3 | 74.19 | 100 / 95 | Five gamma/scale-freeze steps followed by nonmedian exAL scale/skewness updates; no blending | [Recorded rows](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/integration/policy_extra_R3_final/evidence.json) |

All three reached their registered iteration caps. Their final log entries
explicitly report at least one unsatisfied convergence criterion: all four
component criteria for R1; state change for R2; objective, state and gamma change
for R3. Their passing completion rows therefore establish execution of the
listed policy branches, not stationarity or successful convergence. No natural
finite/state guard, rollback or zero-anchor recovery was recorded in these
replays. The deterministic selected-source cases supply guard/restoration and
terminal logic evidence independently.

None of the three current-source replays records an `expint_E1` underflow
warning. Each records only one warning about the unavailable optional retrieval
package. The earlier pre-correction attempts `0064`--`0066` retained 258, 574
and 1740 exponential-integral underflow warnings respectively. Those warning
counts are historical diagnostic observations, not evidence that the terminal
factors or reported objectives were corrupted. The separate
[GIG findings](quantile_gig_tail_findings.md) distinguish independent extreme-
coordinate failures from the attained-factor comparisons and describe the
corrected scaled calculation. No additional data retrieval, real-data fit or
full-history refit was performed for these witnesses.
