# Finite NLDAS session: next implementation plan

December 11, 2026, Pacific. Baseline main
`2b20532a6d18983c1c6dc78a7035122d7caf472b` (PR 63).
This advances the remaining execution seam in the
[monthly integration record](nldas_monthly_campaign_execution_20261211.md).
The existing collection, reference results, article and executed sources remain
preserved. This stage implements and actually qualifies offline software; it
does not start historical acquisition or model fitting.

## Audit and chosen scope

The previous implementation already qualifies monthly calendars, cumulative
no-retry accounting, strict daily derivation, native representation and independent
replay. Its actual fixture runner supplied hardcoded Basic/Bearer strings rather
than transferring a parsed authentication token between the three monthly tasks.
It also did not test a parent execution clock or fresh egress eligibility checks.
That is the next concrete missing seam. Another priced-packet report or a repeat
of the same parser tests would not fill it.

Implement a thin session around the existing `Campaign`, `run_capture()`,
`AttemptJournal`, private transport and token parser. Require explicit callbacks
for source eligibility, resource admission, credentials, connection creation and
publication, plus a monotonic clock and finite deadlines. Supply no credential
reader, default real connection, live CLI, resumed grant or automatic retry.
Do not add another project resource-accounting framework.

The old history resource helpers contain expired December 11 clocks and different
allocation sizes. Do not call them to mint a new acquisition grant, change their
expiry or borrow the active GEFS controller's allowance. A future live session
requires fresh physical admission and execution authority. The all-component
bundle cost remains unknown where it was previously unknown.

The 999 slots are a prospective new-execution ceiling, not a replacement for
already spent historical costs. For example, reusing the two existing boundary
months would leave 331 months / 993 first-pass slots, alongside seven already
spent boundary requests (one was extra authentication): at least 1,000 combined
requests, not 999. Exact reuse still requires native/query/cohort/hash replay;
take no reuse credit and repeat no successful field merely because this new
session exists. Keep old spending and future residual work separately bound.

## Stage 1: lifecycle, ordering and finite failure closeout

1. Run source, resource and clock preflight **before constructing or stepping
   the campaign**. A held source must reach no credential callback, new file,
   publisher or connection factory. Constructor defaults must confer no admission.
2. Repeat eligibility and clock checks before each durable attempt intent.
   Recheck after slow callbacks, credential loading and publication, and immediately
   before connection creation. Existing request accounting still owns all HTTP
   framing and uncertainty charges.
3. Separate the deadline for starting requests from a finite later closeout
   expiry. Use the existing 120-second maximum request, capped by remaining
   parent time and a declared closeout reservation. Insufficient time stops new
   attempts. A failure may publish only its bounded existing evidence within
   closeout capacity; it cannot trigger another authentication or request.
4. Authenticate once per selected month. Obtain private credentials only through
   the injected callback; form Basic authorization in memory; parse the actual
   successful authentication response with the existing token parser; supply
   that month's Bearer token to precipitation and soil. Never carry the preceding
   month's token into the next month or refresh after a failure.
5. Keep username/password/Basic/token material available only as needed for exact
   known-secret screening. Remove strong references at month completion and all
   failure/finish paths. Do not claim secure memory erasure. In particular, remove
   the private authentication response from the `CaptureResult.outcome` before
   handing the safe report/journal to the campaign.
6. Retain fixed nonprivate failure categories, exact cumulative spending and
   reserved closeout. No arbitrary callback exception text enters persistent
   reports. Production readiness, source adoption and fitting flags remain false.

Source eligibility for acquiring the NLDAS prefix concerns its **two** products'
positive cohort/edition/publication evidence. It must not require the final
eleven-profile model-input bundle to be complete before retrieving missing
history. Conversely, acquiring the prefix does not accept it for model inputs;
complete independent physical replay and the existing full-source loader remain
later requirements. Injected gates test ordering, not the scientific adequacy
of a future live decision.

## Stage 2: focused checks and bounded actual offline execution

Test the new adapter rather than rerunning the unchanged calendar/parser suites.
Cover held/expired initial gates, slow admission and credential callbacks,
expiration after durable intent, final egress checks, deadline propagation,
authentication failure/invalid tokens, request-order refusal, token rotation,
secret reflections, failure closeout, callback privacy and dropped private
references. Independently inspect the lifecycle and add distinct failure tests.

Run the actual new adapter on fictional January 1993, leap February 1996 and
final-partial September 2020 responses through all nine tasks. Reuse existing
fictional CSV generation and independent monthly replay; do not duplicate the
derivation implementation. Verify real Basic-to-token-to-Bearer transitions,
exact daily calculations, complete cleanup, cumulative costs and artifact hashes.

Also read the single explicitly named current source-view JSON and its identity
under a small-file bound. Exercise its actually held NLDAS cohort/publication
condition with inaccessible credential, publication and connection canaries.
Assert zero calls and zero session artifacts. This reads diagnostic metadata,
not a native archive, and grants no scientific acceptance.

Actual execution limits: 512 MiB address space, 120 CPU seconds, 180 wall seconds,
256 KiB per-file output, 2 MiB retained temporary fixture content and 256 KiB
scratch. Forbid real network/DNS, subprocesses and `.netrc`; permit only the
explicit small source-view file in project runtime. The child writes no runtime
output. Retain a compact sanitized report with exact evidence/source bindings
and remove the temporary fixture. Independently read back the saved report.

## Stage 3: preservation, integration and subsequent work

Check source identities, user-file preservation, article cleanliness, document
links, test outcomes and independent review. Reuse the existing sparse worktree,
commit/push the completed code and evidence, merge at the expected head and
fast-forward main without stashing or replacing user edits.

The GEFS finite controller continues independently. Observe only its fixed
progress/closure records and exact process identities; do not run competing full
inventories, alter active sources/limits or turn provisional captures into accepted
parents. The last observation at 20:36 Pacific was batch 2 active, 132 new
attempts, with accepted progress still 265/960.

After this stage, actual source eligibility, verified retained reuse, joint
storage/scratch/free-space admission, live credential wiring, owned worker/process
limits and a new finite source-bound grant still precede historical retrieval.
Prepare those once their inputs exist rather than asserting fictional gates are
real decisions. After GEFS metadata closure, reconcile and price exact missing
native fields. One complete first origin and its nine no-fit reader checks
precede expansion to all 51; calibration and replacement fits remain later stages.
