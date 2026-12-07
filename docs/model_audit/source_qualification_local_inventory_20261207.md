# Local inventory for historical source qualification

Date: 7 December 2026, America/Los_Angeles.

Subsequent decision: the user accepted qualification of the previous-day GEFS
candidate described below. Its [qualification report](gefs_prior_cycle_qualification_20261207.md)
and the [stage evidence index](source_readiness_next_stage_20261207.json)
record the new work separately; the original 51 views inspected here remain
unchanged.

Scope: read-only inspection of saved inputs, manifests, native point records,
and current readers. No network requests, hydrological fits, source changes,
or article edits were made. This records what is present and what remains to
be established before the next input release. It does not select a weather
provider or authorize a full-history pilot.

## 1. Verified preparation state

The current catalogue is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_preparation_20261207_r01/inputs/catalogue.json`.
Its SHA-256 is
`8b23e528826ba712564c5c5b9519adf9a95c5c0701ffedb4a1e4d3bd99200b4c`.
All 51 referenced origin manifests were independently read and checked against
their recorded byte counts and SHA-256 hashes. Their roles are 21 calibration,
3 separation, 23 assessment, and 4 illustration. Every manifest starts its
history on 1993-01-01. This is a prepared-data release, not certification of
historical publication or permission to fit.

The three proposed source-feasibility origins are all calibration origins:

| Issue day T | Historical rows, including T | Recorded operational NWM / GloFAS | First / last future weather target |
|---|---:|---|---|
| 2021-01-23 | 10,250 | 2.0 / 2.2 | 2021-01-24 / 2021-02-20 |
| 2021-06-07 | 10,385 | 2.1 / 3.1 | 2021-06-08 / 2021-07-05 |
| 2021-10-20 | 10,520 | 2.1 / 3.1 | 2021-10-21 / 2021-11-17 |

Their manifests are under the catalogue directory as
`origin=YYYY-MM-DD/manifest.json`. Their hashes, respectively, are
`03bd6442ff3ecacee6ebbfc939d17bfb0b8683782e44647ba611e6f9e9fdd268`,
`701b0e59336eed3342aec06339b5d377652d7494dfbddc086253627905c51034`,
and `543bdc8537c3d52eaefde47b450ef1d21e66c250ad3f6028b8b2472f8a1c9b63`.
Resolve the authoritative origin identities from the catalogue before use.

For the three feasibility dates, all 18 referenced history, forecast, and
verification CSV files were additionally checked against their manifest
identities. Each weather file contains 868 member-days (31 members × 28 days)
and 28 means. Independent arithmetic-mean reconstruction using `math.fsum`
agreed within 1.78e-15 in physical units. This checks retained values and
aggregation; it does not establish their original publication times.

## 2. Exact local paths and contracts

Define the following path prefixes for the tables below:

- `R=/data/muscat_data/jaguir26/project1_ucsc_phd_runtime`
- `P=$R/origin_input_bundles_20261206_r01`
- `C=$R/calibration_preparation_20261207_r01/inputs`
- `H=$R/origin_input_bundles_common1993_20261206_r01`

These names are documentation shorthand, not environment variables set by this
audit. Resolve every file through its manifest before use.

| Origin | Saved history | Saved future weather mean | Native GEFS point records |
|---|---|---|---|
| 2021-01-23 | `$H/origin=2021-01-23/history.csv` | `$P/bundles/origin=2021-01-23/inputs/covariates_forecast_mean.csv` | `$P/gefs_reused/origin=2021-01-23/native_points.csv` |
| 2021-06-07 | `$C/origin=2021-06-07/history.csv` | `$C/origin=2021-06-07/covariates_forecast_mean.csv` | `$C/origin_input_bundles_gefs_15day/origin=2021-06-07/native_points.csv` |
| 2021-10-20 | `$H/origin=2021-10-20/history.csv` | `$P/bundles/origin=2021-10-20/inputs/covariates_forecast_mean.csv` | `$P/gefs_v03/origin=2021-10-20/native_points.csv` |

Shared historical definitions and source identities are recorded in
`$C/history_registration.json`, SHA-256
`62a1d65a5f401a8c0d36a683e29f2c58b84aa9d17af9a14ac98f30e3a8b52fba`.
The selected history policy is `version_matched_synthetic`. Shared weather
components are `$P/history_final/components/ppt.csv` and `soil.csv`; their
source files are under
`$R/multimodel_v8_he2_publication_shared_inputs_20260510/supporting_inputs/covariates/`.
The intended soil-generation script is
`/data/muscat_data/jaguir26/antonio-aguirre.github.io/scripts/build_era5_soil_moisture_point_series.py`.
That script documents a definition; it does not recreate every saved historical
source byte or prove its publication edition.

| Input | Existing physical/spatial definition | Daily convention | Remaining qualification |
|---|---|---|---|
| Historical precipitation | PRISM point precipitation; source ID `prism_ppt`; mm/day | Source-reported daily dates; PRISM day ending 12 UTC, as documented in the preceding source review | Recover original edition and exact selected cell/support; reconcile with forecast interval |
| Historical soil | ERA5-Land `swvl1`, top 0–7 cm; nearest point to site 37.0443931 N, 122.072464 W; m3/m3; ID `era5_land_soil` | Mean of hourly samples within source calendar date | Exact retained cell, original edition, and latest eligible date at each origin |
| Future precipitation | GEFS 00 UTC run, fixed 0.5-degree cell 37 N, 238 E; surface `APCP`; mm | Sum of four disjoint six-hour accumulations per UTC target day, then mean of all 31 members | Original publication of all required members/leads before the information cutoff |
| Future soil | Same GEFS cell/run; `SOILW`, 0–0.1 m below ground; proportion | Mean of four six-hour right-endpoint values per UTC target day, then mean of all 31 members | Same publication check; depth/support compatibility with the chosen history |
| Historical gauge | USGS 11160500 mean discharge; m3/s; ID `usgs_daily_flow` | Source-reported daily date, preserved | Daily interval/timezone, publication delay, provisional/revised edition; especially day T |
| Historical discharge products | NWM version-matched retrospective plus labelled issued-forecast gap fills; GloFAS historical HTESSEL/LISFLOOD components | Existing saved daily conventions | Original retrospective availability, exact interval, and operational-versus-consolidated provenance |

The GEFS contract identifier is
`gefs_point_daily_v2_calendar_start_utc_common_6h`. Target T+1 means
`[T+1 00:00 UTC, T+2 00:00 UTC)`, with right endpoints 30, 36, 42 and 48 hours
from issue T 00 UTC. The 28th target requires lead 696 hours. Each native point
file has 7,223 rows: 3,627 soil values and 3,596 precipitation accumulations.

For June and October, the read-only SQLite ledgers contain 3,627 successful
tasks per origin, 31 members, leads 0–696 hours. June's ledger is
`$C/origin_input_bundles_gefs_15day/native.sqlite`; October's is
`$P/gefs_v03/native.sqlite`. Use SQLite `mode=ro`. January's final native records
were reconstructed from retained original caches and public accumulation
indexes, rather than this campaign's original `gefs/native.sqlite` ledger.

## 3. A newly identified publication-time question

The study's agreed information cutoff is 23:59 UTC on issue day T. Retained
archive timestamps require a specific follow-up before the complete 28-day,
31-member predictor path is certified under that rule:

| Origin | Available timestamp field | Rows with timestamp | Rows later than T 23:59 UTC | Latest recorded timestamp |
|---|---|---:|---:|---|
| 2021-01-23 | `index_last_modified`, APCP only | 3,596 | 364 | 2021-01-24 02:19:24 UTC |
| 2021-06-07 | `last_modified`, both fields | 7,223 | 728 | 2021-06-08 02:16:01 UTC |
| 2021-10-20 | `last_modified`, both fields | 7,223 | 728 | 2021-10-21 02:19:03 UTC |

In all three cases the late rows correspond to members
`0,25,26,27,28,29,30` and every six-hour lead from 390 through 696, inclusive.
This is 52 leads × seven members: 364 rows per field. The first affected
target is day 16. January's 3,627 soil rows do not retain a corresponding
object timestamp, so their availability is unresolved rather than established
by the precipitation-index times.

These are retained object/index metadata, not a direct record of first
operational dissemination. Considered alone, they could reflect archive
ingestion and would not prove that operational users lacked the forecasts.
The parallel official-source investigation identified the NWS GEFSv12
[implementation notice](https://www.weather.gov/media/notification/pdf2/scn20-75gefs_v12_changes.pdf),
sections E-2 and E-3, describing delayed production of 00 UTC days 16–35 outside
the primary run window. See the companion
[archive-access update](weather_archive_access_update_20261207.md) for the
verified schedule and implications. The two independent evidence types make
complete day-16-onward availability a substantive timing question. Initialization
at T 00 UTC does not establish publication by T 23:59 UTC. Retain the approved
cutoff and all 31 members while the timing decision is resolved. A later cutoff,
shorter horizon, different issue/member rule, or explicit availability assumption
requires a separate decision; none is adopted here.

Historical NWM availability has a separate gap. The saved June/October histories
use NWM v2.1, whereas the current dated public-registry evidence for its
retrospective is 2 November 2021. That establishes documentation by November,
not absence before then. Earlier release evidence is still needed for those
origins. The January v2.0 registry records precede its origin, but do not
certify that current numerical values are unchanged. See the saved
[publication-recovery receipt](historical_publication_recovery_receipt.json).

## 4. Integration implications

The current [input reader](../../R/calibration/input_contract.R) explicitly
requires historical source IDs `prism_ppt` and `era5_land_soil`, complete dates,
and finite nonnegative covariates. Source alternatives are not an existing
drop-in interface. A selected alternative needs a new versioned recipe and
declared physical definitions; changing a source ID merely to pass the old
reader would misstate provenance.

The reader permits an earlier common historical endpoint, but that is not a
qualified method for retaining current gauge observations while soil has a
longer publication lag. Decide and qualify a recent-history rule: it must state
which covariate values are known, predicted, carried forward, or latent and how
they enter direct regression, the transfer transition, and uncertainty. Do not
truncate every series to the slowest soil product or impute silently. The nine
model variants then need consistent qualification under that declared rule.

PRISM/GEFS intervals cannot be aligned by changing date strings. A 0–7 cm soil
measurement cannot be converted to a 0–10 cm layer from one layer alone without
additional assumptions. Historical z-scoring does not resolve either issue.

No NLDAS point cache or GEFS reforecast point cache was identified by a filename
inventory of this project's runtime tree. This bounded search does not rule out
copies outside the reviewed tree or under unrelated names.

## 5. Bounded next preflight specification

1. **Reuse before retrieval.** Bind the three manifests and retained native
   records above. Do not redownload the existing 31-member future paths.
   Keep assessment verification and hydrological scores out of this stage.
2. **Metadata first.** Prepare a source-by-origin ledger with product, edition,
   target interval, release timestamp/evidence, location/cell, units/depth,
   accessible archive endpoint, eligible historical end, and unresolved fields.
   Distinguish an explicit unavailable item from absence of evidence. Resolve
   the GEFS extended-lead timestamps and early NWM v2.1 retrospective evidence.
3. **Specify missing point samples before requesting them.** For each candidate
   archive, require a named object/subset endpoint and variables, interval,
   model/edition, expected response size, and a verifiable time/depth/grid
   contract. Use at most two retrieval workers and one numerical thread.
   Enforce a cumulative ceiling of 100,000,000 response-body bytes across
   metadata, redirects, failed responses, and native samples, with a 20 GiB
   free-space reserve. Stop before issuing a request whose bounded response
   cannot fit the remaining allowance. No complete global-file fallback.
4. **Use tiny feasibility windows, not calibration evidence.** At most one
   seven-day historical point window associated with each of the three
   calibration origins, and only for a source whose edition can plausibly be
   eligible. These can test retrieval and definitions; they cannot establish
   seasonal equivalence or justify a statistical correction. Prefer eligible
   pre-origin windows. Establish late-2022 edition status from metadata without
   examining assessment performance.
5. **Retain compact evidence.** Save response hashes/byte charges, original
   request and final URLs, raw metadata headers, selected values, time/grid/depth
   fields, extractor source hash, and an append-only request ledger. A fresh
   runtime directory must be used; the 51 prepared views remain immutable.
   Avoid copying shared 1993 histories or large SQLite ledgers into each receipt.
6. **Return one concrete recipe for agreement.** State any unresolved
   original-release assumptions, recent-history rule, adjustment scope, and
   implementation changes before producing a replacement input release. Then
   qualify it with bounded checks before considering an approved full-history
   timing pilot. Numerical tuning and full refits remain later stages.

This preflight is a resource specification, not a claim that 100 MB suffices
for any candidate provider. If a valid point endpoint cannot satisfy it,
report the actual minimum feasible request and obtain a scoped decision.

## 6. Reproduce the key local checks

Run from a shell with `python3` available. All opens are read-only. This uses
only the Python standard library and does not import model fitting code.

```python
import collections, csv, hashlib, json, math
from pathlib import Path
from datetime import datetime
from email.utils import parsedate_to_datetime

