# Historical source evidence: current decisions and pending replies

Reviewed December 11, 2026, Pacific. This is the evidence-review part of the
parallel preparation work while the existing GEFS metadata collector runs. It
reconciles completed source investigations and a current read-only mail review;
it does not repeat those experiments or create another qualification register.

The authoritative structure remains **22 source-cohort groups, 102 hydrological
source–origin rows and 408 criterion instances**, with 15 named source profiles
and 11 profiles required by the default NLDAS-prefix/GEFS recipe. The existing
[source view](source_evidence_resolution_stage_ab_20261210.md) and
[version-2 input loader](qualified_origin_inputs_v2_20261210.md) remain unchanged.
No real origin becomes accepted by this review.

## Provider correspondence checked

The coordinator reviewed incoming and sent mail at approximately **19:31 Pacific
on December 11**. Targeted thread checks and broader incoming searches after
December 8 found no additional substantive scientific reply. This is a dated
observation, not a guarantee about subsequently arriving mail. No message,
follow-up or reminder was sent in this stage. Private message bodies, headers
and attachments are not copied into Git.

The final incoming search used `after:2026/12/08`, excluded sent mail, drafts,
spam, trash and GitHub notifications, and matched NLDAS, DATAHELP-6314, the
NWM inquiry subject or reach 17682474. It returned the previously processed
NASA recovery response and two acknowledgements, with no next result page.
The sanitized [mail-review record](parallel_source_evidence_review_20261211.json)
contains the exact query and research-message identities, with no private
message body or authentication material.

| Inquiry | Current evidence | Consequence |
|---|---|---|
| NASA GES DISC original-file recovery | The December 10, 12:34 Pacific reply is unchanged: original GRIB files cannot be supplied; corresponding GRIB/NetCDF science-variable equivalence is supported; requested provenance, reprocessing records and checksums were not supplied | Recovery is answered and unavailable through that route. Do not keep treating it as an unanswered request. |
| NASA NLDAS scientific-cohort question | Sent December 10 at **19:26:35 Pacific** to the published scientific contact; no new scientific answer found | Await a response about the specified older scientific cohort and its availability, rather than requesting the lost files again. |
| NCAR CFS DATAHELP-6314 | Only the December 8, 18:42 Pacific acknowledgement was found | The ticket remains pending; acknowledgement supplies no cohort or release evidence. |
| NOAA NWM v2.0 correspondence | Sent December 10 at **22:28:17 Pacific** to the verified NWM contact; no new answer found | The target-specific historical gauge/network question remains pending. |

The original NASA scientific draft and earlier execution snapshots correctly
recorded their then-unsent state. Their files remain preserved. The later sent
status is already recorded in the
[version-preparation execution](nwm_version_bundle_preparation_execution_20261210.md)
and [NWM contact record](nwm_v20_correspondence_contact_20261210.md); the table
above supplies the current interpretation without rewriting historical drafts.
The bound NASA recovery assessment remains in the
[provider-response record](nldas_provider_response_assessment_20261210.md).

## Evidence map and the next discriminating fact

Numerical extraction, physical interpretation, geographic correspondence,
historical numerical edition and publication are different claims. A sufficient
cohort-level statement can qualify its stated dates and products; hourly
historic checksums or a separate header download for every origin are not
universal prerequisites.

| Input or claim | Established evidence to retain | Actual unresolved criterion | Next fact that could resolve it |
|---|---|---|---|
| **NLDAS FORA precipitation**, targets January 1, 1993–September 25, 2020 | Scoped owner-approved corresponding-edition NetCDF equivalence; `Rainf` total-precipitation definition; fixed regional point and UTC operator; January 1993/September 2020 boundary checks | Identification and pre-origin availability of the science represented by the present archive; complete consumed history | An authoritative processing/revision or custody statement linking this named prefix to science available by January 23, 2021, 23:59 UTC, including any later corrections |
| **NLDAS Noah soil water**, same targets | `SoilM_0_10cm` total-water definition, mass-to-volumetric conversion and four-endpoint daily operator; the same fixed-support checks | The corresponding Noah scientific cohort and availability, followed by complete support | A statement explicitly covering Noah soil water as well as the relevant period; do not infer it from a precipitation-only answer |
| **NWM study-gauge association** | Published v2.1.6 resource associates **11160500 with 17682474** and **11161000 with 17684066**; current v3 geography supplies separate context | Target-specific v2.0 association and applicable operational/static-network intervals; justified retrospective/forecast correspondence | Applicable native RouteLink records or an authoritative target/cohort association statement with version and date scope |
| **NWM archived forecast attribution** | Two independently replayed consumed f012 scalars uniquely match **17684066**; original cached-selection/resume mechanism documented | Attribution of the complete consumed series and selection of the future gauge-specific series | Source-bound extraction/custody evidence covering the intended archive or a newly qualified, consistently extracted replacement; two matches do not establish the entire archive |
| **NWM actual numerical versions** | Direct observations identify **v2.0** on January 23, 2021, **v2.1** on June 2, 2022, and **v2.2** on December 25, 2022 | Cohort applicability to remaining origins, component editions and historical publication | A suitably scoped production/custody record, assessed alongside native observations and the documented v2.2 parameter-continuity claim |
| **GloFAS fixed spatial candidate** | Frozen 37.05° N, 122.05° W cell; native upstream area **98.720064 km²** versus current gauge-associated context **274.895086 km²**; retained drainage-representativeness flag | Native mainstem/production-map applicability and scientifically stated predictor support | Production-map or routing evidence addressing that fixed candidate; a nearby cell's more similar area alone is insufficient |
| **GloFAS numerical editions and publication** | Retained 51-origin native numerical proofs and operational request selectors; v3.4 web-product materiality interpretation | Actual historical/forecast numerical cohorts and sufficiently early release bounds | A provider archive/version correspondence and release or custody record for the consumed components, including the historical series |
| **CFS alternative** | Limited C1/C2/C3 quantity and native-sample evidence, including the separately scoped C2 total-water interpretation | Exact parent/export lineage, cohort editions and historical release evidence | A substantive DATAHELP-6314 response or an equally specific authoritative processing/distribution record |

