# Targeted historical NWM metadata: verified options

**Research only, December 10, 2026.** This review uses primary provider
documentation, the original authors' published metadata/extraction code, and
bounded repository metadata. No new scientific dataset, RouteLink array,
national archive, pickle or feather file was downloaded or read. No provider
message was sent. Browser-reviewed pages below are leads, not new campaign
capture receipts or historical numerical-edition certificates.

## Recommendation

The strongest small next candidate is the **published October 2021 NWM v2.1.6
gage crosswalk**, followed by native production records for both candidate
reaches. A genuine OPeNDAP RouteLink service also exists, but its presently
identified dataset has unresolved version attribution. None yet closes all
physical, edition and publication requirements for the six v2.0 and 45 v2.1
study origins. Downloading the 4.49 GB parameter archive is unnecessary for
this first inquiry.

Keep three questions separate:

1. Which reach did the operational model associate with USGS 11160500?
2. What are the channel location, downstream topology and upstream contributing
   area for 17682474 and 17684066 in each applicable production network?
3. Which native `feature_id` actually produced the existing scalar forecast
   archive? A crosswalk cannot retrospectively encode an unlabeled archive.

The retained v3 geometry establishes contextual proximity and a discrepancy,
but does not answer these historical-production questions. A matching integer
ID or array row in another edition is insufficient.

## Ranked, concrete routes

| Route | What is actually established | What it cannot yet establish | Recommended next action |
|---|---|---|---|
| Published v2.1.6 gage crosswalk, DOI `10.4211/hs.d154f19f762c4ee9b74be55f504325d3` | Published October 15, 2021; resource metadata advertises about 1.1 MB; original extractor retains nonblank gages and native attributes | Current file inventory/checksums not captured; nongaged bootstrap reach may be excluded; v2.0 and earlier v2.1 patches remain separate | Cost one bounded file-inventory/metadata capture, then the smallest CONUS CSV if its exact identity/size are qualified |
| Earlier published v2.1.6 crosswalk, DOI `10.4211/hs.7ce5f87bc1904d0c8f297389be5fa169` | Published October 14, 2021; advertised resource about 493.4 KB | Same physical limitations; resource replacement does not itself identify why content changed | Preserve as a provenance comparison candidate, not an automatic preferred older edition |
| Official NCO standalone RouteLink source identified by pinned 2021 code | Exact historical filename/path is known independently of the 4.49 GB archive | Browser could not establish present availability or original bytes | A later finite metadata/conditional-range pilot may be appropriate; no guessed-path sweep or whole-body fallback |
| HydroShare THREDDS RouteLink | OPeNDAP query form advertises variable-level and index-slice access for 2,776,738 CONUS records | Parent says copied from v2.2.0, internal attributes include a 2019 v2.1-alpha history; production v2.1 equivalence is unproved | Resolve provenance first, or explicitly capture a diagnostic subset without adopting it |
| USGS versioned network attributes | Published connectivity/area attributes incorporate NWM v2.1 modifications and document derived quantities | Blends NHDPlus/E2NHDPlus and recalculation; not an untouched operational RouteLink or v2.0 crosswalk | Use as independent physical context; seek exact records only after access/size qualification |
| USGS v2.0/v2.1 retrospective subsets | Institutional, version-labelled retrospective products and processing provenance exist | Releases explicitly state gage-to-prediction relationships were not reviewed for release | Useful native feature/location context, not a certified operational gage crosswalk |

### Published crosswalk: why it is a useful small candidate

