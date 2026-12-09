# Weather storage preflight, 9 December 2026

## Decision and scope

The current filesystem supports continued work within the existing GEFS limits.
Concurrent full-history acquisition remains **HOLD** under the existing
conservative reservation. Historical retained-data, temporary-space and shared
store caps have not been selected. No source is adopted, data are deleted or
moved, new storage allocated, model fitted, or release promoted by this audit.

The new read-only script
`scripts/audit_weather_storage_20261209.py` calls the existing
`weather_input_release_handoff.joint_storage` function directly. It adds actual
filesystem and retained-inode observations, plus independently summed bytes in
the completed GEFS index plans. It does not replace the handoff framework or
change any existing allowance.

## Immutable observation

The observation covers **10:32:38–10:32:43 a.m. Pacific, 9 December 2026**
(18:32:38–18:32:43 UTC). Its runtime path is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  gefs_parent_recovery_20261209_r01/storage/observation.r01.json
```

The report is 26,629 bytes with SHA-256
`7a8d7c1790e36aa1227ca845b41778d0488c10a5563f8263429049bc4e58d31a`.
It was created exclusively with mode 444. The script refuses overwriting a file
or following an output symlink. A later observation must use a new name.

| Measurement | Bytes | Interpretation |
|---|---:|---|
| Available filesystem space, smaller of start/end readings | 88,023,085,056 | 81.978 GiB; available to the current user |
| Regular-file logical sizes across 20 named campaign directories | 2,715,780,856 | Existing evidence and outputs, not future acquisition cost |
| Allocated inode bytes across those directories | 3,172,806,656 | Includes directory allocation; hardlinks counted once |
| Existing GEFS remaining-origin campaign, logical | 470,099,302 | Mainly cached indices and request evidence at this stage |
| Same campaign, allocated | 842,645,504 | 114,672 regular files; small-file allocation matters |
| Native bodies selected by the 16 completed index plans | 10,528,569,745 | Exact sum for those plans only; 9.8055 GiB |
| Precipitation share of that selected sum | 5,320,022,674 | APCP messages |
| Soil-water share of that selected sum | 5,208,547,071 | SOILW messages |

The 16 origins range from 648,751,975 to 666,528,012 selected native bytes each.
Their task sequences match the existing 3,472-task producer definition. Each
task has one precipitation and one soil-water range, with consistent task and
origin sums. This byte audit does **not** independently qualify the parent/index
consistency, native values, source availability or complete forecast paths. The
cost of origins lacking a complete index plan is explicitly unknown; no scaling
from these 16 origins is used as an allocation.

The captured controller was stopped in its index phase. The report binds its
dated status file rather than making an enduring live-health claim. Individual
JSON source reads reject a file changing during that read. Directory traversal
has a recorded interval and is not an atomic filesystem snapshot. Other jobs
may change free space while the audit runs; the worksheet uses the smaller of
the before/after available-space readings.

Allocated bytes are `st_blocks * 512`, distinct from logical file sizes.
Symlink targets are never followed, duplicate hardlinks are counted once across
the named roots, and nested filesystems are refused. Filesystem-wide metadata,
compression and shared physical extents are not reconstructed from inode
statistics. Actual `statvfs` availability controls the capacity comparison.
The roughly 372.5 MB allocated-versus-logical difference in the remaining-origin
campaign demonstrates why source-message bytes alone are not a retention cap.
Its ratio is not extrapolated to a different future file representation.

## Existing conservative reservation

The inherited settings remain:

- GEFS source-response body budget: **40,000,000,000 bytes**.
- GEFS retained-volume ceiling: **40 GiB = 42,949,672,960 bytes**.
- Required free-space reserve: **30 GiB = 32,212,254,720 bytes**.

The body budget and retention ceiling have different units and purposes.
The established worksheet reserves the full 40 GiB plus the 30 GiB reserve from
current free space. It deliberately may double-count some already allocated
forecast data; the observed campaign subtotal is not subtracted automatically.

After the observation, the separately authorized exact-parent diagnostic read
**10,076,160 bytes** at 10:43 a.m. Pacific. Its acquisition receipt reports one
GET, that same observed/charged body count and zero uncertain bytes. Together
with the two body-free HEADs, the inherited campaign totals are **57,328 wire
attempts and 309,549,904 charged body bytes**, before any resumed inventory
requests. This expenditure belongs within the original 40-billion-byte source
budget and 1,041,600-attempt ceiling; it is not an additional allowance.
The subsequent native audit quarantined the truncated object. A resumed
index-only stage must bind those external receipts, include their charge once
after each ledger restore, preserve the old ledger prefix and reserve the
separately bounded diagnostic footprint within total retention. The dated
storage observation above is preserved without rewriting its earlier readings.

At 10:47:48 a.m. Pacific, two subsequent body-free mirror HEADs increased the
combined pre-resumption total to **57,330 attempts**, with charged body bytes
unchanged at **309,549,904**. Their closed receipt and ledger belong in the
same inherited accounting. They established matching advertised sizes and
ETags, not usable replacement fields; no mirror GET was performed.

This leaves **12,861,157,376 bytes (11.978 GiB)** before new historical retention,
temporary preparation and shared assets. The previous finite history pilot
estimates **18,902,183,040–27,530,345,088 additional response-body bytes**. That
estimate excludes retries and retained metadata and is neither a retention cap
nor an acquisition authorization.

Even treating history bodies alone as extra permanently retained storage would
require an additional **6,041,025,664–14,669,187,712 bytes** under this conservative
reservation. Actual required additional capacity may be larger after retained
metadata, temporary space and final shared assets are included. These deficits
are conditional arithmetic, not a prescription to acquire that amount of disk.

## Feasible next steps and decision criteria

1. Continue bounded index preparation in an explicitly incomplete inventory,
   keeping the truncated object quarantined. Qualified index evidence can
   establish exact selected sums for unaffected complete origins; the affected
   origin's missing-field cost stays unresolved.
   It still cannot establish decoding success or publication availability.
2. When native preparation is independently eligible, measure retained receipts,
   cached native-message allocation, intermediate files and final shared tables
   separately. Set a conservative peak allowance only from that
   representation and complete index sums, including interruption/retry records.
3. Before historical acquisition, declare three separate enforceable caps:
   historical retained native/evidence data, peak temporary preparation, and
   final shared tables/metadata. Evaluate them through the existing joint
   worksheet, using a new dated free-space observation.
4. If the conservative joint reservation still fails, use additional durable
   capacity, or review a specific evidence-preserving retention representation.
   A prospective smaller GEFS retention reservation would need complete cost
   evidence and an explicit policy change; the current 40 GiB cap is unchanged.
   Partial plans alone cannot justify lowering it.
5. Scheduling historical work after GEFS only helps if measured completed GEFS
   retention permits a justified smaller outstanding reservation, or temporary
   staging can be retired under an approved policy. Serial scheduling cannot
   reduce the final sum of permanently retained data by itself.
6. Store accepted source/version segments once, then keep small origin-specific
   views. Avoid duplicating full histories for 51 origins or nine model variants.
   Feature recipes and model controls remain separate from the physical assets.

Neither `/tmp`, an unmounted backup path nor an unapproved second filesystem is
counted as durable capacity. Any eventual separate filesystem needs its own
reserve and peak-space check. No disposal or new retention policy is authorized
by the report.

## Reproduction and checks

Run the script with explicit paths to the frozen GEFS campaign configuration,
the history pilot's `cost_extrapolation.json`, the campaign directory, the dated
controller status, the named retention roots, and a new output filename. The
report binds those individual inputs and all completed plan files by SHA-256.
Its source identity and a frozen module manifest are retained beside the report.
The listed roots and complete invocation arguments can be reconstructed from
the report fields; the observation changes with time and is not expected to
reproduce the identical free-space value on another date.

Focused tests verify complete-task requirements, both field sums, corrupted and
incomplete plan refusals, hardlink and symlink behavior, sparse versus allocated
space, invalid/overlapping roots, immutable output creation and direct reuse of
the existing storage worksheet without network or prospective caps. The new
tests and existing handoff suite pass together: **45 Python cases**. This is
storage and metadata verification, not model or scientific-source validation.
