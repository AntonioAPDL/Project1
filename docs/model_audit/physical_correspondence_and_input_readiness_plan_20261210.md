# Physical correspondence and common-input readiness: consolidated plan

**Implementation specification — December 10, 2026, Pacific.** After reviewing
the planning version, the owner authorized implementation, preparation launches,
analysis and important preparation decisions. This revised specification
incorporates the newly supplied NASA response and the prospective allocation
below. Actual launches and results belong in its companion execution record.
It does not adopt a source, change article results, select statistical settings,
or approve a model fit. Earlier execution
records remain authoritative for their completed scopes; live receipts supersede
dated progress counts. Implementation should produce one companion execution
record, rather than another parallel series of overlapping plans/controllers.

The recommended sequence is **physical correspondence and historical eligibility
first; costed shared history second; one complete origin and nine-model input
qualification third; expansion to the registered origins last**. Existing GEFS
collection and its finite metadata continuation proceed independently. We can
make substantial progress without waiting for those jobs or repeating completed
numerical checks.

## 1. Baseline and current assessment

Repository baseline: `0c7fdbeccc6056c36bdd92510bc3ff731762082b`, already on main.
Article baseline in `Evironmetrics----Corrected-3`:
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. Preserve the modified `.gitignore`
and untracked `docs/environmetrics_rejection_audit_20261107/`. Preserve the old
worktree and frozen runtime sources used by the active metadata continuation.