The [published v2.1.6 resource](https://www.hydroshare.org/resource/d154f19f762c4ee9b74be55f504325d3/)
and its [earlier edition](https://www.hydroshare.org/resource/7ce5f87bc1904d0c8f297389be5fa169/)
identify the model version, publication dates and small resource sizes. Their
current metadata were inspected, not their numerical contents. The later page
also records a 2026 metadata update; do not confuse that with a demonstrated
change in published data files.

The original
[2021 CSV extractor](https://github.com/jarq6c/NWM_RouteLinks/blob/28881dfa704e51843f2f59337413a6723020100f/scripts/make_csv.py)
explicitly filters out blank `gages`, renames `link/gages/lat/lon`, preserves
global attributes in comments, and writes other native columns. This explains
the compact representation. It also means absence of 17684066 could mean
“not assigned a gage,” rather than “not present in the production network.”
The [HDF writer](https://github.com/jarq6c/NWM_RouteLinks/blob/28881dfa704e51843f2f59337413a6723020100f/scripts/make_hdf.py)
concatenates CSV tables; the CSV is preferable for transparent bounded review.

The [NOAA-OWP client implementation](https://github.com/NOAA-OWP/hydrotools/blob/b68c73bf49e6ea9512bf7b08f6fc8a874762dd98/python/nwm_client/src/hydrotools/nwm_client/NWMClientDefaults.py)
uses a RouteLink-derived `nwm_feature_id`/`usgs_site_code` crosswalk, but its
reviewed default points to a newer resource. Running today's default client
would therefore not recover the required 2021 edition automatically.

### Exact standalone source, without claiming current availability

The immutable
[October 2021 source list](https://github.com/jarq6c/NWM_RouteLinks/blob/b164c4e10b995362f596c510176d734bf7343e6c/files.txt)
identifies:

```text
https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/nwm.v2.1.6/parm/domain/RouteLink_CONUS.nc
```

The current [NCO production listing](https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/)
advertises `nwm.v3.1.7`, rather than an historical version catalog. Browser access
to the known v2.1.6 directory did not succeed; that tool failure is not a
verified HTTP 404 or proof that NOAA cannot recover it. A standalone NetCDF
object, if recovered, would require actual container/chunk and range checks;
its filename does not establish cheap random access.

For v2.0, NCAR's
[version-specific CONUS namelist](https://github.com/NCAR/wrf_hydro_nwm_public/blob/5be1e3e860a0ddd8897177414f736e2e10fb165a/src/template/examples/nwm/namelists/v2.0/medium_range/hydro.namelist)
names `DOMAIN/RouteLink_NHDPLUS.nc`. NOAA's
[parameter README](https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/README.txt)
describes that file as containing channel parameters and gage/reach definitions
for v2.0 beginning June 19, 2019, while warning that contents can differ between
versions. This establishes what to request, not which bytes are currently
behind the two aliased national archives.

### Genuine OPeNDAP, with a material provenance conflict

The [THREDDS RouteLink query form](https://thredds.hydroshare.org/thredds/dodsC/hydroshare/resources/b9d3bd7091244e8d99cbb8d6a8e1ae80/data/contents/RouteLink_CONUS.nc.html)
exposes `link`, `to`, `from`, `gages`, midpoint coordinates and channel parameters
as indexed arrays. This is a real subset-service capability, unlike an assumed
ability to read one member of a gzip tar archive. No numerical subset was
requested in this review.

The [resource's own metadata](https://www.hydroshare.org/resource/b9d3bd7091244e8d99cbb8d6a8e1ae80/)
describe a September 2022 copy from NCO's `nwm.v2.2.0` tree. Its native metadata
attribute creation to Kevin Sampson/NCAR in April 2019 and include a September
2019 `v2.1 alpha` history. These statements cannot certify production v2.1
without an institutional equivalence explanation or native-parent identity.
The [original access discussion](https://github.com/AlabamaWaterInstitute/data_access_examples/pull/9)
also distinguishes ordinary HydroShare downloads from its THREDDS service;
do not copy unbounded `fsspec` or `kerchunk` discovery into a finite packet.

For a later bounded subset, retained native extraction indices are **candidate
indices only**: v2.0 recorded 1,809,384, and v2.1 recorded 1,809,122 for reach
17682474. Verify `link[index]` before using any other field at that index.
Find 17684066 through a qualified index/crosswalk, not a guessed nearby row.
An indexed DAP array is not a server-side SQL predicate: do not assume that
`link=17682474` filters all projected arrays by value. The advertised schema
does not contain an accumulated upstream-area variable; obtain that quantity
and its derivation separately.

### Independent institutional context

The [USGS network-attribute release](https://www.usgs.gov/data/updated-conus-river-network-attributes-based-e2nhdplusv2-and-nwmv21-networks-ver-20-february)
documents NWM v2.1 connectivity modifications, a COMID join, CSV/FST/Parquet
formats, and recalculated accumulated areas. This is valuable independent
context, but a blended/recomputed network must not be relabelled as native
operational RouteLink. Filtered Parquet access also needs actual row-group and
server-range qualification; a `.parquet` suffix does not guarantee a two-row
download.

Both the [v2.0 USGS subset](https://www.usgs.gov/data/national-water-model-v20-retrospective-selected-nwis-gage-locations-1993-2018)
and [v2.1 USGS subset](https://www.usgs.gov/data/national-water-model-v21-retrospective-selected-nwis-gage-locations-1979-2020)
warn that their NWIS-to-model relationships were not reviewed for release.
They should not be cited as certified gage matching simply because USGS
published the streamflow subset.

## Finite next packet to cost before execution

1. Capture the published v2.1.6 resource's file manifest and numerical file
   checksums, extraction version and native-parent attribution. Prefer an
   explicitly named, bounded CONUS CSV to HDF5 or an archive containing all
   domains. Metadata size claims are not per-response caps; freeze the actual
   response allowance separately.
2. Inspect exactly the rows for USGS `11160500`, feature `17682474`, and feature
   `17684066`; preserve duplicates, blank gage associations and native row IDs.
   Keep gage codes as strings. Confirm the CSV comment metadata, exact version
   and coordinate definition. Do not use an HDF reader that could load an
   unexpected Python object representation.
3. If the small crosswalk identifies the gauge reach, close only that version's
   **declared mapping** criterion. Require native production patch applicability
   before covering all 45 v2.1 origins, and retain v2.0 as a separate inquiry.
4. Obtain both reaches' downstream links and the four retained intervening IDs
   17682484, 17682690, 17682692 and 17682556 from the same qualified edition.
   Do not equate a single `from` field with a complete list of tributaries.
5. Ask for a documented upstream area or compute it only from an independently
   qualified full contributing network. Finish the separate native scalar
   archive attribution using matching daily preprocessing and native IDs.

Each accepted row should bind model version/patch, applicability dates, native
file checksum, field names, row index, `link`, `to`, `gages`, midpoint
coordinates/CRS, area units/meaning, and extraction provenance. A current
successful response does not reconstruct original publication time.

## Precise recovery request, prepared but not sent

> We need a small metadata extract, not national parameter downloads, for
> USGS 11160500 (San Lorenzo River at Big Trees, California; nominal WGS84
> longitude −122.072464, latitude 37.0443931). Please provide the production
> CONUS RouteLink records for NWM v2.0 and v2.1 applicable during January 2021
> through December 2022, for links 17682474 and 17684066 and connecting links
> 17682484, 17682690, 17682692 and 17682556. Requested fields are native `link`,
> `to`, `from`, `gages`, `lat`, `lon`, coordinate definition, and any documented
> accumulated drainage area or version-matched source for that area. Please
> identify exact patch/release applicability, original file name/checksum and
> whether those rows changed between the relevant patches. A CSV or NetCDF
> subset with retained global attributes is sufficient. We also need to know
> whether the published October 2021 v2.1.6 gage crosswalk is a faithful extract
> of those production fields, and whether the September 2022 RouteLink copy
> served through HydroShare THREDDS is numerically equivalent in this local
> network despite its v2.2.0 source path and v2.1-alpha history attributes.

An explicit new instruction would be required to send this request. The
recipient and exact text should be reviewed before transmission; no new
external correspondence was authorized by this research task.

## Research reproducibility

Reviewed on December 10, 2026 using browser-accessible provider documentation
and connected GitHub read-only tools. Immutable code references are pinned in
the links above, including blob `7ae0f11885011620613028cbfd9b38a8c8892902`
for the 2021 source list and `a1f9a3c2832953c6b6127e4aec146f4657a3ca41`
for its CSV extractor. The current NCO/NOHRSC listings are mutable observations,
not archived authority. The HydroShare file-list API, old NCO directories and
USGS raw processing README could not be read through the browser tool; no
scientific conclusion depends on treating those tool failures as absence.

No tests were run for this documentation-only research, and no collection,
scientific source change or model fitting was launched.
