# GEFS metadata closeout, health review and next-stage plan

December 12, 2026, Pacific. Baseline main
`94fa0b189d435efb416865c5e7f40de8eaa6072d` (PR 69).
This read-only review closes the phase in the
[execution record](gefs_partial_continuation_execution_20261212.md).
The [machine-readable report](gefs_metadata_closeout_health_20261212.json)
binds actual receipts, ledgers, audit source and independently reproduced proofs.
No new source download, model fit, scientific release or article change occurred.

## Actual health and completion

| Scope | Complete | Remaining | Result / completion, PST |
|---|---:|---:|---|
| New batch 1 | 128 objects / 255 requests | 0 | PASS; 04:00:58 |
| New batch 2 | 128 objects / 256 requests | 0 | PASS; 05:41:24 |
| New batch 3 | 122 objects / 244 requests | 0 | PASS; 07:15:19 |
| New collection queue | 3/3 batches | **0 runs** | All exit 0 and independently accepted |
| Complete metadata packet | **960/960 objects; 1,896/1,896 requests** | **0** | Exact original task/domain union |
| Independent range reconstruction | **1,920/1,920** | 0 | 960 precipitation and 960 soil ranges |
| Parent and watcher | Both closed | 0 processes | Watcher closed 07:15:23; no signals |
| Scientific input bundles | 0/51 accepted | 51 acceptance decisions | Subsequent physical/source preparation |

The collector ran from 02:20:35 to 07:15:19, approximately **4 h 55 min**.
The prior conditional 07:00–08:40 estimate was met. Batch wall times were
100.04, 100.13 and 93.61 minutes, within their 125-minute limits. The parent,
watcher and all three child PIDs are absent. The watcher recorded 3,308
observations and no signals. Its last OBSERVING heartbeat is a historical
sample; the final CLOSED_OBSERVATION receipt establishes normal closure.

Fresh independent replay reproduced all three saved batch audits and the full
ten-ledger history. Every request returned HTTP 200 and settled. No query was
duplicated; pending requests and uncertain body/header charges are zero. New
charges were 2,080,334 body bytes and 301,518 header bytes; cumulative scoped
charges are **5,195,761 body bytes and 757,404 header bytes**, within the retained
128 MiB and 32 MiB limits. Original HOLDs, the failed r01 setup, source copies
and grants remain preserved. The parent CPU amendment required no restart.

All parent records and retained index payloads match their identities and task
definitions. The independent parser reproduces every selected range, including
the older 582 objects. There are 480 control and 480 provider-mean objects.
This packet covers **120 recent-history target days, September 26, 2020–
January 23, 2021**, for the first origin. It is not all historical inputs or all
51 complete origin bundles.

## Output analysis and native-data quantity

The selected raw GRIB ranges total **179,404,302 bytes (171.09 MiB)**:
92,325,567 control bytes and 87,078,735 provider-mean bytes. Metadata declares
3,080,842 cached bytes across 16 control objects. Those declarations require
fresh physical cache verification before granting reuse. Budget the full
179,404,302 bytes until that passes. If every credit passes, conditional missing
support is **176,323,460 bytes (168.16 MiB)**.

This successful result establishes known objects, exact extractable fields,
deterministic coverage and reconciled spending. Numerical values, daily
aggregation, spatial support and historical publication require separate
checks. Small raw-byte volume does not guarantee a short run: the qualified
resource/source checks carry substantial per-request overhead. Measure the
native path before assigning its execution ETA.

## Ordered plan

1. **Qualify retained native support and freeze the missing manifest.** Reuse
   complete metadata without repeating discovery. Match each cached field to
   its object generation, range, hash, variable, layer, valid interval and
   fixed spatial operator. Independently validate all declared credits; changed
   or unsupported generations receive no automatic credit. Partition all 1,920
   fields into verified reuse and exact missing fields, with no overlap or
   omission. Produce a compact request/byte/retention/scratch quote. The older
   31-member extraction cost model does not apply to this mean/control packet.

