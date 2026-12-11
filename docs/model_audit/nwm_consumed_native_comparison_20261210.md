# NWM attribution for two consumed forecast records

This implements Stage C of the
[source-evidence resolution plan](source_evidence_resolution_plan_20261210.md).
It investigates the feature behind selected archived scalars. It does not change
the article, reference results, model specification, source acceptance or fitting
permission. The original scalar archive and earlier controls remain unchanged.

## Scientific scope and reuse

The published v2.1.6 station crosswalk associates feature **17682474** with the
study gauge 11160500 and **17684066** with gauge 11161000. Its historical patch
scope is retained; an operational filename alone does not establish the earlier
network's gauge association. See the [crosswalk qualification](nwm_published_crosswalk_qualification_20261210.md)
and [archive provenance audit](nwm_scalar_archive_provenance_20261210.md).

The existing 28-origin and 23-origin independent UTC checks already cover
**63,168 archived native scalars and 2,856 member-days**: eight days and seven
members at all 51 origins. Attribution is the unresolved question; this task
does not repeat calendar-day preparation or recover a supposedly missing eighth
day. The separate historical gap-recovery manifest records 204 selected points
at feature 17684066 (180 v2.0 and 24 v2.1); those recorded extractions do not
identify the original scalar dictionary or constitute an independent re-decode.

The initial raw-key selectors are January 23, 2021 and December 25, 2022,
12 UTC, member 1, lead 12 hours. Their valid instants are the following UTC
midnights, within T+1 forecast support. Exact membership and values must first
be established locally. The fixed reserve selectors are April 8 and April 23,
2021, 12 UTC, member 7, lead 180 hours, within day-eight support. A missing
reserve is reported without blocking valid primaries or repeating the scan.
Reserves receive no network permission from the initial packet.

The older January f003 and December f001 controls are collected as local
references only. They are valid on issue day T. Their pinned generations and
reported matches remain useful context, but neither substitutes for comparing
the actual next-day inputs. This implementation does not request those objects.

## Selection, metadata and native phases

[`resolve_nwm_native_attribution.py`](../../scripts/resolve_nwm_native_attribution.py)
defines separate source-bound profiles and authorities. Selection makes one
exhausted pass through the existing restricted native-dictionary parser. It
checks the 166,592,726-byte archive's pinned SHA-256 before and after the pass,
requires exactly 1,832,084 pairs and retains at most six declared keys. It never
calls `pickle.load`, constructs the complete dictionary or inverts daily means.
The selected issue/cycle/member/lead, registered role, valid instant and support
are checked separately. The offline limit is 180 seconds and 512 MiB RSS.

The metadata phase permits at most two HEAD requests for the confirmed primary
objects. It records raw native headers, object lengths, generations, ETags and
storage modification times. HEAD never reads an entity, including error
entities. Thus its conservative 16 KiB-per-response error-body allowance is not
automatically charged as a downloaded body. No response is followed or retried.
HDF5 dimensions and chunks remain native-read questions, rather than facts that
can be established by HEAD.

After independent metadata review, a distinct native authority can permit:

| Bound | Maximum |
|---|---:|
| Parent objects / candidate IDs per parent | 2 / 2 |
| Generation-pinned range GETs | 128 |
| Range body bytes | 8 MiB |
| Header bytes per response | 16 KiB |
| Block size | 64 KiB, with a shorter final block |
| Entire NWM allocation, including earlier selection and metadata | 16 MiB retained |
| Child memory / phase duration / workers | 512 MiB RSS / 600 seconds / 1 |

These bounds do not promise completion. Both IDs are located and checked in
the native `feature_id` coordinate. Coordinate scanning is bounded and reads
only required compressed blocks; no entire streamflow field is requested.
Crosswalk row numbers and unverified older array positions cannot select the
new native values. Shared blocks are fetched and retained once per parent.

Every GET requires HTTP206, exact range/length, pinned generation and ETag.
Unexpected HTTP200, changed identities, compressed or ambiguous HTTP framing,
redirects and truncated responses close a HOLD. There is no automatic retry,
latest-generation substitution, whole-file fallback or automatic use of a
reserve key. New requests stop before the inherited expiry, preserving the
declared cleanup margin. An incomplete durable reservation retains its full
body/header exposure; inspecting it does not resume the packet.

The complete NWM allocation is admitted under the shared lock once per phase.
Cheap checks enforce its local retained size, reserved free-space obligation,
phase clock and inherited expiry before each request/write. Full inherited
inventory admission is repeated at closeout, not for every socket fragment.
This preserves the existing collectors' resource obligations.

