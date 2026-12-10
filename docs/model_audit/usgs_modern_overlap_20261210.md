# Modern USGS historical interface: fixed two-day overlap qualification

This implements Stage D of the
[source-qualification plan](source_qualification_next_plan_20261210.md). It is an
interface and numerical integration investigation, adding **zero coverage days**.
It does not adopt a source, quality rule or historical publication assumption;
the article, existing gauge inputs and reference fits remain unchanged.

## Fixed scope and ancestry

The two UTC days were fixed before requesting modern values:

| Day | Reason for selection | Retained legacy window |
|---|---|---|
| 1993-01-01 | Early observations carry the unresolved additional qualifier `[91]` | `1993_start`, original `r02` probe |
| 2021-01-20 | Ordinary approved observations | `202101_pre_origin`, original `r02` probe |

Both overlap days are already in the retained 43-day diagnostic calendar. The
earlier two-request month campaign remains exhausted; its failure, successful
continuation, costs and raw responses are bound into this new plan and are not
retried or extended. The modern request has a different scientific purpose:
qualifying the replacement historical-observation interface before any proposed
coverage expansion.

Official [USGS migration guidance](https://api.waterdata.usgs.gov/docs/ogcapi/migration/)
identifies the v1 `continuous` collection for historical automated observations,
separate from the latest-reading collection. Its
[metadata dictionary](https://api.waterdata.usgs.gov/ogcapi/v1/collections/time-series-metadata/schema)
describes the computation and period fields used to distinguish instantaneous
points from aggregated series. The
[observation dictionary](https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/schema)
describes series identity, units, approval status, other qualifiers and
modification metadata. These documentation pages were inspected through the web
research tool; they are not represented as native observation captures.

## Acquisition and parsing contract

The adapter is
[`qualify_usgs_modern_overlap.py`](../../scripts/qualify_usgs_modern_overlap.py).
The first request selects exactly one USGS 11160500, parameter 00060 series whose
metadata declares `Instantaneous` and `Points`, a compatible discharge unit and
period of record covering both overlap days. It does not guess a series ID from
the legacy WaterML name, rank several alternatives or interpret period-of-record
metadata as continuous coverage.

Only that returned ID enters the two canonical observation queries. Each query
includes the actual start and following midnight of its UTC day. Per-record
series/site/parameter identities, instantaneous statistic, units, full UTC
timestamps, precision-preserving value strings, nulls, duplicate timestamps and
feature IDs are checked. Approval status and the other qualifier remain separate
native fields. Unordered readings are sorted with the original ordering reported.
A next link or incomplete page count stops the packet without automatic paging.

| Resource | Frozen limit |
|---|---:|
| HTTP attempts | At most 4; only 3 requests are scheduled, without retries |
| Native response wire bodies | 304 KiB total: 16 KiB metadata, 144 KiB per overlap day |
| Status/header wire bytes | 64 KiB total, at most 16 KiB per response |
| Retained package, including source/test snapshots | 512 KiB |
| Workers | 1; shared packet lock serializes new source acquisitions |
| Execution | 180 seconds, with a finite timeout before every socket read |

The bounded wire reader is a private adaptation of the previously qualified
legacy transport. It counts HTTP status/header bytes and chunk framing before
decoding; it changes none of the legacy limits. Redirects, content compression,
ambiguous framing, oversized or partial responses, service failures and automatic
retries are refused. Uncertain exposure is charged conservatively and retained
in a durable request ledger. A source-bound authorization, campaign lock and
permanent single-use marker prevent repeating the packet under a new output
name. Shared storage is checked with the terminal auditor's 16 MiB reservation
preserved.

## Numerical and quality comparison

Normalized readings are passed to the **unchanged** `daily_means` function in
[`qualify_usgs_utc_daily.py`](../../scripts/qualify_usgs_utc_daily.py). It requires
observed UTC boundaries and no native gap exceeding the existing one-hour
qualification threshold. Independent Decimal trapezoids check the result using
the same declared conversion, 0.0283168466 from ft³/s to m³/s. Numerical tolerance
for this arithmetic check is fixed before seeing modern values: relative
5 × 10⁻¹⁴ and absolute 10⁻¹² m³/s. This tolerance is not a criterion for choosing
among observational editions.

Native readings are compared at common timestamps, with unmatched timestamps,
changed values, daily means and quality encodings reported separately. Different
current readings are retained as a distinct numerical edition. They do not
invalidate an otherwise qualified parser and are not forced into agreement with
the legacy response.

An approved/no-additional-flag rule is evaluated only as an **unadopted quality
candidate**. Its result is shown alongside the existing legacy approved-only
candidate. A missing modern flag does not decode legacy `[91]`, prove that the
old reading was unsuitable, establish semantic equivalence or justify accepting
the early history. Current `last_modified` also does not reconstruct publication
availability at the study's historical cutoffs.

## Checks and execution record

The final offline suite passed **68 cases**. It covers ambiguous metadata,
pagination, site/series/parameter mismatches, units, timezone ambiguity, nulls,
duplicates, ordering, observed boundaries, analytic and independently integrated
means, unknown qualifiers, current revisions, actual HTTP parsing and wire
accounting, interrupted/failed requests, authority changes, storage refusal,
shared lock contention, single-use aliases and full success/partial-failure
receipts. Additional cases use the actual retained modern metadata to prevent
recurrence of the statistic-code incompatibility described below, and verify
ancestral cost reconstruction and unattempted-request continuation. Tests prohibit
live sockets.

```sh
python3 -B -m pytest -q tests/python/test_qualify_usgs_modern_overlap.py
```

The immutable runtime package is:

```text
common_input_release_20261209_r01/source_qualification_20261210_r01/usgs_r01/
  sources.r01/
  source_freeze.r01.json
  test_qualify_usgs_modern_overlap.r01.py
  plan.r01.json
  worker.r01.py
```

At source freeze, the plan SHA-256 was
`af822e85483e80501956029473197e1e260e4213dc46b9cce7d6404c6a47cff2`
and the adapter SHA-256 was
`a43321d3ce074f83d785891082f12a74236a41528de12876b81f5053c8b75aaa`.
The source package retained 108,817 bytes before authorization and capture.
The initial root-reviewed packet made one HTTP 200 metadata request and stopped
before either observation query. The native response identifies exactly one
primary instantaneous-point discharge series,
`81fdf73e98614040959b5c3b2dcc7423`, beginning October 1, 1987. The provider labels
it statistic `00011`; the adapter had initially allowed only null/`00000` while
retaining mandatory `Instantaneous`/`Points` metadata. That conservative guard
was too restrictive for the modern interface. The initial receipt remains HOLD
and all of its source, authorization, raw response and ledger remain unchanged.

The correction permits `00011` only together with the original unique
instantaneous-point identity predicates, and now requires each observation's
statistic to match its selected metadata record. Aggregate statistic `00003`
remains rejected. This interpretation is consistent with the official
[USGS dataRetrieval documentation](https://doi-usgs.github.io/dataretrieval-python/reference/waterdata.html),
which identifies `00011` as the usual continuous-data statistic. No numerical
integration or quality definition changed.

The first attempt consumed **one GET, 4,075 wire-body bytes and 1,040 status/header
bytes**, without uncertain charges. Its raw JSON has 4,063 bytes and SHA-256
`ae9414e6f37a485507ec35cea642ac556b98370e9ee9b67ad79f34b6f7afea60`.
The initial receipt SHA-256 is
`af9013d78b54eefd5286002a6dcbe0c75bab2554458f84235e1c900d91b21bb6`.

A separately reviewed continuation retains that first attempt and permits only
the **two originally unattempted observation URLs**. It does not repeat metadata,
reset the campaign or expand the original cumulative four-attempt/304 KiB-body/
64 KiB-header/512 KiB-retention ceilings. Each remaining response allowance is
narrowed to 128 KiB so that both source versions and observations fit within the
same retained package. It reconstructs costs from the durable ancestral ledger,
checks every source and raw identity, and creates an additional permanent
single-use marker under the same campaign lock.

The corrected source SHA-256 is
`ee37a09f1f122b74f1ebb8fa5e642034e95f83be85106735b405fc8d63c66e31`;
the continuation plan SHA-256 is
`f38c365079ad0117e28f9a919e09fb970a6dc367cb6d3ce82826eb1eceb8fc0d`.
The `sources.r02/`, `source_freeze.r02.json`, `plan.r02.json` and `worker.r02.py`
artifacts preserve this correction separately. Retained size before continuation
authorization was 200,060 bytes.

## Observed outcome

The continuation completed both originally unattempted queries with HTTP 200 on
December 10, 2026, finishing at **00:42:48 Pacific**. Both raw responses retain
97 quarter-hour readings including the actual UTC midnight endpoints.

| UTC day | Legacy/modern matching readings | Daily mean, m³/s | Legacy qualifiers | Modern fields |
|---|---:|---:|---|---|
| 1993-01-01 | 97/97, no missing or changed values | 9.753088883635417 | `A,[91]` throughout | `Approved`, other qualifier null throughout |
| 2021-01-20 | 97/97, no missing or changed values | 0.41099248135531247 | `A` throughout | `Approved`, other qualifier null throughout |

No duplicate, invalid, out-of-window or unordered readings were found. No
pagination was needed. The maximum native gap was 900 seconds for both days,
and modern and legacy quadrature means agree exactly under the unchanged float
algorithm. Independent Decimal integration agrees within the declared arithmetic
tolerance. Thus this interface is qualified for these **two diagnostic days**;
the result does not establish uninterrupted coverage or numerical-edition
stability for the remaining history.

All original costs remain charged:

| Quantity | Cumulative result |
|---|---:|
| GET attempts | 3: one metadata request, two observation requests |
| Wire body, including chunk framing | 102,975 bytes |
| Status/header wire bytes | 3,210 bytes |
| Uncertain charges | 0 |
| Native JSON retained | 102,892 bytes |
| Total retained package, including both source versions and independent reread | 342,615 bytes |
| New coverage days / model fits | 0 / 0 |

The final observation receipt is `capture.r02/receipt.json`, SHA-256
`02c4197fdc14dee37fd9ba5c9dab18ddfba484b75057e4cc0f04692890f899bd`.
The initial HOLD receipt remains unchanged; its conservative statistic guard is
not misreported as a failed source or a completed observation comparison.

The separately saved `independent_reread.r01.py` uses native modern GeoJSON and
legacy JSON directly, without importing the adapter or quadrature implementation.
It independently checks series metadata, source-coordinate agreement, all 194
timestamp/value matches, native precision, endpoint support, approval/qualifier
encodings, Decimal means and both cumulative ledgers. Its report,
`independent_review.r01.json`, passed with SHA-256
`e8df2fcc1e04c2f462c08f8b4c9eb0e5d7d012a66321ca9bceacef9c728d4941`.

The result supports using this modern interface for a separately budgeted
coverage investigation. It also confirms a **quality-encoding difference** in
the early day: modern omission of `[91]` leaves its legacy meaning unresolved.
No quality policy was adopted and no historical publication evidence was gained.
The original 43-day diagnostic calendar and 40 numerically complete/37
approved-only-candidate day counts are unchanged.

Before any full calendar retrieval, use the actual returned counts, byte costs,
coverage and quality differences to prepare a finite annual/monthly capture
proposal. Such expansion must retain the existing daily operator and separate
current coverage from historical numerical-edition and publication evidence.
The observed approximately 49 KiB per 97-point day suggests roughly 0.5 GB of
GeoJSON for the full 1993-based calendar before extra metadata, paging and
boundary overlap; this is an order-of-magnitude estimate from two days, not an
approved allocation. A bounded first month should establish actual paging,
response size and retention costs before a full-history proposal. It cannot
consume the current small ancillary reservation or use the nominal unused fourth
attempt for a new purpose.