2. **Qualify a bounded native-to-daily pilot, then admit the remaining packet.**
   Use a new finite authority and namespace: the used metadata grant permits
   no native retrieval. Select a small fixed wet/dry sample covering both roles
   and relevant grid/version boundaries. Bind generation-aware range requests,
   response/content-range checks, inherited spending, fresh storage, allocation
   overhead, decoder sources, limits and supervision. Budget the supervisor's
   full lifetime using measured cost. Decode one field at a time; verify GRIB
   identity, units, soil layer, grid, coordinates, missing values, valid times
   and accumulation intervals. Independently reproduce the prescribed UTC daily
   operators, including midnight and precipitation-reset boundaries. Retain raw
   selected fields and compact scalar/daily summaries; avoid full decoded-grid
   retention or duplicating native history for each origin. A successful pilot,
   fresh admission and measured timing precede the remaining finite launch.

3. **Resolve scientific source gates in parallel.** The targeted NASA/NCAR/NOAA
   search after 00:34 PST found no new relevant messages at this review. No new
   message was sent. Replies and local evidence must cover actual numerical
   editions, publication and physical support, not simply matching product IDs.
   The following existing work should be reused:

   - Older NLDAS uses the approved provider-supported equivalence criterion;
     original-file recovery is no longer required. Numerical cohort and
     historical publication remain open. Preserve the four qualified boundary
     fields, existing worker checks, seven spent requests and conditional
     **331-month / 993-request** residual preparation.
   - UTC gauge verification retains its approved policy and missing masks:
     **719/729 primary dates and 1,410/1,428 day-1–28 pairs**. Complete historical
     training coverage and publication evidence separately from outcome quality.
   - NWM requires version-specific study-gauge/reach correspondence. Limited
     consumed samples and the available scoped crosswalk differ in reach
     association; a current crosswalk does not establish v2.0 correspondence.
     Resolve native geometry/crosswalk/provider evidence before adoption.
   - GloFAS requires river-routing/spatial representativeness and actual
     numerical-edition/publication evidence. A neighboring cell with closer
     drainage area alone does not establish the correct river association.

4. **Complete one physical origin, then expand.** Complete January 23, 2021
   first using the agreed 1993 history, common UTC calendar, T23:59 information
   cutoff, T+1–28 targets and shorter NWM horizon. Keep missing, quality and
   availability masks distinct. Require independent native-to-daily replay and
   all nine no-fit model readers to consume identical physical inputs. Then
   qualify prespecified seasonal/version boundaries and all 51 origins using
   shared immutable history chunks and compact origin manifests: **459 reader
   mappings, not 459 fits**. The complete weather union is larger than this
   packet: 6,568 historical + 11,424 future − 400 overlaps = 17,592 unique
   mean/control parents. That is not a count of new downloads; verify and
   deduplicate retained support first. Preserve the 21 calibration / 3 separation
   / 23 assessment / 4 illustration roles. Main calibration and full replacement
   fitting remain later stages, with the owner's later fitting approval.

## Decision, ETA and reproduction

**Proceed with native reuse qualification and an exact finite pilot package;
waiting alone will not finish the inputs.** The existing metadata queue finished
at **07:15 AM PST, December 12**, with zero runs remaining. Assign a native-stage
ETA after the measured pilot and fresh admission. All-bundle completion remains
conditional on native preparation and the unresolved source evidence; provider
response dates are unknown. Article files, reference fits and the user's six
existing local files are preserved.

For later read-only reproduction, call the frozen original `audit_records` for
each batch's recorded rows/receipt/ledger, `independent_ranges` for all 960
retained index texts, and `replay_ledger` on the seven inherited plus three new
ledgers in recorded spent/residual order. Validate historical request times
against their original review boundary. An expired live-admission context is
not a substitute for closed-evidence replay. Do not rerun acquisition or
qualification in a populated namespace. The report's original task plan and
source references provide exact inputs for independent reconstruction.
