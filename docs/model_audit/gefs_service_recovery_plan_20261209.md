# Service recovery and common-input preparation: next-stage plan

Planning revision: 9 December 2026, approximately 18:05–18:15 Pacific.
Repository baseline: `4d0ece7810ac42a6fe6d8a173dbc7f9e71ed579b`.
The [implementation and execution record](gefs_service_recovery_execution_20261209.md)
now records the actual tests and guarded launches implementing this plan.
This document specifies the intended sequence and acceptance conditions;
the execution record supplies observed outcomes. It builds on the
[execution record](weather_input_recovery_execution_20261209.md) and
[source qualification matrix](weather_source_qualification_status_20261209.md).

## Recommended direction

Implement one maintainable, versioned continuation of the existing collector.
Preserve its numerical calculations and cumulative accounting, isolate the
exhausted December request, and qualify one new complete origin before longer
collection. Export each completed origin immediately. Resolve historical and
discharge-source eligibility in parallel; future-weather extraction alone
cannot establish an accepted common input release.

December 25 is an illustration, outside the regular calibration and assessment
summaries in the [registered study](calibration_validation_plan.md). Its service
hold need not stop preparing those regular origins. Keep all 51 dates and roles;
do not discard a date or change a horizon to improve a completeness statistic.

## 1. Verified starting state

At the planning audit boundary, the future collector was stopped and the
separate member-index inventory was running. That inventory does not produce
native weather values or authorize source adoption.

| Evidence | Current state |
|---|---|
| Complete future-weather origins | January 23 and October 5, 2021: 224 parents / 448 fields each |
| Retained complete parents / native fields | 635 / 1,270; all passed the terminal offline replay |
| December 25, 2022 | 187 / 224 parents; 374 / 448 fields; still incomplete |
| Exhausted field | Control SOILW, issue 2022-12-24 00 UTC, lead 504 h; bytes 11,205,990–11,300,735, 94,746 B |
| Failure | Two HTTP 503 responses; both bodies unread; `Retry-After` observed absent |
| Closed lifetime accounting | 1,500 attempts; 102,076,900 observed/charged B; 2,446,784 index B |
| Pending requests / reservations / uncertain charge | 0 / 0 / 0 |
| Other unfinished origins | 48; completing all would give 50 complete / one held, not 51 complete |
| Historical-source and accepted-input status | HOLD; no replacement fits authorized |

The latest ledger is **1,823,483 B**, SHA-256
`84781843471651651b5f24e8e0fa922f2f1effadd0df0cadd138035a55060526`.
This planning audit rechecked it and all **34 original/frozen source bindings**.
Do not start from the earlier successful probe's 1,347-attempt ledger.

Evidence root:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_input_recovery_20261209_r01/
  handoff.r01.json
  future_mean/manifest.json
  future_mean/requests.jsonl
  future_mean/continue_receipt.json
  future_mean/offline_cache_inventory.json
  service_stop_disposition.r01.json
  service_stop_offline_replay.r01.json
  continued_consumer/actual_recovered_conversion.r01.json
  source_review/source_qualification_status.r01.json
