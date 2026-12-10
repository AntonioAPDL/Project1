# Finite GloFAS native fixed-cell qualification

This implements the first native-data portion of Stage C in the
[next source-qualification plan](source_qualification_next_plan_20261210.md).
The fixed point remains 37.05° N, 122.05° W. The existing 51-origin numerical
proof and geographic screening remain preserved. No discharge array is
redecoded and no neighboring point is selected by forecast performance.

## Native packet and authority

The packet starts with two exact public ECMWF attachment-metadata selectors:

- `https://confluence.ecmwf.int/rest/api/content/242067380/child/attachment?filename=glofas_upArea.nc&expand=version&limit=1`
- `https://confluence.ecmwf.int/rest/api/content/242067380/child/attachment?filename=ldd_glofas.nc&expand=version&limit=1`

Each must identify one attachment with the expected title and positive version.
Only its version-matched HTTPS download link on the same host and parent page
is eligible for subsequent requests. No link is guessed or followed to another
host. The pre-v4 products are listed in the official
[ECMWF auxiliary-data documentation](https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary+Data).
Current attachment versions are not certificates of the historical numerical
edition or publication date of a discharge field.

The hard limits are **12 requests, 104 KiB cumulative native wire body,
192 KiB status/header bytes, 384 KiB retained output, one worker and 180 seconds**.
Metadata GETs reserve at most 16 KiB each; native header-prefix ranges at most
32 KiB each; further coordinate/value ranges at most 32 bytes each. HEAD has no
body. Every response has a 16 KiB header reservation. Native object lengths are
checked without retrieving the whole object. An unsupported layout may require
more requests than remain: that is a recorded HOLD, not an enlarged allowance.

Execution requires an exact source-bound, expiring root authorization and a
serial network token. The packet holds the shared stage's `packet.lock` for its
entire execution and consumes a permanent single-use marker before HTTP. It
cannot restart automatically under another directory. The external launcher
must supervise a 180-second timeout with 15-second cleanup. Resource checks
reserve the terminal auditor's unchanged 16 MiB allowance and the remaining
worst-case packet retention before HTTP and before finalization. The root-owned
resource checker reads its already bound large manifest; the new small-file
identity helper is not applied to that manifest.

## Transport and numerical interpretation

The previously qualified unbuffered `WireReader` class is compiled unchanged
from its bound frozen source into a private module namespace. Its per-response
limits are private; no running collector's globals are modified. Every request
has a durable full reservation before connection/HTTP, with a fresh deadline
check immediately before sending. All status/header and body reads are counted
before HTTP decoding. No retry, redirect following, compression, arbitrary
pagination or whole-file fallback is available.

A successful range requires an exact `206 Content-Range`, exact length and the
same strong ETag recorded by HEAD. HEAD's range advertisement alone is not
accepted. Selected scientific/framing headers are retained; all header bytes are
counted even when irrelevant fields are not retained. Per-read charges remain
in memory and the final cumulative settlement is durable. An interrupted or
unsettled request retains its full body **and** header reservations, including
uncertainty, through the independent ledger replay. A partial last ledger line
cannot erase an already durable request.

The small native parser supports **CDF1 and CDF2 only**. HDF5, CDF5, excessive
headers, unknown object generations and malformed layouts remain held. Native
libraries do not perform hidden HTTP reads. The parser verifies dimensions,
types, variable offsets, units, fills and scalar scaling. It reads only
coordinate anchors, the selected coordinates and one native field value;
previously captured bytes are reused. It does not materialize a global array.

The pre-v4 coordinate dimensions must be 1,500 latitude and 3,600 longitude
points. The signed nominal 0.1° increment is checked against the first actual
coordinate pair using its native float32/float64 precision. Index calculations
use that nominal increment, preventing small float32 step errors from
accumulating across hundreds of indices. The selected actual coordinate must
independently match within a bound derived from native ULPs. A neighboring cell
cannot pass by widening a geographic tolerance.

Native upstream area must be positive and expressed in square metres. The LDD
value must have a compatible integer representation, dimensionless unit and a
code from 1 to 9; missing/fill values are held. These numerical extractions do
not certify river-channel correspondence or source eligibility. This packet does
not request gauge drainage-area metadata as an uncounted extra GET: that evidence
must be retained already or captured under a separately accounted scope.

