# Required weather preparation after a settled partial inventory

Date: December 11, 2026, Pacific. This prospective amendment implements the
owner's instruction to finish the useful preparation, adapt to new findings,
verify it independently, and preserve a reproducible record. It follows the
[service-continuation plan](gefs_service_continuation_plan_20261211.md) and
[conditional metadata plan](gefs_service_metadata_plan_20261211.md). Its
execution is recorded [separately](required_weather_continuation_execution_20261211.md).
Full-data replacement fits still require the owner's separate approval.

## Decision: follow the actual dependencies

The auxiliary individual-member index collector stopped at 10:48:37 Pacific.
The same member-30 index returned HTTP 503 on both permitted attempts. The
independent observer closed at 10:53:42 with a HOLD. Both processes have exited;
their receipts and full settled ledger remain unchanged. This is an incomplete
auxiliary inventory, not a successful final inventory.

The current precipitation/soil representation uses the perturbed-ensemble mean
(`geavg`) and control (`gec00`), combined as `(30 * mean + control) / 31`.
It does not require the failed individual perturbation `gep30`, or completion
of every individual perturbation's index. Three independent dependency reviews
established the following actual sets:

| Required component | Unique mean/control parents | Scope |
|---|---:|---|
| First origin's recent history | 960 | First 120 target days, September 26, 2020–January 23, 2021 |
| Complete shared recent-history bridge | 6,568 | 821 target days |
| Future inputs for all study origins | 11,424 | 51 origins, 28 target days each |
| History/future intersection | 400 | Count once in physical retention |
| History/future union | 17,592 | Shared parent identity, not a model-fit count |

The original 960-parent plan predates this failure and is a subset of the
6,568-parent bridge. It has no requested URL in common with the old
individual-member campaign. Only 196 control index URLs from the full bridge
overlap that campaign, and all 196 have successful settled responses. A cached
index is potentially reusable evidence; it does not by itself establish a
qualified parent generation, field definition or native value.

The only unresolved exact URL in the complete legacy ledger is
`gefs.20221213/00/atmos/pgrb2ap5/gep30.t00z.pgrb2a.0p50.f246.idx`.
It is absent from all three required sets. The older quarantined perturbation
is also outside the required sets and remains quarantined. These are positive
set-membership checks, rather than an assumption based on a filename alone.
The 51-origin numerical proof does not reconstruct individual member paths or
prove participation of every perturbation in the provider's published mean;
its existing limitations and unresolved source eligibility remain explicit.

The [original completion plan](weather_input_completion_plan_20261209.md)
explicitly permits a separately documented settled stop when the accepted
representation makes all-member work unnecessary. This amendment exercises
that provision. It replaces only the later metadata adapter's procedural
requirement for global individual-member completion. It retains scientific
source, availability, spatial, physical-definition, resource and numerical
verification requirements.

## Ordered work and evidence

| Stage | Implementation | Acceptance evidence and failure behavior |
|---|---|---|
| 1 | Close the auxiliary scope explicitly | Exact stopped collector/observer identities, terminal failures, full closed ledger, all older prefixes, no pending reservations or uncertain application-read charges; retain 3,552 missing indices |
| 2 | Verify relevant dependencies independently | Source-bound certificate; reproduce actual task identities/counts and all intersections; every unresolved URL outside required sets; revalidate the 51-origin numerical boundary |
| 3 | Retire the unlaunched metadata r01 packet | Bind its source, plan and authority; prove no start, child, qualification, real output or request; preserve it as unspent, not as a successful stage |
| 4 | Create a separate metadata r02 source and authority | New source, immutable plan, certificate and output names; frozen original transports/resource helper unchanged; all old spending and exact-request ceilings retained |
| 5 | Exercise actual guards with local response fixtures | Two qualification children using production's 512 MiB address-space bound, complete owned setup and actual resource guards; zero real network requests; phase timing and cleanup headroom pass |
| 6 | Run one real parent, independently assess it, then the next eight | At most nine parents and 18 new attempts; real HEAD/index GET only; no native GRIB GET; stop on failure, uncertainty, changed generation, cap or deadline |
| 7 | Analyze evidence and preserve the handoff | Measured time, charges, request eligibility and selected native-message sizes; precise remaining work and scientific decisions; tested committed sources, reviewed merge, preserved article/reference objects |

The scope certificate explicitly states
`PARTIAL_ACCOUNTING_CLOSED_RELEVANT_TASKS_UNAFFECTED`. It must not use a
successful-complete-inventory schema, silently relabel the exhausted URL as
quarantined, erase failed attempts, or issue a third attempt. It must refuse a
changed ledger, pending request, live original writer, unknown unresolved URL,
overlapping failure, changed required task set, or changed numerical boundary.
Original campaign/worker/weather-family locks and a canonical metadata owner
remain necessary at actual execution. A matching process number alone is not
evidence of a matching process: retain kernel start ticks and full arguments.

## Prospective authority, resources and timing

The new certificate and metadata controls live under the already allocated
4 MiB monitor subtree of
`project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/`.
Use distinct `required_scope_r01` and `required_metadata_r02` namespaces.
The unlaunched `metadata_service_r01` controls remain untouched. The existing
32 MiB service packet, 232 MiB aggregate ancillary allowance, 4 GiB candidate
allowance, 24 MiB cumulative metadata allowance, 320 MiB scratch, full 40 GiB
archive reservation and 30 GiB free-space reserve all remain enforced.
The full archive reservation is retained even though a separate future policy
could reconsider it; this dependency amendment does not change storage policy.

