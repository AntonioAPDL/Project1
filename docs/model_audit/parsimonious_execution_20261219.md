# Approved PI/.99 calendar completion

December 19, 2026. The owner explicitly approved the bounded 15-fit PI comparison.
This executes Stage B of the [finite follow-up plan](parsimonious_followup_20261219.md)
after the already running 42-record P0/.97–PAI/.99 comparison and its scored review.
The [execution pointer](../../config/current_parsimonious_followup.json) binds the
policy, exact approval, immutable preparation and separate background runtime.
The preparation itself is preserved as an unapproved proposal; the separate
owner approval and execution manifest authorize the new jobs.

## Scope and execution

Exactly 15 additional Gaussian M-T1 PI/.99 fits cover the remaining accepted
2021 calibration origins, with histories from January 1, 1993. Six existing PI
forecasts and all 42 comparator forecasts are reused, giving 63 records across
three specifications and 21 origins. No new data, predictor, discount, prior,
lambda, seed, support treatment, numerical criterion or WIS weighting is selected. Arithmetic ties retain the original 72-case
preference restricted to these candidates (P0/.97, PI/.99, PAI/.99), with the
existing tolerance and 2% nomination criterion unchanged.
The temporary third comparison row does not enlarge the final reference-plus-one
challenger ceiling or replace the original PAI nomination.

The new Python coordinator and independent R validator bind the same proposal,
input release, case list and unchanged numerical implementation. The existing
four-worker controller, native fitter, forecast adapter and compact exporter are
reused. The scoring entry point adds a separately approved 63-record kind; the
old completion kind still permits only 21 or 42 records.

The coordinator waits for complete successful fitting, saved readback and scoring
of the parent comparison. It checks the 42-case report, forecast immutability,
calibration-only scope and unchanged candidate set, then records the parent
review gate. No performance threshold or changed selection rule controls this
additional structural comparison. An unrelated hold, stale controller, changed
source/code, exhausted waiting deadline or failed numerical case stops the chain.
It does not retry fits or substitute a candidate. Waiting is bounded to 24 hours
from policy preparation; the coordinator normally checks every 30 seconds.

Once eligible, at most four single-thread workers execute the new cases. Limits:
eight hours and 8 GiB address space per fit, 64 MiB retained per fit, 1 GiB retained
for the batch, and 20 GiB free-space reserve. All original forecast matrices stay
at their original paths. Common-case readback precedes raw-discharge seven-quantile
WIS scoring with the existing horizon/origin weighting and masks. The final review
includes the paired PI–PAI score contrast, coverage, width and sensitivity summaries.
It stops for scientific review; no later fitting batch is automatically authorized.

## Saved-reference compatibility found during verification

A real saved-output test exposed two assumptions in the parent's closeout code:
it used the comparison case label as the compact record's run ID, and required a
metadata flag absent from the first production record. That immutable record has
its original run ID `first_gaussian_production_20261217_r01`, status
`NUMERICALLY_QUALIFIED_UNSCORED`, and an explicit independent numerical-review
reference in the saved registry. Subsequent records use the newer metadata form.

The corrected closeout preserves each reused record's actual registry run ID.
For the earlier metadata form, it requires the registry-bound numerical review
to match the separately checked review reference exactly, with the recorded
qualified status and all existing numerical-review checks. Original hashes,
identity checks and forecast values remain enforced. Invalid run IDs still fail.
The reference record is not rewritten or silently relabelled.

The active parent's checkout remains unchanged. If its original closeout stops
on the identified `Unexpected compact run_id` error after all 30 new fits have
qualified, the coordinator may complete a single separate saved-output resolution.
It requires that exact error, the exact expected 42-case scope and a finished
original controller. It preserves the original hold/logs, binds their hashes and
uses the corrected reader to aggregate and score the same saved forecasts in a
new directory. This starts zero fits and regenerates zero forecasts. The new
receipt becomes the parent result used by the PI continuation. An unrelated error
is not handled by this repair; a failed repair is preserved and stops the chain.
The original overnight pointer remains an accurate record of its own attempt;
the new PI pointer identifies the possible separate parent-resolution location.

## Verification and reproducibility

Checks performed without fitting models:

* Exact approval rejects widened fit/forecast counts, assessment, retries and higher
  lambda; duplicate schedule/fit claims are rejected.
* All 15 new case manifests pass the independent R approval/settings validator;
  a changed approval is rejected before fitting.
* A dead parent stops scheduling, and an unrelated parent hold cannot invoke the
  specific saved-output resolution.
* Eighteen existing comparison records pass both corrected closeout readers,
  including the original production reference and two source registries; an
  incorrect run ID is rejected. No forecast file is modified.
* A synthetic end-to-end 63-record, 21-origin scoring fixture passes. It contains
  no fitted results and is not evidence of scientific performance.
* Existing four orchestration tests and four scoring-boundary tests pass.

Logs and a verification receipt are retained under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/parsimonious_execution_checks_20261219_r01`.
Fixture directories are temporary and removed after checking; compact test logs
are retained. Native statistical update files are unchanged. No repeated theory
or input audit, new pilot fit or assessment scoring is needed for this extension.

The implementation checkout is frozen before dispatch. The pointer records
coordinator and eventual fitting/scoring paths; its status distinguishes waiting,
running, completed and held work. The current worker cap is retained rather than
oversubscribing the parent queue or adding a remote deployment for 15 jobs.

## Actual scheduling record

The finite coordinator started at **12:02 p.m. Boston on December 19** in the
`parsimonious_execution_20261219_r01` runtime. Its initial verified state is
`WAITING_FOR_PARENT_SCORED_REVIEW`; no PI fit has started. The parent had two
new qualified fits, four active and 24 queued at this check. The separate PI
policy/approval and verification receipt are bound by the execution pointer.
The implementation checkout is frozen at commit `383a9cf`; later documentation
and pointer commits do not modify its fitting/scoring code.
