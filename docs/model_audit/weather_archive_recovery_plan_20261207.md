# Historical weather recovery and forecast preparation

Date: 7 December 2026, America/Los_Angeles.
Baseline: `746c5e840ebcb623b504ed2d143fefd854973f3c`.

Complete three independent preparation tasks: investigate preserved NLDAS
editions, qualify an archived ERA5 alternative, and prepare the revised GEFS
forecasts. NASA's outstanding recovery request is one possible source of
original files; its response is not a prerequisite for the other tasks.

This plan refines stages 2 and 3 of the
[weather comparison through refitting plan](weather_comparison_to_refit_plan_20261207.md).
The [execution report](weather_archive_recovery_execution_20261207.md) records
what actually completed. Scientific source adoption, numerical specification,
model fitting and replacement of article results remain separate decisions.

## Starting position

| Item | Established result | Consequence for this stage |
|---|---|---|
| Earlier inputs | All 51 registered cutoff views exist, with a common 1993 start | Preserve them; distinguish their earlier weather definition from the new preparation |
| Revised GEFS weather | Complete object inventories for three cutoffs and two complete individual daily examples | A complete revised 28-day cutoff path is still required |
| Current NLDAS | Four daily physical comparisons and native extraction checks | Diagnostic reference; the owner requires recovered original older editions |
| Original copies | Institutional precipitation copies and isolated original-format samples were found | Neither establishes a complete precipitation and soil history |
| ERA5 | NCAR lists historical soil files archived before January 2021 | Examine the complete relevant inventory and replacement history before selecting it |
| Model fitting | No new hydrological campaign is running | Source preparation can proceed without competing with a study fit |

The six local user files, earlier catalogue and its 51 manifests are protected.
The article remains at `3ca87006fd8b31b4f98fa03fbd5794e46537c99d`.
Existing reference fits are neither deleted nor replaced.

## Settled scope and unresolved choices

Keep the common start at **1993-01-01**, study cutoff at **T 23:59 UTC**, and
forecast targets at **T+1 through T+28**. Revised GEFS uses the **T−1 00 UTC**
issue and physical-scale arithmetic means of all **31 members**. The
direct-regression-plus-transfer specification for all nine variants remains
unchanged by this source investigation.

For older NLDAS the accepted policy remains **recovered original numerical
editions only**. An identified extraction from such an edition may qualify;
a general assumption that current archive values are unchanged does not.
Locating another source does not constitute approval to use it.

Historical edition availability is evaluated at the **2021–2022 study cutoffs**.
We do not need a product that existed in 1993. A complete older historical
segment available before the first cutoff, **2021-01-23**, can be shared by
all later cutoffs.

The candidate historical boundary is 2020-09-25, followed by GEFS target days
from 2020-09-26. The candidate historical issue rule uses d−2 at 00 UTC for
target day d. Both remain unadopted. Changing that boundary, spatial support,
soil definition or historical source needs a documented scientific decision.
Lambda, discounts, prior scales, c, epsilon and the selection procedure remain
for their later discussion.

## Stage 1 Preserve references and prepare the request list

Recheck the existing protected-reference identities and the article working
copy. Record the baseline revision, Python environments, free space and active
study workers. Keep every new response, decoded sample and receipt outside
the reference input and article directories.

Prepare the complete request lists before network execution. Each capture
must retain its executed source and configuration, exact URLs, request times,
HTTP outcomes, body accounting and output hashes. Incomplete requests remain
visible. A failed or truncated metadata response is not evidence that its
underlying weather data are absent.

The shared coverage register must keep precipitation and soil separate. Record
source family, numerical edition, dates, archived/publication dates, grid or
watershed support, soil layer, units, calendar, daily interval, transformations
and qualification status. Separate these three results:

1. Required objects are listed in an archive.
2. Required numerical values were completely retrieved and checked.
3. The source and information policy were approved for model inputs.

## Stage 2 Investigate original NLDAS copies

Limit public recovery to two focused passes through the concrete leads below.
Approximately two to four hours of investigation is an effort allowance, not a
promise that a complete archive can be recovered. A further pass needs a new
specific lead. Additional institutional messages require explicit authorization.

