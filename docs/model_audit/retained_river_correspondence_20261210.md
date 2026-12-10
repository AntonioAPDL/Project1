# Retained river correspondence: offline execution

This record implements the retained-evidence portion of packages A/B in the
[common-input plan](physical_correspondence_and_input_readiness_plan_20261210.md).
It uses no forecast scores, makes no network request, selects no replacement
river cell, and changes no model or article input. The separate, bounded
gauge-basin diagnostic is described below; its provider response must be
interpreted independently of the request parameters.

## Actual completed audit

The executable is
[`audit_retained_river_correspondence.py`](../../scripts/audit_retained_river_correspondence.py).
The retained output directory is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/atlas/
```

It contains `audit.json`, all **81** cells in `candidates.csv`, the compact
geographic diagram `atlas.svg`, and a source-bound `manifest.json`.
The three payloads total **102,118 bytes**; the manifest also fits within the
**128 KiB combined allocation**. Native data and geometry remain in their
original locations and are referenced by size and SHA-256 rather than copied.

The status is
`OFFLINE_ATLAS_VERIFIED_PHYSICAL_CORRESPONDENCE_HELD`.
Numerical/geometry consistency and physical source acceptance remain separate.

| Check | Actual result | Consequence |
|---|---|---|
| Nominal GloFAS grid join | Full retained latitude/longitude vectors replay their explicit floating-point construction bounds; area/LDD canonical indices agree | Join by verified nominal indices, preserving unequal native coordinates |
| Original fields | All 81 upstream-area values replay their original big-endian float32 bytes; all original LDD integers and zero masking agree | No new native request or whole-file decode; retained regional bytes are replayed |
| Masks | 49 valid cells and 32 native missing cells; upstream-area and LDD masks coincide | Native zero remains unresolved missing support |
| Initial 3×3 screening | Nine cells, seven with native support | Every candidate retained, including exclusions |
| Gauge/reach anchor | Only cell `(4,4)`, 37.05° N, 122.05° W, contains the gauge and intersects the retained gauge-linked reach | This is geographic support, not catchment identity |
| Expanded retained context | Four additional basin-intersection cells occur outside the initial 3×3 | Expansion is physically motivated, with no acquisition or score comparison |
| Directed routing | No cycle or decrease in upstream area along a known valid downstream edge | Scoped topology consistency passes |
| Gauge basin context | Valid polygon, one component, about 274.921 km² | Still unsplit whole-local-catchment context |
| Boundary diagnostics | Whole-local removal has two components; local replacement has three | Neither becomes an independently qualified gauge-specific basin |
| NWM geometry | Retained v3 pair and gauge linkage replay consistently | Does not establish v2.0/v2.1 production correspondence or scalar archive attribution |

The contextual basin reaches **37.260315402° N**, beyond the initial 3×3
northern edge at 37.2° N. This independently justifies inspecting the already
retained 9×9 atlas. Every cell has an explicit reason: native missing, gauge
reach anchor in its footprint, contextual basin overlap only, or outside the
retained gauge-basin/reach context. None is ranked or selected using area or
forecast performance.

## What the three most relevant cells establish

Indices here are zero-based in the retained 9×9 matrix; the CSV also includes
native global row/column indices.

| Cell | Native upstream area | Known contributors | Downstream interpretation | Physical interpretation |
|---|---:|---|---|---|
| Frozen `(4,4)`: 37.05, −122.05 | 98.720064 km² | `(4,4)` | Routes south into `(5,4)`, then native pit code 5 | Gauge/reach anchor intersects its footprint, but area is about 36% of rounded gauge-area context |
| West `(4,3)`: 37.05, −122.15 | 295.902144 km² | `(3,3)`, `(3,4)`, `(4,3)` | Native pit code 5 | Closer area alone does not establish the gauge's river; retained gauge reach does not intersect this footprint |
| South `(5,4)`: 36.95, −122.05 | 197.567104 km² | `(4,4)`, `(5,4)` | Native pit code 5 | Outside retained gauge-basin/reach context; not a replacement chosen by routing continuity |

All three have unresolved missing cells adjacent to their known contributor
sets. The known contributor graph is therefore incomplete under the existing
conservative mask policy. A pit code by itself does not identify an ocean outlet,
coastal mask or the named real-world river. Pixel footprint, accumulated model
area and physical gauge-basin area are distinct quantities.

The west cell is approximately **6.93 km** from the gauge, while the frozen
centre is approximately **2.09 km** away. Neither distance closes the physical
question. The retained gauge-linked NWM line is only about **671 m** long; it is
an outlet anchor, not a recovered whole upstream mainstem.

A further read-only geometric calculation unions the nominal footprints of
each cell's **known** contributors and compares that union with the unsplit
basin context, using the same gauge-centred LAEA projection as the audit:

| Candidate | Known grid-support union | Overlap with basin context | Context outside known union | Known union outside context |
|---|---:|---:|---:|---:|
| Frozen `(4,4)` | 98.719 km² | 49.085 km² | 225.836 km² | 49.634 km² |
| West `(4,3)` | 295.901 km² | 178.647 km² | 96.274 km² | 117.254 km² |
| South `(5,4)` | 197.566 km² | 49.085 km² | 225.836 km² | 148.481 km² |

These are screening quantities, **not recovered physical catchments**. The
contributor graph and gauge boundary remain unqualified. They show why close
total areas alone cannot identify the correct river support: the west union
has substantial omitted and additional geographic context despite its closer
total area. Reproduce from `audit.json` by taking each listed contributor's
`[longitude±0.05, latitude±0.05]` box, projecting with the stated LAEA definition,
applying `unary_union`, and computing intersection and the two directional
differences with the unchanged contextual polygon. No new runtime artifact or
frozen source was changed for this read-only calculation.

The next smallest useful evidence is therefore:

1. An independently qualified gauge-position-specific upstream basin together
   with its channel/outlet association. Compare it with the retained unsplit
   context, without silently repairing or substituting disconnected polygons.
2. A pre-v4 model river/channel or subcatchment correspondence and documented
   meaning of missing LDD support. This must connect the actual routed support
   to the gauge mainstem; another nearby scalar area is insufficient.
3. For NWM, native v2.0/v2.1 RouteLink or gauge-crosswalk records for both
   17682474 and 17684066, including downstream links and upstream areas, plus
   provenance identifying the scalar archive's actual selected `feature_id`.

There is no evidence-based reason to repeat the already captured GloFAS
attachment or to download a national NWM parameter archive at this stage.

## Gauge-basin diagnostic: separate bounded packet

[`qualify_gauge_basin_geometry.py`](../../scripts/qualify_gauge_basin_geometry.py)
prepares a separate source-bound packet for exactly one current official NLDI
GET with `simplified=false` and `splitCatchment=true`, using the gauge's explicit
identifier. Its limits are one attempt, 1 MiB response-wire body, 16 KiB headers,
120 seconds, and 512 KiB retained output. It shares the existing packet lock and
the prospective resource guard; it cannot reset old requests or launch fitting.

The packet reuses the already qualified USGS finite wire reader with a strict
new-host/path adapter. It does not follow redirects, paginate or retry. It
settles conservative uncertain-byte exposure on interrupted responses. Complete
bounded non-200 responses are retained before scientific interpretation.

The complete response is saved losslessly as gzip **before** status, JSON or
geometry interpretation when it fits the 448 KiB native-evidence allowance.
An unexpected body whose gzip exceeds that allowance is held with its full
body hash and a bounded prefix; it is explicitly unavailable for scientific
use. This preserves the combined 512 KiB ceiling without claiming that every
arbitrary 1 MiB response is compressible.

The assessment records polygon validity, component count, area, gauge-to-boundary
distance, containment, and geometric additions/removals relative to the unsplit
context. It does not infer that the API honored the requested split simply
because the URL contains `splitCatchment=true`, or infer historical numerical
editions/publication from a current geometry response. Root must bind the
exact plan/source/limits/output and an aware expiry before the one GET.

### Actual single-request result and independent replay

The authorized request finished at **13:39:09 Pacific on December 10, 2026**
(21:39:09 UTC). It returned **HTTP 502**, with a complete **190-byte native
problem response**, not a polygon. The response reports `upstream_status=400`
and an upstream process error: `'NoneType' object has no attribute 'lower'`.
This identifies the provider's failed process response; it does not establish
which request parameter or upstream implementation caused the failure.

Subsequent primary-source investigation found a reproducible explanation: the
reviewed NLDI wrapper omits the required `simplified` input in its internal
split-catchment POST, while the official Flowtools processor converts that
missing input with `strtobool`, reproducing the exact error. The actual deployed
revision remains unverified. Because the retained December 8 direct POST already
included that input and returned only local geometry at the raw station point,
the next justified diagnostic is a **separate current hydrolocation GET** to
obtain the provider's flow-snapped point and verify its gauge network link.
The [source diagnosis and finite diagnostic plan](gauge_hydrolocation_diagnostic_plan_20261210.md)
preserves every previous allowance and requires a new reviewed authority; it
does not execute or authorize a subsequent split POST.

The scientific result is **HOLD**. The one-attempt allowance is spent; no
automatic retry, alternate endpoint, modified query or later geometry request
was issued. No gauge-specific split basin is qualified. The unsplit context
and previous failures remain unchanged.

Independent, read-only replay verified every plan/authority/source binding,
the single durable request and settlement, all charge fragments, complete
gzip retention and bounded decompression. Actual costs are **one GET, 190 body
wire bytes, 894 header bytes, zero uncertain bytes**. The complete geography
packet occupies **8,148 bytes** within its 512 KiB allocation. The gzip is
171 bytes. The replay itself made no network request and preserved all
scientific HOLD flags.

| Evidence | SHA-256 |
|---|---|
| `geography/receipt.json` | `8ee34422941545706dfb43a3c16f35378e956801e1c094219d83dc2fa82ea532` |
| `geography/requests.jsonl` | `c1ef090ee2cae561946df82dbc9b509d809a7cce5c67acbd30634916c9b20b4b` |
| `geography/response.json.gz` | `daaac7de5fd05fec3531dd8437554a95b041fe34eee3439324f0c6d71635f55e` |
| Decompressed native problem body | `f865a5e9bd922b876410740c4cacce46354eccfe8100ba15d38f32c5ac7c8e63` |

Reproduce the independent replay below from the worktree. It deliberately does
not call the producer's scientific assessment or ledger-replay function:

```sh
python3 -B - <<'PY'
from pathlib import Path
from datetime import datetime
import gzip, hashlib, json
root = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01')
def identity(path):
    path = Path(path)
    assert path.is_file() and not path.is_symlink() and path.stat().st_size <= 131072
    raw = path.read_bytes()
    return dict(path=str(path.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
def checked(ref):
    assert identity(ref['path']) == ref
    return Path(ref['path'])
receipt = json.loads((root/'geography/receipt.json').read_bytes())
authority = json.loads(checked(receipt['authorization']).read_bytes())
plan = json.loads(checked(receipt['plan']).read_bytes())
assert authority['plan'] == receipt['plan']
assert authority['limits'] == receipt['limits'] == plan['limits']
assert authority['source_bindings'] == plan['source_bindings']
for ref in authority['source_bindings']: checked(ref)
assert authority['root_review_approved'] and authority['output'] == str(root/'geography')
assert datetime.fromisoformat(receipt['started_utc']) < datetime.fromisoformat(authority['expires_utc'])
ledger = checked(receipt['accounting']['ledger']).read_bytes()
assert ledger.endswith(b'\n') and len(ledger) <= 65536
rows = [json.loads(line) for line in ledger.splitlines()]
requests = [row for row in rows if row['event'] == 'request']
settlements = [row for row in rows if row['event'] == 'request_settled']
headers = [row for row in rows if row['event'] == 'response_headers']
assert len(requests) == len(settlements) == len(headers) == 1
assert requests[0]['method'] == 'GET' and requests[0]['url'] == plan['url']
assert requests[0]['body_wire_reservation'] == 1048576 and requests[0]['header_reservation'] == 16384
assert headers[0]['status'] == receipt['response_status'] == 502
charges = {part: sum(row['observed_bytes']+row['uncertain_bytes'] for row in rows
    if row['event'] == 'wire_charge' and row['part'] == part) for part in ('body','header')}
uncertain = {part: sum(row['uncertain_bytes'] for row in rows
    if row['event'] == 'wire_charge' and row['part'] == part) for part in ('body','header')}
costs = dict(attempts=1, body=charges['body'], header=charges['header'],
    uncertain_body=uncertain['body'], uncertain_header=uncertain['header'])
assert costs == receipt['costs'] == receipt['accounting']['costs']
settlement = settlements[0]
assert settlement['cumulative_body_wire_bytes'] == costs['body']
assert settlement['cumulative_header_bytes'] == costs['header']
assert settlement['uncertain_body_bytes'] == costs['uncertain_body']
assert settlement['uncertain_header_bytes'] == costs['uncertain_header']
with gzip.open(checked(receipt['native_response']), 'rb') as handle:
    raw = handle.read(1048577)
assert len(raw) == receipt['native_body_bytes'] == costs['body'] == 190
assert hashlib.sha256(raw).hexdigest() == receipt['native_body_sha256']
assert receipt['full_native_response_retained'] and receipt['status'] == 'HOLD'
for flag in ('gauge_specific_boundary_qualified', 'historical_edition_certified',
             'historical_publication_certified', 'source_adopted', 'article_changed',
             'reference_results_modified'):
    assert receipt[flag] is False
assert receipt['model_fits_started'] == 0
print(json.dumps(dict(status='PASS_ACCOUNTING_AND_RETENTION_SCIENTIFIC_HOLD_PRESERVED',
    costs=costs, native_problem=json.loads(raw), network_requests=0), sort_keys=True))
PY
```

### Separately authorized hydrolocation: actual result

After the verification-gauge collection released the shared lock, root launched
the new one-request hydrolocation diagnostic under the separately frozen r03
resource authority. It completed at **13:56:40 Pacific on December 10, 2026**
(21:56:40 UTC), returning **HTTP 200** and a complete **726-byte native response**.
The old failed basin packet and all frozen sources/authorities remain unchanged.

| Property | Retained station reference | Current indexed hydrolocation |
|---|---:|---:|
| Longitude | −122.072464 | −122.07206598651383 |
| Latitude | 37.0443931 | 37.04449687040729 |
| COMID | 17682474 | 17682474 |
| Reachcode | 18060015000026 | 18060015000026 |
| Linear-reference measure | 10.445 | 10.869113984156387 |

The provider returned the original supplied point separately from the indexed
point. The current indexed point is **37.232990689 m** from the supplied point;
the measure differs by **0.424113984156387**. These are recorded discrepancies,
without a distance/measure threshold substituting for physical qualification.
The matching network identifiers supply the previously missing current
flow-snapped gauge association. They do not resolve the original station datum
or accuracy, historical production-network equivalence, or a drainage boundary.

Independent replay verified all eight bound source identities, the r03 resource
plan/source, exact packet authority and expiry, the original failed native body,
every durable wire-charge fragment and settlement, bounded native gzip, both
point roles/native numeric types and the station network linkage. An independent
`pyproj.Geod(ellps='WGS84')` calculation reproduced the displacement and measure
difference. It did not call the producer's assessment or ledger-replay function
and made zero network requests.

New actual costs are **one GET, 726 body wire bytes, 882 header bytes, zero
uncertain bytes**. The new packet occupies **9,944 bytes** and its native gzip
is **376 bytes**. The December 10 geography subtotal is therefore **two attempts,
916 body bytes, 1,776 header bytes**, not a reset allowance. Earlier campaigns
remain separately retained and outside that explicitly dated subtotal.

| Hydrolocation evidence | SHA-256 |
|---|---|
| `hydrolocation_r01/receipt.json` | `e966660e1c9bf93b21838d9e1a2e4a66238b6b4ba65bbc15acc5f0bc2579bd08` |
| `hydrolocation_r01/requests.jsonl` | `fc42e424bde83255ef63448cc4823230e7edda91cc8fcd77746c22bad026e8ee` |
| `hydrolocation_r01/response.json.gz` | `a50bad8de22891cda6464efc35b5600df5a68fd26641fceab9a9163db6c96f0d` |
| Decompressed native response | `a6dded37701024419d681a05ac154c7444efe53fde0d1e763886171521fdfe61` |

The next bounded proposal is now concrete: after review, submit a **separately
authorized** direct split-catchment POST with this actual indexed latitude and
longitude, `upstream=true`, and `simplified=false` as four string-valued inputs.
The receipt records that prospective payload only. **No split POST was issued
or authorized**, no basin was qualified, and all adoption, historical
edition/publication, fitting, calibration and article-change flags remain held.
Any later full `drainageBasin` must be assessed against the unchanged unsplit
context, with outlet/component/area checks; local-only output cannot stand in
for the full contributing basin.

## Verification and reproducibility

The completed targeted suite has **43 passing tests**:

```sh
/home/jaguir26/python39/bin/python3 -B -m pytest -q \
  tests/python/test_audit_retained_river_correspondence.py \
  tests/python/test_qualify_gauge_basin_geometry.py
```

The tests include hand-constructed contributors and pits, unknown mask versus
documented exclusion, boundary escape, directed cycles, changed nominal indices,
coordinate shifts exceeding derived bounds, invalid/disconnected geometries,
exclusive output and combined size limits. Actual retained replay forbids socket
connections. Transport fixtures exercise actual HTTP parsing, chunk framing,
HTTP error/redirect bodies without follow, ambiguous framing, interrupted/short
bodies, exact-attempt limits, authority/resource refusal, gzip overflow and
evidence retention before failed interpretation. A slow-connect fixture verifies
that expiry during TLS prevents the subsequent GET. Independent durable-ledger
replay checks actual charges/settlement against in-memory counters; open, partial,
changed or missing request records retain the full unresolved cap exposure.

The separate hydrolocation suite adds **27 passing tests**. The combined atlas,
basin and hydrolocation suite completed with **70 passing tests in 3.92 seconds**:

```sh
/home/jaguir26/python39/bin/python3 -B -m pytest -q \
  tests/python/test_audit_retained_river_correspondence.py \
  tests/python/test_qualify_gauge_basin_geometry.py \
  tests/python/test_qualify_gauge_hydrolocation.py
```

Actual atlas command, run only after fresh guard admission and after the prior
packet released its lock:

```sh
/home/jaguir26/python39/bin/python3 -B scripts/audit_retained_river_correspondence.py \
  --output-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/atlas
```

An earlier launch could not acquire the existing shared lock and wrote no output.
The successful launch preserved the old authorities and all native evidence.
The output is exclusive and cannot be overwritten: subsequent verification
replays `audit()` or the offline tests rather than repeating collection or
creating an unbudgeted output alias. The JSON binds the actual retained evidence
and software environment; the final manifest binds this executable and outputs.
