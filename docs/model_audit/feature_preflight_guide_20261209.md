# Weather feature preparation checks

The mean/control preparation route now accepts an explicit, optional
`feature_preflight` profile. It applies the existing dependency envelope at the
public preparation boundary and binds the resulting features to their actual
input values, information view and masks. It neither changes feature arithmetic
nor creates a cache, source qualification, fitting permission or model fit.

## Compatibility and scope

- `shared_inputs_prepare_v2()` retains its signature and output. Existing
  `shared_inputs_prepare_mean_v3()` calls without a profile retain their output.
- The new profile supports the three existing recipes, precipitation identity
  or `log1p`, soil identity, scaling `none`, `sd` or `zscore`, and an integer
  antecedent length from 1 through 28. These are preparation bounds, not selected
  scientific settings or evidence of an optimal antecedent length.
- Antecedent recipes require the exact A precipitation days preceding the
  effective history start, excluding its first day. Zero initialization is not
  permitted by this profile. No soil carry-in is required. The contemporaneous
  `ppt_soil` recipe has no carry-in or initial-lag dependency.
- Non-diagnostic preparation retains the 1993-01-01 declared start. An explicit
  2010-or-later diagnostic view uses carry-in relative to its effective start;
  its source identities and mask lengths must describe that selected view.
- Missing or false source eligibility remains explicit. The feature checks do
  not convert numerical finiteness into historical availability. All existing
  source-edition, publication, model-readiness and fitting flags remain false.

A release that intends to assert these checks must explicitly supply the
profile and retain its receipt. Omitting the argument is a compatibility route,
not evidence that the dependency checks have been applied. No accepted source
release is created in this stage.

## Explicit profile

The argument is a list with the following fields. SHA-256 values are lowercase
64-character strings. They identify upstream evidence but do not substitute for
its separate source qualification.

| Field | Meaning |
|---|---|
| `profile_id` | Exactly `existing_weather_feature_preflight_v1` |
| `envelope` | `list(path = ..., sha256 = ...)` for the reviewed JSON envelope |
| `physical_source_identities` | Named SHA-256 values for `history_precipitation`, `history_soil`, `forecast_weather`, `response_history` |
| `origin_information_view` | Explicit `origin`, `information_cutoff_utc`, and `identity_sha256` of its upstream information view |
| `source_eligibility_masks` | Logical vectors named `history_precipitation`, `history_soil`, `forecast_precipitation`, `forecast_soil`, in the actual selected calendar order; no missing bits |
| `carry_in_source_identity_sha256` | Required for antecedent recipes; absent for `ppt_soil` |
| `carry_in_eligible` | A explicit logical eligibility bits for those preceding precipitation dates; absent for `ppt_soil` |
| `expected_dependency_identity_sha256` | Optional previously recorded derived identity; a mismatch rejects reuse |

The envelope path is read explicitly, its hash verified, and its supported
operators checked. Rehashing a widened JSON document does not authorize new
feature families or windows. New feature definitions require a reviewed
revision. The profile does not infer its path from a global setting.

```r
view <- shared_inputs_prepare_mean_v3(
  history, weather_summary, origin,
  recipe = "ppt_soil_antecedent", antecedent_days = A,
  initial_lag = "carry_in", carry_in = preceding_precipitation,
  precip_transform = chosen_transform, scaling = chosen_scaling,
  feature_preflight = profile
)
identity <- view$feature_preflight$dependency_identity_sha256
# For deliberate reuse of the same derivation:
profile$expected_dependency_identity_sha256 <- identity
```

`chosen_transform`, `chosen_scaling` and `A` above are caller-supplied settings;
this example selects none for the study. Future preparation or release entry
points must pass their reviewed profile explicitly.

## Identity and downstream enforcement

The dependency identity binds the envelope, physical source identities, actual
historical/future weather arrays, weather representation, information view,
selected dates, response values and observation masks, source eligibility
masks, history endpoints, carry-in values/dates/source/masks, the complete
feature specification, scaling fit period and computed scaling constants, and
the existing numerical feature identity. It uses R digest serialization version
2 and is not asserted to be a cross-language canonical encoding.

The receipt is replayed when hydrological product arrays are attached and when
an input mapping is made. Its required status and identity are bound to the
shared view and all nine routes. Removing its receipt while leaving the required
status, changing masks or values, or substituting stale derivation metadata
fails. Each model mapping retains `feature_dependency_identity_sha256` in its
binding. The mapper loads the validator privately from its explicit `repo_root`;
serialized views need no global helper functions.

This supplements the existing feature-array identity rather than changing it.
It lets a later storage layer reject mismatched derived inputs without adding a
new storage or cache framework.

## Verification and actual diagnostic

The new public-boundary tests cover unsupported windows (including a very large
window, rejected before feature construction), missing/shifted A-day carry-in,
zero initialization, unsupported recipes/transforms/scaling, modified envelopes,
incorrect information views and mask lengths, stale identity reuse after source,
view, mask, historical value or carry-in changes, cross-origin reuse, all nine
model mappings and mutation of serialized receipts. These are preparation and
mapping tests, with labelled fixture settings; no inference is run.

Connected checks passed: 77 blocks and 413 expectations across
`test_shared_inputs_v2.R`, `test_shared_mean_weather.R`, and
`test_feature_preflight.R`, with no failures, errors or warnings. The previously
completed 585 feature-operator expectations were not repeated.

A separate no-fit diagnostic exercised the actual retained January 23, 2021
candidate on the permitted 2010-01-01 onward subset: 4,041 historical rows and
28 future rows. It used `ppt_soil` and no scaling solely to exercise the public
boundary; these are not scientific selections. All four source eligibility
vectors were false. The diagnostic explicitly retains the existing gauge
local-day limitation and unqualified historical weather evidence. It does not
qualify UTC observations, physical source equivalence, carry-in or a common
input release. Source files were hash-checked before and after preparation.

Runtime evidence (under `common_input_release_20261209_r01/independent_input_20261209_r01`):

- `feature_preflight_tests.r01.json`: connected check counts.
- `feature_preflight_candidate_diagnostic.r01.R`: reproducible bounded exercise.
- `feature_preflight_candidate_diagnostic.r01.json`: exact input/code identities,
  derivation identities, limitations, false acceptance/fitting flags and zero
  network requests/model fits.
