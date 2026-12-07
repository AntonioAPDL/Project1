# Compact-output capability correction: 7 December 2026

## Scope and result

New compact exports use `calibration_compact_forecast_v2`. Retaining a small
endpoint summary is now reported separately from having a qualified parameter
plotting reader. Finalizers also promote the actual adapter's direct-model
identity into the validated record and manifest. No fitted values, forecast values, scores, random-number
traversal or model algorithms changed. This correction does not qualify the
automatic full-fit compact producer or authorize a fitting campaign.

| Field | New v2 meaning |
|---|---|
| `endpoint_summaries_saved` | Whether a non-NULL endpoint summary was retained and passed the existing small-summary checks |
| `endpoint_parameter_plots` | `FALSE`: no parameter-plot reader has been qualified |
| `predictive_plots` | Existing predictive forecast plotting remains supported |
| `exact_restart` | `FALSE` |
| `unrestricted_resynthesis` | `FALSE` |

Summary retention does not establish completeness, interval accuracy or
suitability for a particular parameter plot. Those require a separate named
summary specification and reader qualification.

## Existing records

The reader accepts both v1 and v2, requires the manifest and payload schemas to
agree, and validates each schema against its own exact capability contract.
Existing v1 records are never rewritten or migrated. Their original
`endpoint_parameter_plots` flag remains unchanged for read compatibility; in
v1 it indicated summary retention, **not** demonstrated parameter plotting
support. A v1 `TRUE` must not be read as a plotting qualification.

The existing checks for referenced source files, payload hashes, forecast
quantiles, score replay and immutable export paths remain in force. As before,
historical references must resolve to their frozen source versions for source
verification to pass; accepting an older schema does not waive identity checks.

## Actual producer path and remaining qualification

The available forecast-only path is:

1. Supply an already fitted Gaussian result, or a correctly projected quantile
   forecast cube with all seven probabilities.
2. Use the corresponding adapter and finalizer in
   [`driver_adapters.R`](../../R/calibration/driver_adapters.R) and
   [`finalize_forecast.R`](../../R/calibration/finalize_forecast.R).
3. The finalizer calls `cco_export()` and strict `cco_read()` in
   [`compact_outputs.R`](../../R/calibration/compact_outputs.R). The explicit
   [`export CLI`](../../scripts/export_calibration_compact.R) provides another
   path from a declared forecast file and metadata.

This is not an automatic replacement of the unified fitting queue's historical
save and sampling routines. Saved small Gaussian fixtures previously exercised
the replay path; six quantile finalizer fixtures exercise synthesis from
synthetic cubes. Neither establishes the complete nine-model production
fit-to-compact loop. Correct projection across changes in active products,
day 8/day 9, random-number traversal and all seven quantile constituents still
need their planned producer qualification before expensive runs.

The narrow finalizer identity connection is now implemented:

- `calibration_finalize_forecast()` calls
  `calibration_compact_model_metadata()` to bind the adapter's actual direct
  specification to `metadata$model_specification` and the manifest identity
  fields. The nested adapter specification remains available and must match.
- A caller's requested `metadata$model_specification` is optional. If supplied,
  it must agree exactly with the adapter's actual canonical specification.
  A forecast without direct identity cannot be labelled as the new model.
  A malformed adapter identity is rejected before an output directory is created.
- Gaussian adapters check agreement between fitted-result and fitted-state
  specifications when both exist. Quantile adapters check that constituent
  probabilities agree with the forecast cube's declared probabilities; all
  seven constituent identities survive full synthesis and readback.
- The full quantile finalizer accepts an appended `model_specification`
  argument for the actual constituent specifications, defaulting to the cube's
  corresponding attribute. An explicit argument and an existing cube attribute
  must agree. A requested metadata declaration is never used to supply a missing
  actual identity. Existing positional calls remain compatible.
- Legacy forecasts retain no direct-model label. The supplied
  `metadata$effective_config` is preserved unchanged; the new identity does not
  invent a meaning for arbitrary configuration keys. Its declared hash covers
  direct-regression settings and the stated univariate forecast rule, or the
  corresponding set of constituent specifications. It is not a complete
  identity of every statistical control, input or executed source.

This closes a metadata wiring gap in the forecast finalizers, not the separate
full-fit producer qualification described above.

## Verification

Five bounded synthetic test files passed **342 assertions**, with zero failures,
errors, warnings or skips. No models were fitted and no real observations were
loaded. Coverage includes:

- v2 scored and forecast-only exports with and without endpoint summaries;
- exact forecast and score replay, plotting, finalizer and selection compatibility;
- independent v1 capability fixtures with and without summaries, unchanged
  manifest/payload hashes after reading, and unchanged score/forecast values;
- rejection of false v2 plotting claims, false summary-retention claims,
  unknown schemas and manifest/payload schema mismatches;
- existing direct-model identity validation and compact size checks.
- automatic identity promotion for all three Gaussian and six quantile
  finalizers, optional matching requests, incompatible requests, inconsistent
  Gaussian state declarations, mismatched quantile constituent probabilities,
  malformed adapter hashes and rejection before export;
- full quantile-wrapper calls using cube-attached and explicitly supplied
  actual specifications, conflicting actual declarations, and requested
  declarations that cannot substitute for missing actual identities.

The per-file counts are 89 (compact output), 51 (predictive plotting), 168
(finalization), 14 (selection) and 20 (direct-model output). The immutable
machine-readable receipt, source hashes and R session details are at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/compact_capability_20261207_r03/`.
The earlier r01 capability-only and r02 initial identity receipts are preserved. A repository-wide scan of
R, Python and JSON source/configuration files found no additional consumer that
hard-codes compact schema v1; the R CLI, plotting, finalization and selection
paths exercised here all read newly written v2 records.

Reproduce the relevant checks from the repository root with:

```sh
Rscript -e 'for (file in c("test_calibration_compact_outputs.R", "test_calibration_compact_plots.R", "test_calibration_finalize_forecast.R", "test_calibration_selection.R", "test_direct_regression_outputs.R")) testthat::test_file(file.path("tests/testthat", file), reporter = "summary", stop_on_failure = TRUE, stop_on_warning = TRUE)'
```