## Regional routing remains a separate stage

The file contains an offline finite graph checker to qualify later routing
logic. It does not authorize regional acquisition. A separately costed and
approved region would cover the retained basin context plus a one-cell margin,
initially at most 9 × 9 cells. The checker follows the documented
[PCRaster LDD convention](https://pcraster.geo.uu.nl/pcraster/4.4.2/documentation/pcraster_manual/sphinx/op_lddcreate.html),
rejects invalid codes and directed cycles, and distinguishes pits from missing
values. A reachable boundary or missing neighbor capable of contributing to the
upstream set leaves catchment closure incomplete. It is not treated as zero
contribution and the region is not expanded automatically.

A closed graph is a structural result, not automatic scientific acceptance.
Drainage area must be compared with the native area construction and locally
captured gauge metadata; channel alignment and tributaries remain relevant.
No arbitrary percentage matching rule is used. Historical edition/publication
requirements remain separate from present-day geometry and scalar correctness.

## Verification and reproduction

The targeted tests cover selector/version changes, byte-range protocol and
object generations, unbuffered fragmented TCP reads, HTTP errors, truncation,
conservative uncertainty, delayed guards, failed settlements, interruption,
single-use authority and output limits. Virtual global-sized fixtures retain
only small coordinate/header fragments. A separate SciPy NetCDF decoder checks
small CDF1/CDF2 native scalar values independently. Float32 fixtures test both
valid coordinates and rejection of a wrong neighboring coordinate. Finite graph
fixtures cover contributors, pits, missing neighbors, boundary truncation and
cycles. No test uses an external network or fits a model.

```sh
/home/jaguir26/python39/bin/python3 -B -m pytest -q tests/python/test_qualify_glofas_native_routing.py
```

Freeze the deployed script and test source before creating the plan. The CLI
only writes an offline plan; HTTP execution is available only through the
root-authorized, supervised `execute` function. Runtime artifacts belong under
`common_input_release_20261209_r01/source_qualification_20261210_r01/glofas_r01`.
Keep all failed attempts, software qualification, native captures, durable costs
and the final scoped result. Existing article inputs, fits and running jobs are
preserved.

## Actual bounded result

The packet closed with **HOLD after two requests**, with all exposure settled:

| Request | Actual result | Consequence |
|---|---|---|
| Upstream-area attachment metadata GET | HTTP 200; 2,044 body bytes; attachment ID 278537482, version 1 | Exact versioned native URL resolved |
| Versioned upstream-area object HEAD | HTTP 200; declared size 21,642,012 bytes; no ETag | Required stable strong object identity unavailable; stop before any native range |

Cumulative measured exposure was **2,044 body bytes and 1,758 header bytes**,
with no uncertain charges. The shared packet lock was released and the worker
exited normally. The LDD metadata selector was not attempted. No native array,
header prefix, coordinate or upstream-area/LDD scalar was downloaded. Thus this
result does not indicate a physical mismatch or unusable data; it identifies an
unmet prerequisite of the explicitly qualified capture protocol.

The resolved native URL is:

```text
https://confluence.ecmwf.int/download/attachments/242067380/glofas_upArea.nc?version=1&modificationDate=1655298470982&api=v2
```

The returned HEAD `Last-Modified` is in January 1970, whereas its versioned URL
contains a 2022-scale millisecond modification timestamp. This inconsistency is
recorded, not interpreted as a historical publication bound or used as a strong
conditional validator. The captured attachment metadata remains available for
separate provenance review.

A continuation would need a justified alternative stable-object mechanism,
additional authoritative provider evidence or an independently supported subset
route. It must inherit the two attempts and all body/header/retention costs,
exclude already attempted exact requests from automatic retry, and freeze its
remaining finite selectors before execution. Unused ceilings do not bypass the
single-use marker or authorize regional retrieval. Current geographic, routing,
source-edition and publication holds remain distinct and unchanged.

Exact runtime evidence: `plan.r01.json`, `authorization.r01.json`,
`authorization_used.json`, `uparea.metadata.response`, `requests.jsonl` and
`receipt.json` in the packet root. The final receipt SHA-256 is
`8fe06ee4fd269df1d4305b89fb5f21dc1ccb49ab372d533dc6c987b835ba9662`.