runtime = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
root = runtime / 'calibration_preparation_20261207_r01/inputs'
catalogue = json.loads((root / 'catalogue.json').read_text())
roles = collections.Counter()
for item in catalogue['origins']:
    rec = item['manifest']
    raw = Path(rec['path']).read_bytes()
    assert len(raw) == rec['bytes']
    assert hashlib.sha256(raw).hexdigest() == rec['sha256']
    assert json.loads(raw)['start'] == '1993-01-01'
    roles[item['role']] += 1
print(len(catalogue['origins']), dict(roles))

folders = {
    '2021-01-23': 'origin_input_bundles_20261206_r01/gefs_reused',
    '2021-06-07': 'calibration_preparation_20261207_r01/inputs/origin_input_bundles_gefs_15day',
    '2021-10-20': 'origin_input_bundles_20261206_r01/gefs_v03',
}
for origin, folder in folders.items():
    manifest = json.loads((root / f'origin={origin}/manifest.json').read_text())
    refs = [('history', manifest['history_file'])]
    refs += list(manifest['forecast_and_verification_inputs'].items())
    for label, rec in refs:
        raw = Path(rec['path']).read_bytes()
        assert len(raw) == rec['bytes']
        assert hashlib.sha256(raw).hexdigest() == rec['sha256']
    path = runtime / folder / f'origin={origin}/native_points.csv'
    with path.open() as handle:
        rows = list(csv.DictReader(handle))
    cutoff = datetime.fromisoformat(origin + 'T23:59:00+00:00')
    late, dated = [], []
    for row in rows:
        stamp = row.get('last_modified', row.get('index_last_modified', ''))
        if stamp:
            dt = parsedate_to_datetime(stamp)
            dated.append(dt)
            if dt > cutoff:
                late.append(row)
    print(origin, len(rows), len(dated), len(late), max(dated).isoformat(),
          sorted({int(x['member']) for x in late}),
          sorted({int(x['lead_hours']) for x in late}))
