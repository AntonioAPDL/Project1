# Physical support of the fixed CFS soil candidates

This is the spatial component of the pre-full-history source assessment. It preserves the existing precipitation definition, the GEFS campaign, article results and fitted models. The three soil candidates were registered before this assessment; no soil magnitude, discharge or forecast score selects a new point.

The current reproducible assessment is [regional_soil_assessment.r05.json](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/regional_soil_assessment.r05.json). It reconstructs the retained native soil probes and contextual geometry before comparing the candidates. Its initial outcome is **HOLD for missing native physical evidence**, rather than a failure of the observed soil values. Native LAND and surface height are not present in the retained selected-hourly captures. Four independently retained USGS terrain queries now add physical context. The bounded native static-field metadata route ended without a complete usable selector response; its two permitted early-archive attempts are retained, and the modern request was not made after the required early selector remained unavailable. No static-field subset or temporal pilot was launched.

## Geography and interpretation

| Candidate | Native node | Distance to gauge | Distance outside contextual basin | Distance to basin centroid | Fraction of basin overlapped by approximate footprint |
|---|---|---:|---:|---:|---:|
| Early nearest supported soil | `(169,762)` | 18.239 km | 13.672 km | 24.470 km | 14.589% |
| Early centroid-based supported soil | `(168,761)` | 31.385 km | 7.912 km | 21.024 km | 37.937% |
| Modern point shared by both rules | `(258,1163)` | 7.559 km | 0 km; centre inside | 4.682 km | 82.159% |

Distances outside the basin use the same gauge-centred equal-area projection as the retained footprint analysis. They concern the recovered **contextual** basin, not a certified exact gauge-specific delineation. Approximate Gaussian midpoint footprints are geometric screening regions; their overlap is not proof of the model's exact spatial integration or a basin average.

The two early candidates have a real tradeoff: the nearest to the gauge is farther from the basin, whereas the centroid-based candidate is closer to its northern boundary. More overlap alone cannot decide which soil history is a better regional predictor. Early soil has 46.228% masked geometric basin support. Deleting that contribution and renormalizing the supported points would define a different quantity; it is excluded from the complete-basin interpretation.

A defensible regional covariate need not equal the basin's mean soil water. Its definition must instead be explicit and consistent: a particular land-supported model point, a known soil layer and physical quantity, a fixed daily operator and a documented cohort transition. Its usefulness is assessed later with the forecasting protocol. Geographic screening must not claim either guaranteed predictive skill or identical physical support across differently resolved grids.

## Independent terrain observations

The four prospectively fixed [USGS queries](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/four_point_elevation_capture.r01/receipt.json) completed with 886 observed and charged response bytes. All responses echo the requested EPSG:4326 coordinates, identify 1 m raster resolution and record acquisition date March 3, 2020. The cumulative geography ledger preserves the prior 13 requests/109,717 bytes and advances to **17 requests/110,603 bytes**. There was one worker, no redirect or retry, and no credential access.

| Fixed location | Independent 3DEP point elevation |
|---|---:|
| Early nearest supported soil | 187.811 m |
| Early centroid-based supported soil | 682.884 m |
| Modern soil point | 254.656 m |
| Contextual basin centroid | 243.256 m |

The early nearest-soil point, modern point and centroid lie at lower or middle terrain elevations in this small comparison. The northern early alternative lies substantially higher. This supports considering the nearer early point as a regional lower/middle coastal-mountain covariate, provided its native land model support is independently qualified. It does not show that 243.256 m is the basin's mean elevation, disqualify higher-elevation basin processes, establish identical exposure, or supply the native model's LAND mask. The spatial decision should combine these observations with native model terrain and land classification rather than selecting a point solely by smaller elevation differences.

## Selected regional definition and remaining source evidence

The completed geographic assessment recommends **early `(169,762)` and modern `(258,1163)`** as the fixed regional covariate candidates, preserving the previously specified nearest-soil-supported-within-25-km rule. The early northern candidate remains a recorded alternative, not an automatically substituted point. The rule is common across cohorts; the native resolutions, exact centres and sampled physical support remain separately recorded. This recommendation has a positive but limited meaning: it is a defensible declared regional predictor definition using the available geographic evidence, without claiming a complete basin state or guaranteed forecasting benefit.

The machine-readable `regional_candidate_recommendation` records that judgment separately from the still-UNKNOWN native physical-source screen. It does not adopt a data source or authorize full-history preparation. Independent terrain observations do not supply native LAND or HGT.

