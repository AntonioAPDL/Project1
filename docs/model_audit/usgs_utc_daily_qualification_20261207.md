# Bounded USGS UTC daily discharge qualification

Date: 7 December 2026, America/Los_Angeles.

Status: the authorized five-window probe is complete. **12 of 15 distinct UTC
days have complete observed boundaries and satisfy the declared quadrature
contract. Three days remain masked.** The source provides 15-minute observations
in the successfully retrieved windows, including January 1993. This supports
investigating a UTC daily observation series; it does not qualify the full
1993–2022 history or its historical publication editions.

This is subsequent, explicitly authorized observation retrieval following the
[read-only discharge clock audit](historical_discharge_clock_qualification_20261207.md).
Existing gauge inputs, reference results and the article were preserved. No
model was fitted, no full-history series was downloaded, and no replacement
input release or final missing-data policy was selected.

## Observed coverage and numerical results

The table uses the first three successful windows from `r02` and the two padded
windows from `r03`. Counts exclude observations outside the target window unless
explicitly shown. End midnight is retained as the integration boundary, not an
additional daily target.

| UTC target days, inclusive | Retained native points within target boundaries | Median / largest native gap (minutes) | Complete days | Range of computed daily means (m³/s) | Native qualifiers |
|---|---:|---:|---:|---:|---|
| 1993-01-01–03 | 289 | 15 / 15 | 3/3 | 3.57691917–9.75308888 | `A,[91]` |
| 2010-01-01–03 | 289 | 15 / 15 | 3/3 | 0.79596886–0.84030242 | `A` |
| 2021-01-20–22 | 289 | 15 / 15 | 3/3 | 0.41099248–0.44861554 | `A` |
| 2021-06-04–06 | 288 | 15 / 30 | 1/3 | 0.38202671 (June 6 only) | `A` |
| 2021-10-17–19 | 287 | 15 / 15 | 2/3 | 0.26622703–0.27793722 | `A` |

All five retained windows contain zero numerically invalid samples. The three
masked days fail the actual-boundary requirement, not the one-hour gap bound:

| UTC day | Exact unmet condition | Observed evidence | Saved daily mean |
|---|---|---|---|
| 2021-06-04 | Missing actual end boundary at June 5 00:00 UTC | June 4 23:45 and June 5 00:15 exist, but their shared midnight sample does not appear | Missing |
| 2021-06-05 | Missing actual start boundary at June 5 00:00 UTC | Same 30-minute bracket; no interpolation at that boundary was performed | Missing |
| 2021-10-19 | Missing actual end boundary at October 20 00:00 UTC | The padded response ends October 19 23:30 UTC; 95 samples fall in this day's target interval | Missing |

These are statements about the captured responses. The bounded probe does not
establish whether every absent boundary reflects archive coverage, request
handling, or another upstream cause. It does not establish the final date of the
available subdaily archive. No further widening or threshold relaxation was
performed to make these days pass.

The response-level `native_window_captured` status means the requested source
series was parsed and retained. It does **not** mean every day in that window
qualified. `qualification_complete`, `unqualified_reasons` and a missing mean in
each daily CSV express the numerical coverage result. In particular, the `r03`
command exited successfully with only 3 of its 6 target days complete.

## Explicit observation and integration contract

