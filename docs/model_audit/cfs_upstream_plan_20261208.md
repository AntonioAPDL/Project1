# Upstream soil definition and source qualification

Date: 8 December 2026, America/Los_Angeles. Baseline main `a56348d`.

The previous fixed-cell procedure works numerically, but its early soil point
is outside the contextual catchment. This stage compares catchment-based
spatial definitions before larger acquisition. It retains the old candidate,
raw data, failed nearest-cell result and the article's existing results.

## Decisions before new weather values

Recover or verify the gauge-specific upstream boundary first. Earlier NLDI
split requests failed; their response identities, quiet interval and lifetime
attempts must accompany any explicit final attempt. The current unsplit polygon
can support contextual screening, but cannot silently become an exact
gauge-split basin. If that distinction remains unresolved, quantify the
resulting decision scope and keep production qualification open.

Enumerate every native Gaussian midpoint footprint intersecting the upstream
polygon. This is a new, explicitly catchment-based domain rather than an
unrecorded expansion of the old 25 km rule. Limit each cohort to 64 candidate
nodes and each decoded native field to the existing 512-point ceiling.
Use a local equal-area projection for additive overlap weights and the basin
area centroid; retain the projection, polygon, native geometry and input hashes.
Approximate footprints and nodal soil values must not be called exact model
cell averages.

Compare two definitions without discharge or predictive scores. The primary
point candidate is the soil-supported node nearest the fixed basin-area
centroid, among cells intersecting the basin, with deterministic global-node
tie ordering. Soil eligibility uses complete sampled bitmaps, not moisture
magnitude; valid zeros remain valid. Freeze the point after the bounded probes;
later masks cause failure rather than a new selection. The basin-summary
candidate uses fixed overlap weights only if all nonzero geometric support
has soil data within numerical geometry tolerance. Missing cells cannot be
discarded and weights cannot be silently renormalized.

Precipitation remains unchanged. Inspect whether the same centroid-based
geographic definition changes the existing GEFS sampling node; preserve its
running campaign regardless. Any necessary future forecast-support change is
reported explicitly rather than silently applied.

## Execution sequence and evidence

1. Preserve main/user/article/input identities, previous runtime and capture;
   create an isolated worktree/runtime and check the live GEFS controller.
2. Recover the boundary with finite public requests; bind station, polygon,
   CRS, area and outlet relation. Retain every unavailable alternative.
3. Produce a complete candidate table, map, centroid, deterministic ranks,
   approximate overlap partition and prospective native query boxes. Freeze
   this specification before reading new soil values.
4. Reuse the qualified provider selectors and extract only the missing bounded
   SOILW native boxes, one early and one modern probe. Retain all returned
   records and independently encoded dates/depth/units; interpret their masks
   across the full candidate domain.
5. Compare point and complete-support summary feasibility, record the chosen
   diagnostic definition and its unresolved production claims. If no definition
   is supported, report that concrete stop without forcing a winner.
6. Extract the two bounded soil days only after the selected probe checks pass.
   Reuse existing precipitation bytes. Verify four six-hour precipitation
   supports and soil states at 06,12,18,next-day00 UTC, fixed spatial support,
   native identities, finite values and physical bounds. Preserve excluded
   left-boundary/preceding records with reasons.
7. Reproduce geometry, masks, selection and daily arithmetic offline with
   network and credential access disabled. Test omissions, changes of indices,
   ties, valid zeros, missing support, altered metadata, mixed campaigns,
   time shifts and the original behavior.
8. Investigate the exact soil physical-export chain and historical numerical
   edition/publication eligibility using primary sources. Generic SOILW names,
   model papers or catalogue dates alone do not establish those claims.
9. Publish a compact eligibility matrix, numerical findings, resource totals,
   preservation checks and the next source decision. Keep unresolved source
   gates separate from successful numerical diagnostics.

## Bounded resources and scope

New geographic recovery has a finite allowance of 4 MiB response bodies and
eight new direct requests, one worker, no automatic retry. The prior five
requests/44,569 bytes and per-URL attempt history remain recorded. Two earlier
split variants may each receive their explicitly reviewed final attempt after
the verified quiet interval. Other sources require an identified purpose and
supported documented route.

Native extraction forks the closed A/B/C ledger without resetting history,
budgets, stable request identities, previous recovery or host closures. All
new probe/day setup, finite status observations, file lists and raw responses
are charged to the remaining package B allowance. At most four new SOILW jobs
are planned: two probes then two days. Each job has at most two status
observations and one submission attempt; ambiguous submission outcomes stop.
Each campaign retains at most 8 MiB of native output, individual payloads
leave the existing EOF-sentinel byte, and no full global/monthly parent is
downloaded. Use one worker and preserve the 20 GiB free-space reserve.

Physical-export/historical evidence has a separate bounded public-document
allowance of 3 MiB and twelve direct requests; browsing primary documentation
is recorded separately. No provider email, credential disclosure, changed
article result, calibration search, hydrological fit or full-history launch
is included. Full replacement fits still require the owner's later approval.

Git retains code, tests and compact reports; immutable runtime records retain
raw subsets, frozen execution sources, request controls, environment identities,
maps and offline results. The previous tested definitions remain available as
comparisons. New findings may narrow a conclusion or cause a finite stop; they
do not permit relabeling incomplete source evidence as production eligibility.

## Recorded adaptations during execution

The final documented USGS process representation uses an array of typed inputs,
as shown by [USGS hydrogeofetch](https://doi-usgs.github.io/hydrogeofetch/reference/get_split_catchment.html).
It recovered the local catchment and a small split, with the correct COMID,
within the original eight-request allowance. The service did not return the
full drainage basin. No independently snapped flowline point is available, and
the diagnostic subtraction/union produces three components. Retain that
evidence without certifying the composition as an exact full boundary.
An offline sensitivity analysis compares the whole local catchment included,
excluded, and the diagnostic composition. This tests the practical effect of
the outlet ambiguity without replacing the contextual boundary.

The first new native subset POST failed before an HTTP response, safe body or
job number was received. Its delivery remains uncertain; its entire reservation
is charged and its key is spent under the default recorder. A separate explicit
manual recovery is permitted only after two bounded account-status observations,
one at least ten minutes after the failure, both showing exactly the eight known
old jobs, and the latest no more than five minutes old. A single additional POST
may then use the same control hash and transport key, retaining attempt1 and
appending attempt2. The decision accepts the residual possibility of a duplicate
tiny subset job; an absent status entry cannot prove non-delivery. This exception
uses the user's delegated authority for bounded preparation, has no automatic
retry and authorizes no fitting. A second failure ends that route.

The failed campaign remains immutable. A separately frozen continuation plan
and receipt namespace carry the manual decision and all previous costs. This
avoids changing the old evidence or manufacturing a successful original receipt.
Before any day submission, rebuild the complete probe from retained native data
and verify that the day plan uses the same basin and candidate geometry.
