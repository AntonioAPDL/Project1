# Selected NWM reach: preparation results

The owner selected **17682474** for the new study. The separate candidate
preparation is implemented, tested and independently replayed. It preserves
the original 17684066 forecasts, all previous input releases, article and fits.
The [plan](nwm_gauge_candidate_plan_20261214.md),
[owner decision](nwm_reach_candidate_decision_20261214.json) and
[execution identities](nwm_gauge_candidate_execution_20261214.json) document the work.

| Check | Result |
|---|---:|
| Forecast origins inventoried | 51: six v2.0, 32 v2.1, 13 v2.2 by public operational calendar |
| Required forecast member-days | 2,856: 51 × eight days × seven members |
| Forecast native objects inventoried | 63,168 |
| Consumed historical forecast-fill days | 1,455 |
| Historical-fill native objects inventoried | 141,976 |
| Forecast/history objects shared | 7,728 |
| Total distinct recovery objects | 197,416 |
| Native sample values checked at selected ID | Three, spanning native v2.0, v2.1 and v2.2 |
| New pilot requests | 14 generation-pinned range GETs |
| New response bytes | 917,504 body; 11,402 header; zero uncertain bytes |
| Pilot elapsed time | 6.003 seconds |
| Focused tests | 18 passed |
| Independent offline inventory and native replay | Passed; zero new requests |
| Full new eight-day forecast matrices completed | **0/51** |
| Inputs adopted / model fits started | **0 / 0** |

The inventory is an exact preparation specification, not proof that every
listed object currently exists or that every source is scientifically accepted.
The historical inventory includes 170 one-member v1.2 fill days, 672 seven-member
three-hourly days and 613 seven-member hourly days. These dates are deduplicated
across consumed components; unused tails are excluded. Retained historical
version labels remain provenance, not independent native-version certificates.
For example, historical labels can still say v2.1 after the public v2.2 transition.
Future recovery must inspect actual native metadata and retain that distinction.

## The historical dependency and its resolution

Changing the forecast reach also requires recovering historical forecast fills
at the selected reach. Reusing their old scalar values under a new label would
leave a geographic inconsistency. The already reach-specific retrospectives
can be reused only within their qualified physical, edition and publication scope.

The initial offline inventory stopped on six mixed-cycle days; no request or
fit started. Its partial files and explicit failure record remain in runtime
`nwm_gauge_candidate_20261214_r01`. Daily cycle lists and lead extrema cover
all candidate records and do not identify the selected cycle at each timestamp.
The corrected successor made **one restricted, nonexecuting pass** over all
1,832,084 archived scalar pairs, verified the 166,592,726-byte archive's SHA-256
before and after, and included the bound 372-row supplemental archive.
It retained only the six dates' **448 selected keys**. Selection uses the latest
available same-issue cycle per actual target hour/member, matching the existing
historical recipe. It preserves the four separately approved earlier-issue dates.
No complete pickle dictionary was constructed or executed.

The independent reader validates the resulting key/calendar/member support,
deduplication and native samples without importing the preparation producer.
It does **not** independently reparse the large scalar archive or claim an
independent second proof of the six-day latest-cycle selection. The bound
single-pass source and targeted mixed-cycle/tie tests provide that evidence.

## Native evidence reused and added

| Actual native version | Issue, member and lead | Selected feature index | Physical discharge (m³/s) |
|---|---|---:|---:|
| v2.0 | January 23, 2021, 12 UTC, member 1, f012 | 1,809,384 | 0.13999999687075615 |
| v2.1 | June 2, 2022, 12 UTC, member 1, f012 | 1,809,122 | 0.7199999839067459 |
| v2.2 | December 25, 2022, 12 UTC, member 1, f012 | 1,809,122 | 3.1199999302625656 |

The January/December parents are entirely reused offline. The June parent
reuses its original retained 64 KiB prefix and adds only its required pinned
ranges. Native ID, named dimension, issue/valid time, member, units, missingness,
packing and validity are checked. No native index is accepted without checking
its actual feature ID. A mismatch stops without a national-array fallback.
Independent retained-block decoding reproduces all three values exactly.
The reader's library bootstrap precedes its no-network/no-subprocess/no-write
audit; its first attempted bootstrap was blocked and corrected, without another
live acquisition. The successful replay is the final validation record.

Native presence and decoding do not establish the gauge association for every
network edition. The published v2.1.6 gauge crosswalk remains the geographic
basis within its stated scope. v1.2 historical fills, v2.0 association and later
patch/network continuity still need corresponding evidence. The preparation
choice does not promote a source profile or authorize replacement fitting.

## Efficient next step

Complete bulk recovery should **not** simply multiply this pilot's retention
pattern. Including its reused prefix, the June sample required 15 × 64 KiB.
Applying that one-parent cost uniformly would imply about 58 GiB for forecasts
alone and 181 GiB including historical fills. These are illustrative extrapolations,
not bounds or an ETA: native compression/layout varies, and most parents still
need an identity request. Storing every national compressed block locally would
be expensive even though the extracted point series are small.

Prioritize a small comparison of a time-series/subset route against the pinned
native controls before scheduling the full recovery. A relevant primary lead is
[Markert et al. (2024)](https://doi.org/10.1016/j.envsoft.2024.106123), which
describes public NWM Parquet and BigQuery data and a reach/issue/member API.
The [NOAA-hosted paper](https://repository.library.noaa.gov/view/noaa/66525/noaa_66525_DS1.pdf)
identifies `national-water-model-parq` and `bigquery-public-data.national_water_model`.
The paper does not establish our complete 2019–2022 coverage or exact native
equivalence; those are qualification questions. Its documented API URL could
not be opened by the browsing tool during this review, which does not prove
that the service is unavailable. No authenticated API, billable cloud query,
account creation or deployment was performed.

The next package should check documentary coverage, schema, access/cost and
native packing/version correspondence; test three known native timestamps and
one complete member-day; then choose bounded batches with compact point-only
retention and appropriate independent controls. If the efficient route cannot
cover older years, use a hybrid recovery with native range extraction only for
the missing cohort. Keep exact source identity and historical availability
questions separate from transfer efficiency. No additional message to providers
was sent, and the earlier inquiries remain relevant.

## Reproduce without repeating acquisition

```sh
env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /home/jaguir26/python39/bin/python3 -B \
  docs/model_audit/nwm_gauge_candidate_20261214_reproduce.py \
  /home/jaguir26/project1_ucsc_phd_nwm_gauge_candidate_20261214_r02
```

Tests: `tests/python/test_prepare_nwm_gauge_candidate.py`. Runtime retains about
3.03 MiB of compressed inventories, small metadata and newly required blocks,
with older native blocks referenced in place. The input handoff is linked from
[`config/nwm_gauge_candidate_handoff_20261214.json`](../../config/nwm_gauge_candidate_handoff_20261214.json).
No acquisition or fitting process remains running from this preparation stage.
