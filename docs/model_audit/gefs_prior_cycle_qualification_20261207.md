# Qualification of the previous-day GEFS candidate

Date: 7 December 2026, America/Los_Angeles.

The previous-day 00 UTC GEFS candidate passed the bounded archive-access and
native-field checks for three calibration origins. Its new date-aware
aggregation passed synthetic completeness and arithmetic checks. This does not
constitute a replacement weather release: full 31-member native series were
not retrieved, no real 31-member daily mean was qualified, original publication
remains distinct from retained archive timestamps, and historical weather is
not selected. All 51 existing prepared views and reference results are preserved.
No hydrological model was fitted or article file changed.

The user authorized qualification of this candidate while retaining the
23:59 UTC information cutoff on study issue day T. The first target remains
T+1. This stage therefore examines an earlier weather issue rather than changing
the study clock. The [local inventory](source_qualification_local_inventory_20261207.md)
records why the same-day extended-lead outputs required this investigation.

## Implemented contract

The new [module](../../scripts/origin_bundle_gefs_prior_cycle.py) is separate
from the existing builder. Its identifier is
`gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h`, manifest schema 1.

| Quantity | Meaning |
|---|---|
| `study_origin` | Hydrological issue day T |
| `weather_issue_date` | Calendar day T−1; weather initialization at 00 UTC |
| Information cutoff | T 23:59 UTC, unchanged |
| Targets | 28 UTC days T+1 through T+28, labelled by interval start |
| First target | Begins 48 hours after weather initialization; endpoints 54, 60, 66, 72 hours |
| Last target | Ends at weather lead 720 hours |
| Required native endpoints | 54–720 hours, every six hours; 112 endpoints |
| Members and coverage | Exactly members 0–30; 3,472 object tasks; 6,944 native field rows per origin |
| Precipitation | Surface APCP; sum four disjoint six-hour accumulations within each member, mm |
| Soil | SOILW 0–0.1 m below land; mean four six-hour right-endpoint values, m3/m3 |
| Final mean paths | Arithmetic mean of all 31 daily member values, on the physical scale |
| Spatial support | Existing fixed 0.5-degree cell 37 N, 238 E |

No soil value at lead 48 is required for the declared right-endpoint statistic.
The new module does not relabel a legacy `origin` field. Native records carry
both dates and retain the actual source URL and decoded GRIB initialization.
Mixed issues, cycles, shifted intervals, wrong members, duplicate or missing
records, invalid units/depths, nonphysical values, and retained timestamps after
the information cutoff are rejected. Incomplete native coverage cannot be
promoted to complete daily member means.

The standalone commands are `plan` (default; no network), `inventory` (bounded
metadata), `probe` (the twelve explicitly authorized sparse tasks only), and
`qualify` (offline aggregation of a complete new-contract native CSV). There is
no full-grid retrieval command. The old `origin_bundle_gefs.py` and its
696-hour default remain unchanged. The new candidate has not been connected
to the frozen 51-origin catalogue or the historical-weather reader.

## Completed evidence

