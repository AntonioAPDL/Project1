# GEFS native preparation: audited plan and execution

December 12, 2026, Pacific. Baseline main
`a04881c91da32443322f25cdaa16cb4561bb7848`.
This implements the next stage in the
[metadata closeout](gefs_metadata_closeout_health_20261212.md), preserving its
completed requests, original sources and failed attempts. The scope is the
**120 recent-history weather days September 26, 2020–January 23, 2021** for the
first origin. It is input preparation, with no model estimation or article edits.

## Diagnosis and changes to the previous plan

The metadata packet is complete: 960 parents, 1,920 fields and 1,896 settled
metadata requests. Repeating metadata discovery would add no information.
The exact native partition now passes offline qualification:

| Item | Fields | Bytes | Decision |
|---|---:|---:|---|
| Verified retained control messages | 32 | 3,080,842 | Reuse original bytes by reference |
| Missing native fields | 1,888 | 176,323,460 | One prospective exact-range request each |
| Complete native packet | 1,920 | 179,404,302 | Decode individually, retain compact daily outputs |
| Fixed four-day pilot | 64 | 6,149,703 | 24 reused, 40 new requests |

Every cache credit has a fresh physical hash/native decode and an exact
generation/range association. Sixteen older table records lacked parent size;
the original settled HTTP206 Content-Range evidence establishes that size,
without another request. Native-ledger ancestry establishes one old attempt
for each cached field and **zero old attempts for every missing field**.
The manifest preserves those original costs and references.

Three adjustments are justified. First, the former future-forecast transport
assumes a different issue/lead schedule; a separate exact-manifest adapter is
required for this rolling-history packet. Second, choose fixed September 26–27
and January 1–2 calendar probes, rather than claiming observed wet/dry cases
before obtaining their values. This packet contains no GEFS version transition;
version-boundary qualification remains part of the later expansion. Third,
native file counts and pending writes need a new resource policy; the former
metadata-only authority and allocation cannot authorize native collection.

## Ordered implementation and acceptance

1. **Offline native manifest.** Reproduce all selected ranges from retained
   metadata and reconcile the complete domain. Verify cached payloads against
   the original HTTP generations, selected offsets, settled hashes, native
   roles, variable/layer, issue/lead, grid and fixed point. Replay the bound
   native ledger ancestry. Freeze a complete, disjoint reuse/missing manifest.
   Implemented in `prepare_gefs_native_manifest.py`; actual replay passes.

2. **Finite extraction and four-day pilot.** Freeze the implementation and
   decoder, environment, exact field IDs, new authority, resource profile and
   expiry. Acquire only the 40 missing pilot fields, sequentially, without
   redirects, automatic retries, HEAD or index requests. Send If-Match and the
   exact selected Range. Require HTTP206, unambiguous Content-Length and
   Content-Range including full parent size, unchanged ETag/modification time,
   and unencoded bodies. Persist intent before each request and conservatively
   retain charges for any unsettled request. Any failure closes that namespace
   as HOLD; a new decision is needed before further requests.

   The worker retains all three original shared weather locks. A monotonic
   alarm and independent process-identity-bound watcher enforce finite
   lifetimes; the watcher requires physical process closure. Worker limits are
   2 GiB address space, 1,800/1,860 CPU seconds, 32 MiB per file and 128 file
   descriptors. The pilot wall limit is 30 minutes, including preparation
   inside the worker; the prospective continuation limit is two hours. The
   single-thread environment is explicit. Previous wrapper inheritance
   failures are preserved and do not recur through a restrictive outer wrapper.

   Validate each literal single-field GRIB message with the existing strict
   ecCodes decoder. The spatial definition remains **37 N, 122 W**, native
   0.5-degree cell index 76,796. Require top 0–0.1 m volumetric soil water and
   disjoint complete six-hour surface precipitation accumulations; reject
   shifted intervals, missing fixed-point values, unsupported roles or grids.
   Soil uses the mean of the four six-hour right endpoints; precipitation uses
   their sum. Combine the nominal 30-member provider mean and control in the
   physical units, then compute `log1p`. Preserve per-role values and encoding
   bounds. This does not recreate individual ensemble paths or prove actual
   participation of all 30 members.

   Acceptance independently reopens every raw payload, decodes it again,
   reconciles every request/header/completion and reproduces daily arithmetic
   with a separate rational weighted-sum calculation. Require exactly 64
   fields, four complete days, 40 settled new requests, zero uncertainty,
   no signals and physical worker/watcher closure before continuation.

