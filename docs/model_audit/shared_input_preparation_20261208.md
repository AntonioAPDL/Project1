# Shared input preparation before calibration

The preparation target is one verified physical-data collection, with an explicit
information view for each of the 51 registered origins, usable by all nine model
variants. Physical data, feature specifications, model settings and study roles
must have separate identities. Changing a later calibration protocol must not
require downloading or duplicating unchanged data.

This package covers stages 1–4 below. Selecting covariates, persistence,
discounts, prior scales or numerical methods, launching a parameter search,
fitting full histories and replacing article results remain subsequent work.
“Prepared” and “qualified” refer to a stated scope; a file hash establishes
identity, not its scientific eligibility.

## Current assessment

The [preparation register](../../config/shared_input_preparation_20261208.json)
binds the existing evidence. The read-only
[auditor](../../scripts/check_shared_input_preparation.py) produces a separate
row for every origin. It does not infer current qualification from the older
`data_qualified` staging label.

| Component | Established | Remaining before the new authoritative release |
|---|---|---|
| Origin calendar | 51 registered dates; common model-history start 1993-01-01 | Bind each completed origin view to the selected source editions and actual availability |
| Revised GEFS forecast inventory | Complete inventories for 51 origins | Inventory is not numerical extraction or original-publication proof |
| Revised GEFS numerical paths | One complete 28-day, 31-member path for 2021-01-23; 868 member-days and 28 means | Extract and replay the other 50 paths under a finite acquisition manifest; resolve edition/publication evidence |
| Historical CFS candidate | Catalogue identities and offline physical/daily algorithms | Zero qualified real CFS native fields or daily rows; legitimate source access, eligible editions and daily numerical qualification remain unresolved |
| Original NLDAS candidate | A few original samples and provider recovery request | Complete eligible originals; current converted NetCDF values do not satisfy the agreed original-edition requirement |
| UTC gauge candidate | 12 of 15 sampled days meet the strict numerical rule | Quality flags, missingness, original availability and complete UTC history |
| Hydrological products | Existing version-matched components, members and labelled NWM fill exceptions | Native daily support, retrospective edition/publication eligibility, including the early NWM v2.1 regime |
| Existing model consumers | Shared feature construction and direct-plus-transfer preparation | Old source names and same-day GEFS assumptions; incomplete observation-mask and actual compact-producer qualification |

There is consequently no newly authoritative, complete 51-origin release yet.
The existing staged bundles and article results remain preserved. The present
offline adapter prepares arrays and masks; it does not certify that the fitting
algorithms correctly consume those masks.

## The common data collection

Use four independently identified layers:

1. **Physical assets.** Store an unchanged historical component or issued member
   table once. Retain physical units, source and model version, numerical
   edition, grid/cell, native time support, depth/phase/statistic, missingness,
   numerical lineage and publication evidence. A small lineage sidecar links
   daily values to retained native records and extraction code.
2. **Origin information views.** Reference those assets with exact selected
   dates, the information deadline, source-specific observation masks, source
   versions, approved exceptions and any explicit covariate bridge. Keep the
   full daily state calendar through T, even when an observation is unavailable.
3. **Feature specifications.** Declare transformations, lags, antecedents,
   interactions, carry-in and scaling dates separately. A derived feature cache
   is identified by the physical view and recipe, not by model family or study
   role. Reuse the existing feature builder; add new recipes only with their
   own checks.
4. **Study roles and run specifications.** Reference the physical view and
   feature recipe without embedding roles, priors or tuning parameters in the
   physical data identity. Keep the current recorded role map intact until a
   later protocol decision. A different role map must not alter physical values.

All nine models use the same selected physical information and ordered feature
matrix. Univariate likelihoods consume the gauge; multivariate likelihoods also
consume the products. Readiness should depend on sources actually consumed by
the selected variant. The common master collection can retain additional
sources without requiring every univariate diagnostic to consume them.

Preserve all 31 daily GEFS member values as well as their physical means. The
completed pilot member table is 182,204 bytes and its mean table is 3,814 bytes;
retaining these does not require retaining a copy of every global field per
origin or model. Keep native qualification samples and sufficient retrieval,
range, version and hash evidence for an independent replay. Any decision to
discard other raw responses needs an explicit retention record; this package
does not delete existing files.

