# CFS soil export and historical-edition evidence

This review separates a field's physical interpretation from the historical eligibility of the exact archive bytes. The source-code evidence strongly supports interpreting the inspected SOILW field as **total volumetric soil water**, rather than liquid water alone. It does **not** establish the exact deployed export/conversion lineage or historical numerical edition of both NCAR parent files. Those final gates remain **UNKNOWN**. No source has been adopted and no model has been fitted.

The machine-readable [evidence inventory](cfs_soil_export_eligibility_20261208.json) contains complete paths, SHA256 digests, source line selectors, two observed native headers, and four previously captured parent-catalogue records. All direct documentation bodies and referenced native/catalogue identities were checked offline. These are evidence checks, not numerical model tests.

## What the export code establishes

The reviewed public NOAA repository is pinned to [commit a61d2c1](https://github.com/NOAA-EMC/CFSv2/commit/a61d2c1f9736511f5ff810e184fd7557fe56dfe8), dated 2020-09-03, before the modern diagnostic date. Its date is repository history, not proof of operational deployment.

| Link in the chain | Retained evidence | Finding |
|---|---|---|
| Physical model states | [CDAS surface driver, lines269–282](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/cdas_sfc_drv_20200903.response:269) | The driver distinguishes total volumetric SMC from unfrozen water and passes SMC and SLC separately. |
| Layer1 total-water export | [wrtsfc, lines303–315](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/cdas_wrtsfc_20200903.response:303) | The exported array is SMC layer1; GRIB1 table2 parameter144 is written for 0–10cm. A land bitmap is supplied. |
| Liquid-water export | [wrtsfc, lines1110–1124](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/cdas_wrtsfc_20200903.response:1110) | SLC is exported separately using GRIB1 table130 parameter160 at the same depth. |
| GRIB1→GRIB2 parameter conversion | [converter mapping, lines215 and230](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/cgrib2_params_20200903.response:215) | Table2/144 maps to GRIB2 `(2,0,192)`, SOILW. Table130/160 maps to `(2,3,192)`, SOILL. These are different fields. |
| Selected time-series name | [CDAS time-series wrapper, lines53–55](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/cdas_tser_anl_20200903.response:53) | `soilm1` selects GRIB1 parameter144, depth type112/value10. This links the monthly basename to the layer export. |
| Operational process-code convention | [CDAS POST job, lines103–105](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/cdas_post_job_20200903.response:103) | The default analysis and forecast process code is197. The CFS conversion wrapper names its dedicated CFS converter. |

These findings come from model/export/conversion code, not from a generic Noah guide or the word “soil” in a filename. Public upstream counterparts are [surface driver](https://github.com/NOAA-EMC/CFSv2/blob/a61d2c1f9736511f5ff810e184fd7557fe56dfe8/sorc/cfs_cdas_atmos_fcst.fd/sfc_drv.f), [wrtsfc](https://github.com/NOAA-EMC/CFSv2/blob/a61d2c1f9736511f5ff810e184fd7557fe56dfe8/sorc/cfs_cdas_atmos_fcst.fd/wrtsfc.f), [converter mappings](https://github.com/NOAA-EMC/CFSv2/blob/a61d2c1f9736511f5ff810e184fd7557fe56dfe8/sorc/cfs_cgrib2.fd/params.f), and [selected-series wrapper](https://github.com/NOAA-EMC/CFSv2/blob/a61d2c1f9736511f5ff810e184fd7557fe56dfe8/ush/cfs_cdas_tser_anl.sh).

The strongest remaining distinction is **code-level meaning versus exact-parent provenance**. A matching parameter number, grid, precision, process identifier and basename do not prove that a particular deployed executable and conversion configuration produced the retained parent or that NCAR's subset operation preserved every relevant source attribute.

## Comparison with the actual diagnostic headers

The bound [native inspection](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_fixed_soil_20261208_r01/fixed_probe_inspection.json) supplies the following selected messages; no new native data were requested for this review.

| Property | CFSR d093001 | CFSv2 d094001 |
|---|---|---|
| Selected valid time | 1993-01-01 06UTC | 2020-09-30 06UTC |
| Centre/subcentre | 7/0 | 7/0 |
| GRIB edition; master/local tables | 2; 2/1 | 2; 2/1 |
| Discipline/category/number | 2/0/192 | 2/0/192 |
| Layer and units | 0–0.1m; proportion | 0–0.1m; proportion |
| Operator | Instantaneous +6h | Instantaneous +6h |
| Generating process identifier | 82 | 197 |
| Native global Gaussian grid | 1152×576, N288 | 1760×880, N440 |

The modern process197 and field mapping agree with the reviewed CDAS code. The [official process table](https://www.nco.ncep.noaa.gov/pmb/docs/on388/tablea.html) identifies82 as GDAS analysis and197 as CDAS; these are broad product/process labels, not unique software versions. The current table also distinguishes198 regeneration and199 CFSR. The observed early82 must be retained as observed; it cannot be changed to199 merely because the collection is named CFSR.

The early monthly parent reports a July2010 modification date. A 2020 CFSv2 code snapshot cannot by itself establish the CFSR executable and converter responsible for that earlier parent. Likewise, a pre-target modern repository commit cannot certify its deployment. Therefore both exact-parent phase/export-lineage gates remain UNKNOWN, although the total-versus-liquid interpretation has substantially stronger support than before this review.

## Historical editions and publication

NCAR documents [d093001](https://gdex.ucar.edu/datasets/d093001/) as selected hourly series assembled from analyses/short forecasts. Its listed coverage ends at the beginning of2011. [d094001](https://gdex.ucar.edu/datasets/d094001/) starts in January2011 and continues the record. NCEI separately describes operational products beginning in April2011. The January–March2011 transition therefore needs explicit archive/cohort identification; collection names alone must not determine the splice.

For d094001, the provider explicitly says that monthly series appear only a few days into the following month. A value's valid time is consequently not its archive-publication time. This rules out assuming that a current-month selected-series file was available on each corresponding historical day. The complete6-hourly archive is a separate possible source for recent history and would require its own qualification. [NCAR d094001](https://gdex.ucar.edu/datasets/d094001/)

Previously retained exact-parent metadata and complete-year catalogues agree on these modification times:

| Parent | Reported modificationUTC |
|---|---|
| `prate.gdas.199301.grb2` | 2010-07-04 13:05:47 |
| `soilm1.gdas.199301.grb2` | 2010-07-04 11:16:43 |
| `prate.cdas1.202009.grb2` | 2020-10-02 08:37:31.377 |
| `soilm1.cdas1.202009.grb2` | 2020-10-02 09:00:26.715 |

These dates precede the earliest2021 study origin and support the existence of plausible pre-cutoff cohorts. They are assertions in a catalogue retrieved in2026. They do not independently prove the original publication instant, historical checksum, absence of later value changes, or correspondence between present subset bytes and the historic parent bytes. The review does not silently convert modification time into an immutable as-of certificate. The four body identities and receipt are bound in the JSON inventory.

The [official NCEI correction notice](https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system) concerns CFSR time-series copies downloaded before 2010-02-18 22UTC. A conversion error made non-instantaneous intervals appear instantaneous; corrected files began being posted at that time. The affected list includes precipitation rate, but does not include the instantaneous `soilm1` series. This is a copy/cohort issue, not a claim that all observations whose valid dates fall in2010 are defective. The July2010 modification dates are consistent with a later cohort, but neither timestamp alone proves which corrections were incorporated. No inferred repair was applied.

## Eligibility decisions and minimum remaining evidence

| Gate | Current outcome | What closes it |
|---|---|---|
| Total versus liquid distinction in reviewed NOAA source | VERIFIED_IN_PINNED_SOURCE | Source arrays, layer export and conversion mappings are retained. |
| Exact export lineage of the modern parent | UNKNOWN; code/header agreement is corroborative | A source/release identifier or authoritative processing description binding the actual CDAS parent and NCAR conversion/subsetting path to this mapping. |
| Exact export lineage of the early parent | UNKNOWN | The relevant CFSR export/conversion source or authoritative product-level provenance, tied to the historical parent. |
| Numerical edition available at historical cutoff | UNKNOWN | Original release/cohort manifests, stable historical checksums, or an explicitly reviewed alternative source-stability assumption. A current timestamp is insufficient. |
| Exact publication availability | UNKNOWN; monthly delay documented | A publication/release record or conservative source-specific availability bound for every required cohort, including the2011 transition and recent-history bridge. |

The existing two-day arithmetic and finite fixed-cell values remain useful numerical diagnostics. They neither close the provenance gates nor establish production spatial suitability. This review does not change the fixed spatial recipe, fit inputs, model configuration, current article or source-adoption state. It also does not infer CFS/GEFS equality merely from common NCEP origins.

## Capture and reproducibility record

The bounded direct-document capture used11 of12 permitted calls: **443894 observed body bytes**, conservatively charged **506860 bytes**, below the3MiB cap. It requested only official documentation and pinned public source code: no native fields, credentials, authentication or emails. Official web/GitHub discovery is listed separately from this direct-body ledger.

One execution deviation is retained: two initial documentation GETs briefly overlapped despite the intended single worker. The affected ledger row was reconciled offline using the successful returned tool receipt and verified body. Its full80000-byte reservation remains charged, and missing response headers were left unavailable. The original ledger snapshot and reconciliation remain preserved. All subsequent direct captures used a locked serial helper; no cost or attempt counter was reset.

The [capture ledger](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/ledger.json), [reconciliation](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/documentation_capture_reconciliation.r01.json), and [offline verification](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/soil_export_evidence/offline_evidence_verification.json) are retained outside Git. The source bodies are immutable evidence; reproducing this review requires only their retained bytes. The offline summarizer writes the JSON inventory and checks identities/anchors; it performs no network operation or inference. No new model tests were needed for this documentation investigation.