The allocation separately reserves 256 KiB for the final diagnostic receipt.
If a slow full closeout crosses expiry or its free-space check fails, this
already reserved preservation-only write still records the HOLD, actual finish
and any overrun. It rereads no source and starts no request or renewed clock.
Observed body fragments are retained even when a later socket read times out;
their bytes remain distinct from conservatively charged uncertainty.

## Native interpretation and independent replay

The producer checks native named dimensions, unique IDs, issue/valid times,
units, packed types, missing values, `valid_min`, `valid_max` and the two-ended
CF `valid_range` when present. It applies the stored scale and offset once in
binary64 arithmetic. A stored float32 scale is not rounded to decimal 0.01.
Comparison is against the exact instantaneous archived scalar, before any
daily aggregation or discharge transformation. No tolerance is adjusted to
force attribution.

The possible conclusions are unique exact match, inconclusive tie or neither
candidate matching. Each conclusion applies only to that sampled record and
object generation. Inconsistent records require a provenance investigation;
they do not establish a particular historical merge boundary. Missing IDs or
invalid support are not zero discharge. Native equality does not establish
original publication or certify the complete archive.

[`replay_nwm_native_attribution.py`](../../scripts/replay_nwm_native_attribution.py)
imports neither the producer nor its comparison function. It independently
interprets the durable ledger, native headers, coordinate positions, packing
and values using retained blocks. Unfetched bytes raise an error; they are
never represented as zero-filled holes. It checks linkage from every used
range to its charged request and the metadata-admitted generation. It performs
no network request. Common use of the qualified HDF5 library does not replace
the separately implemented selector and arithmetic.

All current results retain false source-adoption, complete-archive attribution,
numerical-edition, historical-publication and fitting flags. A successful
sample informs a narrowly scoped use/recovery decision. Positive historical
source-cohort/publication evidence and complete consumed support remain
separate requirements for an accepted model-input release.

## Execution and reproduction

Runtime root:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01
```

The initial implementation passed **42 offline tests**, including actual
unbuffered HTTP parsing on fragmented synthetic sockets, shuffled/chunked HDF5
coordinates, packing and CF validity, missing/time/unit errors, ties, changed
generations, interrupted reservations, optional absent reserves and a complete
fictional HEAD/native/cached-replay exercise. Fictional fixtures are not source
evidence. The production child's RSS guard remains unchanged; unit tests isolate
that guard from the unrelated historical peak of the hosting pytest process and
test its threshold arithmetic directly.
The fixtures also verify fragment-then-timeout byte preservation and retained
HOLD receipts after low-space, expiry and final-RSS closeout failures.

```sh
env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /home/jaguir26/python39/bin/python3 -B \
  -m pytest -q tests/python/test_resolve_nwm_native_attribution.py -p no:cacheprovider
