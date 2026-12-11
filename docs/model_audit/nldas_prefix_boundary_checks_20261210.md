# NLDAS older-prefix boundary checks

December 10, 2026, Pacific. This execution extends the completed
[January 2021 interface qualification](nldas_regional_source_route_20261210.md)
with two genuinely new periods: January 1993 and September 1–25, 2020. It
preserves the fixed regional point, physical definitions, original files and
article results. These are bounded source diagnostics, not source adoption,
full-history retrieval, model calibration or fitting.

## Exact questions and preserved scientific scope

The selected native point remains 37.0625° N, 122.0625° W: the nearest supported
NLDAS node under the [existing regional rule](nldas_regional_source_route_20261210.md).
The two hourly fields are FORA `Rainf` and NOAH `SoilM_0_10cm`, with their exact
2.0 product identifiers and DOIs. Precipitation is the sum of 24 preceding-hour
amounts in kg/m², numerically millimetres. Soil is total water in a 0–10 cm
layer: divide kg/m² by 100 and average the four 06/12/18/next-00 UTC snapshots.
Neither quantity is a basin mean or a continuous daily soil integral.

| Period of daily targets | Rainf hourly values | Soil hourly values returned | Selected soil endpoints | Final native endpoint |
|---|---:|---:|---:|---|
| January 1–31, 1993 | 744 | 739 | 124 | February 1, 00 UTC |
| September 1–25, 2020 | 600 | 595 | 100 | September 26, 00 UTC |

The September 26 endpoint closes September 25. It does not extend the prefix to
a September 26 daily target. This follows the
[scoped daily-support policy](scoped_source_policy_consumer_20261210.md).

There are **zero retained same-period NetCDF comparison anchors** inside these
two requested calendars. The old January 1, 1993 00 UTC point probe precedes
the required first target's hourly support. January 2021's 56 matched native
endpoints remain evidence for that earlier interface experiment alone. The new
profiles therefore record
`NOT_ASSESSED_NO_BOUNDARY_NATIVE_REFERENCES`; they do not declare exact or
conditional numerical parity at the new boundaries. A later native-anchor
experiment would require its own finite package.

## Implementation, actual formatting defect and controlled continuation

The [v1 boundary profile](../../scripts/qualify_nldas_boundary_profiles.py)
reuses the unchanged secure day transport. Its first actual January request
authenticated successfully and retained the entire Rainf response, then stopped
because its new metadata reader rejected a blank CSV separator line. The
synthetic fixture had omitted that actual service formatting. This was a parser
defect, not evidence of missing rainfall or a scientific-source discrepancy.

The original v1 source, plans, authority, HOLD, native gzip and all spent charges
remain unchanged. Its independent accounting replay passed. September v1 was
never launched after the defect became known.

The explicitly reviewed [v2 adapter](../../scripts/qualify_nldas_boundary_profiles_v2.py)
ignores whitespace-only physical CSV lines for parsing and rejects malformed
nonblank rows. It retains original native response bytes without rewriting them.
The repaired tests include the actual retained January Rainf body. The adapter
clones the frozen v1 worker and exact private transport through isolated globals;
it changes neither those code bytes nor their original module globals.

The January continuation reuses the retained Rainf and makes only a fresh
authentication POST and the previously unattempted soil GET. Its new ceilings
are 80 KiB body and 32 KiB headers over two requests, with the original four
cumulative January attempts recorded explicitly. The new output cap is reduced
to 464,235 bytes after accounting for the original packet, its preparation
records and a 32 KiB reserve for new plan/authority records. Thus the cumulative
January retention remains below the original 512 KiB ceiling. No Rainf GET is
repeated and no spent marker, counter or charge is reset.

September's superseding v2 profile uses the originally scoped authentication
plus two science GETs: 16/64/64 KiB body ceilings, 16 KiB headers per request and
512 KiB retention. Both packages retain 120 seconds per request, 360 seconds per
package, one HTTP worker, one shared lock, no redirects and no retries.
Credentials, tokens, authentication payloads and private headers are not saved.

The [independent v2 auditor](../../scripts/audit_nldas_boundary_profiles_v2.py)
reparses the retained CSV metadata, checks every UTC timestamp and daily
partition, and replays fragment charges and exact spent ancestry. January's
composite readback includes both old Rainf and new soil and adds the original
and continuation costs. A successful replay never promotes the historical
edition/publication claim or the unassessed native parity.

**87 targeted offline tests passed** across the new boundary/v2 profiles and
the frozen day/month privacy and native-header suites. They cover exact target
counts, closing-midnight support, source/DOI/units/point/range changes, missing
and duplicated timestamps, invalid values, malformed nonblank rows, actual blank
separator handling, immutable transport, reduced continuation selectors,
cumulative cost ancestry, authority refusals and absence of secret retention.

## Actual results

Both profiles completed, and both independent composite/native replays returned
**PASS**. They checked **2,678 hourly values and 112 variable-day partitions**.
All required hourly and selected daily endpoints were present, nonmissing and
within the declared physical bounds. Exact raw headers matched the required
product, DOI, quantity, unit, selected point, resolution and UTC range.

| Diagnostic period | Independent hourly / variable-day checks | Cumulative HTTP attempts | Charged body / header bytes | Uncertain bytes |
|---|---:|---:|---:|---:|
| January 1993, original plus continuation | 1,483 / 62 | 4 | 34,898 / 3,228 | 0 |
| September 1–25, 2020 | 1,195 / 50 | 3 | 25,899 / 2,621 | 0 |
| Total | 2,678 / 112 | 7 | 60,797 / 5,849 | 0 |

