# Verification-gauge qualification notes

This execution/qualification note is separate from the immutable prospective
`verification_gauge_preparation_plan_20261210.md`. Earlier unlaunched plan and
authority records remain preserved; the root process records their superseding
references and the exact admitted revision.

## Test prerequisites and scope

The focused worker tests are **offline integration tests against this admitted
workspace**, with synthetic transport responses and genuinely retained December
2022 native evidence reused. They are not a fresh-checkout-only test suite.

They require the immutable runtime ancestry already qualified in this study:

- The selected modern instantaneous series metadata and two-day modern overlap
  under `common_input_release_20261209_r01/source_qualification_20261210_r01/usgs_r01/`.
- The earlier gauge coverage audit/calendar and source-bound January 1993
  diagnostic under `overnight_input_preparation_20261210_r01/usgs_month_r01/`.
- The actual December 2022 receipt and lossless native archive under
  `physical_input_readiness_20261210_r01/gauge/202212/`.

These directories are under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`. The code checks recorded
hashes and the selected series. Missing runtime evidence should fail the actual
integration checks; it must not be replaced by invented production evidence.
The fake HTTPS connection supplies synthetic responses for new months, while
the real December archive is read locally. A socket guard refuses live network
use in tests. No fixture alters any original runtime capture or invokes a fit.

```sh
python3 -m pytest -q tests/python/test_prepare_verification_gauge.py
```

The 12 focused cases passed after the final pre-launch hardening. They cover
the exact 729-date/1,428-pair calendar, December reuse, full offline 24-request
path, opaque quality arrays, boundary conflicts, source backoff, pagination,
resource refusal, invalid training authority, deadline expiry including slow
TLS, an oversized qualifier and tight finalization space.

## Finalization hardening before live acquisition

The earlier worker revision was authorized but never launched. Before HTTP,
the root approved a new revision that caps serialized monthly receipts at
**32 KiB**, preserves a separate **32 KiB final receipt reserve**, and checks
actual serialized sizes before writing. Excessive scientific metadata produces
a compact HOLD while preserving its already retained native archive. It never
causes a larger report allowance or continuation to subsequent months.

A fixture with a 300,000-character opaque native qualifier verifies that the
native response survives while its derived receipt remains bounded. A separate
96 KiB-retention fixture verifies that a final HOLD is still written after the
previous monthly artifacts consume space; a fresh 64 KiB finalization demand
would have failed in that case. These are artificial resource/schema fixtures,
not assertions about observed gauge values or source quality.

## Interpretation limits

The wire reader counts status/header framing and native body framing online.
Durable ledger replay independently checks reservation and settlement
consistency; the compact ledger does not retain every wire-charge fragment,
so it is not a separate summation of those omitted fragments.

Verification-outcome preparation does not adopt a quality policy, permit
training use or establish original publication at forecast issuance. Later
verification records and the 93 earlier monthly diagnostic dates are overlapping
scopes: December 2022 contributes 31 dates to both. The dated handoff keeps the
counts separate and does not add them into a training-history coverage claim.

## Actual capture and independent replay

The bounded worker completed all **24 new GETs**, reusing the December 2022
native archive. Its final status is
`VERIFICATION_CAPTURED_WITH_NUMERICAL_GAPS`: all 729 dates and 1,428 registered
origin-target pairs are represented, with 721 numerically complete daily
outcomes and 1,414 numerically eligible pairs. Of the 721 numerical dates,
718 satisfy the still-unadopted conservative quality-candidate mask. The
capture charged 33,141,151 body bytes and 26,040 header bytes, with zero recorded
uncertainty. No automatic retries, pagination, interpolation or model fitting
occurred.

The independent offline auditor checked all 25 native gzip/raw-content
identities, the 24 durable request settlements, all 24 shared month boundaries,
all 729 daily rows and all 1,428 origin-target rows. It independently integrated
the 721 eligible days using literal Decimal trapezoids and checked that the
producer's status, counters and masks agree. The result is **PASS**, meaning
that the numerical preparation is faithfully reproduced, including its gaps.
It does not certify every calendar day or adopt a verification-truth policy.

```sh
python3 -B scripts/audit_verification_gauge_outputs.py \
  --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/control/verification_gauge.independent_replay.json
