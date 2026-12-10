# Explicit GloFAS coherent-response qualification

The previous native packet stopped before ranges because the ECMWF attachment
HEAD supplied no strong ETag. Its January 1970 Last-Modified also disagrees with
the attachment's June 2022 metadata. Those observations remain preserved in the
[original packet report](glofas_native_routing_20261210.md). They cannot establish
conditional identity or historical publication. No earlier request is retried.

This separately authorized revision replaces conditional, separate ranges with
one complete HTTP response per version-pinned native attachment. A complete
entity has one full-body SHA-256; the small header, coordinate cuts and native
values are all extracted from those same bytes. This is stronger evidence of
internal capture consistency than combining unvalidated ranges. It does not
prove that an archive never revised a historical edition. The old authority's
whole-file prohibition remains intact; the new phase explicitly authorizes this
bounded alternative. It saves no complete native file to disk.

## Frozen sequence and limits

The lineage binds the old receipt SHA-256
`8fe06ee4fd269df1d4305b89fb5f21dc1ccb49ab372d533dc6c987b835ba9662`
and its two settled attempts: 2,044 body bytes and 1,758 header bytes. New requests
are strictly ordered:

1. One GET of the already resolved upstream-area attachment:
   `https://confluence.ecmwf.int/download/attachments/242067380/glofas_upArea.nc?version=1&modificationDate=1655298470982&api=v2`
   with exactly 21,642,012 declared bytes.
2. One previously unattempted LDD metadata GET:
   `https://confluence.ecmwf.int/rest/api/content/242067380/child/attachment?filename=ldd_glofas.nc&expand=version&limit=1`.
3. One GET of its unique, same-host, version-matched LDD attachment, conditional
   on an eligible selector, positive bounded metadata fileSize, successful first
   native qualification and remaining cumulative allowance.

The earlier 8 MiB estimate for the LDD object was provisional. Before any HTTP
authority, the root explicitly chose the exact metadata fileSize within the
**remaining cumulative 32 MiB** allowance as the controlling bound. A focused
boundary test accepts an exactly fitting object and rejects one byte beyond the
remaining body allowance before the resource guard or HTTP send. This decision
does not enlarge the cumulative body, memory, time or retention ceilings.

The revised cumulative ceilings are **five attempts, 32 MiB body-wire bytes and
80 KiB header bytes**, including the old costs. The new phase retains at most
**128 KiB**, uses one worker and runs at most 300 seconds plus 15-second external
cleanup. Working data are bounded by 128 MiB. No HEAD is repeated. There is no
retry, redirect, compression, pagination, hidden native-library HTTP or container
fallback. Exact Content-Length and a complete uncompressed HTTP 200 response are
required. Unclean bodies carry their full reservation; interrupted durable
settlements also carry full header reservation. The independent ledger replay
cannot finalize an open request as partial measured exposure.

Before HTTP, the root resource checker reserves the remaining new retention and
any still-active terminal allowance. The finite queue may wait for actual
headroom; waiting never enlarges an allowance or authorizes a GET. The shared
`packet.lock` is held for the entire network packet. Exact expiring authorization,
code and plan bindings, an external timeout and a permanent single-use marker
are required. Failed eligibility closes the packet with HOLD.
The queue preallocates an 8 KiB closure reserve inside the same 128 KiB ceiling;
the native worker counts it as retained space. Only after the child settles may
the queue reuse it for its bounded log and final status. A nonzero worker or
absent native receipt is HOLD; process completion alone is not scientific
acceptance. If a durable reservation cannot be written before egress, no request
is sent and the root reconciles the existing durable ledger.

## Fixed spatial and native checks

Before native values are inspected, the retained context polygon's bounding box
plus one 0.1-degree cell margin must fit the frozen 9-by-9 region centered at
37.05 degrees N, 122.05 degrees W. The center and region are not selected by
scores or by a search for a larger native upstream area.

Only CDF1/CDF2 are supported. Actual CDF headers must be at most 8 KiB per object;
unsupported HDF5/CDF5, excessive headers or other layouts stop qualification.
The parser checks complete latitude/longitude vectors against the pre-v4
1,500-by-3,600 grid: all values, monotonicity, native float precision and the
signed 0.1-degree increment. Expected-grid tolerances reflect native ULPs and
floating-point construction error; the chosen actual coordinate is checked
separately. Full vector hashes and first/last/selected/regional raw coordinate
cuts are retained. Full vectors and global native arrays are not saved.

Native upstream area requires positive square metres; LDD requires the declared
dimensionless PCRaster codes. Fill values remain missing. The fixed scalar and
81 regional values are checked independently by SciPy's NetCDF reader over the
same complete entity. A bounded memory-view adapter avoids a second full file
copy. Raw regional values and the exact CDF header are retained with whole-body
hashes and source selectors. Later reproduction of all global vector checks
requires the same whole-body hash; the retained small artifacts alone are not
claimed to reconstruct the entire downloaded object.

The region is normalized to north-to-south rows and west-to-east columns before
the already tested PCRaster graph checker is called. It rejects malformed codes
and directed cycles. Missing potential contributors or an upstream set touching
the region boundary leaves catchment closure unresolved. A closed local graph
is a structural observation, not proof of basin identity. Native upstream area,
gauge drainage-area construction, channel alignment and tributaries still need
scientific comparison; no arbitrary drainage-area percentage determines a pass.

## Tests and decision

The offline suite tests exact lineage, no-ETag whole-response capture under this
new explicit policy, fragmented reads, framing changes, redirects, body
truncation, no retry, deadline rechecks after slow guards, interrupted durable
settlements and single-use execution. Synthetic global CDF1/CDF2 fixtures use
real independent SciPy decoding of float64/float32 coordinates and native region
values; deliberate coordinate damage outside the selected cuts must fail.
Unsupported containers stop before a later LDD request. No test fits a model or
contacts an external service.

```sh
python3 -B -m pytest -q tests/python/test_qualify_glofas_coherent_response.py
```

A successful result establishes a reproducible present-archive fixed-cell and
local-region extraction. It does not adopt a source, certify a historical
numerical edition/publication date, replace article inputs or authorize fitting.
HOLD distinguishes protocol, layout, missing data, open routing, resource and
historical-evidence obstacles. Native success alone cannot remove those separate
gates.
