# Historical weather qualification: point 1 execution

Date: 8 December 2026. Baseline: main `7dbb959`.

This is the prospective plan as prepared before the new requests. The
[execution report](cfs_point1_execution_20261208.md) records the later successful
access/native extraction and the masked early-soil stop. Conditional daily
and transition stages have not been launched merely because they appear here.

This is the executable continuation of the
[CFS scientific plan](cfs_native_edition_qualification_plan_20261208.md), following
the [completed GDEX access-metadata stage](gdex_api_schema_execution_20261208.md).
The owner authorized implementation, monitoring and bounded decisions for point
1 only. Numerical source qualification and evidence of historical publication
are separate requirements. Neither can substitute for the other.

## Audit findings and justified changes

The original scientific sequence remains appropriate: exact selectors, four
native probes, two complete UTC days, independent replay, then justified
calendar/transition extensions and a costed recommendation. Completed summaries
and templates should be reused. Generic pressure-level template defaults must
not be submitted as precipitation or soil requests.

The original access route is closed after HTTP429 and its single recovery was
consumed. Its state is preserved. The documented authenticated GDEX subset API
is a distinct supported service, already reporting subset capability for both
collections; it has not yet established user-specific authorization or supplied
our exact selectors. This is a legitimate next route, without another THREDDS
request or hostname substitution.

The 40 package-A logical slots are exhausted, although byte and attempt balances
remain. This continuation therefore adds an explicit, finite package C for
selector/job metadata while retaining the sealed A/B state and all lifetime
attempts, costs, host closures and recovery history. Package C is an amendment,
not a reset. Previously captured parent evidence is reused with hashes.

## Fixed scientific contract

- Required candidate history begins 1993-01-01. The candidate older prefix ends
  2020-09-25, subject to final availability and boundary qualification.
- Gauge reference is approximately 37.0443931 N, -122.072464 E. Native cells
  follow the existing geometric rule; no outcome-based cell selection.
- Precipitation is total surface water equivalent, including snow, reported in
  mm per exact UTC day. Mean rates are integrated over actual statistical bounds;
  cumulative means are converted to amounts before differencing within a cycle.
- Soil is total liquid-plus-frozen volumetric moisture in the native 0–0.1 m
  layer. Daily soil is the mean of the four states at 06, 12, 18 and next-day
  00 UTC. Liquid-only moisture is a distinct, excluded variable.
- Early selected-hourly collection is d093001/ds093.1; modern is d094001/ds094.1.
  Early full-product d093000 tables are supporting leads, not proof that every
  selector/product exists in d093001.
- Technical days remain 1993-01-01 and 2020-09-30. The latter is a diagnostic
  overlap day; it does not extend the candidate production prefix.
- A historical numerical cohort must be demonstrably available by the earliest
  study origin, 2021-01-23 23:59 UTC. Catalogue copy dates support investigation
  but alone do not qualify the edition. Current diagnostic extractions remain
  usable for converter checks even when historical eligibility is unresolved;
  they cannot become an authoritative input release on that basis.

## Stages and completion criteria

| Stage | Action | Required evidence and stop |
|---|---|---|
| 1A Preservation | Separate worktree/runtime; bind baseline article, user files, prior capture and live GEFS freezes | Original bytes and revisions remain unchanged |
| 1B Selectors | Exactly two GETs: metadata/d093001/ and metadata/d094001/ | Current API success; actual parameter, layer, product, native grid and temporal coverage. Unknown schema or source failure stops subsequent work |
| 1C Native request | Freeze the smallest actual extraction for PPT and soil in each stream | Source-supported controls, bounded geographical/time/variable scope; no whole monthly/global parents; no guessed control tokens |
| 1D Four probes | Decode one PPT and one soil field per stream, preferably cycle00/lead6 | Native phase, depth, unit, interval, packing, grid/cell, mask and source lineage checks. Lead6 alone is insufficient |
| 1E Two days | Retrieve only dependencies needed for the two frozen UTC days | Exact interval partition and four soil endpoints; reuse probe fields; reject gaps/overlaps and silent interpolation |
| 1F Verification | Independent arithmetic and, where available, a second decoder; isolated offline replay | Every selected record bound to frozen code/body; exact daily reproduction; no network during replay |
| 1G Extensions | Add the previously specified finite positive-rain/leap/seam examples only if justified | Prospectively fixed requests and budget, with negative/dry results retained |
| 1H Decision | Eligibility matrix, numerical findings, measured cost and next recommendation | Explicit qualified/diagnostic/unknown states; no forced source adoption |

If 1B provides no supported bounded native extraction, document that concrete
barrier and stop before a guessed POST. A provider job submitted once must not
be automatically resubmitted after a timeout: the first outcome could be unknown.
Status polling is finite and restricted to the actual returned job ID. Output
listing and each response must pass byte/format/scope gates before download.
The official client's unbounded download convenience function is not used.

## Prospective resource decisions

All previous resources remain recorded. Package A (10,000,000 bytes, 40 logical
requests, 80 attempts) and unused package B (64,000,000 bytes, 160 attempts)
retain their existing limits. Added package C allows at most 8,388,608 response
bytes, 24 distinct requests, 32 attempts, one worker and 64 MiB of additional
retained output. Its first immutable manifest contains only two GETs, each at
most 1 MiB, timeout 30 seconds, no automatic retry. Unused C capacity is not
permission for unrelated requests. The two selector GETs do not submit jobs.

Native outputs remain under conditional B; actual output size and request list
must fit before launch. Global parent files of roughly 166–451 MB are excluded.
The free-space reserve remains 20 GiB. Source429 closes that host; 401/403 and
ambiguous application schemas stop the current manifest. Private credentials
are attached only inside the wire opener and are absent from manifests, URLs
in records, headers, errors and retained response bodies. No credential is
requested again from the owner at this stage.

One stage deadline is two hours after launch, with bounded request timeouts and
finite job polls. A service failure is a reportable incomplete stage, not a
reason to relabel a request or silently enlarge a cap. Conditional stages do
not become successful because their prerequisites were documented.

## Reproducibility and scope

Runtime: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_point1_20261208_r01`.
Code worktree: `project1_ucsc_phd_worktrees/cfs_point1_20261208`.
The runtime retains manifests, frozen executing sources, parent/fork identities,
append-only capture records, native probes if obtained, compact results, test
logs and the final analysis. Git retains code, tests and the compact report;
no token or large native archive enters Git.

The existing GEFS controller continues in its original namespace and is checked
read-only. Original NLDAS recovery remains open under the owner's original-edition
requirement. There is no new provider email, article edit, calibration search,
hydrological fit, full-history acquisition or reference-result replacement.
Those are later tasks with their own concrete source and fit decisions.