## Stage 1  Establish eligible source editions and access

For every variable and source segment, record what the quantity represents,
which numerical edition is used and why it was available at the relevant
deadline. A historical value need not have been released in its target year:
for example, an eligible 1993 reconstruction released before the earliest study
origin may supply that prefix. A current catalogue or modification timestamp
alone does not establish the exact earlier numerical edition.

Complete these tasks in order:

1. Resolve legitimate NCAR/GDEX access. Earthdata authorization does not imply
   NCAR authorization. Retain the existing CFS service stop and cumulative
   request history; do not reset a consumed recovery allowance or change
   endpoints to evade the HTTP 429 response. An authenticated route requires
   its own supported adapter and bounded prospective manifest.
2. Pursue eligible original NLDAS recovery in parallel with CFS qualification.
   ERA5 remains a candidate, not an adopted substitute. Compare any alternative
   on actual physical definitions and timing; a source substitution is a
   scientific decision, not merely a download repair.
3. Bind edition and publication evidence to each historical segment and issued
   forecast. Distinguish late auxiliary index generation from the edition of
   the forecast bytes. An exception for a regenerated index needs a documented
   rule and verified byte/range lineage; do not silently change the present
   policy.
4. Resolve gauge quality/availability and product-specific publication regimes.
   Operational version chronology alone does not certify retrospective release
   dates. Retain the four approved NWM earlier-issue gap-fill exceptions with
   their actual lead and issue/cycle evidence.

**Exit evidence:** a finite source-by-segment register with evidence-bound
physical definitions, original numerical editions, eligible availability and
explicit approvals. UNKNOWN and rejected candidates remain visible. No source
is adopted solely because a download succeeds.

## Stage 2  Verify numerical daily data

Begin with the smallest complete native samples. For CFS this means complete
messages, independently verified grid/cell selection, precipitation supports
and soil phase/depth/statistic. A Gaussian grid is not interchangeable with the
GEFS regular grid. Mixed-interval average precipitation must be integrated over
its actual intervals; 24 records are not automatically 24 disjoint hours.

Require the following before retrieving a complete history:

- Independent native-to-point and native-to-daily replay, exact units and
  physical bounds, masks, interval coverage, duplicates, gaps and overlaps.
- For the present GEFS contract, four disjoint six-hour precipitation
  accumulations and four soil right endpoints at 06/12/18/24 UTC per member/day;
  total volumetric soil water over 0–0.1 m. A different historical depth or
  statistic requires an explicit comparability decision.
- Positive precipitation, wet/dry contrasts and seasonal/transition cases.
  The retained two dry historical GEFS days cannot establish rainfall
  agreement or seasonal consistency.
- UTC gauge aggregation using actual timestamps, coverage and an agreed flag
  policy; no replacement of an unavailable observed response by a prediction.
- Source/version boundary checks and comparisons based on matched days and
  physical definitions. Distribution differences may be real and must not be
  removed by an undocumented adjustment. Any estimated adjustment belongs to
  an explicit past-only recipe with its uncertainty and scope stated.

Then cost and register the complete acquisition: exact sources, dates, selected
records, expected requests, cumulative byte cap, retained volume, maximum
workers, free-space reserve, retry limits and checkpoints. The prior 1.5 GB
pilot allowance does not authorize the remaining 50 GEFS paths. Their current
estimate is about 33.10 GB of source responses and must be replaced by an exact
finite plan before execution. Preserve the 20 GiB free-space reserve.

**Exit evidence:** complete numerical calendars and zero-network replay, bound
to the accepted source evidence. Report numerical correctness and historical
eligibility separately; neither proves the other.

## Stage 3  Assemble versioned common origin views

Use an explicit opt-in v2 preparation route. Keep existing v1 readers and
immutable staged bundles unchanged. The new route must represent:

- Common history start 1993-01-01, origin T, state dates through T, information
  deadline T 23:59 UTC and targets T+1 through T+28.
