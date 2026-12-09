# Weather-mean predictor sensitivity: method and execution record

9 December 2026. This implements the predictor assessment in the
[input-completion plan](weather_input_completion_plan_20261209.md).
It makes no HTTP request, reads no verification observations, fits no model,
selects no scientific setting, and does not adopt a weather source or change
the existing member-based input contract. Numerical findings remain conditional
on the frozen upstream GRIB/arithmetic qualification.

## Scope and actual feature definition

The candidate physical predictor is `(30 * provider perturbed mean + control) / 31`.
The reference averages the retained 31 decoded individual fields. Daily
precipitation sums four disjoint six-hour accumulations; soil averages four
instantaneous right endpoints. The predictor audit consumes their qualified
daily values and the **strict 31-member discrepancy bounds**, not the broader
common-latent diagnostic.

[`audit_weather_mean_features.R`](../../scripts/audit_weather_mean_features.R)
uses the actual
[`calibration_build_features`](../../R/calibration/input_contract.R) implementation
for complete calendars. An independent scalar date-by-date implementation
checks its antecedents, raw features and scaling. It does not import the
production lag or scaling helpers. Both use R's elementary arithmetic and
`log1p`; this is an independent calendar/arithmetic implementation, not a
second native decoder or independent transcendental library.

The current feature definitions are:

1. Physical ensemble means precede every transformation. Precipitation is
   either unchanged or transformed by `log1p` on its recorded millimetre scale;
   soil retains its physical m³/m³ scale.
2. The antecedent is the physical mean of the preceding three precipitation
   days, excluding today, followed by the chosen precipitation transformation.
3. The interaction multiplies transformed current precipitation by physical
   current soil before column scaling. It is not a mean of memberwise products.
4. Centers and scales are estimated solely from the historical prefix.
   Both forecast representations receive the same historical constants.

All three existing recipes, both precipitation transformations and all three
supported scaling conventions (`none`, `sd`, `zscore`) are checked: 18
diagnostic specifications. This checks interface flexibility; it does not select
a recipe, transformation, scale convention, lambda or prior.

## Partial versus complete evidence

The six initial nonconsecutive candidate days support pointwise precipitation,
soil and interaction comparisons only. The sparse candidate never enters the
production feature builder and is never completed with reference values.
The complete reference calendar can independently qualify the builder, but
its self-check is labelled as reference verification. Candidate antecedents
and complete production designs remain **NOT ASSESSED** until a complete
candidate calendar and explicit historical boundary inputs exist.

For a complete 28-day candidate, both branches enter the unchanged production
builder. Each specification must reproduce an independent calculation, and
its historical feature matrix, centers and spreads must remain identical
between branches. Forecast errors enter first-day antecedents only when the
required preceding dates themselves belong to the forecast path.

Any real historical scale assessment uses only weather columns from the
preserved **2010-01-01 through issue cutoff** prefix. The raw source file is
hash-bound, but gauge/hydrological-product columns are skipped during CSV
parsing. No pre-2010 row enters feature construction. Historical publication
and numerical-edition qualification remain unresolved: these scales are
**diagnostic and source-unqualified**, never authoritative normalization.

The diagnostic explicitly uses the existing `zero_before_start` initial-lag
option for the beginning of its 2010 prefix. This is a declared computational
boundary convention, not a claim that unobserved 2009 precipitation was zero.
Final accepted history, carry-in and scaling remain separate decisions.
The production constant-feature threshold and fallback are recorded unchanged;
constant or near-constant columns do not imply small practical effects.

## Bound propagation and acceptance

The inherited daily physical allowance is not fitted to predictor differences.
For nonnegative reference precipitation p and strict bound B, the log interval
is the monotone image of `[max(0, p-B), p+B]`. Stable `log1p` ratios evaluate
the upper and lower deviations without adding a dry-weather epsilon.
Antecedents propagate physical bounds through their preceding-day average
before transformation. For a product of two features, use

`|s| * Bp + |p| * Bs + Bp * Bs`.

Column scaling divides that bound by the common historical spread. All
constituent upstream endpoint and daily strict checks must already pass.
No aggregate cancellation or broader diagnostic can rescue a failed endpoint.

Local binary64 verification allowances are recorded separately using an
explicit operation-count bound. They check independent implementation
roundoff. They **never turn an observed strict-bound exceedance into a pass**:
an exceedance within that numerical allowance receives
`numerical_borderline_hold`; a larger exceedance receives
`strict_bound_failure`. Both hold progression. This allowance is not a new
physical tolerance or a guarantee about an unknown historical producer.

The report distinguishes:

- Pointwise conditional numerical compatibility for the assessed dates.
- Complete candidate feature construction, assessed only when its calendar
  and common historical boundary are complete.
- Diagnostic standardization, pending eligible history.
- Practical equivalence, **UNDECIDED** without an independent effect budget.
- Predictive equivalence, **not assessed** by this input-only calculation.

No percentage or standard-deviation cutoff certifies practical equivalence.
Exact zero/nonzero changes and absolute/standardized differences are reported
through the row-level results; percentage summaries must exclude zero
denominators. A small physical difference can be amplified by a near-constant
historical scale. Changed rolling-history representations require a separate
assessment because they may also alter historical centers, scales and priors.

