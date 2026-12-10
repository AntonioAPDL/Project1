# Current weather-reader diagnostic

This is a separate, offline readback of the current weather reader against the
retained January 23, 2021 GEFS candidate. The existing producer and its earlier
reader receipts remain unchanged. A passed historical terminal replay certifies
the code and assets actually used at that time; it does not certify a later
reader revision.

The diagnostic does not qualify historical weather publication or numerical
editions, release a common model input, run a model mapper, or fit any model.
The complete gauge, historical covariate and hydrological-product source union
is outside its scope. In particular, it cannot establish all-nine-model input
readiness.

## Authority and prerequisites

[`qualify_current_weather_reader.py`](../../scripts/qualify_current_weather_reader.py)
provides `make_plan(repository, output, consumer_path)` and
`execute(plan_path, authorization_path, guard=callable)`. Creating a plan reads
local files only. The retained consumer authorization selects exactly the
January 23 inherited candidate and its true producer lineage. The plan binds
the current 27-file assessment closure, the diagnostic executor, Rscript binary,
and retained R/package environment evidence. A later code change requires a new
plan, rather than replacing a hash inside an old receipt.

Execution requires a new root-reviewed authorization with these fields:

| Field | Required value |
|---|---|
| `kind` | `current_weather_reader_diagnostic_authorization_v1` |
| `root_review_approved` | `true` |
| `plan`, `executor` | Exact absolute path, bytes and SHA-256 references |
| `terminal_completion` | New exact reference to an actual passed terminal completion |
| `maximum_retained_bytes` | 262144 |
| `maximum_r_children` | 1 |
| `expires_utc` | Explicit finite UTC deadline |
| `network_requests`, `model_fits_started` | 0 |
| `guard_helper` | Source-bound root resource module for CLI use |

The terminal assessment must contain an actual passed native replay and a
prepared entry matching the exact pilot completion. A valid partial-scope
terminal pass may support this one completed origin. An earlier HOLD, a
hash-only inventory, or a terminal pass for another origin cannot do so.

Before any output or child execution, the shared resource guard must admit the
entire 256 KiB packet. The output path must be new and its single-use marker
absent. The marker is never removed for a retry. There is one R child, bounded
to 180 seconds, with a 4 KiB combined-output ceiling; excess child output is
refused before being retained. Code and retained evidence identities are checked
before and after execution. No R execution or acquisition was needed to prepare
this implementation.

## Numerical readback

The child verifies the actual R and digest/jsonlite versions. It invokes the
existing `prepare_versioned_weather_summary.R` function once, with the current
bound repository and retained producer completion, manifest and qualification.
The converter retains its original lineage, native-range, daily-operator,
conditional numerical-bound and typed-reader checks. If that current code
cannot consume the retained schema, the diagnostic records HOLD; it does not
substitute a historical validator or rewrite producer ancestry.

The fresh summary is compared exactly with the retained typed summary:

| Object | Required comparison |
|---|---|
| Daily physical means | 56 values: 28 precipitation and 28 soil-water values |
| Conditional numerical bounds | 56 separate entries; these are not forecast uncertainty |
| Daily calendar and metadata | All 17 columns and all 28 target days |
| Native provenance | All 448 field rows, including exact message identities |
| Spatial definition | Identical fixed-point content and SHA-256 |
| Typed summary | Exact complete R-object equality |
| Producer ancestry | Completion, manifest, producer, daily table, native provenance and catalogue unchanged |
| Current reader | New conversion receipt must identify the current bound reader actually executed |

Only compact converted RDS/JSON outputs, a bounded child log and a diagnostic
receipt are retained. Existing native files are referenced, not duplicated.
The entire new output packet must remain within 256 KiB; its code bindings are
references rather than another copy of the 27-file closure. Shared family,
ancillary, summary and free-space limits remain additional constraints.

The success label is `PASS_DIAGNOSTIC_ONLY`. Every receipt preserves false
source-adoption, numerical-edition, historical-publication, fitting,
all-nine-consumer and common-release flags. Any discrepancy remains HOLD with
the existing evidence intact. A successful pilot supports a separately costed
extension of this same weather-reader check to other completed origins; full
model input readback still requires its own source union and authority.

## Offline verification

[`test_qualify_current_weather_reader.py`](../../tests/python/test_qualify_current_weather_reader.py)
uses temporary synthetic byte files and an injected child fixture, never R or
HTTP. It checks exact 27-file binding, finite authority, capacity admission
before the marker/child, stale-reader refusal, actual replay and exact pilot
requirements, changed comparison counts/provenance/authority, failure retention
and single-use execution. These software fixtures are not a numerical test of
the real retained weather summary; that requires the separately authorized
actual child execution.

## Actual run and diagnostic reconciliation

The first frozen implementation (`49367c79…`) converted the retained pilot, then
refused a hash-reference list comparison. All six saved reference dictionaries
agree exactly. A separate [existing-object readback](current_weather_readback_reconciliation_20261210.md)
passed at 12:08 Pacific on December 10: the observed difference was R `double`
versus `integer` storage of the same byte count, not changed data or ancestry.
The original frozen source, receipt and HOLD are preserved. The repository
comparator now compares exact named path/size/SHA values with finite integral
byte-count checks; all typed scientific data comparisons remain unchanged.
The isolated R fixture directly exercises this distinction without conversion.