Runtime abbreviations below are children of
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`:

- `RELEASE`: `common_input_release_20261209_r01`.
- `QUALIFICATION`: `common_input_qualification_20261209_r01`.
- `OVERNIGHT`: `overnight_input_preparation_20261210_r01`.
- `TERMINAL`: `terminal_reconciliation_20261210_r01`.

| Component | Established evidence | Remaining requirement |
|---|---|---|
| Future GEFS precipitation and soil | Numerical replay of 22,776 fields; 50 complete origins; final origin has 188/224 complete parents | One exhausted field stopped collection; 36 parents/72 field slots remain outside complete-parent proof; source/availability acceptance remains separate |
| Older full-member forecast indices | At **12:38:52 Pacific**, 137,344/173,600 tasks visited, 38 origin inventories complete; running | Actual terminal settlement and quarantine disposition; indices do not establish native historical coverage |
| Historical GEFS metadata | Continuation last observed waiting for older settlement | At most nine parents/18 attempts, after settlement; this is a cost/interface sample, not the 960-parent inventory |
| GloFAS | Coordinates and retained 9×9 upstream-area/LDD region independently verified | River/catchment correspondence, mask interpretation, static-map applicability, numerical editions and publication |
| NWM | Declared version chronology; contextual v3 geometry; two archive HEADs | Historical production-network reach identity, scalar archive attribution, editions/publication, eligible daily support |
| Gauge | January 1993: 2,977 native points, all 31 UTC days numerically complete; modern/legacy overlap agrees | Other decades/cadences, quality policy, original availability and revisions; legacy qualifier 91 remains unresolved |
| Historical precipitation/soil | CFS candidate, fixed regional spatial rule, sampled operators and six accounting cells | Parent/export lineage, soil-water meaning, numerical editions, publication endpoints and complete history |
| Current weather reader | Existing RDS readback passes: 28 dates, 17 columns, 56 physical means and 448 native references | Complete source-qualified origin, unavailable-response calendar bridge, all-nine-model consumer qualification |

The completed **266 targeted tests** and preservation of all **50 protected
objects** are inherited evidence. Repeat only checks affected by new code,
inputs or assumptions. A passing decoder, unchanged hash or successful request
does not establish physical or historical eligibility.

The result is mixed but useful: numerical defects in the diagnostics are now
resolved within their stated scopes, while material physical/source questions
are explicit. Full-history preparation and calibration are not ready to launch.

### New evidence and implementation decisions

The newly supplied NASA response reports that original NLDAS GRIB files are no
longer available, and supports science-variable equivalence of replacement
NetCDF Version 2.0 to corresponding GRIB Version 002. It explicitly cannot supply
the missing provenance, reprocessing history or checksums. Integrate this as
format-equivalence evidence, not a historical-publication certificate. The
[focused assessment](nldas_provider_response_assessment_20261210.md) distinguishes
these criteria and preserves the owner's recovered-original requirement.
Repeatedly waiting for NASA to recover those files is no longer the next action.
The converted older prefix may be investigated, but adoption requires a specific
policy change plus resolution of its remaining historical-eligibility criteria.

The documented NLDAS rerun concerns **August 1, 2022–March 1, 2024**, released
**June 7, 2024**. The proposed prefix ending September 25, 2020 lies outside that
known rerun. This does not prove there were no other revisions; do not describe
it as a 2020 rerun. Continue the independent CFS candidate investigation and
river/gauge qualification while keeping each source's disposition explicit.

Under the new implementation instruction, admit a prospective, separate **32 MiB**
preparation envelope only after the combined guard passes. Preserve the old four
roots' **64 MiB** ceiling, untouched existing authorities and metadata priority.
The five-root aggregate is explicitly **96 MiB**, rather than treating the new
directory as unaccounted storage. The candidate **4 GiB** limit and complete
physical free-space reserve remain unchanged. Reserve all unspent old ancillary
capacity and the complete new envelope; verify their upper bound still fits
the shared candidate cap before any new write/acquisition.

| New packet | Maximum retained bytes | Authorized preparation scope |
|---|---:|---|
| Gauge | 4 MiB | Fixed January 2010 and December 2022 diagnostic months, initially two GETs |
| GEFS | 24 MiB | Exact missing-dependency inventory and finite supplemental final-origin preparation; no old collector restart |
| Atlas | 128 KiB | Retained-data correspondence report, table and small static map |
| Geography | 512 KiB | One bounded full-resolution, split-request gauge-basin diagnostic; response semantics must be assessed |
| Provider | 32 KiB | Sanitized NASA response assessment; no raw private correspondence |
| Control | 3 MiB + 352 KiB | Authorities, qualification logs, resource/preservation and combined execution receipts |

Each new network packet still needs its exact tested source/plan/authority,
cumulative attempts/body/header limits and finite expiry before execution.
All use the existing serialized packet lock. This allocation does not authorize
the 361-month archive, native historical-weather expansion, source adoption,
calibration or replacement fits. Full-history preparation remains conditional
on its scientific gates and a separately priced scope.

## 2. Study definition and decision rules

Carry forward these settled requirements without reopening them:

1. **1993-01-01 history start**, all **51 origins**, and unchanged roles:
   **21 calibration / 3 separation / 23 assessment / 4 illustration**.
2. **T23:59 UTC** information deadline and **T+1,…,T+28** target days.
   Keep source-specific eligibility endpoints. The state calendar continues
   through T even when an observation for T is unavailable.
3. Future weather uses the eligible previous-day **00 UTC GEFS** candidate,
   through **f720**, with the provider combination
   `(30*perturbed_mean + control)/31`. Retain its numerical representation bounds.
   It does not reconstruct individual member paths or prove every member's
   participation. Do not copy the older f696 reference into this contract.
4. Retain the fixed, soil-supported regional weather definition and early/modern
   nodes. The early node outside the contextual basin is a regional predictor,
   not an exact basin measurement. Spatial decisions use physical evidence,
   independently of forecast score comparisons.
5. NWM histories remain matched to the operational version where supported,
   with actual versions/issues/leads retained for forecast-derived fills and
   the four approved earlier-issued exceptions.
6. The NLDAS route still requires recovered original editions. CFS remains a
   candidate; a present archive or a provider acknowledgment does not adopt it.
7. All nine routes — N/AL/exAL crossed with U–T1, M–T0 and M–T1 — consume the
   same accepted physical release. Preserve direct regression plus transfer,
   direct regression in M–T0, configurable near-static direct coefficients and
   recursive discount-based forecast evolution.

Assess **numerical extraction, physical quantity/support, consumed numerical
edition, and availability by the deadline** separately. Store PASS, HOLD/UNKNOWN,
or demonstrated mismatch with an exact scope, evidence references and reviewer
reason. Unknown evidence is neither proof of absence nor permission to proceed.
Do not erase a scoped PASS because another criterion remains unknown.

A candidate-bound institutional processing/revision statement can cover an
entire source cohort; individual historical daily checksums are not required.
Conversely, current timestamps and an operational deployment notice do not
establish the original release of retrospective numerical values. Historical
values from 1993 may be usable if their qualified edition was released before
the relevant study cutoff; that edition need not have existed in 1993.

Training-time observations and later verification observations have distinct
availability requirements. The shared gauge calendar through **2023-01-22**
includes verification targets; those later observations cannot enter an earlier
origin's fitting input. Their role must be explicit in each manifest.

## 3. Work packages and dependencies

| Package | Work and minimum deliverable | Dependency / exit criterion |
|---|---|---|
| A | Consolidated evidence register, preservation and resource snapshot | First; no duplicated evidence or changed running authority |
| B | Gauge outlet and GloFAS/NWM physical correspondence | Offline review immediately; any new acquisition separately admitted; explicit physical disposition |
| C | Edition/publication and physical-quantity evidence by cohort | Parallel with B and D; accepted scope or precise unresolved requirement |
| D | Existing GEFS settlement, metadata sample and missing-origin disposition | Existing controllers retain ownership; no automatic restarts or allowance resets |
| E | Contrasting gauge/history pilots and measured aggregate cost | Diagnostics may precede adoption; full-history execution requires an accepted recipe and complete allocation |
| F | Shared physical history plus one origin view | Applicable B–E criteria closed for that origin; source-specific time support and calendar bridge qualified |
| G | Current-reader and all-nine-model input qualification, without fits | Complete F origin; independent numerical/date/schema checks pass |
| H | Incremental expansion and calibration-readiness handoff | G passes; every released origin individually qualified; held origins remain visible |

B and C should be pursued together: there is little value acquiring a long
series at the wrong river location, or extracting a correct location from an
ineligible edition. A first-origin release needs its own dependencies, not
completion of every later-origin dependency. All 51 remain registered even
when only a qualified subset is initially released.

### A. Consolidate evidence and preserve ownership

- Extend the existing source/origin/cohort register rather than creating a second
  competing table. Retain the **22-group** organization and the **102 hydrological
  source-origin rows**. Their **408 edition/publication criterion instances**
  are repeated cohort requirements, not 408 independent investigations.
- Bind each conclusion to source identity, scope, retrieval/inspection date,
  code/environment identity, numerical tolerance where relevant, and exact
  supporting receipt. Distinguish browser-inspected documentation from retained
  native responses. Avoid private mail content, credentials and tokenized URLs.
- Record current controller PID/command/source identity and resource obligations.
  Reuse the existing bridge and resource checker; no new generic supervisor.
  Never edit code frozen into an active authority.
- Before implementation, use an isolated branch/worktree and preserve the known
  dirty user files. Before integration, check only relevant changes, preservation
  identities and current main; merge through one reviewed path. Do not force-push
  main or mix article/Overleaf synchronization into this input-preparation stage.

### B. Resolve physical correspondence before changing river extraction

**B1. Establish the gauge outlet and basin reference.** Reuse the retained
station/network linkage for **USGS 11160500, San Lorenzo River at Big Trees**:
COMID **17682474**, reachcode **18060015000026**, measure **10.445**, mainstem
**1827407**. Check the coordinate datum/accuracy, associated channel, upstream
tributaries and point along the reach. A network identifier in one geometry
edition does not prove the same identifier in every operational NWM version.

The existing basin is explicitly an **unsplit whole-local-catchment context**.
The disconnected local replacement is a failed boundary diagnostic, not an
equally credible alternative basin. Qualify a gauge-position-specific basin and
its outlet, preferably using a validated full-resolution, split-local-catchment
derivation. USGS documents that the NLDI defaults are simplified geometry and
whole local catchments; `simplified=false` and `splitCatchment=true` change those
choices. Verify the chosen flowline and split position rather than treating an
API result as ground truth. Retain whole-catchment geometry as sensitivity
context. [USGS basin/hydrolocation documentation](https://api.water.usgs.gov/docs/nldi/basin/).

Compare basin area with the previously browser-reviewed current station-area
context **106 mi² ≈274.539 km²**; this area is not part of the retained native
station-linkage response. Keep that provenance distinction explicit. Allow for
rounding, coordinate uncertainty and network/delineation differences in the comparison.
Do not invent a formal confidence interval or accept an invalid polygon because
its area happens to agree. Record geometry validity, connected components, CRS,
area method, outlet and source edition.

**B2. Make the GloFAS assessment offline first.** Reuse:

| Retained evidence | Runtime location |
|---|---|
| Verified coordinates, raw 81 LDD integers, attributes and independent oracle | `TERMINAL/glofas_coordinate_r01/` |
| Verified 9×9 upstream-area region and native coordinate proof | `RELEASE/source_qualification_20261210_r01/glofas_coherent_r01/` |
| Contextual basin and failed/limited boundary sensitivities | `cfs_upstream_20261208_r01/basin_evidence.r03.json` and `boundary_sensitivity.r01.json` |
| Station/network identity | `cfs_fixed_soil_20261208_r01/geography_sources/site.response` |
| Contextual channel geometry | `RELEASE/source_correspondence_20261209_r01/nwm_final.r02/nwm_pair_geometry.r01.geojson` |

Join the two native regions using verified canonical grid indices and their
explicit coordinate-encoding error bounds, rather than raw floating-point
equality: the native axes differ by approximately 3 × 10⁻¹² degrees. Produce one
small static map and candidate table: gauge, named mainstem, basin reference/context,
nominal footprints, native upstream areas, drain directions, pits, missing cells
and paths leaving the retained window. Use standard geographic/plotting tools;
do not download or decode the same GloFAS fields again. Cell footprint, model
upstream area and gauge-basin area remain distinct quantities.

The current cell **37.05° N, 122.05° W** has upstream area **98.72 km²**, about
36% of the station's reported area; its nominal footprint is also about 98.72 km².
This is a material unresolved support discrepancy. The west neighbor's area
**295.90 km²** is closer to the gauge area, but its river identity is unproved.
The current cell's local downstream neighbor has about **197.57 km²**. None of
these facts selects a cell.

LDD zero is a verified native missing value. It is not yet established that each
zero is ocean, outside-model terrain or definitively noncontributing. Recompute
contributors independently with three classes: valid routing, documented exclusion,
and unresolved missing support. Check cycles, boundary escape, native direction
conventions, pits versus coastal outlets, and upstream-area consistency along
qualified paths. The existing centre-only known contributors do not establish a
closed one-cell catchment while adjacent contributing support is unresolved.

**B3. Freeze a finite, physically justified candidate procedure.** Start with
the retained cell and the already observed 3×3 neighborhood, constrained by the
independent mainstem/outlet. State explicitly that static areas have already been
inspected; this is not a claim of blind preregistration. Freeze the candidate rule
before any comparison of predictive performance. Report every included/excluded
candidate and the physical reason. Keep candidate-search extent separate from
upstream-trace extent: independently documented mainstem/outlet displacement can
justify expanding screening to the already retained 9×9 region even when the
initial cell has no connected path. A specific unresolved contributing path can
justify additional routing context. Declare either expansion's physical reason,
finite extent and cost before execution; neither is driven by forecast scores.

Require joint evidence on river identity, tributaries/confluences, contributing
support, mask interpretation, area discrepancy and version applicability.
Distance or area alone cannot pass the test; no arbitrary percentage-area cutoff
is presented as a literature standard. Quantify omitted/extra drainage and
explain whether coarse resolution prevents an adequate representation.

Do not average nested routed-discharge cells as if they were independent spatial
samples. Area rescaling, a regional proxy, a new river cell or a higher-resolution
system changes the input/method definition and needs an explicit decision.

**B4. NWM needs production-version correspondence and archive attribution.**
The contextual v3 historical ID **17682474** is about **36.6 m** from the gauge;
the bootstrap forecast ID **17684066** is about **5.92 km** away. Establish the
v2.0/v2.1 production-network relationship using native `link`, downstream `to`,
`gages`, coordinates/CRS, relevant drainage area and intervening tributaries.
Use fixed version-boundary pilots: January 23/April 8, 2021 and April 23,
2021/December 25, 2022. Reuse local metadata first; seek a genuine subset or
standalone production RouteLink record before a national archive.

Both current parameter HEADs advertise the same **4,485,467,589-byte** archive,
ETag and modification date. That supports possible aliasing, not proof of
independent historical editions or whole-body equality. A compressed suffix and
HTTP range support do not establish cheap access to an internal archive member.
The national download is not an automatic fallback.

Next identify the actual reach represented by the saved scalar forecasts.
Separate native `feature_id`, array position and RouteLink row. Inspect bounded
file layout/chunk metadata before specifying access cost. Compare finite native
fingerprints for both candidate reaches using the **same saved daily preprocessing**;
an instantaneous value cannot identify a daily average. Independently qualify
the prospective UTC daily operator. Numerical matches with ambiguous reach
provenance remain ambiguous; never relabel the saved archive.

**B5. Record one physical disposition per product/cohort.**

| Disposition | Required interpretation / action |
|---|---|
| Correspondence supported | Correct river/outlet and contributing support established; remaining discrepancies bounded and explained |
| Physical proxy only | Correct river or regional association, but materially different support; explicit modeling decision required |
| HOLD | Missing mask, outlet, topology, source applicability or conflicting evidence has not been resolved |
| Mismatch established | Wrong river or incompatible basin supported by evidence; preserve the old result and propose a separate correction |
| No adequate representation demonstrated within the justified mapping domain | State the finite domain/procedure; propose further physically justified mapping, a defensible proxy, product omission or coherent alternative experiment for owner decision |

Do not require an exact polygon match between different hydrological models.
Require sufficient independent evidence to explain their relationship to the
gauge. If adequate correspondence cannot be demonstrated, additional downloads
at that same cell are not progress toward source acceptance.

### C. Close source editions, physical quantities and publication by cohort

Use the existing [edition ledger](source_edition_evidence_20261209.md), applying
new evidence only to the dates/variables it actually covers.

| Declared cohort | Origins / historical component | Specific remaining evidence |
|---|---|---|
| NWM v2.0 | Six origins, January 23–April 8, 2021; matched v2.0 history | Production reach plus numerical/release lineage of history, issued forecasts and labelled fills |
| NWM v2.1 | 45 origins, April 23, 2021–December 25, 2022; matched v2.1 history | Same; historical archive release must cover April 23, not just later registry presence |
| GloFAS v2.2 | Nine origins; v2.1 consolidated history | Consumed forecast/history numerical edition, revisions, release and static-map applicability |
| GloFAS v3.1/v3.2/v3.3/v3.4 | 10/27/3/2 origins; v3.1 consolidated history | Same; exact December 14, 2022, 00 UTC release-cycle mapping remains unknown |
| CFS C1/C2/C3 × PRATE/SOILM1 | Six accounting cells: early history, 2011 pre-handoff continuation, post-handoff history | Six editions/releases; export-parent membership; precipitation operator; total/liquid water, layer and units; revisions and endpoint latency |
| Gauge and GEFS | Numerically qualified interfaces; source cohorts held | Retained numerical edition, revisions and deadline eligibility at the scope actually consumed |

For GloFAS, `operational`, acquisition in 2026 and process identifier 101 do not
identify every consumed 2021–2022 numerical edition. System releases and changes
to the hydrological model are distinct. Current auxiliary documentation stresses
version compatibility, but its live version/date wording is not wholly consistent.
Preserve the exact verified pre-v4 attachment identities and resolve applicability
against the appropriate version record; never follow the newest default map.
[CEMS auxiliary-data documentation](https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary+Data).

For CFS, reconcile `*.gdas.*` subset exports with the proposed `*.cdas1.*`
monthly parents rather than renaming them. The March 2011 boundary concerns
initialization, not every field's valid date. A monthly feed schedule without a
maximum historical delay does not establish a cutoff endpoint. Preserve the
early total-versus-liquid soil question separately from numerical conversion.

For the gauge, modern omission of legacy **91** is not a semantic decoding.
Distinguish numerical completeness, observation-quality eligibility, original
publication timing and later revisions. Select a quality/missing-response policy
only after reporting the effect on available dates, without choosing it by
forecast performance. The current approved/no-other-flag candidate is unadopted.

Review existing provider replies and archived institutional documentation before
making another request. Acknowledgments close no technical criteria. Any further
external message requires explicit recipient/content authorization. Do not wait
indefinitely for one provider: where evidence remains unobtainable, present the
specific reconstruction assumption or alternative study definition for an owner
decision; do not silently relax the historical-availability objective.

### D. Let the existing GEFS work finish under its present rules

1. Preserve original process ownership and the exact finite continuation. At the
   planning observation it was `WAITING_OLDER_SETTLEMENT`, maximum **nine metadata
   parents / 18 attempts**. It requires actual closed receipts, ledger settlement,
   source checks and stopped original owners; an index count alone is insufficient.
2. Preserve the continuation's **Friday December 11, 08:00 Pacific review** and
   **noon Pacific final expiry**. No new metadata child starts at/after review.
   Expiry is a terminal outcome, not permission to relaunch or kill the older
   collector. Its original deadlines and ledger remain authoritative.
3. Keep the denominators distinct: **173,600** older forecast-index tasks;
   **960** historical metadata parents for the first origin's **120-day**
   dependency set; a sample of **up to nine**; and the eventual **821 distinct
   d−2 historical weather target/issue pairs**, September 26, 2020–December 25,
   2022. The last requires **6,568 mean/control parents / 13,136 variable fields**
   before verified reuse. It ends at the final state day T; the gauge verification
   tail does not automatically extend historical weather preparation. No
   percentage is transferable between these inventories.
4. Review sample latency, headers, parent membership, index reliability, bytes,
   retained size and actual failure/quarantine cases. Cost the remaining metadata
   only after the sample; native historical extraction needs a separate plan.
5. Resolve the held future origin **2022-12-25** separately. Its exhausted field
   is the **December 24, 2022, 00 UTC control f504, SOILW 0–0.1 m**, target
   January 13, 2023; bytes **11205990–11300735**, inclusive length **94,746**.
   The origin has **188/224 complete parents and 376/448 proven fields**: enumerate
   all **36 remaining parents / 72 field slots**, including any reusable partial
   evidence and prior spending per key. Recovering this one exhausted field alone
   would not complete the origin. First inspect bounded exact-key retained caches,
   without loading arbitrary pickle objects. If recovery is insufficient, propose
   one new finite supplemental authority for the exact remaining dependency set
   or another defensible qualified route. Preserve both prior attempts and all
   **30,397** campaign attempts; never reset/restart the closed collector.
6. Every recovered/new field needs independent identity/decode checks and a **new
   composition proof** covering all missing dependencies and linking them to the
   original 50-origin PASS. Do not overwrite the original partial completion/
   exhaustion records or claim the old contract
   completed 51 origins. Do not substitute another issue/member without an
   explicit changed-source decision.

### E. Qualify representative pilots and price shared history

**Gauge:** retain the completed January 1993 month. Propose fixed contrasting
months **January 2010 and December 2022**, not favorable dates chosen after
inspection. Establish actual cadence, quality fields, pagination, response limits,
revision/overlap behavior, compression and time. They are diagnostic acquisitions,
not acceptance of full history. Declare exact request/body/header/retention/time
limits before either pilot and serialize new requests under the shared guard.

The complete gauge union calendar has **10,979 UTC days**, January 1, 1993–January
22, 2023, with final support at January 23, 00 UTC. The existing **361-month**
proposal shares **360 midnight boundaries**. Qualify paging before full execution;
dense sampling may require smaller fixed chunks. Do not assume a 10,000-feature
page contains a month or silently follow unbudgeted next-page links.

January 1993 used **1,473,416 body-wire bytes** and retained **91,558 lossless gzip
bytes**. Extrapolation to the full calendar at that cadence gives roughly
**522 MB body-wire / 31 MiB native gzip**, before reports, daily tables, headers,
failed requests and paging; a rough package estimate is **37 MiB**. Point-density
scenarios at five/one-minute cadence are approximately **1.57/7.83 GB body-wire**
and **99/470 MiB retained**, assuming similar compression. These are planning
scenarios, not measured history costs or an ETA. Replace them with stratified
pilot measurements and an explicit safety margin before admission.

**Historical weather:** qualify representative boundaries of each CFS cohort,
the 2011 initialization handoff, September 25/26, 2020 CFS/rolling-GEFS transition,
year/leap boundaries, and the exact early/modern spatial rule. Reuse already
qualified samples; request only missing evidence. Test units, interval completion,
precipitation accumulation/rate conversion, soil phase/layer and daily operator.
Model-system changes may yield distributional differences: diagnose them with
fixed overlapping support and physical summaries before proposing a correction.
Do not silently standardize away a quantity or source mismatch.

Precipitation carry-in **December 4–31, 1992** is the maximum existing antecedent
dependency. Prepare only the dates required by a selected feature recipe. It
does not extend the response-fitting history or imply additional soil carry-in.
Keep the original 31-member route distinct from the mean/control route when
costing historical metadata and native fields.

**Exit for accepted-history preparation:** an accepted physical/source recipe,
qualified interfaces, measured representative costs and one complete aggregate
request/storage allocation. Pilot success cannot authorize the remaining gauge
chunks or full weather history. If a source criterion remains held, retain the
useful diagnostic result and stop dependent accepted-history work. A separately
justified, budgeted current-edition coverage diagnostic can precede adoption when
it is necessary to resolve quality/coverage; keep source-eligibility flags false
and explain its benefit before spending on the larger diagnostic archive.

### F. Build one shared physical archive and a complete first-origin view

Store each qualified source/version interval once. Origin manifests reference
immutable shared chunks and eligible slices; do not create 51 copies of 1993-based
history. Keep raw physical inputs separate from optional feature specifications.
Cache derived features by input/recipe/scaling identity, not just an origin name.

Use the registered first calibration origin **2021-01-23** when its dependencies
pass. It must include:

- All calendar days from January 1, 1993 through T, actual source-specific issue
  and publication support, future targets T+1,…,T+28, units, masks and source
  version/physical-support identity.
- A qualified **day-T state bridge**. A complete UTC gauge day T requires the
  following midnight, so at T23:59 the final eligible complete day is at most
  T−1, possibly earlier because of publication. Advance the state calendar using
  explicit unavailable-response masks and eligible weather, rather than ending
  at T−1 and skipping directly to T+1. Other sources have their own endpoints.
- Evidence that the current input contract and actual consumer accept that bridge.
  Existing missing-response algorithm support alone is not enough if the reader
  still requires an observed response at T. Any necessary contract/reader change
  needs focused qualification before release.
- Actual forecast times/members, daily operators and endpoint support; distinguish
  available NWM horizon from missing longer leads. Never manufacture day-eight
  or 28-day support from an incomplete interval. Check the expected seven NWM
  and 51 GloFAS member identities and each member's actual issue/valid support
  against its applicable source contract, rather than only checking array width.
- Reproducible physical-to-feature definitions, lag/carry-in support and training
  scaling provenance. Fit centering/scaling only on the eligible historical
  prefix and apply the same constants to future values and all nine consumers
  under a common feature recipe. Apply the chosen feature operator to the declared
  physical mean representation; nonlinear features of a mean are not automatically
  means of member-specific features. Quantile level or model family must not
  change the physical observations provided for a common origin.

Use one small origin manifest plus compact daily tables and native/provenance
references. Losslessly compressed source responses preserve exact numerical and
quality information where needed. Retain whole-source hashes, request/ledger
receipts and decoded metadata. A hash of a discarded response cannot reproduce
its numerical values. Do not retain unnecessary replicated grids, per-fragment
logs, dense state-covariance trajectories or duplicate full-history objects.
Independently replay compression, overlap reconciliation and daily conversion
before accepting derived values.

### G. Qualify the actual current consumers without model fitting

Reuse the [current-reader reconciliation](current_weather_readback_reconciliation_20261210.md)
and existing synthetic nine-route tests as prior evidence. Qualify the complete
new bundle with the **current** reader and actual current source closure; do not
declare it accepted because the previous weather-only diagnostic passed.

For each of N/AL/exAL × U–T1/M–T0/M–T1, build the input/design objects without
fitting. Verify exact date, source, mask, units, physical-array identity and
declared forecast horizon. Verify direct-regression state names/order/readout,
transfer timing, M–T0 direct-regression retention and configured recursive forecast
evolution at the interface; do not rerun the completed inference audit unless
these paths actually change. Independent expected values must not be produced by
the same helper being tested. Any numerical controls required merely to construct
input/design objects use explicitly labelled fixture values, not newly selected
calibration settings.

Input qualification establishes data and interface correctness. It does not
measure empirical forecast skill, posterior approximation quality or the quality
of a statistical calibration choice. Those remain later stages.

### H. Expand qualified origin views and prepare the calibration handoff

After the first complete origin, qualify fixed contrasting cases around the NWM
v2.0/v2.1 boundary, GloFAS v2/v3 boundary, the unresolved December 14, 2022 cycle,
and the final origin. Expand only after a version/availability change is covered;
do not assume first-origin success certifies all cohorts. Maintain one 51-row
readiness table with per-variable status and exact reasons for each hold.

Release only an explicit qualified origin subset; do not silently delete or
reassign held origins. The final intended study release must account for all 51,
with any scientifically necessary scope change approved and documented.

The handoff contains the physical input release and evidence identities,
source/quantity/availability policies, model-interface qualification, retained
resource usage, unresolved decisions and permissible feature specifications.
Then agree the calibration protocol, candidate lambda/discount/prior/covariate
choices and compact fit-output contract. This plan selects none of those values.
Full-data replacement fits still require the owner's approval of a **named run
plan** after statistical and input decisions are complete.

## 4. Resource and overnight execution policy

The retained **12:22 Pacific** health snapshot reports:

| Resource | Observed use / requirement | Consequence |
|---|---|---|
| Ancillary logical bytes | 64,268,387 / 67,108,864 cap | About 2.71 MiB nominal headroom; new output competes with pending metadata work |
| Candidate logical bytes | 2,837,922,213 / 4,294,967,296 cap | Not a transferable ancillary allowance |
| Summary bytes | 1,989,009 / 16,777,216 cap | Separate classification; cannot hide native/ancillary evidence here |
| Physical free space | 82,423,119,872 B; required reserve 79,792,439,296 B | Approximately 2.45 GiB above the complete reserve at that observation |
| Older forecast obligation | Entire 40 GiB retained in the reserve calculation | Do not release it from index-completion percentages |

All four preparation roots count. Report logical and allocated disk separately;
the hard limits apply as defined by the existing checker. Include new stages in
that same accounting before writing runtime outputs. A fresh directory is not
a fresh allowance. Preserve existing metadata reservations/admission priority.

For the first implementation package, propose **at most 128 KiB of new compact
runtime review output**, referencing existing geometry rather than copying it.
Make a map only if its declared additional size fits alongside the pending
metadata commitment. Recheck admission immediately before writing; defer rather
than consume capacity needed by the existing continuation. Repository planning
prose is not a hidden location for native data or response archives.

Any larger pilot/full-history request needs an aggregate amendment specifying
scope, source-body and header bytes, attempts/retries, concurrent workers,
retention including failures/logs, peak memory, scratch, wall deadline and final
receipts. Cost both median and adverse measured scenarios. Keep the current
small caps until explicitly revised; do not delete protected evidence, move it
outside counted roots or reset counters to create room. Acquire sources serially
under the existing packet lock unless a separately checked concurrency change
is warranted.

| Overnight activity | Plan |
|---|---|
| Existing older inventory | Continue under its current authority; no duplicate launch or polling loop |
| Existing metadata continuation | Let its finite settlement/review logic run; assess actual receipt afterward |
| Offline physical/source review | Suitable while waiting; bounded small reads, maps/reports only if admitted, no untrusted pickle loading |
| New gauge/native/GIS acquisition | Conditional on exact source and prospective resource approval; never an automatic fallback |
| Source adoption, changed spatial recipe, calibration or fits | No unattended promotion; follow the explicit decisions below |

At the Friday review, report the settled scope, remaining tasks, uncertain bytes,
actual sample outcome and next finite action. If the older inventory is still
running, preserve that fact and the continuation's terminal reason. An extension
requires a separately justified decision; elapsed time is not approval. Give
an ETA only from several timestamped progress intervals, distinguishing forecast
indices, historical metadata and native preparation. Do not promise full-history
completion from one observed month or one metadata sample.

## 5. Focused checks required before accepting new work

These are proposed checks, **not tests executed by this planning update**.
Reuse existing cases; add only checks for changed behavior or unresolved concerns.

| Question | Independent check / deliberate failure case |
|---|---|
| Is the basin a valid gauge-specific reference? | Correct mainstem/outlet and split measure; full-resolution geometry; disconnected/invalid polygon and wrong-tributary cases must fail |
| Does native routing support the selected cell? | Hand-calculated small D8 graphs, pit/outlet, direction convention, cycle, missing neighbor and boundary escape; unknown support cannot become zero |
| Are candidate comparisons physically meaningful? | Area-nearest wrong river must fail; include/exclude reasons fixed before score comparisons; nested cells cannot become naive independent averages |
| Is reach attribution tied to the production version? | Native feature ID versus array index versus RouteLink; wrong-version/candidate cases; saved daily operator and finite alternate-reach fingerprints |
| Was the consumed edition eligible? | Exact issue/publication times and revisions; boundary-cycle UNKNOWN; later archive release and a current timestamp cannot pass an earlier cutoff |
| Is UTC daily aggregation correct? | Independent trapezoidal/Decimal examples; missing midnight, gaps, DST/local-day confusion, duplicates and conflicting chunk boundary values |
| Does the complete state calendar survive unavailable data? | Explicit day-T response mask, possibly earlier source endpoints, state through T and exact T+1 forecast; no date shift, invented response or unavailable input |
| Are forecast-weather inputs correct? | Native parameter/layer/unit/step and accumulation intervals; previous-day f720 support; independent mean/control arithmetic and representation bounds; missing member/field remains explicit |
| Are source transitions and features correct? | CFS initialization versus valid-time boundary, soil phase, rolling d−2 issue, leap dates and precipitation carry-in; incomplete antecedent support cannot silently pass |
| Is lean retention reproducible? | Gzip-to-native hash roundtrip, source/derived separation, overlap conflict refusal, exclusive writes and exact immutable origin slices |
| Do all nine consumers use the same release? | Physical values/dates/masks identical; expected state/readout order; source/code changes invalidate stale qualification |
| Are execution limits real? | Shared accounting before/after slow checks, cumulative failures/uncertain bytes, stopped-owner verification, exclusive lock, expiry and output-overflow refusal |

Run targeted tests appropriate to actual changes, then independent scientific
review of the new evidence. Preserve the existing numerical-library import
warning and its qualified scope; address it if a changed decoder path depends
on it. Do not rerun hundreds of unaffected cases repeatedly or treat more tests
as a substitute for missing physical/source evidence.

## 6. Decisions, reproducibility and completion

| Decision | Recommended treatment |
|---|---|
| Offline review, existing-code reuse, small targeted qualification | Proceed within the next explicitly implemented preparation scope and measured resource allowance |
| New acquisitions or supplement to an exhausted request | Exact finite scope and cumulative resource authority before execution; preserve original receipts |
| Spatial replacement, proxy product, quality/availability policy, unrecoverable-edition assumption | Present concrete evidence, alternatives and implications for owner decision before adoption |
| Material input/source change | Preserve old article/reference inputs; issue a new versioned release and qualify every affected origin/consumer |
| Calibration choices | Separate documented statistical protocol decision; no automatic parameter defaults from input preparation |
| Full-data replacement fits | Separate explicit owner approval of the exact named run plan remains required |
| External messages | Explicit recipient/content instruction; existing provider requests are not a general messaging authorization |

Each new implementation receipt must identify the reviewed plan version, code
commit plus any recorded dirty changes, environment, input hashes, source-cohort
scope, exact policy decisions, actual costs, output hashes and independent checks.
Save finite native evidence before interpretation so a failed scientific check
can be investigated offline. Record refusals and superseding qualifications
without overwriting old failed outcomes. Reuse the existing readiness contract
and source register; add narrowly scoped receipt fields only where the current
contract cannot express the new evidence.

Completion before calibration means:

- Accepted physical/source definitions with explained limitations and historical
  release eligibility for the explicit origin scope.
- Shared 1993-based physical history, required carry-in and verification calendar,
  with documented gaps/quality policy and source-specific availability masks.
- Actual eligible forecasts, including an explicit disposition of the missing
  final-origin field, and complete cumulative accounting.
- A reproducible common release, tested through the current reader and all nine
  model input/design consumers, without fits.
- One transparent readiness table for all 51 origins, fixed roles preserved,
  plus a measured storage/request budget and the separate calibration decisions.

The **next concrete package** should be A plus the retained-evidence portion of
B: consolidate the current matrix, establish the station/mainstem reference,
join the existing GloFAS area/LDD evidence, evaluate the finite physical candidates
and identify the smallest genuinely missing basin/network/edition evidence.
Develop C in parallel and allow D to run unchanged. Only then propose the exact
targeted acquisitions and amended storage allocation for E. This closes the
most consequential uncertainties before spending on long histories.

## 7. Evidence and reproduction entry points

- [Terminal reconciliation and execution](terminal_reconciliation_execution_20261210.md),
  `TERMINAL/health_snapshot.r01.json` and `software_qualification.r02.json`.
- [GloFAS coordinate/native-region investigation](glofas_ldd_coordinate_diagnosis_20261210.md)
  and [earlier geographic context](glofas_spatial_correspondence_20261209.md).
- [NWM reach evidence](nwm_reach_correspondence_20261209.md),
  [production metadata requirements](nwm_versioned_reach_metadata_20261210.md)
  and [archive HEAD results](nwm_parameter_archive_headers_20261210.md).
- [Source editions/publication](source_edition_evidence_20261209.md),
  [CFS six-cell requirements](cfs_evidence_closing_status_20261209.md),
  [future mean/control interpretation](gefs_mean_control_source_review_20261209.md)
  and [historical/future source disposition](weather_input_source_disposition_20261209.md).
- [Gauge month/calendar proposal](usgs_utc_history_pilot_20261210.md),
  [actual import continuation](usgs_import_qualification_20261210.md),
  [metadata continuation](qualified_metadata_continuation_20261210.md) and
  [four-root resource supervision](overnight_source_resource_supervision_20261210.md).
- [Current-reader readback](current_weather_readback_reconciliation_20261210.md),
  [feature preparation](feature_preflight_guide_20261209.md),
  [common-input qualification](common_input_qualification_next_plan_20261209.md),
  [readiness and named-fit decisions](weather_to_refit_readiness_20261207.md),
  and the current [mean/control input contract](../../config/weather_to_refit_mean_control_contract_20261209.json).

USGS basin parameter definitions and the current CEMS auxiliary page were
browser-reviewed on December 10, 2026. These documentary observations are not
new retained source-data captures, proof of historical publication, or a change
to the pinned numerical inputs. The older execution documents describe dated
states; this plan advances their remaining work rather than repeating tasks
that have already completed.
