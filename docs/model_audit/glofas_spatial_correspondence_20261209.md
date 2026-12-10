# GloFAS fixed-cell physical correspondence: evidence and next requirements

This preparation task preserves the previously extracted GloFAS cell at
37.05° N, 122.05° W. It adds an independent geographic screening of that cell;
it does not select another cell, adopt a source, fit a model or change the
manuscript. The distinction matters: a nearby grid centre and a verified
extraction establish geographic and numerical consistency, whereas a routed
discharge represents the upstream model catchment associated with that centre.

## Refined plan and evidence hierarchy

1. Reuse the completed 51-origin numerical audit and its two native-proof
   cohorts. Verify their identities before reading small extraction/header
   metadata. Do not repeat GRIB decoding, scan the discharge arrays or unpickle
   the old coordinate archive.
2. Recompute each forecast's fixed-cell coordinate from its retained native
   scan direction, resolution and cropped indices. Compare physical coordinates
   with the two historical extraction metadata files. Cropped indices are
   meaningful only within their own cropped grid.
3. Reuse retained official USGS site coordinates and the unsplit basin context,
   together with both previously retained outlet-local boundary sensitivity
   cases. Quantify geographic overlap without treating these approximate
   boundaries or the GloFAS pixel footprint as a model upstream catchment.
4. Record separate outcomes for numerical mapping, geographic support, upstream
   drainage area, river routing, numerical edition and publication availability.
   Missing routing evidence keeps physical correspondence unresolved.
5. Prepare the exact remaining static-map requirements. A later acquisition
   requires its own finite resource accounting and capture qualification.

This improves the initial distance-only investigation by using already retained
basin geometry and native grid metadata. It avoids score-based spatial selection
and unnecessary native-data retrieval while the existing collections continue.

## Results from retained evidence

| Criterion | Result | Interpretation |
| --- | --- | --- |
| All 51 forecasts | Same 0.1° cell and native index/coordinate mapping verified through retained independent proofs | Numerical mapping passes; 72,828 member-days are reused, not decoded again |
| Declared operational versions | v2.2: 9 origins; v3.1: 10; v3.2: 27; v3.3: 3; v3.4: 2 | Declared chronology is distinct from exact native numerical-edition evidence |
| Historical extraction metadata | v2.1 and v3.1 both identify 37.05° N, 122.05° W | Coordinate agreement passes; historical native grids are not decoded again |
| Gauge and fixed cell | Gauge lies within the nominal 0.1° footprint; the cell centre is inside all three contextual basin variants | Stable geographic support, not a routed channel certificate |
| Contextual basin and pixel areas | About 274.921 km² and 98.719 km², respectively | Approximate geometry only; pixel area is not upstream drainage area |
| Geographic intersection | About 49.085 km²: 17.854% of the contextual basin and 49.722% of the nominal footprint | Measures local geometric overlap, not the fraction of contributing discharge |
| Outlet-local sensitivity | Contextual basin overlap ranges from 17.759% to 17.854%; fixed centre remains inside | Local boundary uncertainty does not change this geographic screening result |
| Routed catchment and area ratio | Unknown | No qualified GloFAS upstream-area/LDD map or independent channel correspondence is included in the reviewed evidence |
| Source adoption | Held | Spatial, numerical-edition and publication requirements remain separate |

The original spherical great-circle distance is about 2.089 km. The new report
also computes the WGS84 ellipsoidal distance; these are different distance
conventions rather than competing cell selections. The historical metadata's
indices (3, 3) and forecast cropped indices (19, 10) identify the same physical
cell on different cropped grids.

The unsplit USGS geometry is an upstream screening context rather than an exact
gauge-specific full delineation. The whole-local-catchment removal and disconnected
local replacement are sensitivity cases, not recovered authoritative boundaries.
All three retain that limitation. LAEA calculations use straight projected
polygon edges, so the reported geographic footprint and overlap areas are
approximations. They are not production weights or a drainage-area certificate.