| Lead | Initial check | Acceptance limit |
|---|---|---|
| [Boise State samples](https://github.com/LEAF-BoiseState/RegridNLDAS_Data) | Recover two forcing GRIBs and their NASA metadata at the historical 2017 commit; compare size, POSIX `cksum` and git object identity | Two precipitation samples cannot establish continuous coverage or Noah soil moisture |
| [NCAR NLDAS forcing](https://svn-ccsm-inputdata.cgd.ucar.edu/trunk/inputdata/atm/datm7/atm_forcing.datm7.NLDAS2.0.125d.v1/) | Check 2019 provenance, file dates and a bounded header | Reformatted 1980–2018 forcing; its noleap calendar omits leap days, and no Noah soil history is supplied |
| [USGS source collection](https://www.sciencebase.gov/catalog/item/62fa7a89d34e25bd092879cc?format=json) | Identify upstream files and processing provenance | Published daily watershed averages with a different day boundary cannot replace native point-level UTC inputs |
| [NOAA archive](https://ftp.emc.ncep.noaa.gov/nldas2/) | Inspect only specific preserved or relocated original holdings | A legacy download recipe or an experimental rerun does not establish original files |

Prioritize missing original **Noah soil moisture**. Precipitation-only progress
does not complete the required source pair. Check native variables, coordinates,
units, time bounds and masks in any recovered sample. A checksum establishes
file identity; it does not independently establish the scientific meaning of
a field or historical publication.

Never relabel a noleap calendar to reconstruct February 29, interpolate omitted
values and call them original, or treat a changed container as a changed
numerical edition without examining its provenance.

## Stage 3 Qualify archived ERA5 as an alternative

Investigate **ERA5 in NCAR GDEX d633000** first. This refines the earlier
ERA5-Land recommendation because NCAR supplies a concrete per-file dated
archive. ERA5 and ERA5-Land remain distinct products.

The [1993 surface inventory](https://gdex.ucar.edu/datasets/d633000/filelist/199329/?fl=glade)
lists January soil files archived in July 2019; the
[2020 inventory](https://gdex.ucar.edu/datasets/d633000/filelist/202029/?fl=glade)
lists September soil files archived in December 2020. These dates precede the
first cutoff. They do not prove that today's file bytes preserve the archived
edition. Review NCAR's
[replacement notice](https://gdex.ucar.edu/news/data-corruption-of-206-ncar-rda-era5-grids/)
against the exact variables and periods.

Inventory monthly surface-analysis soil fields `swvl1` and `swvl2`, and
surface-forecast **mean total precipitation rate** `mtpr`, from January 1993
through the candidate September 2020 boundary. Annual inventory groups are
`<year>29` and `<year>37`. Initial searches for accumulated `tp` in group 35
did not recover the intended field; a bounded native listing identified
`235_055_mtpr` in group 37 instead. This is a documented refinement of the
request plan, not an adopted precipitation conversion. Native units, rate
intervals and daily integration remain to be qualified. Include the preceding
December 1992 precipitation partition
as boundary metadata: its native valid times may be needed to construct the
first UTC day in January 1993. This carry-in does not change the model's 1993
start. Retain annual-page identities and derive monthly coverage;
exclude later months from the proposed prefix even when the page lists them.

First qualify a small complete listing and its parser. Prefer a public filtered
listing when supported. If a page reaches a response limit, record it as
incomplete and revise the request method within the package limits; do not
silently accept its visible first rows as a full inventory. Check pagination,
duplicates, unexpected variables, timestamps and archive dates.

Before acquiring long numerical series, establish an efficient point or small
region subset route and confirm its metadata against the native product.
Do not download global monthly files to obtain one point without a separately
reviewed reason and budget. Authentication, if actually needed, must remain
private; no credential contents belong in output or git.

ERA5's first soil layer represents **0–7 cm**, whereas the current GEFS and
NLDAS quantities represent **0–10 cm**. A depth-weighted combination with the
7–28 cm layer requires a vertical-profile assumption. No exact conversion,
source substitution or numerical equivalence is inferred from equal units.
ERA5-Land remains a further candidate if its archive evidence is stronger;
its five-day preliminary service did not exist during most study cutoffs.

## Stage 4 Prepare revised GEFS forecasts independently

Inventory all 51 registered previous-day issue cycles. Reuse earlier inventories
only when their source, request scope and retained identities match the new
plan. Use shared listings rather than a separate metadata request for every
native field. Report absent files and timing evidence separately.

Then retrieve **one** complete pilot for study origin **2021-01-23**, issue
**2021-01-22 00 UTC**, and target days **2021-01-24 through 2021-02-20**.
Its final target interval ends at 2021-02-21 00 UTC, lead 720 hours.

The pilot needs 112 six-hour endpoints, 54 through 720 hours, for each of
31 members: **3,472 native objects and 6,944 selected field records**. For
each member, sum four disjoint precipitation amounts per UTC day and average
four right-endpoint soil states; average the resulting daily quantities across
all 31 members. Retain source and member completeness checks before emitting
any complete daily path.

Reject shifted intervals, different issues, wrong grid cells or soil depths,
missing/duplicate members, nonphysical values and incompatible units. Verify
native metadata in addition to index labels. Archive modification timestamps
and proof of first dissemination remain separate evidence.

Preserve completed work through verified caching and resumable receipts.
Reusing a cached object requires its identity and declared field scope, not
merely a matching filename. Resume must preserve prior byte charges and
failures. Different forecast issues with overlapping target dates remain
different objects.

The initial pilot measured substantial connection setup overhead. A separately
recorded transport amendment reuses one HTTP connection pool while retaining
the frozen extraction code, request allowlist, identity/range checks and byte
accounting. It disables automatic retries, redirects and content decoding.
Completed objects are revalidated and reused; the amendment does not change
the numerical extraction or aggregation. Preserve the initial receipt and
both transport implementations so the optimization can be reviewed.

An index can be regenerated after the study cutoff even when its corresponding
GRIB object predates it. Keep both timestamps and flag the index for review;
do not classify the numerical forecast as unavailable solely from the index
timestamp. Neither timestamp alone proves first dissemination.

The first pilot measures elapsed time, source transfer, retained data, failures
and replay cost. Full extraction for the remaining 50 cutoffs requires a later
budget decision. The rough 35 GB full-study transfer estimate is not an
approved retrieval campaign or a measured completion time.

## Package resources and monitoring

The owner explicitly approved the first bounded preparation package: all-51
GEFS inventories, older ERA5 precipitation/soil inventories, and the single
January 23 pilot. The receipt records the exact question and answer.

| Resource | Approved package limit | Internal allocation |
|---|---:|---|
| Source-response bodies | 1,500,000,000 bytes | GEFS listings 200 MB; GEFS pilot 1,000 MB; ERA5 metadata including discovery 200 MB; NLDAS recovery 5 MB |
| Download workers | At most 2 | Independent metadata collectors may each use one; the pilot uses one after those collectors finish |
| Retained output | At most 2 GiB | Raw evidence, compact numerical values and receipts together |
| Free-space reserve | At least 20 GiB | Check before and during retrieval |

Count failures, partial reads and retries. Keep conservative charges where
consumed bytes cannot be measured. The new package's preliminary discovery
requests count toward its allocations. Earlier stages' known 74,299,500 bytes
remain separately reported, without being erased or silently recharged.
Authentication, transport overhead and public research-tool traffic are outside
the defined direct source-body accounting and must be named as exclusions.

Write durable progress after bounded units of work. Report completed origins,
field/member counts, failed requests, bytes, retained storage and last progress
time. Stop at any limit and keep the incomplete receipt. Give a measured ETA
only after sufficient pilot progress, in California time; do not start a
background continuation or additional origin after the approved pilot.

## Stage 5 Decide compatibility and the historical recipe

Review candidate values before standardization or feature construction. Use
declared windows covering extraction boundaries, a leap day, and differing
weather conditions. Distinguish physical comparison using today's diagnostic
reference from eligibility to use that reference at a historical cutoff.

A short overlap can reveal discrepancies but cannot identify a reliable
seasonal correction. Any later cross-source adjustment needs adequate eligible
overlap, an explicit interpretation and estimation restricted to permitted
calibration information. If that evidence is insufficient, present the source
choice and limitation rather than manufacture a correction.

Present the owner with the actual coverage and provenance matrix, a preferred
source and alternative, the proposed historical boundary and recent-history
rule, physical definitions, missing-input treatment and measured acquisition
cost. Request approval of these concrete scientific choices. Complete source
recovery does not itself select priors or authorize a hydrological fit.

The existing readiness contract explicitly requires recovered older NLDAS
editions. If another source is selected, revise its source-specific requirements
in a separately reviewed contract version and preserve the old decisions and
receipts. Never set an NLDAS-recovery claim to true to pass an ERA5 alternative.

## Stage 6 Build and qualify the selected release

After source adoption, acquire the accepted older segment once and construct
the accepted recent-history series once. Cutoff views reference shared data.
Keep NWM's source/version matching and four approved historical fill
exceptions, as well as the agreed future-weather issue timing.

Require complete dated covariate features through each selected cutoff and
qualified forecast paths. Preserve source-specific discharge and gauge
observation masks on the full calendar. Failed acquisition does not authorize
silent interpolation, a shortened common history or substitution of another
forecast cycle.

Qualify bounded consumers for all nine models and complete fit-to-compact
production before requesting named full-history pilots. Continue with the
existing sequence: statistical agreement, approved pilots, calibration,
specification freeze, assessment and reviewed article integration.
The present preparation package authorizes none of those model fits.

## Completion criteria

Close this package when its finite captures have completed or their resource
limits have been reached, offline checks have been run, and the source decision
report and measured next acquisition proposal are reviewable. Include failures
and unresolved edition evidence. Commit only code, configuration, tests and
compact documentation; retain native data and private approval evidence in
the runtime directory. Push a reviewed branch, merge it into main, and verify
that the article, reference inputs and pre-existing user changes remain intact.
