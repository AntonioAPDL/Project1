# GEFS service continuation and qualified metadata preparation

Date: December 11, 2026, Pacific. Baseline main is `c6ea9eef9ad8e57322be8fa28e05c24d49b3ff4f`
(PR #50). The owner authorizes implementing, launching and monitoring this
preparation plan and making its bounded preparation decisions. Full-data
replacement model fits still require separate approval. No source adoption,
parameter selection, manuscript revision or reference-result replacement is
implied by a technical preparation result.

## Current diagnosis and preserved evidence

The preceding continuation stopped at 02:38 Pacific after HTTP 503 for
`gefs.20221213/00/atmos/pgrb2ap5/gep28.t00z.pgrb2a.0p50.f672.idx`.
Its monitor closed at 02:41 with `HOLD_INDEPENDENT_REVIEW`. Both processes are
inactive. The revised storage calculation admitted the work; storage did not
cause this failure. An earlier 30-second connection/read failure received its
permitted retry and succeeded. The later status error was deliberately excluded
from the communication-only retry classifier.

Independent ledger replay finds 169,895 successful raw index URLs, including
the previously quarantined task: **169,894/173,599 qualified (97.87%)**.
There are 47 complete qualified origin plans, the same one partial quarantine
origin, December 14 with 3,239/3,472 responses, and December 25 with none.
Exactly **3,705 absent descriptors** remain: 233 plus 3,472. The retained
inventories price their successful bodies at **19,349,659 bytes**. This is a
projection, not a new allowance or a guaranteed final charge.

The stopped ledger is 182,462,268 bytes with SHA-256
`54bdd0f18de0cead3d436b999883c315a16cda0c1d2830bad2c89832fd99015b`.
Preserve that prefix and every original source, plan, authority, failure,
quarantine, successful payload and receipt. Further requests append to the
same lifetime ledger. The lifetime totals are 169,911 attempts and 897,622,810
application-read body bytes, including the five diagnostic attempts and
10,076,160 diagnostic bytes once. Index bodies total 887,546,650 bytes.
The inherited zero uncertain-body count does not measure the unread HTTP 503
entity or all network framing/headers; do not change that accounting scope.

## Decisions and reasons for departing from the prior plan

1. **Allow one narrowly typed HTTP 503 retry.** Repeated one-off interventions
   for a temporary service response are inefficient. Retain the original
   collector's exact status rejection and body-unread settlement, capture the
   fresh status and `Retry-After`, verify its three durable events, and only
   then convert that particular rejection to a typed exception. Communication
   and 503 handling share the original two-lifetime-attempt ceiling. Never
   retry a generic `ValueError`, a malformed index, a changed generation,
   unexpected redirects or other HTTP status. HTTP 429 retains its service stop.
2. **Respect fresh retry instructions.** Observe new `Retry-After` values;
   malformed values stop, a delay beyond 60 seconds defers without a request,
   and an observed absent header uses the bounded two-second fallback. The
   previous transport did not retain that header, so its value remains unknown.
   The owner separately authorizes the failed URL's one remaining exact attempt
   after more than seven hours offline; do not claim historical header compliance.
   These choices follow [RFC 9110, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3)
   and [503 semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4).
3. **Use a new prospective execution window.** The old launch/review window
   has passed. Keep its historical clocks unchanged. This packet has latest
   launch **14:00**, review **16:00**, and expiry **18:00 Pacific today**.
   Check the launch boundary at actual controller launch and the review boundary
   with request/closeout runway before every HTTP attempt, including after backoff.
4. **Avoid repeated deep scans as a metadata timing assumption.** Measure the
   real guard work rather than treating fast fixture execution as qualification.
   The current index helper continues to prohibit metadata HTTP. A separately
   source-bound metadata adapter may prospectively qualify longer CPU windows
   (600 seconds pilot, 1,800 seconds inventory), retaining 30-second HTTP socket
   timeouts, the 7,200-second global ceiling and the one-plus-eight parent scope.
   Its local-response qualification must exercise the actual resource guards
   and retain zero real network requests. Only a passing qualification and a
   successful independent index handoff can enable its pilot.

## Ordered implementation and acceptance gates

| Stage | Work | Required evidence |
|---|---|---|
| A | Verify immutable ancestry, inactive owners, exact missing frontier and new resource calculation | Exact ledger prefix, 47 preserved complete plans, 3,239 partial caches, 3,705 absent tasks, no concurrent writer |
| B | Test new status adapter, runner, ownership and observer | Mock 503→200, repeated/mixed failures, Retry-After, cap/expiry/cache refusals, duplicate-owner rejection without poisoning a legitimate run, exact origin cache routing |
| C | Admit the new 32 MiB packet, prepare exact authorities, retry only the failed URL | HTTP 200, unchanged inventory identity, valid full index and precipitation/soil ranges, exactly one new GET into the December 14 cache |
| D | Qualify at most 63 further attempts | Settled cumulative accounting; no unresolved request; intentional bounded stop or complete inventory; independent receipt/ledger readback |
| E | Launch one owner and one finite observer for absent descriptors only | Bound PID, kernel start, argv, source and authority; no automatic process restart; protected cache reuse requires zero new GETs |
| F | Independently settle the complete inventory | 173,600 visited, 173,599 qualified, one original quarantine, 49 complete campaign origins; exact ledger totals and ≤2 lifetime attempts per URL/range |
| G | Qualify the separate metadata adapter offline, then conditionally launch its one-parent pilot and eight-parent follow-on | Actual guard/local-response timing under new finite CPU bounds; no network in qualification; independent numerical/index proofs before actual HEAD/index GET; ≤9 parents/18 new attempts |
| H | Record execution, merge and preserve | Focused tests, independent source/accounting review, actual launch/result hashes, main/origin agreement and unchanged article/reference/user-owned files |

Stages C–F do not wait for metadata optimization. Stage G is a conditional,
separately reviewed packet, not an implicit permission hidden in the index
resource helper. If its gates do not pass, record the precise HOLD and retain
the successful index work. No historical native GRIB GET is part of Stage G.

## Resource and ownership contract

New runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_retry_20261211_r01/`.
Allocate control 4 MiB, indices 24 MiB and monitor 4 MiB, **32 MiB total**.
The previous recovery's distinct 32 MiB remains reserved and measured. The
aggregate ancillary ceiling is **232 MiB**, with the unchanged 4 GiB candidate
ceiling, entire 40 GiB archive reservation, 320 MiB scratch and 30 GiB minimum
free reserve. Credit only materialized regular-file candidate bytes under the
reviewed logical/allocated rule; do not scan or credit the active archive.

Verify old allocation sources, plans, limits and exact original expiry fields
as historical evidence. Their old expiry does not authorize new writes. The
new authority explicitly covers only this new work and does not renew a spent
source or HTTP allowance. Fresh free space and new writable usage remain checked
under the shared resource lock. No HTTP occurs under that packet lock.

Keep one worker, 1,100,000,000 index-body bytes, 40,000,000,000 source-body bytes,
1,041,600 total attempts, and two attempts per exact request. This new packet
can use at most **7,409** attempts: one remaining attempt for the failed URL
plus two for each of the 3,704 unseen URLs. Its retry and qualification attempts
subtract from this ceiling. All prior attempts remain spent. The original
scientific producer and decoder environment are reused from their actual freeze.

Each single-use stage and controller has an exclusive owner lock. Rejected
duplicates must not write a failure receipt over a legitimate live or completed
owner. All actual process launches record PID, start ticks, full command,
interpreter and source/authority identities. Closed or failed stages are never
silently restarted. Preserve bounded bookkeeping space for terminal failures.

## Scientific preparation that can proceed independently

Reuse the current register and latest scoped decisions; do not repeat resolved
questions or treat every dated earlier HOLD as current. The following are
distinct from the auxiliary full-member index inventory:

- **Future GEFS weather:** 51/51 mean/control numerical candidates are complete
  and independently replayed. The 50-origin index task denominator does not
  measure readiness of these 51 physical input bundles.
- **Gauge:** the current verification quality-policy work and UTC masks are
  already recorded in [the verification policy](verification_mask_policy_20261210.md).
  Reuse the accepted policy and explicit missing-date masks; do not repeat the
  earlier diagnostic-only counts as the current comparison mask.
- **Geography/GloFAS:** current indexed basin context and the fixed geographic
  preparation candidate are already adjudicated in
  [the scoped decisions](scoped_geography_and_soil_quantity_decisions_20261210.md).
  Preserve its representativeness flag and the separate production-map and
  numerical-edition/publication questions. Exact observed/modelled catchment
  equality is not a new requirement for statistical correction.
- **NWM:** [the consumed native comparison](nwm_consumed_native_comparison_20261210.md)
  already includes independent UTC eight-day preparation at all 51 origins.
  The sampled archived values match feature 17684066, while the published study-
  gauge crosswalk points to 17682474. Resolve historical version/reach identity
  and an appropriate source recipe before adoption. More date-bin processing
  does not answer this attribution question.
- **Older historical weather:** retain the scoped provider-supported NLDAS
  format-equivalence decision and its technical extraction evidence. Positive
  scientific-cohort, edition and publication evidence remains necessary; do not
  revive the superseded original-GRIB recovery requirement. Keep the CFS route
  separate where its exact edition/export questions remain unresolved.
- **Recent weather history:** price and qualify the first origin's 120-day,
  960-parent rolling-GEFS metadata support before native expansion. This is not
  the same denominator as the full 821-day shared bridge or the 51 future paths.

Once the required source recipe is accepted and costed, retain shared compressed
history once, create origin/version views, qualify one actual origin through all
nine model readers without inference, then expand to 51 origins. This means
459 input mappings, not 459 fitted models. Statistical calibration and named
replacement-fit approval are later stages.

## Monitoring and conditional estimates

The prior successful throughput was approximately 36.5 indices per minute,
suggesting about 101 minutes of remaining HTTP work. Allow preparation,
qualification, storage checkpoints and independent replay; use live progress
to replace the conditional two-to-two-and-a-half-hour estimate after launch.
Do not promise a completion time for the entire accepted source release while
scientific evidence is unresolved. The observer records success, a precise
HOLD, or the fixed review boundary, and never automatically restarts a collector.

Actual tests, resource measurements, process bindings, results and justified
deviations belong in [the execution record](gefs_service_continuation_execution_20261211.md).
