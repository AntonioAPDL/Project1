# Contrasting UTC gauge-month preparation, 10 December 2026

## Purpose and limits

The January 1993 diagnostic established that the selected modern USGS series
can supply a complete month of native observations. Two additional months,
January 2010 and December 2022, assess whether sampling cadence, payload size,
quality encodings and UTC daily integration remain workable in contrasting
parts of the proposed history. The months were fixed before examining their
responses. This is a diagnostic preparation packet, not approval of a source,
quality policy, publication reconstruction, complete history or model fit.

The unchanged physical operator integrates original instantaneous discharge
readings over each UTC day with trapezoids, converts cubic feet per second to
cubic metres per second, and requires actual observations at both midnights.
A missing endpoint, invalid reading or interval longer than one hour makes
that day incomplete. An independent Decimal calculation checks each eligible
daily integral. No endpoint is interpolated, and a missing shared midnight
affects both adjacent days. The `Approved` and no-other-qualifier mask remains
an explicitly unadopted candidate; native qualifier strings are retained.
The meaning of legacy qualifier 91 is not resolved by the modern encoding.

## Exact prospective packet

| Item | Limit |
|---|---:|
| Initial observation requests | 2, one per fixed month |
| Per-response body wire bytes | 8 MiB |
| Aggregate body wire bytes | 16 MiB |
| Per-response / aggregate header bytes | 16 / 32 KiB |
| Features per initial page | 10,000 |
| Retained diagnostic outputs | At most 4 MiB, subject to the combined guard |
| Concurrency | One request at a time |
| Aggregate elapsed execution | At most 240 seconds |
| Automatic retries / pagination / full-history requests | 0 / 0 / 0 |

Each month includes the following month's midnight so the last day can be
integrated. A next-page link or incomplete matched count is retained as native
evidence and then held for a separate pagination decision. A failed HTTP
request stops the remaining packet and consumes its allowance; existing
campaign ledgers and exhausted allowances are not reset. Source wire bytes
include HTTP body framing, so they may exceed the decoded JSON content size.

The root process must supply a frozen plan, source identities, expiry,
authorization and combined resource guard before either request starts.
No HTTP is authorized by this documentation alone. This packet has a new,
explicit allocation and counts alongside all retained earlier preparation.

## Evidence and interpretation

The full decoded native HTTP body is compressed losslessly with deterministic
gzip and retained before JSON interpretation. Both raw-content and compressed
SHA256 identities are recorded. The archive remains available if scientific
interpretation fails; no additional download follows automatically. A compact
CSV contains daily numerical completeness, quality-candidate completeness,
sample counts, endpoint checks, gaps and failure reasons. Each month records
the observed timestamp-spacing distribution rather than assuming a cadence.

Current API values can differ from historical releases. A successful capture
establishes current numerical coverage and the stated daily calculation only.
It does not establish what had been published by a historical information
cutoff, or authorize using revised values in an as-issued analysis.

The packet references unchanged earlier modern-overlap and January 1993
receipts, ledgers and native archives. It creates neither replacement gauge
inputs nor manuscript outputs.

## Reproducibility

Implementation: `scripts/prepare_usgs_contrasting_months.py`.
Offline checks: `tests/python/test_prepare_usgs_contrasting_months.py`.
The implementation reuses the previously qualified modern series selector,
native parsing, daily integration and Decimal oracle through
`prepare_usgs_utc_history_pilot.py`. Its transport uses the qualified wire
reader with a separately frozen allowance, leaving earlier module limits
unchanged.

```sh
python3 -m pytest -q tests/python/test_prepare_usgs_contrasting_months.py tests/python/test_prepare_usgs_utc_history_pilot.py
```

Tests cover both fixed calendars, analytic linear daily integrals, missing
shared endpoints, the separation of quality and numerical masks, malformed
or incomplete pages, wrong series and units, duplicate timestamps, local-time
timestamps, lossless archive retention before interpretation, source backoff,
resource refusal, expiry, torn ledgers and charged chunk framing. Tests use no
live network requests.

## Full-history preparation proposal

The proposed common calendar remains 1 January 1993 through 22 January 2023:
10,979 UTC days in 361 monthly chunks. Neither all chunks nor a production
quality policy are authorized here. The December 2022 pilot extends beyond
the latest fitting cutoff because it measures native cadence and permits
daily-operator qualification; it does not authorize those later observations
as inputs available to an earlier origin.

Future storage should retain each immutable compressed native month once,
plus one compact daily series and its separate numerical, quality and
publication-eligibility masks. Origin views should reference shared chunk
identities instead of duplicating decades of history 51 times. Shared month
boundary timestamps must agree in native value and relevant metadata;
conflicts are held with both editions retained. Do not silently average them.

The execution receipt reports dense 15-, 5- and 1-minute scenarios using the
maximum measured bytes per point across the two contrasting months. These are
cost scenarios, not guaranteed file sizes or completion times. A 31-day month
at one-minute cadence exceeds the 10,000-feature page limit, requiring a
separately qualified paging or smaller-window design. A full-history proposal
must also account for gaps, varying cadence, logs, compressed evidence,
pagination, source access requirements and the still-unresolved numerical
edition and historical-publication criteria.

## Execution status

The exact admitted two-request packet finished. Both native responses were
fully retained and both requests settled without uncertain body or header
charges. The original January 2010 interpretation stopped because its native
qualifier field contains arrays of strings, whereas the earlier parser
accepted strings and null. A separately versioned **offline** adapter resolved
that representation mismatch using the already retained response. The original
HOLD, downloader, authority, ledger and native archive remain unchanged.

