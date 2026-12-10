# NLDAS time-series extraction: bounded interface qualification

Date: December 10, 2026. This work addresses extraction cost, not historical
source acceptance. The current per-granule route would require 28 native GETs
per day. A time-range point service could reduce the request count substantially
without replacing hourly data by monthly averages. Actual service behavior
must be observed before pricing or adopting such a route.

## The specific experiment

Reuse the existing **January 2, 2021 wet-day** NetCDF point extraction at
`[37.0625, -122.0625]`. It contains 24 hourly precipitation amounts and four
soil-water endpoints, with precipitation total 7.536600038409233 mm and sampled
soil mean 0.24974999427795408 as volumetric fraction. The wet day is more
discriminating than a zero-precipitation day for detecting timing, unit or
aggregation changes.

The point is the previously tested NLDAS diagnostic cell. It is not a new spatial
selection for the study, and January 2021 is outside the scoped older-prefix
amendment. The experiment cannot adopt that date for training, prove historical
availability, or replace the fixed regional interpretation.

NASA's [official tutorial](https://github.com/nasa/gesdisc-tutorials/blob/main/notebooks/How_to_Access_GiC_Time_Series_Service.ipynb)
documents `GET https://api.giovanni.earthdata.nasa.gov/timeseries` with `data`,
`location=[latitude,longitude]` and a UTC `time=start/end` range, authenticated by
an Earthdata bearer token. The previously retained public variable catalogue
contains both exact IDs below. NASA GES DISC staff separately identify this
service for [hourly NLDAS forcing](https://forum.earthdata.nasa.gov/viewtopic.php?t=8258)
and [soil point CSV](https://forum.earthdata.nasa.gov/viewtopic.php?t=8340).
These documentary facts identify the pilot; they do not establish actual output
values or source editions.

| Request | Exact scope |
|---|---|
| Private authentication | One POST to `https://urs.earthdata.nasa.gov/api/users/find_or_create_token`, the same URL used by the pinned Earthaccess 0.17 client |
| Precipitation | `data=NLDAS_FORA0125_H_2_0_Rainf`; `location=[37.0625,-122.0625]`; `time=2021-01-02T01:00:00/2021-01-03T00:00:00` |
| Soil | `data=NLDAS_NOAH0125_H_2_0_SoilM_0_10cm`; same location; `time=2021-01-02T06:00:00/2021-01-03T00:00:00` |

The soil service can return hourly values across that range; only 06, 12, 18 and
next-day 00 UTC are the previously declared four-endpoint daily operator. Every
required endpoint is compared to its retained native reference. An inclusive
versus exclusive range boundary is observed, not silently adjusted.

The finite package permits **one private POST and two scientific GETs**;
16 KiB authentication response body, 64 KiB per scientific response, 16 KiB
headers per response, 360 seconds total, at most 120 seconds per request, one
worker, no retries, redirects, asynchronous follow-up or alternative endpoint.
A separately admitted 512 KiB retained envelope includes the public native
responses, request witnesses and final reports. The independent prior 16 MiB
history allocation remains the aggregate ceiling. Admission of this pilot is
not full-history acquisition authority.

## Privacy and measured costs

The helper verifies an owned mode-600 `.netrc` and uses its existing Earthdata
entry without interactive fallback. Basic authorization is sent only to the
fixed Earthdata token endpoint; the returned bearer token is used only for the
two fixed Giovanni requests. Credentials, token and private authentication
response are never written. Exception messages and tracebacks are suppressed
at the unattended entry point because authentication parsers can include private
text. Native public-response retention refuses an echoed private value.

All response framing is counted by the existing finite HTTP wire reader.
The durable ledger retains UTC-stamped request reservations, sanitized selected
headers, per-fragment observed/uncertain byte counts and final settlements.
Authentication costs are counted even though its sensitive body is intentionally
unretained. An independent auditor resums the fragment witnesses and checks the
settlements. It cannot independently inspect the discarded authentication body,
and does not claim to do so.

The full retained public gzip is saved before scientific interpretation. HTTP,
framing, timeout, accounting, CSV or native-reference failures produce HOLD and
no automatic continuation. Uncertain remaining reservations remain charged.
The earlier unlaunched plan revision is preserved and cannot authorize a retry.

## Numerical interpretation and acceptance limits

The producer reopens all 28 hash-bound NetCDF subsets, verifies the native
point, and reads the physical native values. It reads actual CSV metadata and
timestamps rather than assuming the tutorial's fixed count of metadata lines.
Duplicate, missing, non-UTC or nonfinite required values fail qualification.

For every matched endpoint, report the native value, literal service decimal,
exact Decimal difference and the resolution implied by the service's last
reported decimal. Distinguish:

- Exact numerical equality.
- Consistency conditional on rounding to the nearest reported decimal unit.
- A numerical difference requiring explanation.

The second result is explicitly conditional: the service's rounding convention
has not been independently established. It does not prove bit equality or
silently permit an arbitrary absolute/relative tolerance. Units, cell support,
source lineage, missing-value conventions and historical publication remain
separate requirements even if numerical values agree.

If the interface succeeds, assess its actual metadata and cost before specifying
a complete-month pilot. A month request needs its own exact query, finite
response estimate and acceptance criteria. Only after that should we price
333 historical months or claim any substantial extraction saving. If the
interface fails, retain the precise failure and do not brute-force endpoint,
authentication or spatial alternatives.

## Implementation and checks

- [Secure finite producer](../../scripts/qualify_nldas_giovanni_pilot.py)
- [Independent accounting/native auditor](../../scripts/audit_nldas_giovanni_pilot.py)
- [Offline tests](../../tests/python/test_nldas_giovanni_pilot.py)

Twenty-six offline tests passed before launch review. They include exact scope,
memory-only authorization, cookie/header redaction, finite wire charges,
redirect/rate-limit/compression/framing refusals, expired deadlines, private-file
permissions, token encoding, echoed-secret refusal, literal timestamps, missing
and duplicate values, actual retained NetCDF reference comparisons, altered
settlements and a complete three-request synthetic capture with independent
replay of all 28 native endpoints. A socket guard refuses live test requests.

```sh
python3 -m pytest -q tests/python/test_nldas_giovanni_pilot.py
```

The admitted prospective plan, authority and later execution records belong in:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  source_shared_release_20261210_r01/history/
    giovanni_pilot.plan.r02.json
    giovanni_pilot.authorization.r02.json
    giovanni_pilot_r01/
```

The exact authority is a root-review prerequisite. The plan itself performs no
scientific request. Earlier plan revision r01 was never launched and became
stale during prelaunch accounting/decimal hardening; preserve it as such.

## Actual execution and disposition

The root reviewed and admitted plan r02. The fixed three-request pilot completed
on December 10, 2026: **all three requests returned HTTP 200 and settled cleanly**.
The independent actual replay returned **PASS**, reproducing all 28 required
endpoint comparisons and summing the durable wire fragments independently.

| Request | Charged body bytes | Charged header bytes | Result |
|---|---:|---:|---|
| Private Earthdata authentication | 776 | 609 | Token used in memory; private response discarded |
| Hourly precipitation | 847 | 1,001 | 24/24 required endpoints present |
| Hourly soil | 787 | 1,001 | 19 hourly rows; all four required endpoints present |
| Total | 2,410 | 2,611 | Zero uncertain charges |

Both scientific CSVs explicitly report the expected products, quantity names,
`kg m-2` units, selected coordinates, 0.125-degree resolution, native missing
sentinel `-9999` and requested UTC endpoint ranges. The service returns hourly
values; its separate `mean` metadata field is not used to form the study's
daily quantities.

The maximum endpoint difference from the native NetCDF value is
`1.068115234375e-8` kg/m² for precipitation and `1.52587890625e-6` kg/m² for soil.
Every difference is consistent with rounding at the reported decimal resolution;
both variable assessments therefore retain
`CONSISTENT_WITH_ROUNDING_CONDITIONAL`. This is measured numerical compatibility,
not bit equality or proof of the service's rounding implementation. The soil
endpoint maximum corresponds to `1.52587890625e-8` as volumetric fraction under
the previously confirmed conversion.

The resulting precipitation sum is 7.5366 mm versus
7.53660003840923309326171875 mm in the retained native day: a difference of
`-3.840923309326171875e-8` mm. The four-endpoint soil mean is 0.24975 versus
0.2497499942779541015625: a difference of `5.7220458984375e-9` as volumetric
fraction. These measured discrepancies describe this wet day only.

The original day used 28 per-granule DAP GETs and retained 994,028 response-body
bytes. The two Giovanni scientific responses total 1,634 body bytes, a measured
99.84% reduction in scientific response bodies for this point/day comparison.
The requests return different representations: the original responses retain
native NetCDF metadata and a 3×3 neighborhood, while Giovanni returns point
decimals. This comparison excludes unmeasured original DAP headers and its
separate authentication transport; it is not a whole-history network or runtime
saving estimate. The new pilot's private-authentication and header costs remain
fully reported above.

The closed pilot directory retains 33,275 bytes, including the complete public
native gzips, request witnesses, receipt and independent report. The receipt is
17,371 bytes with SHA-256
`33e23854bd9bd2e472ed88dd28ce95486ca732d5f8ef246c1b1701b053b1792c`;
the independent report is 1,090 bytes with SHA-256
`17ea73aeb02ddd05a1adcf91be6b89b322aca8197e2daf0f37af94dde15b91d1`.
Its immutable prospective plan, authority and environment record are retained
beside the pilot directory and are additional preparation bytes.

**Conclusion at the close of the wet-day pilot:** the point time-series
interface worked for a complete wet-day diagnostic and required substantially
fewer source responses than 28 per-granule GETs. At that snapshot, full-month
throughput and regional-rule conformance had not been qualified. Both were
subsequently checked in the separately admitted
[regional-rule and January-month execution](nldas_regional_source_route_20261210.md).
Historical edition/publication, source adoption and complete-history acquisition
remain separate requirements. No model was fit and no article or reference
input was changed.

### Month experiment specified prospectively and subsequently completed

The following was the prospective month specification after the wet-day result.
The later fixed-rule assessment established its geographic relevance, and the
coordinator separately admitted and completed the experiment. Its measured
results and independent checks are in the execution linked above. The original
rule was to establish that relevance before launching, rather than proceed
solely because the first day succeeded.

If justified, retain the same endpoint, point and two IDs, with these exact
time ranges:

- Rainf: `2021-01-01T01:00:00/2021-02-01T00:00:00`, expecting 744 hourly values.
- Soil: `2021-01-01T06:00:00/2021-02-01T00:00:00`, expecting 739 hourly values;
  select the 124 stated daily endpoints across January's 31 target days.

Reuse the **56 existing native endpoints** from January 1–2: 48 precipitation
and eight soil records. Check every remaining timestamp, native missing
sentinel, source/field/units/point metadata and all 31 daily partitions. Compare
those 56 retained endpoint values independently using their exact NetCDF
identities and reported decimal resolutions; no new DAP reference request is
needed for that overlap. Do not extrapolate an unchanged edition from matching
two days.

The proposal allowed one fresh private authentication POST plus two science GETs, the same
16/64/64 KiB response-body ceilings and 16 KiB headers per request, at most
360 seconds, one worker, zero retries or alternative endpoints, and a new
separate 512 KiB retained packet. Those prospective bounds were subsequently
admitted and the actual month costs measured; the linked execution records both.
The old pilot and all spent requests remain immutable. Actual response length,
returned precision, completeness, runtime and service behavior must inform any
separate full-prefix proposal; completing this month did not admit 333 months.
