# Recover weather preparation and deliver accepted common inputs

Planning revision, 9 December 2026, America/Los_Angeles. Repository baseline:
`cd0d8e02d84d2e714f9b0f34bc4cdba8e065641e` ([PR #29](https://github.com/AntonioAPDL/Project1/pull/29)).
This document updates the next actions in the [input-completion plan](weather_input_completion_plan_20261209.md)
after inspecting the failed continuation, retained data and governing input
contract. It authorizes no restart, download, source change or model fit.
The earlier [execution record](weather_input_completion_execution_20261209.md)
remains a dated account of launch and initial successful checks.

**Implementation update:** the user's subsequent instruction authorizes this
preparation package. The [new execution record](weather_input_recovery_execution_20261209.md)
reports actual recovery, tests, acquisition status and remaining source holds.
The planning restrictions above describe the earlier planning turn; execution
does not authorize full-data replacement fits or imply source acceptance.

## Recommendation

First recover the existing future-weather collection with verified checkpoint
reuse and unchanged lifetime limits. Close historical-source and discharge-input
questions in parallel, then assemble one eligible common origin before expanding
the accepted release. Finish input preparation before choosing the statistical
calibration protocol. Keep the article and existing fitted results unchanged.

Do not repeat the January experiment, all-nine algorithm qualification or broad
archive searches. The principal new implementation is controlled continuation,
origin-level completion and explicit handling of the observed HTTP 503.

## Audited starting point

The future collector stopped at **14:31:32 Pacific / 22:31:32 UTC**, followed by
the supervisor's terminal receipt. The unsuccessful request was the provider
mean's 0–0.1 m SOILW field for issue **2022-12-24 00 UTC**, lead **636 hours**,
study origin **2022-12-25**: bytes **9,137,796–9,233,833**, or **96,038 B**.
It received HTTP 503. The XML error body was left unread. This was the first
lifetime attempt for that exact URL/range. No uncertain body charge remains.

The stop follows the current conservative transport policy: status validation
raises an error that is deliberately excluded from communication-error retry.
The existing worker/controller are one-shot; their start markers, original
ledger authorization, counter checks and wave directories prevent direct restart.
Deleting markers or changing the old authorization would bypass that design.

| Component | Verified state during this planning review |
|---|---:|
| Closed lifetime ledger | 1,322 attempts; 85,252,980 B observed and charged |
| Pending / uncertain charges | 0 / 0 |
| Valid retained parent completions | 545 / 11,424, approximately 4.77% |
| Corresponding retained native fields | 1,090 / 22,848 |
| January 23 origin | 224 parents / 448 fields; origin receipt closed |
| October 5 origin | 224 / 448 retained; daily export/origin closure pending |
| December 25 origin | 97 / 224 parents; 194 / 448 fields retained |
| Future indexes closed in retained plans | 672, covering the first three origins |
| Cached response payload identities checked | 1,762; no mismatch found |
| Original/frozen source bindings checked | 30; no mismatch found |
| Origins lacking complete payloads | 49 |
| Origins lacking completion receipts | 50 |

The 21,758 fields and 10,752 indexes not yet represented in these closed
records are **not estimates of new downloads**: additional qualified external
caches must be inventoried first. October's origin closure was deferred until
the entire two-origin wave finished. Its payloads can be reconstructed and
closed offline after revalidation; this is a priority recovery improvement.
The final failed progress counter, 224, counts closed origins × 224 and must
not be presented as the actual 545 retained parent completions.

The closed ledger is 1,593,086 B, SHA-256
`e23eed6a28c2d0131949e3191d63c84a48c776831aba39402a71d9d657e9c5a0`.
Its first 426,861 B are the exact closed January ledger. Every recorded exact
request currently has one attempt. The failed request has one permitted
attempt remaining under the existing two-attempt ceiling.

At **15:06 Pacific**, free space was **81.436 GiB**, versus the conservative
**74.3125 GiB** joint requirement. Aggregate candidate logical retention was
138,911,685 B, below 4 GiB. The old member-index controller remained healthy:
72,448 / 173,600 tasks visited, 72,447 qualified and one quarantined. That is
index inventory, not completed native weather forecasts.

A fresh bounded provider-message query returned the same three IDs as the
earlier observation, with no new page or message ID. The returned evidence
therefore supplies no new substantive edition/publication statement. No mail
was sent, credentials accessed or native data retrieved during this planning.

## Preserved scientific and operational decisions

- Keep the 51 registered origins and their **21 calibration / 3 separation /
  23 assessment / 4 illustration** roles; retain the common 1993 state calendar.
- Keep the information deadline T 23:59 UTC and targets T+1 through T+28.
  Future GEFS uses T−1 00 UTC; rolling historical GEFS uses each target d's
  separate d−2 issue. Exact source keys determine cache reuse.
- Retain the bounded-preparation definition `(30 * provider_mean + control)/31`,
  physical daily operators and conditional numerical assumptions. Actual
  member participation and predictive equivalence remain unproven.
- Preserve original NLDAS recovery requirements and the fixed regional CFS
  cells. CFS adoption and any historical assumption revision require an
  explicit scientific decision supported by evidence.
- Keep the member reader, existing article/results and protected evidence.
  All nine Gaussian/AL/exAL U-T1/M-T0/M-T1 variants must share accepted weather
  and feature identities. Direct regression remains additional to transfer;
  M-T0 retains forecast direct regression.
- No lambda, discount, c, epsilon, prior or covariate selection belongs to
  this preparation package. Full-data replacement fits retain their separate
  approval requirement and eventually include all nine variants.

## Stage 1 — freeze failure and recover completed work offline

**Deliverable:** an immutable failure disposition, exact remaining-work inventory
and an independently reconstructed October candidate.

1. Bind the failed receipt, ledger, request/header/error records, manifest,
   frozen source closure, environment and supervisor terminal status. Prove
   there is no live future worker, pending request, reservation or service-stop
   condition. Keep the old failed state explicitly failed.
2. Revalidate all cached receipts against URL/range, archive identity, byte
   hash and typed metadata. Re-decode the retained fields needed for reuse.
   Reconstruct complete parents and identify any single retained field from an
   interrupted parent. An orphan body without valid evidence is not a cache hit.
3. Reconstruct October's 28 daily rows from its complete 448 fields and verify
   point, layer, count, intervals, physical operators and conditional bounds.
   Create a new origin-closure receipt with explicit recovery lineage; preserve
   January's original receipt. Perform compact conversion and offline replay
   without another request for those complete origins.
4. Calculate pending tasks as the frozen full target set minus verified evidence.
   Record eligible external cache hits separately from missing data. Keep all
   origins in the coverage matrix, including incomplete ones.

**Pass condition:** unchanged protected identities; reconciled closed accounting;
reproducible complete-origin arithmetic; no new HTTP or fabricated member rows.

## Stage 2 — implement and test an explicit continuation

**Deliverable:** a new frozen implementation/manifest/authorization, developed in
a separate worktree, without changing the old frozen source paths.

Use the existing Budget, Storage, decoder, mathematical rules and R interfaces.
Extend orchestration only where continuation requires it; do not create a
second model or release framework.

### Accounting and lineage

Create a distinct continuation runtime. Start its append-only ledger with an
**exact byte copy of the closed failed ledger**, binding that immutable parent
and failed receipt. This preserves one lifetime accounting chain while leaving
the old closed file unchanged. Count copied ancestry once: the starting counters
are 1,322 attempts and 85,252,980 B, not zero and not their sum with January.
The current `closed_spending()` accepts successful receipts only; extend its
terminal-state handling narrowly and test failed-but-closed ledgers. Never
relabel the failed run as successful.

Keep the full 51-origin target manifest and derive remaining requests from
verified cache/parent evidence. Use new exclusive markers and per-revision
receipts. Completed origin/day artifacts must be immutable and idempotent;
repeated local resolution verifies their identities rather than overwriting.

Require one exclusive owner for the entire future-candidate accounting family,
in addition to runtime locks. Bind the sole authorized child of each closed
ledger before requesting data. Two sibling continuations must not independently
spend the same inherited remaining allowance. If any branch already exists,
reconcile it before authorizing another child; test concurrent child creation.

The continuation must respect the same cumulative **8 GiB source-body,
2 GiB index-body, 68,634 total-attempt and two-attempt-per-exact-request**
ceilings, with one request worker. Aggregate retention remains **4 GiB across
all candidate revisions**, not 4 GiB per directory. Account for closed old
files, linked payloads, copied ledgers, scratch, logs and compact summaries.
Retain the original 40 GiB obligation and 30 GiB free reserve until separately
released. Allocate the continuation only the remaining shared capacity.

Revise the current single-runtime `aggregate_guard()` explicitly: enumerate
all candidate revisions and their actual logical/allocated storage categories.
Simply changing `RUNTIME` would misclassify the old approximately 82 MB future
runtime as ancillary data and fail its 64 MiB allowance. Copied ledger files
consume real storage even though their shared expenditure prefix counts once.

Migrate producer-to-R lineage deliberately. The converter currently checks
the manifest kind and producer filename. Either retain its supported schema
with actual new revision identities, or add a versioned supported continuation
schema and corresponding refusal tests. Preserve January's original producer;
October and new closures must bind their actual recovery producer, source freeze
and closed ancestor. An unrecognized producer cannot pass by merely presenting
a well-shaped hash or claiming to be the original program.

### HTTP 503 and process control

Add an explicit opt-in, typed HTTP-503 policy in the candidate continuation.
Keep the globally qualified old recovery policy unchanged. Record status and
`Retry-After` before deciding. HTTP 503 can describe temporary service
unavailability; `Retry-After` can specify a delay in seconds or an HTTP date.
[RFC 9110, sections 15.6.4 and 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4)

Retry only after accounting is settled, no valid response is already retained,
the exact request has an attempt remaining and every byte/space/ownership guard
passes. Use at most the remaining second attempt. Respect a valid server delay;
if it exceeds the bounded in-process wait, write a deferred checkpoint rather
than retry early or block without a heartbeat. An absent/malformed delay has an
explicit bounded policy. Do not infer the previous response omitted the header:
the old selected-header record did not capture `Retry-After`.

Keep 429/service stops, authentication/redirects, missing objects, changed ETags,
invalid ranges, corrupt caches and physical/numerical failures terminal. Do not
change the requested issue, member role, point or horizon to get a successful
response. Further status classes require a separately reviewed rule.

Close each origin as soon as its 224 parents are validated. Wave boundaries
still govern index-first costing and resource checks; they must not delay an
already complete origin's receipt. Report retained fields/parents, complete
payload origins, closed origins, completed waves and wire attempts separately.
Make cancellation observable between settled requests. Retain explicit
continuation rather than unlimited automatic process restarts.

### Required targeted tests

| Scenario | Required result |
|---|---|
| Failed-but-closed ancestor / copied prefix | Exact counters and attempts restored once; old failed receipt unchanged. |
| Cache-only January/October recovery | No network call; identical daily physical values and typed summaries. |
| First field retained, second missing | Reuse the first; acquire only the eligible missing range. |
| 503 then correct 206 | At most the remaining attempt; both attempts retained in the ledger. |
| Second failure / exhausted request | Stop without a third attempt or allowance reset. |
| Delay seconds/date/malformed/long delay | Declared scheduling rule; no premature retry or silent long wait. |
| Partial-body interruption / abandoned reservation | Conservative settlement survives process interruption. |
| Corrupt cache, changed source, wrong range or field | Stop; no fallback download or relaxed validation. |
| Complete origin inside unfinished wave | Valid closure survives later wave failure. |
| Two controllers / missing started ledger | Exclusive owner; reject a fresh allowance. |
| Two children of one failed ledger | Family-wide ownership prevents duplicate remaining allowance. |
| Source/index/retention/free-space boundary | Refuse one byte beyond the applicable cumulative bound. |
| Replay and R conversion after continuation | Full revised lineage; unsupported producer refused; no acquisition-ledger mutation or fit. |

Rerun the affected existing acquisition/monitor tests and these new recovery
cases. Reuse the already passing feature, reader and all-nine algorithm
qualification unless their actual code or assumptions change.

## Stage 3 — bounded live recovery, then complete future coverage

**First gate:** reattempt the exact 96,038-byte failed field once, after the
offline and fixture checks pass. Verify its expected 206 response, archive
identity, native soil metadata and unchanged accounting lineage.

**Second gate:** use a deterministic recovery window of at most **25 new wire
attempts and 16 MiB additional response body**, inside all inherited caps.
The first 96,038-byte reattempt is included in both limits, not additional.
Compute its exact reservations before launch; cache hits consume no wire
attempt. This is an operational recovery check, not a statistical validation
sample or a new allowance. Stop on any failed guard; reconcile and replay the
window before allowing the longer continuation.

Finish December's structural origin, then the remaining fixed chronological
waves. Verify and close origins individually. Reuse all accepted evidence;
never redownload January or October to demonstrate progress. The completed
target remains 51 origins × 28 days and 22,848 typed native fields.

Retain the persistent supervisor, finite attempts and exact index/native cost
gates. Status must include heartbeat, settled/pending requests, cumulative
observed/uncertain bytes, partial-parent state, retained bytes, free reserve,
per-origin coverage and the first failure reason. Derive Pacific-time ETAs
from measured fresh-request rates, separately for indexes/native processing;
cached replay rates do not predict download completion. Publish no completion
ETA while the future job is stopped.

Replay each completed origin locally; after all 51 close, perform the full
network-refused replay and compact R conversion. Verify **22,848 decoded
fields**, 51 complete 28-row summaries, all 448 provenance references per
origin, unchanged acquisition accounting and false source/fitting flags.
Allow verified local conversion to continue from immutable completed outputs
after a conversion-only interruption; do not rerun acquisition.

Keep the old all-member index controller during recovery qualification.
It has no existing cooperative checkpoint-stop command. Afterwards choose
natural completion or separately qualify a controlled settled-request stop;
do not write an unused stop flag, alter its frozen code or kill an active
response. Retain its quarantine and receipts, with no native promotion.

## Stage 4 — resolve historical and product acceptance in parallel

Use the existing [source disposition](weather_input_source_disposition_20261209.md)
and [historical decision handoff](weather_input_decision_handoff_20261209.md).
For each question, record the evidence needed, evidence inspected, bounded
next action, outcome and decision. Check genuinely new provider information;
do not repeat acknowledged requests or exhausted generic searches.

| Component | Finite next work and acceptance |
|---|---|
| Historical weather source | Evaluate recovered original NLDAS or applicable CFS evidence. Close CFS's six period/variable edition-and-release cells plus early/modern soil-phase/export lineage. A cohort-bound authoritative statement and a justified release bound before the earliest origin can suffice; per-day historical checksums or executables are not mandatory. |
| Fixed spatial support | Preserve early node (169,762), modern (258,1163) and regional interpretation, including the early cell's approximately 18.239 km displacement/outside-basin context. Missing LAND/HGT alone is not a veto; contradictory support requires a scientific decision. |
| Recent-weather bridge | Qualify the distinct 821-day d−2 GEFS recipe and missing metadata. Only 50 exact future-issue overlaps can be reused at the matching first target day; one long forecast never supplies rolling history. |
| UTC gauge | Compare explicit exclusion of unmapped `[91]` readings with any recovered authoritative definition; measure resulting coverage/masks before choosing. Fix actual-midnight boundary and gap policy. Preserve the 1993 state calendar; do not silently interpolate or accept unmapped flags. Historical publication remains a separate requirement. |
| NWM | Resolve reach/version correspondence, documented forecast-history exceptions, exact issued times, full UTC support, seven members and applicable edition/publication bounds. Do not require v2.1 history at a declared v2.0 origin. A partial eighth day cannot be called complete; any horizon/issue-policy change must be decided before comparisons. |
| GloFAS | Verify reach/grid, operational/historical version, consolidation edition and latency, native daily support and complete members/leads. Current consolidated history is not automatically an old published edition. |

A completed UTC day T ends after T 23:59. Keep calendar states through T and
mask unavailable responses using actual source-specific endpoints, which may
precede T−1. A missing response mask cannot replace a missing direct/transfer
covariate.

For historical weather, end the bounded evidence review with one concrete
disposition: recover originals, qualify a named compatible alternative, or
request an explicit revision to the historical-data assumption/study scope.
State what remains unprovable and the scientific consequences. Do not silently
relax the original-edition requirement or wait indefinitely for a reply.

Choose a named candidate for bounded investigation, then qualify a finite
physical/temporal compatibility sample at the 2011 transition, relevant spatial
regimes and CFS–GEFS boundary. Candidate selection is not final source adoption;
record source acceptance only after the applicable physical, lineage and
availability checks pass.
Exclude known publication-ineligible monthly diagnostic files. Separate
structural diagnostics from as-of eligible training data. If source differences
require statistical alignment, specify its permitted training information
before estimating an adjustment; no forecast outcome selects the cell, source
or correction.

Only then inventory, cost and acquire the accepted historical collection in
finite waves: the approximately 10,130-day earlier prefix and the complete
821-day rolling bridge are separate eventual obligations. For the first release,
acquire the common prefix and only the rolling days/dependencies needed through
that origin. Extend shared assets for later origins; do not require all 821 days
before the first eligible release. Freeze midnight/carry-in dependencies, exact
source keys, byte/storage limits and replay rules first. Store common history
once rather than 51 copies.

## Stage 5 — update the release policy and assemble one eligible origin

This stage can proceed as soon as one origin's components are eligible while
stage 3 collects the remaining future origins. It does not require the global
51-origin acquisition/replay receipt before a scoped pilot release.

The current `config/weather_to_refit_stage_contract_20261207.json` still names
31 actual weather members. The optional scalar reader is implemented, but its
existence does not amend that policy. Before authoritative use, make an explicit
versioned policy change naming the deterministic mean/control representation,
physical operators, conditional precision, lost member/spread capabilities and
eligible sources. Preserve the old contract and reader. Update the governing
evaluator and its relevant refusal tests together; do not manufacture a passing
qualification or weaken the old member rule.

Reuse the existing evaluator's finite **release_scope**. It already permits
one registered origin; all 51 need not be accepted before any pilot release.
Choose a registered calibration origin by complete eligible components and
documented source versions, not observed model performance. January is useful
if eligible; otherwise use the earliest eligible registered calibration origin.
An accepted origin still requires complete qualified history, future weather,
gauge/product support and explicit masks. Numerical GEFS completion alone is
insufficient.

Here, complete history means a complete state calendar, eligible covariates and
explicit response masks, not an observed response on every day. Preserve the
qualified restriction requiring at least one eligible historical observation
per consumed source.

Resolve that origin through the existing shared readers and product/model
adapters. Test all nine mappings without fitting:

- Same accepted physical assets, dates, ordered feature columns and identities.
- Physical weather combination before transformations; hydrological members
  retain their declared per-member transformation and aggregation order.
- Historical-prefix-only scaling, exact antecedent/carry-in rules, and explicit
  source-specific observation masks without deleting calendar states.
- Direct regression and transfer retained according to each variant's declared
  policy, including forecast direct regression in M-T0.
- Incorrect lineage, unavailable editions, missing covariates, altered hashes
  and partial horizon support refused.

Then expand to representative source-version/temporal regimes and the accepted
release scope. Keep all registered roles; incomplete components receive named
origin-specific HOLD reasons. Repeating the earlier 70 small algorithm-fit
executions or starting MCMC is unnecessary for this input-assembly stage.

## Stage 6 — final handoff before statistical selection

An accepted handoff must bind:

1. The versioned input policy, scientific decisions, registered roles and finite
   accepted origin scope.
2. Immutable physical source chunks, source versions, publication evidence,
   point/depth/units/UTC support, exceptions and missingness masks.
3. Complete origin manifests referencing shared assets; feature recipes,
   historical normalization/carry-in and actual nine-model mapping identities.
4. Closed acquisition and continuation ancestry, failures/retries, source and
   environment hashes, resource reports, offline replays and compact summaries.
5. A component-by-origin acceptance matrix distinguishing numerical completion,
   physical validity, historical availability and release acceptance.

Store the 28 daily weather values/bounds and compact provenance references once;
preserve source-native evidence under the accepted retention policy. Do not
store repeated full model fits, histories or posterior arrays in preparation
outputs. Keep float64 values; compression must be lossless. Add a documented
archive/retention decision before deleting any old fit or source evidence.

The next conversation then fixes the calibration protocol and numerical
settings with the owner. An approved real-data diagnostic uses the agreed
2010-to-cutoff subset. Full replacement fits use the common accepted 1993
history and require separate explicit approval for all nine variants.

## Documentation, reproduction and implementation sequence

Retain the existing source registry/readiness evaluator and add versioned
continuation records, rather than another overlapping approval framework.
Proposed new artifacts are: failure disposition; verified cache/coverage
inventory; continuation specification and failed-ledger ancestry; focused test
report; bounded recovery-window report; per-origin closure receipts; full
replay/compact export receipt; updated source decisions and accepted-origin
release manifests. These are planned deliverables, not existing completed work.

The current stopped state can be inspected offline at:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_inputs_completion_20261209_r01/
  future_mean/manifest.json
  future_mean/requests.jsonl
  future_mean/receipt.json
  future_controller/status.json
  future_controller/outer_receipt.json
  jan28/analysis.json
  features/stage2_report.json
  shared_mean_weather/january_integration_verification.r01.json
```

Failure request/header/error/stop records are at ledger lines **6166–6169**.
Relevant existing implementations are
[`collect_gefs_mean_future.py`](../../scripts/collect_gefs_mean_future.py),
[`gefs_mean_control_transport.py`](../../scripts/gefs_mean_control_transport.py),
[`gefs_transport_recovery.py`](../../scripts/gefs_transport_recovery.py),
[`prepare_weather_mean_campaign.py`](../../scripts/prepare_weather_mean_campaign.py),
[`monitor_gefs_mean_future.py`](../../scripts/monitor_gefs_mean_future.py),
[`prepare_mean_weather_summary.R`](../../scripts/prepare_mean_weather_summary.R)
and [`check_weather_to_refit_readiness.py`](../../scripts/check_weather_to_refit_readiness.py).

Implement stages **1–3 first**, with stage 4's finite evidence work in parallel.
Do not launch historical full preparation before its source decision, or
calibration/refits before the applicable later decisions. When implementation
is requested, commit tested code and updated records in an isolated branch,
merge with an expected head SHA, preserve user edits and retain source worktrees
required by live/frozen manifests. Check protected identities and article/fit
preservation before and after integration.

This planning turn changes documentation only. It does not implement the
continuation, retry the failed field, stop the old index controller or modify
article/model results.