Reuse the resource helper at its retained, source-bound service worktree path.
Its index-only metadata prohibition remains unchanged: only the separate new
metadata authority may authorize this finite experiment. All earlier source,
method, URL, range, body/header, exact-attempt and previous-run charges count
once. The unlaunched r01 packet creates no new allowance to renew. Check actual
selected requests against every deduplicated ancestor before offline
qualification, and again before real execution.

| Phase | Parents | New-attempt ceiling | Acquisition budget | Outer child bound |
|---|---:|---:|---:|---:|
| Pilot | 1 | 2 | 600 seconds | 900 seconds |
| Next registered sample | 8 | 16 | 1,800 seconds | 2,100 seconds |

The first nine registered parents contain five uncached parents and four
cached parents. A clean sample therefore needs ten actual requests, while
18 remains a ceiling, not a target. A cached row must retain its exact checked
descriptors. A service pilot is required before the next-eight stage; a local
fixture cannot satisfy it. The frozen per-request timeout is 30 seconds, the
exact lifetime ceiling is two, and its total limits remain unchanged.

The existing prospective review is **December 11, 4 p.m. Pacific**, with resource
expiry **6 p.m. Pacific**. No old clock is edited. Require at least 6,120 seconds
before review when starting the full qualification-plus-service pipeline.
After slow guards and immediately before each request/child, recheck the
appropriate phase clock, review/expiry and cleanup margin. Do not start work
whose complete bounded phase can no longer fit. Record a specific HOLD instead
of extending clocks or restarting automatically.

Each child requires durable prelaunch intent, source/authority identity, actual
PID/start ticks/full command and startup acknowledgement. The coordinator may
leave this finite conditional pipeline in the background only after those
checks. Timeout/failed launch cleanup may signal only the exact newly owned
child. Keep the preallocated failure-closeout reserve; never overwrite a
legitimate owner's receipt after rejecting a duplicate.

## Verification and analysis

Reuse the 248 passing tests for unchanged index/resource/timing/metadata logic.
Add meaningful tests for the new certificate and modified metadata dependency:
settled partial acceptance, unresolved relevant URL rejection, changed task
identity/count/hash rejection, pending reservation, live/reused PID,
cap overrun, changed numerical proof, r01 already spent, missing retirement,
and source/authority change. Retain existing slow-guard, expiry, memory cap,
local transport, service HOLD and interrupted cleanup cases. Independent
review must examine actual runtime identities and dependencies as well as tests.

Local qualification establishes actual owned setup, guard cost and memory
feasibility. It does not estimate service latency or establish scientific
parent contents. The service sample must separately reconcile every actual
request, response metadata, range selector, cached row, charge and settlement.
Use measured selected-message lengths to price future work; one-plus-eight
parents do not prove uniform lengths or total history completion. Retain
conservative upper bounds and distinguish estimates from ceilings.

The execution record must give an informative compact table for each distinct
denominator, actual completed/remaining counts, active process state, measured
Pacific timings and conditional ETA. Never present 3,552 auxiliary missing
indices as missing future input bundles, or 51 numerical candidates as 51
scientifically accepted releases. Any unread HTTP error entity or unmeasured
network framing remains outside measured application-read bytes.

Metadata consumers verify the qualified 51-origin numerical attestation,
unchanged record/native identities, exact field union and ledger evidence.
They inherit its earlier numerical replay; they do not reload the native
decoder and repeat that replay in each 512 MiB metadata child. The original
attestation's 448-field last-origin replay and inherited 22,776-field replay
remain distinct. This avoids unnecessary decoder-library memory mappings
without increasing the memory cap or claiming a new numerical experiment.

Retirement certifies that the r01 packet was unused at retirement. Later
revalidation continues to reject r01 or unknown activity while permitting only
the two registered r02 output namespaces. Their actual new spending is checked
by the frozen worker's shared prior-run accounting; it is never described as
zero merely because the retired predecessor was unused.

## Handoff after this bounded stage

1. If either qualification or service sample fails, preserve its exact terminal
   evidence and spending. Diagnose that specific failure; do not restart,
   increase retries or acquire native history automatically.
2. If both pass, use the measured payloads and remaining exact-request eligibility
   to prepare a finite costed plan for the other 951 first-origin metadata
   parents. Source/edition/publication decisions remain explicit prerequisites
   for adopting a complete historical recipe.
3. Continue independent provider-evidence work when new replies arrive.
   For the older January 1993–September 25, 2020 prefix, NLDAS
   provider-supported format equivalence is already allowed;
   positive scientific-cohort/edition/publication evidence is still needed.
   Do not revive the superseded original-GRIB recovery requirement.
4. Preserve the current gauge verification masks, basin/GloFAS scoped decisions,
   fixed geographic candidates and NWM UTC preparation. Historical NWM
   reach/version attribution remains separate from its completed aggregation.
5. Only after accepting and pricing the actual recipe, store shared compressed
   history once and expose consistent origin-specific views. Verify one real
   origin through all nine model readers without inference before expanding
   to all 51 origins (459 mappings). Calibration and replacement fits follow
   their own decisions and explicit fit approval.

No current manuscript, published comparison, reference fit or user-owned
working change is modified by this preparation. Merge the reviewed preparation
sources into main and preserve the exact retained source worktrees used by
runtime authorities.