Current [official USGS station metadata](https://waterdata.usgs.gov/monitoring-location/USGS-11160500/)
report 106 square miles, about 274.539 km², and coordinate accuracy of ±5 arcseconds.
The contextual basin area is about 0.139% larger than that rounded published area.
This supports its geographic scale; it does not recover an exact boundary.
These are browser-reviewed current metadata, kept separate from the locally
captured and historically qualified source evidence. A ratio against the GloFAS
upstream area cannot yet be calculated.

## Scientific basis and remaining work

The official [CEMS station-mapping guidance](https://confluence.ecmwf.int/spaces/CEMS/pages/242067529/Mapping+locations+onto+CEMS-Flood+river+networks)
calls for checking station metadata, the model river channel and upstream area.
It identifies small catchments as a potential difficulty. Thus coordinate
proximity alone cannot close this requirement. The current task uses geometry
without comparing forecast scores or changing the fixed cell.

The official [auxiliary-data documentation](https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary+Data)
identifies `glofas_upArea.nc` and `ldd_glofas.nc` for forecasts before 26 July 2023,
covering versions 1.0–3.4. Their advertised full sizes are about 21.6 MB and 5 MB.
The upstream-area variable is expressed in square metres and includes the
associated pixel. The separate v4 maps are inappropriate for this study's
forecast origins. These pages were reviewed on 10 December 2026 UTC; their
current version associations do not establish historical publication or prove
the exact numerical edition of our native discharge fields.

Next, qualify these pre-v4 static products with bounded metadata/range or subset
retrievals when supported. Establish units, fill values, coordinate conventions,
scan directions, numerical identity and provenance before reading the frozen
cell and its finite local routing context. Obtain official gauge drainage-area
metadata and an independent river-network overlay. Compare the model upstream
area with the gauge's area, identify the main channel and tributaries, and verify
LDD connectivity. A model basin that differs from the gauge basin must be
reported explicitly; any proposed spatial change would be a separate decision.
Do not select a replacement using the evaluation-window forecast performance.

A suitable first acquisition would capture attachment metadata and only the
frozen cell's upstream area and LDD code. The documented old map dimensions are
1,500 latitude by 3,600 longitude points; upstream area is float32 in square
metres and LDD is uint8. The NetCDF container and HTTP range support remain
unverified. A future pilot should resolve actual attachment URLs from the
official page, inspect a bounded header, require a genuine `206 Content-Range`
response and consistent object identity, and then calculate exact byte offsets
only if the format supports them. A classic NetCDF header may permit this
directly; HDF5 requires bounded chunk metadata or a supported remote subset.
An ignored range, unknown compression, changing object or oversized response
must end the pilot without a whole-file fallback. This is a proposed acquisition,
not an authorized native request in the present task. Full regional routing
would follow a successful, separately accounted fixed-cell pilot.

## Reproduction and verification

Run from the repository with the existing geometry-capable Python environment:

```sh
/home/jaguir26/python39/bin/python3 -B -m pytest -q tests/python/test_audit_glofas_spatial_correspondence.py
/home/jaguir26/python39/bin/python3 -B scripts/audit_glofas_spatial_correspondence.py --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_correspondence_20261209_r01/glofas_spatial.NEW.json
```

Choose a new output filename: existing outputs cannot be replaced. The verifier
limits each metadata read to 2 MiB and its report to 128 KiB. Runtime output for
this task stays below the assigned 512 KiB allocation. Source inputs are retained
in their existing locations and referenced by SHA-256, not copied.

The fixtures cover wrong cells or gauge targets, longitude conventions, changed
native scan directions/resolution/indices, cropped-grid equivalence, incomplete
or duplicate origin proofs, unsupported versions, changed evidence hashes,
invalid geometries, spatial non-overlap and attempts to turn approximate geometry
into an exact boundary. They also verify finite, exclusive output writing.
The verifier has no HTTP or model-fitting entry point. Execution identities and
test results are retained in the runtime `glofas_` records.
