# CFS historical editions and publication: bounded assessment

The additional official documentation resolves several product-definition questions, but **does not yet establish that the candidate numerical editions were available at the study origins**. The distinction matters: a collection published in 2010 can contain files subsequently replaced, and a valid time in 1993 is not a publication time. This review does not require an original operational binary or a historical checksum for every daily value. An authoritative, candidate-bound cohort release and processing statement can provide sufficient evidence.

The executable assessment is [cfs_historical_edition_assessment.py](../../scripts/cfs_historical_edition_assessment.py). It verifies retained document identities, documentary anchors, native message ranges, temporal/physical fields and candidate-bound historical release evidence entirely offline. Its [tests](../../tests/python/test_cfs_historical_edition_assessment.py) include post-cutoff editions, collection/variable/edition mismatches, timezone boundaries, incorrect native fields and tampered evidence. The compact machine-readable report is retained alongside this document.

## Findings and their scope

| Requirement | Result | Scope and consequence |
|---|---|---|
| Meaning of hourly product times | PASS | NOAA's producer document defines precipitation rate as an average and layer-1 soil moisture as instantaneous. Four actual retained messages satisfy the corresponding parameter, depth/unit and operator definitions. |
| NCAR selected-series processing | PASS | Early and modern provider FAQs explain the removal of spin-up forecasts and duplicate analyzed-variable endpoints. This is authoritative product-level processing evidence. |
| January versus March 2011 dates | PASS for documented boundaries | NCAR's continuation begins January 1; the operational handoff occurred March 30 at 12 UTC. These are different events, rather than contradictory coverage dates. Native transition files still require inspection. |
| Physical soil-water distinction | Corroborated; exact early export lineage remains UNKNOWN | The existing pinned NOAA exporter distinguishes total SMC from liquid SLC. Native SOILW matches the former parameter mapping. The newly recovered temporal documents do not independently bind the early parent's frozen-water treatment. |
| 2010 precipitation metadata correction | PASS for documented notice and sampled interval semantics; cohort membership UNKNOWN | The notice concerns copies distributed before the correction, not all meteorological values dated in 2010. The sampled precipitation messages have positive averaging intervals. This does not certify all monthly parents. |
| Collection publication before study | PASS at collection level | Provider-issued DOI metadata gives publication years 2010 and 2011. This establishes an old collection, not the edition of the current files. |
| Sampled candidate numerical editions | UNKNOWN | Present parent modification dates and matching process identifiers are useful corroboration but do not identify a historical numerical release. |
| Publication bounds for those editions | UNKNOWN | Monthly publication after month-end is documented; no hard publication upper bound for the exact candidate cohorts was recovered. |
| Source adoption/full-history preparation | Not authorized by this assessment | Spatial qualification, exact edition evidence, transition checks and the recent-history bridge remain separate gates. |

These outcomes improve the evidence substantially without treating successful extraction as historical-version proof. They also avoid an unnecessarily strong requirement to identify a deployed executable when an authoritative product-processing description is available.

## Product processing now documented

