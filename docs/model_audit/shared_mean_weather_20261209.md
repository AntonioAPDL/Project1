# Typed scalar weather preparation and common model mapping

9 December 2026. This implements an optional preparation interface from the
[input completion plan](weather_input_completion_plan_20261209.md). It does
not adopt the representation, qualify historical sources, fit a model or
replace an article input. The existing 31-member reader remains available
with its original public arguments and output.

## Representation and interface

`shared_inputs_prepare_mean_v3(history, weather_summary, origin, ...)` accepts
an explicitly typed physical mean/control summary. The normalized view retains
schema 2 and the existing kind so the qualified product/model mapper can reuse
the common calendar, observation masks and feature builder. The distinct
weather representation and its digest identify this optional route.

The input is a list with exactly these entries:

| Entry | Required content |
|---|---|
| `schema_version`, `kind` | `1L`, `gefs_mean_control_daily_physical_summary_v1`. |
| `definition` | The fixed `(30*provider_perturbed_mean+control)/31` definition, count 30, explicit control inclusion and nominal combined count 31. |
| `precision` | Conditional numerical discrepancy against the decoded individual31 physical mean under declared assumptions; rule SHA-256 and nonempty assumptions. These are not forecast uncertainty, predictive intervals or posterior variances. |
| `provenance` | Inventory, native-qualification and fixed-point SHA-256 identities, plus 448 typed native-field references. |
| `days` | Exactly 28 UTC daily physical precipitation/soil values, their numerical bounds and explicit prior-cycle/calendar/operator fields. |

Call `shared_mean_weather_v3_specification()` for the exact tags, definition,
precision meaning and required column names. This prevents a caller from
guessing a replacement member schema. A plain 28-row table does not satisfy
the new interface, and a scalar summary does not satisfy the original reader.

Daily rows cover T+1 through T+28, using the T−1 00 UTC issue. Each row declares
four six-hour precipitation intervals and four instantaneous soil right
endpoints, with exact native lead boundaries, interval start/end and the
`six_hour_right_endpoint_mean` statistic. Precipitation is finite and
nonnegative; soil is finite in [0,1] m³/m³. Numerical bounds must be finite and
nonnegative, with units stated in their column names. Physical averaging
precedes any feature transformation.

The 448 provenance rows comprise 28 days × four endpoints × two variables ×
two roles. Their exact columns are `target_date`, `lead_hours`, `variable`,
`role`, `native_perturbed_count`, and `message_sha256`. Variables are SOILW/APCP;
roles are `provider_perturbed_mean`/`control`. Every recorded native count must
be 30, with unique message identities and the complete expected key set.
No ordinary member identity is invented for a provider mean. Counts and hashes
establish submitted structure and identity, not actual participation,
physical correctness, historical publication or source approval.

The consumer performs no file access or native decoding. Actual producer
qualification must establish the corresponding metadata, physical point,
layer, intervals, role, bounds and source evidence before a release can use
the summary. The source and fitting flags remain false regardless of a
well-formed input. Supplying readiness/adoption claims in place of the typed
schema is refused.

## Constructing a boundary input from retained evidence

For a complete pilot, use its daily comparison rows to form the physical
daily values and conditional bounds: `candidate_mean31` and
`strict_absolute_bound31`, separately for APCP and SOILW. Use all 224 provider
mean fields and their 224 corresponding retained controls for provenance.
Take mean hashes/counts from the qualified mean records and control hashes
from their rechecked native-point records. This does not require parsing
historical discharge or verification columns.

The following illustrates assembly after those exact tables have been
prepared; it is not a source-approval or fitting command:

```r
spec <- shared_mean_weather_v3_specification()
weather_summary <- list(
  schema_version = spec$schema_version,
  kind = spec$kind,
  definition = spec$definition,
  precision = list(
    kind = spec$precision_kind,
    bound_reference = spec$bound_reference,
    rule_sha256 = bound_precision_rule_sha256,
    assumptions = declared_precision_assumptions),
  provenance = list(
    source_inventory_sha256 = bound_inventory_sha256,
    native_qualification_sha256 = bound_native_qualification_sha256,
    fixed_point_sha256 = bound_fixed_point_sha256,
    native_fields = native_references[, spec$native_columns]),
  days = daily_summary[, spec$daily_columns])
view <- shared_inputs_prepare_mean_v3(
  normalized_history, weather_summary, origin,
  recipe = "ppt_soil", diagnostic_start = "2010-01-01")
```

`daily_summary` must also contain the exact `spec$time_contract` and all
required time fields. The rule and evidence identifiers refer to actual
retained records; a correctly shaped SHA-256 string is not its own scientific
proof. A weather-only numerical replay can use separately labelled synthetic
response columns for an input-mapping fixture, without opening unqualified
historical responses or fitting a model. Such a fixture is not an
authoritative history. Full normalized histories retain the common 1993 start;
the existing explicit 2010 diagnostic option and all response-mask checks are
unchanged.

## Shared behavior and retained limitations

The common history/feature logic is factored once. The original public
`shared_inputs_prepare_v2` passes its original member decoder to that private
core; the optional mean route passes the typed scalar decoder. The legacy
868-member-day requirement and its refusals are unchanged. The scalar view
contains **no member rows** and explicitly records that individual weather
paths and ensemble spread are unavailable.

The representation digest binds the definition, conditional precision,
canonical native provenance and daily summary. It uses the existing R
serialization-version-2 SHA-256 convention, not a cross-language canonical
JSON digest. Changing values, bounds, assumptions or evidence changes that
identity. Reordering input daily/native rows or columns is canonicalized.

The product adapter propagates the actual weather-mean order and digest;
the common mapper rechecks them and carries the digest into every model's
binding. Mutated or stripped scalar metadata cannot silently enter as a
legacy member view. All nine variants share the physical weather and ordered
features. M-T0 retains forecast direct regression while its existing transfer
policy remains unchanged.

The mapper remains independently sourceable for serialized legacy views; it
does not require a new globally loaded weather helper. For scalar views it
loads the typed validator privately from the supplied `repo_root`, without
changing that public argument or publishing a helper into the caller's
environment. Standalone mappings of both serialized routes are tested.

NWM and GloFAS remain hydrological member arrays of 8×7 and 28×51. Their
existing model-scale averaging transforms each discharge member first;
scalar weather is averaged on the physical scale before feature transforms.
The new route changes no likelihood, state recursion, covariance, prior,
discount, quantile synthesis or compact producer. Source-specific response
masks preserve calendar states; they still cannot supply missing weather.

## Verification and evidence

The final focused suite passes **38 cases / 173 expectations**. It includes
all-nine actual input mappings, equal-feature comparison against a genuine
31-member fixture, source/precision identity changes, canonical ordering,
direct regression in M-T0, physical transformation order, historical scaling,
source-specific gaps, post-preparation mutation and 30 refusal cases for
incomplete or ambiguous summaries. These are input checks, not model fits.

The unchanged shared-input suite passes 33 cases / 180 expectations; the product
suite passes 7 cases / 98 expectations. Together the selected run passes
**78 cases / 451 expectations**, with no failures, warnings, errors or skips.
Separately, 12 complete legacy outputs covering all three recipes, both
precipitation transforms and both none/zscore scaling were captured before
factoring. Their complete objects remain identical afterward, as do the public
v2 formals.

