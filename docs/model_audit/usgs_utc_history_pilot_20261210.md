# First UTC gauge-history month and unlaunched full-calendar proposal

This package prepares a **diagnostic January 1993 pilot** while other input
qualification continues. It does not launch full-history retrieval, adopt an
observation or quality policy, reconstruct historical publication, change article
inputs or fit a model. Actual execution requires the controller's source-bound
authority and a fresh shared-resource admission.

## Evidence carried forward

The [modern-interface overlap qualification](usgs_modern_overlap_20261210.md)
identified primary instantaneous-point USGS series
`81fdf73e98614040959b5c3b2dcc7423`: gauge 11160500, discharge parameter 00060,
modern statistic 00011, and ft³/s. Two independently checked UTC days, January 1,
1993 and January 20, 2021, each had 97 quarter-hour readings including midnight
endpoints. All 194 values and timestamps agreed with retained legacy responses.
Legacy `[91]` remains substantively unresolved despite its omission from modern
qualifier fields.

The reviewed modern receipt remains bound by SHA-256
`02c4197fdc14dee37fd9ba5c9dab18ddfba484b75057e4cc0f04692890f899bd`.
Its three GETs, 102,975 body-wire bytes and 3,210 status/header bytes remain under
their own completed authority. The earlier legacy month campaign also remains
unchanged and exhausted. This newly authorized diagnostic scope does not reset
or spend either allowance. No metadata request is repeated: the retained exact
series metadata is reused and its identity checked.

## Deterministic calendar and cost proposal

`make_manifest()` returns a deterministic proposal with **361 monthly chunks**
covering January 1, 1993 through January 22, 2023 inclusive, with terminal sample
support at January 23, 2023, 00 UTC. It preserves all 51 registered origins and
their fixed target calendar. Adjacent chunks share **360 boundary timestamps**;
these must be compared explicitly in any later implementation.

The proposal contains no executable full-history authority. It records these
measured payload bases and clearly labelled extrapolations:

| Quantity | Value |
|---|---:|
| Two retained day payloads | 49,399 and 49,430 bytes, 97 readings each |
| Local lossless gzip-9 payloads, fixed zero modification time | 3,789 and 3,580 bytes |
| Dense 15-minute full-calendar scenario | 1,053,985 unique readings; approximately 536.9 MB native JSON and 38.2 MiB gzip |
| Dense five-minute full-calendar scenario | Approximately 1.61 GB native JSON and 114.5 MiB gzip |
| Dense 31-day month, 15-minute scenario | 2,977 readings; approximately 1.52 MB native JSON |

These extrapolate from **two days**. They do not establish other dates' cadence,
compression, eligibility or response speed. No completion ETA is inferred.
Monthly paging is not assumed away: a five-minute 31-day month has 8,929 readings,
whereas one-minute sampling would exceed the planned 10,000-feature page ceiling.
Any later full-calendar acquisition needs an explicit aggregate request, body,
header, retention and paging allocation; the existing small ancillary margin is
insufficient for the projected full archive.

## Single-month authority and retention

The sole native request is a modern `continuous/items` query for the fixed series
and **1993-01-01T00:00:00Z / 1993-02-01T00:00:00Z**, with `limit=10000`. A next
page, incomplete page count, wrong series, date window, unit, timestamp or
statistic stops interpretation. No automatic paging, retries, shorter-window
fallback, changed source or full-calendar execution is permitted.

| Resource | Fixed ceiling / runtime selection |
|---|---:|
| New HTTP requests | One GET |
| Native body-wire bytes, including transfer framing | 2 MiB |
| Status/header bytes | 16 KiB |
| Workers | One, serialized through the overnight packet lock |
| Execution | 180 seconds; finite socket deadline checked before every read |
| Maximum retained package | 3 MiB |
| Selected narrower retention admission | **512 KiB**, as an explicit authorization field |
| Full-history requests authorized | Zero |

The 512 KiB selection is justified by observed compression, but it is a **hard
limit rather than a compression promise**. If the complete native response does
not fit after lossless compression and report reservation, the attempt ends HOLD.
All wire bytes remain charged, and the receipt retains the observed content
length and SHA-256 with an explicit `full_archive_retained=false`; such a result
cannot qualify the numerical observations. No larger allocation or alternative
directory is inferred.

