# Scoped physical decisions supporting the existing source register

These decisions follow the [indexed basin investigation](indexed_gauge_basin_execution_20261210.md)
and reuse the existing 22-group source/cohort register. They resolve two
specific interpretive questions without changing its numerical-edition or
historical-publication requirements. Earlier reports remain immutable records
of their original scope.

## Retain the fixed GloFAS geographic preparation candidate

Retain **37.05°, −122.05°** as the fixed geographic candidate for preparation.
Its native footprint contains the gauge and uniquely intersects the retained
gauge-linked 671 m channel segment among the 81 inspected cells. This supports
the pre-existing geographic rule. It does not prove that the native GloFAS
channel is the same mainstem: the short NHD segment and model routing are
different evidence.

The accepted current basin is 274.895086 km², while the retained cell's native
upstream area is 98.720064 km², a −64.09% discrepancy. Preserve a drainage-
representativeness flag. The west cell's closer area does not determine its
river identity; its known routed footprint union also includes substantial
area outside the observed basin. Neither a new cell nor new weights are
adopted.

Exact equality between the observed and modelled contributing polygons is
**not a necessary condition for this statistical correction model**. It can
use a geographically specified hydrological predictor with systematic
discrepancies. That is a methodological interpretation, not a claim that
correction will necessarily recover useful forecast skill. Eligible historical
diagnostics and the subsequent independent forecasting assessment determine
the predictor's empirical usefulness.

ECMWF's [mapping guidance](https://confluence.ecmwf.int/spaces/CEMS/pages/242067529/Mapping%2Blocations%2Bonto%2BCEMS-Flood%2Briver%2Bnetworks)
calls for joint consideration of channel geography, upstream area and historical
hydrographs. It notes that basins of a few hundred square kilometres can be
poorly represented. This supports recording the discrepancy and investigating
gross channel/timing incompatibility; it does not justify declaring either
candidate an exact hydrological match. Later hydrograph diagnostics must use
eligible training-only observations rather than select a cell from assessment
scores.

The separate [auxiliary-data documentation](https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary%2BData)
describes the pre-v4 family of static maps. Exact production-map applicability,
historical source editions and publication evidence remain independent claims.
The new disposition accepts the preparation candidate, closes the unnecessary
exact-catchment-equality requirement, and leaves those real unknowns explicit.

## Support the documented CFS soil quantity at product level

The actual retained early and modern diagnostic messages both identify NCEP
SOILW `(discipline 2, category 0, parameter 192)`, proportion, native 0–0.1 m,
instantaneous +6 h. The early message retains process 82; the modern one retains
197. Neither broad process identifier is silently converted into a unique
software-edition certificate.

The [NCEP SOILW table](https://www.nco.ncep.noaa.gov/pmb/docs/grib2/grib2_doc/grib2_table4-2-2-0.shtml)
identifies volumetric soil moisture; the [separate SOILL table](https://www.nco.ncep.noaa.gov/pmb/docs/grib2/grib2_doc/grib2_table4-2-2-3.shtml)
identifies liquid-only moisture. The [Noah guide](https://www.emc.ncep.noaa.gov/mmb/gcp/noahlsm/Noah_LSM_USERGUIDE_2.7.1.htm)
distinguishes total SMC from unfrozen SH2O. The previously retained, pinned NOAA
exporter and converter separately map SMC and liquid water to SOILW and SOILL.
Together these support the documented product-level interpretation as total
volumetric soil water in the stated native layer.

This is explicitly a **supported product interpretation**, including the early
diagnostic, rather than proof of the deployed executable or exact parent
conversion history. Ordinary physical interpretation does not inherently
require recovering an old deployed binary. The exact early/modern parent
export lineage, numerical editions, revisions and publication eligibility
remain unresolved. No archive-stability assumption is introduced.

The supporting claim binds both actual selected-message hashes and their
complete retained GRIB bytes, immutable inspection, and pinned source anchors.
It does not promote every historical message or the unsampled C2 transition.
The existing C1/C3 soil cells receive a linked supporting claim; their original
register statuses are preserved.

## Reproduction and scope

`scripts/record_scoped_physical_claims.py` produces two exclusive, compact
supporting records without editing the old register:

- `geography/glofas_fixed_candidate.scoped_claim.r01.json`;
- `control/cfs_soil_quantity.scoped_claim.r01.json`.

Both live under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_shared_release_20261210_r01/`.
The geographic record uses the existing geography allocation; the soil claim
uses the control allocation. The records bind the existing 22 groups and 408
criterion instances and do not create another readiness framework. Reproduce
them into new names; the original source evidence and decisions remain intact.

Both scoped records were written successfully: the geographic claim is 5,514
bytes and the soil claim is 7,532 bytes. Geography retention after this addition
is 78,300 logical bytes of its 2 MiB allocation. **16 offline tests passed**;
the existing register and all earlier evidence remained unchanged.

Offline tests check the fixed candidate and unique footprint evidence, reject
liquid/depth/unit/operator/table substitutions, bind decoded headers to complete
native message identities, reject malformed GRIB framing, and ensure that
edition/publication or adoption claims are not promoted. No scientific request,
model fit, article change or source adoption is authorized by these decisions.