The seven responses were clean HTTP 200 captures: three private authentication
responses and four public science responses. Public science bodies total
58,469 bytes, retained losslessly as 10,312 gzip bytes. No authentication body
was retained. The extra January authentication was admitted prospectively;
no scientific GET was repeated. The recorded original parser HOLD remains.

| Candidate point summary | January 1993 | September 1–25, 2020 |
|---|---:|---:|
| Total precipitation (mm) | 452.6683 | 0.021 |
| Days with positive precipitation | 21 / 31 | 1 / 25 |
| Maximum daily precipitation (mm) | 84.6664 | 0.021 |
| Minimum four-snapshot soil mean (volumetric fraction) | 0.21925 | 0.064875 |
| Maximum four-snapshot soil mean (volumetric fraction) | 0.3249 | 0.0686 |

These describe a wet early month and a dry final-prefix segment at the fixed
candidate node. They are not discharge-model scores, rainfall validation against
a gauge, cross-source calibration or evidence for an unchanged historical
edition. No date, source or cell was selected using these outcomes.

| Immutable result | Bytes | SHA-256 |
|---|---:|---|
| January v1 HOLD receipt | 4,687 | `a37d54f82800a5d52b41ae461d5cbd3a51455de40509e6530a78bf63d4bb7420` |
| January v1 accounting replay | 1,265 | `7588f2c4f426940f4c2222f3bb91d09fe626ec93b263fbd47d5e2743b7c7a53f` |
| January v2 continuation receipt | 11,685 | `178418a6c42e40bebcff6fd71a75148015058b0837b45c0b22bcb7d48683c7c0` |
| January composite independent replay | 11,915 | `2ebec01aa037abe821b03bef7aab4f01267c92b94aedcababc2aadb7b081d948` |
| September v2 receipt | 16,237 | `3f71517080c333d9a500e0db806f6e55d888c43fd8cd0807948487e2b7229392` |
| September independent replay | 10,090 | `3b928076cca112e0b563182bac7ecef3a835665405e3cd13f827397fe971cfc2` |

January's two packets retain 55,656 bytes, or 75,354 including their old and new
plans/authorities. September retains 44,264 packet bytes, or 63,181 including
both superseded and new preparation records. The complete history subtask uses
**138,535 logical bytes** in the new 4 MiB allocation. All frozen source paths,
native objects, attempts and charges are retained.

This is a positive technical result: the proposed efficient interface supports
both ends of the scoped prefix and the exact closing-midnight convention.
It does not complete the 10,130-day history, the GEFS bridge or the source-cohort
qualification below. Native parity remains **NOT ASSESSED** for both new
periods, and authoritative source adoption remains false.

## Finite historical-cohort adjudication

The retained provider reply and NASA README positively support the conversion
of corresponding GRIB science fields to NetCDF, with documented Mosaic
exceptions irrelevant to FORA Rainf and NOAH layer water. The explicitly adopted
[provider-supported equivalence policy](nldas_provider_response_assessment_20261210.md#policy-update-following-the-explicit-owner-answer)
replaces the unavailable-original-file criterion for daily targets
1993-01-01–2020-09-25. Original GRIB recovery through NASA is already answered
and closed; repeating that request or downloading more present-day values does
not improve historical provenance.

The specific remaining historical fact is whether these candidate science
values belong to the numerical cohort available by January 23, 2021, 23:59 UTC.
The supplied reply lacks the requested reprocessing provenance and release
records. The README's July 2020 document revision, the current CMR metadata
update dates and exclusion of the known 2022–2024 rerun do not independently
bind the complete candidate prefix to that earlier edition. The current
boundary values cannot create that evidence.

One coherent provider-supported cohort statement, release/custody record or
preserved distribution history could close the remaining question if it names
the products/fields/period, candidate ancestry and relevant corrections, and a
publication upper bound before the consuming origin. Daily historic checksums,
obsolete conversion executables and proof against every hypothetical change
are not required. Physical/extraction checks, format equivalence and historical
edition/publication remain separately scoped facts.

If that positive cohort record cannot be recovered, the scientific alternatives
are a qualified compatible archive/origin scope or an explicit owner decision
to change the historical-edition assumption. Present technical success does not
silently enact that protocol change. CFS remains an alternative subject to its
own exact parent/export and cohort evidence, rather than a second full history
downloaded merely for convenience.

## Reproduction

All executed source/plan/authority identities are retained below
`qualified_input_preparation_20261210_r01/history/` under the project runtime.
The preserved implementation worktree is
`project1_ucsc_phd_worktrees/qualified_input_preparation_20261210`; receipts bind
its exact source paths. Run the following offline verification after checking
those identities, without reissuing native requests:

```sh
python3 -m pytest -q tests/python/test_nldas_boundary_profiles.py \
  tests/python/test_nldas_boundary_profiles_v2.py \
  tests/python/test_nldas_giovanni_pilot.py \
  tests/python/test_nldas_giovanni_month.py \
  tests/python/test_nldas_month_native_metadata.py
python3 scripts/audit_nldas_boundary_profiles_v2.py january1993
python3 scripts/audit_nldas_boundary_profiles_v2.py september2020
```

The four v1/v2 plan and authority pairs are immutable. The unlaunched September
v1 authority is superseded, not reused. Reproduction invokes the independent
auditors; it does not rerun the single-use network executors.
