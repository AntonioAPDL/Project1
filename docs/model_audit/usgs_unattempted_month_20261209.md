# USGS unattempted January 2021 month: finite continuation

This implements the fourth task in the [source-correspondence plan](source_correspondence_plan_20261209.md).
It extends coverage evidence without changing observation algorithms, quality
policy, historical publication assumptions, article inputs or model fits.

## Authority and original allowance

The previous two-month probe attempted only January 1993 and stopped at HTTP
503. Its ledger charged one GET, 1 MiB uncertain body and 416 observed header
bytes. January 2021 was unattempted. The new wrapper
[`continue_usgs_utc_month_probe.py`](../../scripts/continue_usgs_utc_month_probe.py)
verifies the preceding handoff, original plan/authorization/receipt/ledger,
unchanged qualified dependencies and every durable charge before proceeding.

It permits exactly the original second canonical URL. The cumulative ceilings
remain two GETs, 2 MiB wire body and 32 KiB status/header bytes. The previous
failed URL is not retried. The wrapper locks the original campaign namespace
and creates its permanent `usgs_month_continuation_used.json` marker there.
Neither a fresh output directory nor another authorization creates another
attempt. Old evidence files are unchanged.

The four frozen sources are the new wrapper and the unchanged coverage,
quadrature and quality-policy modules. The root-reviewed authorization binds
their exact identities and the exact plan. Shared capacity is checked before
HTTP. Execution is supervised by `timeout --signal=TERM --kill-after=15s 180s`;
the qualified transport also checks a cooperative deadline before every read.
No redirects, compression, retries, policy adoption or fitting are permitted.

## Actual result

| Quantity | Outcome |
|---|---:|
| New requests | One GET, HTTP 200 |
| New native wire body | 238,426 bytes, including 320 bytes of chunk framing |
| Saved native JSON | 238,106 bytes |
| Cumulative attempts | 2/2, fully consumed |
| Cumulative charged body | 1,287,002 bytes, including the original 1,048,576 uncertain bytes |
| Cumulative observed headers | 817 bytes |
| Additional distinct observed UTC days | 28 |
| Total observed / numerically complete / approved-only candidate days | 43 / 40 / 37 |
| Overlapping days / conflicting days | 3 / 0 |
| Full required calendar | 10,979 days; historical publication UNKNOWN and release eligibility false throughout |

The new January month has 31 numerically complete days and agrees with the
three previously retained January days. It includes dates after January 23,
2021 for coverage/verification investigation; these are **not** historically
eligible training observations for that origin. The 43-day counts combine all
retained diagnostic windows, not a continuous accepted history. The candidate
approved-only quality policy remains unadopted, and full 1993-based coverage
remains incomplete.

The overall two-month campaign remains HOLD because the first month is still
held. Its unused byte allowance does not permit another GET after both attempts
are consumed. Any subsequent acquisition must have a separately justified
finite policy and preserve this ancestry; changing a URL to evade the failure
history is not an acceptable continuation.

## Verification and reproduction

Sixteen new continuation tests and 34 unchanged coverage tests passed. The
checks exercise cumulative uncertainty, open/duplicate exposure, changed
source authority, widened caps, expiry, resource refusal, single-use aliases,
HTTP failure and successful month capture through the actual bounded HTTP
parser. An analytic constant-discharge month independently checks the saved
quadrature without treating capture as source acceptance.

A separate actual-data review reconstructed both request ledgers, reproduced
all 10,979 calendar rows byte-for-byte, compared the three overlaps, and
independently integrated accepted native daily readings. No HTTP was performed
by that review. The local mean conversion remains the declared repository
constant 0.0283168466; no numerical definition was changed.

```sh
python3 -B -m pytest -q tests/python/test_continue_usgs_utc_month_probe.py \
  tests/python/test_expand_usgs_utc_coverage.py
```

Runtime root: `common_input_release_20261209_r01/source_correspondence_20261209_r01/`.
The exact launcher, frozen source bindings, authorization and receipts are
`gauge_worker.r01.py`, `gauge_source_bindings.r01.json`,
`gauge_authorization.r01.json`, `gauge_probe.r01/receipt.json`,
`gauge_execution.r01.json` and `gauge_independent_review.r01.json`.
The new source register references `gauge_coverage.r01/audit.json`.

Current [USGS transition guidance](https://waterservices.usgs.gov/) announces
legacy WaterServices retirement on February 22, 2027. This is service context,
not an explanation established for the earlier 503. A future modern-API route
would need its own bounded native capture, qualifier/unit normalization and
old/new overlap assessment. No endpoint was silently substituted here.