Runtime evidence is under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_inputs_completion_20261209_r01/shared_mean_weather/`:
`legacy_before.rds`, `legacy_parity.r01.json`, the selected JUnit records,
`fixture_verification.r01.json`, `mapper_regression.r02.json` and
`source_manifest.r02.json`. The final new suite is `checks_1.r02.xml`; the
unchanged shared-input/product results remain `checks_2.r01.xml` and
`checks_3.r01.xml`. The earlier new-suite report and source binding remain
preserved development evidence. Review identified and corrected an unwanted
global-helper dependency in the mapper; only the changed focused suite needed
repeating afterward.
No model was fitted, no native source was requested, and no readiness or
adoption record was manufactured.

```sh
Rscript -e 'testthat::test_file("tests/R/test_shared_mean_weather.R", reporter="summary", stop_on_failure=TRUE, stop_on_warning=TRUE)'
Rscript -e 'testthat::test_file("tests/R/test_shared_inputs_v2.R", reporter="summary", stop_on_failure=TRUE, stop_on_warning=TRUE)'
Rscript -e 'testthat::test_file("tests/R/test_shared_product_forecasts_v2.R", reporter="summary", stop_on_failure=TRUE, stop_on_warning=TRUE)'
```

A later source-qualified release and representation decision remain separate.
The interface's existence does not close the historical CFS/NLDAS, UTC gauge,
hydrological-product or full-coverage gates.

## Offline producer-to-reader conversion

`scripts/prepare_mean_weather_summary.R` converts a completed origin from
`collect_gefs_mean_future.py` into the typed summary above. It requires the
actual bound campaign manifest, completion receipt, 28-row daily table and
224-parent/448-field provenance record. It reads retained weather evidence
only; it makes no network request and opens no history, response or product
columns.

Before conversion it rehashes the producer's frozen source closure and the
bound inventory/table/provenance files, then verifies every native payload and
request receipt. Parent/index sizes, ETags, last-modified timestamps and native
content ranges must agree with the bound catalogue. Exactly the prior-day
00 UTC issue, 112 six-hour endpoints for each of provider mean and control,
both physical variables, the fixed 0.5-degree point and 0–0.1 m soil layer are
required. Missing or duplicate tasks and mismatched decoded source/time/count/
geometry metadata are refused. Native decoding is not repeated; its retained
result is checked against the identity-bound frozen producer and payloads.

The converter separately reconstructs the physical daily combination and
replays the conditional numerical-envelope rule in double precision, with a
roundoff allowance of 128 and 256 machine epsilons times the larger of one and
the reconstructed value, respectively. This is a consistency check of the
reported rule; it does not prove the historical producer's algorithm or all-30
participation. Bounds remain conditional numerical discrepancy bounds against
the decoded 31-member physical mean, never weather uncertainty or posterior
variance.

The converter exclusively creates a new output directory containing
`weather_summary.rds`, `fixed_point.json`, `lineage.json` and
`validation_receipt.json`. The actual retained fixed-point record, frozen
producer, inventory and completion identities supply the typed provenance
identifiers. The receipt records all 448 native references, the validator and
converter source identities, and the representation digest. It remains
`prepared_unqualified`, with source adoption, historical availability and
fitting authorization false. Reusing an existing output directory is refused.

```sh
Rscript scripts/prepare_mean_weather_summary.R \
  --completion /absolute/path/origin=YYYY-MM-DD/completion.json \
  --manifest /absolute/path/manifest.json \
  --output-dir /absolute/path/new_prepared_origin_directory \
  --repo-root /absolute/path/repository
```

The separate fixture suite is
`tests/R/test_prepare_mean_weather_summary.R`. Its retained-byte files are
explicitly synthetic metadata fixtures, not invented GRIB qualification.
The suite checks complete conversion, exact RDS roundtrip, source corruption,
duplicate/missing tasks and days, incorrect soil/point/grid/count/time metadata,
daily arithmetic and bounds, false capability flags and archive/range identity.
Its final targeted run passes **7 cases / 48 expectations**, with no failures,
warnings, errors or skips; evidence is `shared_mean_weather/converter_tests.r02.xml`
under the runtime root above. The earlier development report is retained.
Only the new converter suite was repeated; the previously qualified shared
reader, adapters and mapper were unchanged.