```

This exact exclusive-output command has already run. Its retained report has
8,929 bytes and SHA-256
`bb1ec9c4d68b76e3ec6cf0d140fdd90a105ca38c6952646f150a693bdc638c1a`.
For a later read-only reproduction, import the frozen auditor and call
`verify()`; do not overwrite the retained report.

### Missing numerical dates

Four absent native UTC-midnight observations each exclude the day on both
sides under the previously fixed exact-endpoint criterion. The dates are
missing observations in the captured current archive; this alone does not
establish the reason for a historical gauge outage.

| Absent midnight UTC | Last native point before it | First native point after it | Bracketing interval | Excluded UTC days |
| --- | --- | --- | --- | --- |
| 2021-06-05 00:00 | June 4 23:45 | June 5 00:15 | 30 minutes | June 4–5 |
| 2021-10-20 00:00 | October 19 23:30 | October 20 00:45 | 75 minutes | October 19–20 |
| 2022-07-24 00:00 | July 23 23:45 | July 24 00:15 | 30 minutes | July 23–24 |
| 2022-08-04 00:00 | August 3 23:45 | August 4 00:15 | 30 minutes | August 3–4 |

The October interval also exceeds the fixed one-hour maximum spacing. None
of these four monthly responses contains a null discharge value. The other
three 30-minute brackets remain excluded because the required exact midnight
sample is absent; an interpolation allowance has not been introduced.

The six origins with incomplete 28-day numerical outcomes are May 8, May 23
and October 5, 2021, and July 2, July 17 and August 1, 2022. Individual observed
targets remain available under their retained masks.

### Opaque quality flags and study roles

Three numerically complete dates fail the conservative quality-candidate
mask. December 13, 2021 contains 38 native array flags `['REVISED']`; November
21 and 22, 2022 contain respectively 10 and one `['ESTIMATED']` flags when each
closed daily interval is inspected. The November 22 midnight sample belongs
to both adjacent intervals. These strings are reported as opaque retained
labels, without adopting an interpretation or a quality exclusion policy.

| Registered role | Origins | Target pairs | Numerical pairs | Unadopted quality-candidate pairs | Origins with all 28 numerical targets |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calibration | 21 | 588 | 582 | 581 | 18 |
| Separation | 3 | 84 | 84 | 83 | 3 |
| Assessment | 23 | 644 | 636 | 632 | 20 |
| Illustration | 4 | 112 | 112 | 112 | 4 |
| Total | 51 | 1,428 | 1,414 | 1,408 | 45 |

These counts are read from the retained `origin_targets.csv`, whose exact
calendar and masks are independently replayed. The daily and pair counts
have different denominators because adjacent origins share target days.

## Next common-mask decision

Preserve the full registered origin calendar and its explicit missing-outcome
mask. Before calibration or assessment, choose and record one common
`(origin, forecast_day, target_date)` verification mask for every method in a
comparison. Keep the 8-day and 28-day comparisons explicit and apply the same
available-target rule to all competing methods on each horizon. Report
denominators by role and horizon. A method's availability must not silently
change another method's denominator.

The numerical mask and the more conservative quality-candidate mask remain
separate. Select a quality policy before examining comparative scores; retain
the alternative mask for a predeclared sensitivity analysis if appropriate.
Do not silently fill the eight missing days, drop six complete origins, or
reinterpret opaque labels to improve completeness. Any future endpoint
interpolation would require a separately justified prospective policy and
versioned recomputation. These decisions do not permit the later-vintage
outcomes to be reused as 1993-onward training inputs.
