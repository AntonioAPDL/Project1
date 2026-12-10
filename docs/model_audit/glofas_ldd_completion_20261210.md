# Finite GloFAS LDD completion and fixed-cell interpretation

The coherent-response packet preserved a useful numerical result: the fixed
37.05 degrees N, 122.05 degrees W point has native upstream area
**98.720064 square kilometres**, independently decoded with SciPy. Its 9-by-9
region and full coordinate-vector hashes are retained. The packet then stopped
on the LDD attachment metadata's pagination link. Its actual four cumulative
attempts charged 21,646,195 body bytes and 3,516 header bytes, with no uncertainty.
No LDD body was retrieved. The original receipt remains unchanged, SHA-256
`1dc632f79c12499084728039c3f20214ab357c63dd92c71f70b0a225b6328913`.

## Explicitly revised finite packet

`complete_glofas_ldd_qualification.py` performs at most two new requests:

1. GET the same fixed ECMWF attachment listing with **limit=2**, a genuinely new
   exact URL. No previous metadata URL is retried and no next-page link is
   followed. The response must establish one complete result, no pagination,
   and the same attachment ID 304227214, version 1, versioned download URL and
   fileSize 5,451,169 as the retained limit=1 response. Multiple attachments,
   pagination, a changed file or an ambiguous selector close the packet with HOLD.
2. GET that exact versioned LDD object once as a complete uncompressed HTTP
   response. Retain its whole-body SHA-256 and only compact scientific evidence,
   never the complete native file.

The new maximum is **six cumulative attempts**, carrying the previous four.
The existing **32 MiB body and 80 KiB header** ceilings remain unchanged. New
responses can add at most 8 KiB metadata plus 5,451,169 native body bytes and
32 KiB headers. The new runtime retains at most 128 KiB, uses one worker, and has
300 seconds plus 15-second external cleanup. No allowance is reset. Root must
provide the exact source-bound, expiring authority, a resource preflight and the
network token. Root serializes its new packets externally; this packet holds
its own new output-local lock throughout execution and consumes a permanent
single-use marker before egress. It leaves the old capture lock free so that
the bridge can independently verify the earlier capture has settled.

The qualified coherent transport is reused with one checked AST substitution of
its metadata URL guard, in a private namespace. All status, framing, length,
body-hash, deadline, unbuffered-read and uncertainty rules remain unchanged;
existing module globals and running collectors are untouched. New durable
reservations precede egress. A failed reservation write cannot invent a new
attempt; interrupted recorded requests retain their full reservations. The
independent ledger replay enforces the revised cumulative six-attempt ceiling.

## Native interpretation and limitations

The qualified CDF1/CDF2 reader and independent SciPy decoder, or the explicitly
qualified netCDF4/HDF5 interface pair described below, verify the fixed LDD cell
and 81 regional values. Complete coordinate vectors are checked
before normalized north-to-south, west-to-east regional extraction. LDD and
retained upstream-area region coordinates must agree within their native
floating-point precision. The previously qualified PCRaster graph checker
rejects cycles and malformed codes; missing potential contributors or a reached
boundary leaves routing incomplete. There is no new neighboring-cell search.

CDF5, excessive native headers and unknown layouts remain explicit HOLDs.
The actual container is not known before capture, so this finite packet does
not promise completed routing. An unsupported body leaves a whole-entity hash
and a compact diagnostic prefix; no unqualified decoder or repeat is authorized.
No part of the 21.6 MB upstream-area object is downloaded again.

### Explicit netCDF4/HDF5 qualification before the new capture

The standard interpreter used by the successful upstream-area packet is
`/home/jaguir26/python39/bin/python3.9`. It provides h5py 3.14.0 with HDF5 1.14.6,
netCDF4 1.7.2 with netCDF-C 4.9.4-development and HDF5 1.14.2, NumPy 2.0.2 and
SciPy 1.13.1. The original GEFS virtual environment lacks both HDF5 readers; it
is not modified. The new plan binds the actual interpreter, versions and
package entry-point identities. These are distinct reading interfaces, with
their dimension interpretations and scalar values cross-checked; this does not
claim independence of every underlying HDF5 library algorithm.

