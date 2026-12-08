# Authenticated NLDAS access: execution and next step

Date: 7 December 2026, America/Los_Angeles. Base revision: `8d24a0d`.

**The owner authorized NASA GESDISC DATA ARCHIVE, resolving the archive's
initial agreement-related rejection. Four of four nominated native metadata
requests and four tiny NetCDF subsets now succeed.** Coordinates, time bounds
and candidate point values are verified for those samples. This establishes
access and extraction feasibility, not a full historical series or an adopted
weather recipe. The owner accepted the agreement; no agreement was accepted
by the agent, no whole grids were retrieved, and no models were fitted.

This continues the [historical-input qualification](historical_input_qualification_execution_20261207.md).
The [evidence index](nldas_authenticated_access_20261207.json) records the frozen
source, bounded requests, tests and remaining gates. The article, reference fits,
51 existing input bundles and preexisting user edits remain preserved.

## What the requests established

| Check | Actual result | Interpretation |
|---|---|---|
| Official stored-login authentication | Completed before and after owner authorization | Saved credentials work; login and dataset permission were distinguished |
| Initial nominated FORA metadata request | HTTP 403, DAP4 error response | The first four-source probe stopped; the other three files were not requested |
| Bounded OPeNDAP error inspection | Reports failure to read the DMR++ from S3, with HTTP 403 from the data host | The metadata request reached the service, but it could not retrieve its required source; this alone did not identify the account or server cause |
| Native FORA file, first 512-byte HTTP-range request | HTTP 403; no native bytes read | Neither file format nor point access was qualified; the NOAH header request was not attempted |
| Bounded native-archive error inspection | JSON `error_description`: `EULA Acceptance Failure` | The owner subsequently authorized the named archive application; no claim of a general NASA outage |
| Fresh metadata capture after authorization | All four HTTP 200; 197,865 bytes | Exact nominated FORA/NOAH metadata, units, dimensions and missing-value definitions retained |
| Tiny native NetCDF subsets | All four HTTP 200; 142,061 bytes | Each contains one 3×3 neighborhood plus small coordinate/time arrays; candidate point values and masks qualified offline |
| Public point-service variable catalogue | HTTP 200; 28,975 bytes | Both exact nominated hourly variable IDs are listed; this does not establish point-query success or native units |

The registered point-service IDs are:

- `NLDAS_FORA0125_H_2_0_Rainf`;
- `NLDAS_NOAH0125_H_2_0_SoilM_0_10cm`.

These are verified entries in the public catalogue, rather than names inferred
from a naming convention. Their listing does not recover historical editions,
verify physical values or qualify every supported service route.

## Completed owner action and preserved failed attempts

