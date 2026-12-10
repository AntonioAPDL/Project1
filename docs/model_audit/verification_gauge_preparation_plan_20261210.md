# Common gauge verification outcomes: bounded preparation plan

Prepared 10 December 2026. This document is the prospective immutable plan for
one additional preparation packet. Keep any later execution results in a
separate record; do not rewrite this plan after its resource authority is bound.

## Scientific role

Prepare one shared table of **candidate verification outcomes**, using the
current retained numerical edition of the USGS instantaneous discharge series.
The table covers forecast target dates, rather than the 1993-based training
history. An outcome used to verify a forecast need not have been published
when that forecast was issued. This distinction does not permit later observed
values to enter training or predictors. Every output explicitly prohibits
training use. Source adoption, quality-policy adoption, scoring, calibration,
model fitting and article changes are outside this packet.

Reuse the registered 51 origins and roles through
`weather_input_release_handoff.roles()` and the existing readiness-checker
calendar. Their T+1,...,T+28 targets produce **1,428 origin-target pairs** and
**729 distinct consecutive UTC dates**, from **24 January 2021 through
22 January 2023**. A daily value shared by several origins is stored once;
origin-target rows reference that day. Shared outcomes do not make overlapping
forecast episodes statistically independent.

## Exact acquisition and reuse

The target union has **25 calendar chunks**. Reuse the already retained complete
December 2022 native archive, including its following midnight. Acquire only
the other **24** initial pages, using the same uniquely identified USGS
instantaneous discharge series. The first new chunk is January 24–31, 2021;
the final new chunk is January 1–22, 2023. Each request includes the following
midnight needed to integrate its last target day.

| Limit | Exact prospective bound |
|---|---:|
| New requests | 24 |
| Body wire bytes per request | 4 MiB |
| Aggregate body wire bytes | 96 MiB = 100,663,296 bytes |
| Headers per request / aggregate | 16 KiB / 384 KiB |
| Retained packet | 3.5 MiB = 3,670,016 bytes |
| Concurrency | One request |
| Total execution | At most 45 minutes, also bounded by authority expiry |
| Automatic retries / pagination / fallback endpoints | 0 / 0 / 0 |
| New training-history acquisitions / model fits | 0 / 0 |

A new, explicitly reviewed source authority is required. This adds a named
finite allowance; it does not reset any older gauge request allowance. A new
`resource.authorization.r02.json` binds this plan while preserving the original
resource authority, its original plan and all frozen sources. The old 64 MiB
allocation and supplemental 32 MiB allocation remain unchanged. All gauge
outputs still share the existing **4 MiB gauge retention allocation**.

The initial measured gauge usage was **217,031 bytes**, leaving **3,977,273
bytes**. Reserving the additional 3.5 MiB leaves **307,257 bytes** within that
allocation, before the small additional execution marker. Guard checks must
remeasure actual usage; these initial figures are not a standing admission.

Using the largest measured bytes per native point from the three contrasting
monthly pilots, 698 newly acquired target days at a dense 15-minute cadence
imply about **33.2 MB decoded native JSON and 2.1 MB lossless gzip**, plus
headers, framing, ledgers, receipts and derived tables. These are scenarios,
not guarantees. A denser cadence, incomplete page, excessive retained size or
new schema causes a recorded hold without widening the packet automatically.

## Numerical operator and quality evidence

Reuse the qualified UTC trapezoidal integration and its independent Decimal
check. Convert original cubic feet per second to cubic metres per second.
Require actual midnight endpoints, finite nonnegative readings and intervals
no longer than one hour. Missing or ineligible days remain masked. Do not
interpolate midnight endpoints, remove calendar states, or replace observations.

Retain the complete native response losslessly as deterministic gzip before
JSON or scientific interpretation, recording compressed and raw-content
SHA256 identities. Reuse the separately qualified opaque array-qualifier
adapter: known arrays of strings become reversible JSON text only in a
private parser copy. The full native archive retains the original types.
No flag meaning is inferred. Unknown native types remain held.

Report numerical eligibility separately from the unadopted `Approved` and
no-additional-flag candidate. Retain all quality flags in native archives and
their counts in compact monthly receipts. A numerically usable day with a
flag is not silently promoted to an adopted verification outcome.

Adjacent chunks duplicate one actual midnight observation. Compare native
value, unit, series/statistic identity, approval, qualifier and modification
metadata. Hold conflicting boundary editions with both captures preserved;
never silently average or overwrite them. A missing boundary remains explicit
and prevents the affected daily integral from being labelled complete.

## Outputs and failure handling

Write only beneath
`physical_input_readiness_20261210_r01/gauge/verification_r01/`:

- One immutable compressed native response and compact receipt per new month.
- `daily_outcomes.csv`: 729 unique dates, numerical and unadopted quality masks,
  physical discharge, native-content identity and verification-only role.
- `origin_targets.csv`: all 1,428 registered pairs and their outcome masks.
- `receipt.json`: costs, monthly references, reused December reference,
  completeness counts, all 24 boundary checks and scope restrictions.

An HTTP failure, redirect, rate limit, pagination requirement, incompatible
schema, accounting ambiguity or retention refusal stops the packet. There is
no automatic retry or request for later months after a monthly hold. Original
December inputs, earlier receipts and exhausted request allowances remain
unchanged. Numerical gaps, if present in otherwise interpretable native
responses, remain explicit in the final status and masks.

The packet uses the existing shared request lock and the resource guard with
the explicit r02 authority. The root should launch it after the current GEFS
and single geography request have released that lock. It may run unattended
under the finite expiry and limits, with final review of its durable receipt.

## Qualification and launch

New implementation: `scripts/prepare_verification_gauge.py`.
Focused offline tests: `tests/python/test_prepare_verification_gauge.py`.

```sh
python3 -m pytest -q tests/python/test_prepare_verification_gauge.py
```

Tests cover the exact calendar and reuse, opaque flags, the complete offline
24-request path with real December native evidence reused, boundary agreement
and conflicts, source failures, pagination, resource refusal, expired requests
and prohibition of training authority. No test makes a live request.

After source review and an exact approved authority:

```sh
python3 -B scripts/prepare_verification_gauge.py --authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/verification.authorization.json
```

A successful numerical receipt supports a later verification-outcome policy
decision. It does not release training inputs, qualify historical publication,
select calibration settings or authorize model fitting.
