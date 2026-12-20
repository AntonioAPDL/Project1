# Finite recovery of the PI calendar comparison

December 19, 2026. This replaces the immediate execution step in the
[PI completion record](parsimonious_execution_20261219.md), while retaining its
scientific scope and the [parsimonious follow-up plan](parsimonious_followup_20261219.md).
The completed 42-forecast comparison and all six saved PI forecasts are preserved.
The held PI attempt is preserved under `parsimonious_execution_20261219_r01`.

## Diagnosis and scope

The 30 additional parent fits all qualified, and the separate saved-reference
resolution completed the 21-origin P0/.97–PAI/.99 comparison. Its WIS reduction is
10.16%, with 14/21 origins improved and a 5.10% reduction excluding January 23.
PAI's nominal 90% coverage is only 81.4%; stronger uncertainty claims are not
justified. Completing PI remains more informative than adding new predictors.

The first four PI jobs reached 50 iterations, then failed on
`Invalid metadata source_revision`. The case manifests omitted `git_revision`,
although the batch manifest supplied it. Numerical review was written only after
export; the stopped attempts retain endpoint, trace and forecast replay files,
but not the complete warnings/extra-update review needed to qualify them. They
cannot be relabelled successful or used as qualified calibration forecasts.

The exact recovery consists of **four reviewed reruns and eleven first attempts**,
not a new candidate search. All 15 proposals retain the original case IDs, dates,
1993 history start, features, lambda .99, priors, discounts, seeds, clipping,
50–500 sweeps, numerical checks and input release. All 48 previously qualified
forecasts are reused. Existing receipts and failed attempts remain immutable.
The reviewed reruns are February 7, February 22, March 9 and April 8, 2021.

## Minimal implementation

1. Put the batch Git revision in every new case manifest and verify it matches
   the batch before fitting. The shared execution helper now rejects a missing,
   malformed or mismatched revision before loading/fitting inputs. The PI R
   validator checks it too; manifest inheritance alone is insufficient.
2. Persist `numerical_review_checkpoint.json` after numerical acceptance and
   endpoint/replay/trace creation, before forecast export. The checkpoint retains
   the actual review, including warnings and failed checks, and binds those three
   saved files and the proposal/approval. It does not turn a failed numerical
   review into a success and does not authorize automatic recovery or scoring.
3. Use a separate recovery policy/approval, binding the exact four old failures,
   eleven unused claims, their original files and the output-writer change.
   Duplicate prevention is tied to the predecessor manifest, so changing a policy
   deadline cannot create another recovery of the same batch.
4. Reuse the existing bounded controller and scoring path. No second controller
   framework, extra scientific pilot, new download, covariance modification or
   widened candidate menu is introduced. The 63-record scoring path accepts this
   separately bound recovery approval while preserving its scope and WIS rule.

The output helper changes only provenance preflight and checkpoint persistence.
The numerical acceptance function and constant construction are unchanged;
existing native statistical sources must match their original hashes. The
recovery approval binds both the previous and revised output-helper references.

## Verification before launch

The changed-path tests use generated case manifests and a synthetic compact export,
not merely assertions that a JSON field exists. They check all 15 R bindings,
missing-revision rejection before fitting, checkpoint round-trip preservation
including a deliberately failed review/warning, exact four-restart approval,
no assessment/retry/parameter expansion, duplicate scheduling, and health snapshots
that preserve terminal status. A synthetic 63-record scoring fixture checks the
recovery approval kind and unchanged score calculation. No model fit is started
by these checks. Temporary fixture forecasts are discarded after validation.

The test logs, frozen source references and concrete proposal are retained under
`pi_metadata_recovery_checks_20261219_r01` and
`pi_metadata_recovery_policy_20261219_r01` in the existing runtime directory.
This is sufficient verification for the identified output error. Repeating the
full theory audit, synthetic campaigns or broad input checks would add little.

## Background work today and tomorrow

After the exact reviewed-restart approval, the finite background coordinator checks
the completed parent review and launches the 15 cases in a new runtime. It runs
independently of the interactive terminal. At most four local single-thread workers
are active, each limited to eight hours, 8 GiB address space and 64 MiB retained;
the batch retains at most 1 GiB and requires 20 GiB disk reserve. Inputs are shared,
not recopied. The existing resource limits are adequate; all available memory or
additional cluster setup would not help this small, explicitly bounded batch.

The chain is: validate exact inputs/code/approval, run the 15 cases, read back all
63 saved forecasts, score under the existing seven-quantile raw-discharge WIS
protocol, and write the final comparison and PI–PAI contrasts. It then stops for
scientific review. No additional job is added to fill the remaining day/night.

The controller updates fitting status approximately every five seconds and writes
per-case progress, logs and terminal receipts. A requested health check writes a
compact dated snapshot with counts, liveness and an elapsed-cost estimate:

```sh
python3 -B scripts/parsimonious_followup.py health --runtime PATH_TO_RECOVERY_RUNTIME
```

Health checks never resume or restart fits and do not change the study status on
an inspection error. The execution pointer will identify the authoritative run
and preserve its held predecessor. Keep the implementation checkout frozen while
it runs; documentation/pointer commits may follow without changing bound code.

A hold, missing controller, numerical failure, changed dependency or resource
limit stops dispatch and writes a visible explanation. Do not guarantee
uninterrupted completion by suppressing checks, changing tolerances or retrying.
Host outages require reviewed resumption; no unattended automatic refit is allowed.
This supports unattended work through tomorrow if necessary, with honest status
and a finite endpoint, rather than a promise that failures cannot occur.

## Timing and subsequent decision

The original parent averaged 38.6 minutes per case and the four PI attempts averaged
38.4 minutes. Fifteen cases on four workers imply about 2.5–3 hours after a corrected
approved launch, plus any hold investigation. Eight-hour limits are safety ceilings,
not expected times. Before launch there is no active completion ETA.

After all 63 forecasts are scored, compare PI against PAI using common origins,
WIS, interval coverage/width, season/horizon summaries and paired origin differences.
Retain the reference and at most one challenger for the later all-family study.
The original nomination and adaptive search chronology remain documented; no new
post hoc equivalence threshold, favorable exclusion or seasonal rule is introduced.
Higher persistence and AL/exAL confirmation are later finite decisions. Assessment
outcomes, established reference results and the manuscript remain untouched.

## Authorization boundary

The existing approval forbids automatic retries. The four failed jobs therefore
require an exact reviewed-restart decision, while the eleven untouched cases are
continuations of the original scope. The preparation and tests may be completed
now. No recovery fits may start until the separate recovery approval authorizes
exactly those four reruns plus eleven first attempts; no further retry follows.

## Approved recovery launch

The owner explicitly approved “Approve the reviewed four reruns and 11 first
attempts.” The separate approval is bound by both recovery/execution pointers.
The recovery launched at **9:47 p.m. Boston on December 19, 2026**, with four
active workers and eleven queued cases, reusing all 48 qualified forecasts.
All fifteen case manifests carry the exact batch Git revision and passed the
revision binding. The original held attempt remains preserved.

The current runtime is `pi_metadata_recovery_execution_20261219_r01`. Its
controller writes live fitting status and will perform the unchanged 63-record
readback/scoring after all cases qualify. Estimated completion is approximately
12:20–1 a.m. Boston on December 20, conditional on no holds. The code checkout
remains frozen; this launch-record update changes documentation/pointers only.
