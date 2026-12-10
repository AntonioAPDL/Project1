# UTC gauge coverage expansion

This preparation extends the [original bounded qualification](usgs_utc_daily_qualification_20261207.md)
and its [unadopted quality-policy assessment](usgs_quality_policy_impact_20261209.md).
It does not change the observation method, select a quality policy, reconstruct
historical publication vintages, fit a model or replace existing inputs.

The [implementation](../../scripts/expand_usgs_utc_coverage.py) has two distinct
operations: an offline inventory/calendar audit, and a separately authorized
two-request observation probe. The existing `qualify_usgs_utc_daily.py` and
`audit_usgs_qualifier_policy.py` remain unchanged.

## Scientific questions and fixed scope

The calendar contains **10,979 distinct days, 1 January 1993 through 22 January
2023**, derived from the registered 51 cutoffs and the largest requested forecast
offset, 28 days. It is a deduplicated requirement calendar; it is not a claim
that all days have been retrieved or qualified. The final interval ends at
23 January 2023 00:00 UTC. The January 2021 probe also includes observations
after its January 23 origin for coverage/verification investigation; such
observations are not permitted historical training inputs at that origin.

The fixed retrieval targets are the complete UTC months **January 1993** and
**January 2021**. These were chosen to investigate early-record coverage and the
first registered origin, without consulting model scores or choosing favorable
discharge episodes. There are 62 target days, six already represented in the
five original windows, so at most **56 additional distinct days**. This is a
larger finite probe, not a full-history download.