The [NOAA producer's hourly-series description](https://osdata.gdex.ucar.edu/web/datasets/d093001/docs/CFSR-Hourly-Timeseries.pdf), advertised by NCAR with a February 12, 2010 documentation date, distinguishes cumulative average forecasts from instantaneous states. Precipitation rate belongs to the former; SOILM1 belongs to the latter. Its first forecast step represents model spin-up and is not an analysis.

NCAR's [early hourly FAQ](https://osdata.gdex.ucar.edu/web/datasets/d093001/docs/FAQs_hrly_timeseries.html) and [modern hourly FAQ](https://gdex.ucar.edu/datasets/d094001/metadata/docs/FAQs_hrly_timeseries.html) explain why their files differ from NOAA's originals: NCAR removes the initial spin-up record for all parameters and removes the six-hour forecast only for parameters also supplied as analyses. This leaves 24 records per day when the constituent initialization products are combined. Selecting only one lead produces six-hourly support, rather than the full selected-hourly series.

The existing pilot deliberately uses the four six-hour precipitation integrals and four right-endpoint soil states. The documentation supports interpreting these operators; it does not replace the pilot's independent checks of actual interval bounds and endpoints. Nor does a four-endpoint state average become a continuously observed daily soil mean.

The [provider's main CFSv2 FAQ](https://gdex.ucar.edu/media/documents/cfsv2_main_FAQ.html) gives the cumulative-average identity needed for hourly increments: an average through hour n must be multiplied by n before subtracting the corresponding integral through hour n−1. This agrees with the existing integration method. The provider also identifies surface geopotential height as orography, LAND as a land/water field, and both as static fields available in the full six-hourly collection. Their absence from the selected-series collection is intentional; it does not show that the underlying model lacks these fields.

## The 2011 transition

The [d094001 collection description](https://gdex.ucar.edu/datasets/d094001/) explicitly starts the continuation on January 1, 2011. [NWS Technical Implementation Notice 10-55, amended April 18, 2011](https://www.weather.gov/media/notification/tins/tin10-55cfs_aad.pdf), records the March 30, 2011, 12 UTC operational implementation and reports that a parallel public feed had existed since late December 2010.

The defensible proposed archive partition is consequently:

| Valid period | Archive cohort to investigate | Required interpretation |
|---|---|---|
| 1993–December 2010 | d093001 selected-hourly CFSR | Early Gaussian grid; observed process identifier 82 retained as metadata. |
| January 1–March 30, 2011, before 12 UTC | d094001 continuation preceding operational handoff | Explicit transition cohort; do not describe it as already operational solely from its collection name. |
| March 30, 2011, 12 UTC onward | d094001 operational continuation | Modern Gaussian grid; observed process identifier 197 retained as metadata. |

This is a documented collection/operational partition, not a claim that transition native headers, parameter mappings, grids and numerical continuity have been inspected. No January–March native files were requested by this review. The appropriate small follow-up checks straddle January 1 and March 30, verifying the actual parents and metadata before fixing the full-history splice.

The provider further confirms that the modern high-resolution collection is not supplied on the early 0.3-degree native grid. Therefore physical spatial definitions must be preserved across two native grids, rather than assuming equal node indices or interpreting the change as an extraction error. A common coarser grid is an advertised alternative, but it is not adopted here and would require its own coastal-support assessment. [NCAR CFSv2 FAQ](https://gdex.ucar.edu/media/documents/cfsv2_main_FAQ.html).

## Corrections and file vintages

The [August 2011 NOAA known-issues document](https://www.ncei.noaa.gov/sites/default/files/2023-10/CFSRR-Known-Issues-Technical-Document-August-2011%20(2).pdf) records two distinct early distribution issues:

1. An initial February 1, 2010 release removed some necessary records while attempting to remove spin-up records. NOAA restored its original distribution on February 8, 2010.
2. A GRIB conversion error encoded some non-instantaneous intervals incorrectly. Corrected files began being posted on February 18, 2010 at 22 UTC. The affected list includes precipitation rate; instantaneous SOILM1 is not listed. NOAA states that this issue concerned metadata rather than invalid numerical values.

The January 1993 precipitation parent currently reports a July 2010 modification date, after both notices. Its retained sample uses average processing over a positive six-hour interval. These observations support a corrected-copy interpretation, but they do not bind every monthly file to a corrected release. No inferred metadata repair was applied. The 2011 document's cumulative-average guidance also illustrates why averaging operators must be read from actual messages rather than assumed from filenames.

## Historical publication evidence

Official DataCite records issued by the provider give [2010 for d093001](https://api.datacite.org/dois/10.5065/D6513W89) and [2011 for d094001](https://api.datacite.org/dois/10.5065/D6N877VB). DOI registration occurred later, in 2015; registration time is not substituted for collection publication. Neither record supplies a numerical version identifier or a dated manifest of the candidate files.

Previously retained parent catalogues report:

| Sampled parent | Current reported modification UTC | Candidate-bound edition available before January 23, 2021? |
|---|---|---|
| prate.gdas.199301.grb2 | 2010-07-04 13:05:47 | UNKNOWN |
| soilm1.gdas.199301.grb2 | 2010-07-04 11:16:43 | UNKNOWN |
| prate.cdas1.202009.grb2 | 2020-10-02 08:37:31.377 | UNKNOWN |
| soilm1.cdas1.202009.grb2 | 2020-10-02 09:00:26.715 | UNKNOWN |

All four timestamps precede the earliest origin, and they remain valuable cohort evidence. The evaluator preserves this fact separately from its UNKNOWN edition and publication decisions. A current catalogue's modification assertion alone cannot rule out replacement, restoration or preservation of a timestamp during migration.

The modern collection is grouped by month and published a few days into the next month. This is a release cadence, not a guaranteed maximum delay of any chosen number of days. In particular, a value's valid time cannot justify its use as an available current-month monthly-series input. Qualifying the fixed September 2020 splice followed by historical GEFS issues can avoid that recent-month dependency, but that bridge requires its own daily availability and numerical checks.

An adequate remaining evidence route can be **one authoritative statement covering a clearly identified cohort**, including product, periods, processing/corrections and numerical edition. It need not be a separate historic checksum for every day. A recovered historical receipt or release manifest that binds the candidate is another adequate route. We did not find either in this finite review. No stability assumption was silently substituted, and the user's requirement for original NLDAS editions was not relaxed or used to authorize an alternative source.

## Reproduction, limits and next decision

The finite direct-document capture made **11 requests**, all successful, using **847,742 response-body bytes** of the registered 5 MiB limit. It used one worker, zero retries, no native-data requests, no authentication and no provider contact. One literal advertised additional FAQ required an exact-path allowlist amendment; the initial local rejection made no network request. The original and amended helper source hashes, prospective amendment and lifetime ledger are retained. The closed THREDDS host was not contacted.

Runtime evidence resides at:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  cfs_source_decision_20261208_r01/edition_publication/
    ledger.json
    evidence_manifest.r01.json
    assessment.r03.json
    capture_public_document.py
    capture_public_document.r02.py
    public_doc_scope_amendment.r01.json
    *.response
    *.txt
```

The manifest binds 22 new/reused source bodies, three PDF text derivatives, four native payloads and 14 documentary claims. PDF text derivatives were generated with `pdftotext -layout`; both original PDF and derivative are hash-bound. Native observation headers and message offsets are checked against the retained two-day report, and the actual message ranges are checked against their original GRIB payload hashes. The assessment does not reclassify a process identifier as a unique model software version.

```sh
python3 scripts/cfs_historical_edition_assessment.py \
  --manifest /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/edition_publication/evidence_manifest.r01.json \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/edition_publication/assessment.r03.json

python3 -m pytest -q tests/python/test_cfs_historical_edition_assessment.py
```

The **62 tests passed**. Product-level evidence can now support the spatial/static-field qualification and the prospectively defined transition pilot. Full-history adoption remains gated on the unresolved candidate-edition/publication evidence, spatial decision and recent-history bridge. No article, model parameters, reference fits or existing bundles were changed.
