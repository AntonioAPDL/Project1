# Targeted NWM evidence: finite next package

This document preserves the offline proposal and records its separately
admitted boundary execution below, following the
[native-version review](nwm_version_primary_review_20261210.md) and
[first-origin dependency contract](first_origin_dependency_contract_20261210.md).
The proposal itself neither acquires data nor accepts a scientific source. The pure
[`build(inventory_path, dependency_contract_path)` function](../../scripts/prepare_nwm_targeted_evidence_packet.py)
binds the retained inventory, dependency contract, native review, registered
calendar and primary observations. The root preparation runner can retain its
compact result under a separately admitted offline authority.

## Prioritize one discriminating forecast header

The June 2, 2022 12 UTC forecast coincides with the announced end of the first
temporary WCOSS2 production test. Date-only assignment is insufficient. The
prospective parent is the canonical member-1, f012 object:

```text
https://storage.googleapis.com/national-water-model/nwm.20220602/medium_range_mem1/nwm.t12z.medium_range.channel_rt_1.f012.conus.nc
```

| Request | Maximum body | Maximum headers | Conditions |
|---|---:|---:|---|
| One HEAD | 0 B | 16 KiB | Capture object length, generation, strong ETag and modification time; read no entity |
| One range GET | 64 KiB | 16 KiB | Pin the HEAD generation and ETag; require HTTP206 for bytes 0–65535 |

The resulting maximum is **two attempts and 98,304 response bytes**, with no
retry, redirect or whole-file fallback. These are prospective caps, not observed
costs, and grant no requests. Object size, generation and native model version
remain unknown before capture. A successful HEAD must establish a parent of at
least 64 KiB before the GET is permitted.

Decode only the retained first block's HDF5 root attributes: native model/code
version, configuration, output type, member and issue/valid times. Missing bytes
cause HOLD without an additional range request. Do not scan feature coordinates
or read discharge. Successful decoding would establish the version of that
parent generation, not its gauge association, every patch or original release.
The separate capture requires reviewed source closure, admission, an exclusive
start record and durable request accounting; the offline proposal cannot launch it.

[`capture_nwm_boundary_header.py`](../../scripts/capture_nwm_boundary_header.py)
implements that separate candidate through `make_plan(proposal_path)`,
`make_authority(plan_path)` and `execute(plan_path, authority_path)`. It reuses
the frozen, hash-checked unbuffered NWM transport and shared resource helper,
with a two-attempt override on the new budget. It cannot reuse an executed
native-comparison authority. The exclusive runtime child is `nwm/boundary_r01`.
Its 256 KiB retained cap, 256 MiB RSS ceiling, 120-second request phase and
20-second cleanup allowance remain within the existing resource envelope and
expiry. An external timeout must leave additional cleanup runway; no signal
handler or guaranteed cleanup after an external kill is claimed.

The 39 focused offline fixtures passed: 21 proposal checks and 18 capture checks.
Capture checks exercise the actual frozen HTTP reader on fragmented synthetic
streams, including generation changes, redirects, unexpected HTTP200, truncated
bodies and missing HDF5 attributes. A truncated GET retains observed fragments
and charges the full reserved exposure. Fictional native string/integer member
attributes are supported; floating-point and boolean substitutes are rejected.
These tests establish orchestration and refusal behavior, not empirical source
qualification. The real retained-input proposal smoke check returns 51 origins,
two observed native versions and 49 unknowns without accessing physical arrays.

## Resolve v2.0 with a genuinely relevant source

The required native fields are the two candidate links, gauge codes, coordinates
and downstream identities from the applicable v2.0 RouteLink, or an authoritative
target/cohort correspondence statement. A published v2.1.6 mapping and a persistent
integer do not certify the earlier association.

