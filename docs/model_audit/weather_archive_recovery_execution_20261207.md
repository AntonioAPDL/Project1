# Weather archive recovery and forecast preparation: execution

Date: 7 December 2026, America/Los_Angeles.
Baseline: `746c5e840ebcb623b504ed2d143fefd854973f3c`.
Plan: [historical weather recovery and forecast preparation](weather_archive_recovery_plan_20261207.md).

This preparation investigates historical editions and prepares issued weather
forecasts independently of NASA's outstanding recovery request. It does not
adopt a historical source, construct a replacement model input release, fit a
hydrological model or change the article.

## Results and scope

| Component | Established result | Remaining qualification |
|---|---|---|
| Original NLDAS | Two native FORA hourly files recovered and checked; no Noah file recovered | Complete historical precipitation and soil series remain unrecovered |
| NCAR historical NLDAS copy | 2019 provenance confirmed for reformatted precipitation; only a bounded header read | No soil history; 1980–2018 coverage; `noleap` calendar and transformations preclude treating it as a complete original pair |
| USGS and NOAA leads | USGS catalogue retained; four specific NOAA archive paths return 404 | Catalogue or legacy documentation does not recover native historical inputs |
| ERA5 dated inventory | 58 metadata responses retained; all 999 required month-variable pairs represented | Current numerical editions, native values, interval conversions, compatibility and source adoption remain unqualified |
| Revised GEFS inventory | **51/51** origins inventoried; **354,144/354,144** required GRIB/index entries present | One index has a later retained timestamp; first dissemination remains unproven |
| Revised GEFS complete path | One approved pilot: origin 2021-01-23, issue 2021-01-22; final status **complete**, tasks **3,472/3,472** | This package does not extract complete paths for the other 50 origins |
| Pilot native replay | Final result **verified offline** | Verification must bind the current pilot receipt, three tables, inventory binding and source freeze |
| New model input release | Not completed or adopted | Historical recipe and subsequent scientific decisions remain with the owner |

All earlier 51 cutoff views retain their earlier weather definition. Their
existence is separate from the new 51 inventories and the one numerical pilot.
An inventory covers object presence and retained metadata; it does not provide
the complete weather values for a cutoff.

## Original NLDAS evidence

The two FORA samples are from June 3, 2010, 08 UTC and October 24, 2017,
15 UTC. Their files and NASA XML were retained at immutable Boise State commit
`74d99d990db77b72052b7bad4c402fd8097545d2`, dated November 6, 2017.
Both match the NASA XML file sizes and **POSIX `cksum`** values. Independent
system `cksum` checks reproduce 1,746,266,294 and 3,429,487,192 respectively;
zlib CRC32 is a different checksum convention.

Native decoding checks all 11 GRIB fields per file. For precipitation, the
reference times are one hour before the validity endpoints; the quantities are
hourly accumulated amounts. Units are established by the paired NASA XML,
because ecCodes does not resolve every local parameter name. Exact cell index
44,567 corresponds to nominal indices `[96, 23]`, latitude 37.0625 and longitude
−122.0625. GRIB-1's millidegree coordinate encoding stores 37.063 and −122.063;
the decoder records this quantization explicitly.

These are recovered native **samples**, not recovered years of forcing or
Noah soil moisture. The original-editions-only policy remains unchanged. No
assumption that current NASA NetCDF files preserve the older editions has
been adopted. The finite archive pass made 14 public requests, retaining
**3,579,808 source-body bytes**, below its 5 MB limit.

## ERA5 inventory evidence

The retained inventory covers the candidate January 1993–September 2020
historical segment using `swvl1`, `swvl2` and mean total precipitation rate
`mtpr`. The actual boundary remains the unapproved candidate **2020-09-25**.
There are **1,345 listed files**: 1,332 overlap the candidate historical
segment, one precipitation partition supplies December 1992 boundary metadata,
and 12 later files are excluded from the proposed segment. Multiple
precipitation partitions explain why file counts differ from the **999
month-variable coverage pairs**. Listed archive dates precede the first study
cutoff for the candidate segment and its boundary carry-in; this statement does
not extend to every later file printed on those annual pages.
The latest required listed archive date is January 5, 2021; the December 1992
carry-in is dated July 4, 2019. These dates do not establish unchanged file bytes.

