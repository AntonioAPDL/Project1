# NWM reach correspondence at USGS 11160500

## Decision and scope

**Retain the spatial hold.** The recovered v3 hydrofabric gives a concrete reason
to investigate the two reach selections: reach **17682474**, used for the
retrospectives, passes close to the nominal gauge coordinates, whereas the
operational bootstrap receipt identifies **17684066**, about 5.9 km away.
This preparation task changes no source, article input, result or fit.

The evidence concerns the **retained v3 geometry and retained extraction
receipts**. It does not certify the v2.0/v2.1 operational networks used at the
51 study origins. Nor does a bootstrap receipt prove which reach generated
every value in the scalar forecast archive: the archive does not encode that
identity. These are separate unresolved questions.

## Plan and execution

The independent investigation was deliberately limited to:

1. Bind the fixed gauge/reach configuration, selection code, small existing
   extraction receipts and previous 51-origin numerical audit.
2. Query the local v3 FileGDB through its spatial index in a fixed 0.2° × 0.2°
   window centred on the gauge. Read at most 501 records per layer and refuse
   more than 500; require both declared IDs, unique `ID` values, valid geometry
   and at most 50,000 vertices. Do not broaden a failed spatial search.
3. Compute distances in EPSG:5070, treating the native geometry as NAD83
   EPSG:4269 and gauge coordinates as WGS84 EPSG:4326; use explicit longitude,
   latitude axis order throughout. Check lines and catchments independently.
4. Replay the retained centroid selection, inspect local endpoint connectivity,
   and keep local area, upstream drainage area and flow direction distinct.
5. Refuse changed evidence, changed bounds, enlarged authority or overwritten
   output. Store compact geometry and an audit report; perform no HTTP request,
   pickle loading, archive rescan, adoption or model fitting.

An exploratory attribute-only national query was stopped when it did not use
an explicit spatial restriction. The completed implementation uses the indexed
bounding-box query exclusively. The exploratory result was not used as evidence.
The first implementation run (`nwm_plan.r01.json`) was followed by stricter
configuration/code-closure checks. The final run below uses a frozen copy of the
qualified implementation; the earlier artifacts remain as superseded evidence.

## Findings

The fixed indexed window returned **165 reaches and 174 catchments** in less
than two seconds in the initial scoped probe. Actual final timing may vary.
The `ID` field is the model reach identity, separate from `OBJECTID` and the
query row index. Both selected IDs were obtained from the `ID` field.

| Quantity, evaluated at nominal gauge coordinates | Retrospective 17682474 | Operational bootstrap 17684066 |
|---|---:|---:|
| Distance to reach geometry | 36.6 m | 5,922.1 m |
| Distance to projected reach centroid | 255.8 m | 6,444.5 m |
| Gauge within associated local catchment | Yes | No |
| Distance to local catchment | 0 m | 4,729.1 m |
| Local catchment area | 0.3168 km² | 1.8639 km² |
| Upstream drainage area established | No | No |
| Reach `OBJECTID` in this retained dataset | 920433 | 920428 |

The nearest centroid among the 165 local candidates is **17682474**.
Finding this strictly closer alternative disproves the claim that 17684066 is
nearest to these gauge coordinates in the retained v3 geometry. A national
nearest-neighbour certification is unnecessary for that counterexample and
was not attempted.

The older operational JSON receipt records `feature_source=saved_data_pkl`,
ID 17684066 and centroid longitude/latitude
`(-122.03440337217393, 36.99528498056453)`. Those coordinates match the newly
queried v3 centroid exactly. The retained `forecast_download.py` uses an
explicit supplied ID first, the saved bootstrap second, and a nearest-centroid
hydrofabric calculation only if neither is available. Therefore the saved
bootstrap bypasses a new site-specific nearest-centroid calculation. This
explains the reuse mechanism, but does not establish how the old saved
selection was originally made or why it differs.

The retrospective v2.0, v2.1 and v3.0 receipts all record ID 17682474 and native
coordinates `(-122.07135009765625, 37.0467529296875)` for the same target gauge.
The v1.2 receipt records the same ID but no native coordinates. An ID occurring
in multiple releases is not, by itself, a version-specific network crosswalk.
The prior numerical audit covers **six operational v2.0 and 45 v2.1 origins**;
its completeness findings remain unchanged.

