# Expanded GEFS metadata: finite recovery plan

Date: December 12, 2026. This implements the interruption-recovery sequence
identified by the [evening health check](gefs_expanded_health_20261212_evening.md).
Observed preparation, qualification, launch and completion results belong in the
[execution record](gefs_expanded_recovery_execution_20261212.md). This plan does
not assert that a launch or successful closeout has occurred.

## Fixed scope and preserved evidence

The predecessor is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_preparation_20261212_r01`.
Its remaining phase stopped with a storage-reserve HOLD. The original final and
watcher receipts, source copies, accepted chunks, partial prefix and ledgers
remain unchanged. The successful pilot and 13 accepted monthly chunks retain
their original status; the interrupted overall phase retains its HOLD.

The successor uses a separate sibling namespace:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01`.
It recovers only previously unspent public GEFS parent HEAD and index GET
requests. It has no native GRIB download, calibration or fitting authority.

| Domain | Fixed count |
|---|---:|
| Complete inherited parent/index records | 2,863 |
| Inherited verified field ranges | 5,726 |
| Additional parents requiring an index | 2,345 |
| New parent HEAD requests | 2,344 |
| New index GET requests | 2,345 |
| Exact new requests | **4,689** |
| Recovery monthly groups, February–December 2022 | 11 |
| Final expanded parent / field-range domain | **5,208 / 10,416** |

The first successor request is the unspent index GET for the successful orphan
HEAD, request 175 in the closed February ledger. Reuse its recorded URL,
generation, source identity and settlement. Do not repeat that HEAD. All other
rows retain the original residual order and require one HEAD followed by one
index GET. Each new query must have zero ancestral attempts.

The inherited 5,727 requests already consumed 15,773,382 body bytes and
2,293,066 header bytes. Their debit remains in the cumulative 64 MiB body and
16 MiB header limits. The complete ancestry remains 222,659 attempts and
220,556 distinct keys before recovery; genuine older failures and retries are
retained. A new directory does not create another allowance for a spent query.

## Why the prospective resource rule changes

The dated refusal was a 105,099-byte reserve shortfall, while approximately
71.399 GiB remained free. The previous rule reserved the entire unused portion
of a 4 GiB logical ceiling. It also retained the 30 GiB untouched floor, full
uncredited 40 GiB campaign reservation, scratch and allocation padding.
Thousands of small retained files consumed the narrow initial margin through
filesystem allocation overhead. Freeing only that shortfall is insufficient
for a reliable continuation.

The successor first proves every inherited writer closed and freezes the old
trees, including the partial February evidence. All original hard caps and the
**4 GiB aggregate logical ceiling remain binding**. The new physical reserve is
the **30 GiB floor + full uncredited 40 GiB campaign + 320 MiB scratch + the
unused portion of this successor's finite 192 MiB physical allowance**.
An unused hard ceiling does not itself authorize further writes to closed,
spent namespaces. Any later acquisition requires its own fresh admission.

The new root is limited to 160 MiB logical and 192 MiB allocated bytes, including
112 MiB metadata and 48 MiB controls, at most 6,000 files and 128 directories.
Its whole finite logical allowance must fit under the preserved aggregate
ceiling before admission. Existing files remain measured; no evidence is
deleted, credited as absent, copied merely for accounting, or charged twice.

Future physical growth already includes file and directory allocation padding
and bounded pending writes. Before each publication the measured allocation
plus rounded pending exposure must fit within 192 MiB. That same exposure is
not added again to the free-space reserve. The resource module permits bounded
offline preparation writes up to 16 MiB; this does not enlarge HTTP limits.

The read-only resource preflight passed with roughly 0.899 GiB of reserve
headroom, while preserving the original HOLD and all old caps. This is a dated
observation. Recompute admission before preparation, qualification and launch;
shared filesystem use may change the margin.

## Preparation and qualification gates

1. `prepare_gefs_expanded_recovery.py` independently replays the full ancestry,
   accepted chunks, partial records and orphan HEAD. It rehashes the 2,863
   inherited parent records and indexes, derives the exact disjoint complement,
   and writes an immutable handoff through references. Reject changed source,
   generation, record hash, query method/order or incomplete settlement.
2. Admit the source bundle and handoff before writing them. The source bundle
   is bounded by 512 KiB. The handoff has a 15 MiB manifest limit and 1 MiB
   completion limit, jointly admitted as a 16 MiB preparation publication.
   Preserve all source copies and predecessor witnesses.
