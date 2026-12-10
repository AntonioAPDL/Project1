# Versioned bridge for terminal numerical acceptance

The first terminal audit stopped with **HOLD** at “Window and generation scopes
differ.” Its window receipt stores completed origins in a dictionary; its
generation receipt stores their references in a list. Comparing that list to
the dictionary's serialized value order made order part of an otherwise
unchanged scope. The original source, authority, completion, assessment and
request ledger remain preserved.

The correction compares checked completion references by their own origin,
rejecting missing, duplicate, relabelled or altered references. That equivalence
is an identity check. It does not replace native numerical replay. A fresh r02
audit must complete the unchanged full offline replay and compact validation
before this bridge can produce an acceptance certificate.

## What the bridge verifies

`scripts/bridge_gefs_terminal_acceptance.py` provides read-only APIs. It never
downloads, signals an existing process, changes a request ledger or authority,
fits a model or adopts an input release.

`make_certificate()` requires all of the following:

- The exact original frozen auditor and authorization, with the original HOLD
  caused specifically by the observed scope-order comparison.
- Identical Python syntax outside `terminal_receipts` and its new helper,
  `completed_origin_scope_proof`. The new auditor remains explicitly bound by
  its own source identity.
- Unchanged parent sources, runtime, request lineage, clocks, deadlines and
  scientific authority. Only the new auditor/source freeze, separate output
  root, narrowed 2 MiB output limit and additive preparation roots may differ.
- An atomic r02 PASS, no resource-failure sentinel, matching completion and
  assessment, zero HTTP and fitting, actual native replay PASS, unchanged
  independent accounting and the identical stopped parent ledger.
- An independent origin-keyed comparison of the actual window/generation
  references, including their hashes, completion status and origin dates.
- Separate reporting of the covered scope. A partial collection remains partial;
  its held origin is not converted into an accepted origin.

The large closed ledger is stream-hashed once and reused only while its device,
inode, size and modification timestamp remain unchanged. Certificate caching
also tracks the individual completion files. Changed source or evidence stamps
force revalidation. The original resource module still performs its own closed
ledger, stopped-owner and accounting-lock checks. Neither publication nor the
numerical edition of a source is certified here.

The exact generation receipt bound by the new terminal assessment is 3,778,233
bytes. Only that checked path and hash receive an 8 MiB read limit; ordinary
bridge evidence retains its 2 MiB limit. The stopped request ledger is handled
separately by streaming. The actual read-only certificate construction passed
for 50 completed origins, retaining the incomplete registered-scope flag.

## Versioned downstream integration

`validate_certificate(ref, force_deep=False)` checks the exact retained
certificate. `resource_adapter(ref)` returns a **fresh private instance** of
the original frozen overnight resource module. It substitutes the corrected
terminal receipt check only after the full r02 acceptance certificate passes.
The original module's PID, ledger, lock, free-space, future-growth and GloFAS
closure rules remain in force.

The adapter exposes the existing `resource_snapshot(new_root, force_deep=...)`,
`admit_follow_on(...)` and `admit_report(...)` APIs. Both candidate and ancillary
profiles include all four preparation roots: the two common-input roots, the
original overnight root and the new reconciliation root. No cap is raised or
storage omitted. Old authorities and old frozen module globals are untouched.

The metadata worker can retain the original auditor identity for unchanged
resource and lock functions. Its explicit new child authorization can point to
the r02 completion and the same closed parent ledger. Its boundary check does
not call the defective completion-order comparison. A generic “ignore HOLD”
switch or replacement of the original completion file is unnecessary.

## Zero-acquisition handoffs

The original overnight supervisor cannot consume a new auditor identity through
its frozen source. A replacement must use a separate source, authorization and
output path. It must not modify or restart the used invocation.

`zero_supervisor_handoff()` requires the exact original launch and authority,
the original process stopped, its owner lock free, all three tasks still waiting,
and no packet-start markers, child logs, output receipts or request ledgers.
It performs no stop itself. The root must separately authorize and execute any
necessary process stop, then retain this proof. The existing NWM and gauge plans,
limits, output paths and zero request histories can then be carried into explicit
derived authorities; any changed guard reference must be documented. A fresh
authority is not a reset of an attempted packet.

The old metadata waiter already has a terminal HOLD receipt stating “Parent
terminal audit did not pass.” `zero_metadata_waiter_handoff(authority_ref,
launch_ref)` verifies its exact frozen source/launch, stopped process, actual
receipt and absence of run directories, child authorizations and historical
request ledgers. This closed outcome can be recognized before its original
expiry. The original deadline remains unchanged; a new finite controller has
its own authority and must retain all request ancestry, pilot limits and shared
resource gates. Any prior acquisition refuses the zero-request mechanism and
requires a scoped accounting review.

After root retains the initial retirement proof,
`validate_supervisor_handoff(ref)` checks its exact launch, authority, source,
status and deadlines again, and requires the retired PID to remain stopped,
its owner lock free and its own launch markers absent. It permits subsequent
NWM or gauge outputs created under separately approved authorities. Initial
zero acquisition is a preserved historical assertion, rather than a claim
that those reused output directories must remain empty indefinitely.

## Reproduction and remaining work

```sh
python3 -B -m pytest -q tests/python/test_bridge_gefs_terminal_acceptance.py -p no:cacheprovider
```

The fixtures cover the actual old/new auditor syntax difference, independent
origin identities, missing numerical replay, altered authority or accounting,
source and ledger changes, cache invalidation, four-root resource adaptation,
live-owner refusal and zero-acquisition handoffs. They perform no network
requests, process signalling or inference.

An actual certificate can be constructed only after r02 finishes successfully.
The new supervisor then needs its own reviewed source and authority. The older
member-index job must still settle before historical metadata acquisition, and
source/publication gates remain separate from numerical acceptance. Existing
NWM, gauge and metadata allowances are preserved. No replacement fit is
authorized by the audit repair or this bridge.
