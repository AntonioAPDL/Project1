# Historical NWM versions: primary-source review

Reviewed December 10, 2026. These are bibliographic and pinned-code observations,
recorded in [the observation register](../../config/nwm_version_primary_observations_20261210.json).
They supplement the retained [published crosswalk](nwm_published_crosswalk_qualification_20261210.md)
and [native attribution comparison](source_evidence_resolution_execution_20261210.md).
No scientific data request, provider message, source adoption or fit was made.

## Decision

The native version must take precedence over the registry family label. The
older inventory's six v2.0 and 45 v2.1 labels are **legacy registry counts**,
rather than 51 independently established native production versions. In
particular, the inspected December 2022 file declares v2.2. Retain that fact.

There is useful provider evidence that the v2.2.0 port preserved v2.1 parameter
files. Use that narrow documentary claim when assessing network continuity,
before requesting another national archive. It does not resolve the
different v2.0 network or certify all production patches, output values, gauge
associations and publication times.

## New evidence and its limits

| Source and inspection | Finding | Permitted interpretation |
|---|---|---|
| [NCO release notes](https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/nwm.v3.0.17/doc/NationalWaterModelReleaseNotes.pdf), full parsed PDF, Version 2.2.0 section | The provider attributes unchanged parameter files to the WCOSS2 port, alongside build and workflow changes. | Documentary support for parameter continuity. The indexed document reference resolved after direct URL opening failed. The original PDF body and checksum were not retained, and this is not a campaign HTTP receipt. |
| [NCO WCOSS2 transition page](https://www.nco.ncep.noaa.gov/pmb/changes/docs/wcoss2_transition.php), full HTML | Two temporary production tests began June 1 and June 14, 2022 at 12 UTC and reverted the next day at 12 UTC. Final migration was announced for on or around June 28. The provider warns that model solutions on the two systems should differ. | Preserve the temporary test intervals. This page alone does not establish the final migration cycle or bitwise identity of forecasts. |
| [Updated NWS SCN 20-119](https://www.weather.gov/media/notification/pdf2/scn20-119nwm_v2.1_aad.pdf), introduction and Appendix 1 | The announced v2.1 start was April 20, 2021 at 12 UTC. CONUS changes included 14 gauge-location adjustments, two replaced gauge IDs, 1,636 stream-geometry changes and 18 topology/attribute corrections. | A persistent reach integer does not itself prove unchanged gauge association across v2.0 and v2.1. The notice does not identify the target rows among those changes. |
| [NCAR v2.1 retrospective conversion](https://github.com/NCAR/rechunk_retro_nwm_v21/blob/da170bf2af462a4a117ceebc39f751d3ba91ea74/chrtout/chrtout_to_zarr.py), pinned complete source | `get_gage_id()` imports gauge codes from the final v2.1 RouteLink, aligns sorted feature IDs with CHRTOUT, and adds the gauge coordinate to distributed retrospective Zarr. | A retrospective-specific mapping route that can complement the published operational v2.1.6 CSV. The code does not expose the two target values or prove operational patch applicability. |

The NCAR code is pinned to commit
`da170bf2af462a4a117ceebc39f751d3ba91ea74`, blob
`6106fb653a4f83022f9083f6a62087c5abe74baa`. Its named RouteLink parent is
`CONUS_v2.1_final/NWM/DOMAIN/RouteLink_NWMv2.1.nc`. The separate
[verification program](https://github.com/NCAR/rechunk_retro_nwm_v21/blob/da170bf2af462a4a117ceebc39f751d3ba91ea74/verify_output.py)
skips the newly added gauge coordinate. Its
[array report](https://github.com/NCAR/rechunk_retro_nwm_v21/blob/da170bf2af462a4a117ceebc39f751d3ba91ea74/chrtout/chrtout_report.log)
shows one 2,776,738-element `S15` gauge chunk: 41,651,070 nominal uncompressed
bytes. Inspect retained chunks first; two requested rows need not imply a small
source response. No coordinate chunk was downloaded in this review.

The updated implementation notice is preferable to the older NOAA overview
that described a planned January 2021 v2.1 implementation. Announcement dates
and family labels remain distinct from actual native file attributes.

## Finite continuation

1. Use the reviewed Version 2.2.0 release-note section for documentary parameter
   continuity. Preserve its limited claim and the separate hardware solution
   warning; no additional source request is needed for this documentary result.
2. Reuse the native headers already retained for v2.0 and v2.2. Inspect retained
   retrospective coordinate evidence before costing another numerical request.
   Give a June 2, 2022 forecast at 12 UTC priority: it coincides with the announced
   test-reversion boundary, so a date-only rule cannot establish its native version.
3. Resolve target-specific v2.0 gauge correspondence and the necessary production
   patch applicability. The published v2.1.6 table and the native scalar matches
   answer different questions; neither establishes the other automatically.
4. Update a new source-decision record only when the added evidence addresses its
   particular criterion. Keep native attribution, gauge association, physical
   correspondence, edition and publication evidence separate.

The finite research covered provider notices, official repository histories and
institutional conversion provenance. Further broad searching stops here. Reopen
only for a target-specific native record, a qualified provider document body or
an authoritative applicability statement. Browser/connector response bytes were
not measured; these inspections are not campaign wire-capture receipts. No test
suite is claimed for this documentation-only work.
