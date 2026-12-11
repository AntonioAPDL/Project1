# Verify completed GEFS metadata under its actual prospective clock

This amendment follows the [reader-recovery execution](gefs_bounded_reader_recovery_execution_20261211.md).
It addresses a concrete inherited validation mismatch found during independent
review of the first twelve successful production parents. It does not change
the running program, a request allowance, a scientific result or an old record.

## Finding and decision

The running, immutable producer is 56,130 bytes, SHA-256
`ce683d4087e556e56e5ff19ce170a9abe975adeaf29559dc04449b030b583231`.
Its actual prospective production authority explicitly grants a **5:30 p.m.
Pacific review**, within the unchanged **6 p.m. resource expiry**. The grant
is 1,643 bytes, SHA-256
`073c1169003141308a4bed2ef328b114e6405e6f92add66bb0cbb822f2962c66`.
Acquisition guards use those current bounds.

However, `audit_records()` calls the frozen earlier ledger parser in
`continue_required_gefs_metadata_recovery.py`. That parser checks historical
request timestamps against its own **4 p.m.** review. Its final audit can
therefore produce HOLD for otherwise valid current-grant requests issued
between 4 and 5:30 p.m. The first mixed-twelve audit occurred before 4 p.m.
and remains valid. This mismatch affects final validation, not current
request authorization. The running producer and every original record stay
unchanged; no request is repeated to repair an auditor's clock.

Prepare a separate, source-bound, network-prohibited verifier. It independently
checks the completed metadata using the clock already in the actual current
grant. Preserve any original HOLD exactly, alongside the new certificate.
The certificate qualifies metadata evidence only: it cannot adopt a scientific
source, retrieve a native GRIB file, promote a bundle, change an article or fit
a model.

## Stages and acceptance conditions

1. **Pin the cause and sources.** Record the exact frozen ledger-parser source
   and normalized function structure. The new parser must retain its request,
   settlement, reservation, charge, URL and UTC checks, with the actual
   prospective review/expiry supplied explicitly. Frozen module globals and
   functions must not be replaced or patched. Test old-boundary, between-
   boundary, exact-new-boundary, wrong-zone and expiry cases.
2. **Bind prospective verification authority.** Commit the new source, tests
   and this plan before launch. A separate tracked input authority binds them
   to the actual production grant, qualification and candidate plan. It grants
   zero requests, zero retries and one bounded verification. It preserves all
   historical costs and original resource obligations. This input remains
   outside the active runtime tree, like other repository source/plan inputs.
   Runtime bookkeeping cannot be published with the free-owner helper while
   the active child retains the three original family locks.
3. **Wait without modifying the run.** A bounded, low-frequency observer may
   read exact parent/child/outer-observer process identities and terminal
   markers. It neither signals nor restarts them. Bind the outer observer's
   actual PID/start/argv and its parent relationship to the production
   supervisor while both are alive. Begin verification only after all three
   original identities stopped and the original observer's terminal exit
   record exists. Refuse unconfirmed identity, partial closeout or timeout.
4. **Validate the full retained evidence.** Require exactly 128 registered
   completed parents, 244 distinct current requests (124 HEAD / 120 index GET),
   all settled HTTP 200 responses and zero uncertain charges. Recompute raw
   index digests, object sizes/edition headers, method/URL/request-ID lineage,
   retained references, strict member roles, scientific ranges and native-size
   totals. Check the exact ledger path and full identity, source/authority/
   candidate/remaining-manifest lineage, typed permission flags and original
   cumulative ceilings. Reconcile the earlier ten requests exactly once.
5. **Accept only the specific closed outcomes.** Allow the normal
   `phase_complete` path with a successful original parent/outer exit. For a
   full-parent HOLD, require the exact inherited clock-error cause, the
   original parser's matching failure and a passing complete current-clock
   audit. Require appropriate failed child/parent/outer diagnostics and
   unchanged original receipt. Reject any incomplete parent set, HTTP failure,
   unsettled/uncertain charge, source/range/flag error, resource refusal,
   unrelated HOLD, missing diagnostic or timestamp outside the actual grant.
6. **Publish counted, distinct evidence after closure.** Use the unchanged
   original resource helper and packet lock once its original owners are free.
   Publish bounded admission/verification/certificate controls inside the
   existing `bounded_metadata_r02` namespace and 4 MiB monitor allocation.
   Recheck time, free space, incoming allocation and source/evidence bindings.
   Do not rewrite any worker receipt, ledger, HOLD, previous authority or
   cumulative cost. The new certificate states both its own verification
   result and the preserved original outcome.
7. **Review the closeout.** Independently check final certificate, input
   authority, preserved receipts/ledger and stopped processes. If all 128 pass,
   record 137/960 completed parents, 823 parents / 1,642 missing queries and
   254 lifetime metadata requests. Keep scientific source/bundle acceptance,
   original auxiliary-member gaps and all fitting decisions separate.

## Tests and operational limits

Test parser structural equivalence and boundary behavior; malformed/duplicate/
unsettled requests; uncertain charges; incorrect response status; modified
source/authority/ledger/parent/index/range/flag/cost; incomplete scope; the
specific clock-only HOLD versus unrelated failure; live/reused process IDs;
missing outer closeout; late/expired admission; and exactly bounded publication.
Exercise waiting and publication with isolated fixtures and forbid network.
Run the read-only first-twelve regression against its exact ledger prefix.
Do not call the old whole-ledger parser on an actively growing ledger and
mistake later legitimate requests for corruption of the first prefix.

The verifier uses the same interpreter and bounded memory/file sizes as its
qualified metadata counterpart. It must finish within the current prospective
verification window and original resource expiry; it cannot renew either.
Keep all runtime writes bounded and charged after producer closure. Document
actual source hashes, tests, launch identity, wait deadline and terminal result
in the execution record. A background waiter is not completed verification.
