# NLDAS monthly integration: offline implementation plan

December 11, 2026, Pacific. Baseline main
`1f7793d6d57367d715ee5dd7e468519e40d206ac` (PR 62).
This advances the remaining integration identified in the
[attempt-accounting execution](nldas_coalesced_attempt_execution_20261211.md).
It preserves completed code, tests and real diagnostic captures.

## Audit and decisions

The single-attempt journal and cleanup adapter are qualified. Remaining work
is monthly composition: exact task calendars, one cumulative budget, public
response retention including failures, strict daily interpretation and independent
replay. Implement these using existing calendar, envelope, transport and Decimal
operators; do not introduce another generic request/resource framework.

Use the previously proposed **no-retry** alternative for this first integration:
333 months, 333 authentication slots, 666 scientific slots, 999 attempts,
49,102,848 body bytes and 16,367,616 header bytes. These are aggregate abort
ceilings, not guaranteed costs or acquisition permission. The 2,331-attempt
alternative remains documented and unselected. No month or failed request
renews spent/reserved capacity. Known completed fields must not be redownloaded
merely because a new executor exists; real reuse needs its own exact evidence.

Two additional concrete issues require prospective correction. First, a failed
transport can discard decoded partial content before returning; copying only
`HTTPResponse.read()` output is insufficient to preserve all observed fragments.
Second, the old CSV reader can ignore a nonblank one-column line inside otherwise
complete hourly data. Preserve old sources/evidence and address both in new
monthly integration code.

The existing GEFS controller remains unchanged. At 20:06 Pacific, batch 1 was
closed, batch 2 was progressing and 265/960 metadata parents were accepted.
Source-cohort/publication questions remain open; this work performs no new
scientific retrieval, credential lookup, source promotion or model fitting.

## Stage 1: exact calendar and cumulative campaign state

Reuse `monthly_chunks()` and its 333 rows / 10,130 targets. Derive each exact
authentication/rain/soil task from the fixed month, role and existing point.
Keep September 26, 2020, 00 UTC as closing support only; preserve leap months,
hourly precipitation endpoints and four selected soil endpoints per target.

Bind the compact calendar and deterministic task rule rather than serializing
999 full URLs into the 256 KiB control allocation. Persist request intent before
an injected runner is allowed to act. Maintain typed global attempts/body/header
and uncertainty totals. Refuse duplicate, skipped or reordered attempts, changed
contracts and continuation after ambiguous accounting or failed interpretation.
Account private authentication fully while retaining no private response body.
Stop on the first failed authentication, non-200 scientific response, incomplete
capture, parser failure or resource/finalization failure. Add no automatic retry.

Synthetic-only execution requires explicit injected components. No credential
reader or default live transport is added. Real reuse, full execution authority,
scientific eligibility and joint physical admission remain external prerequisites.

## Stage 2: bounded public native retention and strict interpretation

Compose a private observation hook beneath the unchanged transport/core. Capture
successful underlying public body reads before accounting callbacks can fail;
do not confuse native CSV entity bytes with HTTP chunk framing or trailers.
On complete responses, retain the decoded entity once. On failure, retain the
observed raw body-wire prefix with an explicit unparsed/partial representation
label. A partial prefix is not a complete entity or a daily observation.
Partial chunked responses are withheld at this stage: chunk framing can split
an echoed known secret, so a substring check of raw wire bytes is insufficient.
Record that fixed privacy reason and all charges. Complete decoded chunked
responses and safely screened non-chunked prefixes remain separately supported;
do not describe withheld content as retained evidence.

Authentication bypasses body/header capture. Check caller-supplied known secrets
before writing any public evidence. Do not redact data then call it lossless.
Retain only the declared safe header subset and state that it is not a complete
raw HTTP-header archive; secret header fields remain excluded. Wire header costs
stay charged independently of retained headers.

Compress in bounded memory, preserve raw/gzip hashes, enforce explicit file and
aggregate caps, and refuse expansion beyond the existing allowance. Do not use
compressed-size estimates, raw fallback or filesystem padding as new content
capacity. Reserve closeout space and report partial/finalization failures without
replacing old artifacts. Native, header, journal, per-attempt metadata, monthly
derived output and global control consume their separately declared pools.

Before reusing the existing Decimal/month parser, validate every nonblank CSV
row with strict quoting and exactly two columns. Allow the known blank separator;
reject extra nonblank text, duplicate metadata/timestamps, malformed quoting,
missing/extra hours and incompatible quantity/units/location/range. Reuse the
established precipitation sum and soil conversion/four-endpoint mean. Preserve
literal numerical precision and missingness; no imputation or source adoption.

## Stage 3: independent replay and focused failure checks

Use a separate reader that imports neither the new campaign nor native writer.
Derive expected tasks from the existing calendar, independently reconcile the
per-attempt journals, verify bounded artifacts and raw/gzip identities, and
recompute complete monthly metadata/calendar/daily values using the existing
independent Decimal reader with its own strict-row check. Refuse to parse an
unparsed wire-prefix artifact as a complete native entity.

Test global budget composition across months and failure boundaries, no resets
or success-field repeats, malformed result/intent contracts, interrupted
publication, private-authentication failure, HTTP 500, incomplete and ambiguous
settlements, parse and storage failures. Test complete/chunked/truncated public
capture, callback failures after observed fragments, known-secret echoes,
known secrets split by chunk framing, gzip expansion, artifact mutation, limits
and malformed interior/trailing CSV.

Run a complete 333-month/999-slot metadata-only fictional fold and representative
coupled native/parser checks for January 1993, leap February 1996 and the final
partial September 2020. Do not call the metadata fold a 333-month physical-data
qualification. Actual bounded qualification uses temporary fictional data only,
with at most 2 MiB retained fixture content and 256 KiB scratch, no project-runtime
outputs, credentials, provider calls, native scientific archives or fits. Save a
compact sanitized report and independently verify its numerical/accounting claims.

## Stage 4: preservation, integration and remaining admission

Check source identities, fixture scope, uncertainty treatment, actual tests and
independent review. Preserve the primary checkout's user edits and article,
original boundary/month/pilot sources, previous qualifications and active GEFS
source/authority bytes. Reuse the existing sparse worktree. Record actual outcomes,
link current navigation, commit/push/merge and fast-forward main safely.

Monitor GEFS using fixed launch/progress/audit/closure records and exact process
identities. Retain its finite transition/stop rules. Before native acquisition,
the integrated executor still needs source-qualified scope, verified retained
reuse, an accepted safe-header/privacy/representation policy, real cumulative
storage/worker/scratch admission and a fresh finite source-bound execution grant.
No offline result replaces those conditions. After metadata closure, reconcile
the native GEFS request inventory and price missing fields. Prepare a complete
first-origin bundle and all nine no-fit mappings before expanding the release;
calibration and replacement fits remain later stages.