## Bound execution and reproduction

The sourceable module also provides a command-line interface:

```sh
Rscript scripts/audit_weather_mean_features.R \
  --spec /absolute/path/frozen_feature_spec.json \
  --output /absolute/path/new_feature_report.json
```

The specification has kind `weather_mean_feature_audit_spec`, declares the
origin and `diagnostic_start: "2010-01-01"`, binds the production builder's
identity, and provides `inputs.reference`, `inputs.candidate_analysis` and
optionally `inputs.history`. Each source has path, SHA-256 and byte length.
`repo_root` locates the unchanged production builder; its actual hash must
match the specification before analysis. Reference dates must be exactly
T+1 through T+28. The candidate analysis must have an upstream
`strict_conditional_pass` status and one qualified APCP/SOILW pair per day.

Outputs are written only to a new path and bind the specification, sources,
builder and R/jsonlite environment. Existing outputs are never overwritten.
Raw source identities and runtime execution-source freezes remain in the
parent preparation receipts; replay must use a new report path and compare
results without creating any new network allowance.

Run the focused synthetic checks from the repository root:

```sh
Rscript -e 'testthat::test_file("tests/R/test_weather_mean_features.R", reporter="summary", stop_on_failure=TRUE)'
```

These checks cover the complete production/independent design comparison,
partial no-fill behavior, zero/tiny precipitation, opposite error signs,
interaction ordering, antecedent timing, future-mutation invariance,
constant/near-constant scales, strict-failure preservation, invalid support,
duplicate/missing dates, failed upstream endpoints, weather-only 2010 parsing,
source mutation, a complete synthetic command-line run, and immutable outputs.
They create no weather download or real-data fit.

Actual runtime identities, focused test results and real-data findings are
appended only after their executions; the method above is specified before
the extended candidate values are analyzed.

## Completed synthetic qualification

The focused repeat completed on December 9 with **14 test blocks and 62
assertions, zero failures, errors, skips or warnings**. Its JUnit record is
`features/feature_tests.r01.xml` under the input-completion runtime. The
source freeze `features/source_freeze.r01.json` binds that proof, the test
source, the production builder and the executed audit entry.

| Component | SHA-256 |
|---|---|
| Audit entry | `bf99d09d1e3c208b920d4a49583a6a0ddb9ce84735a1d6be2e3b5e9c8841266d` |
| Focused tests | `7aefe3a06b5059b23e824ea01b8a460cc765b71df109293f0706a4c74c4a7614` |
| Unchanged production builder | `755f8d5bc00da1e798b1988be4250cfc2c92b852c381587eb0205269e777fa71` |
| JUnit proof | `0cd5c5a39f122455c252f289bd60b25b5a09165f7670d7f5023caab2848dac70` |

