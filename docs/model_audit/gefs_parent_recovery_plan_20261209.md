# GEFS parent/index recovery and input preparation: 9 December 2026

This implements the owner's instruction to carry out the next preparation
plan, with authority to resolve bounded implementation decisions. Baseline is
`b8812fa5ebeaaa295bcb30d1ab9712ebc98ce3ef` (PR #26). It preserves the article,
reference fits, the common 1993 start, 51 registered origins and roles,
T 23:59 UTC deadline, previous-day 00 UTC GEFS cycle, 31 members and the
physical-scale weather averaging rule. It does not authorize replacement
full-history model fits, select calibration parameters or adopt an unresolved
historical source.

The prior model-consumer stage is complete within its declared synthetic
scope: 70 qualifying executions, all nine forecast/export routes, exact
readback and independently checked missingness. Repeating those fits is not
part of this stage. Only affected data-transport/provenance code needs new
regression checks.

## Current diagnosis and order

The previous controller stopped on December 9 at 03:30 Pacific, with
57,321 of 173,600 index tasks passing. Sixteen complete index plans and the
partial next-origin cache are reusable. This is index progress, not additional
complete numerical forecast paths. No native message in this remaining-origin
campaign has been fetched.

The exact case is study origin 2021-10-05, issue 2021-10-04 00 UTC, member 15,
lead 588 hours. The retained index puts soil and precipitation beyond the
inventoried parent size. Both selected spans satisfy the 2 MiB field limit.
Two newly qualified HEADs confirm the original sizes, ETags and modification
times. Thus the stop is a genuine metadata/index inconsistency rather than an
expired size record; no claim of actual truncation follows without inspecting
the native parent.

| Stage | Work | Required result |
|---|---|---|
| Preserve | Bind the failed controller, original sources, ledger prefix, 16 completed plans, previous source evidence, user files and article | Original evidence remains byte-identical; later campaign ledger additions preserve its exact prefix |
| Exact metadata diagnostic | Two HEADs only, one parent and one index, no body reads | Dated comparison with the preserved inventory, zero unaccounted bodies, original campaign untouched |
| One native-parent diagnostic | If the metadata pair remains inconsistent, inspect the one exact archived parent under the explicit exception below | Actual GRIB structure and required fields establish corrected ranges, or an explicit unresolved/absent-field outcome |
| Recovery qualification | Scope any correction to the verified evidence; reuse the original collector, decoders, aggregation and qualified transport | Unaffected paths unchanged; bad parent/field/support still refused; offline replay and exact lifetime accounting pass |
| Versioned resumption | New controller/binding, inherited cache/ledger/resources, no duplicate collector | Bounded live qualification precedes the durable collector; status distinguishes index, native and replay completion |
| Parallel source/storage preparation | Reuse the source matrix and existing storage assessor | Explicit current evidence, feasible forecast work, historical acquisition/release HOLD where prerequisites remain absent |
| Final handoff | Combine actual results, retained failures, resource measurements and remaining dependencies | No index plan, diagnostic or synthetic result is promoted to a complete historical input release |

## Explicit one-parent exception

The earlier plan forbids an automatic whole-parent fallback. The owner has
now delegated important preparation decisions, and this single known object
is about 10 MB. A separate one-time diagnostic is justified because it can
distinguish wrong auxiliary offsets from missing or misidentified native
fields without changing any forecast value. It is not a generic fallback
inside the collector.

Bind the exact URL, expected 10,076,160-byte size, original ETag/modification
time, successful HEAD receipt, old index and source freeze before the GET.
Permit one request, no retry/redirect, an absolute 16 MiB body allowance,
32 MiB diagnostic retention and the existing 30 GiB free reserve. Stream and
durably charge reads; interrupted/uncertain work consumes its remaining bound.
Retain the complete small parent for independent replay. The unchanged
2 MiB limit still applies to each selected native field.

The external diagnostic ledger must not silently grant the resumed campaign
fresh source-body, request or retention allowances. Bind its closed identities
and actual/uncertain charges in the next controller, and enforce the combined
40,000,000,000-byte body allowance, 40 GiB retention limit and lifetime request
ceiling. HEAD and full-parent diagnostic methods/ranges remain explicit;
never relabel them as normal selected-field requests. Preserve the original
ledger rather than rewriting its past records.

Before any native request, independently review the exact manifest and tests.
After the request, walk all literal GRIB messages with complete-file bounds;
refuse unexplained gaps/trailers, truncation or unsupported multi-field
interpretations. Existing decoders must verify the selected native issue,
member, lead, provider, ensemble, grid, bitmap, surface/layer, units and point.
Do not derive a field merely from a plausible textual label. If both fields
exist, their literal slices and offsets must reproduce independently. Keep
the incorrect public index as original evidence, distinguish the derived
range source, and never manufacture an HTTP range receipt for a local slice.

If required fields are missing or inconsistent, the object remains unresolved.
No other member, issue, lead, cell or date is substituted. A separately
declared incomplete inventory may permit progress on independent objects, but
it cannot pass complete release or native-preparation gates. Any broader
archive alternative needs its own exact source/identity qualification.

## Tests and measured resumption

Test normal unchanged delegation, the exact repaired object, altered proof,
wrong member/issue/lead, changed index/parent, overlaps, end-of-file and field
limits, incomplete GRIB, missing parameters, expired accounting, lost original
ledger, duplicate/exhausted diagnostic requests and crash settlement. Compare
native slices, decoded values, aggregation and cache replay independently.
The error should identify a parent bound separately from a field-size bound.
Do not relax either condition to make a test pass.

Use one collector worker and the existing qualified transient-transport retry
policy. Structural errors are not communication retries. Cache replay must
not issue another request merely because a controller is restarted. Freeze
the new correction and controller code before live qualification; retain the
old failed receipts unchanged. Record the source/body/request/retention
totals before and after each bounded phase. Only then launch the durable
controller. New structural anomalies stop or remain explicitly unqualified;
there is no unbounded automatic repair or process restart.

Monitor the first live qualification windows and controller heartbeats,
progress, closures, settled reservations, uncertainty and free reserve.
Report phase-specific counts and measured throughput. The prior failed
invocation's ETA is invalid for a newly blocked or changed execution; no
whole-campaign completion promise follows from index throughput alone.

## Source, storage and shared-view gates

The [source decision handoff](weather_input_decision_handoff_20261209.md)
preserves six unresolved historical CFS cohort-variable edition/publication
cells, exact early soil ancestry and the separate original-NLDAS requirement.
The acknowledged provider requests remain open without a substantive answer
at the recorded mail observation. No duplicate request or unsanctioned
outgoing message is sent. Native LAND/HGT can strengthen interpretation but
is not automatically an additional absolute prerequisite.

Do not launch the old finite comparison unchanged: its same-month CFS
collection conflicts and the pre-contract September 25 GEFS case remain
explicit. A current-edition structural diagnostic and eligible historical
alignment sample have different roles. Any source change or changed
retrospective assumption needs a recorded scientific decision, not an
automatic conversion of UNKNOWN to PASS.

The [storage preflight](weather_storage_preflight_20261209.md) reuses the
existing joint allocation calculation. Measure logical and allocated bytes,
metadata/file overhead, index-implied selected-native cost, scratch and
shared tables separately. The 16-origin exact cost is not a measured cost
for all 51 origins. Serial work cannot reduce the final sum of retained
assets. Forecast work can proceed within its existing allocation while
historical acquisition remains conditional on feasible measured caps or
additional durable capacity.

Prepare shared-history and origin-view specifications using the existing
builders; do not download an unqualified complete history to fill a template.
Accepted source/version segments are stored once. Views require complete
daily calendars, source-specific response masks, a complete eligible
covariate path, UTC gauge quality/publication evidence, NWM/GloFAS matching
and approved exceptions. Physical weather means, transformed hydrological
means, lag/carry-in recipes and numerical controls remain separate identities.
Verification is not opened by fitting resolution. Full 51-origin calendar,
hash and missingness checks need no hydrological fit.

The deliverable of this stage is qualified GEFS recovery where the exact
evidence permits it, a measured source/storage decision record and prepared
next gates. A complete authoritative collection is released only when its
actual source, numerical, availability and replay conditions pass. Later
real-data diagnostic fits use 2010 through the selected cutoff; calibration
and full-history replacement fitting remain subsequent named work.

## Evidence-driven change after the native diagnostic

At 10:43 a.m. Pacific the single parent GET completed cleanly, matching its
preserved metadata. The strict native audit found 53 complete messages and a
54th message beginning at byte 9,959,532 that declares 265,025 bytes, with only
116,628 remaining. The archived object is structurally truncated. Neither
required target field occurs among its complete messages; no corrected ranges
can be derived. The receipt and audit remain immutable and the object is
quarantined. Combined expenditure is 57,328 attempts and 309,549,904 observed
and charged body bytes, with zero uncertain bytes.

This finding justifies a narrower continuation than the conditional recovery
above. Qualify an explicitly incomplete, index-only inventory with the exact
quarantine bound to its native proof. Reuse the original producers and
transport; retain every unaffected complete origin plan. Keep the affected
origin's partial plan separate. Never call the original all-origin release or
native preparation routine, count the quarantined task as qualified, or omit
an ensemble member from a mean. A new structural discrepancy remains a stop.
The 51-origin calendar and roles remain unchanged.

A finite alternative-copy check can run independently. NOAA's
[NODD partner documentation](https://www.noaa.gov/sites/default/files/2023-08/NWS_NODD_Google_GEFS_OfficeHours_Notes.pdf)
names the Google `gfs-ensemble-forecast-system` bucket. Permit exactly two
body-free HEADs for the same issue/member/lead parent and index, with no retry,
redirect or native GET. Freeze their source, authorization and closed ledger;
include their attempts in the resumed lifetime allowance. An accessible or
larger mirror object is only a candidate: native content, product identity and
source/publication evidence would still require a separate declared check.
Do not introduce a general mirror fallback into the collector.

The two mirror HEADs completed at 10:47:48 a.m. Pacific. Both objects advertise
the same sizes and ETags as the original pair (the modification times differ).
This does not inspect Google's native bytes or independently prove their
identity, but supplies no evidence of a usable larger copy. No mirror GET is
justified by these findings. Preserve its closed receipt and two attempts.
The combined pre-resumption total is now **57,330 attempts and 309,549,904 body
bytes**, with zero uncertainty. The finite diagnostic allowance is exhausted;
it cannot become a new search or retry allowance on controller restart.
