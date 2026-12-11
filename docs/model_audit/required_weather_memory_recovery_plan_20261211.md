# Required metadata: equivalent memory recovery and bounded diagnostics

This is a prospective correction to the
[required-weather continuation plan](required_weather_continuation_plan_20261211.md).
Its scientific scope, task sets, source decisions, field selection, numerical
attestations, HTTP and storage ceilings, and later approval requirements remain
applicable. The owner authorizes the preparation decisions and execution.
No model fit, manuscript change, historical native acquisition or source
adoption is included. Record actual evidence in the
[execution record](required_weather_continuation_execution_20261211.md).

## Confirmed failure and why the correction is equivalent

Metadata r02 stopped on December 11 at **11:20:11 Pacific**. The first local
qualification child exited before creating the metadata owner lock, any real
output, or any request ledger. Both its coordinator and child are inactive.
Its plan, authority, source, intents, launches, startup acknowledgement and
wrapped HOLD remain unchanged. Its generic child-failure message did not retain
stderr, which must be corrected prospectively.

An independently instrumented read-only reproduction identified **OSError 12,
cannot allocate memory**, during the first real inherited resource guard. At
65.77 seconds the 512 MiB address-space limit was reached (524,264 KiB virtual
peak). The failure occurred in `Path.rglob`/`os.scandir` while measuring the
existing future-mean response cache. Validation, terminal readback, setup and
guard construction had passed. No evidence indicates a disk-space or request
allowance failure; approximately 73.4 GiB was free.

The required-scope checker retains more than 80,000 native/record/dependency
paths. Its cached comparison unnecessarily stores long path/stamp tuples and
builds another comparable list on each validation. Measurements on equivalent
80,944-path objects put each list near 27 MiB, before traversal allocations.
The earlier scope-only 512 MiB smoke did not include this full combined resource
guard. Future acceptance must exercise their composition.

Replace the stamp lists with a **streamed SHA-256 digest of the same canonical
path/device/inode/size/mtime records**. Continue to stat every file, reproduce
the original certificate through its frozen producer on initial validation or
any change, check the current retired packet and stopped original process
identities on every validation, and reject changed evidence exactly as before.
Compress the canonical path stream in memory, discard the temporary producer
after its deep replay, and stream-decompress paths during later stat checks.
Do not retain the producer's large path set or create replacement stamp lists.
Use the original producer's task/ledger/native-identity semantics; never call
its memory-heavy cached validator. This changes storage for a comparison, not
the mathematical model, numerical values or evidence requirements. Preserve the
512 MiB limit and every actual guard rather than widening memory or skipping
the filesystem checks.

## Exact new authority and retained production paths

Only new source files implement recovery. Preserve the original r02 metadata,
scope and retirement sources at their exact retained paths and hashes. Use
new control namespace
`gefs_service_retry_20261211_r01/monitor/required_metadata_r03/`.
The new consumer is
[`validate_required_gefs_scope.py`](../../scripts/validate_required_gefs_scope.py);
the new finite coordinator is
[`continue_required_gefs_metadata_recovery.py`](../../scripts/continue_required_gefs_metadata_recovery.py).
Bind the prior r02 HOLD, authority, plan, source, launch/start records and exact
inactive process identities. Admission must prove both registered production
output paths are absent and no metadata request has been spent.

Explicitly retain the two still-unspent production storage names:

```text
rolling_gefs_metadata/run=required_weather_pilot_r02/
rolling_gefs_metadata/run=required_weather_inventory_r02/
```

They identify shared storage for the original finite experiment; the new
authority and actual receipts identify the producing source. No old authority
is rewritten or used to launch a new coordinator. This reuse avoids changing
the frozen retirement policy, which already limits later metadata activity to
these two paths. It does not reuse a completed or partially spent output:
neither exists. The new adapter must refuse any preexisting production output
at admission. Its normal within-run guard may accept only its own subsequently
created, source-bound output and shared prior-run accounting.

### Continuous ownership and the inherited closure observation

The combined smoke exposed a second independent issue after memory passed.
The metadata worker continuously holds the original family, worker and campaign
locks. The original resource audit tries to reopen those locks to prove the
old forecast writer is absent, and therefore mistakes this same metadata
owner for an active original writer. Releasing locks around resource scans or
HTTP would introduce a race and is not an acceptable correction.

Use a new separately bound owner-aware resource bridge. Retain exact canonical
lock descriptors, current PID/start ticks, device/inode identities and kernel
exclusive-FLOCK evidence. Recheck the descriptor and path identities on every
guard. An auditor proxy changes only the lock observation: these exact locks
are held by the verified current metadata owner. Forward every other auditor
operation unchanged. The original full stopped-writer, source, ledger, receipt,
growth-bound and accounting verification must still execute.

