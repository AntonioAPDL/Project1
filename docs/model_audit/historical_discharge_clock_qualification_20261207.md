# Historical discharge availability and daily intervals

Date: 7 December 2026, America/Los_Angeles.

Subsequent authorized work: the [USGS UTC daily qualification](usgs_utc_daily_qualification_20261207.md)
retrieved five short subdaily observation windows and repeated only two with
explicit query padding. That later value qualification is separate from the
read-only clock/header audit below. It yielded 12 of 15 days with complete
actual UTC boundaries; it did not replace gauge inputs or establish historical
publication editions. The scope statements below describe this original audit,
not the entire subsequent input-qualification stage.

Scope: read-only inspection of retained sources, extraction code and primary
public documentation. No observations or product series were changed; no
instantaneous discharge series was downloaded, no model was run, and no
missing-data method or new common daily interval was selected. The study clock
remains 23:59 UTC on issue day T, with first target T+1 and common start
1993-01-01. Root-owned metadata captures are separate from the small public
GitHub documentation responses retained for this review.

## Findings that affect the next input release

1. A completed USGS local-day mean labelled T cannot be assumed observed by
   T 23:59 UTC at Big Trees. The local day has not ended. T−1 is the latest
   potentially complete local day, **not** a certified latest published day.
2. The saved NWM and GloFAS forecasts use UTC daily intervals. Pairing them with
   USGS local-day means by a shared date does not establish a common discharge
   target. This needs an explicit interval decision before replacement inputs.
3. New primary NCAR documentation narrows the NWM v2.1 retrospective access
   question: public-access instructions existed before the October 2021 origin.
   The June 2021 origin still lacks a confirmed earlier access record. Neither
   finding certifies that today's retained numerical edition is unchanged.
4. GloFAS consolidated historical discharge and operational initialisation are
   distinct products. An operational model release date or a typical forcing
   delay does not identify the exact consolidated edition available at an origin.

## USGS 11160500: clock, publication and retained provenance