- GEFS initialized at T−1 00 UTC, 31 members, native endpoints f54 through f720,
  distinct study-origin and weather-issue fields, and arithmetic physical daily
  means before nonlinear transformations. Compare availability with the actual
  issue time and deadline; publication before T 00 is legitimate.
- Separate observed/eligible endpoints for gauge, NWM and GloFAS. A UTC daily
  observation dated T ends at T+1 00 UTC, after the chosen deadline. Advance the
  state through T without treating that daily aggregate as available.
- Explicit complete covariate paths through every state date. An unavailable
  response can be masked; an unavailable regressor cannot be repaired by a
  response mask. Any forecast bridge must identify its actual issue, valid
  interval, evidence and approved interpretation.
- Product members, valid horizons, version-specific histories and the approved
  exceptions. Preserve NWM's eight-day structural forecast horizon; do not fill
  days 9–28 with observations.
- Separate verification references. Input resolution must succeed without
  opening verification data; assessment outcomes cannot enter feature
  preparation.

Publish a new immutable release only after atomic assembly and validation.
Interrupted assembly remains incomplete. Resume only against matching input
and code identities. Share components by content identity; do not create nine
physical copies or 51 identical history copies. An origin report must distinguish
source evidence, numerical coverage, assembly checks and consumer capability.

The new [R preparation adapter](../../R/calibration/shared_inputs_v2.R) provides
the source-neutral physical-frame/feature boundary and explicit masks. It
deliberately returns fitting readiness false. It is not yet an automatic
replacement for `calibration_issued_load_inputs()` or an evidence-qualified
v2 release resolver. It does not yet construct NWM/GloFAS forecast member
matrices. Those connections follow accepted source manifests and the stage-4
likelihood checks. Retaining member values does not select a likelihood weight
or assert conditional independence of ensemble members; that statistical choice
belongs to the later protocol.

**Exit evidence:** all 51 origin views resolve to accepted assets, calendars,
source evidence and explicit masks; identical requested feature recipes yield
identical shared feature matrices across model variants. Every unresolved
origin remains individually blocked.

## Stage 4  Qualify model consumption and compact outputs

Complete implementation checks separately from data qualification. Small
synthetic fixtures come first. Any real-data numerical model check uses only
2010 through the selected cutoff; full-1993 calendar/hash checks need not fit
or simulate any model.

| Check | Required comparison |
|---|---|
| Complete data | New route versus existing equations/implementations under identical numerical controls; compare full state moments, innovations and objective terms |
| Source-specific gaps | Gauge absent, product absent, all observations absent, internal and trailing gaps; observed rows only enter likelihood, latent observation factors and relevant counts |
| Daily state evolution | An unobserved day still evolves state and uncertainty; it does not remove a calendar day or assimilate a fitted response |
| Direct plus transfer | Shared ordered features and coefficient states, cross-covariances and readout/evolution maps; no duplicated or missing contribution |
| Forecast boundaries | M-T0 keeps historical transfer, removes forecast transfer at T+1 and retains direct regression; U quantile innovations use recursive discounts; NWM day 8/day 9 transition |
| Nine families/structures | N, AL and exAL crossed with U-T1/M-T0/M-T1; all seven quantile constituents and final nondecreasing synthesis |
| Approximation accuracy | Small independent Gaussian/quadrature/reference-MCMC cases where valid; separate parameter-posterior accuracy from predictive quantiles and interval coverage |
| Numerical robustness | Controlled near-static fixture settings, scale/skewness support, ill-conditioned but valid cases, finite moments and deterministic repeated seeds |
| Actual compact production | Bounded fit → forecast → synthesis → compact export → reload → score, including errors and effective controls, without silently changing random-number streams or inference |

Observation masks need actual changes in any filter or variational update that
currently assumes every response is observed. A prepared NA matrix alone is
insufficient. Check likelihood counts, observation-specific latent variables,
scale/skewness updates and diagnostics; retain state-transition contributions
on days without observations. Do not use a source-wide count where different
products have different observed rows.