All paths in this section begin with
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`.

| Check | Result | Evidence directory |
|---|---|---|
| Synthetic date, coverage, physics, mean, budget and compatibility checks | 59 tests passed in 8.83 seconds | `tests/python/test_origin_bundle_gefs_prior_cycle.py` in the repository |
| Complete required-object inventories for three previous issues | 20,832/20,832 GRIB objects plus indexes present; zero missing; zero retained timestamps after the deadline | `source_readiness_prior_cycle_inventory_20261207_r01/` |
| Initial native feasibility probe | 12 tasks; 24 decoded field records; physical layer checked against public index | `source_readiness_prior_cycle_pointprobe_20261207_r01/` |
| Stronger native layer qualification | Same 12 tasks; 24 fields; independent decoded surface/depth checks and retained raw messages | `source_readiness_prior_cycle_pointprobe_20261207_r02/` |
| Local replay and numerical parity | All 24 values and 14 additional physical/source fields identical to r01; raw-message hashes, decoded values and layer evidence reproduced without requests | `source_readiness_prior_cycle_pointprobe_20261207_r02/verification.json` |

Each origin inventory includes 6,944 required GRIB objects/indexes. The 112
required leads for each member correspond to two files per object (GRIB and
index), not 6,944 distinct forecast times. There were twelve listing pages per
origin, 36 requests in total. The inventories also retain the exact selected
keys, sizes, ETags and modification times and every raw listing response.

| Study origin | Weather issue | Required files present | Latest retained modification time over all required files |
|---|---|---:|---|
| 2021-01-23 | 2021-01-22 | 6,944 | 2021-01-23 02:22:24 UTC |
| 2021-06-07 | 2021-06-06 | 6,944 | 2021-06-07 02:24:40 UTC |
| 2021-10-20 | 2021-10-19 | 6,944 | 2021-10-20 02:26:21 UTC |

All these retained times precede T 23:59 UTC. This establishes current archive
coverage and historical timestamps for the required objects. It does not
independently identify first operational dissemination or prove that an archive
object has never been revised.

The native probe used members 0 and 25 at leads 54 and 720 for each of the
three issues. Each of its twelve tasks retrieved only the indexed SOILW and
APCP messages through verified byte ranges. No global GRIB file was downloaded.
The r02 probe independently decoded all twelve soil layers as 0–0.1 m and all
twelve precipitation fields as surface quantities. Its values span 0–1.3 mm
per six-hour precipitation interval and approximately 0.071–0.274 soil-water
fraction. These sparse values are retrieval/definition evidence, not a weather
skill assessment or seasonal comparison.

### Decoded layer interpretation

The wrapper checks the native fixed-surface codes rather than relying on index
text or the convenience `topLevel`/`bottomLevel` keys. In
[ECMWF's GRIB2 Code Table 4.5](https://codes.ecmwf.int/grib/format/grib2/ctables/4/5/),
code 1 denotes the ground/water surface, code 106 denotes depth below land in
metres, and 255 denotes a missing surface. For SOILW, both bounding surfaces
must be code 106 with depths 0 and 0.1 m; for APCP, the first surface must be 1
and the second 255. Both soil-depth units must be metres.

[Product Template 4.0](https://codes.ecmwf.int/grib/format/grib2/templates/4/0/)
identifies each fixed surface's scale factor and scaled value. Depth is computed
as scaled value times 10 to the negative scale factor, consistent with
[ECMWF's ecCodes implementation](https://raw.githubusercontent.com/ecmwf/eccodes/develop/src/eccodes/accessor/FromScaleFactorScaledValue.cc).
Synthetic in-memory GRIB tests reject 0.1–0.4 m and 0–1 m soil layers and reject
using soil-layer messages as surface precipitation. The unchanged older
extractor continues to check grid, variable, units, source date/member, and
six-hour time statistics; the new wrapper adds this independent layer evidence.

## Resource accounting and provenance

| Retrieval | Response-body bytes read | Cap | Workers | HTTP errors |
|---|---:|---:|---:|---:|
| Three full metadata inventories | 9,302,871 | 20,000,000 | 1 | 0 |
| Initial sparse probe r01 | 2,387,337 | 50,000,000 | 2 | 0 |
| Layer-qualified repeat r02 | 2,387,337 | 10,000,000 | 2 | 0 |
| Total for these three executions | 14,077,545 | Within the parent's combined 100 MB stage allowance | At most 2 concurrent workers | 0 |

The r02 repeat was charged within the original combined native-probe allowance,
not as another full-campaign permission. Its 24 selected messages are retained
outside git, named by SHA-256, with source-object URLs and byte ranges. Every
native request, response header, byte charge, and error is recorded in
`requests.jsonl`; sums reconcile to the receipts. A 20 GiB free-space reserve
is required before a fresh output directory is created.

A peer review identified a failure-budget improvement after the successful r01
executions: a streaming exception can hide partially consumed bytes that were
not returned as a complete chunk. The final module conservatively charges the
unspent bounded reservation before retry/release. Listing read failures receive
the same treatment. It records observed bytes separately from uncertain error
allowances. Focused tests cover both failed listing reads and failed native
attempts. The r02 execution had no errors, so its uncertain allowance was zero.

The successful r01 script was preserved, unchanged, **after** execution and
before edits as `executed_prior_cycle_source.py`, with an explicitly dated
`executed_source_preservation.json` in each r01 directory. The original receipts
remain immutable. Their executed source SHA-256 is
`31ef0b0214ace1c39507307ff641e15198254b5e21f8eb1bdfc0f2e62cc50db4`.
For r02, the final module and both reused helpers were copied to
`source_readiness_prior_cycle_pointprobe_20261207_r02_sources/` **before the
command**, and that frozen module was executed. It additionally froze its
sources inside the output directory before the first request. The final module
SHA-256 is `1d3d9e846e492a17f8abf18f4244b714f6e0f521900b64c573417ef24a6f407c`.

Key receipt hashes are:

- Inventory `receipt.json`:
  `6c02d0a375e62680eae8918b5f3525ed6eb7ae18c00ee5419ab588a36a55e753`.
- r02 probe `receipt.json`:
  `c2e820f59eab5f79fd7bf12ad7f7908dd28c9f4b7c775ff13ddef2e479903ae3`.
- r02 `native_points.csv`:
  `6a5969c07b912afe4d116f6cd00788f7c54589b49e818dd32b1ce3e32047df5a`.

## Reproduction commands

These exact commands produced the bounded evidence. Existing output directories
must not be reused; a deliberate rerun needs a new versioned directory and its
own approved resource scope. The sparse probe does not qualify full member means.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q tests/python/test_origin_bundle_gefs_prior_cycle.py

PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/origin_bundle_gefs_prior_cycle.py inventory \
  --output-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_readiness_prior_cycle_inventory_20261207_r01 \
  --maximum-payload-bytes 20000000

PYTHONDONTWRITEBYTECODE=1 python3 -B /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_readiness_prior_cycle_pointprobe_20261207_r02_sources/origin_bundle_gefs_prior_cycle.py probe \
  --output-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_readiness_prior_cycle_pointprobe_20261207_r02 \
  --maximum-payload-bytes 10000000
```

The inventory execution used its preserved r01 source, while the final command
uses the stronger frozen r02 source. Reading the retained r02 messages can
reproduce decoded values and layer fields without another network request.

## Remaining qualification and next decision

The candidate now has a concrete date/lead definition, complete object-coverage
metadata for three origins, and independently checked native sample fields.
Next, resolve historical weather eligibility and its recent-history rule,
first-dissemination evidence/assumptions, and the source/feature recipe. If this
candidate is selected for the study, qualify its required objects across all
51 origins and obtain a separately bounded preparation scope before extracting
the complete native paths. A complete new-contract input release and consistent
reader changes must precede fitting.

The earlier weather issue may have different predictive quality; this stage
does not claim equal skill. No statistical adjustment, new historical provider,
lambda, discount, prior scale, c/epsilon, or real-data model configuration was
selected. Full-history pilots, parameter selection, assessment, and reference
replacement remain later approved stages. No additional retrievals are running
for this bounded qualification.