The NLDAS prefix includes **September 26, 00 UTC as closing native support**
for the September 25 target. It does not extend the owner amendment to another
target day or to pre-1993 precipitation carry-in. The
[boundary checks](nldas_prefix_boundary_checks_20261210.md) verified 2,678 hourly
values and 112 variable-day partitions; they explicitly had no same-period
native NetCDF comparison anchors. Those bounded successes neither establish
the complete prefix nor its historical scientific edition.

For NWM, retain the
[published crosswalk](nwm_published_crosswalk_qualification_20261210.md),
[consumed-record comparison](source_evidence_resolution_execution_20261210.md),
[cached native-version audit](nwm_cached_version_correspondence_20261210.md)
and [third native observation](nwm_loader_release_preparation_execution_20261210.md).
The old six-v2.0/45-v2.1 counts are registry-family labels, not measured versions
of all 51 forecasts. The literal v2.1 and v2.2 parents both reporting the same
code-version string is further reason to retain the native model-version field.

The [GloFAS physical decision](shared_source_release_execution_20261210.md)
retains the fixed candidate with its explicit representativeness qualification.
Exact catchment equality is not required for a geographically specified
statistical predictor. Neither that interpretation nor a correction model's
performance establishes historical production-map applicability.

## Finite primary-document recheck

Three existing decisive public sources were reopened on December 12 UTC
(December 11 Pacific). Their claims remain consistent with the current records:

- [NASA's NLDAS rerun notice](https://ldas.gsfc.nasa.gov/nldas/news/nldas-2-data-re-processed-2022-08-01-2024-03-01)
  identifies the **August 1, 2022–March 1, 2024** rerun and availability from
  **June 7, 2024**. That known rerun lies outside the candidate older prefix;
  its absence there is not proof that no other revision occurred.
- [The official GloFAS v3.4 description](https://confluence.ecmwf.int/spaces/CEMS/pages/333795738/GloFAS%2Bv3.4)
  describes a December 14, 2022 web-product release without changes to modelling
  or data production/availability. Uncertainty about its exact web-release hour
  is therefore **not an additional numerical-discontinuity requirement**. Actual
  source edition and publication remain separate questions.
- [The updated NOAA NWM v2.1 implementation notice](https://www.weather.gov/media/notification/pdf2/scn20-119nwm_v2.1_aad.pdf)
  gives April 20, 2021, 12 UTC and documents hydrofabric/gauge changes. It supports
  preserving the version boundary; it does not identify the target's earlier
  association or automatically extend the v2.1.6 crosswalk backwards.

This was bibliographic browser inspection, not retained raw HTTP evidence or
a scientific-data acquisition. Browser transfer bytes were not measured. No
new positive historical edition/publication record was recovered by the finite
recheck, and no numerical source was downloaded or decoded.

## Actions now and conditions for the next release

1. Continue the existing GEFS collector under its current controller. This
   evidence review neither changes its limits nor launches a competing reader.
2. Finish the separately prepared historical acquisition/storage specification
   while provider replies are pending. Keep unknown costs and source conditions
   explicit; a priced packet is not itself source acceptance.
3. Review a genuinely new provider answer only for the fields, periods,
   processing and release bound it establishes. Keep unsupported criteria held.
   Record any accepted claim through the existing identity-bound source-decision
   contract and v2 loader; do not manually promote profile booleans.
4. Once the required source union and a finite acquisition package qualify,
   prepare one complete January 23, 2021 bundle, independently replay support
   and selectors, and run the nine existing no-fit mappings. Expansion to all
   origins follows successful first-origin and boundary checks. Model calibration
   and replacement fitting remain later stages.

No duplicate provider request, arbitrary additional native probe, new framework
or repeated fixture suite is warranted by this review. This documentation-only
change performs no source promotion, real model mapping, fit, article edit or
runtime-authority change. Tests are not claimed for the prose reconciliation;
its evidence consists of the cited existing execution records, current mail
readback and explicitly scoped primary-document observations.