```

Selection profiles and phases bind the resolved interpreter, Python, NumPy,
h5py/HDF5 versions, exact code, resource authority and evidence identities.
Both producer and independent reader must remain byte-identical after the
first executed selection binds them. A later correction needs a versioned
continuation that preserves old sources, results, native blocks and charges.
Existing spent or expired authorities are not reproducibility shortcuts.

## Actual local selection

The approved offline selection completed its single exhausted pass in
**66.159 seconds**, with **167,886,848 bytes** peak RSS. It verified all
1,832,084 pairs and the full archive SHA-256 before and after the pass. All six
declared keys exist; neither reserve required another scan.

| Selected role | Issue, member and lead | Archived instantaneous discharge (m³/s) |
|---|---|---:|
| Primary, calibration | 2021-01-23, member 1, f012 | 0.2699999939650297 |
| Primary, illustration | 2022-12-25, member 1, f012 | 3.0699999313801527 |
| Optional reserve, calibration | 2021-04-08, member 7, f180 | 1.839999958872795 |
| Optional reserve, calibration | 2021-04-23, member 7, f180 | 1.3099999707192183 |

All use the 12 UTC cycle. The two old issue-day reference values reproduce
their earlier reports exactly. This is archive-key/value confirmation; native
attribution is not established by the local pass.

The retained `nwm/raw_key_selection.r01.json` is 6,187 bytes, SHA-256
`1a0cbe81a557d604f8e34a6026f2dd7f1edbda757721c64831f5204cbf557f04`.
The metadata-only plan is 4,448 bytes, SHA-256
`51b6c255ea6a88cc208a592f98a8d0cd3cbd3247f7be723171f39ab2f70da68c`.
The actual environment is Python 3.9.9 at
`/home/jaguir26/python39/bin/python3.9`, NumPy 2.0.2, h5py 3.14.0 and HDF5
1.14.6. The frozen producer and replay SHA-256 values are respectively
`bd1d04c78bd5347be2abd486b3929c16471e33326bc76253b58aee19265c1ad5`
and `419c138e7c6a75ba3c394071c6a5adfe2ddc62de65091c5b9b39019626e86165`.

## Actual metadata and native comparison

The two separately approved HEAD requests completed and were independently
replayed. They consumed **zero body bytes, 1,513 header bytes and zero uncertain
bytes**. Native values were then acquired under a different approved authority:

| Issue | Admitted generation | Parent length | Storage modification (UTC) |
|---|---|---:|---|
| 2021-01-23 | 1611424199210317 | 4,652,628 B | 2021-01-23 17:49:59 |
| 2022-12-25 | 1671992087590242 | 14,042,616 B | 2022-12-25 18:14:47 |

The ETags are respectively `ae180138fbeb8c8c7c68e196ee28f8f2` and
`57182eea242e59745d30f5daeefaf9e0`. These are captured object identities and
storage times; this task does not promote them to a whole-archive historical
publication certificate.

Both consumed scalars uniquely match feature **17684066**:

| Issue | Native feature 17682474 | Native feature 17684066 | Archived scalar equals |
|---|---:|---:|---|
| 2021-01-23 | 0.13999999687075615 | 0.2699999939650297 | 17684066 only |
| 2022-12-25 | 3.1199999302625656 | 3.0699999313801527 | 17684066 only |

Values are in m³/s. The packed integers are 14/27 and 312/307, respectively,
with exact stored scale `0.009999999776482582` and zero offset. Native array
lengths are 2,729,077 and 2,776,738. The two IDs occupy positions
1,809,384/1,809,558 and 1,809,122/1,809,296, respectively. They were obtained
from the actual coordinate arrays, rather than inherited index assumptions.

The first parent needed 22 ranges and the second 39: **61 GETs, 3,997,696 body
bytes, 49,576 header bytes and zero uncertainty**. No whole file, old reference
or reserve object was requested. The native child peaked at 167,649,280 bytes
RSS. Its durable start marker was 03:06:09.104534 UTC and final receipt was
03:07:43.769395 UTC on December 11, a **94.665-second marker-to-finish interval**;
this interval excludes the earlier admission/plan validation. It settled normally
within the finite limits, without a timeout or cleanup overrun.

Independent cached-block replay passed with zero new requests and no call to
the producer's comparison function. It reproduced both uniquely matching
features, named dimensions, times, packing, validity, object identities and
durable accounting. The combined new task consumed **63 requests, 3,997,696
body bytes and 51,089 header bytes**, including its two HEADs. After this replay,
the whole NWM allocation retained 4,227,810 bytes of its 16 MiB allowance.

The native receipt is 86,806 bytes, SHA-256
`59e6ad716124994af0d1758b9fab750019b2b9a5860d3d5aee6cf9e5de742a02`;
the independent replay is 1,284 bytes, SHA-256
`4a675b2efee13f8cd62989808a1b1b67ad4fea8e331520867b4c706a6da713a4`.
The corresponding metadata receipt/replay are 5,139/722 bytes, SHA-256
`51e369ab729fa5be349a6bf96a420c75514a1784f276eb83f3131db1412bc4a3`
and `ef9cdddb05a926b55d9a1ee57373979eaf758aae0ebc5282f054ac201feef691`.

This resolves attribution for the **two sampled consumed records**, not all
archive generations, merges or historical fills. It supports preparing an
explicitly selected gauge-specific series within qualified historical network
scope, rather than relabelling the old dictionary. Historical patch association,
numerical edition, publication and complete consumed support remain separate
requirements. No further reserve requests are needed to answer this sampled
attribution question. No source, input release, reference fit or article was
changed or accepted.

## External timeout limit

The actual outer commands used
`timeout --signal=TERM --kill-after=20s 600s ... execute ...`. The child has no
SIGTERM handler, so TERM at 600 seconds is normally fatal; the later KILL bound
does **not** guarantee that Python's `finally` or final receipt runs. The
internal expiry margin and reserved diagnostic writer do not override that
outer signal. Both actual phases finished normally, so no such interruption
occurred here.

An interrupted packet's absent receipt or pending durable request remains a
HOLD with full reserved exposure, inspected offline without automatic restart.
A future version must leave an explicit outer cleanup runway beyond its
request deadline or qualify signal handling before claiming guaranteed cleanup.
The executed sources, authorities and successful native evidence are preserved.