| UTC month | Native points | Numerically complete days | Approved/no-other-flag candidate days | Body wire bytes | Gzip bytes |
|---|---:|---:|---:|---:|---:|
| January 1993, earlier pilot | 2,977 | 31/31 | 31/31 | 1,473,416 | 91,558 |
| January 2010, new capture and offline reconciliation | 2,976 | 31/31 | 30/31 | 1,473,982 | 89,555 |
| December 2022, new capture | 2,977 | 31/31 | 31/31 | 1,474,598 | 90,415 |

The two new requests consumed **2,948,580 body wire bytes and 2,170 header
bytes**. This subtotal excludes all older campaigns, which retain their own
unchanged accounting. The new offline reconciliation retained **16,957 bytes**
and made zero network requests.

January 2010 has 2,974 observed 15-minute intervals and one 30-minute interval.
The latter satisfies the unchanged maximum-one-hour integration rule. Its
18 non-null array qualifiers occur on **20 January 2010**. They are preserved
in their original native archive and represented as reversible canonical JSON
text in a private parser copy. No scientific meaning is assigned to the flag
text. The numerical integral is eligible on all 31 days; the unadopted
no-other-flag candidate excludes 20 January. December 2022 has 2,976
15-minute intervals and no non-null qualifiers. These facts do not establish
uninterrupted coverage or historical publication eligibility for other dates.

The diagnostic windows cover 93 distinct dates across three months. Do not
add these counts to earlier overlap totals without deduplicating dates,
numerical editions and quality definitions.

Runtime evidence, under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/`:

- `gauge/receipt.json`: original two-month packet, preserving its original HOLD.
- `gauge/201001/receipt.json`: original array-qualifier schema HOLD.
- `gauge/202212/receipt.json`: successful December diagnostic.
- `gauge/array_qualifier_reconciliation_r01/receipt.json`: versioned January
  reconciliation, daily CSV, source identities and all 18 reversible changes.
- `gauge.plan.json` and `gauge.authorization.json`: exact admitted scope.

The offline adapter is `scripts/reconcile_usgs_array_qualifiers.py`, with
`tests/python/test_reconcile_usgs_array_qualifiers.py`. Its acceptance is narrow:
the exact retained native body, known arrays of strings, no other new native
types and no semantic decoding. Empty arrays remain non-null opaque evidence
and would conservatively remain flagged pending a separate interpretation.

```sh
python3 -m pytest -q tests/python/test_prepare_usgs_contrasting_months.py tests/python/test_prepare_usgs_utc_history_pilot.py tests/python/test_reconcile_usgs_array_qualifiers.py
```

The new capture/transport checks and earlier pilot checks passed (51 tests).
The offline array adapter passed nine additional tests, including the actual
retained native month.

## Refined cost scenarios and next gauge decision

Using all three monthly measurements, the maximum observed raw and gzip bytes
per native point give the following scenarios. These figures exclude HTTP
headers, logs, compact derived tables and any future retries or extra pages.
They are scenarios rather than proposed approved allowances.

| Dense cadence | Unique points for 10,979 days | Extrapolated decoded native bytes | Extrapolated lossless gzip bytes | One 10,000-feature page per month sufficient? |
|---|---:|---:|---:|---|
| 15 minutes | 1,053,985 | 521,938,541 | 32,415,438 | Yes, under this cadence assumption |
| 5 minutes | 3,161,953 | 1,565,814,633 | 97,246,252 | Yes, under this cadence assumption |
| 1 minute | 15,809,761 | 7,829,071,182 | 486,231,138 | No |

Reproduce these scenario numbers by calling
`prepare_usgs_contrasting_months.cost_proposal()` with the earlier January
1993 receipt, the offline January 2010 receipt using its
`original_native_archive` as `native_archive`, and the December 2022 receipt.
The source-bound runtime receipts record all native identities needed for
that calculation. The original two-request receipt remains unchanged; its
initial scenario calculation used only the month then interpreted successfully.

The next gauge work is a source-qualified, costed full-history acquisition
proposal with explicit paging and quality/publication decisions. Existing
93-day numerical evidence supports that proposal, but does not authorize
361 requests or adoption of current revised observations as historical vintages.

## Day-T calendar bridge: focused preparation check

`tests/testthat/test_shared_day_t_calendar.R` joins the existing scalar mean
weather preparation, source-specific missing observations at T and **all nine
actual input mappers** in one five-day, explicitly labelled synthetic fixture.
All three test cases passed. The test verifies calendar states through T,
forecast start T+1, source-specific unavailable responses without invented
values, common weather designs, retained direct regression, recursive discount
metadata for univariate quantile forecasts, and structural NWM absence after
day eight. A separate case verifies that an all-response gap at T does not
remove the day; another verifies that missing weather is still refused.

```sh
Rscript -e 'testthat::test_file("tests/testthat/test_shared_day_t_calendar.R", reporter="summary", stop_on_failure=TRUE)'
```

The three directly relevant existing suites also passed:
`test_shared_inputs_v2.R`, `test_shared_product_forecasts_v2.R` and
`test_shared_mean_weather.R` in `tests/R/`.

This validates preparation and mapping only, without a model fit. It does not
approve an operational likelihood, actual daily publication timing or the
legacy reader's historical-to-origin bridge. The latter remains explicitly
unqualified in `R/calibration/input_contract.R` when its historical endpoint
differs from T. No production R code or readiness flag was changed.