The [USGS v2.0 release](https://www.usgs.gov/data/national-water-model-v20-retrospective-selected-nwis-gage-locations-1993-2018)
explicitly did not review its gauge relationships for publication. Targeted
inspection of the original author's pinned
[v2.0 workflow](https://github.com/dblodgett-usgs/nwm_subset/blob/0f2e08e83f71e10475d2e9d675a2d22ecc06b3b2/nwm_v2/README.md)
and [subsetter](https://github.com/dblodgett-usgs/nwm_subset/blob/0f2e08e83f71e10475d2e9d675a2d22ecc06b3b2/R/subset_catchments_dap.R)
shows feature-ID selection and retention of model outlet coordinates. It does not
provide a native RouteLink gauge certificate. Private/local THREDDS examples in
that code are not verified public two-row services.

No small target-specific native v2.0 endpoint has yet been qualified. Its exact
URL, response limit and incremental attempt quote therefore remain **null**.
Do not interpret those unknowns as zero cost or download the compressed national
parameter archive as the first local probe. No RDS, pickle, national coordinate
array or scientific data object was acquired in this targeted review.

The NCAR v2.1 retrospective gauge coordinate is a distinct possible consistency
check. The proposal records a deferred 128 KiB `.zmetadata` GET and a conditional
16 KiB-header-only HEAD of `gage_id/0`, if that schema confirms the exact chunk key.
Neither is selected or authorized. The compressed coordinate size is unknown;
the reported uncompressed gauge coordinate is 41,651,070 bytes. No gauge-chunk
GET is proposed, and that later check cannot itself settle the v2.0 question.

## Qualify cohorts rather than assume 49 more downloads

The compact coverage matrix preserves all 51 origin roles. January 23, 2021 and
December 25, 2022 retain their observed v2.0/v2.2 native versions; the other 49
remain null. Four calendar strata identify useful transition questions, not
measured model versions: six early origins, 31 between the announced main
transitions, the June 2 test-reversion case, and 13 after the announced final
WCOSS2 migration.

A sufficiently scoped provider/static record can cover many origins. It must
identify the applicable production cohort and interval, local gauge/reach fields,
retrospective correspondence and any historical-fill exceptions. The existing
v2.2.0 parameter-continuity statement informs that assessment. A specimen can
contradict a proposed chronology; one specimen cannot alone certify every
unsampled origin. This plan neither mandates 49 arbitrary header downloads nor
silently assigns their versions from the calendar.

Stop after these named leads and the separately reviewed boundary pilot. A new
v2.0 retrieval needs a concrete endpoint, finite price and scope review. Provider
correspondence remains a separate action requiring explicit sending instruction.
Primary browser/connector traffic was bibliographic and unmeasured; it is not a
campaign wire receipt. Tests exercise changed bindings, calendar/role conflicts,
cost arithmetic, null unknowns and refusal of scientific promotion.

## Actual execution and interpretation

The offline coordinator retained `targeted_evidence_packet.r01.json` under
`source_evidence_resolution_20261210_r01/evidence/nwm_loader_r01`: 21,950 bytes,
SHA256 `d92a2d31e5066a1f06d506982ae226e7f0eb62b8b6cca68bbf875f4e2896ee11`.
That immutable proposal retains its original two observed versions, 49 unknowns
and zero authorized scientific requests. Its preparation did not launch capture.

After separate source, plan, authority and resource admission, the two-request
boundary pilot completed at 21:40 Pacific on December 10. The retained parent
generation is `1654195177685389`, with a reported full-object size of 14,212,876
bytes. Only bytes 0–65535 were acquired after HEAD. The root attributes identify
**NWM v2.1**, code `v5.2.0-beta2`, medium-range member 1, initialized June 2, 2022
at 12 UTC and valid June 3 at 00 UTC. These are observations of this specific
parent; they do not assign versions to neighboring origins or certify the
retrospective gauge correspondence.

The actual charge was two attempts, **65,536 body bytes and 1,564 header bytes**,
with zero uncertain exposure and no feature or discharge arrays read. Peak RSS
was 167,366,656 bytes, below the 256 MiB ceiling. The 7,527-byte receipt at
`nwm/boundary_r01/receipt.json` has SHA256
`70f533dc5172e78cdc6fd8636678d4146fd24cbae527bb8820898f29b73d7ab5`.
The separate independent reader decoded the retained root attributes, replayed
both response headers and the settled ledger, and reported
`PASS_SCOPED_NATIVE_ROOT_AND_LEDGER_REPLAY`. Its 2,742-byte readback at
`control/nwm_loader_release_r01/boundary_header.independent_readback.r01.json`
has SHA256 `3d68d2472fc1fa01e2eb538e4c281953b52199186a5195acf27fcef00694c743`.

Together with the earlier two parent observations, there are now three origins
with a directly inspected native version and 48 remaining without one. The
earlier executed proposal and dependency contract remain unchanged; a separate
observation supplement records the new result. Historical publication,
v2.0 study-gauge association, cohort-wide applicability and complete physical
support remain unresolved. No source was adopted, model fitted, article changed
or full-history acquisition authorized. The boundary pilot is finished; it
should not be repeated to fill those different evidence gaps.
