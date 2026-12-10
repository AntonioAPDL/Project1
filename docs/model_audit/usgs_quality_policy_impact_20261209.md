# Retained USGS probe: approved-only quality-policy impact

This finite offline assessment compares the existing UTC quadrature with an
explicit **candidate**, not adopted, quality policy: accept only a single `A`
qualifier whose retained source definition is “Approved for publication --
Processing and review completed.” Retain every excluded sample's timestamp and
native value, but mark the sample invalid before applying the unchanged
`qualify_usgs_utc_daily.daily_means` algorithm. Removing excluded rows and
interpolating across them is forbidden. The existing one-hour maximum-gap
qualification setting remains unchanged.

The assessment uses the first three r02 windows and the padded June/October r03
windows. It checks the raw response JSON against every retained CSV column,
reproduces the existing daily CSV values, and verifies that the current daily
quadrature function has the same canonical syntax tree as both retained
qualified algorithms. No raw input, existing gauge input, article or result is
modified; no request or model fit is made.

| Three-day window | Target samples | Existing quadrature accepts | Candidate policy accepts | Remaining issue |
|---|---:|---:|---:|---|
| 1993-01-01–03 | 289 | 3 | 0 | Every sample has `A,[91]`. |
| 2010-01-01–03 | 289 | 3 | 3 | None in this finite window. |
| 2021-01-20–22 | 289 | 3 | 3 | None in this finite window. |
| 2021-06-04–06 | 288 | 1 | 1 | Actual UTC boundaries are missing for June 4 and 5. |
| 2021-10-17–19 | 287 | 2 | 2 | An actual UTC boundary is missing for October 19. |
| **Total** | **1,442** | **12/15 days** | **9/15 days** | **Three additional days masked by quality policy.** |

The retained padded responses contain another 16 samples outside the target
windows, for 1,458 raw samples overall. The candidate excludes 289 unique target
samples. Boundary samples are shared by adjacent days, so counts of excluded
sample appearances within daily quadrature intervals need not equal counts of
unique excluded samples. All nine retained daily means are exactly unchanged.

The source does provide a `[91]` definition, but it is the placeholder “Returned
when there is no matching qualifier.” Its substantive quality meaning remains
unresolved. Excluding it under this candidate policy does not establish that its
measurements are inaccurate. The result shows the finite cost of a defensible,
explicit exclusion rule; it does not establish the policy's effect throughout
the 1993 history or select that policy for production.

The candidate policy remains unadopted. Full-history coverage, missing actual
boundaries and historical publication vintages remain separate qualification
questions. Current approval flags do not reconstruct which numerical edition or
approval status was available at a historical forecast origin.

The immutable report is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_input_recovery_20261209_r01/source_review/usgs_quality_impact.r01.json`
(37,971 bytes; SHA-256
`4eb1393b806728934fd128a6e9ff7eed05f0a69661848e17535f329f4b13eb12`).
It includes raw-source, CSV, receipt and qualified-algorithm identities; daily
masks and values; source definitions; and the gauge-specific HOLD matrix.

Reproduce to a **new** output pathname; existing reports cannot be replaced:

```sh
python3 scripts/audit_usgs_qualifier_policy.py \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/weather_input_recovery_20261209_r01/source_review/usgs_quality_impact.replay.json
python3 -m pytest -q tests/python/test_usgs_qualifier_policy.py \
  tests/python/test_usgs_utc_daily_qualification.py
```

The selected test run passed 50 cases, including analytic means and unit
conversion, actual boundary requirements, retained invalid samples, adjacent-day
boundary masking, unknown qualifiers, raw-CSV parity, evidence corruption and
exclusive output creation. It includes the unchanged original quadrature suite.
