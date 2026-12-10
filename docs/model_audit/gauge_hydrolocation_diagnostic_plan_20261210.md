# One gauge hydrolocation diagnostic before another basin request

This is a prospective, separately reviewed diagnostic. It preserves the failed
December 10 basin packet, its frozen executable/authority, and all earlier
responses. It does not authorize a second request, a split-catchment POST,
source adoption, full-history collection, calibration, fitting or article edits.

## Why this specific request is justified

The latest official NWIS-site basin GET returned HTTP 502, reporting an upstream
400 and `'NoneType' object has no attribute 'lower'`. Its complete 190-byte
native response remains in `geography/response.json.gz` and its accounting is
independently replayed in the [retained correspondence audit](retained_river_correspondence_20261210.md).

Primary source inspection identifies a concrete, reproducible input mismatch:

1. The reviewed USGS-copyright NLDI basin controller supports splitting a NWIS
   feature. It explicitly rejects splitting a `comid` feature. The split branch
   calls the PyGeoAPI client after finding a flowline point, but does not pass
   through its `simplified` query argument.
2. The reviewed client supplies `lon`, `lat`, and `upstream` but omits the
   required `simplified` input. In the official `nldi-flowtools` 0.3.9 processor,
   line 148 evaluates `strtobool(newdata.get("simplified"))`. Missing input
   therefore reproduces the **exact** retained error before geometry work.
3. The reviewed source is consistent with the observed failure; we have no
   deployed server revision or traceback proving that production uses precisely
   those files. This remains a well-supported diagnosis, not a certified provider
   root cause.

Source identities for reproducibility:

| Primary source | Identity |
|---|---|
| [NLDI basin controller](https://github.com/internetofwater/nldi-py/blob/7db8afb73418ec7be4406df928e67e3bef5d092c/src/nldi/controllers/linked_data/basin.py) | Commit `7db8afb73418ec7be4406df928e67e3bef5d092c`, Git blob `4f393b48d970391432a3cc3c528d6123594d7e90` |
| [NLDI PyGeoAPI client](https://github.com/internetofwater/nldi-py/blob/7db8afb73418ec7be4406df928e67e3bef5d092c/src/nldi/pygeoapi.py) | Same commit, Git blob `368210dcf1fb977df09d903adc9dbf3b97173d1a` |
| [NLDI hydrolocation controller](https://github.com/internetofwater/nldi-py/blob/7db8afb73418ec7be4406df928e67e3bef5d092c/src/nldi/controllers/linked_data/lookups.py) | Same commit, Git blob `23a6d13b9b2f63a88a75d016e399a9ae668e5f90` |
| [Official PyPI release](https://pypi.org/project/nldi-flowtools/0.3.9/) | Wheel 25,661 bytes, SHA-256 `068d1acbc8af831400dae41e1fca9b9b3f8af2b4eb9575fc041947866c47a179` |
| Processor `_pygeoapi_process/nldi_splitcatchment.py` in that wheel | SHA-256 `e34d922f1ef2caa7ed1d65850e0ed849084994c8ab612e158e003ce23d510a17`; required-input declaration lines 76–90, conversion line 148 |

The code wheel was inspected in memory without installing or executing the
package, making two bounded code-source reads totaling 51,322 bytes. These were
software/documentation research, not scientific data retrievals. The reproduction
used only the locally installed `distutils.util.strtobool(None)` and returned the
same `AttributeError`. No missing parameter was inferred from an HTTP status alone.

Importantly, the retained December 8 standalone POST already provided **all four**
inputs at the original station coordinate and returned only a local split. An
identical POST would add no justified evidence. The missing prerequisite is a
provider-derived flow-snapped point and its current network association.

## Exact finite diagnostic

The [official USGS basin/hydrolocation documentation](https://api.water.usgs.gov/docs/nldi/basin/)
specifies a hydrolocation query using a WKT longitude/latitude point. The reviewed
controller returns two point features: the supplied coordinate and the indexed
flowline intersection, with COMID, reachcode and measure. The
[Flowtools documentation](https://nldi-flowtools.readthedocs.io/en/latest/)
recommends obtaining a flowline intersection before full upstream delineation.

The sole proposed request is:

```text
GET https://api.water.usgs.gov/nldi/linked-data/hydrolocation?f=json&coords=POINT%28-122.072464+37.0443931%29
```

The query binds the unchanged retained station response: USGS `11160500`,
coordinates `[-122.072464, 37.0443931]`, COMID `17682474`, reachcode
`18060015000026`, measure `10.445`. This avoids constructing an NHDPlus position
from the contextual NWM v3 line, whose historical production equivalence remains
unqualified.

| Bound | Exact limit |
|---|---:|
| Network attempts | One GET |
| Response body wire bytes, including HTTP chunk framing | 64 KiB |
| Response headers | 16 KiB |
| Execution clock | 120 seconds; checked after TLS and before sending GET |
| New retained packet | 96 KiB, inside existing 512 KiB geography allocation |
| Complete-response gzip | 48 KiB |
| Durable request ledger | 16 KiB |
| Final receipt | 24 KiB |
| Redirects/retries/pagination/second request | Zero |

The exact new output is `geography/hydrolocation_r01`; it must not already exist.
The new prospective resource authority is `resource.authorization.r03.json`,
with the unchanged resource helper and unchanged 512 KiB geography allocation.
Root must bind this plan, source identities, exact executable plan, authority,
expiry, output and explicit no-fit/no-adoption flags before launch. The shared
packet lock must be free and a fresh resource guard must admit the complete
96 KiB reservation. Authority/plan controls reside in the separately allocated
control space; the body, ledger and receipt reside in geography.

The old December 10 exposure is **one GET, 190 response body bytes, 894 header
bytes, zero uncertain bytes**, with **8,148 bytes retained**. The new receipt
reports both its own exposure and their mathematical sum, rather than resetting
the old allowance. Its maximum new response exposure is 65,536 body bytes and
16,384 header bytes; the combined December 10 maximum is two attempts, 65,726
body bytes and 17,278 header bytes. Earlier December 8 campaigns remain separately
preserved and are explicitly outside this December 10 subtotal.

## Interpretation, tests and stop conditions

The native response must be saved losslessly before status, JSON or scientific
interpretation. If the complete gzip exceeds 48 KiB, retain the full body hash
and a 4 KiB prefix and stop at HOLD; no scientific interpretation is permitted.
Non-200, malformed, redirected, truncated or ambiguous-framing responses also
stop, without follow-up requests. Ledger size refusal leaves the full unresolved
request reservations held. The complete new packet cannot exceed 96 KiB.

For a complete HTTP 200 response, require exactly distinct `provided` and
`indexed` point features, finite two-dimensional coordinates and the expected
GeoJSON coordinate reference. Preserve both points. Require the original point
to equal the request and the indexed COMID/reachcode to match the retained
station. COMID must have the native JSON integer type; measure must be a finite
native numeric value in [0,100]. Report the geodesic displacement and difference
from the retained measure. Do not use either discrepancy as a numerical shortcut
to physical qualification. Station coordinate datum/accuracy remains a distinct
unresolved question.

Even a consistent indexed point is **not a drainage basin**. Historical
editions/publication, physical basin qualification and source adoption remain
HOLD. A large displacement or measure difference requires interpretation of the
retained geometry and provider semantics before another request; it does not
trigger automatic alternative searches.

The offline tests forbid sockets and cover actual HTTP parsing/framing,
short/ambiguous/oversized responses, post-TLS expiry, complete native retention
before assessment, compressibility failure, authority/resource rejection,
exclusive outputs, numeric input types, wrong river link, duplicate/missing
roles, invalid coordinates and durable ledger mismatch. They also prove that a
large displacement is only reported, that old costs remain in the sum and that
no second POST is authorized.

```sh
/home/jaguir26/python39/bin/python3 -B -m pytest -q \
  tests/python/test_qualify_gauge_hydrolocation.py
```

## Conditional later split request, not authorized here

Only if the live indexed point passes the structural/network checks and is
reviewed physically, prepare a separate exact POST to
`/nldi/pygeoapi/processes/nldi-splitcatchment/execution?f=json` using the returned
latitude/longitude, string-valued `upstream=true` and `simplified=false` in the
documented input array. The current packet may record that prospective payload;
it must not execute it or reserve a second attempt implicitly. Its authority,
cost and complete-response retention policy require their own root review.

The later assessment must distinguish full `drainageBasin` from a local
`splitCatchment`, validate polygon/outlet/components, compare additions/removals
against the unchanged unsplit context, and preserve both responses. A provider
issue report can include the retained problem instance `urn:error:13901a1b`,
exact GET, missing-input reproduction and reviewed source identities. This plan
does not send such a report or authorize contacting a new recipient.
