# Historical publication recovery

Date: 7 December 2026, America/Los_Angeles.

Follow-up: the [next-stage execution record](calibration_next_stage_execution_20261207.md)
adds reproducible archive captures, current access findings and the accepted
previous-day GEFS qualification candidate. This dated recovery capture and its
receipt remain unchanged; permitting investigation is not adopting a complete
replacement historical source recipe.

## Agreed rule and present scope

T is the issue day, the information cutoff is 23:59 UTC on T, and daily
forecast targets begin on T+1. The user selected reconstruction of historical
publication availability and reports no known original 2021–2022 input copies.
This is not proof that no other archive exists. The 1993 history start remains
the study requirement; the existing 51 bundles, reference fits and article are
preserved.

The completed work below is a **metadata recovery audit**, not reconstructed
model inputs or authorization for fitting. Eight bounded public metadata
requests all succeeded, retaining 191,051 response bytes. No model grids were
downloaded and no fits were started. Three dated public-registry records were
also recovered using the connected GitHub tools. Evidence identities and
locations are recorded in the [receipt](historical_publication_recovery_receipt.json).

## What can and cannot be recovered by a new download

| Component | Evidence recovered | Implication |
|---|---|---|
| PRISM precipitation | Its [FAQ](https://prism.oregonstate.edu/faq/) states that successive routine daily releases overwrite earlier ones. The separate [prior-edition directory](https://data.prism.oregonstate.edu/prior_versions/ppt/) retains a D1 whole-product edition, not the required routine 2021–2022 release sequence. | The normal download service cannot restore the missing first-release grids. An external archive or a qualified alternative would be needed for those unrecovered values. |
| PRISM sample release metadata | The current service reports a release date of 2024-12-17 and grid count 8 for both [2021-01-22](https://services.nacse.org/prism/data/get/releaseDate/us/4km/ppt/20210122?json=true) and [2022-12-13](https://services.nacse.org/prism/data/get/releaseDate/us/4km/ppt/20221213?json=true). | These present releases postdate their associated study origins. The metadata does not recover the earlier values or establish whether particular point values changed. |
| ERA5-Land soil | The [release announcement](https://forum.ecmwf.int/t/release-of-era5-land-t-data-and-new-selection-limit-in-place/1249) dates the five-day preliminary service to 19 December 2022, following a two-to-three-month delay for validated data. | Re-downloading the finalized series does not supply the recent soil information available during the 2021 calibration or regular 2022 assessment. |
| NWM v2.0 retrospective | Public registry changes document v2.0 by [19 August 2019](https://github.com/awslabs/open-data-registry/pull/330) and its currently used Zarr bucket by [12 January 2021](https://github.com/awslabs/open-data-registry/pull/785). | These are useful dated documentation bounds preceding the study. They do not establish the exact first release or certify unchanged present values. Keep old and renamed bucket identities distinct. |
| NWM v2.1 retrospective | A [registry change merged 2 November 2021](https://github.com/awslabs/open-data-registry/pull/1168) documents the retrospective NetCDF and Zarr products. | This establishes documentation by November, not an exact first-release date. Earlier 2021 uses still require earlier evidence. |
| USGS gauge history | The current [daily-data schema](https://api.waterdata.usgs.gov/ogcapi/v1/collections/daily/schema?f=html) describes present approval/modification fields, rather than an as-of version selector. The local recovery receipts do not establish original provisional values. | Current daily or instantaneous downloads do not by themselves reconstruct original provisional discharge. Reaggregating instantaneous values would address intervals, not automatically recover their original values. |
| GloFAS historical discharge | The [v2.1 description](https://confluence.ecmwf.int/spaces/CEMS/pages/265028752/GloFAS%2Bv2.1) distinguishes consolidated reanalysis from operational initialization. | A matching version label alone does not make the current consolidated historical series an as-issued operational analysis. Source-specific release evidence remains necessary. |

These findings concern public documentation and the audited local records.
They do not establish that every possible provider archive has been exhausted.
No provider contact has been made. Present HTTP retrieval headers describe the
objects retrieved now; they are not treated alone as historical release proof.

## The next scientific choice

The user is willing to consider alternative resources if they are valid and
compatible, and requests investigation of their systematic differences before
selection. The [compatibility recommendation](historical_forecast_source_recommendation.md)
therefore preserves the issued GEFS future paths and discharge version-matching
principle, while proposing a bounded historical-source comparison. No particular
replacement or splice has been selected or implemented.

Archived GEFS analyses or short-lead forecasts are candidates for recent
weather history: NOAA documents [operational archive coverage from 2017](https://www.ncei.noaa.gov/products/weather-climate-models/global-ensemble-forecast).
That coverage alone does not prove that all required dates, fields or release
times can be recovered. It also does not supply 1993–2016 history. A valid
1993-start design could use older archives that had already been published by
the study origins; the source need not have been distributed in 1993 itself.
Any change in source, depth, spatial support, daily interval or model version
requires explicit treatment. Future weather paths remain the issued GEFS means
under the agreed study design.

NLDAS-2 is another long-history candidate, but a fresh download is not an
automatic solution: NASA [reprocessed August 2022–March 2024 data in June 2024](https://ldas.gsfc.nasa.gov/nldas/news/nldas-2-data-re-processed-2022-08-01-2024-03-01),
including both GRIB and NetCDF collections. Its original operational versions
would need their own evidence. No replacement source is selected or ranked
using model performance in this audit.

## Bounded next investigation

1. If alternatives are permitted, construct a source-by-origin evidence table
   for 2021-01-23, 2021-06-07 and 2021-10-20 before expanding retrieval. These
   calibration origins span relevant source-version changes. The two PRISM
   metadata examples above inspect publication metadata only, including a late
   assessment date; no assessment outcomes or performance are examined.
2. Establish an eligible old-history source and a recent-history rule for
   each variable. Record observation intervals, available editions, issue and
   publication evidence, units, soil depth and spatial extraction. Distinguish
   supported availability from unresolved or approximate reconstruction.
3. Retrieve missing point data only where the evidence identifies a plausible
   source. Reuse verified existing issued data. Bound transfer and retained
   storage in a separate retrieval specification before expanding to all dates;
   retain source identities and numerical extraction evidence.
4. Present the concrete source recipe and remaining gaps for agreement. Then
   qualify missing-day state transitions and covariate construction across all
   nine variants. Preserve available gauge history rather than truncating all
   variables to the oldest soil endpoint. No full-data fitting or reference
   replacement follows merely from permitting source alternatives.

The metadata probe is retained beside its runtime evidence. Copy it to a fresh
audit directory to reproduce the requests; it creates a new `metadata/`
directory and refuses to overwrite an earlier capture. The receipt pins its
source hash, each response hash and the registry evidence. Responses may change
on a later retrieval; preserve each dated capture instead of replacing it.
