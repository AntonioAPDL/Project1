# Exact-object GEFS archive discrepancy, 9 December 2026

This bounded investigation preserves the stopped index collector, its original
ledger, article and fitted models. It concerns only study origin 2021-10-05,
previous-day issue 2021-10-04 00 UTC, member 15, lead 588 hours:

`gefs.20211004/00/atmos/pgrb2ap5/gep15.t00z.pgrb2a.0p50.f588`.

## Initial evidence and completed HEAD qualification

The retained index places SOILW at bytes 11,105,331–11,199,576 and APCP at
12,792,160–12,882,537. Both ranges exceed the inventoried parent size of
10,076,160 bytes. Their individual sizes, 94,246 and 90,378 bytes, satisfy the
unchanged 2 MiB selected-field limit. Increasing that limit would not solve
the discrepancy.

The original raw S3 LIST page was rehashed and parsed independently of the
extracted inventory. Both metadata records agree. Eleven offline tests then
qualified an exact two-request HEAD diagnostic, including no-body behavior,
redirect rejection, exact scope, settled accounting, no retry, changed
dependency rejection, inherited counters, storage reserve and rerun refusal.
The initial failed test concerned an artificial Python 3.9 HTTPError fixture
without a file object; its fixture was corrected before execution.

At **10:32:50 a.m. Pacific on 9 December 2026**, two public HEAD requests
confirmed that the current parent and index size, ETag and Last-Modified all
match the frozen inventory. The current parent reports 10,076,160 bytes and
the current index 5,231 bytes. No response body was read. Parent contents have
not been examined and truncation has not been established.

The diagnostic used one worker, a 30-second socket timeout, no redirects,
no authentication, no environment proxy and no retries. Its append-only ledger
is separate because the existing collector's transport is explicitly GET and
selected-range only. The original nine bound evidence identities remained
unchanged. A started diagnostic cannot be relaunched to renew its allowance.

| Accounting | Original collector | Added HEAD diagnostic | Combined |
|---|---:|---:|---:|
| Wire attempts | 57,325 | 2 | 57,327 |
| Source body bytes charged | 299,473,744 | 0 | 299,473,744 |
| Uncertain body bytes | 0 | 0 | 0 |

Any later collector resumption must bind the diagnostic receipt and inherit
its attempts in the cumulative campaign accounting. HEAD is a distinct method
from the original exact GET request; its allowance is not a renewed GET retry.

