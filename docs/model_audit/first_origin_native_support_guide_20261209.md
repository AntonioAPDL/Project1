# First-origin retained discharge support

The [offline audit](../../scripts/audit_first_origin_native_support.py) examines
retained evidence for the January 23, 2021 calibration candidate. It distinguishes
physical quantity, UTC support, ensemble completeness, version, gauge quality,
historical masks and publication. It neither accepts a source nor changes the
article, inputs, reference forecasts, live collector or fitted models.

## What is reused and what is checked

For NWM, the prior independent audit already parsed all **1,832,084** entries of
the restricted scalar archive, checked its terminal structure and verified
complete calendar sample grids. The new audit streams the archive's SHA-256,
binds that prior proof and its actual parser/validator, then checks the selected
56 member-day bins and arithmetic comparisons against the current matrix. It
does not execute pickle instructions or repeat the entire archive parse.

The corrected **source_utc / physical arithmetic** January path has eight
complete days for all seven members, including January 31. Its last day uses
f180–f201 from the actual 12 UTC issue, with samples at 00, 03, …, 21 UTC.
The separate legacy date-only reference has only five last-day samples for
members 2–7, f192–f204 under its effective zero-hour convention; member 1 has
eight. That legacy partial day is not an unresolved data gap in the corrected
UTC path. A complete discrete sample grid still does not certify the exact
continuous-time integral between samples.

For GloFAS, the retained January proof binds the actual 2,412,810-byte GRIB,
1,530 native messages, saved request and 1,428 compared member-days. The audit
rehashes those sources and checks the 51-member / 28-target matrix, native
24-hour operator and interval-start convention. Required target interval ends
are f48–f696; native validity marks the end, rather than the target-day start.
The sampled January historical shard is checked separately. An operational
request or generating-process number is not a numerical-version certificate.

For USGS, the existing parser and unchanged quadrature reproduce the retained
1993, 2010 and January 20–22 probes. These nine UTC days do not establish full
1993-to-origin coverage. The approved-only quality candidate remains unadopted;
its effect is reported separately from boundary coverage. Today's approval and
the unmapped `[91]` placeholder do not establish an original publication vintage.
The report distinguishes January 22 as the last numerically completed probe
day from the unknown latest as-of-published response. Day T's UTC interval ends
after T 23:59 and is structurally unavailable at the deadline.

The existing 10,250-day history is inspected for calendar, missing/invalid
physical values, source identities and preserved NWM exception labels. Numerical
completeness does not turn its local-day gauge values into UTC observations or
establish any source's historical edition/publication. The nine-source candidate
view remains held, with criterion-specific evidence for the three discharge
sources and unchanged weather holds.

## Invocation and evidence

The default command describes the finite scope and writes nothing:

```sh
python3 -B scripts/audit_first_origin_native_support.py plan
```

After explicit implementation authorization, a new exclusive output can be
prepared under the existing qualification stage:

```sh
python3 -B scripts/audit_first_origin_native_support.py audit \
  --repository-root /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/common_input_qualification_20261209 \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime \
  --output-dir /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/qualification_implementation_r01/first_origin_native_support.r01
```

These are reproducible commands, not a claim that the audit has run. Root's
execution record binds the actual command and result. `audit.json` records
source identities, numerical checks, exact partial support, historical gaps,
quality effects and unresolved source criteria. Every input is rehashed after
inspection. Existing outputs are never overwritten. No download, provider
message, source promotion or fitting operation is exposed.

Targeted verification:

```sh
python3 -B -m pytest -q tests/python/test_audit_first_origin_native_support.py
```

The tests cover corrected and legacy eighth-day support, shifted UTC clocks,
partial intervals, missing members, physical units, unknown/conflicting versions,
cutoff endpoints, corrupt evidence, default read-only behavior and exclusive
output. The existing source-origin and input-release validators remain the
authority for later acceptance; this audit supplies evidence only.
