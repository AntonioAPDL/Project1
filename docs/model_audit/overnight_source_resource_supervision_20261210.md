# Shared resource supervision for overnight input preparation

`audit_overnight_source_resources.py` measures actual candidate, ancillary and
summary bytes, allocated bytes and physical free space. It adds both existing
common-input roots and the new overnight runtime to the original resource
profile. All bytes in the new runtime count as both candidate and ancillary;
there is no new exclusion, reclassification, cap increase or relocation of old
evidence. Nested roots count once within each class. Symlinks cannot conceal
retention. The unchanged ceilings are 4 GiB candidate, 64 MiB ancillary, 16 MiB
summaries and 74.3125 GiB physical free-space reserve.

The older full-member forecast campaign has a separate original **40 GiB**
retention class. Its diagnostic 32 MiB and partial-inventory runtime 64 MiB are
reserved inside that original class. It is not silently included under the new
4 GiB candidate/64 MiB ancillary profile. The physical-free guard retains the
entire older 40 GiB forecast obligation, in addition to 30 GiB untouched free
reserve, 4 GiB shared candidate headroom and 320 MiB scratch. This full obligation
is not reduced from index progress or completion. The snapshot reports this
decomposition explicitly; no repeated scan of the large older tree is needed.

## Admission versus observation

`resource_snapshot(extra_root, force_deep=False)` returns actual measurements,
source identities, bounded process identities/RSS, the remaining-growth forecast,
terminal reservation and the GloFAS queue/native state. It performs no HTTP,
file writes, signals, restarts, fitting or source acceptance.

`admit_follow_on(snapshot, incoming_retained_bytes)` requires the complete
worst-case retention of the proposed packet, including final reports and logs.
It combines measured usage, outstanding reservations and proposed bytes in the
candidate and ancillary classes. Summary headroom stays separate and cannot be
borrowed. Physical free space is checked independently. The returned
`minimum_headroom_bytes` is usable only when `allowed=true`; signed component
headrooms explain each HOLD. Headroom is measured after the proposed incoming
allocation, so choose a new wave from an admission calculation with incoming=0.

`admit_report(snapshot, incoming_bytes)` permits at most 16 KiB of local reporting
against actual hard caps. It never authorizes acquisition. The root supervisor
owns its preallocated emergency reporting reserve and finite termination policy.
The helper does not write a fallback report itself.

## Existing work receives priority

The observed approximately 446 KiB forecast index plans explain expected growth,
but their observed size is not a guarantee for all remaining output. Until the
future campaign closes, the admission calculation reserves **1 MiB per remaining
registered origin, including held origins**, with a minimum 1 MiB even if progress
claims none remain. This is an explicit conservative ancillary reservation,
separate from the empirical plan-only estimate. Future native candidate growth
has not been completely costed while the writer is active, so new HTTP is held
until that writer's closure is independently established.

Zero growth requires both original monitor and child to have stopped under exact
command identity, bound closed receipts and the exact stopped ledger to match,
and the original accounting locks to be free. A progress flag alone cannot
release the reservation. Stopped fatal or partial campaigns can release unused
storage without gaining numerical or scientific acceptance. A PID reused for a
different command cannot be mistaken for the old writer; an uncertain process
read keeps the reservation.

Stable closed-ledger proofs are cached only while source/receipt/ledger
identities and stat stamps remain unchanged. Each observation rechecks original
owners and accounting locks. `force_deep=True` forces full bound JSON and stopped
ledger verification immediately before new acquisition. The stopped ledger is
hashed in bounded chunks; it is not passed to the small-file identity reader.

The terminal auditor's full 16 MiB reservation remains until its atomic
completion, stopped original auditor and stable measured output meet the
previously qualified closure rule. A scientific HOLD may release unused output
capacity; current files remain counted.

The independently running GloFAS queue has priority. Its outstanding reservation
is max(0, 128 KiB minus actual packet retention), and every new root packet stays
held until source-bound queue/native execution is verified stopped and closed.
Checks include the bound queue launch/authority/code, exact queue process,
terminal queue or native evidence and the shared packet lock. A failed owned
child can close execution and release unused retention while its scientific
result remains HOLD. Missing, inconsistent or still-active evidence preserves
priority. The helper does not compete for the lock or alter the existing queue.

Actual resource usage is measured **after** closure checks. This prevents newly
written terminal/native artifacts from disappearing from both measured usage
and released reservations during a transition.

## Limits of supervision and verification

Older frozen collectors, the original terminal auditor and the existing GloFAS
queue do not enforce the expanded profile containing the new overnight runtime.
Some original consumers also omit later common-input roots. Their authorities
remain unchanged. This helper therefore controls admission of new work and
reports risk; it cannot guarantee that an old producer enforces a newly expanded
profile. Existing actors are observed, never stopped or restarted by the helper.
An actual or projected breach produces HOLD, not permission to raise a ceiling.

The targeted tests cover independent hard limits, incoming finalization costs,
nontransferable summary headroom, held origins, misleading completion flags,
exact process identity and bounded RSS, ledger/receipt/lock closure, cache
invalidation and forced verification, GloFAS priority and failed closed captures,
profile deduplication and symlink rejection. They use isolated local fixtures and
make no network requests. The live read-only snapshot was about 4.4 KiB compact,
well within the root's 16 KiB report buffer before its additional task fields.

```sh
python3 -B -m pytest -q tests/python/test_audit_overnight_source_resources.py
```