Approximation assessment should use independent reference calculations and
simulation ensembles with Monte Carlo uncertainty. Successful optimization or
one visually plausible interval is not a posterior-accuracy check. Simulation
coverage cannot guarantee equivalence of predictive intervals in every real
case. The structured joint scale/skewness method remains a separately qualified
candidate until its actual production support is checked. This distinction
follows [Yao et al. (2018)](https://proceedings.mlr.press/v80/yao18a.html).

Compact outputs should retain the forecast quantiles/distribution summaries
needed for the declared scores, input/feature/method identities, seeds and
effective controls, numerical diagnostics, timing, peak memory and failure
records. Preserve joint trajectories only where the planned scientific use
requires them. Restart, unrestricted resynthesis, parameter plotting and
trajectory scores require additional retained information and must not be
advertised as supported by a forecast-only export.

**Exit evidence:** all-nine capability matrix with actual bounded producer
receipts and declared approximation limits. Qualification applies to tested
methods and feature structures. A later materially different method or recipe
needs corresponding additional checks; generic preparation does not qualify
every possible future specification.

## Completion and subsequent handoff

Stages 1–4 are complete only when every required source and origin passes its
own evidence, numerical and assembly gates and every required consumer passes
its bounded checks. Keep numerical calibration separate from physical-data
qualification. Later chronological selection and assessment can reference this
frozen collection without rebuilding it; rolling-origin evaluation preserves
time order ([Hyndman and Athanasopoulos](https://otexts.com/fpp3/tscv.html)).

The next work after these stages is an explicitly agreed statistical protocol,
followed by qualified named pilots and only then the approved fitting campaign.
The existing [weather-to-refit gate](weather_to_refit_readiness_20261207.md)
continues to govern those later steps. This preparation package grants no
fitting or reference-replacement authorization.

This foundation supplies evidence relevant to the referee's requests for
origin-appropriate information (point 3), defensible model comparisons (point 2)
and approximation assessment (point 7). It also retains the members, physical
scales and specifies forecast-quantile retention by later producers for
ensemble-score and calibration analyses (points 4–6). It does not settle ensemble weighting, external baselines,
lead-dependent discrepancies or the interpretation of covariate effects.

## Implemented preparation checks on 8 December 2026

The new auditor verifies six pinned JSON artifacts, their mutually consistent
claims and all 51 origin entries. It reports one complete revised GEFS numerical
path and 50 remaining, with no qualifying authoritative-bundle receipt. Its
scope is receipt verification, not a fresh replay of all nested source files.
It is a versioned baseline assessment; new numerical/source qualifications need
a corresponding reviewed register and assessment update.

The new R adapter passes 33 synthetic test cases with 180 expectations. Together
with the connected existing input checks, the final R run passes 59 cases and
584 expectations. The Python run passes 207 cases, including 57 new auditor
cases. There are no failures, warnings or skips in those final runs. A separate
input-boundary replay reads the retained real GEFS pilot CSVs with a clearly
synthetic five-day history and reproduces all 28 stored weather means from 868
member-days. It performs no fitting or real-history validation.

The first connected R attempt exposed an existing extracted-state test's
dependency on a helper loaded by preceding tests. The test now imports that
helper into its own environment and explicitly disables direct regression for
its legacy state-shape fixture. No fitting algorithm changed. The initial
failure log and successful subsequent run remain separate.

The [execution record](shared_input_preparation_execution_20261208.json) binds
the source snapshots, final tests, CSV replay and
[51-origin status assessment](shared_input_preparation_status_20261208.json).
All four preparation stages remain incomplete; the new checks do not qualify
unknown source editions, publication dates, inference masks or compact fitting
producers. No source acquisition, model fit, parameter selection or article
change was performed by this package.

Reproduce the metadata assessment from the repository root:

```sh
python3 -B scripts/check_shared_input_preparation.py \
  --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime
```

Successful exit means that this baseline assessment was performed correctly,
not that inputs or fitting are ready. To save it, add `--output` with a fresh
path. Existing outputs are never overwritten.

Reproduce the new synthetic checks:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider \
  tests/python/test_shared_input_preparation.py
Rscript -e 'testthat::test_file("tests/R/test_shared_inputs_v2.R", reporter="summary", stop_on_failure=TRUE, stop_on_warning=TRUE)'
```
