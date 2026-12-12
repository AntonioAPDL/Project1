# NLDAS single-attempt accounting and cleanup core

This implements the smallest useful offline dependency identified in the
[historical acquisition specification](historical_acquisition_readiness_20261211.md).
The full 333-month collector, scientific source decision, aggregate retry
coordinator, joint resource admission and accepted historical inputs remain
unfinished. No credential lookup, real source request, native-array reading,
model fitting or article change is part of this qualification.

## Why this component is needed

The existing NLDAS private HTTP transport counts raw status/header and body
framing correctly and has already supported the finite day/month experiments.
Its old fragment journal can grow with the number of reads. It therefore cannot
be assumed to satisfy the prospective **8 KiB per attempted request** aggregate
ledger allowance.

Read-only inspection and independent fake-socket reproduction also found a
specific cleanup weakness: exceptions in its final wire-charge or settlement
callbacks can occur before its response/connection cleanup. A header-read
callback can fail while `getresponse()` is still constructing the response, so
tracking only successfully returned response objects is insufficient. The
original source, authorities and captures remain unchanged.

The new [core](../../scripts/nldas_coalesced_attempt.py) reuses that exact
transport function's code with private task/limit bindings, as the earlier
explicit NLDAS profiles do. It adds a finite accounting journal and independent
outer cleanup. There is no new generic network or resource framework.

## Fixed single-attempt contract

An independently supplied contract names the attempt, task, method, public URL,
body/header reservations and privacy role. Only the exact existing Earthdata
authentication URL or the fixed Giovanni point/quantity/monthly-prefix requests
are permitted. The latter cover January 1993–September 25, 2020, including the
correct following midnight. Precipitation begins at 01 UTC; soil at 06 UTC.
Leap months and the final partial month retain their actual calendars.

URLs must be bounded ASCII strings without control characters, additional
query parameters or alternate locations/products. Authentication/science body
reservations remain 16/64 KiB; each header reservation remains 16 KiB. The
validated request contract is immutable internally and returned only as a copy.
Changing a caller's input dictionary cannot change the eventual request.

The journal contains at most these three durable events:

1. The exact reservation, synchronized to the new file **and its parent
   directory** before connection construction.
2. The returned HTTP status, with `headers={}`.
3. The complete observed/uncertain wire settlement.

Each event is at most 1 KiB; each journal at most 8 KiB and 64 events. In
ordinary operation there are three events, independent of TCP fragmentation.
Space for settlement is reserved before earlier records. Writes use a fresh
mode-600 regular file, refuse aliases/symlinks and recheck the owned inode and
expected length before appending. A failed append/synchronization or malformed
callback poisons the journal and prevents continued use. Existing or partially
created files are never overwritten to restart an attempt.

Wire-charge callbacks update fixed-size in-memory counters instead of producing
one record per fragment. The settlement must equal those counters, respect the
independent caps and preserve unobserved exposure. Returned entity length is
distinct from raw body-wire costs: a fixture with three decoded entity bytes
has 30 body-wire bytes when chunk framing and a trailer are included.

No provider header **values**, authentication payloads, credentials, tokens,
exception messages or partial exception bodies enter this accounting journal.
Even nominally public ETag/Date values can echo private input. Exact native
response/header retention is a future collector responsibility under its
separate declared allocation, rather than an implied property of this core.

## Cleanup and interpretation

`exercise_attempt()` requires an explicit injected connection factory. It has
no default real connection, no credential reader and no acquisition CLI. It
tracks each constructed connection and each response immediately when
`response_class` constructs it, before `begin()` or `getresponse()` can fail.
An outer `finally` attempts every response close and every connection close
independently of the transport/journal callbacks.

If a close fails, the outcome records a fixed cleanup-failure category and
does not claim proven closure. Other handles still receive their close attempt.
Provider exception text, traceback and `IncompleteRead.partial` are not exported.
Only `outcome.report()` is suitable for persistence: returned headers and body
are explicitly memory-only fields. The core writes no native archive and does
not preserve a truncated native response. Those outstanding responsibilities
must be implemented before a full-history collector is qualified.

`completed=True` means the single transport/journal operation completed without
reported cleanup failure. A fully framed HTTP 500 can have complete, accurate
accounting. It is **not** a successful scientific source response; a later
collector must separately require HTTP 200, retain the public response safely,
parse/check its physical metadata/calendar and apply source-eligibility rules.
Likewise, a clean wire settlement remains valid when subsequent cleanup fails;
cleanup failure does not invent additional observed or uncertain wire bytes.

## Independent accounting replay

The separate [auditor](../../scripts/audit_nldas_coalesced_attempt.py) imports
no writer/transport functions and performs no filesystem or credential action.
Its pure interface is:

```python
reconcile(raw_bytes_or_none, independently_selected_expected_request,
          request_started=None)
```

It checks exact schemas, typed integer counts, duplicate/nonfinite JSON,
UTF-8/newline completeness, event byte/count limits, UTC witnesses, ordering,
identities, privacy role, status witness and reservation-bounded settlement.
Missing, torn, malformed, reordered, duplicated or otherwise ambiguous closure
retains the full independently supplied body/header reservations. A journal
cannot choose its own cheaper ceiling.

Only an explicitly independent `request_started=False` witness with no journal
bytes establishes zero started cost. The default `None` means unknown and is
conservative. Any nonempty ambiguous journal remains charged even if a caller
supplies `False`. A valid unclean settlement retains full body reservation and,
when headers were not witnessed, full header reservation. `SETTLED` is an
accounting disposition, not success, permission to retry or source adoption.

The auditor checks durable reservations and settlement consistency. Since wire
fragments are coalesced in memory, it does **not** independently resummate
omitted TCP fragments. Synthetic wire-reader fixtures separately establish
counter behavior against exact known HTTP bytes.

## Offline qualification and next dependency

Focused fixtures forbid socket/credential access and inject finite fake
connections. They exercise complete and chunked responses, one-byte body reads,
callback failures before construction and during headers/body/settlement,
failed file/directory synchronization, connection timeouts, truncation, private
canaries, header-value omission, close failures, repeated ownership, expiry,
wrong authorization, bounded exact prefix selectors and HTTP 500 accounting.
They verify unchanged original function bytes/globals and the independent
auditor's costs. The replay suite additionally exercises corrupt, missing and
ambiguous journals against independent expected reservations.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -B -m pytest -q -p no:cacheprovider \
  tests/python/test_nldas_coalesced_attempt.py \
  tests/python/test_audit_nldas_coalesced_attempt.py
```

Actual final test counts, source hashes and the root's additional bounded fake
qualification belong in the execution record. No live source request is needed
to validate this component, and no successful prior month is repeated.

The [execution record](nldas_coalesced_attempt_execution_20261211.md) and
[saved eight-case qualification](nldas_coalesced_attempt_qualification_20261211.json)
record the completed checks. Reproduce the synthetic qualification with:

```sh
python3 -B scripts/qualify_nldas_coalesced_attempt_offline.py
```

This driver supplies only in-memory fictional HTTP connections, refuses real
sockets, creates small temporary journals and removes them after replay. Exact
journal bytes are included in its sanitized stdout for subsequent independent
readback; payloads and provider header values are absent. New runs have new UTC
journal witnesses and hashes while their case arithmetic remains comparable.

Next, integrate this qualified primitive with the existing monthly task calendar,
safe native retention, full cumulative/no-retry-or-selected-retry accounting,
bounded derived files, independent daily replay and fresh joint admission.
Positive historical-cohort/publication evidence and a source-bound finite
acquisition authority remain separate prerequisites to full-prefix collection.
