# Historical weather recipe: recommendation and decision

Date: 7 December 2026, America/Los_Angeles.

The best next candidate to qualify is **a fixed older NLDAS reference history,
followed by issued GEFS weather predictors from the beginning of an eligible
GEFSv12 interval**. This preserves the 1993 start and avoids relying on the
known revised late-2022 NLDAS period. It is a proposed reconstruction with
explicit conditions, not an adopted source or an assertion that original
publication has been recovered. No model fitting, source substitution or
article editing accompanies this recommendation.

Before adopting it, distinguish two questions: whether values can be retrieved
now, and whether their numerical information was available by each historical
study deadline. A later file format can reproduce earlier information; its
creation date alone neither proves nor disproves numerical equivalence.

## What the evidence resolves

| Route | Established evidence | Consequence |
|---|---|---|
| Current NLDAS NetCDF archive | Current CMR metadata identifies FORA and NOAH granules for 1993-01-01 and 2021-01-19, with advertised Earthdata Cloud and OPeNDAP services. | A plausible present retrieval route exists. Catalog entries and advertised services alone do not establish successful point extraction or the original numerical edition. |
| Original NASA NLDAS GRIB-1 archive | NASA's dated announcement says v002 updates ended in August 2024 and the public archive would be removed on 1 November 2024. [GES DISC announcement](https://forum.earthdata.nasa.gov/viewtopic.php?t=5831). | A new ordinary v002 download is not a reliable route to the missing original late-2022 editions. Removal from public access does not prove that internal or third-party copies are lost. |
| NOAA NLDAS operational GRIB-2 archive | NASA identifies `ftp://ldas.ncep.noaa.gov/nldas2/nco_nldas/` as an archive of operational NCEP products. [NASA NLDAS news](https://ldas.gsfc.nasa.gov/nldas/nldas-news). NOAA also advertises historical and near-real-time holdings on its [NLDAS homepage](https://www.emc.ncep.noaa.gov/mmb/nldas/). | Anonymous access works, but the advertised `nco_nldas` directory returns FTP 550. The bounded parent listing supplies no clearly original operational-archive path; original 2022 recovery remains unresolved. |
| NCEP's current operational directory | The [NCO inventory](https://www.nco.ncep.noaa.gov/pmb/products/nldas/) points to NOMADS and documents FORA and NOAH products. | The rotating current directory and the separately advertised historical EMC archive are different services. A recent-only listing is not proof that all historical holdings are gone. |
| NLDAS after July 2022 | NASA confirms reprocessing of all collections for 2022-08-01–2024-03-01, distributed in June 2024. [NASA revision notice](https://ldas.gsfc.nasa.gov/nldas/news/nldas-2-data-re-processed-2022-08-01-2024-03-01). | Those present values cannot be presented as the original late-2022 operational edition without recovering or qualifying an earlier numerical copy. This applies to precipitation as well as soil. |

The public NASA removal notice and an unsuccessful HTTPS attempt at an old
FTP hostname did not establish that the NOAA FTP service was unavailable.
The subsequent bounded FTP check resolved that ambiguity: anonymous login and
entry to `/nldas2/` succeed, but its complete `NLST` response lists only
`rerun_2024`, `control_2dvar`, `phase1_ctrl_2dvar` and `ghcnDA_hr5NoahMP`.
None is a clearly identified original operational archive or README. No child
directory was followed. In particular, the label `rerun_2024` cannot be
presented as an original 2022 release.

The exact listing capture is
`historical_inputs_qualification_20261207_r01/noaa_legacy_ftp_parent/`, beneath
the runtime root below. Its one-off script was frozen before execution and
uses bounded socket reads: at most 64 KiB for the listing and 16 KiB for all
control replies. Actual receipt counts are **64 listing bytes plus 1,124
control-reply bytes, 1,188 bytes total**. It records successful anonymous
login, complete transfer, timestamps, commands and hashes. No credential
files were read, no grids were retrieved and no provider was contacted.
This does not prove that internal, relocated or external original copies are
lost; it establishes that the advertised route did not recover them.

## Later containers and earlier information

The retained granule-discovery capture is
`historical_inputs_qualification_20261207_r01/granule_discovery/`, beneath
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`. Its receipt records
exact requests, bodies and identities. The sampled FORA metadata has April
2021 update dates; NOAH has June 2021 dates, including the 1993 samples.
These metadata dates cannot certify NetCDF availability at the January 2021
origin, nor establish that the underlying 1993 information was new in 2021.

The independent `service_clock_probe/` capture requested the four advertised
granules' `.dmr.xml` metadata, without supplying credentials or following
redirects. All four returned HTTP 302 to `/login/urs`. This is an authentication
prerequisite on a current advertised service, distinct from the retired legacy
GDS route. Actual variables, time coordinates, selected grid cell and point
values have not yet been decoded from those granules. The next access step
requires the user's authorized Earthdata account through a credential-safe
client; an anonymous metadata retry will not supply that qualification.

NASA's [December 2022 product presentation](https://ntrs.nasa.gov/api/citations/20220018556/downloads/AGU2022_HDISC.pdf)
describes NetCDF as conversion of the corresponding GRIB data, with specific
Mosaic flux sign exceptions. Our candidate FORA precipitation and NOAH soil
water are not those exceptions. This supports investigating a numerically
equivalent reconstruction from later containers, rather than requiring the
same file bytes. It does not establish that every present granule escaped
all later corrections. The known 2024 rerun must be excluded or separately
resolved, and older archive stability must be stated as an assumption unless
independently verified.

Use three explicit evidence classes:

1. **Recovered earlier edition:** retained numerical data and publication
   evidence establish the edition available by the study deadline.
2. **Documented equivalent reconstruction:** a later container represents
   earlier information under a recorded conversion, with the relevant
   variables, correction history and remaining stability assumptions stated.
3. **Current retrospective product:** original equivalence is unestablished.
   This may support a differently defined retrospective study, but does not
   satisfy the accepted publication reconstruction rule merely because its
   target dates precede the study origin.

Do not collapse classes 2 and 3 into a claim that current files were available
unchanged at every origin. The user's selected rule remains in force.

## The candidate worth qualifying first

Keep one fixed representation rule across origins. The proposed components
are:

| Interval | Proposed candidate | Qualification before adoption |
|---|---|---|
| 1993 through a fixed pre-GEFSv12 boundary | NLDAS FORA total precipitation and NOAH total water in 0–10 cm soil | Record original availability or documented equivalent reconstruction; retain hourly definitions and the known 2012 precipitation-method change. |
| Subsequent historical days through T | A common issued GEFSv12 predictor recipe with a specified issue-to-target lead | Establish all-member coverage, source version, publication evidence and numerical compatibility with the older reference. Preserve actual issued values. |
| Forecast days T+1–T+28 | The accepted previous-day 00 UTC GEFS candidate | Complete the [prior-cycle qualification](gefs_prior_cycle_qualification_20261207.md). Sparse successful probes do not qualify the full 31-member series. |

The boundary should follow the scientific source-version rule, fixed before
performance comparisons. It should not vary according to which source gives
better hydrological scores. A natural first boundary to examine follows the
first fully qualified GEFSv12 00 UTC issue after the September 2020 upgrade.
If historical day d uses issue d−2, the first possible such target is
2020-09-26, from the 2020-09-24 issue; this is a date-mapping candidate,
not a verified coverage claim.

That historical lead rule deserves a deliberate choice. The accepted future
first target uses T−1 initialization for day T+1, with endpoints
54, 60, 66 and 72 hours. Using initialization d−2 for historical day d
would mirror that first-target construction. Using f6–24 or f30–48 would be a
different historical predictor. Do not switch among them without recording
the interpretation. Later forecast days still have longer leads and different
errors; equal model names do not eliminate that difference.

This fixed boundary avoids the uncertain publication latency of recent NLDAS
and the known August 2022 rerun period. It also changes the historical
predictor source around 2020. That discontinuity must be examined, not hidden
by z-scoring. The direct regression and transfer effects both depend on its
magnitude and persistence.

Use existing eligible overlap first to compare physical units, UTC intervals,
soil depth, cell support, precipitation events and soil wetting/drying. A
simple GEFS-to-reference relationship is a candidate only if the earlier
data support it. Historical GEFSv12 reforecasts can extend the overlap beyond
the few months before January 2021, subject to their release qualification
and distinct member counts and initial conditions. Do not force forecast
means to have the variance of realized weather or estimate an early mapping
from later assessment data. The
[compatibility report](historical_forecast_source_recommendation.md)
sets out these distinctions.

## Why the alternatives are less attractive now

**Original NLDAS close to each origin, with only a short recent GEFS bridge,**
would be preferable if the independent NOAA archive supplies the original
editions. It uses more of one historical reference, but requires actual
publication endpoints and unresolved late-2022 recovery. A universal
“T minus four days” rule is an approximation to a documented typical latency,
not a verified historical release schedule.

**Retaining PRISM and ERA5-Land for old history, followed by GEFS,** changes
fewer familiar product names but leaves greater physical and temporal
alignment work. PRISM daily amounts represent a 12 UTC ending day, while the
forecast targets are UTC calendar days; daily totals cannot be converted
exactly between these intervals by renaming dates. ERA5-Land's shallow layer
is 0–7 cm and historically had a substantial publication delay. Recovering
recent soil by inserting GEFS over a long rolling gap still requires an
explicit source relationship. The
[publication recovery report](historical_publication_recovery.md)
records the release and retrieval limits. Current PRISM/ERA5-Land values are
not an automatic as-of solution.

**Current finalized NLDAS throughout all origins** would be easiest to
retrieve, but would change the accepted study definition if original
equivalence is not established. It should not be silently adopted to remove
the source qualification difficulty. Changing to another forecast provider
would require a larger comparison and has no demonstrated benefit here.

## The one decision to take next

Recommend **qualifying the fixed older-reference plus issued-GEFS candidate
as the primary practical option**. The bounded check of the advertised NOAA
original archive has not recovered an eligible earlier copy, so additional
retries at that obsolete path are not the next useful action. Neither
qualification nor a point sample adopts the recipe. Before common source
release, obtain agreement on whether
documented equivalent reconstruction, with an explicit older-archive
stability assumption, is acceptable if original copies cannot be recovered.
If exact recovery is required instead, keep the affected input release
unqualified; do not substitute current revisions under the existing label.

The useful next deliverable is a small physical comparison and evidence table,
not hydrological refitting: one old NLDAS point window, early GEFSv12 overlap,
the three calibration-origin windows, and the proposed fixed boundary. Record
the source IDs, issue/valid times, member counts, unit conversion, edition
class and unavailable dates. If access or publication evidence fails, report
that specific failure. No claims of numerical equivalence or small model
impact can be made before those values are inspected.

This investigation used primary-source browsing, retained local captures and
one newly authorized anonymous FTP parent listing. It made **zero additional
direct-HTTP requests** and retained the separate **1,188-byte FTP receipt**;
it downloaded no model grids, read no credential files and contacted no
providers. Gauge and discharge publication qualification remains separate from
this weather choice.