The transport reuses the qualified modern bounded wire reader with a separately
declared two-MiB body allowance and the unchanged 16 KiB header/30-second socket
limits. It mutates none of the predecessor's global limits. An unsuccessful or
incomplete HTTP response is charged conservatively, including uncertain exposure.
The compact durable ledger preserves the request's full reservation, selected
response metadata and settlement; it does not grow with TCP fragmentation.
Independent reconciliation assigns the full body and header reservations to an
open, missing or truncated settlement. Final receipts use this durable accounting
rather than trusting partial in-memory counters. Sockets close even when logging
fails, and a fresh deadline check after TLS connection precedes the HTTP send.

The source requests unencoded native HTTP content, computes its SHA-256, then
stores **lossless local gzip** with a second SHA-256. Decompression must reproduce
the native bytes before interpretation. A second uncompressed native disk copy
is not retained. The complete original GeoJSON therefore preserves precision,
feature identities, geometry, approval status, other qualifiers, method category,
modification metadata and provider response metadata. Local compression does not
reduce charged native wire bytes.

## UTC quadrature, diagnostics and revisions

The unchanged `daily_means` operator requires actual daily endpoints and no gap
greater than one hour. It uses piecewise-linear trapezoids and the retained
conversion 0.0283168466 from ft³/s to m³/s. Independent Decimal integration checks
complete days with the predeclared relative 5 × 10⁻¹⁴ and absolute 10⁻¹² m³/s
arithmetic tolerance.

Every requested day appears in `utc_days.csv`, including days with no data or
incomplete support. Null/invalid points and missing endpoints remain explicit;
they are neither dropped to bridge a gap nor replaced by interpolation. A missing
shared midnight invalidates both adjacent daily integrals. Duplicate month-level
timestamps and feature IDs are refused before daily partitioning.

Numerical completeness and the unadopted approved/no-other-flag candidate are
reported separately. All historical publication fields remain UNKNOWN and all
as-of release flags remain false. The method retains the observed whole-day
calendar and does not change the prior 43-day diagnostic coverage record. At most
28 requested January days are new to that record; actual newly observed days
depend on the response.

The new capture is compared against the retained modern January 1 day and legacy
January 1–3 window. Changed values and quality encodings are recorded by edition
and timestamp. No automatic overwrite, favorable-edition choice or semantic
decoding of legacy `[91]` occurs.

Even a complete January capture is **diagnostic coverage**, not historical input
adoption. For later origin views, a complete UTC observation for issue day T
ends after the information deadline T23:59 UTC. For the latest December 25, 2022
origin, the latest potentially eligible completed training day is December 24,
subject to actual publication evidence. Later verification observations have a
separate role and cannot become calibration inputs merely because they were
retrieved in the same investigation.

## Implementation and reproduction

Owned implementation:

- [`prepare_usgs_utc_history_pilot.py`](../../scripts/prepare_usgs_utc_history_pilot.py)
- [`test_prepare_usgs_utc_history_pilot.py`](../../tests/python/test_prepare_usgs_utc_history_pilot.py)

The public preparation APIs are `make_manifest()` and `make_plan(manifest_path)`.
The controller freezes the sources, saves `usgs.manifest.json`, then saves the
source-bound plan and authorization. `execute(plan_path, authorization_path,
guard=...)` calls shared-resource admission before its permanent single-use
marker or output directory. The output is exactly:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  overnight_input_preparation_20261210_r01/usgs_month_r01/
```

The CLI accepts `--authorization`; its helper reference must be source-bound.
Actual request counts, raw and gzip identities, source bindings, daily-table
identity, full archive retention, eligibility holds and any failure are written
to `receipt.json`. The full-calendar proposal remains inert after the pilot.

```sh
python3 -B -m pytest -q tests/python/test_prepare_usgs_utc_history_pilot.py
```

The final suite passed **32 offline cases**. It covers deterministic calendar
and leap-year partitions, analytic monthly means, missing shared midnight,
invalid values, unknown qualifiers, pagination and identity failures, revised
observations, bounded real HTTP parsing, lossless gzip, narrower-cap failure,
raw preservation on interpretation failure, authority changes, shared-resource
refusal and exhausted single-attempt behavior. It also forces response-header
and settlement log failures, one-byte TCP fragments, torn/oversized ledgers and
deadline crossings during reservation or TLS setup. Tests prohibit live sockets.
Each final receipt binds the exact ledger path, bytes and SHA-256. A clean
settlement additionally requires exactly one owned HTTP 200 status record;
missing, duplicate or unsuccessful status evidence forces conservative closure.

This agent prepared code, tests and documentation only. The supervising
controller owns runtime preparation, finite admission, any actual launch,
monitoring and the authoritative execution record.
