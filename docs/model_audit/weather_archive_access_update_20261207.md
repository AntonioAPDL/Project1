# Weather archive access: bounded update

Date: 7 December 2026, America/Los_Angeles.

Subsequent decision: the user accepted development and qualification of the
previous day's 00 UTC GEFS candidate. See the [execution record](calibration_next_stage_execution_20261207.md)
and [candidate report](gefs_prior_cycle_qualification_20261207.md). Existing
same-day means remain immutable evidence; they are not automatically approved
inputs for the new candidate. No historical weather provider has been selected.

This update advances the source investigation in
[the compatibility recommendation](historical_forecast_source_recommendation.md)
and [publication recovery](historical_publication_recovery.md). It selects no
weather source, changes no bundles or article text, and starts no fits. The
study retains a 1993 history start, issue-day information through 23:59 UTC,
and first forecast target T+1. Metadata inspected now establishes present
access; historical availability requires separate evidence.

## Priority: extended-range GEFS production can cross the information cutoff

The dated NWS [Service Change Notice 20-75, Sections E-2 and E-3](https://www.weather.gov/media/notification/pdf2/scn20-75gefs_v12_changes.pdf)
provides a material scheduling constraint. Issued on 20 August 2020 for the
September 2020 upgrade, it states that the 00 UTC extended-range forecasts run
in four groups outside the primary production window. Files for leads
390–840 hours can be generated up to 21 hours after the 384-hour products.
Thus a nominal 00 UTC initialization is insufficient evidence that every
member at leads beyond 384 hours was available by 23:59 UTC that day. With
targets beginning on T+1, map these lead hours to target dates explicitly;
forecast-lead days and numbered study targets have different starting points.

The [parallel local audit](source_qualification_local_inventory_20261207.md)
reports next-day object timestamps for one extended member group at all three
sample origins. That observation is consistent with
the official schedule, although an archive timestamp alone does not establish
the precise original dissemination time. Resolve this before approving the
input recipe: record field/member completion evidence and distinguish
initialization, production and dissemination times. A later information cutoff,
an earlier-issued forecast, or a different prespecified member set would each
change the study specification. None is selected here. Do not silently change
the agreed clock or average only whichever members happen to pass it.

## Findings that change the retrieval plan

| Question | Evidence established | Remaining qualification |
|---|---|---|
| Does a GEFSv12 1993 reforecast exist in the scientific archive? | The authors document a full 1989–2019 archive on NOAA HPSS, with a different initialization system for 1989–1999. Selected public fields cover Phase 2, 2000–2019. [NOAA-hosted primary manuscript, Sections 2–3](https://www.emc.ncep.noaa.gov/gmb/wd20hg/Guan_GEFSv12_refcst_revision.pdf). | Current institutional access, retained Phase-1 files, and an eligible release for the early study origins remain unresolved. Public Phase-2 access does not supply 1993–1999. |
| Is the NCEI archive a continuous operational source after 2020? | NCEI explicitly says its own archive ends in September 2020; the 2017–present service it links is NODD/AWS, which it distinguishes from official archival holdings. [NCEI GEFS product page](https://www.ncei.noaa.gov/products/weather-climate-models/global-ensemble-forecast). | Check exact NODD objects and fields. The page retains a legacy 21-member, 16-day table; that table cannot qualify the required 31-member, 28-day predictor. |
| Does the public reforecast tree cover calendar 2020? | The documented public period is 2000–2019. A bounded present-day listing under its `2020/` prefix returns a child named `2010070100/`. | A nonempty directory labelled 2020 is not evidence of 2020 initialization coverage. Check GRIB initialization and valid time, not parent directory alone. |
| Is NLDAS a plausible 1993-start reference? | NASA documents a 1979-onward hourly record and operational production with approximately four days of latency. [NLDAS project description](https://ldas.gsfc.nasa.gov/nldas/). | Recover the editions available at each origin and determine its actual recent endpoint. A generic latency does not establish the last available hour on a particular issue day. |
| Can a current NLDAS download reproduce late-2022 releases? | NASA says all collections for 2022-08-01–2024-03-01 were reprocessed, including GRIB and NetCDF, with revised data available on 7 June 2024. [NASA revision notice](https://ldas.gsfc.nasa.gov/nldas/news/nldas-2-data-re-processed-2022-08-01-2024-03-01). | Original late-2022 editions remain unqualified. Do not treat the reprocessed files as the original operational values, even if their site-level difference might be small. |
| Is long NLDAS precipitation homogeneous by construction? | Its precipitation interpolation changed on 1 January 2012, with documented effects in western mountains and coastal areas. [NASA forcing description](https://ldas.gsfc.nasa.gov/nldas/v2/forcing). | Assess the study point around the change. A common product name does not remove a known construction change. |

The GEFS primary manuscript also describes corrections to the first Phase-2
accumulation periods because integration began at 03 UTC despite the nominal
00 UTC issue label. This matters if reforecasts are used for historical daily
precipitation. Inspect the actual accumulation metadata and corrected edition;
do not simply borrow the operational six-hour recipe. The two reforecast
phases also differ in initialization and soil classification. These are
compatibility questions even if Phase-1 access becomes possible.

## Present access checks and their limits

Only small S3 `ListObjectsV2` XML responses were requested for this update;
no model grids were transferred. The preliminary requests with year prefixes
at the bucket root returned no objects because the actual tree begins
`GEFSv12/reforecast/`. Those root-year requests are not absence evidence.
The corrected-prefix observations were:

| Bounded query | Observed response |
|---|---|
| `GEFSv12/reforecast/1993/`, delimiter `/`, maximum five keys | HTTP 200; zero keys; not truncated. This establishes no objects under that exact public prefix now. |
| `GEFSv12/reforecast/2020/`, delimiter `/`, maximum five keys | HTTP 200; one child, `GEFSv12/reforecast/2020/2010070100/`; not truncated. |
| `GEFSv12/reforecast/2000/2000010100/c00/`, maximum five keys | HTTP 200; truncated listing includes a precipitation GRIB object dated 2020-06-25 and its index dated 2021-02-17. |
| Operational `gefs.20200123/00/` and `gefs.20200922/00/`, maximum two keys each | HTTP 200; truncated listings contain older-layout analysis GRIB objects with 2020 object timestamps. |
| Operational `gefs.20200924/00/`, maximum two keys | HTTP 200; truncated listing contains the newer `atmos/` layout. The returned first keys are BUFR products, so this alone does not verify precipitation or soil fields. |

The reforecast bucket is
[`noaa-gefs-retrospective`](https://noaa-gefs-retrospective.s3.amazonaws.com/),
and the operational bucket is
[`noaa-gefs-pds`](https://noaa-gefs-pds.s3.amazonaws.com/).
Queries use `?list-type=2&prefix=...&max-keys=...`, with `/` encoded as `%2F`.
The corrected 1993 and 2020 requests returned 299 and 384 bytes, respectively;
the 2000 sample returned 1,891 bytes. These observations are reproducible
present-day probes, not an independently retained raw-response receipt.
The [stage evidence index](source_readiness_next_stage_20261207.json) now links
an independent durable capture of the corrected 1993/2020 listings and official
documents, with exact URLs, timestamps, response hashes and bodies. The other
small in-memory queries above remain supplemental observations rather than
independently retained receipts.

The different GRIB/index timestamps matter: a subsequently generated index
does not prove that its underlying data were unavailable earlier. Conversely,
an old object timestamp does not by itself certify unchanged values or public
access throughout the intervening period. Prefer dated release documentation
and a recorded object identity together. An empty current
[EMC public directory](https://ftp.emc.ncep.noaa.gov/GEFSv12/reforecast/)
does not establish loss of HPSS or other institutional copies.

## Field definitions to fix before a point comparison

For NLDAS, the precipitation candidate should be **FORA `Rainf`**, whose
definition is total precipitation accumulated over the previous hour. In the
NOAH output, `Rainf` instead denotes liquid rainfall and `Snowf` is separate.
NOAH `SoilM_0_10cm` is total layer soil-water mass per area; `SMLiq_0_10cm`
is liquid water and is a different variable. For a uniform 0–10 cm layer,
divide kg/m² by 100 to obtain m³/m³. Preserve the source mass values too.
NASA's [README, Tables 3, 6 and 8](https://hydro1.gesdisc.eosdis.nasa.gov/data/NLDAS/NLDAS2_README.pdf)
documents these distinctions and hourly time conventions. Its revision history
begins in 2020 and includes later changes; neither that history nor a directory
modification date certifies a particular early-2021 data edition.

Use the agreed UTC daily precipitation interval with exactly 24 backward
hourly increments. Treat soil as instantaneous, and compare both a full hourly
mean and the four six-hour endpoint samples before choosing its historical
daily representation. The latter matches the existing forecast sampling
convention more closely in time; numerical equivalence remains untested.
Check land masks, nearest-cell coordinates, total versus liquid water, and
unusual bounds in the native metadata. A shared 0–10 cm label does not make
different soil parameterizations equivalent.

GEFS reforecasts provide precipitation and 0–10 cm soil, but differ from the
operational ensemble in size, cadence and grid by lead. The
[NOAA storage specification](https://noaa-gefs-retrospective.s3.amazonaws.com/Description_of_reforecast_data.pdf)
describes five daily members, eleven for weekly extended runs, 0.25-degree
output through day ten and 0.5 degrees thereafter. Preserve member and grid
identities. A small control-member retrieval tests access and extraction; it
does not reproduce or validate the operational 31-member mean.

## Source-by-origin interpretation

| Calibration origin | GEFS future path | Long-history/recent-history qualification |
|---|---|---|
| 2021-01-23 | Preserve the existing issued GEFSv12 means and their extraction evidence. | Demonstrate that any reforecast edition used for calibration was accessible by this origin. Document the NLDAS edition and actual latest available hour if NLDAS is retained as a candidate. |
| 2021-06-07 | Same forecast family; independently check the particular issue and required fields. | Do not infer archive completeness from the January result or infer first release from the current June-2021 directory timestamps. |
| 2021-10-20 | Same forecast family; preserve native evidence. | Qualify the same candidate definitions and publication rule. Later metadata can improve documentation, but cannot manufacture earlier releases. |

The first-source decision remains unresolved for **all three** origins.
No single verified route yet supplies an eligible and compatible 1993-to-T
precipitation/soil history, its recent dates and the issued forecast paths.
This is a source qualification status, not a model-performance result.

## Recommended next small retrieval

1. **Complete durable metadata capture first.** Include the correct GEFS
   prefixes, the official documents above, and exact candidate NLDAS
   collections. Separate present access, edition identity and historical
   publication evidence in the receipt. An access failure remains unresolved;
   it does not justify silently choosing another product.
2. **Reuse existing issued GEFS caches.** Determine whether native sample
   fields already cover the three calibration origins. Do not download again
   merely to change their directory layout.
3. **Test one point, a few dates and two fields.** For the practical long-record
   route, attempt authorized NLDAS subsetting of FORA precipitation and NOAH
   top-layer total water for two complete UTC days near each of the three
   origins, plus one 1993 sample day. Preserve the source hours. If the service
   requires credentials, report the access requirement without exposing
   credentials or treating present access as publication proof.
4. **Inspect the 2020 bridge separately.** Use metadata or available native
   caches for an early-2020 date and dates immediately before/after the
   September GEFS upgrade. Earlier issued GEFS is a different model version;
   it cannot close the v12 reforecast gap without an explicit compatibility
   rule. Continue the bounded Phase-1 access search, but do not make all other
   feasibility work depend on recovering a restricted institutional archive.
5. **Keep the original 100 MB ceiling and at most two retrieval workers.**
   Count all response bytes and stop before a full-grid request exceeds the
   remaining allowance. Prefer server subsets or validated GRIB byte ranges.
   An index is sufficient for discovering messages; selected native messages
   are required to verify actual values and extraction. Do not broaden to a
   multiyear point series until this small sample succeeds and its edition
   limitations are recorded.
6. **Bring a concrete source recipe back for agreement.** The feasible sample
   must report coordinates, physical definitions, UTC intervals, unit
   conversion, original-edition evidence, missing recent dates and any
   proposed bridge. Only then choose the history/forecast representation and
   qualify features and missing-covariate handling across all nine variants.

NLDAS point feasibility is the most useful immediate parallel investigation
because its long record and hourly fields are publicly documented. This is
an ordering of investigation, not selection of NLDAS. Its latency and revised
late-2022 period remain material conditions. If neither the GEFS-compatible
route nor an eligible reference-plus-GEFS route can satisfy them, a separate
comparison may consider CFSR/CFSv2: NOAA lists historical reanalysis and
reforecasts, plus operational analyses and forecasts since April 2011 on its
[CFS product page](https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system).
That is a larger change in source specification, requiring separate field,
availability and compatibility qualification; it is not an automatic fallback.

This stage does not require hydrological model fitting. Parameter selection,
full-history timing pilots and replacement fits remain subsequent decisions.

## Addendum: present NLDAS point-access prerequisite

The legacy GDS/OPeNDAP aggregate route is **retired**, rather than merely
waiting for authentication. Anonymous requests to these four metadata URLs
returned HTTP 410 and the same NASA retirement notice:

```
https://hydro1.gesdisc.eosdis.nasa.gov/dods/NLDAS_FORA0125_H.002.dds
https://hydro1.gesdisc.eosdis.nasa.gov/dods/NLDAS_NOAH0125_H.002.dds
https://hydro1.gesdisc.eosdis.nasa.gov/dods/NLDAS_FORA0125_H.2.0.dds
https://hydro1.gesdisc.eosdis.nasa.gov/dods/NLDAS_NOAH0125_H.2.0.dds
```

The notice directs users toward Earthdata Cloud HTTPS and subsetting services.
Each response was 3,777 bytes, SHA-256
`35f4e52ead61839d3952213ae32c7c16d23a802b55d065744fe0e63b02303844`.
These four preliminary responses were inspected in memory, not retained as a
raw-response receipt; their known total is 15,108 bytes. The independent
`source_readiness_nldas_access_20261207_r02` capture now retains all four error
documents and identities, as linked from the stage evidence index. Do not recommend
installing a different client or providing credentials to revive this retired
service.

Anonymous current CMR collection discovery distinguishes the old and new
collection versions:

| Query | Preliminary result |
|---|---|
| `short_name=NLDAS_FORA0125_H`, `version=002` | HTTP 200; no collection entries. |
| `short_name=NLDAS_NOAH0125_H`, `version=002` | HTTP 200; no collection entries. |
| `short_name=NLDAS_FORA0125_H`, `version=2.0` | Collection `C2033151148-GES_DISC`. |
| `short_name=NLDAS_NOAH0125_H`, `version=2.0` | Collection `C2069246977-GES_DISC`. |

The endpoint is `https://cmr.earthdata.nasa.gov/search/collections.json`, with
the listed parameters and `page_size=2`. Four preliminary responses totalled
26,431 bytes; these were inspected in memory. The independent
`source_readiness_nldas_discovery_20261207_r01` capture now retains all four
responses, also totalling 26,431 bytes. The two successful collection records link the official
[FORA virtual directory](https://cmr.earthdata.nasa.gov/virtual-directory/collections/C2033151148-GES_DISC)
and [NOAH virtual directory](https://cmr.earthdata.nasa.gov/virtual-directory/collections/C2069246977-GES_DISC),
Earthdata Search, and the current data-access tool. The missing `002` catalog
entries establish only that these precise queries return none now; they do
not prove destruction of every old release.

Public metadata discovery needs no account. NASA's
[NLDAS access FAQ](https://ldas.gsfc.nasa.gov/faq/nldas)
states that data access requires Earthdata Login registration and authorization
of the GES DISC data-access application. No credentials were read or supplied
in this investigation. Discovery of a collection and its physical variable
definition does not qualify an authenticated point-subsetting endpoint.

Before any point download, resolve an exact 1993 granule and an exact 2021
granule from each current collection, inspect their published service links,
and test only their advertised metadata endpoint anonymously. Record whether
it returns metadata, an authentication challenge, a redirect or a retirement
notice. If authentication is required, the next prerequisite is access through
the user's authorized Earthdata account; credentials must not be pasted into
the repository or logs. Current granule access still would not establish that
the same numerical edition existed at the historical study origin.

No working replacement `.dds` route, 1993/2021 point values, exact source cell,
or authenticated subset has yet been qualified. Retain the candidate field
definitions above, but do not claim the proposed point extraction is ready to
run through the retired GDS aggregate.