The [USGS Daily Values service documentation](https://waterservices.usgs.gov/docs/dv-service/daily-values-service-details/)
states that date requests use the site's time zone and explains that a current
day's daily statistic generally does not exist until the day is finished. The
[Big Trees site metadata](https://waterdata.usgs.gov/monitoring-location/USGS-11160500/)
lists Pacific Standard Time and daylight-saving observance. These establish a
local-time issue; they do not by themselves resolve whether this particular
historical daily series uses fixed standard-time days or daylight-adjusted
civil days in summer.
The root-owned expanded Site Service capture independently returned `tz_cd=PST`
and `local_time_fg=Y` for 11160500. Its saved response is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/historical_inputs_qualification_20261207_r01/service_clock_probe/usgs_site_timezone_metadata.response`
(SHA-256 `fa0aea7912108cb38d3108524afef72e9a20b6a9038e625f3fdf3fad720593c2`).

Under either convention, T 23:59 UTC occurs during local afternoon on date T,
so the full local-day mean T has not finished. A Pacific fixed-standard day
closes at T+1 08:00 UTC; a daylight-adjusted summer day closes at T+1 07:00 UTC.
January's offset is eight hours under both conventions. The exact historical
daylight-saving convention must be retained explicitly before numerical
reaggregation. A browser display time zone is not evidence of how a daily
statistic was computed.

| Study origin T | Latest local date whose full day could have ended by T 23:59 UTC | Exact latest published daily value/edition available then |
|---|---|---|
| 2021-01-23 | 2021-01-22 | Not established |
| 2021-06-07 | 2021-06-06 | Not established |
| 2021-10-20 | 2021-10-19 | Not established |

These bounds describe interval completion, not a one-day publication guarantee.
Missing transmissions, processing and later revision remain separate. Today's
approved observations or current instantaneous archive cannot reconstruct the
provisional values first available in 2021 without additional provenance.

The project's [USGS downloader](../../scripts/fetch_usgs_daily_flow.py) queries
parameter `00060`, statistic `00003`, and converts cubic feet per second to
m3/s using 0.0283168466. It reduces each original `dateTime` to its calendar
date and retains the qualifiers in its source CSV. It does not preserve
`sourceInfo.timeZoneInfo` or original timestamps in the output metadata. The
shared-history builder subsequently retains a date, value and source ID; it
does not certify original publication times. The saved full-source metadata is:

`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/data_recovery/site=11160500/recovery_run=site11160500_recovery_20260406T185022Z/family=usgs_daily_flow/full_runs/source_native_tranche1_20260406T194500Z/logs/usgs_daily_flow_11160500.meta.json`.

The [official continuous-record page](https://waterdata.usgs.gov/nwis/uv?legacy=1&site_no=11160500)
lists discharge beginning on 1987-10-01. Thus a 1993-based UTC reconstruction is
a plausible route to investigate. The coverage endpoints do not prove complete
subdaily observations, uniform cadence, quality flags, rating stability, or
historical as-of editions. No such reconstruction was qualified in this original
audit; the bounded subsequent reconstruction is documented in the follow-up
linked above.
The root-owned series-catalog capture corroborates this start for parameter
00060, data type `uv`, internal time-series ID 14696. It is saved as
`historical_inputs_qualification_20261207_r01/coverage_conversion/usgs_iv_series_catalog_metadata.response`
under the runtime root (SHA-256
`814ef56283c8c831c5d8bca6f82cca4afa3461035f33f957bfb65971dd59fc08`).
This metadata request retrieved no discharge values.

## What the current product dates mean

The following are local source/code findings, independent of any publication
assumption. The relevant native files are already retained; reading their
headers did not require new model-data retrieval.

| Series | Retained definition | Meaning of date d |
|---|---|---|
| USGS daily mean discharge | Source-reported local daily statistic | A local day whose precise historical DST rule still needs binding |
| NWM operational forecast mean | Latest permitted source issue per target timestamp/member, then arithmetic mean of native discharge samples on the physical scale | Samples within UTC `[d 00:00, d+1 00:00)`; a discrete sample mean, not a certified exact time integral |
| NWM synthetic historical fill | Declared previous-day forecast issue, apart from approved labelled exceptions; same UTC-day sample construction | A predicted discharge product for that UTC date, rather than a gauge observation |
| GloFAS forecast `dis24` | Native 24-hour average with `stepType=avg`; label is issue plus `endStep` minus 24 hours | The start of UTC `[d 00:00, d+1 00:00)` |
| GloFAS consolidated historical `dis24` | Native 24-hour average; extraction uses the native `time` coordinate | In sampled retained shards, native `time` is interval start; validity is the following 00 UTC |

For NWM, inspect [the native-source extractor](../../scripts/origin_bundle_nwm.py)
and, for example,
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/inputs/nwm_additional/origin=2021-06-07/daily_bins.csv`.
The first target is 2021-06-08, with 24 native timestamps 00–23 UTC from the
2021-06-07 12 UTC issue (leads 12–35), for each member. Earlier v2.0 output has
a different sampling cadence, handled explicitly by the extractor. Calendar
coverage is distinct from continuous-time integration accuracy.

The [GloFAS forecast extractor](../../scripts/forecats_extract_glofas_batch.py)
subtracts one day from issue plus forecast step. The [historical extractor](../../scripts/forecats_extract_glofas_historical_point.py)
uses its native `time` coordinate without this forecast-specific shift. Header
inspection corroborated both conventions:

- Historical January, June and October 2021 sample shards contain `dis24`,
  `stepType=avg`, `startStep=0`, `endStep=24`, a 24-hour time-range length, and
  validity at 00 UTC on the following date.
- The first two June 7 operational messages are averages over steps 0–24 and
  24–48 hours, valid June 8 and June 9 at 00 UTC. The latter is the saved first
  future target June 8, covering June 8–9 UTC.

Historical sample ZIPs are under the retained recovery tree's
`family=glofas_historical/full_runs/source_native_tranche1_20260406T194500Z/outputs/historical_zips/`:

- `hist_v21_htessel_cons/year=2021/month=01/hist_v21_htessel_cons_2021-01_d0ea2953c9.zip`;
- `hist_v31_lisflood_cons/year=2021/month=06/hist_v31_lisflood_cons_2021-06_8ac7042b78.zip`;
- `hist_v31_lisflood_cons/year=2021/month=10/hist_v31_lisflood_cons_2021-10_10e9f466bc.zip`.

The operational example is under the same recovery root's
`family=glofas_operational_forecasts/full_runs/glofas_operational_parallel_20260407T023100Z/outputs/download_root/grib/issue_date=2021-06-07/operational_lisflood_2021-06-07_8aee9078a0.grib`.
The existing native-provenance receipt also records the interval-start label
rule and full archive comparisons:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/inputs/evidence/glofas_native_provenance/receipt.json`.
The five headers inspected here and their complete source-file hashes are saved
in `historical_discharge_clock_20261207_r01/native_interval_headers.json` under
the same runtime root. Its SHA-256 is
`fd0d374fb9b14441d19df6dbf348bd3247be9c79dcc8647a1279832173bc7b29`.
Only headers were decoded for this audit; no field-value arrays were evaluated.

## NWM v2.1 retrospective: improved documentation bounds

The [NWS implementation notice](https://www.weather.gov/media/notification/pdf2/scn20-119nwm_v2.1_aad.pdf)
dates operational v2.1 to the April 20, 2021 12 UTC run. This dates operational
forecast production, not public release of the retrospective simulation.
The existing [AWS registry change](https://github.com/awslabs/open-data-registry/pull/1168)
merged November 2, 2021, but is no longer the earliest located access evidence.

The primary NCAR/USGS conversion repository provides earlier dated instructions:

| Dated source | Access statement | What it establishes |
|---|---|---|
| [September 21 README](https://github.com/NCAR/rechunk_retro_nwm_v21/blob/d198b1e62b6ef5062d484f23f7f3365dd59c9845/README.md) | Named Globus data-sharing endpoints, including streamflow `chrtout` | An earlier documented sharing route; exact permissions and numerical edition remain unverified |
| [October 1 README](https://github.com/NCAR/rechunk_retro_nwm_v21/blob/f5c9938ff13ce37113acdd27f3152c06a9f2d395/README.md) | Data accessible through Globus; AWS relocation planned | Do not infer that today's AWS Zarr path was already public in early October |
| [October 19 README](https://github.com/NCAR/rechunk_retro_nwm_v21/blob/1299c2993091e731ef9f80827a060064515a4720/README.md) | Direct public AWS Zarr link and streamflow-store description | A pre-October-20 documented cloud route, stronger than the prior November-only bound |

The last commit has a GitHub-verified commit time of 2021-10-19 18:51:04 UTC.
A query of this repository's current history before June 7 returned no commits;
the repository was created in September. This is not proof that no other
institutional or public v2.1 copy existed in June. Commit dates and present
repository visibility also do not establish exact first public visibility of
every file, uninterrupted access, or unchanged point values. The earliest
located sharing documentation above is an evidence bound, not an inferred
release date for the entire model simulation.

A subsequent root-owned, metadata-only listing located the actual NetCDF
streamflow object `model_output/1993/199301010000.CHRTOUT_DOMAIN1.comp`, with
retained modification time 2021-05-14 11:18:06 UTC and listed size 48,434,391
bytes. Its body was not retrieved. This is more relevant to a possible June
edition than the Zarr store's October metadata, and supersedes relying on a
generic forcing-folder timestamp. It establishes a retained object timestamp,
not first public access, complete 1993–2020 availability, or identity with the
present Zarr point series. The saved listing is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/historical_inputs_qualification_20261207_r01/nwm21_chrt_probe/nwm21_1993_model_output_sample.response`
(SHA-256 `7484965339fee7a7773654638595cd1c042aa14e868ef512ce9d0310c78d532b`).

Small primary GitHub responses, retrieved through the connected GitHub tool,
are preserved outside git at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/historical_discharge_clock_20261207_r01/github_nwm_v21_evidence.json`.
They contain the pinned README texts and dated commit metadata. No large
notebooks or NWM data chunks were retrieved for that investigation.
The evidence file's SHA-256 is
`211d9163d01bcc12e23b3d808fc922d19343465c3296c7bfba1a48bc77298d69`.

## GloFAS historical releases are not operational initialisation

The [official v2.1 description](https://confluence.ecmwf.int/spaces/CEMS/pages/265028752/GloFAS%2Bv2.1)
distinguishes officially released ERA5-forced reanalysis from the operational
initialisation run, which uses timely ERA5T and control-forecast forcing near
real time. These can differ despite sharing a model version. Its quoted
latencies are product descriptions, not per-origin publication receipts.

The [official v3.1 description](https://confluence.ecmwf.int/spaces/CEMS/pages/265028625/GloFAS%2Bv3.1)
documents pre-operational CDS access from April 15, 2021 and operational release
on May 26, 2021. It also explains that forecasts before the pre-release date
were produced retrospectively. This supports existence/access of the product
family before June and October; it does not date every consolidated historical
day in the presently retained 2026 download. A current download's model label,
original target year, and current object timestamp are different from its
first available edition at the study cutoff.

## Source-by-origin availability result

| Origin | Gauge observation endpoint | NWM history | GloFAS consolidated history | Exact common latest eligible historical day |
|---|---|---|---|---|
| 2021-01-23 | Latest potentially finished local day January 22; publication/edition not reconstructed | v2.0 access documentation predates this origin; source-specific as-of edition and forecast-fill publication remain to qualify | v2.1 family released earlier; exact latest then-published consolidated day/edition unknown | Not established |
| 2021-06-07 | Latest potentially finished local day June 6; publication/edition not reconstructed | An actual v2.1 streamflow object has a retained May 14 timestamp; pre-origin public access and correspondence with the current Zarr edition remain unestablished | v3.1 pre-release/release predates origin; recent consolidated-day edition unknown | Not established |
| 2021-10-20 | Latest potentially finished local day October 19; publication/edition not reconstructed | Pre-origin retrospective sharing and cloud-access documentation now located; unchanged numerical edition and later forecast-fill availability still need binding | v3.1 family predates origin; recent consolidated-day edition unknown | Not established |

An issued historical forecast can be known before its predicted day ends; it
must not be subjected to an observed-outcome completion rule merely because it
occupies a historical predictor column. Conversely, its issue date alone is
not a publication-time certificate. Preserve the distinction among observations,
retrospective estimates, and earlier-issued predictions in the new manifest.

## Decisions to resolve before implementation

The common discharge target needs one declared interval. Two routes deserve a
concrete feasibility comparison, without choosing either here:

- Retain UTC-day product targets and investigate reconstruction of UTC-day gauge
  summaries from subdaily discharge. Check 1993 onward coverage, original
  timestamps/offsets, cadence, missing intervals, weighting, quality, units and
  eligible editions before declaring any daily value usable. A UTC reconstruction
  resolves the interval definition; it still does not make the full UTC day T
  observed by 23:59 UTC, because that day ends at T+1 00:00 UTC.
- Retain an explicitly defined USGS local-day response and establish whether
  product forecasts can be constructed for that interval. NWM native samples may
  permit reaggregation; a GloFAS 24-hour mean cannot be shifted exactly by seven
  or eight hours from daily means alone. Any approximate measurement relationship
  requires scientific justification rather than a changed date label.

Lagged UTC weather can be a deliberately specified predictor of a local-day
response; predictor lag is different from asserting that discharge products and
the gauge measure the same daily interval. Retaining source-specific discharge
intervals is a substantive observation-model choice, not a neutral preprocessing
detail.

Separately, the information available at T must be represented per series.
Retaining later gauge observations while a soil product is delayed may require
partial observations or a specified recent-history covariate construction.
Deleting all series after the slowest product's date would discard information;
quietly using completed day-T observations would assert information not yet
available. Neither action is selected here. The current complete finite-input
readers do not by themselves qualify these alternatives. Source clocks and
availability rules must be fixed before parameter selection or full-data pilots.