3. Freeze the controller, resource module, planner and qualified transport and
   audit helpers in the successor's `sources/` directory. Bind exact hashes in
   the authority. The resource profile binds the original scope separately
   from the new handoff; semantic query validation belongs to the controller
   and independent audit.
4. Run the actual no-network qualification in a separate finite process before
   launch. Deny socket connections, name resolution and subprocess creation.
   Acquire the actual three original exclusive owner locks, recheck resources
   and the orphan generation, and verify retained records under real limits.
   Require a PASS receipt and physical qualification-process closure.

These commands describe the implemented interfaces. Preparation and launch are
single-use; do not repeat them against an existing spent authority or output.
Use the interpreter and frozen paths recorded by the execution record.

```bash
/home/jaguir26/python39/bin/python3 -B scripts/prepare_gefs_expanded_recovery.py --check
/home/jaguir26/python39/bin/python3 -B scripts/run_gefs_expanded_recovery.py --prepare --root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01
/home/jaguir26/python39/bin/python3 -B /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01/sources/run_gefs_expanded_recovery.py --authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01/recovery.authority.json --qualify
/home/jaguir26/python39/bin/python3 -B /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01/sources/run_gefs_expanded_recovery.py --authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_recovery_20261212_r01/recovery.authority.json --launch
```

The first two relative script paths assume the repository working directory.
The read-only `--check` does not create a namespace or write files. Its result
does not replace the frozen authority's separate actual qualification.

## Collection, supervision and immutable closeout

Use one worker, one independent watcher and one attempt per exact request.
Retain the three original owner locks throughout collection. Check live watcher
PID/start-time/argument identity and frozen source hashes before each request.
Full boundary checks revalidate old immutable trees and all inherited caps.
Hot checks require actual kernel locks and freshly measure the new root and
free space; they do not rescan the old large trees for every header line.

The qualified transport retains 128 KiB per index, 16 KiB response headers and
a 30-second request timeout. A fresh resource guard admits at most 640 KiB of
request exposure, covering its bounded durable ledger writes through settlement.
Perform fresh guards before index, parent, receipt and checkpoint publication.
Failed or interrupted reads retain their uncertainty charges; never retry them
automatically or erase their ledgers.

The worker has an **8-hour overall wall limit**, **1-hour monthly limits**,
2 GiB address space, CPU soft/hard limits of 14,400/14,520 seconds, a 32 MiB
file-size limit and 128 descriptors. The watcher has 2 GiB address space,
CPU limits of 600/660 seconds, a 4 MiB file-size limit and 128 descriptors.
It has a finite 600-second closeout allowance beyond the collection deadline.
Record actual limits and resource usage; a limit is not an observed duration.

Store each group under `metadata/chunk=YYYY-MM/`, with exact `parents/`,
`indexes/`, `requests.jsonl`, `receipt.json` and `accepted.json` outputs.
Independently reconstruct parent generations, literal variable/layer/issue/
lead/role selectors, byte ranges, query order, costs and body hashes before
freezing each accepted chunk. Reject duplicate sources and any reused orphan
HEAD whose generation or original settlement differs.

Each accepted group produces a new immutable resource-profile checkpoint.
Never reopen a closed chunk or modify a predecessor's partial directory.
The independent watcher must observe physical worker closure and zero forced
signals before offline final replay. A final file alone is insufficient.

After success, combine inherited and new evidence into all 5,208 parent records
and 10,416 field ranges. Preserve the 5,727-request debit alongside the 4,689 new
queries. The independent closeout automatically writes the complete exact
native-byte quote. **A quote supplies no native GRIB download authority.**
An interrupted successor remains evidence requiring another explicit disjoint
recovery assessment; it is not a resumable or automatic retry queue.

## Remaining scientific work

The next numerical stage needs separate native admission, a small extraction
pilot, missing-field qualification and independently checked daily physical
aggregation before `log(1+x)`. Retain raw selected fields and compact daily
values with their common spatial, temporal, layer and unit definitions.

Historical source-version/publication evidence, NWM correspondence, GloFAS
representativeness and the other input-specific gates remain separate. Check
all common model readers before promoting a shared release. There are still
**0/51 scientifically accepted common bundles** at this plan's starting point.
The article and reference fits remain unchanged. Calibration and full model
replacement fits require their later decisions and explicit approval.

No launch, completion time or complete-bundle ETA is inferred from this plan.
Use the linked execution record for dated observations and measured progress.