Runtime:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  weather_inputs_completion_20261209_r01/features/
```

The earlier development run had one test-only named-scalar assertion mismatch;
the scalar expectation was corrected before the passing repeat. No production
feature builder or numerical algorithm was altered by that correction.

## Six-day pointwise findings

The same frozen entry completed the no-history pointwise specification in
less than one second. **All 36 reported feature rows passed their conditional
strict bounds; zero received a numerical-borderline hold.** Soil is repeated
under the two precipitation transformations; these rows are correlated
comparisons, not independent forecast studies. Candidate antecedents and a
complete production candidate matrix remain unassessed in this report.

| Feature | Largest absolute difference |
|---|---:|
| Physical precipitation | 0.1161290323 mm |
| Physical soil | 0.0001935466643 m³/m³ |
| Physical precipitation × soil | 0.02812703175 mm·m³/m³ |
| `log1p` precipitation | 0.04068357664 |
| `log1p` precipitation × soil | 0.009863419344 m³/m³ |

These numbers do not establish practical equivalence. The report explicitly
leaves it undecided, records no authoritative historical scaling, and records
zero model fits. Its immutable artifacts are:

- `features/stage1_pointwise_spec.json`, SHA-256
  `b0a4f5f8101df2f57c94d423a67151e417210c075e57b72c0d36f19ec710aecf`.
- `features/stage1_pointwise_report.json`, SHA-256
  `030a483a46687ede353de6e248d4ce7fb056e31dcdf7edbc90bc4eacc693d016`.

The complete 2010-prefix reference-builder check is recorded below. The
passing synthetic builder tests and pointwise result permit consideration of
the bounded contiguous native comparison; they do not adopt its representation
or qualify final normalization. No unqualified historical scale is made a
prerequisite for retrieving an explicitly diagnostic weather-field sample.

## Qualified equivalent reference-lookup revision

The first frozen implementation (`r01`) repeatedly passed an entire `Date`
vector to scalar `match`, causing repeated date formatting during the independent
2010-prefix check. Its frozen source and ongoing execution were preserved.
The separately qualified `r02` converts ISO dates once to exact integral numeric
day counts before those same scalar lookups. Lag membership, arithmetic order,
feature definitions and scientific settings are unchanged. This still differs
from the production builder's vectorized lag construction.

The updated repeat passed **15 test blocks and 66 assertions**, with zero
failures, errors, skips or warnings. The original 62 assertions remain; four
additional assertions compare original `Date` and numeric-day scalar lookup
over 428 days spanning February 29, 2012, with lag lengths one, three and seven.

| r02 component | SHA-256 |
|---|---|
| Audit entry | `dd48ac5ff9b1a11b2f2c9c96c3bcbb3283a19b8129f5430fe3cbfba471f06412` |
| Focused tests | `ef7a274b081ead196daa7bb988d29350784672a1b454a6607a86a38dfd6d693d` |
| JUnit proof | `f4b4ccedde85179129a8bc5527735abf0251a2657ba5a7a0186e0785d15f69b4` |
| Same-input stage-1 report | `07ac4c23fc9055e950b131c004007c1ae36588e65a4db375d1eab339fe510772` |

`features/source_freeze.r02.json` binds the new entry, tests, JUnit,
`stage1_spec.r02.json` and the original source freeze. The original production
builder hash remains unchanged. Neither source revision overwrites an older
entry, report or specification.

The r02 real diagnostic used the permitted weather-only 2010-01-01 through
2021-01-23 prefix. **All 18 complete reference-builder specifications passed**
their independent checks; the largest local arithmetic difference was
`1.4210854715202004e-14`. All 36 six-day pointwise rows also passed. No complete
candidate production design or candidate antecedent was inferred from those
sparse days. Final normalization remains pending eligible history, and
practical equivalence remains undecided.

The original r01 check subsequently **completed and passed without
interruption**. Comparing the same complete historical prefix showed **exact
equality of every scientific report field** between r01 and r02, including
all 18 reference specifications and 36 pointwise rows. Only the specification
identity was excluded, because it binds the different source revision.
`features/r01_r02_equivalence_receipt.json` records the comparison, with
SHA-256 `f63a111e9c40d80a819af30e3d416fd5f3201a4b680ab298dc3d122e214de658`.
The common semantic-report digest is
`47b2449f8cb1db6b076dccd7882b5ebc9657c690d72b1830a0b7ce4766864a8a`.
No older entry or run was restarted, overwritten or interrupted to obtain
that result. No feature job remains running.

## Complete 28-day findings

After the parent collector closed the complete native/reference comparison,
the frozen r02 entry assessed the full candidate calendar against the same
2010-prefix weather-only diagnostic history. **All 168 pointwise rows and all
1,512 complete-design rows across 18 specifications passed their propagated
strict bounds, with zero numerical-borderline holds.** These rows share inputs
and operators; they are not independent forecast replications. Every production
design also passed its independent scalar construction check, with a largest
local discrepancy of `1.4210854715202004e-14`.

| Feature | Largest physical/raw difference | Largest diagnostic z-score difference, identity precipitation | Largest diagnostic z-score difference, `log1p` precipitation |
|---|---:|---:|---:|
| Precipitation | 0.1161290323 mm | 0.009937725 | 0.040770144 |
| Soil | 0.00035484025 m³/m³ | 0.003713556 | 0.003713556 |
| Antecedent precipitation | 0.0600000000 mm | 0.006772239 | 0.016490389 |
| Precipitation × soil | 0.02812703175 mm·m³/m³ | 0.005876436 | 0.025442397 |

The maxima need not occur on the same date. These standardized quantities use
the explicitly unqualified 2010-prefix scales; they are descriptive, not
practical-equivalence thresholds or final model normalization. Coefficients,
transfer persistence, posterior distributions and forecast scores were not
estimated or compared. Practical equivalence remains **UNDECIDED** and final
scaled acceptance remains **PENDING ELIGIBLE HISTORY**.

No precipitation zero/nonzero transition occurred, but all 28 real reference
and candidate daily means were positive; the reference minimum was
0.6641935484 mm. Exact-zero and tiny-value behavior is covered by the synthetic
fixtures, not established empirically by this one issued forecast.

A separate replay refused R URL/socket/download entry points, verified three
negative network probes were blocked, and reproduced the complete report
**byte for byte**. This is an audited R-entry-point refusal policy, not an
operating-system network sandbox. The entry has no alternative acquisition
call and both executions made zero network requests and zero model fits.

| Artifact | SHA-256 |
|---|---|
| `features/stage2_spec.json` | `905346bc661dec36c2f2d0a2e8bff07687bc3a972390ce15f26481cdea2e4806` |
| `features/stage2_report.json` and replay | `3b36252b7ea9f1ba1ab068b94846a00be65b382ba8d4a5fa4a39070aaed23a50` |
| `features/stage2_replay_receipt.json` | `f64dde3fb243a96a33b7538af630d0e786d5bdc783f7e6e799de31e5e3809b1e` |

The stage-2 replay receipt's then-pending r01 comparison is a dated
observation; the later equivalence receipt above closes it. Closed receipts
remain unchanged.

The positive result supports a separate common-representation decision at this
finite numerical scope. It does not qualify every forecast origin, historical
source editions/publication, individual member paths, model predictive
equivalence or a common model-input release.