For a netCDF4/HDF5 body, h5py reads the original memory view and netCDF-C opens
that same entity in memory. Both verify complete 1,500-by-3,600 coordinate
support and the fixed 9-by-9 subset without loading the global LDD field.
Explicit dimension scales, coordinate units, float32/float64 precision,
monotonic spacing, integer LDD codes and declared missing values are checked.
Packing must be the identity. External or virtual storage, indirect coordinate
or field links, unknown compression filters, and compressed chunks exceeding
8 MiB are refused before the selected values are read. Standard deflate,
shuffle and checksum filters are permitted. Missing central values, code
cycles, malformed codes and incomplete contributor support retain their
separate failure rules.

HDF5 compression prevents treating selected decoded values as file offsets.
The retained evidence is therefore a 64-byte original signature and an
explicitly labelled decoded subset with full coordinate-vector hashes,
coordinate cuts, original numeric dtype and missing-value codes. The complete
entity SHA-256 binds it to the captured response. No compressed native-byte
offset claim is made. The prior CDF-only policy and HOLD remain unchanged;
this is a new, tested policy in a separately authorized packet.

A fresh process loaded both interfaces and decoded an uncompressed synthetic
global LDD of 5,427,666 bytes, checking all coordinates and 81 selected values.
Its isolated measured peak RSS was **66,482,176 bytes**, and retained evidence
was 1,824 bytes. Integration measurements also include the actual shared guard:
the frozen original resource helper's deep snapshot alone reached 142,233,600
bytes in root's process; a fresh combined snapshot, imports and global HDF5
decode reached **139,034,624 bytes**. The different high-water marks reflect
separate process runs. A separate compressed global-byte-chunk decoder reached
71,053,312 bytes. Accordingly root explicitly set the new packet's observed
peak threshold to **256 MiB**, rather than carrying the isolated 128 MiB
estimate into the combined worker. This revises only this new packet before
capture; neither the old packet nor its working-buffer policy is changed.
The worker checks its
OS high-water RSS before each request, around decoding and before its receipt;
an exceedance stops further requests and makes the receipt HOLD. Root samples
RSS separately during finite-worker supervision. These checks certify the
observed high-water mark at check time; they are not OS allocation prevention.
The receipt records the observed peak. This does not
change the earlier packet's working-buffer bound. Synthetic fixtures exercise
both latitude directions, reversed field axes and longitude conventions,
corrupt containers, scientific attribute errors and oversized compressed
chunks. No live source was acquired to qualify this policy.

The earlier USGS web metadata reported a rounded 106 square miles, approximately
274.539 square kilometres. The fixed native upstream area is approximately
**36% of that gauge-area context**. This is a substantive support discrepancy
requiring routed-catchment interpretation. It is not automatically a rejection
or proof that another cell is correct. The gauge metadata's historical edition
and availability remain unestablished; area construction, tributaries and
channel alignment need separate review. No arbitrary percentage cutoff selects
or accepts a cell.

Numerical extraction, graph closure, physical correspondence, historical edition
and publication availability remain separate results. A closed packet or graph
never adopts a source, changes article inputs, fits a model or replaces reference
results. The current article and original captures remain preserved.

## Verification

The isolated fixtures cover exact inherited costs and four distinct old request
keys, unique limit=2 metadata, changes of version/ID/length/host, pagination,
private transport adaptation, fragmented reads, no retries, cumulative exposure,
failed reservations, delayed guards, independently decoded CDF2/float32 fields,
unsupported formats, independent HDF5 decoding and the complete packet's
success/HOLD branches. Complete
execution fixtures confirm at most two new requests, bounded receipts, new own
lock release, preservation of the old lock's availability, no full native file
and unchanged source-adoption flags.

```sh
python3 -B -m pytest -q tests/python/test_complete_glofas_ldd_qualification.py
```

The current isolated suite contains 42 passing cases. The callable API is
`plan()` and `execute(plan_path, authorization_path, guard, transport=None)`.
Root creates the exact output directory and a JSON authorization with kind
`glofas_ldd_completion_authorization_v1`, `root_review_approved: true`, exact
plan identity, `sources`, `limits`, `output`, and an aware `expires_utc`.
The guard accepts `incoming=` equal to remaining own retention, with shared
producer reservations handled by the root bridge. No native HTTP is authorized
by this document alone. A nonzero worker exit or absent final receipt is HOLD;
durable recorded reservations must still be reconciled before any continuation.