```

Two additional audit findings change the implementation sequence:

1. December control lead **720** already has both fields in a registered,
   previously verified cache. Revalidate and close that parent offline first.
   Only after this succeeds may coverage become **636 parents / 1,272 fields**,
   with December at 188 / 224. Do not report this planned closure as completed.
2. The earliest unfinished calibration origin, **February 7, 2021**, has only
   **112 / 224 cached indexes**, and no cached native fields in the inspected
   inventory. A 25-request window at that point would test indexes only. It
   cannot qualify native retrieval or native 503 recovery.

The current live inventory observation was approximately 83,712 / 173,600 tasks,
one quarantine and zero uncertain charges. Free space was approximately
81.065 GiB, versus the 74.3125 GiB joint guard. These are dated observations,
not launch prerequisites that remain true without rechecking.

## 2. Scope and accounting that must remain fixed

Preserve the 21 calibration, three separation, 23 assessment and four
illustration origins; the 1993 state calendar; T 23:59 UTC information deadline;
and T+1 through T+28 targets. Preserve the previous-day GEFS issue, fixed spatial
support, soil depth, units, mean/control formula and physical daily operators.
No statistical parameter, covariate, prior or model-selection decision belongs
to this recovery stage.

| Family-wide limit | Treatment in the next revision |
|---|---|
| 8 GiB charged response bodies | Inherit all spending; do not add a fresh allowance |
| 2 GiB index bodies | A subset constraint, not another 2 GiB on top of the body allowance |
| 68,634 total attempts | Include every actual request attempt and all ancestry |
| Two lifetime attempts per exact request | Exhausted key stays blocked; no implicit third GET |
| One future-candidate request worker | The separately authorized index worker is a distinct existing caller |
| 4 GiB candidate retention | Sum every ancestor and new revision; report logical and allocated bytes |
| 64 MiB ancillary / 16 MiB compact summaries | Count existing outputs and new logs/receipts against the shared allowances |
| 40 GiB original reservation and 30 GiB free reserve | Retain the existing joint guard, including scratch/shared reservations |

Copied ledgers consume storage, but their shared expenditure prefix counts once.
Reference old immutable payloads instead of copying their bodies. A new
directory, URL alias, mirror, overlapping range or issue date must not reset an
exhausted logical field's history.

An additional attempt for the blocked field would be a separate, explicit
service-policy exception with a named key, new ceiling, cooldown and tests.
The recommended first implementation keeps the current two-attempt limit.

## 3. Implementation stages and acceptance conditions

### Stage A — preserve and salvage, entirely offline

- Freeze the latest terminal receipt, ledger, error records, source closure,
  environment, coverage, original outputs and six user files. Verify no future
  worker owns the accounting family and no reservation is unsettled.
- Reuse all 635 parent records. Verify the additional control-720 index,
  response identities, byte ranges, archive metadata and typed fields, then
  create its missing parent closure without a request.
- Refresh the exact cache inventory against all 51 registered origins. The
  continuing index job can create new reusable caches; use only verified
  immutable receipts. Record missing fields separately from missing parents.
- Keep January/October completion receipts and compact files byte-identical.
  Do not recreate them under a new producer merely to simplify the next run.

**Pass:** reconciled latest counters and prefix, preserved references, no
network activity, and explicit actual coverage. The current 21,578 fields not
represented by complete-parent records are not a fresh-download estimate.

### Stage B — generalize the existing continuation once

Develop in a fresh Git worktree. Evolve the canonical collector there while
leaving every old original/frozen source path untouched. Do not create another
date-specific recovery program or another budget implementation.

Introduce an explicit immutable run context: immediate parent, original root
campaign, runtime, accounting family, scientific recipe and finite request
scope. Remove hard-coded parent generations and failed dates from dispatch.
Reuse qualified Budget/Storage, cache validation, index selection, decoder,
mean/control arithmetic and daily operators.

Validate a finite ancestry chain from the original campaign through supported
continuation schema versions to the latest closed parent. Reject cycles,
duplicates, unknown versions, altered scientific recipes, stale parents,
missing source bindings and nonterminal parents. Verify the immediate parent's
entire ledger and counters; bind the original root catalogue and calendar.

Claim one child of the **latest** ledger under the existing family lock. Copy
that closed prefix exactly and preserve the cumulative attempt map. A second
child or concurrent worker must fail before opening a request.

Ownership must bind the root family and immediate **parent receipt/manifest**,
not only the ledger SHA. A zero-request generation can legitimately retain the
same ledger bytes as its parent. Check and advance a family-tip record under
the lock, retaining immutable child claims and receipts. Qualify migration from
the current ledger-keyed claims once; do not reset claims to admit a new run.

Separate source revisions from execution windows. Within a qualified revision,
use unique window identifiers and immutable **ledger-prefix length/hash**
receipts. Later appends must not invalidate earlier closed-window evidence.
Distinguish prefix references from immutable whole-file references explicitly;
validate complete event boundaries rather than passing a prefix hash to a
validator that expects the entire growing file.
Explicit window continuation does not renew budgets or restart a crashed
process automatically.

**Pass:** supported root → continuation → continuation fixtures restore all
five counters once; competing ownership and stale-prefix cases are refused.

### Stage C — isolate service holds and preserve useful progress

Maintain separate records for registered scope, executable requests, complete
origins and held requests. December remains registered and incomplete.
Prioritize the 48 other unfinished origins, starting with February 7 by the
fixed calendar, independently of discharge outcomes or model performance.

Quarantine the precise exhausted field, not the scientific origin itself.
Preserve its valid data. Defer December's remaining unblocked work behind
origins capable of complete export. After control-720 salvage, the original
73 other unclosed fields become **71 uncached, unblocked fields**, subject to
the refreshed inventory. Acquiring those is an optional bounded tail; it still
cannot complete the 28-day December origin without the blocked soil field.

For new typed 503 responses, preserve a remaining second attempt using a
durable deferred state instead of automatically spending it two seconds later.
One component must own retry scheduling; nested retry layers cannot open an
unrecorded third request. Apply all existing byte, attempt, source and space
checks immediately before every actual GET, including a deferred retry.

Proposed operational defaults, to freeze and test before launch:

- With absent `Retry-After`, defer for **15 minutes** initially. Use 30 and
  60 minutes after consecutive unsuccessful service-recovery checks.
- Honor a valid later server deadline. Invalid headers retain an explicit stop
  condition. A deadline beyond the execution's wall-time limit produces a
  durable deferred checkpoint, not an early request.
- After cooldown, allow one useful pending GET whose lifetime allowance remains.
  A successful actual retrieval clears the consecutive-outage counter, but never
  clears request history or expenditure. A second failure of one exact key
  exhausts it and creates a named hold.
- End at three consecutive unsuccessful recovery checks, the resource boundary,
  or **24 hours per execution**, whichever occurs first. Persist that deadline
  from the first wire attempt across all window identifiers; another window
  cannot renew it. Retain a heartbeat at least every 15 seconds during waits
  and check cancellation before every retry. No unlimited loops or automatic
  process restarts.

The unsuccessful sequence is explicit: initial 503 → 15-minute wait → failed
recovery check 1 → 30-minute wait → failed check 2 → 60-minute wait → failed
check 3 → settled service checkpoint. Once a key is exhausted, a later useful
check must use another genuinely required key with remaining allowance.

These are conservative preparation controls, not statistically optimized
settings or a guarantee of service recovery. The prior two-second fallback was
not established as an implementation defect: AWS documents short initial
retries and further backoff. The improvement is durable scheduling and useful
progress under finite limits. [AWS guidance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-design-patterns.html)

HTTP 503 and `Retry-After` support temporary-unavailability handling; the unread
error bodies do not establish the specific provider cause. Preserve the typed
status and date checks. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4)

The pause above governs the **future-candidate family**. The old index collector
uses the same host and has no qualified cooperative stop command. Do not call
this a host-wide quiet period. Any required coordination must first qualify a
settled-request stop; never edit its frozen sources or kill an active response
to simulate one.

Non-503 source, range, ETag, cache-integrity, decoder or physical failures remain
fatal. Preserve the existing 429 stop. Uncertain body exposure must be
conservatively charged and reviewed, never erased to produce clean counters.

### Stage D — close, replay and export each origin independently

Generalize the Python/R lineage checks together. The present R wrapper accepts
only the first failed-parent generation, while the monitor requires all 51
origins before conversion. Neither can support the proposed scheduling unchanged.

Use one explicit schema/ancestry validator and a qualified numerical validation
engine. Keep the original R engine, SHA
`60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb`,
as the parity reference. Retain legacy adapters for old assets; avoid another
generation-specific stack of literal substitutions. Metadata refactoring must
not alter native checks or numerical rules.

Each completed origin must reference its **own actual manifest, producer,
frozen dependencies and evidence**, including when inherited from an ancestor.
A filename or a self-asserted hash is not sufficient producer qualification.
Keep the normalized model-reader format and precision semantics unchanged;
record numerical qualification and actual ancestry in explicit provenance.

On each 224-parent / 448-field origin closure:

1. Recompute its 28 daily rows and conditional numerical bounds.
2. Replay native fields with networking refused and accounting unchanged.
3. Convert to the compact R representation; validate its reader contract.
4. Save immutable completion, replay and conversion receipts immediately.

Run these operations at a settled origin boundary: pause acquisition with no
pending request or reservation and retain family ownership until validation
finishes. Bind the closed ledger prefix and verify no append during this
boundary. Only then resume acquisition. Perform read-only replay within the
owner's context, or use an explicit closed-window handoff; do not launch a
replay child that waits for a lock still held by its parent.

Allow explicit conversion-only recovery of a finite completed-origin set.
Verify existing outputs rather than overwrite them. Partial origins cannot
produce a complete 28-day summary.

Report operational termination, full registered coverage and scientific input
readiness separately. For example, **closed with 50 complete / one held** is a
valid operational result but never full 51-origin completion. If new service
holds occur, even 50 complete origins are not guaranteed.

Define terminal receipt states and exit-code handling together. A verified,
settled `closed_with_holds` or deferred checkpoint may finalize the exact
completed-origin set. The monitor must examine that supported receipt rather
than treating every nonzero exit as the same failure. Unknown or contradictory
states, missing receipts, unsettled accounting and integrity errors remain
failures. Completed-origin replay counts are 448 per recorded complete origin;
22,848 is required only for full 51-origin completion.

### Stage E — offline qualification before requesting data

| Test group | Required evidence |
|---|---|
| Accounting ancestry | Latest 1,500-attempt prefix restored once; all five counters agree; cycles, stale parents and sibling claims refused; valid zero-spend child advances the locked family tip |
| Cache salvage | Existing 635 parents and control-720 payloads verified without HTTP; corrupt caches refused without fallback |
| Partial fields | First field survives failure/cancellation of the second; only genuinely missing eligible fields requested |
| Blocked key | Exhausted control-504 range is never opened; another origin can progress and close |
| Retry ownership | Communication retries plus typed 503 handling cannot exceed two exact attempts |
| Deferred service | Fake-clock tests for absent/valid/invalid/date/long `Retry-After`, cooldowns, useful recovery GET, stop and wall-time boundaries |
| Window persistence | Earlier prefix receipts remain valid after append; duplicate invocation and changed authorization refused |
| Crash accounting | Settled or conservatively charged exposure survives interruption; no allowance reset |
| Origin independence | An origin closes, replays and converts despite a later held origin or unfinished collection |
| Python/R lineage | Supported mixed ancestor/new producers accepted; forged source, unknown schema or altered recipe refused |
| Numerical parity | Reused outputs retain exact hashes; newly generated outputs match physical values, dates, bounds and native references exactly |
| Rejection parity | Old/new validators agree on wrong depth, units, grid, role, count, issue/lead, missing/duplicate endpoint, invalid values, altered bounds and unsupported lineage |
| Incomplete scope | Partial origin refused; 50 plus one hold cannot pass the 51-origin completion test |
| Resources and logs | All revisions, copied ledgers, scratch, summaries and bounded logs counted; one-byte-over-boundary cases refused |
| Scientific readiness | Source/publication and fitting requirements remain enforced after successful numerical collection |

Retain the 214-case connected suite, 50 selected gauge cases and six R cases as
existing evidence. Rerun affected suites and add the new cases; do not promise a
future test count. Reuse unchanged math, feature and nine-model qualifications.
No full fit, simulation study or MCMC run is necessary for this stage.

Compare all retained **1,270 fields at native-record/decoder level**: 896 belong
to complete January/October origins and 374 to incomplete December. Only the
complete origins exercise the full 28-day R conversion. Their **112 physical
values** provide an exact parity check. A newly generated summary may
legitimately differ in declared
producer/ancestry bytes; this does not permit different physical quantities or
silently changed reader semantics. Reused old files must remain byte-identical.

### Stage F — three bounded live gates, then longer collection

All allowances below are proposed execution windows **inside the same inherited
global limits**, not additional family budgets. Refresh cost/cache evidence
immediately before each gate and freeze the actual source/environment closure.

| Gate | Finite scope | Pass condition |
|---|---|---|
| F1: one origin's indexes | February 7's currently missing 112 provider-mean indexes; at most 224 attempts and 32 MiB additional charged body | All 224 origin indexes verified; exact native ranges/cost known; closed accounting |
| F2: native probe | At most 25 additional wire attempts and 16 MiB additional body, using those exact ranges | Correct response/archive/typed metadata, enforced limits and durable partial progress; offline replay of retained probe fields |
| F3: first new full origin | Finish only that origin; at most 896 new native attempts and 128 MiB native body counted from F2's start, subject to exact preflight cost | 224 parents / 448 fields / 28 rows, native replay, compact R conversion and unchanged inherited accounting |

F1's 32 MiB cap covers the conservative 28 MiB reservation ceiling for 112
indexes × two attempts × 128 KiB. Use lower actual costs when known. If an origin
becomes held or the finite window is insufficient, close a checkpoint; do not
quietly grant the next origin a fresh window allowance.

A clean F2 verifies the transport and accounting controls, not long-run service
reliability. The previous successful 25-request probe did not prevent a later
503 stop. Failure, deferral and cancellation behavior therefore need fixture
proof as well as a successful live sample.

After F3 passes, progress through the remaining fixed-calendar origins in small
waves, with one origin's index/cost gate before its native work. Reuse completed
January/October assets. Keep per-origin closure independent of wave completion.
There are then at most **47 other new complete origins** to obtain in addition
to the pilot, with December still held under the unchanged policy.

Heartbeat/status must show actual retained fields/parents, complete/held/pending
origins, current request and not-before time, all counters, resource headroom
and first failure reason. Derive any Pacific-time ETA from sustained fresh
index/native rates and declared waits. Publish no completion ETA while stopped.

## 4. Parallel source work and the first accepted common origin

Do not wait for all future origins before resolving the first eligible input
release. Conversely, do not equate a complete future-weather file with valid
historical inputs. Use the existing readiness evaluator's selected
`release_scope.origins`, preserving all source-qualified-scope requirements.

| Track | Finite next work and acceptance |
|---|---|
| Historical weather | Reuse the six CFS period/variable edition-and-publication cells and exact soil phase/export questions. Inspect genuinely new provider evidence or a specifically identified original object. Accept a justified cohort release bound when sufficient; do not demand per-day old checksums without reason. If evidence remains absent, produce a named alternative/assumption decision memo instead of another generic search. |
| Original NLDAS | Preserve the requirement for recovered originals whenever that route is consumed. A converted current archive is not automatically an original. Do not silently relax this requirement. |
| Fixed spatial/physical support | Keep the fixed early/modern cells and regional interpretation. Resolve actual variable/depth/phase/units and temporal operators. Missing static fields alone do not invalidate the candidate. |
| Recent-weather bridge | Qualify exact d−2 rolling GEFS dependencies through the first eligible origin; this is separate from its T−1 28-day future forecast. Inventory/cost before acquisition; store shared history once. |
| UTC gauge | Resolve a substantive `[91]` meaning or explicitly choose exclusion. The strict candidate reduces the sampled 12 accepted days to nine; it is not yet adopted. Verify true midnight boundaries, gaps, masks and historical publication independently. |
| NWM/GloFAS | Qualify reach/grid, applicable retrospective/forecast versions, issue times, eligible history endpoints, member completeness and actual UTC support. Preserve labelled NWM gap-fill exceptions; partial eighth-day support cannot become a full day by relabelling. |

Historical-source downloads require their own finite inventory/cost scope;
they cannot consume an unrecorded extension of this future-weather allowance.
Do not wait indefinitely for one provider, but do not manufacture evidence when
a bounded review ends without a qualifying source.

Start accepted-input assembly with January 23 if all components qualify;
otherwise use the earliest eligible registered calibration origin. Preserve
the full 1993 state calendar with explicit eligible response masks. Missing
responses do not permit missing direct/transfer covariates, and each consumed
source still needs eligible historical observations under the existing contract.

Resolve the same physical bundle and ordered features through all nine
Gaussian/AL/exAL × U-T1/M-T0/M-T1 mappings without fitting. Verify shared dates,
source identities, historical-only scaling and carry-in, direct regression,
transfer policy and masks, including forecast direct regression in M-T0.
Existing algorithm tests remain valid unless their actual code changes.

## 5. Documentation, repository integration and completion criteria

Maintain one current index pointing to the plan, execution report and source
matrix. Preserve older dated reports. The next implementation should produce:

- Versioned protocol/schema specification, source/environment freeze and tests.
- Latest-parent inheritance/ownership proof and refreshed cache inventory.
- Finite-window receipts with ledger-prefix identities and service deadlines.
- Per-origin coverage, native replay and compact conversion receipts.
- Aggregate resource/preservation observations and named source HOLD reasons.
- A handoff distinguishing numerical coverage, source eligibility, accepted
  input scope and fitting authorization.

Develop and test in an isolated worktree. Commit only intended files, push a
reviewable branch, and merge against its expected head SHA. Fast-forward local
main with exact preservation checks for the existing user edits. Retain any
worktree/source path bound by an old or live frozen manifest. No history rewrite,
old marker deletion or bulk cleanup is part of recovery.

The operational recovery deliverable is finished when the useful scheduled scope is closed
with verified per-origin outputs and explicit holds, resources/accounting are
reconciled, and the first common-origin release either passes its existing
source requirements or has precise evidence-backed blockers. Full registered
future coverage is a separate 51/51 condition. A declared remaining hold must
not be reported as a completed scientific input release.

Statistical calibration, numerical/prior selection and full-data refits remain
later work. Full-data replacement requires the owner's separate approval and
eventually includes all nine models on the same accepted inputs. The article
and current reference fits remain unchanged in this preparation stage.
