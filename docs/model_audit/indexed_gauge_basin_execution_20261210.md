# Indexed gauge basin: finite acquisition and independent interpretation

This work implements Stage B1 and the retained-only part of B2 in the
[source qualification and release plan](source_qualification_to_shared_release_plan_20261210.md).
It concerns current river geometry. Historical product editions, publication
evidence and production-grid correspondence remain separate requirements.

## Why this request differs from the earlier attempts

The previous NWIS wrapper GET returned HTTP 502 with a missing-option error.
The raw station-coordinate POST returned local catchment geometry only. Those
attempts and their costs remain unchanged. The independently replayed
hydrolocation diagnostic then established the indexed point
`[-122.07206598651383, 37.04449687040729]`, COMID `17682474`, reachcode
`18060015000026`. Its 37.233 m displacement and measure difference are recorded
diagnostics, not acceptance thresholds.

The new action is one direct POST at that indexed point, using the four retained
schema inputs as strings: `lat`, `lon`, `upstream=true`, `simplified=false`.
This bypasses the broken wrapper and changes the geometric prerequisite; it
does not repeat the earlier raw-coordinate request.

The retained official schema corrects an important interpretation: a full
upstream response can contain `catchment` and `drainageBasin` without a
`splitCatchment`. The latter is optional under the service's documented output
conditions. Missing optional local split geometry must not cause a false
failure of an otherwise complete upstream response. Feature order is never
used to identify these roles.

## Bounds and preserved evidence

The dedicated packet permits one attempt, a 1 MiB response-body wire allowance,
16 KiB of HTTP headers and 120 seconds. Its local retained limit is 512 KiB
inside the new shared 2 MiB geography allocation. The complete gzip is bounded
at 416 KiB, the durable ledger at 32 KiB and the final receipt at 48 KiB. The
source and exact request are bound prospectively to a plan and authority;
existing counters, clocks and source files are preserved. The shared packet
lock prevents concurrent new acquisitions under the same preparation owner.

Redirects, retries, pagination and asynchronous follow-ups are not authorized.
Failed or partial responses are preserved before scientific interpretation.
Unsettled transport exposure retains the full reservation. Request-payload
bytes are recorded separately from measured response-body framing and headers.

Runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_shared_release_20261210_r01/`.

## Qualification and independent replay

The producer verifies unique known semantic roles, the local COMID, valid
two-dimensional polygons and upstream support outside the local catchment.
Valid multipart polygons are retained without an arbitrary component-count
rule. No polygon repair, buffer, area-matching selection or distance threshold
is applied. It reports gauge-point association, components, holes, geodesic and
gauge-centred equal-area areas, and both directional differences from the old
unsplit context.

If a local split is returned, the old unsplit-minus-local-plus-split comparison
is diagnostic because a common numerical edition is unproven. If no local
split is returned, that comparison is not evaluable; no substitute local split
is invented. A current basin does not certify historical product routing.

All 81 retained GloFAS cell footprints are compared with the new basin, preserving
native upstream areas, routing and missing cells. The frozen and west cells are
reported without automatically selecting either. Grid-footprint overlap is
not a recovered production contributing-area polygon.

The independent replay reads only immutable native responses, plan/authority,
ledger and retained atlas. It does not call the producer's assessment. It
independently recomputes durable costs, semantic roles, ring-based geodesic
areas, projected areas, point association, directional geometry differences,
optional split diagnostics and every cell overlay. Computational comparisons
use a binary64 ULP allowance, not a physical qualification threshold.

The offline tests cover full two-role responses, optional split, multipart
geometry, malformed/duplicate roles, wrong COMID/CRS/coordinate order, invalid
polygons, local-only output, framing ambiguity, truncation, retention and
resource refusal, expiry, exact request bytes, exclusivity and replay mutation.

## Execution outcome and justified offline adjustment

The exact POST settled at **22:52:03 UTC, December 10, 2026 (14:52 Pacific)**.
It returned HTTP 200 with the complete `catchment` and `drainageBasin` roles;
the optional local split was absent. The 61,553-byte native JSON is retained
losslessly in a 14,827-byte gzip. The request consumed **61,553 response-body
wire bytes and 921 header bytes**, with zero uncertain charges. Its 245-byte
outbound JSON payload is recorded separately. The unchanged December 10
geography subtotal is now three attempts, 62,469 response-body bytes and
2,697 header bytes. Earlier campaigns remain separate.

The executed producer conservatively recorded HOLD because the complete HTTP
200 response also supplied `Location` for a same-origin OGC job and
`Preference-Applied: wait`. That was not a redirect: no follow-up request was
sent. The producer and its HOLD were frozen. A separately tested, narrow
offline consumer requires the exact same-origin `/nldi/pygeoapi/jobs/<UUID>`
metadata, complete declared JSON, HTTP 200 and the full semantic payload before
reusing the pure geometry assessment. It rejects 202, redirects, foreign or
relative locations and incomplete payloads. It preserves native headers and
removes only the explicitly validated job metadata from the pure geometry
function's input. No scientific request was repeated.

The independent replay passed on the actual native response, including all
81 retained cell overlays and the durable accounting. **44 offline tests
passed**, including this HTTP interpretation, preservation of the original
HOLD, independent replay without producer assessment, and changed-output
rejection.

| Current geometry finding | Result |
|---|---:|
| Full upstream geodesic area | 274.895086 km² |
| Local catchment geodesic area | 0.319291 km² |
| Full basin outside the local catchment | 274.606086 km² |
| Polygon parts / holes | 1 / 0 |
| Indexed point covered | Yes |
| Indexed point distance inside basin boundary | 18.796 m |
| Full basin outside old unsplit context | 0.006105 km² |
| Old unsplit context outside full basin | 0.031749 km² |

The independently verified full upstream polygon is **accepted as current,
gauge-associated physical basin context**. This follows the returned COMID,
indexed gauge association, valid complete upstream geometry, point inclusion
and independent replay. Acceptance does not use an invented distance or area
threshold. The 18.796 m interior distance remains explicit, together with the
unverified native delineation resolution. Exact point-trim identity is
unproven because the optional local split and matching numerical-edition
evidence are absent. Historical production mapping and product-cell selection
remain separate requirements. This scoped acceptance is recorded in
`geography/current_basin_context.acceptance.r01.json`; it does not overwrite
any earlier strict boundary flag or producer HOLD.

## Consequences for the retained GloFAS candidates

Ten retained cell footprints intersect the accepted basin. Only the frozen
cell intersects the retained gauge-linked channel segment; that short segment
does not reconstruct the whole named mainstem. The basin area confirms a
substantial area discrepancy for the frozen cell, while area similarity alone
does not qualify the west cell.

| Retained candidate | Native upstream area | Difference from current basin | Basin outside its known contributing-cell footprints | Known footprints outside basin |
|---|---:|---:|---:|---:|
| Frozen: 37.05°, −122.05° | 98.720064 km² | −64.09% | 225.838487 km² | 49.662525 km² |
| West: 37.05°, −122.15° | 295.902144 km² | +7.64% | 96.246328 km² | 117.252614 km² |

These are **diagnostic unions of the known routed grid footprints**, not
recovered production contributing-area polygons. Both candidates have unresolved
native missing frontiers, and the exact production-map edition remains
uncertified. The west candidate improves known drainage overlap but also
includes appreciable area outside the accepted basin. Neither candidate is
selected. The next smallest useful evidence is a version-specific river or
subcatchment mapping establishing model mainstem correspondence and native
missing-mask meaning; another basin POST would not answer that question.

## Reproduction and handoff

The immutable runtime record is:

- `indexed_basin.plan.r01.json` and `indexed_basin.authorization.r01.json`;
- `geography/indexed_split_r01/receipt.json`, `requests.jsonl` and `response.json.gz`;
- `geography/indexed_split_r01/offline_qualification.r01.json`;
- `control/indexed_basin.independent_replay.r01.json`;
- `geography/current_basin_context.acceptance.r01.json`.

The source-bound implementation worktree is
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/shared_source_release_20261210`.
Preserve it while the immutable plans reference its paths. The frozen producer
is `scripts/qualify_indexed_gauge_basin.py`; independent native/geometry replay
is `scripts/replay_indexed_gauge_basin.py`. The justified HTTP adaptation and its
independent replay are in `scripts/qualify_retained_indexed_basin.py`. The scoped
context acceptance and routing-footprint diagnostics are reproducible through
`scripts/assess_current_gauge_basin_context.py`.

Recompute offline qualification and replay into **new, exclusive output names**;
do not overwrite the retained records or rerun the spent execute command. Run
`python3 -m pytest -q tests/python/test_qualify_indexed_gauge_basin.py` for the
bounded offline qualification. All new geography records occupy 72,786 logical
bytes at the recorded completion, within the prospective 2 MiB allocation.

No product cell, historical source, article result or model fit was adopted.

Primary references:

- [USGS split-process semantics](https://api.water.usgs.gov/docs/nldi-pygeoapi/splitcatchment/)
- [Official USGS client input format and geometric caveats](https://doi-usgs.github.io/hydrogeofetch/reference/get_split_catchment.html)
- The retained native process schema and indexed hydrolocation response,
  identified by exact hashes in the executed plan.
