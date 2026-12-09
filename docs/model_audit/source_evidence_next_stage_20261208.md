# CFS transition stage: source evidence and physical definitions

This source-review snapshot preceded the subsequent successful eight-message
transition extraction. The [combined execution record](cfs_transition_stage_execution_20261208.md)
contains those actual observations; the source-edition and physical-definition
questions below remain separate from their passing numerical contracts.

The source review is complete within its retained-evidence scope. All six historical cohort/variable cells remain **UNKNOWN** for their numerical editions and pre-cutoff release bounds. Native LAND, surface HGT and exact early total-versus-liquid export ancestry also remain UNKNOWN. Successful transition decoding cannot close those separate questions.

The existing edition evaluator reproduced its earlier results from 22 retained source bodies, 14 documentary claims and four native samples with sockets and DNS disabled. Four working subsetting selector rows were independently checked against their actual provider JSON bodies and canonical row hashes. Existing article results, model configurations, input bundles and old evidence were not changed. No new network request, native download or email was made by this review.

The final machine-readable report is:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/
  cfs_transition_20261208_r01/source_evidence/source_review.r02.json
```

Its kind is `cfs_transition_source_evidence_review`, schema version 1, SHA256
`409f7af2548e55eae9113267bc2cc8b3e7128255db41e1f0fddee91db26d3234`.
It binds the earlier six-cell coverage matrix, original evidence manifest,
native selector bodies, pinned exporter evidence, physical-support assessment,
closed service ledger and sanitized provider-inbox observation.

## Current evidence and exact remaining questions

| Cohort | PRATE edition/release | SOILM1 edition/release | Specific remaining question |
|---|---|---|---|
| CFSR history, 1993–December 2010 | UNKNOWN / UNKNOWN | UNKNOWN / UNKNOWN | Identify the original processing cohort, relevant February 2010 distribution/interval corrections, release bound and early soil export definition. |
| January 2011 continuation before the announced operational handoff | UNKNOWN / UNKNOWN | UNKNOWN / UNKNOWN | Establish the actual continuation stream, native definitions and processing history; timing alone does not prove parallel-feed ancestry. |
| Continuation at/after the handoff through the candidate September 2020 prefix | UNKNOWN / UNKNOWN | UNKNOWN / UNKNOWN | Identify the numerical releases and relevant revisions across the consumed period, rather than relying on the September sample alone. |

These are accounting groups, not an assumption that every year within a group used one unchanged numerical edition. A documented revision can require a narrower subcohort. The candidate shared prefix remains January 1, 1993–September 25, 2020, with its required September 26 midnight soil endpoint. An authoritative release bound before January 23, 2021 at 23:59 UTC can cover that common prefix for all later origins.

The provider request was already sent under explicit authorization. The sanitized inbox observation at **2026-12-09 03:23:40 UTC** contains the original sent message and acknowledgment **DATAHELP-6314**, with no technical response. An acknowledgment is not source-version evidence. This review binds that observation and the earlier send receipt; it did not query Gmail or send another message.

An adequate response can identify a numerical/processing cohort, its variables and dates, release bounds, corrections and subsequent migration/reprocessing. It need not supply an original executable or a separate historic checksum for every day. A storage or lossless compression change must be distinguished from changes to decoded values. Rounding, interpolation or revised analyses cannot silently be called a recovered original edition. Partial answers qualify only their stated periods and variables. The original-NLDAS requirement remains unchanged; investigating CFS does not establish NLDAS recovery.

## Working selectors for the bounded transition diagnostic

The following groups are verified in the retained selected-hourly API metadata. They provide concrete starting controls; actual transition messages must still be decoded and matched by initialization, valid endpoint and interval.

| Collection / API dataset control | Variable | Parameter / level control | Product | Metadata row |
|---|---|---|---|---|
| d093001 / `ds093.1` | Precipitation | `PRATE`, `SFC:0` | `6-hour Average (initial+0 to initial+6)` | `/data/data/84` |
| d093001 / `ds093.1` | Soil | `SOILW`, `DBLL:0.1,0` | `6-hour Forecast` | `/data/data/276` |
| d094001 / `ds094.1` | Precipitation | `PRATE`, `SFC:0` | `6-hour Average (initial+0 to initial+6)` | `/data/data/252` |
| d094001 / `ds094.1` | Soil | `SOILW`, `DBLL:0.1,0` | `6-hour Forecast` | `/data/data/378` |

The early native-grid selector is
`1152:576:89.761N:0E:89.761S:359.688E:0.312:288`;
the modern selector is
`1760:880:89.844N:0E:89.844S:359.795E:0.205:440`.
Both use `gridproj=gaussLatLon`. These exact provider strings do not replace an actual decoded coordinate check. Preserve native output without requesting conversion or regridding, and preserve the separately declared regional point rule.

The early metadata body is SHA256
`302132770afbe1e0c6c518404bfd7850c7aba8c358821468b21fa7bc4095fb91`;
the modern body is
`b19eaf13510c835a64d83d028d539e09abd86c4c27c80acf095951d3ddc4f3a9`.
The report retains their complete paths, row hashes and the earlier verified control templates in
`cfs_point1_20261208_r01/subset_probe_drafts.r01.json`.

The old fixed-day request `199301010000/to/199301020000` returned a lower-bound endpoint valid January 1 at 00 UTC from the preceding December 31, 18 UTC initialization. The modern path similarly returned the October 1 midnight endpoint from September 30, 18 UTC. This supports endpoint-oriented date selection for the already used six-hour path. Request intended valid-endpoint windows, then filter actual decoded reference times and intervals. Do not assume that a date control selects initialization times, or generalize this observation to every API product.

For the actual 2011 checks, use the [prospective time contract](../../scripts/cfs_cohort_time_contract.py). The March 30 noon operational boundary refers to initialization/production, not all fields valid at noon. Monthly parent membership must come from the actual file/message receipt. A filename convention or valid-date-only classifier cannot establish that membership or source version.

## Physical definitions that remain unresolved

The pinned NOAA CDAS driver distinguishes total volumetric SMC from unfrozen water; its exporter writes layer-1 SMC separately from liquid SLC. The converter maps those to different GRIB2 parameters. This strongly corroborates the total-water interpretation of the modern SOILW code, but does not bind an exact deployed/export lineage to the retained early parent. A 2020 source snapshot cannot certify the CFSR parent created in 2010. Process identifiers 82 and 197 are retained metadata, not unique software release identifiers.

The existing native samples establish parameter, 0–0.1 m depth, proportion units and instantaneous operator. They do not independently settle the early frozen/liquid ancestry. A physically matched CFS–GEFS soil comparison must retain that question rather than interpret a possible definition difference as ordinary bias.

Native LAND and surface HGT remain absent from the retained selected-hourly observations. The provider documents them in the full six-hourly collections. Surface HGT with product Analysis is documented; the exact complete parameter/level/product/native-grid groups for the required full-archive extracts have not been recovered. Do not infer a qualified LAND selector by combining unrelated menu entries.

The first full d093000 metadata response declared 2,992,217 bytes and exceeded its 1 MiB limit. Its prospectively enlarged second attempt failed after 2 MiB of wire data; the complete 4 MiB reservation remains charged and no complete JSON cache was released. That exact URL has exhausted its two lifetime attempts. The modern static metadata request was not attempted after the early prerequisite failed. Repeating the early URL with a new label, ledger or undocumented filter is not an authorized recovery route.

Finite SOILW support and its bitmap do not substitute for an independent native LAND field. The USGS elevations provide geographic context without supplying the native model terrain. Native geopotential height must retain its units rather than being silently identified with surveyed geometric elevation.

## NCEI follow-up: deferred for a concrete reason

Two original-archive landing links are literally advertised in the retained NOAA product page:

- [CFSR time-series holdings](https://www.ncei.noaa.gov/oa/prod-cfs-reanalysis/index.html#time-series/).
- [Operational-analysis time-series holdings](https://www.ncei.noaa.gov/oa/prod-cfs-operational-analysis/index.html#time-series/).

They are the finite alternative route if NCAR cannot identify lineage. A potentially closing record would identify a numerical cohort or original-file provenance and its pre-cutoff release, covering the required variables and periods. A generic current landing page, directory timestamp or matching numerical sample cannot alone establish this.

The inherited package A already contains **40 of 40 logical request identities**, although only 36 of 80 attempts and 4,288,415 of 10,000,000 charged bytes are consumed. The two landing URLs would be new identities. Their expected benefit is archive-path discovery, not a guaranteed lineage record. The parent task therefore retained **CAPACITY_HOLD** rather than adding a special logical-cap amendment and changing the downstream fork contract. No request was relabelled into package C or given a fresh allowance. No NCEI capture fork or new helper was created.

Both previously registered NCEI time-series catalogue URLs have one prior read timeout and one remaining lifetime attempt. NCEI is not marked blocked, but those attempts are preserved for a specific identified need, such as a provider-directed provenance record. The NCAR THREDDS host remains blocked after its consumed recovery. Neither history is reset.

If the landing route later has a concrete justification and prospective allocation, the prepared scope is only those two literal pages: at most 512 KiB each, one worker, 30 seconds, zero retries, stop on first failure and no automatic child or native requests. The browser fragment is removed from the wire URL; no alternate archive path is guessed. The next decision must preserve the same cumulative service history.

The latest closed parent for independent native preparation remains
`cfs_source_decision_20261208_r01/static_metadata_r02`.
It has 107 cumulative attempts, 9,469,896 charged bytes and zero active requests or reservations. It was unchanged during this review. Native preparation does not wait on an unstarted NCEI branch.

## Reproduction and next action

The stage-specific verifier remains in runtime rather than adding a new repository framework. It verifies all report-bound identities, reexecutes the existing edition assessment, checks all four selector rows, confirms the closed accounting and retained capacity hold, and checks the bound inbox snapshot. It performs no write, request or provider contact:

```sh
python3 /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_transition_20261208_r01/source_evidence/verify_source_review.r01.py \
  --report /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_transition_20261208_r01/source_evidence/source_review.r02.json
```

The replay passed with sockets and DNS disabled. No new tests were added merely to reproduce this documentation; the existing connected qualification includes the edition checks. Actual transition diagnostics can establish their limited native/time claims under the recorded exception. Eligible compatibility assessment, full-history preparation and source adoption remain conditional on their separate physical-definition, edition/publication and coverage gates.
