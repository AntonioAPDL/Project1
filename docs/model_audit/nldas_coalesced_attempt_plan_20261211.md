# NLDAS attempt accounting: bounded offline implementation plan

December 11, 2026, Pacific. Baseline main
`cb779b1514c75a56accf43836558bd45011aba09`, merged through PR 61.
This is the next implementation step identified by the completed
[parallel preparation](parallel_source_acquisition_execution_20261211.md).

## Audit and scope decision

The existing monthly NLDAS transport already checks exact requests, private
authentication, response framing and deadlines. Replacing it would duplicate
qualified work. Its per-fragment durable callback, however, is not a demonstrated
fit for the proposed 8 KiB aggregate journal allowance per attempt. Its final
accounting callbacks also precede socket cleanup: an exception from a callback
can bypass that cleanup. Both are concrete implementation dependencies of the
future historical collector and can be addressed using synthetic responses now.

Implement a narrow new accounting adapter and independent replay. Preserve the
executed pilot, month and boundary source bytes; isolate frozen function globals
using the existing profile pattern. Do not write another resource framework,
replace the transport parser, repeat completed real-month pilots, or implement
full-prefix scheduling in this step.

The first metadata packet remains under the existing finite GEFS controller.
At 19:44 Pacific, one batch had closed, batch 2 was live, 265/960 records were
accepted and 695 remained. An incremental incoming-mail search after the prior
19:31:20 review found no additional research messages. No provider contact is
repeated. Existing scientific-source holds and the current 51-origin protocol
remain unchanged.

## Stage 1: freeze the attempt contract

Bind each journal to an externally specified exact public task identity and
finite body/header reservations. Keep private authorization exclusively in
memory. Record a durable reservation before any connection attempt; failure
to publish that reservation must prevent I/O. Do not derive a fresh allowance
from a new task label, directory, process or repaired log.

Coalesce observed and uncertain wire charges in memory. Persist only bounded
reservation/header-summary/settlement events rather than an event per response
fragment. Enforce at most 1 KiB per event, 64 events and 8 KiB total per attempt,
with sufficient room left for terminal accounting. Do not persist response
payloads, credentials, tokens, secret headers or exception text in the journal.
Do not truncate a required accounting fact to make it fit.

Use a tracked connection factory and outer cleanup so callback, framing,
timeout, header serialization and final-settlement failures cannot skip
response-stream or connection closure. Track an HTTP response when constructed,
before its `begin()` or the connection's `getresponse()` can raise. Preserve
exception categories without exporting private
provider text. No default network-capable entry point or credentials lookup
is introduced by this offline core.
Attempt every owned cleanup independently even if another close raises; such
failure remains a HOLD and is not described as proven resource closure.

Exit: a small implementation with explicit caller responsibilities. Durable
publication, native-body retention, complete campaign accounting and scientific
acceptance are distinct obligations; none is inferred from another.

## Stage 2: independently reconcile complete and damaged journals

Provide a separate small pure replay implementation that does not import the
producer or transport. Supply the task and reservation contract independently;
do not trust a journal's self-declared limits. Bound raw input length and event
counts, reject malformed/ambiguous JSON and incompatible identity/counter types,
and check event order, uniqueness, nonnegative totals and reservation limits.

A torn, missing, conflicting or unsettled journal must retain conservative
full reserved exposure when the independently recorded start witness says an
attempt could have begun. Do not treat absent settlement as zero spending.
Return accounting diagnostics only: no automatic retry, resumption, old-budget
restoration, source promotion or acquisition permission follows from replay.

Exit: independent reconstruction of settled charges and conservative unresolved
exposure, including mutation and truncation cases.

## Stage 3: synthetic transport and failure qualification

Use small fictional HTTP responses and injected local connection objects;
forbid real sockets and credentials access. Compare clean content-length and
chunked responses with the unchanged wire-reader semantics, including framing
bytes. Exercise highly fragmented input, malformed/truncated framing, oversized
headers/body, private authentication, secret header/body echoes, expired deadlines,
connection errors and response/connection cleanup failures.
Journal summaries must exclude arbitrary provider header values and all payloads;
do not claim the inherited transport can identify an unknown echoed secret.
Any guard on returned public content must use explicitly supplied caller-known
secrets, and cannot establish universal absence of private material.

Inject failures at reservation, header publication and settlement. Verify that
pre-I/O refusal starts no connection, later failures close owned resources, and
independent replay conservatively retains exposure. Verify aggregate/per-event
bounds under fragmentation; a low row count alone is not a byte-bound proof.
Do not claim successful HTTP settlement proves native retention or CSV/daily
arithmetic, and do not permit a successful field to be silently downloaded again.

The core must refuse reuse of the same started attempt. Cross-attempt and
cross-month successful-field reuse belongs to the later campaign executor;
a new object or label cannot by itself grant another request allowance.

Run the changed focused tests once stable. Independently inspect their scope and
run a bounded actual synthetic qualification using the new adapter and replay;
save only a compact sanitized result. No real scientific request, native archive,
model fit or source-adoption action is included.

## Stage 4: preservation, integration and next gate

Review actual code, tests and qualification output against the contract. Recheck
relevant protected identities, existing user edits and article state. Update the
current acquisition guide prospectively without editing frozen execution sources,
authorities, receipts, old counts or costs. Commit, push, review and merge the
new implementation and documentation, then fast-forward the primary checkout.

Observe the collector through its fixed progress/closure/terminal records and
exact process identities. Keep all automatic transition and stop rules intact.
Do not start another inventory or native downloader alongside it.

After this core passes, the future collector still requires exact month/task
inventory, cumulative attempt/body/header accounting across months and private
authentication, lossless public-native retention including failures, bounded
derived/control/scratch storage, qualified failure finalization, scientific
scope and fresh joint execution admission. Only then is full-history retrieval
ready. Gauge pagination remains a separate task; its current one-page HOLD
behavior is preserved. Closed GEFS metadata and source-cohort answers continue
to govern preparation of the first complete real input bundle and its nine
no-fit mappings. Calibration and replacement fits remain later stages.
