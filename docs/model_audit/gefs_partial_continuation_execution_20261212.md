# Partial GEFS metadata continuation: actual execution

**Closed update:** all three batches finished at 07:15 PST on December 12.
The [fresh health review and next-stage plan](gefs_metadata_closeout_health_20261212.md)
reconciles the complete 960-object packet. This document and its JSON retain
the launch-era evidence; its earlier running status and ETA are historical.

December 12, 2026, Pacific. Implements stages 1–3 of the
[input preparation sequence](input_preparation_continuation_plan_20261212.md)
under the [audited finite plan](gefs_partial_continuation_plan_20261212.md).
Baseline main: `888e776dc1ea35789a2de41d44d089458dff5bd7`.

## Established evidence and remaining scope

| Item | Actual result |
|---|---|
| Derivative handoff | 521 previously accepted plus 61 independently qualified partial parents = 582 technically complete |
| Exact remainder | 378 parents; 377 HEADs plus 378 index GETs = 755 requests |
| Batch partition | 128 / 128 / 122 parents; 255 / 256 / 244 requests |
| Metadata spending | 1,141 prior requests, 3,115,427 body bytes, 455,886 header bytes; zero uncertainty |
| Fixed scope | 1,141 + 755 = 1,896 metadata requests; no retry allowance |
| Cold lifetime projection | 214,217 full historical attempts over 212,115 distinct keys; all 755 prospective keys proved to have zero prior attempts |
| Software checks | 159 distinct passed: combined eight-file suite 150 in 29.19 seconds, separate revision-closure suite 9 in 0.17 seconds |
| Actual offline qualification | Two real-parser cases, three fictional requests; independent audit passed; zero network requests |
| Production | Started 02:20 Pacific; three finite sequential batches under independent observation |

The [handoff](gefs_partial_handoff_20261212.json) preserves every old HOLD and
ledger. Its trailing HEAD is a journal-derived input with explicit provenance,
retaining the distinction from an old parent file. Its index is the first new request. The
[cold projection](gefs_partial_projection_20261212.json) independently reproduces
the older 213,330-attempt prefix and then accounts for all seven metadata
ledgers. Full historical attempts and the narrower metadata allowance are
different scopes. The projection took 45.76 seconds and about 102 MiB peak RSS.

## Resource decision and qualification

The new resource policy proves that the ancillary roots are nested within the
candidate union before reserving their future bytes once. It preserves every
old logical cap, the cumulative 24 MiB metadata cap, 30 GiB untouched floor,
full uncredited 40 GiB campaign obligation, 320 MiB scratch reservation, and
explicit file/directory allocation padding. No deletion or further Git
compaction was used. The old additive physical predicate remains recorded as
HOLD; it was not silently changed or represented as a pass.

The first setup passed admission but its outer launcher's hard limits prevented
the isolated child from installing its required limits. The
[closed setup audit](gefs_partial_setup_hold_20261212.json) preserves all 33 r01
files, its observed exit 1 and zero new collection requests. The failed setup
received no production grant. The r02 union counts all its retained bytes.

The original [r01 specification](gefs_partial_launch_spec_20261212.json) and the
separate [r02 specification](gefs_partial_launch_spec_r02_20261212.json) remain
distinct. The r02 control root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_partial_continuation_20261212_r02`.
It contains 11 frozen source/data copies and 21 inode-bound preallocated control
slots within a 4 MiB cap. The three output names remain under the existing
metadata root, so its cumulative quota includes every new metadata byte.

Fresh r02 admission passed in 39.66 seconds. Actual qualification then held the
four original locks and checked source identity and the three retained family
FLOCK descriptors at every resource boundary. The two modes used the original
capture, role, range, request-accounting and independent audit implementations.
Network and descendant-process creation were denied in that process. It
physically closed with exit 0 after 150.50 seconds. All 12 actual full-inventory
guards passed: median 8.7735 seconds, range 8.6156–8.8873 seconds.

A separate readback reproduced the two records and all three fixture
settlements: 400 fictional body bytes, 424 header bytes, zero uncertainty.
The production grant binds both the qualification report and its observed
physical closure. Fresh prelaunch admission allowed the new grant with
77,061,836,800 free bytes versus 76,922,118,534 required, a 139,718,266-byte
margin. This is a dated observation; each acquisition boundary checks anew.

## Live supervision and measured adjustment

| Role | PID / start ticks | Recorded limits |
|---|---|---|
| Parent | 2401609 / 1940489412 | 512 MiB soft address space, 2 GiB hard; CPU amended below |
| Independent watcher | 2401620 / 1940490437 | 512 MiB soft / 2 GiB hard; 600 / 7,200 CPU seconds |
| First child | 2401780 / 1940492342 | 2 GiB address space; 7,200 CPU seconds; 64 MiB maximum single file |

The first child launched at 02:20:55 Pacific. Actual `/proc` readback verified
the corrected inherited limits. Each child has a 7,500-second end-to-end wall
limit covering setup, a 7,200-second acquisition window and closeout. The
watcher records observations every five seconds and can act only at declared
deadlines against the exact process identity. Failed closure or independent
validation forbids the next batch. No restart is scheduled.

Measured steady parent consumption was approximately 0.0500–0.0507 CPU seconds
per wall second. Its initial 600-second soft budget would not cover the full
three-batch lifetime. A separately recorded
[prospective amendment](gefs_partial_parent_cpu_amendment_20261212.json) increased
only that parent's soft CPU limit to 1,800 seconds, within its unchanged
7,200-second hard ceiling. The
[observed result](gefs_partial_parent_cpu_amendment_result_20261212.json) binds the
atomic returned old limits and the same PID/start/argv/source before and after.
No source, grant, request cap, child/watch limit, signal, review or expiry was
changed. This runtime amendment is explicit; the frozen entry's initial
600-second setting is not presented as its final live limit. Future controllers
must budget the supervisor's full multi-batch lifetime before launch.

## Monitoring, completion and next decision

Read the fixed `parent.final.json`, `watch.heartbeat.json`, `watch.final.json`,
and `batch01` through `batch03` launch/exit/accepted records in the control root.
These are padded reserved JSON files: remove trailing NUL bytes when reading.
Use the existing `supervise_gefs_partial_batches.read` reader for bounded,
duplicate-key-checked parsing. A saved parent record is captured evidence;
acceptance requires the corresponding closed-batch audit. Do not restart this
used grant or run the qualification again in its populated namespace.

Based on measured guards, metadata completion is expected around 07:00–08:40
Pacific on December 12 if service and resource checks continue to pass. Review
remains **12:00 noon Pacific**, resource expiry **13:00 Pacific**. These clocks
were not renewed. An observed hold supersedes this conditional estimate.

After all three batches close, reconcile the complete 960-parent partition,
every ledger charge and selected range; then price exact missing native fields
and qualified reuse. That is the next preparation decision. Metadata closure
does not establish numerical daily completeness or historical source eligibility.
Older NLDAS cohort/publication, hydrological reach/version evidence, complete
gauge history and physical input replay remain necessary. Zero of 51 shared
bundles has final scientific acceptance. The article, reference fits and fixed
21 calibration / 3 separation / 23 assessment / 4 illustration roles remain
preserved; no model fit or calibration was launched.

The companion [machine-readable snapshot](gefs_partial_continuation_execution_20261212.json)
binds the exact runtime sources, grants, qualification, observations and
preservation checks. Its timestamp defines a historical snapshot rather than a
perpetually current progress count.