```

The future-mean reconstruction additionally grouped each saved member table by
`target_date`, required exactly members 0–30, and compared each saved mean with
`math.fsum(member_values)/31` for precipitation and soil. No scores or model
parameters were selected by these checks.

## 7. Previous-day GEFS issue: a bounded candidate to investigate

A candidate that preserves the agreed information cutoff is the preceding
day's GEFS 00 UTC issue. This is **not selected** and does not establish a
complete alternative input recipe. For the same targets T+1 through T+28,
its first target begins 48 hours after initialization and requires right
endpoints 54, 60, 66 and 72 hours; its last endpoint is 720 hours. In comparison,
the existing same-day issue ends at 696 hours. All 31 members would still be
required if the existing arithmetic-mean rule were retained.

The bounded local filename inventory found GloFAS files for the three previous
dates, but no GEFS point-cache files for issues 2021-01-22, 2021-06-06, or
2021-10-19. This is not a search of external backups or proof that no copy
exists. Do not substitute the GloFAS files for GEFS records.

Nine small NOAA S3 listings can probe the latest required lead and the member
group that showed late same-day production: previous issues 2021-01-22,
2021-06-06, 2021-10-19 crossed with members 0, 25 and 30 at lead 720. Generate
the exact URLs as follows; this code prints URLs and performs no network I/O:

```python
from datetime import date, timedelta
from urllib.parse import urlencode