The user signed in at the [Earthdata profile](https://urs.earthdata.nasa.gov/profile)
and authorized **NASA GESDISC DATA ARCHIVE**, explicitly confirming the
application-added message. The official
[application authorization guide](https://urs.earthdata.nasa.gov/documentation/for_users/how_to_preauth_app)
describes Applications, Authorized Apps, Approve More Applications and the
agreement/authorization step. The named application was **NASA GESDISC DATA ARCHIVE**; unrelated
applications were not needed for this check.
NASA's [application explanation](https://urs.earthdata.nasa.gov/documentation/for_users/what_is_app_auth)
distinguishes successful login from the required application acknowledgement.

Acceptance remained the account owner's decision. The subsequent `r02`
metadata capture reused the same frozen source and specification in a fresh
directory and returned four successful metadata responses. The original
failed receipts remain unchanged. No password change, agent-side agreement
acceptance or additional account authorization was performed.

## Native definitions and small point extraction

The [fixed metadata probe](../../scripts/qualify_nldas_metadata_access.py)
and [four-source specification](../../config/nldas_authenticated_metadata_20261207.json)
nominate FORA and NOAH at 00 UTC on 1993-01-01 and 2021-01-19. Valid responses
must be DAP4 Dataset metadata for the exact nominated granule. The parser
retains dimensions, relevant variable attributes, units, time definitions,
packing/missing-value attributes and `cell_methods`, with the original validated
XML. Successful authentication is recorded separately from metadata capture.

The [point-comparison requirements](nldas_gefs_point_comparison_requirements_20261207.md)
bind the verified GEFS grid, precipitation increments and four soil sampling
times. The native subsets confirm the candidate NLDAS gauge-nearest center at
**37.0625 N, 122.0625 W**, original ascending-array indices 96/23. Three-point
latitude and longitude vectors retain exact binary precision. Both
collections have a valid, unmasked center at both sampled dates. NOAH has
three masked cells in the southern neighbor row; those masks are preserved.

| Quantity | Observed metadata and numeric support | Conversion/interpretation |
|---|---|---|
| FORA `Rainf` | `kg m-2`, total precipitation, `time: sum`; numeric bounds end at the file's 00 UTC time and start one hour earlier | An hourly accumulated amount in mm; no multiplication by 3,600 |
| NOAH `SoilM_0_10cm` | `kg m-2`, 0–10 cm layer, `time: point`; instantaneous at the native timestamp | Divide by 100 for volumetric fraction, using water density 1,000 kg/m³ and layer thickness 0.1 m |
| Time | Float64 hours since 1979-01-01; sampled bounds `[122735,122736]` and `[368615,368616]` | 1992-12-31 23:00–1993-01-01 00:00 and 2021-01-18 23:00–2021-01-19 00:00 UTC |
| Packing/masks | Scale 1, offset 0 and missing/fill value −9999 | Preserve native masks; do not convert fill values to physical observations |

The candidate center's precipitation is approximately 0.8608 mm and 0 mm in
those two respective preceding hours. Instantaneous soil fractions are
approximately 0.28520 and 0.19560. These are hourly/instantaneous examples,
not daily quantities or a NLDAS–GEFS performance comparison. A complete UTC
daily precipitation amount requires 24 increments ending at 01 UTC through
the next day's 00 UTC. The planned soil comparison requires the same four
06/12/18/next-00 UTC samples used by GEFS.

The initial constrained CSV responses returned coordinates and time bounds
but blank field rows. They were not interpreted as zero or missing native
values. A subsequent NetCDF request returned HTTP 406 with the requested
`Accept: application/x-netcdf` header; a fresh capture with `Accept: */*`
succeeded. Its explicit 3×3 projection permits precision-preserving coordinate,
field and mask inspection. The exact cause of the CSV behavior is not
established; the qualified candidate uses constrained NetCDF and explicit
numeric/mask checks. All unsuccessful attempts remain in the evidence record.

NASA also documents the current Giovanni point service. A bounded public
[catalogue specification](../../config/nldas_public_point_catalogue_20261207.json)
now verifies its two relevant IDs. It is a possible subsequent point-only
route. The agreement issue was resolved through owner authorization, not an
alternate service. No Giovanni point query, area average or source substitution
was performed.

The following sequence now remains:

1. Use the qualified native definitions for a bounded, complete daily comparison
   with issued GEFS, first inventorying eligible existing records to avoid
   duplicate downloads. Freeze dates, issue leads and a measured transfer budget.
2. Present the older-reference plus issued-GEFS history recipe, physical
   comparison and historical-edition assumptions for agreement. Native access
   today does not establish original historical availability.
3. Only then prepare a versioned input release and qualify unavailable-date
   inference across all nine models. Statistical settings, production
   qualification and explicit approval of named fitting pilots remain later
   gates.

A bounded local inventory found 22 successful midnight GEFS cycle manifests
for October 1–22, 2020. Two inspected point files contain both fields for all
31 members at 37 N, 122 W and leads 54/60/66/72, providing possible earlier
overlap for target days October 3 and 22. They retain neither each message's
native accumulation bounds nor complete grid/model-version evidence; their
copied field descriptors are not substitutes for those checks. Their maximum
lead is 240 hours, so they cannot supply the complete 28-day paths. The evidence
index binds the local inventory receipt; no cache or daemon was changed. This
is a candidate for avoiding duplicate retrieval, not a qualified replacement.

## Bounded retrieval and private authentication

The probe uses the pinned `earthaccess==0.17.0` client's
`Auth().login(strategy="netrc", persist=False)` and `Auth.get_session()`.
Credentials are loaded privately by the official client. The audit neither
prints nor saves their contents, authentication responses, cookies or bearer
headers. Credential ownership and mode are checked by filesystem metadata;
the agent does not rewrite the credential file. The owner's successful login
does not imply acceptance of a later service agreement.

The source probe uses one worker, no redirects or retries, a 15-second source
timeout, a 512 KiB per-response bound and a 4 MiB source-body allowance. Fixed
HTTPS metadata URLs are validated before sending. Only approved response
headers are retained. Unknown partial reads are conservatively charged, and
cleanup failures preserve already-read byte counts and receipts.

Independent source review found that the standard Requests session can consume
a redirect body even with automatic redirects disabled. The probe therefore
uses the prepared request's transport adapter directly and removes the
Earthaccess response hook before source requests. The official authentication
exchange is **separate from the source-body budget**. Neither its bodies nor
its credentials are copied into the audit. A synthetic transport demonstration
and the installed public source identities are retained with the evidence.

The two small error diagnostics preserve hashes and redacted projections,
not raw private error bodies. The initial vocabulary-only projection was
insufficient to determine the cause; a subsequent bounded projection identified
the archive's exact EULA error. Both attempts remain in the evidence record.
The native-header probe required HTTP 206 and a matching 512-byte range before
reading; its 403 body was not read as native data.

Known source-response bodies in this stage total **371,675 bytes**: 2,064 from
the error diagnostics, 28,975 from the public catalogue, 197,865 from successful
metadata, 710 from the CSV subsets and 142,061 from NetCDF subsets. The first
metadata and native-header probes closed their blocking responses unread.
This count excludes official authentication traffic, browser/GitHub tools and
HTTP/TLS overhead. No whole-grid data or fitted-model arrays were retrieved.
The native subsets contain at most 18 requested numeric entries each, including
coordinates, time bounds and the 3×3 field. The format-negotiation failure
was closed unread and is not a finding of absent observations.
Across this and the preceding source stages, known direct-HTTP source bodies
total 22,231,497 bytes under the same stated exclusions.

## Verification and reproduction

Twenty focused offline tests pass. Independent review confirmed source scope,
credential redaction, direct transport, size accounting and failure cleanup.
Tests use synthetic responses and credentials; they make no authentication or
network requests.

```sh
python3 -m pytest -q tests/python/test_nldas_metadata_access.py
```

Default CLI behavior prints a plan without authenticating:

```sh
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/earthdata_access_20261207_r01/venv/bin/python scripts/qualify_nldas_metadata_access.py --specification config/nldas_authenticated_metadata_20261207.json
```

For another authorized bounded metadata capture, add `--execute --output-root`
with a fresh runtime path. Reuse the frozen specification and source version;
the existing capture directory intentionally cannot be overwritten. The
one-off bounded diagnostics retain their complete executed source and launch
freeze outside git. No background continuation or fitting process was started.