Runtime evidence is under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_parent_recovery_20261209_r01/`:

- `authorization.json`: exact two-HEAD policy, protected identities and frozen source.
- `requests.jsonl`: two attempted and settled HEADs, zero body charge.
- `head_receipt.json`: both comparisons, ranges and cumulative accounting.
- `head_tests.r03.log`: final pre-execution eleven-case test result.
- `sources/gefs_exact_parent_diagnostic.py`: exact executed source.

The original stopped campaign has 57,321 passing index tasks of 173,600,
16 complete index plans and 1,770 cached responses at the partial next origin.
These are index preparation results. No native message in that campaign has
been retrieved and no complete index release exists.

## Proposed one-object native diagnostic exception

Root reviewed the implemented exception after independent scientific review;
its frozen authorization is required before execution. This is a separately declared
acquisition of one exact parent object, not an automatic full-object fallback
in the selected-field collector.

1. Bind the successful HEAD receipt, its authorization and ledger, all original
   evidence identities and the newly frozen acquisition/audit source.
2. Permit exactly one GET of the exact parent URL above, without Range.
   Require HTTP 200, no redirect, identity encoding, Content-Length exactly
   10,076,160, the same original ETag and Last-Modified, and an absolute
   response-body ceiling of 16 MiB and a 30-second socket inactivity timeout
   (not a total transfer deadline). No other object, retry or continuation is
   authorized by this exception. The original 2 MiB selected-field cap remains.
3. Before wire access, reserve the exact expected 10,076,160 bytes in a durable
   separate diagnostic ledger; keep the campaign's original 40,000,000,000-byte
   cumulative source-body cap, one worker and 30 GiB free reserve. Retain at
   most 32 MiB for both diagnostics and extracted messages together. If an
   in-flight transfer fails, charge the remaining reservation conservatively;
   never erase its attempted request or grant another allowance.
4. Read at most the declared Content-Length and reject length mismatch. Retain
   the complete response as immutable evidence with SHA-256. It remains useful
   evidence even when native validation fails.
5. Parse GRIB2 framing from byte zero to EOF. For every message check edition,
   declared length, boundary and terminal `7777`; reject trailing unexplained
   bytes, partial messages, duplicate desired fields or out-of-parent ranges.
   Independently decode exact initialization, ensemble member, forecast lead,
   parameter, units, soil depth, interval and original grid selectors. Desired
   messages must also pass the original selected-field decoders and support
   checks. No rewritten offsets are accepted merely because they fit the file.
6. If both exact fields are present and the object is structurally complete,
   write a separate derived-range manifest bound to parent bytes, decoded
   headers and the original inconsistent public index. Root must qualify its
   use in the collector through an exact-object exception. Preserve the
   original index and do not claim the derived artifact existed in 2021.
7. Otherwise, keep this object unresolved and consider an independently
   qualified original official copy. No interpolation, nearby member,
   changed ensemble denominator or invented complete path is implied.

The one GET would raise combined attempts to 57,328 and, if successful, combined
source-body bytes to 309,549,904. Native audit success, source eligibility,
historical first publication and collector resumption are separate decisions.

No new fitting or calibration is authorized by either diagnostic.

## Native implementation checks

`scripts/gefs_exact_parent_native_audit.py` implements this exception and the
strict byte-level walker. `native_tests.r03.xml` records **27 passing offline
cases** across the HEAD and native diagnostic modules, with no failures or
skips. Tests cover exact complete framing, truncated or padded parents,
multifield refusal, duplicate targets, wrong issue/member/lead/soil layer or
time interval, metadata refusal before body reading, literal slice boundaries,
partial reads, interruption, post-read disk failure, a completed body with a
separately reported close warning, durable reservation and no renewed attempt.

The GET/audit source and helper have frozen copies in `sources/`; the final
test/source identities are bound in `final_test_source_binding.json`. Offline
native preflight passed using the original GEFS virtual environment and
requires its Python, ecCodes and NumPy versions to match the original source
freeze. Native audit output records those versions.

A fully observed and retained body remains usable if closing the response
raises an error; the acquisition receipt then records `close_warning` and
`transport_clean=false`. It is not described as a clean transport. A failed
body read or interrupted transfer consumes its entire original reserved body
allowance, with observed bytes separated from the uncertain remainder. No
failure authorizes another GET.

## Completed native acquisition: archive object quarantined

The separately reviewed one-object GET completed at **10:43:34 a.m. Pacific on
9 December 2026**. It returned exactly 10,076,160 bytes with the required ETag
and Last-Modified, no redirect, no retry and no close warning. The complete
response is retained as `parent_response.grib`, SHA-256
`5b3eb135d96ad066f4e31f38f80eef35ff3d98a188b7b798a74ae3b9f98d6ce8`.

Native audit identified **53 complete consecutive GRIB2 messages**. At byte
9,959,532, message 54 declares a length of 265,025 bytes, but only 116,628 bytes
remain in the archived response. The object therefore ends inside a GRIB2
message. This confirms structural truncation of this particular retrieved
archive object; it does not establish when truncation occurred or characterize
other objects in the archive.

Every complete message in the prefix decodes to the expected issue
2021-10-04 00 UTC, member 15 and 588-hour lead. Neither requested SOILW nor APCP
field is present in the complete prefix. `native_audit.json` records
`status=quarantined`, empty `candidate_fields` and empty `derived_ranges`.
The audit's exit status 2 expresses quarantine; acquisition itself succeeded.
An offset correction cannot recover missing field bytes. No replacement index,
alternative field, changed ensemble denominator or collector resumption has
been produced.

| Accounting through this native diagnostic | Combined total |
|---|---:|
| Original attempts plus two HEADs and one GET | 57,328 |
| Observed source body bytes | 309,549,904 |
| Charged source body bytes | 309,549,904 |
| Uncertain body bytes | 0 |
| Response-close warnings | 0 |

All nine original protected evidence identities, including the stopped
collector's complete ledger, remain unchanged. Retained
`native_acquisition_receipt.json` binds the exact response and cumulative
accounting; `native_audit.json` binds the response, unchanged decoder versions,
frozen source and original public index. No additional native acquisition is
authorized by these receipts. A separately qualified official copy or explicit
index-only anomaly inventory would require a new, scoped decision.