The 58 successful metadata responses (57 listings and one replacement notice)
total **9,734,886 bytes**. Preliminary
discovery and failed listing responses are retained and counted separately in
the package accounting. No numerical ERA5 weather series was downloaded.
All 206 entries in NCAR's
[April 2021 corruption notice](https://gdex.ucar.edu/news/data-corruption-of-206-ncar-rda-era5-grids/)
were reviewed. Three involve `swvl1`, in 1981, 1983 and 1991; none overlaps the
candidate 1993–September 2020 segment. This notice does not establish the
absence of every other replacement.

Public THREDDS metadata access was demonstrated without downloading global
monthly fields. Native metadata identifies volumetric soil units and mean
precipitation-rate units; it also records conversion from original GRIBs.
The catalogue says corresponding original GRIB files are retained on HPSS,
but original checksums were not recovered. Numerical editions, rate intervals,
boundary valid times and UTC daily integration still need qualification.
ERA5 remains an alternative under investigation.

The final offline parser verifies the captured specification digest and exact
agreement with the supplied specification before interpretation. It freezes
its own code and helper source. Its records and scientific summary match the
initial analysis exactly; both analyses remain preserved.

ERA5's 0–7 cm first soil layer differs from the required 0–10 cm quantity.
Combining it with the 7–28 cm layer requires a vertical-profile assumption.
Before adopting that approximation, a bounded alternative feasibility study
could examine [CFSR](https://gdex.ucar.edu/datasets/d093000/) and
[CFSv2](https://gdex.ucar.edu/datasets/d094001/detailed_metadata/), whose
catalogues include native 0–10 cm soil quantities. Individual original editions,
archived timestamps and the [2011 transition](https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system)
would still need qualification. This is a possible next investigation, not an
authorized new acquisition campaign or source decision.

## GEFS inventories and the single pilot

The 51 origins require 177,072 native objects plus their indexes, hence
354,144 archive entries. All are present. **50/51** origins pass the current
strict retained-timestamp check for both GRIBs and indexes.

The exception is origin **2021-02-22**, previous-day issue **2021-02-21**,
member 24, lead 114 hours. Its index was modified on
**2021-04-06 at 03:23:03 UTC**, while the corresponding GRIB retains
**2021-02-21 at 04:32:19 UTC**. The later index timestamp must not be described
as an absent forecast or a later-issued GRIB. Under the current strict rule it
remains an unresolved index qualification; no exception has been adopted.
The complete inventory consumed **148,845,677 source-body bytes**. Retained
modification dates remain distinct from proof of first dissemination.

The approved pilot covers target days **2021-01-24 through 2021-02-20**.
Its final UTC interval ends on February 21 at 00 UTC. Each of 31 members
requires 112 six-hour endpoints, from lead 54 through lead 720 hours:
3,472 tasks and 6,944 selected precipitation/soil records. A complete result
must contain **868 member-day rows and 28 ensemble means**. Precipitation is
the sum of four disjoint six-hour amounts; soil is the mean of four
right-endpoint states for the 0–0.1 m layer. Ensemble means use all 31 members
on the physical scale.

Final pilot counts: **6,944 native records,
868 member-day rows and 28 means**.
Final pilot transfer: **661,934,700 observed bytes;
661,934,700 conservatively charged bytes**.
Final offline replay: **verified: 6,944 fields, 868 member-days and 28 means; zero network requests; 101.12 seconds**.
The remaining 50 full paths require a later acquisition decision and budget.

The pilot was resumed after a transport-only optimization: a single persistent
HTTP pool replaces repeated connection setup. The original collector and its
specification remain frozen. Both transports use the same exact field ranges,
native validation and cumulative allowance. The initial receipt and adapter
amendment are retained, including source identities and transport versions.
Automatic retries, redirects and response decoding are disabled by the adapter.

Review identified a serialization issue for future uninterrupted captures:
dictionary insertion order could produce a different CSV header after a
JSON-cache round trip. The capture checkout is preserved at `72d104a`; a
separate checkout corrects future serialization using canonical columns and
explicit schema checks. The current resumed pilot is unaffected because its
first task was read from the sorted cache before final tables were written.
Its replay uses the unchanged captured implementation. Numerical extraction
and aggregation are unchanged by the serialization correction.

The initial start-to-finish extraction took **50 minutes 56 seconds**, including
the interruption and transport amendment. The pooled segment took **39 minutes
49 seconds** for 3,023 new tasks. The native replay took **101.12 seconds** and
finished on December 7 at **22:49:57 Pacific**. Source identities and the pilot
receipt remained unchanged during replay.

At this pilot's transfer cost, the remaining 50 complete paths would require
approximately **33.10 GB** of source bodies, including **32.19 GB** of native
messages. Compression, retries and processing time vary between origins; this
is an acquisition estimate, not an approved campaign or a guaranteed duration.
For subsequent fitting, the pilot's final 28-day mean table occupies only
**3,814 bytes**. Keep numerical input tables and provenance separate from the
large global-field messages. A future acquisition proposal should specify
batch size, compact retention and the treatment of raw messages after successful
verification; no current native evidence is removed by this stage.

## Reproducibility, resources and preservation

The owner approved a **1,500,000,000-byte** preparation package: older ERA5
metadata, all-51 GEFS inventories and one complete GEFS pilot. The internal
NLDAS limit is 5 MB. At most two download workers, at most 2 GiB retained output
and a 20 GiB free-space reserve apply. Failures, partial reads and explicit
resumes count; uncertain reads receive conservative charges. Earlier stages'
known 74,299,500 bytes remain separately reported. Authentication, transport
overhead and public research tools are named accounting exclusions.

Final package accounting and retained storage at the combined-report snapshot:
**829,893,452 observed bytes;
829,893,452 charged bytes;
958,676,966 retained bytes**.
All 12 known source-capture receipts are included, including failed discovery
attempts. Accounting is complete, and the free-space reserve is satisfied.
The [machine-readable report](weather_archive_recovery_execution_20261207.json)
retains the exact evidence identities and accounting entries.

Raw evidence, executed-source snapshots, configurations, request ledgers,
hashes and approval records are outside git under:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  weather_archive_recovery_20261207_r01/
  gefs_prior_cycle_preparation_20261207_r01/
```

The completed NLDAS capture remains unchanged. Its final parser and transport
guards are retained as a separate versioned analysis source. The GEFS wrapper
requires the frozen specification and sources on resume and retains cumulative
charges and failed attempts. A completed pilot is independently redecoded
without network access; daily tables must reproduce their native values.

From the repository root, these commands inspect the declared preparation
without launching new retrievals or model fitting:

```sh
python3 scripts/qualify_nldas_recovery_archives.py plan
python3 scripts/prepare_gefs_prior_cycle_release.py plan
python3 scripts/prepare_gefs_prior_cycle_release.py status
```

The existing capture binds its executed source and configuration paths. Replay
it from the preserved capture checkout using the ecCodes environment:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python \
  /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/weather_archive_recovery_20261207/scripts/prepare_gefs_prior_cycle_release.py \
  verify \
  --configuration /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/weather_archive_recovery_20261207/config/gefs_prior_cycle_preparation_20261207.json
```

The final bound replay receipt supplements that command's result with exact
current evidence identities. The combined report is reproduced with
`scripts/report_weather_archive_preparation.py`, its committed configuration,
the runtime root and a **fresh** output directory. Preserve completed evidence
and earlier reports rather than overwriting their recorded identities.
Future captures require a fresh output directory; the existing pilot is not
an output location for the corrected serializer.

For example, reproduce the combined status and accounting in a fresh directory:

```sh
python3 -B scripts/report_weather_archive_preparation.py \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime \
  --output-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_archive_recovery_20261207_r01/report_replay_01
```

The retained `final_report_r01/summary.json` supplies the original evidence
identities and receipt accounting. `era5_final_qualification_r01/qualification.json`
records the hardened-parser parity; `era5_inventory/known_notice_review/review.json`
and `era5_inventory/native_access_feasibility.json` hold the supplementary ERA5
checks. `gefs_offline_replay.json` binds the full native replay. Scientific
results and body totals reproduce; report times and storage snapshots reflect
the time of the new report.

Validation: NLDAS focused tests **46 passed**; combined-report focused tests
**31 passed**. Final package checks: **350 combined checks plus 43 NetCDF/authentication regressions passed (393 total; no failures or skips)**.
The first aggregate attempt lacked `netCDF4` in the GRIB environment, so the
existing NetCDF regression tests use the existing Earthdata environment.
A subsequent run exposed a synthetic reporting fixture inheriting the real
receipt manifest. The fixture now declares its own accounting scope; tests of
missing receipts and conservative accounting remain in place. The earlier
failure logs are retained with the final passing results.
Branch: `audit/weather-archive-recovery-20261207`. The captured collector is
retained at `72d104a`; the future CSV correction is a separate commit.
`weather_archive_recovery_20261207_r01/publication_r01.json` records the tested
publication revision, pull request, merge revision and local main verification.
Existing reference inputs, fits, user files and the article remain protected;
this stage authorizes no new hydrological fits or article-result replacement.

## Decisions before further numerical work

1. Select the historical source and acceptable edition evidence, using the
   original-editions-only decision unless explicitly revised.
2. Select spatial support, the soil-depth definition, historical boundary and
   recent-history rule. The September 25 boundary and d−2 historical GEFS rule
   remain candidates.
3. Resolve the one later index independently of the timely forecast GRIB.
4. Approve a measured acquisition budget for remaining numerical history and
   full forecast paths; inventory completion alone does not authorize them.
5. Complete gauge availability/quality and weather-conditioning choices, then
   agree on the statistical selection protocol and numerical settings.
6. Qualify the selected release and all nine model consumers before requesting
   named, resource-bounded full-history fitting approval.

If another historical source is selected, revise the source-specific readiness
contract explicitly. Do not mark original NLDAS recovery complete to admit an
ERA5 or CFS alternative.