The earlier **fixed-cell** campaign already validated a complete UTC day at the recommended early `(169,762)` point, before the later upstream comparison tested `(168,761)`. The exact earlier [day report](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_fixed_soil_20261208_r01/fixed_two_day_analysis.json) was reconstructed again in a fresh isolated [offline replay](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/regional_selected_point_day_replay.r01.json). The final spatial assessment independently redecodes its four selected messages at each fixed node and recomputes their means with 50-digit Decimal arithmetic:

| UTC day | Exact regional soil node | Four right-endpoint values | Mean |
|---|---|---|---:|
| 1993-01-01 | `(169,762)` | 0.2927, 0.2916, 0.2990, 0.3471 | 0.307600 |
| 2020-09-30 | `(258,1163)` | 0.1423, 0.1423, 0.1422, 0.1418 | 0.142150 |

The later upstream early-point mean 0.363675 belongs to `(168,761)` and remains distinct. No new request is needed to repeat the already demonstrated dates at the recommended points. Additional seasonal and transition checks remain necessary after the source gates pass. Existing precipitation bytes remain unchanged.

## Native static-field route and finite outcome

The retained NOAA mapping identifies LAND as GRIB2 `(2,0,0)` and surface geopotential height as `(0,3,5)`. The selected-hourly inventories do not supply them. The full six-hourly archive must supply an exact surface selector, compatible Gaussian grid, parent/product provenance and a bounded native message before those fields can qualify either candidate. A sampled SOILW bitmap is not an independently measured LAND mask.

The offline assessor requires binary native LAND, instantaneous surface HGT, the expected cohort/reference date and exact native global coordinates. It rejects pressure-level HGT, another resolution, a fractional LAND field silently thresholded into a binary mask, absent fixed nodes and invalid unmasked values. Geopotential metres remain labelled in native units; they are not silently equated to surveyed geometric elevation.

Independent USGS 3DEP point elevations can describe local terrain at the three centres and the contextual basin centroid. Four such points do not estimate the basin's elevation distribution. In particular, the gauge's surveyed altitude is an outlet measurement and must not be treated as the target basin's mean elevation. The official [EPQS description](https://epqs.nationalmap.gov/v1/docs) and [accuracy guidance](https://www.usgs.gov/faqs/how-accurate-are-elevations-generated-elevation-point-query-service-national-map) describe interpolated elevation values. These modern geographic observations inform spatial plausibility; they do not certify historical meteorological availability.

The State Water Board describes the [larger San Lorenzo watershed](https://www.waterboards.ca.gov/waterrights/water_issues/programs/supply-and-demand/san-lorenzo-river.html) as a coastal Mediterranean watershed with steep terrain extending to roughly 900 m. Its approximately 137-square-mile area must not be confused with the 106-square-mile drainage area upstream of the study gauge. This context supports a regional coastal-mountain interpretation, not a point-specific proof or a numerical elevation acceptance threshold.

The [first full-archive metadata attempt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/static_metadata/receipt.json) received HTTP 200 but advertised 2,992,217 bytes, exceeding its initial 1 MiB response allowance, and was refused before its body. The separately documented [4 MiB amendment and second attempt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/static_metadata_r02/receipt.json) observed 2,097,152 wire bytes before a safe transport failure; no complete JSON body was released. Its full 4 MiB reservation remains charged. The early exact-URL lifetime allowance is exhausted. No endpoint bypass, counter reset, additional selector request or static subset job was used to manufacture a completed result.

The finite outcome is therefore a **recommended fixed regional geographic definition, with native static support and historical edition/publication gates still unresolved**. This avoids requiring proof that one point reproduces an entire basin while retaining the specific source evidence that has not been recovered. Complete-history acquisition and additional seasonal/transition pilots were not launched. The two existing selected-point day checks were reused and freshly reproduced.

## Reproduction and checks

Run the assessor with a hash-bound request and a new output path:

```sh
/home/jaguir26/python39/bin/python3 -B \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/regional_assessment_sources.r03/cfs_regional_soil_assessment.py \
  --request /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/regional_soil_assessment_request.r05.json \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01/regional_soil_assessment.user_check.json
```

The final assessment reconstructs the original fixed recipe and upstream probe from retained native bytes. No network call or credential read is performed. Source identities, native headers, selected quantities and geometry remain in the output. The 31 focused tests passed, including actual synthetic GRIB decoding and negative cases for quantity, resolution, date, mask, fixed-domain and source-identity errors. These synthetic fixtures test interpretation rules and are not historical source evidence.

The final actual r05 execution disabled socket connection and DNS access before importing project modules and used 14 hash-bound source files. An initial isolated replay stopped because its source copy omitted a lazily imported dependency; that stopped attempt produced no assessment. The completed source freeze includes the dependency and remains separate from the retained earlier attempt. The four terrain responses were independently rechecked against their coordinate echoes, raster metadata and cumulative ledger without network access.