The new [qualification script](../../scripts/qualify_usgs_utc_daily.py) requests
USGS site `11160500`, discharge parameter `00060`, from the official
[USGS instantaneous-values service](https://waterservices.usgs.gov/docs/instantaneous-values/instantaneous-values-details/).
The approved candidate contract is named
`usgs_subdaily_utc_trapezoid_actual_boundaries_v1`.

For date d, the daily mean integrates discharge over d 00:00 UTC through
d+1 00:00 UTC and divides the integral by 86,400 seconds. Actual source samples
must exist at both boundaries. Between consecutive valid samples, the numerical
integral uses a piecewise-linear trapezoid weighted by actual elapsed seconds.
It never substitutes a simple sample mean for irregular cadence, extrapolates
an endpoint, or spans a gap exceeding the explicit threshold. The piecewise
linear interpolation assumption remains a declared numerical approximation
between permitted interior samples.

The probe uses `--qualification-maximum-gap-seconds 3600`. **One hour is a
conservative qualification setting, not the selected final scientific quality
policy.** The source's observed median cadence is 900 seconds. The largest
captured gap is 1,800 seconds around June 5 midnight. Qualifiers are retained,
not silently accepted as a complete quality screening policy.

The source unit is `ft3/s`. Multiplication by `0.0283168466` produces m³/s and
matches the existing [daily-flow downloader](../../scripts/fetch_usgs_daily_flow.py).
Original value strings, original offset-bearing timestamps, UTC timestamps,
units, qualifiers and conversion factor remain available. Unsupported units,
duplicate UTC timestamps, an ambiguous matching series, offset-free timestamps
and invalid numeric values are rejected or explicitly masked as appropriate.

Current source metadata reports standard offset −08:00, summer offset −07:00,
and daylight-saving observance. The first three windows contain native −08:00
timestamps; June and October contain −07:00. Each is converted according to its
own returned offset, without changing the underlying instant. All UTC days
remain 86,400 seconds, including the analytic daylight-saving fixture.

## Retrieval corrections and preserved attempts

The runtime root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`.
All raw attempts, including rejected responses, remain in separate directories:

| Receipt directory beneath the runtime root | Requests | Known response-body bytes | Outcome |
|---|---:|---:|---|
| `usgs_utc_daily_qualification_20261207_r01` | 5 | 0 | HTTP 301 from the original official hostname; redirects were recorded and not automatically followed |
| `usgs_utc_daily_qualification_20261207_r02` | 5 | 128,945 | Canonical official hostname, all HTTP 200; three windows qualified, two rejected by strict timestamp/window validation |
| `usgs_utc_daily_qualification_20261207_r03` | 2 | 51,855 | Only June/October repeated with one-hour query padding on each side; all native timestamps retained |
| **Combined** | **12** | **180,800** | **One worker, no retries; below the authorized 5,000,000-byte body cap** |

There was no uncertain-read allowance charged in these actual requests. The
known bytes equal the charged bytes. Request ledgers, response headers,
timestamps, full URLs and raw-body hashes are retained in each directory.

`r01` redirected the exact queries from `waterservices.usgs.gov` to
`nwis.waterservices.usgs.gov`. Its failure does not imply missing 1993 data.
`r02` explicitly used the canonical official hostname. In the summer windows,
the original response began one hour before the requested UTC start and ended
before the requested final midnight. The strict parser refused to silently
clip or shift those native timestamps. Their raw responses and rejection
evidence were retained.

The approved `r03` correction changed the **request bounds** by one hour on
each side, retaining the original scientific target intervals. June's request
was June 3 23:00 through June 7 01:00 UTC; October's was October 16 23:00 through
October 20 01:00 UTC. These returned 296 and 295 native observations respectively,
with eight outside-target points retained in each response. The script saves
both all-native and target-only sample CSVs. Filtering does not alter a single
timestamp, infer timestamp error, relabel a date, interpolate a missing
midnight, or incorporate an outside observation in the daily integral.

## Quality flags, publication and study clock

The native response defines `A` as approved for publication after processing
and review. All 1993 points additionally carry `[91]`; the response's own
definition states that it is returned when there is no matching qualifier.
The meaning of that unmapped code is unresolved. The complete definitions and
raw qualifiers are retained; no unsupported scientific meaning was assigned to
`[91]`. Thus the 1993 result qualifies time coverage and numerical quadrature,
not the final quality policy for an unmapped flag.

Today's `A` status does not prove that these exact values, rating revisions, or
approval status had been published by a study origin in 2021. Every receipt and
daily record explicitly sets
`original_publication_vintage_reconstructed=false`.
The full-history status is also false. As-of editions and latency remain
unqualified; this probe certifies neither.

The approved study information deadline remains T 23:59 UTC. A complete UTC day
labelled T does not finish until T+1 00:00 UTC; it therefore cannot be assumed
available at that deadline. T−1 is an interval-completion bound, not proof of
publication or transmission. Converting the observation target to UTC would
address the daily interval mismatch described in the clock audit; it would not
by itself establish the latest historical observation available at every origin.

## Reproduction and identities

Each attempt froze its executed source before the first network request; a
separate sibling `..._r0N_sources/` snapshot also preceded its launch. Receipt
SHA-256 identities are:

| Attempt | Receipt SHA-256 | Executed script SHA-256 |
|---|---|---|
| r01 | `8cdc4a87e8e0c2b7982595dbe5347669381edae62bc4b47378360b495583e774` | `09d3fb1516cc2b35d99a0929ccb5a11dc9b9776656bcc256d38de5b0297bd326` |
| r02 | `c5c5b43eca97a9129dcadcec5bba7629ba424fed5842f1f6daaf1b5c805036ee` | `4da39a433bb05ab9ec58af3ec52abb8b9c0c9c68a10b06a2f3c698eac2166c11` |
| r03 | `f1c39b8a949862ec31d53b0a8af8d983f33961f3b3eda0483b5857eae90da6ba` | `f081a7817f9e93bce811bf1b92ed3651ea860cb44d2ae6f87907f61ec2aa01f6` |

The final repository script has SHA-256
`ba80bcd167413b17bf3e0d29c2290d7f4e10573e4f0be8ea345f77c11aacf318`.
It adds an offline-reviewed budget guard after `r03`: nested parent receipts
are refused before any output or request, preventing a future call from
discarding an ancestor's charged bytes. The executed `r03` used the flat
`r01`+`r02` receipts, so its combined budget was already correct. No observation
was requested again for this guard. The retained executed source, rather than
the later repository revision, identifies the actual network run.

The final padded command was:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/usgs_utc_daily_qualification_20261207_r03_sources/qualify_usgs_utc_daily.py \
  --output-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/usgs_utc_daily_qualification_20261207_r03 \
  --qualification-maximum-gap-seconds 3600 \
  --boundary-padding-parent-receipt /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/usgs_utc_daily_qualification_20261207_r01/receipt.json \
  --boundary-padding-parent-receipt /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/usgs_utc_daily_qualification_20261207_r02/receipt.json
```

This command is an execution record, not a request to repeat the downloads.
The output directory intentionally cannot be overwritten. Local reproduction
should first replay the retained raw responses without network access.

## Verification and remaining decisions

The [focused test file](../../tests/python/test_usgs_utc_daily_qualification.py)
passes **33 tests**:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider tests/python/test_usgs_utc_daily_qualification.py
```

Analytic constant, linear and irregular-time fixtures independently verify
elapsed-time quadrature. Other fixtures cover offset conversion and daylight
saving, missing boundaries, long gaps, invalid values, zero flow, qualifiers,
units, source identity, duplicate/order errors, explicit gap settings, adjacent
UTC days, empty-window stopping, uncertain-read accounting, output immutability,
padding/target separation, and flat combined-budget enforcement. Final-source
offline replay of the five retained successful responses reproduced all 15
daily masks and all 12 numerical means **exactly**. No model checks were run.

Before a full-history candidate is prepared, the remaining decisions are an
explicit quality treatment for native flags, a scientifically chosen gap and
boundary policy, and an origin-specific historical availability rule. Any
alternative boundary interpolation would be a new declared method requiring
its own evidence; it has not been adopted here. No full-history download,
replacement input release, production refit or article update is authorized by
the success of this finite probe alone.