for origin in ('2021-01-23', '2021-06-07', '2021-10-20'):
    issue = (date.fromisoformat(origin) - timedelta(days=1)).strftime('%Y%m%d')
    for member in ('gec00', 'gep25', 'gep30'):
        prefix = (f'gefs.{issue}/00/atmos/pgrb2ap5/'
                  f'{member}.t00z.pgrb2a.0p50.f720')
        print('https://noaa-gefs-pds.s3.amazonaws.com/?' + urlencode({
            'list-type': '2', 'prefix': prefix, 'max-keys': '2'}))
```

Each expected listing has exactly the GRIB object and its `.idx` object;
require the exact keys, `KeyCount=2`, and `IsTruncated=false`. Capture response
bytes, URL, hash, and listed object `LastModified`, size, and ETag. This probes
archive existence and retained timestamps for three representative members;
it does not certify first dissemination, all 31 members, every required lead,
or scientific comparability of an older issue. The parent source-capture stage
owns these network requests so their resource accounting is not duplicated.

If selected later, implement a versioned contract that distinguishes the
hydrological issue day T, weather initialization, target intervals, and
information deadline. The current builder and independent validator bind
GEFS initialization to `origin`, require lead coverage 0–696, and calculate
target endpoints from that date. Merely relabelling the earlier run's `origin`
would assign wrong lead/target identities. Extend and qualify the assembler,
native coverage checks, manifest identities, and feature reader together;
preserve the old prepared views. This is a source/timing change requiring user
agreement before replacement data preparation.
