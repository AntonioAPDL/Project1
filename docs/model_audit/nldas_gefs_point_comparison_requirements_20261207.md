# NLDAS–GEFS point comparison requirements

Date: 7 December 2026, America/Los_Angeles.

The authenticated metadata and small-subset checks succeeded for four nominated
NLDAS granules. They establish native variable definitions, units, selected
coordinates, numerical time bounds and valid point values for those samples.
They do not select NLDAS or establish compatibility. This document review
used retained evidence; it accessed no credentials and made no network calls
or model fits.

## What is established for GEFS

The [previous-day qualification](gefs_prior_cycle_qualification_20261207.md)
and retained `source_readiness_prior_cycle_pointprobe_20261207_r02/` evidence
establish the following for its sparse native sample. All runtime paths in
this document are beneath
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`.

| Quantity | Verified definition |
|---|---|
| Output location | 37.0° N, 238.0° E = 122.0° W. |
| Output grid/extraction | Regular 0.5° grid; 720 longitudes, 361 latitudes; latitude starts at 90° N and decreases, longitude starts at 0° and increases. Zero-based latitude/longitude indices 106/476; flat index 76,796. Extraction is a single fixed grid value. |
| Precipitation | Surface APCP, native units `kg m**-2`; decoded accumulation `[lead−6, lead]` hours. Its four disjoint six-hour amounts form a UTC-day total in mm. |
| Soil | SOILW, native units `Proportion`; instantaneous, with independently decoded land-depth surfaces 0 and 0.1 m. The declared physical variable is volumetric soil-water content. |
| Weather initialization | 00 UTC on T−1, while study information ends at T 23:59 UTC. |
| Daily target construction | T+1 through T+28. First-day endpoints are leads 54, 60, 66, 72 hours; the last day ends at 720 hours. |
| Soil daily statistic | Mean of values at 06, 12, 18 and next-day 00 UTC for each target day. This is a four-point statistic, not a continuous-time daily integral. |
| Ensemble mean | First form each member's daily quantity, then average all 31 members on the physical scale. |

The local sources are `scripts/origin_bundle_gefs.py` (`CELL`,
`decode_message`) and `scripts/origin_bundle_gefs_prior_cycle.py`
(`decode_surface_evidence`, `aggregate_daily`, `member_means`). The native
sample contains members 0 and 25 at leads 54 and 720 for three origins: it
does **not** supply complete daily values or a verified 31-member daily mean.
The 0.5° output spacing is not evidence that its selected value represents
an exact 0.5° area average or the full hydrological basin.

## NLDAS metadata determines the conversion

The retained `nldas_authenticated_metadata_20261207_r02/receipt.json`
records four HTTP 200 DMR responses for 1993-01-01 and 2021-01-19,
197,865 source-body bytes in total. Its SHA-256 is
`86cfa30ef46355c7e0495764ad03f8975df0c0dc07a4fb5b3e1aefb6252ea340`.
Both sampled dates agree on the following observed definitions:

| Nominated field | Observed native metadata | Consequence |
|---|---|---|
| FORA `Rainf` | `long_name` and `standard_name`: total precipitation; units `kg m-2`; `cell_methods = time: sum` | Amount per stated time interval; convert kg/m² to mm one-for-one. Do not apply a 3,600 rate multiplier. The subset time bounds confirm preceding-hour amounts for these samples. |
| NOAH `SoilM_0_10cm` | `long_name = Soil moisture content (0-10cm)`; units `kg m-2`; `cell_methods = time: point` | Instantaneous total water in the 0–10 cm layer; divide by 100 for volumetric fraction under the water-density convention below. |
| Both fields | Dimensions `/time`, `/lat`, `/lon`, with sizes 1, 224, 464; Float32; `scale_factor = 1`, `add_offset = 0`; `_FillValue` and `missing_value = -9999` | The small subsets confirm ascending coordinate order and a valid gauge-nearest point at full-grid indices 96/23. |
| Time | Float64, `hours since 1979-01-01 00:00:00`; `bounds = time_bnds`; bounds dimension size 2 | Sample times are 122,736 and 368,616; respective bounds are [122,735, 122,736] and [368,615, 368,616]. They end at 1993-01-01 and 2021-01-19 00 UTC. Soil remains a time-point variable despite the shared bounds. |

The retained `nldas_point_subset_20261207_r03/receipt.json` records four
HTTP 200 NetCDF responses, totaling 142,061 source-body bytes. Its SHA-256 is
`e9cf4f9818ba1af52d77abd3e99f66d9bc0ba0f4b0d0a80009ff3a1ffad52db8`.
Each constrained response contains only the selected field in a 3 × 3 point
neighborhood, its three latitudes and longitudes, time and time bounds;
no whole grid was retrieved. Independent local `netCDF4` reads reproduce:

| Endpoint (UTC) | FORA previous-hour precipitation (mm) | NOAH point soil water (kg/m²) | Converted volumetric fraction |
|---|---:|---:|---:|
| 1993-01-01 00:00 | 0.8607999682 | 28.5199985504 | 0.2851999855 |
| 2021-01-19 00:00 | 0 | 19.5599994659 | 0.1955999947 |

All four center values are unmasked. These isolated values demonstrate
point-access feasibility; they do not provide complete daily data or a
physical comparison with GEFS. The initial CSV scalar attempt returned blank
rows and was not accepted as evidence of point values; the successful r03
NetCDF responses supersede that attempt.

These results qualify the metadata of the sampled granules, not all editions
or a complete point series. The conditional cases below remain guards for
other source versions or service representations; they are not unresolved
alternative unit interpretations for the four successful DMR responses.
The same short name in
another collection is not sufficient: NOAH `Rainf` is liquid rainfall, and
NOAH `SMLiq_0_10cm` is liquid soil water. Neither substitutes automatically
for the nominated total-water quantities.

| Native evidence | Conversion for the comparison |
|---|---|
| FORA precipitation in kg/m², with each value a previous-hour accumulation | One kg/m² of water equals one mm; sum the 24 nonoverlapping amounts. Do not multiply by 3,600. |
| FORA precipitation in kg/m²/s, explicitly an hourly mean rate | Multiply by the native interval length in seconds, then sum the resulting mm amounts. For confirmed one-hour intervals, the multiplier is 3,600. |
| Precipitation in mm/hour, explicitly an interval-mean rate | Multiply by interval duration in hours. |
| Soil total layer water in kg/m² for exactly 0–0.1 m | Convert to volumetric fraction as `mass / (1000 kg/m³ × 0.1 m) = mass / 100`. Preserve the original mass values. |
| Soil water already in m³/m³, or dimensionless with an explicit volumetric-content definition | Retain its values; do not divide by 100 again. |
| Units/statistic combination ambiguous or inconsistent with layer metadata | Leave conversion unqualified. Neither the product name, an ambiguous poster nor a plausible-looking numerical range resolves the units. |

The soil mass conversion uses water density 1,000 kg/m³ as an explicit
convention. A percentage of available water, saturation fraction or liquid-only
content has a different meaning; it cannot be converted to total volumetric
content by dividing by 100 alone. Decode `_FillValue`/`missing_value` and any
`scale_factor`/`add_offset` before physical-range checks, and retain the raw
attributes. Do not clip missing or nonphysical values into a plausible range.

The retained NASA README and
[product description](https://ntrs.nasa.gov/api/citations/20220018556/downloads/AGU2022_HDISC.pdf)
support the nominated variables and grid. The successful native metadata
settles the conversions for these samples; documentary discrepancies remain
recorded rather than overriding those attributes.

## Verified sample location and remaining spatial comparison

The gauge coordinate recorded in the repository is
37.0443931° N, 122.072464° W. The documented NLDAS grid has centers starting
at 25.0625° N, 124.9375° W, separated by 0.125°, with 224 latitude and
464 longitude positions. Under ascending coordinate order, the predicted
gauge-nearest center is **37.0625° N, 122.0625° W**, zero-based
**latitude 96, longitude 23**. The r03 subsets verify this prediction for both
collections and dates: latitude indices 95–97 contain 36.9375, 37.0625 and
37.1875° N; longitude indices 22–24 contain −122.1875, −122.0625 and
−121.9375°. Thus the nominated center is observed, rather than inferred
solely from a published grid description.

Require subsequent granules to agree on coordinates, orientation and selected
cell; check land/missing masks independently. If the selected cell is missing,
report that fact before choosing a replacement. Preserve requested gauge
coordinates, selected coordinates, coordinate indices and extraction method.
The NLDAS and GEFS centers differ, and their spatial supports remain different.

Selecting NLDAS at the GEFS center instead introduces a tie under ordinary
nearest-coordinate matching: 37.0° lies halfway between 36.9375° and
37.0625°, and −122.0° halfway between −122.0625° and −121.9375°.
Do not silently resolve these four candidates through an array library's
tie-breaking rule. The gauge-nearest cell is the clearest initial point
candidate; adoption or a different common support remains a scientific choice.
An area average of neighboring NLDAS cells would be another predictor, not
proof that GEFS support has been exactly reproduced.

## Exact daily comparison and the first useful output

For target date d, align the interval **d 00 UTC through d+1 00 UTC**. If
NLDAS precipitation is confirmed backward-hourly accumulation, select the
24 records ending at d 01 UTC through d+1 00 UTC; a file's date label alone
does not identify the accumulation interval. Reject missing, duplicate,
overlapping or shifted increments. Sum rainfall plus snowfall only if the
selected variable's definition requires that decomposition; FORA total
precipitation should not have snowfall added twice.

Compare NLDAS soil at exactly d 06, 12, 18 and d+1 00 UTC with the GEFS
four-point daily statistic. A mean of all 24 hourly values can be retained
as a separate temporal-sampling diagnostic, clearly labelled; it is not
identical by definition. Do not shift labels, interpolate across missing
endpoints or include a newly available observation merely to fill a comparison.

For an issued GEFS historical predictor for day d, the candidate that mirrors
the agreed first forecast target uses initialization d−2 and leads 54–72.
Preserve actual issue and target dates. Using earlier forecast leads or a
reforecast ensemble is a different comparison and must retain its own lead,
member count, model/edition and publication evidence.

The first output should contain paired physical values and explicit status,
with source/granule identities, selected cells, original units and conversions,
UTC intervals, GEFS member/lead coverage and missingness. Only complete
all-member data permit a reported 31-member comparison. Then inspect
precipitation event timing/amounts and soil level, variation and wetting/drying;
a short sample establishes extraction feasibility, not seasonal equivalence
or predictive skill. Broadening to an adjustment requires enough eligible
earlier overlap and a separately agreed specification.

Perform this comparison before standardization, interactions or antecedent
features. Preserve the issued forecasts and native reference values. A
forecast ensemble mean naturally differs from realized weather in variability;
matching their marginal variances is not a qualification requirement.
Current access, physical compatibility and original publication remain
separate conditions, as detailed in the
[historical recipe recommendation](historical_weather_recipe_recommendation_20261207.md).

## Documented point-service alternative

If the advertised granule OPeNDAP service fails, NASA staff identify the
Giovanni cloud time-series service as an NLDAS point-access alternative:
[FORA guidance](https://forum.earthdata.nasa.gov/viewtopic.php?t=8258) and
[NOAH point-CSV guidance](https://forum.earthdata.nasa.gov/viewtopic.php?t=8340).
Use a true latitude/longitude point, not a sub-grid bounding box with an
area-averaging operation. The official
[Python tutorial](https://github.com/nasa/gesdisc-tutorials/blob/main/notebooks/How_to_Access_GiC_Time_Series_Service.ipynb)
documents this request structure:

```
GET https://api.giovanni.earthdata.nasa.gov/timeseries
data=VERIFIED_VARIABLE_ID
location=[LATITUDE,LONGITUDE]
time=UTC_START/UTC_END
```

The tutorial authenticates with an Earthdata bearer token; the October 2026
FORA guidance also demonstrates `/proxy-timeseries` and `version=2.0`.
The service's published variable catalogue is
`https://api.giovanni.earthdata.nasa.gov/configured-variables`, identified by
[GES DISC staff](https://forum.earthdata.nasa.gov/viewtopic.php?t=7938).
The retained public catalogue confirms both exact supported identifiers:

| Nominated quantity | Verified catalogue identifier |
|---|---|
| FORA total precipitation | `NLDAS_FORA0125_H_2_0_Rainf` |
| NOAH total soil water, 0–10 cm | `NLDAS_NOAH0125_H_2_0_SoilM_0_10cm` |

The receipt is `nldas_public_point_catalogue_20261207_r01/receipt.json`, beneath
the runtime root above. Its `giovanni_configured_variables.response` contains
28,975 bytes and 867 supported-ID strings; SHA-256 is
`b7fce83e82211f1f2fb9eed6bd93517a3905c557229cb1d862e9fad68c66d8f8`.
Catalogue membership verifies supported names only, not point values, units,
physical equivalence or historical publication.

No Giovanni point request was made for this service review. The applicable
GES DISC authorization was completed before the successful metadata rerun;
the earlier EULA failure remains preserved in its separate evidence. No
alternative service was used to bypass that agreement. Returned CSV units,
selected coordinates, time convention, missing values and service/source
version would need independent inspection; a CSV header does not replace
native physical qualification. DMR++ is a separate metadata/chunk-description
layer in [OPeNDAP's architecture](https://opendap.github.io/DMRpp-wiki/DMRpp.html).
The initial DMR++ failure did not by itself identify the cause. The bounded
direct-archive diagnostic subsequently reported `EULA Acceptance Failure`;
owner authorization resolved it in the successful repeat. No claim of a
general NASA service outage follows from that sequence.
