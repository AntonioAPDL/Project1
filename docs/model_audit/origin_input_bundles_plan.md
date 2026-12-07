# Forecast-origin input preparation

**Subsequent decision:** the user selected a common 1993-01-01 start for all
models and all 28 cutoffs. See the [active history rule and prepared views](common_history_start_1993.md).
This supersedes the earlier 1987-start question and the use of the retained
2010 historical views for the planned study. The record below describes the
original data preparation; those published inputs remain preserved.

Date: 6 December 2026, America/Los_Angeles. This plan extends the completed
local inventory at `origin_grid_inventory_20261206_r01`. It prepares data;
it does not select model parameters, fit models, replace reference results,
or edit the article.

## Source and scope

Work takes place on `audit/origin-input-bundles-20261206`, based on qualified
revision `886cb12`. The qualified optimization checkout and archive remain at
that revision. Runtime data and receipts belong in the fresh external directory
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/origin_input_bundles_20261206_r01`.
The original main worktree's local edits are retained. The initial preservation
check verifies all 455 existing protected source/input/package/article identities.

The [approved configuration](../../config/origin_input_bundles_20261206_approved.json) declares
24 regular origins separated by 30 days, starting on 2021-01-23 and ending on
2022-12-14, plus four additional original case origins. Each of the resulting
28 dates receives an input manifest. The original five reference bundles are
preserved; new-study bundles have separate identities even at those five dates.

The provisional regular-grid roles are 11 validation candidates through
2021-11-19, one boundary reserve on 2021-12-19, and 12 assessment candidates
starting on 2022-01-18. Previous case-window overlaps are retained explicitly.
These roles are not a claim of independent episodes or a pristine test sample.
The final observation-release and assessment policies remain pending.

## Decisions and evidence

The user clarified that source versions must follow the cutoff-specific model
versions as closely as possible, and NWM one-step forecasts fill retrospective
gaps. This clarification takes precedence over the later v2.1/v3.0-tail base
recipe and over importing selected-run overlays into new data.

The primary historical construction therefore uses the cutoff's corresponding
NWM retrospective version where it exists. After its endpoint, it uses the
available exact-previous-day NWM forecast. Each filled date records the actual
issue version, including an earlier operational version when the cutoff's
version was not yet operational. Such a fill is labelled; it does not establish
cross-version numerical equivalence. Missing issues are not replaced silently. The user separately approved the single
2019-03-11 target to use the available 2019-03-09 issue (two-day lead), because
the 2019-03-10 medium-range forecast is absent. All other dates retain the
previous-day rule unless a separately approved dated exception is recorded;
actual same-date alternative cycles are recorded. The user subsequently approved
the three historical targets 2020-03-15 through 2020-03-17 to use the verified
2020-03-13 06 UTC forecast, with two-, three- and four-calendar-day issue
differences. Exact native lead ranges are retained. The four exceptions are
listed in an immutable approval ledger shared by NWM extraction and history
construction. The [initial configuration](../../config/origin_input_bundles_20261206.json)
and partial stages remain unchanged; the approved revision and final stages
receive separate identities.
Early v2.0 historical support begins in 1993. No 1987–1992 values are invented;
the planned 2010-based validation view is separately checked. Full-history fit
support remains a later explicit decision.

GloFAS historical families follow the existing project mapping: 2.x uses
historical 2.1/HTESSEL–LISFLOOD and 3.x uses historical 3.1/LISFLOOD. The mapping
and conditional metadata status are retained. Existing archive cells, source
hashes, versions and target-date convention are preserved. The main references
are [the matching audit](../../repro/NWS_NWM_GLOFAS_DATA_AUDIT_PLAN.md), especially
sections 9.1–9.4, and [GEFS extraction notes](../../repro/GEFS_NWM_FORECAST_AUDIT_TRACKER.md).

The five original reference histories contain selected-run overlays. Exact
snapshot preservation and numerical replay are separate from constructing a
single documented new-study history recipe. A difference between the latter
and an original overlay is reported, not disguised as an exact reproduction.

## Ordered work

1. **Freeze the inventory and source contract.** Recheck files, paths, source
   hashes, version transitions, dates, site identifiers and active jobs. Existing
   unrelated numerical campaigns are not stopped or modified. Record operational
   NWM reach 17684066 and retrospective reach 17682474 separately. Freeze the
   configuration before using it in retrieval or assembly.
2. **Reproduce reference extraction and stage historical assets.** Use actual
   reference manifests, not only filenames. Compare reconstructed NWM daily
   outputs with all five 8-by-7 reference matrices under their recorded date-only
   timing. Separately stage actual-issue-hour outputs for the new study. Preserve
   exact reference snapshots. Build shared historical sources and per-date
   lineage; decode missing GloFAS point tails from existing local monthly shards
   before considering another download. Export verification observations separately.
3. **Qualify native covariate extraction.** Reuse the five existing GEFS caches.
   Verify their member coverage and native intervals. Test the interval algebra
   independently, including overlapping APCP accumulation windows and soil means.
   Probe one missing-date point before expanding. Only APCP/surface and top-layer
   SOILW/0–0.1 m, 31 members and 00 UTC are required by this base-data preparation.
   Other feature, layer or prior choices remain future scientific decisions.
4. **Recover the missing GEFS point series.** There are 23 missing dates. Use
   indexed byte-range reads, bounded network concurrency, retries and a resumable
   ledger. Decode required point values and discard full-grid message bytes.
   Record source intervals, cells, units, URLs, failures and actual transferred
   bytes. Reuse completed verified tasks rather than fetching them again.
5. **Assemble and independently check every origin.** Reuse local GloFAS
   28-by-51 members and NWM eight-day, seven-member forecasts. Export physical
   precipitation and soil forecasts, source-specific historical series, training
   and verification references, provenance and explicit derived storage scales.
   Detect missing/duplicate dates, members, nonfinite values, invalid accumulation
   intervals, altered input identities and incompatible dimensions. Check the
   shared 2010-to-origin view for all intended later model families without
   executing any model fit. Hold unqualified origins out of fit eligibility.
6. **Release the data preparation.** Record per-origin completion and remaining
   scientific decisions, manifests and source/runtime hashes, reference replay
   results, timings, actual transfer/storage costs and unsuccessful attempts.
   Repeat preservation checks, commit the source/tests/documentation and publish
   the isolated branch. Final validation/test designation and parameter selection
   follow a separate agreed protocol. Full-data replacement runs still require
   the user's explicit approval.

## Time, scale and boundary contracts

New-study calendar target days are labelled by the interval start. At an origin
T, the first forecast target T+1 covers T+1 00 UTC to T+2 00 UTC. GEFS initialized
at T 00 UTC therefore needs leads through 696 hours to cover all 28 future
calendar days, not merely 672 hours. The first 0–24-hour interval is not relabelled
as T+1. Historical daily observations retain their source-reported calendar-date
conventions; the manifest distinguishes those conventions from forecast UTC bins.

NWM source keys contain actual 12 UTC cycles. Old date-only extraction can treat
the effective hour as zero. Both are recorded. Legacy replay reproduces that
historical convention; the new calendar-bin view uses the actual issue hour.
The change and its numerical effect are explicit, never applied to original files.

APCP is an interval accumulation: overlapping records cannot simply be summed.
Use disjoint interval contributions or explicitly justified differences, then
sum to daily millimetres. Soil is a state quantity and uses a documented daily
mean. Public-archive inventory found missing three-hour messages for one origin;
all members at all 23 new origins have every six-hour object through 696 hours.
Use a common six-hour soil sampling grid for all 28 origins, with no interpolation.
The old native three/six-hour point caches and all transfer charges remain retained;
an explicit checked migration reuses valid downloaded six-hour points. GEFS top soil (0–10 cm) and ERA5 historical top soil have different native
depths; common units do not imply identical products. Preserve those definitions
and leave statistical calibration to later work.

Master flow values are in raw cubic metres per second. Any log1p view is named
and recorded separately. Preserve zero flows; do not invent a logarithmic floor
as a hidden data repair. Model-specific transforms and priors remain unselected.


The new-study NWM temporal and member aggregation uses arithmetic raw-cms
means, matching the physical daily means in v2.1/v3.0 retrospectivities. Audit
found that the old v2.0 daily extraction retained a mean on an inner-log scale;
restore arithmetic raw means from its pinned original point source in a new
runtime asset. Old sources remain unchanged. Reference replay retains its own
historical date-only/inner-log convention and must reproduce the five originals
separately; neither convention is silently passed off as the other.

## Resource and failure controls

Start with 16 GEFS network workers and use at most 32 for that job after checking health.
The implemented concurrent allocation is 28 new-GEFS workers, four reused-cache
metadata workers and at most four NWM recovery workers; combined jobs are capped
at 40, and completed jobs release their allocation. Maintain
a 20 GB free-disk reserve and a 40 GB GEFS transfer budget, including retained unsuccessful/smoke attempts.
NWM missing-point recovery has a separate 2 GB cap. Exact metadata show the
full 1993–2018 v2.0 raw point restoration needs 2.501 GB of flow chunks; its
initial 2 GB metadata gate refused payload retrieval, then its cap was documented
as 3 GB. No full global archive is retained. These are
cumulative campaign limits, not per-attempt allowances. A failure or cap stops
affected retrieval and is recorded; it cannot qualify as a completed date.
If the measured scope needs a revised budget, document the evidence and request
the necessary change before exceeding it. Keep numerical-library threads at one
for the data jobs. Do not modify shared caches, the R model packages or the
qualified numerical source. Record the user-local Python data-reader dependencies
and their exact versions; those readers are separate from the model fitting
environment.

Pure data construction may run over full local source histories; it is not a
full-history model fit. Store historical masters once and use references/slices
for origins. Preserve point records and small manifests rather than repeated
global archives. There are no fitting commands, promotion pointers or model
execution tokens in this preparation interface.

## Verification and reproducibility

Tests must cover scientific data operations, not mirror implementation details:
time-bin edges, member completeness, independent daily sums, overlapping
accumulations, restricted archive parsing, cutoff-specific version/fill rules,
source identity checks, refusal of destructive outputs and resume correctness.
Independent final checks read the saved files and reconstruct the required date,
member and unit contracts. Old pairing-test expectations are reconciled with
their documented metadata decisions only where necessary; no passing status is
inferred from merely inspecting stale tests.

Every source stage and runtime stage has its own receipt. A later stage consumes
only qualified outputs. Partial source presence, successful process exit or a
directory called `complete` is not sufficient. A final report separates source
availability, data construction, model-input qualification and permission to fit.
