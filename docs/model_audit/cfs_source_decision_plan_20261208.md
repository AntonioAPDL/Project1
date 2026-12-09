# Historical weather source decision: final execution plan

This stage follows the completed upstream-soil numerical qualification and the
owner's authorization to execute the next bounded investigation. Baseline main
is `3e5f123`; the article's EMOS release is preserved. The purpose is a defensible
decision about historical inputs before full-history preparation. No calibration,
hydrological model fitting, replacement input release or article change is included.

## Evidence and justified refinements

The two complete UTC days, native field arithmetic and offline replays already
passed. Repeating them cannot establish geographic suitability or historical
publication. Four early-grid footprint centres lie outside the contextual basin;
46.2283% of its geometric overlap is masked. The basin variants retain the same
candidate order. Therefore further unrestricted delineation retries have low
value. Investigate a named regional soil predictor, without claiming a complete
basin-average soil measurement or renormalizing away the missing support.

Retain the two already defined early points (nearest-soil and centroid-based)
and the existing modern point. Larger overlap alone does not choose between them.
Land/sea classification, model orography, coastal setting and physical field
meaning must support the interpretation. SOILW bitmaps alone do not supply native
LAND. Retained selected-hourly selectors contain neither LAND nor surface HGT;
qualify the corresponding six-hourly collections before proposing static extracts.
Independent point terrain can justify a declared regional candidate without
pretending to validate missing native LAND or a complete basin mean. Record
these as separate decisions. If the recommended point differs from the earlier
full-day extraction, its daily operator must be verified separately before use.

The candidate prefix remains 1993-01-01 through 2020-09-25, followed by a proposed
rolling GEFS d-2 history. That splice and lead rule remain candidates. The running
51-origin forecast campaign does not constitute daily rolling historical coverage.
Inventory and reuse existing short-lead examples before requesting more data.
If the fixed bridge qualifies, an additional near-cutoff CFS monthly-file route
may be unnecessary. The monthly archive's publication delay remains explicit.

## Ordered work and acceptance

1. Preserve the user tree, article, existing CFS receipts/capture and GEFS frozen
   sources. Create one source/evidence register with independent physical,
   geographic, edition, publication, numerical and coverage outcomes.
2. Execute the physical-support review. Obtain exact advertised static selectors,
   then at most one LAND and surface-HGT extract per cohort at the retained dates.
   Validate native grid, point identity, units, process and mask before interpreting
   values. Independent terrain context cannot substitute for native model LAND.
3. In parallel, identify the actual early and modern historical cohorts, documented
   export/conversion meaning and publication bounds. Resolve the 2010 precipitation
   correction and January--March 2011 continuation explicitly. Authoritative
   cohort/product provenance can suffice; an executable hash or old checksum for
   every day is not mandatory. Present modification time alone is insufficient.
4. Inventory the rolling GEFS historical bridge separately from long-issue forecasts.
   Check all 31 members, required native leads/intervals, midnight endpoints,
   retained indexes/native records and current availability evidence. Reuse local
   examples; do not turn later leads of one forecast into daily rolling history.
5. Only if spatial interpretation and source/availability evidence are accepted,
   admit one small temporal pilot covering the unresolved seasonal/transition
   questions. Dates and requirements are frozen before new values. Check support,
   units, daily construction, discontinuities and offline replay. No discharge or
   forecast-score selection and no automatic point substitution are permitted.
6. Produce an executable, reproducible decision with PASS/FAIL/UNKNOWN by gate,
   a source-by-origin gap inventory, actual resource use and measured acquisition
   estimates. Full history advances only after the source decision; unsuccessful
   conditional stages remain unexecuted, not relabelled as passed.

The earliest information deadline remains 2021-01-23 23:59 UTC and historical
model start remains 1993-01-01. The relevant edition must predate the applicable
study origin, not its weather observation's valid date. Preserve uncertain
publication-time precision. Do not substitute an unverified stability assumption
for the owner's original-edition requirement, including the separate NLDAS route.

## Finite resources and supervision

Reuse retained sources first. New public documentation is limited to twelve
serial responses and 5 MiB total, with no automatic retry. Record exact URLs,
response hashes, failed requests and costs. Provider outreach is not included.

Four fixed independent USGS elevation queries are also authorized under the
prospective terrain decision: one per retained point and contextual basin
centroid, at most 16 KiB each, one worker and no retries. Their separate ledger
preserves the existing 13 geography requests and 109,717 charged bytes. Terrain
is contextual geographic evidence, not historical meteorological availability.

GDEX work forks the latest closed A/B/C capture without resetting its 105 attempts,
costs, registered identities, earlier uncertainty, or service history. THREDDS
remains closed with its recovery used. Two static-selector metadata GETs have
initial 1 MiB limits each, under remaining package C allowance. The observed
2,992,217-byte declaration justified a prospective 4 MiB per-response amendment,
retaining the first attempt, stable identity, two-attempt lifetime limit and
unchanged 8 MiB aggregate package C allowance. Native work is limited to four
static-field jobs, at most two scheduled status observations per job, and 8 MiB
total native outputs, inside the existing B limits. No global parent, regional
weather history or full monthly variable is a fallback. Freeze accepted controls,
sources, point tables and bounds before submission. Ambiguous delivery stops;
there is no automatic POST retry.

Use one new worker, retain less than 256 MiB of new stage evidence, and maintain
at least 30 GiB free space while GEFS runs (stricter than the CFS 20 GiB floor).
The existing GEFS controller retains its configuration, source freeze, ownership,
lifetime ledger and index -> native -> replay order. Observe process/heartbeat,
task movement, disk reserve and uncertain bytes. An actual diagnosed transient
failure may receive one explicit, documented continuation after verifying
unchanged sources, no active controller, no service stop, settled reservations
and an eligible remaining lifetime attempt. Do not introduce a retry loop.

## Documentation and reproduction

The runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_source_decision_20261208_r01`.
It contains immutable preparation/execution snapshots, evidence identities,
public-source captures, decision outputs, test logs and preservation checks.
Code and compact reports live in the repository's existing `docs/model_audit`
and `scripts`/`tests` structure. Each assessment can be reproduced offline without
credentials or a network connection. Report actual executed stages separately
from pending source decisions. Commit and publish the bounded implementation
normally after checks; preserve the article and all existing scientific inputs.
