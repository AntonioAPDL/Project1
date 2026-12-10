# Next sequence: qualify one common input release

Planning date: 9 December 2026, America/Los_Angeles.
Baseline: `f9bf12d24bc199715509be78b11b48243437f551` (PR #33).
This document proposes the next implementation package. It launches no
acquisition, replay, model fit, source adoption or reference replacement.
The subsequent [execution record](common_input_qualification_execution_20261209.md)
records implementation, actual findings, finite scheduling decisions and the
source requirements that still prevent the dependent preparation stages.

## Recommendation and current evidence

**Keep the existing collection and terminal auditor running. In parallel,
qualify the preservation record, inspect the first origin's retained gauge and
discharge-product support, and complete finite historical-weather evidence and
cost plans. Prepare one accepted origin before expanding historical extraction.**

The [preceding plan](common_input_release_next_plan_20261209.md) and
[execution record](common_input_release_execution_20261209.md) remain the
baseline. Reuse their 233 passing checks, r02 source packet, completed January
assessment and qualified nine-model interfaces. Do not rebuild those tools or
repeat synthetic fits without a changed requirement or discovered defect.

Observation at approximately **21:58 Pacific, December 9**:

| Component | Observed state | Consequence |
|---|---|---|
| Future-weather campaign | 13/51 complete; 37 eligible pending; December 25 held; 3,324 parents / 6,648 fields | Collection remains useful; full registered scope is incomplete |
| Lifetime accounting | 8,220 attempts; 630,945,265 charged bytes; zero uncertain charges | Preserve the existing cumulative ledger and exact-request limits |
| Monitor and terminal auditor | Fresh heartbeats; collector monitor 998780, worker 998796; auditor 1009099 waiting | No competing collector, restart or manual replay |
| Terminal result | No final assessment/completion yet | Do not claim terminal numerical acceptance |
| First January candidate | Actual r02 assessment verified 1,437 files, 448 fields and 28 daily rows | Its future weather is a verified candidate, not an accepted full input bundle |
| Historical source packet | Nine source rows held; 16 reusable control indexes / 32 fields / 3,080,842 bytes | Held does not mean all data are absent; qualify the missing criteria separately |
| Machine preservation qualification | Pending despite completed direct preservation checks | A narrow large-object verification extension is needed |
| Provider review | Bounded query returned only the same two retained acknowledgements | No new technical edition/publication evidence or duplicate outgoing request |

Counts are dated observations, not terminal guarantees. Planning snapshots and
the bounded query are retained under the current preparation runtime, in
`next_qualification_planning_r01/`. Its `planning_snapshot.r01.json` has
SHA-256 `b19ba29ee15a2a240069e30a769d3543319822b9f342d75dd532af1fd09cc002`.
The existing collection deadline remains
**December 10, 18:46:06 Pacific**; this is a hard bound, not a completion ETA.

Preserve the 51 registered origins and their 21 calibration / three separation /
23 assessment / four illustration roles, the 1993 state calendar, T 23:59 UTC
deadline, fixed spatial definitions and approved mean/control representation.
Keep direct regression plus transfer, including direct regression in M-T0.
Statistical settings and full-data replacement fits remain later decisions.

## Staged work and dependencies

| Stage | Work | Can proceed now, on implementation? | Required result |
|---|---|---|---|
| 1 | Observe eventual collection closure and terminal audit | Existing processes already running | Audited exact retained scope, accounting, raw replay and compact outputs |
| 2 | Complete formal preservation qualification | Yes, offline | Direct streamed proof of the exact protected originals; source/run gates unchanged |
| 3 | Audit first-origin gauge/NWM/GloFAS support | Yes, using retained native records | Source-specific physical/time/version/coverage findings and explicit masks/gaps |
| 4 | Close historical-weather evidence and cost scope | Evidence review and inventory design now; new metadata requests only within a recorded finite scope | Source disposition, exact metadata/range costs, feature-dependency envelope and joint budget |
| 5 | Qualify the historical recipe and prepare first-origin history | Diagnostic pilot after its own GEFS/provenance/budget checks; complete history after all consumed-source requirements pass | Small fixed-date recipe qualification, then complete first-origin physical assets |
| 6 | Map and accept one origin for all nine models | After stages 2–5; stage 1 must cover this origin's actual future assets | Same accepted physical view and source scope, nine no-fit mappings and immutable release records |
| 7 | Extend shared histories to other eligible origins | After first-origin acceptance | Incremental deduplicated assets, origin-specific source eligibility and a separate calibration handoff |

Stages 2–4 should run in parallel. Stage 1 need not finish unrelated origins
before January's source investigation. Acceptance of one origin does not imply
that all 51 are ready or that calibration has been authorized.

## 1. Use the existing terminal protocol

Follow the [terminal-audit guide](gefs_mean_terminal_audit_20261209.md).
While the collector is alive, inspect heartbeat age, actual program/PID,
progress, typed service reason/deadline and shared capacity. Preserve its
existing service schedule and frozen source paths.

At termination, require the immutable `completion.json` to report PASS with
`numerical_terminal_accepted=true`, bind the unchanged assessment and have no
resource-failure sidecar. Verify independent lifetime counters against the
qualified Budget, ancestor prefixes, zero pending exposure, exact-attempt caps,
the actual frozen replay's complete **and partial** field inventory, and every
completed origin's actual conversion/RDS identities. Preserve January/October
identities and recheck shared storage after final output bytes.

| Terminal condition | Disposition |
|---|---|
| All 51 actual origins complete and accepted numerically | Full future numerical scope only; historical source requirements remain |
| Finished with holds or deferred service | Preserve and report the exact audited partial scope |
| Checkpoint | Audited retained prefix at most; generation remains open |
| Fatal, missing receipt, audit HOLD or unknown charge | Preserve diagnostics and investigate before any continuation |

December's exhausted exact request has no third GET. Its current retained
scope is 188/224 parents, with 36 parents / 72 fields incomplete. A new directory,
window or request identifier cannot reset its attempt history. Only already
retained evidence or a separately qualified alternative archive can resolve it;
otherwise keep it held. Do not remove its registered role to improve coverage.

## 2. Qualify preservation without weakening the legacy evaluator

The reviewed protection set has **50 original objects, 394,047,041 bytes**.
Five objects exceed 4 MiB; the largest is 91,701,703 bytes. The existing JSON
reader's 4 MiB limit is appropriate for metadata, but cannot verify those raw
objects. The actual paths fit two existing evidence roots: the **main repository**
and project runtime. An isolated worktree must not substitute its different
`.gitignore` or absent user files for the main workspace's originals.

Proposed implementation:

1. Add an explicit, versioned streamed-preservation profile to the mean adapter
   only. Keep the legacy evaluator, its generic `read_ref`, JSON limit and
   representation/scientific invariants unchanged.
2. Retain direct original-file references with their real paths, byte counts
   and hashes. Stream bounded chunks, checking regular-file/root/path identity
   and pre/post descriptor/path metadata. Refuse growth, truncation or replacement
   during verification. Bind the exact reviewed set and aggregate scan size.
3. Handle only preservation qualification through this profile; reuse common
   receipt/invariant/claim checks and delegate other requirements unchanged.
   Keep executed-code provenance separate from the evidence roots. Qualify
   against main after merged code identities are established.
4. Publish a fresh immutable proof and qualification, then update only the
   mean contract's preservation slot. A small receipt must never impersonate
   the large original object it describes.

Meaningful checks: legacy parity; explicit >4 MiB success only in the streamed
profile; one-byte corruption; truncation/growth/inode replacement; symlink,
traversal and wrong-root refusal; omitted/duplicate/extra objects; substituted
metadata; bounded read sizes; no network or mutation. Preservation completion
must leave unresolved source, release, statistical and run gates closed.

## 3. Resolve the first origin's actual support from retained records

Use January 23, 2021, without selecting it by performance. Inspect original
native records and qualified local parsers before requesting missing files.
Replace generic candidate blockers with criterion-specific findings and bound
evidence within the existing register. Distinguish physical definition,
numerical version, UTC support, member coverage, quality and historical
publication. None can substitute for another.

| Source | Offline questions | Acceptance or explicit next decision |
|---|---|---|
| USGS | Actual UTC boundaries, interval integration/gaps, quality flags, eligible response endpoint and retained publication/version evidence | Reproduce daily values/masks without bridging invalid support; resolve `[91]` or justify a declared exclusion after coverage assessment; publication remains separate |
| NWM | Exact reach, issuance cycle, operational/history versions, seven members, actual UTC support of each day and historical fill provenance | Recover complete eligible day-eight support or propose a documented horizon/recipe decision; never extrapolate a partial day |
| GloFAS | Exact native grid/reach correspondence, operational/history editions, 51 members, 28 intervals, consolidated-history release evidence | Bind complete support and source-specific history endpoints; operational implementation is not archive-release proof |
| Future GEFS | Actual completed producer/manifest, issue, range identities, daily operators and availability evidence | Reuse verified native/conversion evidence; do not infer source eligibility from an RDS hash alone |

Daily T observations extend past T 23:59. Keep the state calendar through T
while masks/endpoints reflect actual source completion and publication. Response
masks cannot repair missing weather regressors. Preserve approved labelled
2019/2020 NWM earlier-issued fills; do not quietly replace version-matched history.

Deliver one evidence table, exact unresolved native request list, mask summary
and refusal tests for wrong issue/version/units, shifted days, duplicate or
missing members, partial intervals and unsupported response availability.
Report missing evidence honestly; current approved flags do not recreate
historical numerical editions.

## 4. Finish historical-weather evidence and costs in parallel

**CFS evidence.** Reuse the [six-cell plan](cfs_cohort_evidence_plan_20261208.md),
[soil review](cfs_soil_export_eligibility_20261208.md) and
[transition plan](cfs_transition_stage_plan_20261208.md). Require actual cohort/
parent correspondence, processing/revisions/export meaning and a defensible
release upper bound before the selected origin. A justified cohort statement
can cover many parents; per-day historical checksums are not a formal necessity.
Qualify both early and modern soil phase, depth, units and temporal operator.
Prepare seam selectors offline, retaining initialization versus valid time and
next-midnight dependencies. Do not estimate an adjustment to explain away an
unresolved physical-definition difference.

Only inspect genuinely new provider evidence or a specifically identified
original archive cohort. No duplicate request or generic listing loop. If the
finite review cannot establish the required claim, finish with a decision memo:
what evidence is absent, which origins it affects, the named alternative and
any required change of study assumption. More native values cannot establish
missing historical publication. The originals-only NLDAS instruction remains
binding; the [named alternatives](gefs_service_source_handoff_20261209.md) are
not automatically adopted fallbacks.

**Inventory and cost.** The r02 packet already fixes:

- CFS prefix: 10,130 days, January 1993–September 25, 2020.
- Rolling GEFS: 120 target days through January 23, 2021; 960 parents / 1,920
  fields, each day's d−2 00 UTC issue and f54/f60/f66/f72 endpoints.
- Retained reuse: 16 exact control indexes and 32 fields; only eight parents
  have complete checked metadata. Thus 944 index/range costs and 952 full
  parent-metadata pairs remain unresolved.

Prepare a finite missing-object metadata/index request plan with methods,
URLs/keys, source/attempt ancestry, reuse and service-stop rules. Metadata-only
inventory may proceed before CFS adoption once its own finite access budget is
recorded; it must not extract/adopt scientific values or borrow the future
campaign's allowance. Keep HEAD/listing/header exposure separate from the
2,880 nominal index/range GETs before reuse. Unknown bytes remain unknown.

Declare a **feature-dependency envelope**, without selecting final covariates:
maximum permitted lag, antecedent window, transformations and initial-feature
policy. Derive carry-in from the actual indexing; for an ordinary lag-L,
A-day trailing-window feature, the earliest dependency is L+A−1 days before
the state start. Verify that formula for each permitted builder. Products inherit
their factors' required support; no invented pre-1993 values or silent shortening.
If the envelope is not decided, carry-in cost remains unresolved.

Cost the whole CFS prefix, rolling tail, carry-in, gauge/products, retained
outputs and scratch. Preserve exact cache identities and do not relabel old
perturbed members as provider means. Reconcile all existing/new reservations
on their real filesystems; do not edit a live frozen manifest to create room.
If safe concurrent reservation is unsupported, defer acquisition to a settled
boundary while continuing offline work.

## 5. Qualify a small recipe pilot, then one complete history

Before historical native acquisition, require applicable source/physical
qualification, a declared recipe/carry-in and finite body/index/attempt/
retention/scratch caps. Specify diagnostics separately from adopted inputs.
A diagnostic GEFS-only pilot need not wait for CFS adoption if it consumes no
CFS values and has its own bounded provenance/quantity/access scope. That is
an efficiency refinement of the previous sequence, not permission to adopt
unqualified history. Full-prefix preparation still requires every consumed
source's evidence and the complete resource scope.

Use a few fixed dates with retained complete-member references, including an
eligible early v12 case and a year boundary. Confirm exact native issue, member
role, f54/f60/f66/f72, APCP interval and soil support. Reuse control/reference
messages; acquire only the missing fields under the finite plan. Check the
established conditional arithmetic bounds and physical daily operators;
numerical agreement does not prove source publication or predictive equivalence.
Do not use September 25's pre-v12 issue as an eligible v12 comparison or choose
pilot dates using forecast scores.

After the pilot passes, acquire/replay the **first-origin history only**, in
small resumable calendar batches. It contains 10,250 state-calendar days plus
declared carry-in. Store source/version segments once with lossless precision,
native lineage, masks and UTC operators. Refuse gaps, duplicates, incompatible
seams and undeclared fills. Recompute actual costs against the cumulative caps.

## 6. Accept the same physical origin through all nine mappings

Use `shared_inputs_prepare_mean_v3`, `shared_inputs_attach_products_v2` and
`shared_model_inputs`. Check N/AL/exAL × U-T1/M-T0/M-T1 against identical
physical, representation, feature-order and calendar identities. Verify source
masks and likelihood support, finite weather, the required eligible historical
observations, NWM structural absence after day eight, direct regression plus
transfer and retained M-T0 direct regression. Check serialization/reload and
refusal of tampered identities, masks, ordering or verification-data access.

This is a **no-fit input-mapping qualification**. Reuse the previous bounded
inference/compact-output evidence; do not refit quantile constituents or choose
lambda, discounts or prior settings here. Any later real-data diagnostic fit
remains a separately declared bounded study, using the agreed 2010 subset.
The current mapper requires explicit direct-coefficient prior variance and
discount even for structural checks. Use clearly labelled test controls for
that check, separate from the physical release and later production settings;
do not present them as selected scientific values. Preserve its false
fit-readiness, source-certification and fitting-authorization flags. External
qualification records, rather than mutating those preparation flags, establish
the accepted input scope.

Publish the established accepted source-by-origin register and
`versioned_input_release` qualification with exactly the same finite
`release_scope` and origin-manifest identities. The existing mean assessor
intentionally remains an assessment tool; changing its HOLD label is not a
release mechanism. Report prerequisites met and target stage completed
separately. If January cannot qualify, preserve its HOLD and propose the earliest
chronological source-eligible registered calibration origin with explicit scope;
do not silently change the packet's hard-coded origin or study roles.

## 7. Extend only after first-origin acceptance

Extend shared assets incrementally towards the 821-day GEFS tail and other
eligible origins. Qualify actual version/seam/gap-fill boundaries and each
origin's information deadline. Store common physical segments once. Key derived
feature caches by physical source identities, the **origin information-view
identity** (selected dates, eligibility/masks and training endpoint), and the
complete feature specification (transformations, lags/antecedent windows,
carry-in, scaling method and scaling period). Source identity plus a recipe
label is insufficient: a new origin can change scaling even when overlapping
physical values are unchanged. Require cache invalidation when any of those
dependencies change; reuse a derived cache only when its full identity matches.
Preserve incomplete origins and all registered roles in the coverage table.

The calibration handoff must then contain the accepted origins/source manifest,
permitted feature envelope, nine-model input specification, measured storage
and unresolved scientific choices. Only then finalize lambda/covariate/
discount/prior selection and separate calibration/assessment/run authorizations.
The article and current reference results remain unchanged in this package.

## Reproducibility and completion criteria

Use one execution index linked to this plan and the existing evidence records.
Each stage records source/configuration/parent identities, exact commands,
environment, expected scope and tolerances, observed costs, exclusions, tests,
pass/HOLD/fail reasons and supersession links. Never overwrite a failed or
superseded receipt. Preserve source worktrees used by frozen executions.

Use an isolated implementation worktree and targeted changed-code/refusal
checks; retain legacy parity. On implementation, merge against the expected PR
head and fast-forward main while preserving the six user files, article and
50 protected originals. This planning request performs none of those steps.

The next concrete implementation package should complete **stages 2–4** while
stage 1 continues: formal preservation, first-origin native-support audit,
criterion-specific source evidence, and finite metadata/carry-in/cost plans.
Advance to stages 5–7 only when their actual prerequisites pass. A finite HOLD
memo is completed investigation, but is not an accepted input release.

Existing authority covers routine preparation within its scope. Ask only for
an unresolved material scientific choice, a genuine change to the standing
source/information-set/horizon assumptions, or the separately required named
full-data fitting/replacement approval. Waiting for a decision never counts as
that decision, and successful software tests never substitute for source proof.