The local endpoint graph connects the two reaches through IDs 17682484,
17682690, 17682692 and 17682556. This is an **undirected local connection**, with
vertices matched after rounding to eight decimal degrees (under 1.2 mm).
It establishes neither flow direction, accumulated upstream drainage area nor
equivalence of the two observation locations. A connected river network can
contain materially different discharge locations.

The [USGS station page](https://waterdata.usgs.gov/ca/nwis/uv/?PARAmeter_cd=00065%2C00060&site_no=11160500)
reports a drainage area of **106 mi²**, about **274.54 km²**, and map-interpolated
coordinates with stated accuracy of ±5 seconds. The containment and distance
calculations use the nominal coordinates, rather than a surveyed river snap.
The small local polygon areas above are **incremental catchment areas**, not
this upstream basin area; comparing them as if they were upstream drainage
areas would be incorrect. The retained FileGDB contains only `ID` and geometric
length/area attributes, so the missing upstream areas cannot be inferred from
its attribute table.

[NOAA's NWM documentation](https://water.noaa.gov/about/nwm) describes the
separate geodatabase used to attach reach locations to channel output. That
supports using reach geometry as spatial evidence; it does not establish that
the recovered dataset is the historical geometry for every study origin.
The web sources above were consulted on December 9–10, 2026, for method and
station context, not as proof of historical data publication.

## Evidence and reproducibility

The runtime root is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_correspondence_20261209_r01
```

The final evidence consists of:

- `nwm_source.r02.py`: frozen implementation, byte-identical to the qualified
  repository script; no other large source file was copied.
- `nwm_plan.r02.json`: exact small-file identities, fixed query, limits and
  native component-stat inventory.
- `nwm_final.r02/nwm_audit.r01.json`: final version-scoped findings and
  criterion-specific limitations.
- `nwm_final.r02/nwm_pair_geometry.r01.geojson`: just the two reaches and their
  associated local catchments, in EPSG:4269.
- `nwm_tests.r03.xml`: **27 passing offline tests**.

The FileGDB has approximately 5.1 GB of retained source data. It is bound here
by a before/after inventory of component names, sizes, modification times and
inodes, together with cryptographic hashes of the extracted query content.
**This is not a full bytewise identity or original-edition certification for
the whole FileGDB.** That limitation is explicit in the report. All small
selection-code and receipt files are fully SHA-256 bound. The saved bootstrap
pickle, full scalar archive and national geometry table are never loaded by
the audit.

From a qualified environment with `pyogrio`, `geopandas`, `shapely`, `pyproj`
and `PyYAML`, reproduce the final frozen run into a **fresh** output directory:

```sh
python3 -B -m pytest -q tests/python/test_audit_nwm_reach_correspondence.py
python3 -B /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_correspondence_20261209_r01/nwm_source.r02.py \
  --plan /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_correspondence_20261209_r01/nwm_plan.r02.json \
  --output-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/source_correspondence_20261209_r01/nwm_replay.r03
```

Reproduction refuses altered bound files or altered native component stats.
A new repository checkout changes source paths, so creating a new plan is an
explicit operation with `--write-plan NEW_PLAN --repo-root CHECKOUT`, rather
than silently rebinding old evidence. Output retention is capped at 512 KiB
for this task; actual retained artifacts are substantially smaller.

## Next evidence and decision

1. Obtain **version-specific RouteLink or authoritative gauge crosswalk
   records**, for both IDs, with their native coordinates, downstream links,
   gauge identifiers and accumulated upstream drainage areas. Start with small
   targeted records or retained parameter files, not a national tar download.
   No such files were found in the scoped retained recovery inventory.
2. Establish operational extraction provenance from a native, versioned
   forecast object or a trusted extraction receipt that records `feature_id`.
   The scalar archive and bootstrap declaration alone cannot settle this.
3. If the mismatch is confirmed for the study versions, prepare a separately
   bounded correct-reach forecast recovery. Keep current archives, article
   results and version-specific historical inputs intact. Do not silently
   relabel the old scalar forecasts or use model performance to select a reach.
4. Recheck numerical and temporal support after any future replacement and
   combine spatial evidence with the independent edition/publication criteria.
   Only that complete qualification can support a new common input release.

The result is useful because it identifies a specific discrepancy and gives a
small, decisive next investigation. It does **not** authorize source adoption,
a full-history release, calibration or replacement fitting.