The source is USGS site `11160500`, parameter `00060`, from the canonical native
instantaneous-values endpoint. The [official station catalog](https://waterdata.usgs.gov/monitoring-location/USGS-11160500/)
lists continuous discharge beginning in October 1987. Catalog period-of-record
information does not prove a gap-free series. The [continuous-data availability
statement](https://waterdata.usgs.gov/iv-data-availability-statement/) explains
that historical availability varies by station and parameter. Some [legacy IV
documentation](https://waterservices.usgs.gov/docs/instantaneous-values/instantaneous-values-details/)
still describes a 2007 start; the retained, parsed January 1993 native response
provides the direct evidence for the early probe, rather than that generic
legacy date. These official pages were consulted on December 9 Pacific.

The contemporary native response is the retrieved edition. Current approved
flags and HTTP retrieval metadata do not establish which numerical values,
rating revisions or approval states were published before any 2021–2022 origin.
Historical publication status stays **UNKNOWN**. A false release-eligibility
flag means that eligibility has not been qualified; it does not assert that
every observation was historically unavailable. The daily interval labelled T
ends after the agreed T 23:59 UTC information deadline.

## Audit and observation rules

1. Bind the actual contract, all three prior attempt receipts and ledgers, all
   seven retained JSON responses, and all three executed parser/audit scripts.
   Replay the original three r02 target windows and the two approved padded r03
   windows. The r02 summer responses remain inventoried with their rejected
   status; the already documented r03 retrieval correction supplies their
   target-window replay. This inventory is limited to the known native probe
   directories; daily gauge arrays and a catalog listing are not sub-daily
   coverage evidence.
2. Retain source timestamps, offsets, value strings, units, qualifiers and their
   definitions. Reuse the unchanged elapsed-time trapezoidal quadrature with
   actual observed UTC boundaries and the existing one-hour qualification gap
   threshold. There is no endpoint interpolation or extrapolation.
3. Repeat the existing approved-only **candidate** policy as a sensitivity
   assessment. An unmapped `[91]` is retained and is not called an inaccurate
   measurement. Excluded native points remain present and invalid for that
   candidate; removing them and bridging the gap is forbidden.
4. Compare overlapping windows by native timestamp/value/unit/qualifier and by
   resulting daily masks and means. Equal overlaps count once. Disagreement is
   recorded and masks the affected day; a conflicting boundary can also mask
   its neighboring day. No preferred numerical edition is silently selected.
5. Write every required day once. Unretrieved days are explicit, with no filled
   discharge value. Keep coverage, candidate quality and historical publication
   as separate fields. Native-window capture success is not a daily-coverage
   pass and does not constitute an accepted source release.

## Finite acquisition and shared resource conditions

Two canonical HTTPS GET URLs are fixed by the plan. Each uses the previously
qualified one-hour padding on both sides; only the original UTC month enters
quadrature. This extends query scope deliberately; it is not a differently
spelled retry of an exhausted query. All previous exact URLs are checked first.

The new allowance is **two attempts**, one worker, **2 MiB total native wire-body
bytes** (at most 1 MiB per response), **32 KiB status/header bytes** (16 KiB per
response), **4 MiB incremental retained output**, and **180 seconds**. Native
wire-body accounting includes chunk framing and trailers, because the retained
official USGS interface uses chunked responses. Reads are bounded before HTTP
parsing/decoding. The HTTP response uses an unbuffered socket stream so status
or header reads cannot silently prefetch body bytes. Every non-clean response
also charges its unused 1 MiB body reservation conservatively; unestablished
headers charge their remaining 16 KiB reservation. Existing partial-read
charges are deducted before that settlement so allowances are not charged
twice. Observed and uncertain charges are persisted before the settlement
event. Compression, redirects, ambiguous framing and service/rate-limit
responses are refused. No retry or automatic restart is performed.

The execution needs a root-reviewed authorization binding its exact plan,
source identities, output path, shared campaign root, limits and expiry. The
campaign uses an exclusive lock and a permanent single-use marker. A different
output alias cannot silently create another allowance. The root launcher must
bind and call the frozen existing resource auditor before each request and
before finalization. Its preflight reserves the full new 4 MiB alongside the
existing terminal allowance, respects the same shared 4 GiB candidate/64 MiB
ancillary limits and 74.3125 GiB free-space guard, and does not change either
running weather job or its budget.

## Reproduction, checks and interpretation

Create a plan and perform the offline inventory to new runtime paths:

```sh
python3 -B scripts/expand_usgs_utc_coverage.py plan --output NEW_RUNTIME_PLAN.json
python3 -B scripts/expand_usgs_utc_coverage.py audit \
  --plan NEW_RUNTIME_PLAN.json --output NEW_RUNTIME_AUDIT_DIRECTORY
```

The root launcher freezes all three adjacent script dependencies and supplies
the real contract path explicitly when constructing a plan from that snapshot.
Only its separately bound authorization may call `execute`; the ordinary CLI
does not make HTTP requests. After the pilot, repeat the offline audit to a
new directory with `--additional-receipt PATH_TO_NEW_RECEIPT`. Raw responses,
the request ledger, finite charges, source definitions and overlapping edition
checks remain available. The execution record links the actual artifacts.

The connected suite passes **84 cases**: 34 new coverage/transport tests and
50 existing quadrature/quality cases. It covers actual retained response
replay; deduplication and conflicting shared boundaries; unretrieved calendar
days; unknown quality definitions; bounded native chunked HTTP parsing;
redirect/service/compression/framing refusal; fragmented unbuffered socket
reads; uncertain reads; expiry/budget
guards; exclusive outputs; single-use authorization; and a fake authorized
capture followed by the full calendar audit. No test fits a model or downloads
observations.

```sh
python3 -B -m pytest -q -p no:cacheprovider \
  tests/python/test_expand_usgs_utc_coverage.py \
  tests/python/test_usgs_qualifier_policy.py \
  tests/python/test_usgs_utc_daily_qualification.py
```

If the two months reproduce earlier masks and values, the result strengthens
finite coverage evidence. If they reveal absent boundaries, quality exclusions
or changed overlaps, record those results rather than relaxing the method to
make them pass. Full-history collection still requires an explicit missing-data
and quality policy, realistic publication evidence or an explicitly agreed
alternative study assumption, and another bounded acquisition plan.