Assemble the owned snapshot using the frozen pure resource functions, unchanged
current measurements and decision rules; do not replace frozen module globals
or set successful closure fields by assumption. Outside that exact owned
context, use the original lock-free resource helper. Preserve continuous
ownership throughout ancestry checks, local fixtures and actual requests.
Source-bind the new bridge in the new metadata plan. Test wrong or closed FDs,
path/inode substitution, missing/wrong kernel owner, changed PID/start ticks,
unknown lock paths, live original writers and unchanged cap/free-space refusals.

The first failed r02 qualification consumed one child launch and zero HTTP
attempts. The new prospective packet permits at most four new children: two
local qualifications, then two conditional service phases. The cumulative
qualification/service phase-child ceiling is therefore five across these
packets, with no automatic
restart. HTTP remains at most **nine parents and 18 new attempts across all
shared runs**, with original lifetime exact-request limits and counters.

### Retain only the counts that the registered phase can query

The next composed smoke passed both raw and owned guards, then reproduced
another allocation failure when retaining the full **210,974-key** ancestry
Counter through subsequent scans. Full ancestry replay itself completed under
the unchanged limit. Preserve that entire frozen replay and deduplication.
After its results and the prior metadata counts are merged, retain exact counts
only for the registered phase's missing HEAD/index GET queries, and release the
unrelated keys before the first production guard or Budget copy. Preserve the
global accounting certificate and all prior spending fields independently.

A local Budget subclass must reject any unregistered method/URL query before
calling the unchanged frozen `before` method, resource guard, reservation,
event or network operation. The frozen constructor copies Counter inputs, so
a restricted Counter alone cannot enforce this rule. Relevant counts of zero,
one and two and new increments must produce the same decisions as the full
Counter. Reject an exhausted selected query and every out-of-domain query;
never infer that an omitted old query has zero historical attempts.

Qualification may release its full Counter after producing the actual request
eligibility evidence, since the subsequent fixture uses its own private
accounting. This correction reduces retained memory without skipping ancestry
records, loosening caps, discarding costs or changing a valid scientific input.

The existing 4 MiB monitor allocation contains old and new controls and bounded
failure diagnostics. Keep the 24 MiB cumulative metadata allowance, full
candidate/ancillary/archive reservations and free-space reserve unchanged.
Review remains **4 p.m. Pacific**, resource expiry **6 p.m. Pacific** today.
The same 600/1,800-second acquisition and 900/2,100-second outer windows apply.
Require 6,120 seconds of remaining review runway at full-pipeline admission;
repeat phase/deadline checks after slow guards. No old clock or request cap is
renewed.

## Failure evidence and exact ownership

Capture each new child's stderr through a nonblocking bounded pipe. Retain at
most 32 KiB and read at most 128 KiB. Preserve byte counts, truncation, return
code, phase, full command, PID/start ticks, source and authority. An output
overflow or timeout stops only the exact newly owned child after rechecking its
identity. Never signal a reused or unknown PID. A pipe reader must not block
past the child deadline or allocate unbounded data.

On failure, save the bounded diagnostic under the counted new control namespace
and identify it in the parent's HOLD. Preserve the original error if diagnostic
publication itself fails; the preallocated closeout remains available.
Do not write a generic success, silently restart a child, or publish a fixture
result as a service result. A normal empty stderr need not incur another full
resource scan solely to save an empty file.

## Ordered acceptance and analysis

1. Test the new digest validator for exact unchanged evidence, every stamp-field
   mutation, changed content, current retirement/activity, cached/deep paths,
   strict full identities and schema-declared historical prefixes. The old
   certificate still identifies its original producer; a new verifier is a
   separately bound consumer, not a fictitious replacement producer.
2. Test recovery admission against a live/reused predecessor PID, non-HOLD or
   changed prior receipt, any spent output/request, altered source, changed
   clock/cap, and output aliases. Retain all previous metadata guard/phase tests.
3. Test bounded stderr for normal failure, empty output, oversized stream,
   timeout, stale PID, interrupted/failed publication and returned diagnostic
   identity. Keep fixture data separate from real scientific ledgers.
4. Before launch, perform a read-only **combined 512 MiB** smoke using the real
   certificate, complete actual inherited resource guard, actual ancestry
   accounting and source-bound configuration. Record elapsed time and resident/
   virtual peaks. Scope-only memory success is insufficient. Do not create a
   real request or qualify a synthetic scientific parent through this smoke.
5. After independent review, save the new source-bound plan/authority through
   the existing guarded allocation and launch once with durable intent and
   exact startup verification. Both full real-guard/local-response 512 MiB
   qualification children must pass before any actual service request.
6. Independently assess the real pilot before the next-eight phase. Stop on any
   failure, changed generation, unbalanced charge, cap or deadline. Analyze
   actual parent/range sizes and costs only after a successful service sample.
   Keep the remaining 951-parent metadata plan and all native acquisition
   conditional on their own costed admission.
7. Document actual status, qualified counts and conditional Pacific ETA. Retain
   failed r02 evidence and protected article/reference/user objects. Commit,
   push and merge the reviewed preparation; preserve all runtime source paths.

Any further observed issue requires its own specific diagnosis. An unavailable
provider answer remains a scientific evidence question with no invented ETA.