3. **Fresh admission and exact remaining packet.** Only an independently
   accepted pilot permits a new remaining-stage authority. Its domain must be
   exactly the complement of all 64 pilot IDs, including eight additional
   cached fields. Carry pilot spending into the whole-packet 256 MiB body /
   16 MiB conservative-header limits for new native acquisition. Retain
   inherited metadata and original cache spending separately. Recheck source identities, actual free
   space and finite retention; use measured pilot timing for an ETA. Require
   1,856 fields, 116 complete days and 1,848 new settled requests. Finally
   reconcile both stages into exactly 1,920 fields, 120 days and 1,888 new
   native requests, with no overlap or missing fields.

4. **Scientific qualification and expansion.** Technical extraction does not
   settle historical numerical editions/publication or compatibility with
   the historical weather source. A targeted provider-mail check after 10:00
   PST found no new relevant reply. Continue the existing source-evidence
   requirements; send no new inquiry without the owner's instruction.
   Older NLDAS uses the accepted provider-supported equivalence criterion;
   its cohort/publication and conditional 331-month/993-request preparation
   remain distinct. Preserve UTC gauge quality/availability masks, resolve
   version-specific NWM reach correspondence and GloFAS routing/edition evidence.
   When those pass, complete one physical origin using the agreed 1993 history,
   common UTC calendar, T23:59 information cutoff and T+1–28 targets (NWM eight
   days). Exercise all nine no-fit
   readers, then qualify seasonal/version boundaries and expand through shared
   immutable history across all 51 origins. Preserve the 21/3/23/4 origin roles.
   Main calibration and full replacement fitting require the later fitting
   decision; none is authorized or launched here.

## Resource accounting and compact retention

Preserve the 30 GiB free reserve, full uncredited 40 GiB campaign reservation,
4 GiB aggregate candidate cap, all older logical caps, and 320 MiB scratch
reservation. The new root has 320 MiB logical / 336 MiB allocated limits,
4,096 files, 32 directories, 32 MiB controls and 2 MiB pending writes. Native
growth is inside the candidate union and is not reserved twice. Explicit
18 MiB allocation padding covers finite file/directory growth. Fresh admission
has a small margin; unrelated storage growth can legitimately stop the worker.
Do not delete source evidence or lower reserves to force continuation.

Perform full old-tree/cap/fingerprint checks at startup, every 16 fields and
closeout. Hot checks between those boundaries require actual kernel-observed
ownership of all three original locks, fresh native-tree inventory and free
space. They explicitly do not claim a new full old-tree scan. Actual controls
are measured; only the two exact raw GRIB directories containing files named
by fixed field IDs obtain native-data credit. Payload hashes are separately
bound and checked. No prototype inventory optimization or legacy 31-member
cost model is silently adopted.

Retain selected raw GRIB messages, bound cache references, small per-field
scalars/provenance, request ledgers and daily physical/`log1p` summaries. No
decoded full grids, repeated history per origin, new fits or fit objects are
created. Runtime data stay outside Git; tracked documentation binds their
identities and executable source. Original manifests, source copies, HOLDs,
ledgers, reference fits and the user's existing local edits are preserved.

## Reproduction

The exact runtime root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_native_qualification_20261212_r01`.
The manifest SHA256 is
`6cd060852592e6ec117c2b3fcf8ac4a3dfeff7975c968b69ffde82e32672d7a3`.
Use its source/evidence references to reproduce the offline partition; never
rerun acquisition in populated or spent namespaces. The frozen entry supports
`--prepare`, `--launch` and closed-evidence `--audit`. Preparation is read-only
with respect to old evidence and performs no HTTP. Audit works after authority
expiry without refreshing live permission. The execution report records actual
outcomes, source identities, counters, timing and remaining work.

The [execution record](gefs_native_execution_20261212.md) also documents the
finite offline closeout monitor. The
[expanded scope assessment](gefs_expansion_scope_review_20261212.md) refines
the follow-on work: inherit the separate 51-origin numerical composition proof,
then partition the 5,208-parent historical packet domain offline. Actual new
requests and bytes must be derived from qualified reuse and ancestry, rather
than assuming those parents all require downloads. The current controller and
320 MiB namespace do not authorize that larger campaign.

Focused verification before the pilot: **176 tests passed**, covering cache
generation/ancestry, native metadata and actual retained GRIB decoding, exact
daily operators, negative transport/framing cases, conservative failure charges,
resource boundaries and actual kernel lock ownership. Actual acquisition and
independent replay remain necessary acceptance evidence beyond those tests.
