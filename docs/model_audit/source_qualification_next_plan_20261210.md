# Next source-qualification stage before calibration

**Status: implementation plan, December 10, 2026, Pacific.** The original
planning snapshot below remains immutable. The subsequent user instruction
authorizes preparation, acquisition, monitoring and necessary decisions. Actual
attempts and results belong in the companion execution record; this document
specifies their scope and the evidence-led refinements below. Source adoption,
manuscript changes, statistical calibration and replacement fitting remain
separate from these preparation tasks.

The recommended route is to resolve **NWM reach/archive identity and GloFAS
native routing**, qualify the gauge interface, and close historical-edition
questions while the existing GEFS jobs settle. Then qualify one complete origin
with the actual current model readers before expanding the common release. A
successful download alone does not establish a valid forecasting input.

## 1. Verified starting point

Repository baseline: `5aa1cdf2660e7ebcefb277ab570a6ba30417c6eb` on main.
Article baseline: `b4a0b1f073dfb8658160ca4d98b8d29644b5c701` in
`Evironmetrics----Corrected-3`. Preserve the existing local `.gitignore` change
and untracked `docs/environmetrics_rejection_audit_20261107/` directory.

The [completed correspondence investigation](source_correspondence_execution_20261209.md)
is the preceding execution record, not an unfinished plan. Its 170 passing
targeted cases and independent reviews need not be repeated unless affected
code, evidence or assumptions change. All 50 protected original objects were
preserved; the current article and reference fits remain authoritative.

| Input or dependency | Evidence already established | What remains before acceptance |
|---|---|---|
| Gauge, USGS 11160500 | 43 distinct days captured; 40 numerically complete; 37 pass an unadopted approved-only quality candidate | Historical coverage, explicit quality policy, numerical edition and publication evidence; modern-interface overlap qualification |
| NWM | Version chronology and retained extraction evidence; v3 geometry puts historical ID 17682474 36.6 m from the gauge and bootstrap forecast ID 17684066 5.92 km away | Production-version gauge/network correspondence and the scalar archive's actual reach; edition, release, daily support and member completeness |
| GloFAS | All 51 forecast grids and both historical metadata records use 37.05, -122.05 | Native upstream area and routing correspondence; numerical editions/publication; December 14, 2022, exact implementation cycle |
| Future GEFS precipitation and soil | At the live observation: 22/51 origins collected, 28 pending, one held | Terminal numerical audit, per-origin availability and complete source qualification; the held exact request has exhausted its allowance |
| Older rolling GEFS | 99,968/173,600 index tasks visited; 27 origin inventories complete, including reused inventories; one task quarantined | Settled inventory and metadata qualification, followed by separately costed native historical preparation; indices are not native data |
| CFS historical precipitation/soil candidate | Fixed regional soil nodes and sampled native daily operators; six historical accounting cells and exports bound | Six numerical editions, six release bounds, early total-versus-liquid soil meaning and actual export/parent membership; unresolved monthly-feed latency conflicts |
| Common release and model interfaces | Existing bounded synthetic qualification covers all nine model variants | No origin accepted yet; a current-reader release receipt is required without rewriting old producer lineage |

Counts above are observations, not completion forecasts. The immutable planning
snapshot was captured at **00:21:32 Pacific on December 10**:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/
  source_qualification_planning_20261210_r01/planning_snapshot.r01.json
SHA-256 d3d95d4007870397bb590955ec6fad626c405e537c3ee49da672d0f0519891fe
```

It binds exact live-status bytes, the preceding handoff, code baseline, resource
observation and sanitized provider-thread observations. Active status files may
change after capture. The returned NASA and NCAR threads contained acknowledgments
and no technical answers at the read-only check; this is not a claim about all
mail. No raw email, credentials or tokenized links are retained in the snapshot.

## 2. Study definition and acceptance rules

Carry forward these settled choices:

- History begins **1993-01-01**. Preserve all **51 origins** and their **21
  calibration / 3 separation / 23 assessment / 4 illustration** roles.
- The information deadline is **T at 23:59 UTC**, with targets T+1 through T+28.
  Record source-specific eligible endpoints. A completed UTC observation for
  day T ends after this deadline; keep daily states through T and mask unavailable
  response likelihoods rather than shifting dates or inventing observations.
- Use actual eligible forecasts for future weather. The agreed GEFS candidate
  uses the previous day's 00 UTC issue and provider `(30*mean30+control)/31`.
  Do not describe this as independently reconstructed member paths or proof of
  every member's participation; existing capability flags remain false.
- Retain the fixed, soil-supported regional spatial rule and its early/modern
  nodes. Its early point is outside the contextual basin and represents a regional
  predictor. Do not choose a replacement cell using discharge performance.
- Keep the approved NWM historical version matching and labelled earlier-issued
  gap-fill exceptions. Each exception retains its actual issue, lead and version.
- Recovered original editions remain required for the NLDAS route. A CFS
  candidate or present-day converted archive is not automatically its substitute.
- All nine eventual model variants use the same accepted physical input release.
  Preserve direct regression plus transfer, the M-T0 direct regression, configurable
  near-static direct coefficients and recursive discount forecast evolution.

For every consumed source/date, assess separately: **extraction correctness,
physical support/quantity, numerical edition, and availability by the deadline**.
Record PASS only for the evidence's actual scope. UNKNOWN remains a hold; a
proven mismatch is distinguished from missing evidence. A modern current value,
implementation notice or current file timestamp cannot alone establish historical
availability of the consumed numerical edition.

Use source cohorts to avoid impossible evidentiary demands: an authoritative
processing/revision statement tied to the candidate can cover many dates and
origins. Historical daily checksums or the provider's original executable are
not mandatory. Conversely, one sample cannot certify an entire archive without
evidence connecting it to an unchanged cohort.

## 3. Work sequence and dependencies

| Stage | Work | Completion criterion |
|---|---|---|
| A | Freeze scope, resource reservations and live-job handoff | Preserved inputs/jobs; finite packets and stop conditions declared |
| B | NWM production-version reach identity, then archive attribution | Separate conclusions for gauge correspondence and saved-value provenance |
| C | GloFAS native fixed-cell support, then bounded routing context | Independently decoded upstream area/LDD and justified spatial conclusion |
| D | USGS modern-interface overlap and quality impact | Qualified parsing/integration and an explicit remaining-coverage proposal |
| E | Cohort-level edition/publication resolution | Evidence-to-origin coverage matrix with partial acceptance and precise holds |
| F | Close current GEFS jobs and qualify the historical metadata handoff | Actual settled scope, complete accounting, finite next action |
| G | Resolve historical weather physical/availability recipe; qualify finite boundary cases | Eligible quantity/operator/cohort recipe with no silent substitutions |
| H | Prepare one complete origin with current readers, without fitting | Reproducible common release and all-nine-model input checks |
| I | Expand only qualified origin views and hand off to calibration planning | Explicit 51-origin readiness matrix and costed preparation record |

B, C, D and E can be developed while F runs. Actual new network packets should
be serialized under the shared resource guard. G needs its applicable edition,
quantity and metadata evidence. H needs all source criteria for its selected
origin; I follows H. No stage quietly redefines a held source as accepted.

### A. Preservation, resources and timing

1. Record source/code hashes, protected originals, article HEAD, dirty user-file
   identities, active job sources and ledger prefixes before implementation.
   Use an isolated branch/worktree for implementation; never edit frozen running
   sources. Recheck preserved originals before a release or merge.
2. Reuse the existing storage/accounting checker. At the planning snapshot,
   candidate logical use was **1,318,215,891 B**, ancillary use **48,378,062 B**,
   summaries **910,122 B**, and free space **85,017,018,368 B**. After preserving
   the terminal auditor's **16 MiB** allowance, ancillary headroom was only
   **1,953,586 B** before this 10,835-byte snapshot and subsequent growth.
3. Preserve the shared **4 GiB candidate / 64 MiB ancillary / 16 MiB summary**
   limits and **74.3125 GiB** free-space guard across both existing common-input
   roots. Count new scripts, fixtures, responses, logs and snapshots too. Keep
   planning output below 256 KiB. Free disk space is not permission to exceed
   the smaller ancillary limit.
4. Before each packet, reserve its worst-case output and concurrent growth in
   addition to the terminal allowance. If it does not fit, defer the packet or
   present a concrete resource revision. Do not delete protected evidence, move
   files outside counted roots, reset counters or increase caps implicitly.
5. Retain the future collector's **December 10, 18:46 Pacific** hard bound and
   the terminal/metadata **December 10, 19:46 Pacific** finalization/wait bound.
   At 00:11 Pacific, a short recent older-index window suggested approximately
   25 further hours, potentially beyond that wait bound. This is a scheduling
   warning, not a reliable completion ETA; cached work and rate changes matter.
6. If the metadata watcher expires, preserve its terminal outcome. After both
   parents actually settle, inspect whether it made zero requests or consumed
   any allowance. Plan a fresh finite post-settlement assessment with inherited
   histories and remaining costs, if needed. Do not extend the old deadline,
   launch a competing inventory, or treat a new directory as a fresh lifetime
   request allowance. Existing code does not automatically implement this branch.

### B. NWM: establish location before proposing replacement inputs

1. Freeze both candidate IDs and retain the existing v3 result. Answer two
   questions separately: which production-model reach represents USGS 11160500,
   and which reach produced the saved scalar forecasts? The latter archive
   presently lacks reach IDs. A v3 geometric result does not certify v2.0/v2.1.
2. Seek production RouteLink/gauge-crosswalk evidence for operational v2.0 and
   v2.1, plus documented within-version changes. Later extend it to versions
   used by historical forecast fills. Extract `link`, downstream `to`, available
   upstream links, `gages`, coordinates/CRS, length, stream order and waterbody
   association for the candidates and short connecting chain. Obtain accumulated
   drainage area separately if absent. Unsuffixed parameter files and development
   exports remain unqualified until their production applicability is shown.
3. Fix the initial applicability dates before inspecting values: January 23 and
   April 8, 2021 for v2.0; April 23, 2021 and December 25, 2022 for v2.1. Shared
   static evidence can cover them only if its unchanged applicability is established.
4. Begin with metadata-only discovery. Inspect container, dimensions, ID/index
   relation, compression, chunking, missing values and available subset methods.
   Prefer true provider subsets or verified byte ranges. DAP array constraints
   require indices; they do not automatically filter on `link == ID`. Existing
   point helpers that load the entire feature vector are not tiny two-row reads.
5. Verify candidate indices by reading the corresponding ID values in each
   native object. If a national ID vector is necessary, cost and bound that
   separate phase first. No automatic national tarball, full-array fallback,
   large coordinate-pickle load or new full-geometry scan.
6. After metadata/layout qualification, cost an archive-attribution pilot: one
   native forecast object per main version, both candidate IDs, with exact issue,
   lead/member, units and time support. If affordable, reproduce one complete
   first-day member mean per version—eight native timestamps in the retained
   v2.0 cadence and 24 in v2.1, verified against each actual object. Reconstruct
   the saved article preprocessing for attribution; record the separate physical
   UTC averaging required for the prospective release. Do not compare an
   instantaneous sample with a saved daily mean.
7. Independently decode selected values and fix tolerances from storage precision
   and aggregation arithmetic before seeing agreement. Assess directed topology,
   official gauge association, intervening tributaries and drainage-area change.
   Proximity, an undirected connection or sample agreement alone is insufficient.
8. Conclude explicitly: supported correspondence; confirmed different location;
   ambiguous attribution; or missing version evidence. If a mismatch is confirmed,
   propose a bounded correct-reach recovery plan. Preserve existing values and
   never relabel them. Any intentional use of a different location needs a
   separate scientific decision before adoption.

### C. GloFAS: fixed cell, native drainage support and finite routing closure

1. Keep **37.05, -122.05**. Reuse all 51-grid checks and the contextual basin
   geometry. Pixel/basin overlap measures geographic context, not routed catchment
   identity. Do not conduct a performance-based neighboring-cell search.
2. Resolve actual attachment URLs, versions, lengths and object identifiers for
   the pre-v4 upstream-area and LDD products. ECMWF lists auxiliary products by
   GloFAS version; files must match the applicable configuration.
   [ECMWF auxiliary data](https://confluence.ecmwf.int/spaces/CEMS/pages/242067380/Auxiliary+Data)
3. Freeze a small request packet, then verify real `206 Content-Range`, exact
   lengths and stable object identity. HEAD advertising range support alone is
   insufficient. Parse only qualified formats. Unsupported CDF5/HDF5 layouts,
   excessive chunk reads or ignored ranges end the packet without a whole-file
   fallback. [Unidata byte-range guidance](https://docs.unidata.ucar.edu/netcdf-c/current/netcdf_byterange.html)
4. Independently verify coordinate order, longitude convention, cell indexing,
   scaling, fill values and units. Extract native upstream area and LDD at the
   frozen cell; retain official gauge drainage-area metadata locally. Reuse an
   already accounted capture or include its request in the frozen packet; no
   extra uncounted GET is implied. Report differences and plausible causes
   without an invented percentage pass threshold.
5. Only then cost a rectangle covering the retained basin context plus one-cell
   margin, capped initially at **9 × 9 cells**. Trace contributors using the
   documented LDD convention; check channels, pits, cycles and missing cells.
   Contributors reaching the rectangle boundary, or a potentially contributing
   missing/NoData neighbor, mean incomplete closure. Reject cycles and malformed
   codes rather than interpreting them as zero contribution. Hold incomplete
   results and cost a revised scope rather than silently expanding it.
   [PCRaster LDD reference](https://pcraster.geo.uu.nl/pcraster/4.4.2/documentation/pcraster_manual/sphinx/op_lddcreate.html)
6. Compare derived area with the native upstream-area field using its documented
   area construction. If that construction is unavailable, report a contextual
   check rather than exact equivalence. Keep native numerical extraction,
   geographic suitability and historical-edition evidence as separate conclusions.

### D. Gauge: qualify the modern interface before further coverage expansion

1. Preserve the two exhausted legacy attempts and all raw responses. Do not
   redownload the 43-day investigation. Use retained records as offline fixtures.
2. Qualify the current historical continuous-observation interface, not a
   latest-value endpoint. Official migration guidance identifies the v1 continuous
   collection and separates approval status from other qualifiers.
   [USGS migration guidance](https://api.waterdata.usgs.gov/docs/ogcapi/migration/)
3. Freeze at most two already-observed overlap days before seeing new values:
   one ordinary approved case and one early unresolved-qualifier case. Require
   parameter 00060 and metadata identifying the instantaneous point-observation
   series; do not silently select among multiple series. Reuse accounted station
   metadata where available. Verify discharge units, full UTC timestamps, exact
   boundary samples, ordering, pagination, duplicate handling, nulls, approval
   status and every qualifier. Configure a private API key only if required by
   the documented access policy; no credentials belong in Git or reports.
4. Normalize the modern response to the existing qualified quadrature input.
   Reuse integration unchanged. Compare raw samples and daily means independently.
   Current revisions may differ: retain both editions and quantify differences,
   rather than requiring false equality or overwriting the old response.
5. The overlap adds **zero coverage days**. An omitted modern flag does not decode
   legacy `[91]`, establish its acceptability or prove historical publication.
6. Recompute the quality-policy impact table before selecting a rule. Preserve
   unknown flags and source-specific masks; no interpolation or new endpoint
   bridging without a separate explicit rule and qualification.
7. Only after parser qualification, cost the missing-calendar acquisition in
   finite chunks, including necessary UTC boundary records. Deduplicate retained
   coverage and keep the 10,979-day required calendar, including missing/held days.
   A present approved observation is not proof of its historical provisional
   edition or release time.

### E. Resolve source editions and publication by cohort

1. Extend the existing ledger rather than create a competing registry. The 408
   hydrological unknown criterion instances are four requirements repeated across
   102 source-origin rows, not 408 independent provider questions. Group them by
   actual source, processing cohort, version, variable, date range and revision.
2. Bind consumed hashes, request selectors, extraction positions, exports and
   transformations to a numerical cohort. Separately obtain an authoritative
   release upper bound covering the consumed portion by each origin's deadline.
   Record contradictory and negative evidence as well as confirmations.
3. NWM retrospective v2.1 evidence must address the first applicable origin,
   **April 23, 2021**; operational deployment alone does not date the retrospective
   release. Keep historical fill editions and their exceptions explicit.
4. For GloFAS, resolve the **December 14, 2022, 00 UTC** release-day ambiguity and
   consolidated-history editions. Process identifier 101 alone cannot distinguish
   the retained minor releases. The June 2021 issue-date overlap is not proof of
   exposure to the access-label incident when actual acquisitions were in 2026.
5. For CFS, retain C1/C2/C3 × precipitation/soil cells. Resolve early total versus
   liquid water, `gdas` export versus `cdas1` parent membership, correction scopes
   and publication bounds. A sufficiently early bound for the common prefix can
   cover all later origins; late evidence may qualify only later origins.
6. Review genuinely new provider answers against a short closing checklist.
   Existing acknowledgments close no technical criterion. Do not send repeated
   generic requests. The NASA helpdesk transition is a contact-delivery question
   if follow-up becomes necessary, not evidence about the data. External follow-up
   requires the specific messaging authorization applicable to that action.
7. Set a finite decision review after the independent packets and parent jobs
   settle. If evidence is still unavailable, present the exact unresolved cohort
   and three explicit options: continue its hold, qualify a specified alternative,
   or approve a revised study assumption/scope. Do not infer assent to any option
   or wait indefinitely without a concrete decision record.

### F. Close GEFS collection and historical metadata work correctly

1. Let the existing future collector, older index controller, terminal auditor
   and metadata watcher operate under their frozen authority. Read health/status
   without editing, restarting, retrying exhausted requests or launching duplicates.
2. Treat process exit, settled collection, numerical replay and source eligibility
   as distinct results. Require the terminal auditor's actual atomic result and
   `numerical_terminal_accepted` for its covered scope. Preserve partial/held
   origins and full request/uncertain-byte histories.
3. The metadata watcher currently has made no acquisition requests. It depends
   on both parent settlements and has a finite wait bound. Apply the timing
   branch in A; never claim it has completed simply because the future collection
   closes. Quarantined indices do not authorize native downloads.
4. If a follow-on is needed, freeze a new one-shot post-settlement packet only
   after auditing the old outcome and actual expenditure. The existing metadata
   ceilings—128 MiB body, 32 MiB headers, 1,896 one-pass requests, 24 MiB retained,
   one worker, 7,200 seconds total and 120-second pilot—are inherited ceilings,
   not a new allowance or proof of fit within the tighter shared ancillary cap.
5. Reconcile each origin/date/variable's inventory with initialization, valid and
   interval times, quantity/layer, provider statistic, member convention and
   publication evidence. Metadata completion precedes a separately costed native
   historical campaign; it does not itself recover the historical covariates.

### G. Historical weather: resolve the recipe before full-history extraction

1. Reuse existing native day probes and fixed spatial choices. Do not repeat
   already reproduced transition messages or search cells by apparent predictive
   success. Confirm early/modern soil quantities describe compatible physical
   water contents before fitting any alignment or interpreting differences as bias.
2. Retain the existing fixed spatial/operator recipe, or document a concrete
   scientific revision if evidence contradicts it. Evaluate daily precipitation
   accumulation/units, four soil right-endpoint samples and their mean, issue/valid
   timing, source splice and deterministic feature construction independently.
3. Freeze finite diagnostic dates by their physical/calendar questions: wet/dry,
   wetting/drying, source splice and processing boundary. Historical-eligibility
   holds travel with each diagnostic. A currently accessible structural diagnostic
   does not become an eligible calibration record by relabelling it.
4. Preserve known cadence failures: selected March/July 2021 and January 2022
   monthly CFS parents cannot simply be declared available at their early origins.
   Qualify an actually available feed or retain the hold. The September 25, 2020
   CFS-only comparison does not authorize a pre-contract GEFS version/member query.
5. Include **December 4–31, 1992 precipitation** only where selected antecedent
   features require that maximum 28-day carry-in. Prove its actual parent, edition,
   interval support and availability; do not infer extra soil carry-in. Keep raw
   precipitation history so alternative preregistered windows remain possible.
6. Assess physical plausibility, missingness, seasonal structure, overlap and
   source discontinuities without using assessment-origin outcomes to select a
   weather correction. These diagnostics qualify inputs; they are not completed
   statistical calibration. Any learned alignment requires its later training-only
   protocol, chronology and uncertainty discussion.
7. Once the recipe is eligible, inventory unique required parents and points,
   estimate source-response bytes, scratch/retained use and time from observed
   pilot costs, and prepare a finite resumable full-history extraction plan.
   Do not launch it from an unqualified index or an assumed file size.

### H. One complete origin, current readers, no fitting

1. Target the first registered calibration origin, January 23, 2021. If it cannot
   qualify, retain its exact holds and report later-origin readiness separately.
   Any changed study scope or origin roles require an explicit decision, not
   automatic selection of a more convenient origin.
2. Assemble physical-scale history, forecasts and metadata from deduplicated
   immutable assets. Keep source-specific eligibility masks and endpoints,
   exact daily supports, original members/means and missingness. Never create
   a missing covariate with a response mask or an unapproved interpolation.
3. Bind a fresh receipt to the actual current model-input readers. The live
   collector's older frozen R validator remains its true producer lineage.
   The current refusal `actual_consumer_differs_from_bound_current_code` is a
   valid guard. Preserve it: execute the current readers against the closed
   audited assets and record that new preparation separately. Do not retroactively
   attribute an old conversion to new code or introduce a generic compatibility
   exception. Re-derive compact weather summaries if required, without fitting.
4. Check all nine model input views for equal physical values/calendar/masks,
   permissible horizons, correct state/design dimensions and optional feature
   ordering. Direct regressors and transfer inputs must come from the same
   release. Apply centering/scaling only from eligible history and preserve the
   mandatory feature preflight; do not choose the feature specification here.
5. Exercise failures that matter: changed source identity, out-of-deadline input,
   incomplete day/member support, unavailable covariate and stale reader receipt.
   Preserve the existing restriction on wholly absent quantile-source history
   and masked historical latent sampling; do not promise unsupported behavior.
6. Require independent numerical readback, schema/readiness checks and exact
   provenance from native support to reader output. Validate physical values
   before nonlinear transformations, then transformations and summaries. Reuse
   unaffected inference fixtures; no new inference or full-data fits are needed
   to certify this data preparation.

### I. Expand and hand off without duplicating large data

1. Extend the successful recipe by source cohort and unique parent/day. Store
   shared histories once, with compact origin manifests selecting eligible slices;
   do not save 51 duplicate histories or full posterior/latent arrays.
2. Preserve sufficient provenance for replay: requested native subsets, response
   headers/identity, code/environment, daily operators, flags/masks, transforms,
   source-release evidence, reader receipt and compact checksums. Do not claim
   whole-file checksums or complete member reconstruction when only subsets exist.
3. Produce a **51 × required-source readiness matrix**, showing complete,
   incomplete, physically inconsistent and evidence-held scopes separately, with
   exact missing dates/fields and costs. Keep every registered origin visible.
4. Stop at a documented input release and calibration handoff. Inputs, lambda,
   discounts, priors including c/epsilon, selection rules and calibration budget
   are later decisions. Future selection must preserve the registered roles and
   chronology. Full replacement fits for all nine models require separately
   named approval; retain current fits and article until that authorized stage.

## 4. Proposed finite packets and checks

These are **planning envelopes**, not launched work or fresh lifetime allowances.
Each implementation must freeze exact requests/conditional selectors and pass
the shared worst-case resource check immediately before execution.

| Proposed packet | Maximum initial envelope | Stop or next decision |
|---|---|---|
| NWM metadata discovery | 4 requests; 256 KiB bodies; 64 KiB headers; 384 KiB retained; one worker, 180 s | Development/unknown edition or unsupported access remains held; cost ID vectors/native fingerprinting separately |
| GloFAS metadata/header/fixed-cell packet | 12 requests; 104 KiB bodies; 192 KiB headers; 384 KiB retained; one worker, 180 s | Freeze attachment URLs; unsupported container/range or changed object stops; regional routing is separate |
| USGS two-day overlap | 4 requests; 304 KiB bodies; 64 KiB headers; 512 KiB retained; one worker, 180 s | Include metadata/pages within the same limits; incomplete pagination stops without claiming overlap completion |
| Offline planning/ledger observations | At most 256 KiB new planning output | Reuse prior evidence and schemas; no copied mail bodies or parallel registry |
| NWM native attribution, GloFAS routing region, full historical coverage | No body/storage/time allowance selected yet | Derive finite envelopes from qualified layouts and observed costs first |

The four initial maxima total **1,536 KiB retained**, below the observed headroom
only before ongoing growth; this arithmetic is not a launch preflight. Reserve
logs, fixtures and code within each packet, avoid simultaneous native pilots,
and defer if actual headroom is smaller. No hidden client I/O, unrecorded redirects,
automatic retries, unlimited pagination or whole-file fallbacks are permitted.
Charge uncertain/interrupted response exposure conservatively and carry it forward.

Tests should target new risks, not reproduce every existing suite:

- **Transport/layout:** ignored/malformed ranges, wrong content lengths, generation
  changes, truncated responses, redirect/attempt accounting, deadlines and partial
  charges; ID versus position, endian/scaling/fill handling and an independent
  decoder for actual pilot values.
- **Spatial:** NWM directed links and version applicability; GloFAS LDD conventions,
  known small synthetic contributor sets, pits/cycles and truncated boundary closure.
- **Gauge/time:** unit conversion, UTC/day boundaries, timezone offsets, duplicate
  or missing samples, pagination, approved/provisional/unknown qualifiers and
  unchanged quadrature. Historical revisions are recorded rather than concealed.
- **Evidence:** cohort/date coverage, no release-date extrapolation, exact-cycle
  uncertainty, later-only partial acceptance and diagnostic-versus-training masks.
- **Reader/release:** all-nine physical input parity, transformation ordering,
  complete feature dependencies, history-only scaling and expected refusal for
  stale identities or unsupported missingness.

Use existing environments and independent compact fixtures. Save failed attempts
and final corrections; count distinct passing cases without rebranding reused
tests as new. Expand testing only for changed behavior or unresolved failures.

## 5. Documentation, reproducibility and completion

For implementation, maintain one plan/execution pair and extend the existing
source register and readiness tools. Each finite packet needs: declared scope,
exact source/code identities, environment, requests and caps, append-only accounting,
immutable outputs, acceptance result, independent review and remaining requirements.
Use fresh versioned output paths with refusal to overwrite. Keep large data outside
Git; commit compact code, tests and evidence references. Preserve failed histories.

Before merging an implemented stage, verify the isolated diff, affected checks,
protected originals, current remote head and merge status. Do not rewrite shared
history or edit the nested article for this preparation. A new execution report
must distinguish proposed, attempted, captured, numerically verified and accepted
work. Under the implementation instruction, the reviewed plan and
execution record are committed together after the affected checks. Earlier
execution records remain unchanged.

Completion of this pre-calibration stage means an accepted physical/temporal
recipe, complete required coverage for each accepted origin, scoped edition and
availability evidence, a current-reader no-fit release, reproducible accounting,
and an explicit readiness matrix. If provider evidence cannot be obtained, report
the held scope and concrete alternatives for decision; do not certify completion
merely because downloads or software tests finished.

**Recommended next implementation package:** A plus NWM metadata discovery,
GloFAS fixed-cell packet, USGS two-day overlap and the offline cohort matrix;
develop these while preserving the existing GEFS jobs. After their measured
results and parent settlements, choose the bounded native/history work. This
orders decisions before costly acquisition and leaves statistical calibration
and all replacement fits for their separate later authorization.

## 6. Refinements justified by actual preparation evidence

These revisions are explicit additions to this plan, not changes to frozen
past authorities or historical results.

1. **Modern gauge continuation.** The initial metadata response identifies one
   Instantaneous/Points discharge series with statistic code `00011`. The first
   adapter incorrectly required the legacy code. Correct the parser using the
   captured metadata, retain its stopped first receipt, and request only the two
   unattempted days under the same cumulative four-request, 304 KiB body, 64 KiB
   header and 512 KiB retention limits. Do not retry metadata. The two-day scope
   remains an interface qualification with zero new calendar coverage.
2. **Two-root resource closure.** Independent review found that the first root
   helper inherited an older authority omitting the second preparation root.
   Count both roots explicitly without editing the running authority. Preserve
   the old snapshots and attach the correction: the omitted root contains
   18,354 B. The corrected actual limits pass; this does not retroactively turn
   old snapshots into complete two-root measurements.
3. **Finite observation.** Run a local-file-only observer every 60 seconds until
   December 11 at noon Pacific at the latest. Its atomic status has an 8 KiB
   limit and status-plus-pending allocation of 16 KiB. Reserve this allocation
   before launch; subsequent replacements enforce actual hard caps and report
   low acquisition headroom without starting downloads or stopping the original
   jobs. Source qualification and collection completion remain separate.
4. **Measured terminal closure.** New acquisition guards reserve the terminal
   auditor's full 16 MiB while it can still write. Release only its unused
   reservation after an atomic completion, a stopped original auditor process
   and measured stable output within its bound. Already written bytes remain
   counted. A closed HOLD can release unused output capacity while its scientific
   hold remains unchanged. A draft, live owner or over-bound output cannot do so.
5. **GloFAS coherent-response alternative.** The original packet found an absent
   ETag and an implausible 1970 Last-Modified, and stopped without native ranges.
   Preserve that result. Rather than treating that timestamp as identity, qualify
   an explicit new phase using one entire, version-pinned response per small
   static object. Compute the complete response hash in memory; retain only the
   actual CDF header, coordinate evidence, fixed scalar and finite regional subset.
   No complete file is written to disk. This expressly revises the earlier
   no-whole-file approach because a coherent complete response supplies stronger
   current-byte identity than unbound partial reads from this server.
6. **Revised GloFAS bounds.** Carry the previous two requests, 2,044 body bytes
   and 1,758 header bytes forward. Permit only three new requests: the previously
   unattempted upstream-area GET, LDD attachment metadata GET and version-pinned
   LDD GET. Cumulative ceilings are five requests, 32 MiB body and 80 KiB headers;
   one worker, 300 seconds of acquisition, 15-second external cleanup, peak RSS
   at most 128 MiB and a new 128 KiB retained packet. A smaller 96 KiB envelope
   was considered, but the measured source and evidence requirements favor
   retaining the safer 128 KiB bound and waiting for capacity. The known
   upstream-area length is 21,642,012 B. The exact LDD metadata size must fit
   the remaining cumulative body allowance, including prior costs. The earlier
   8 MiB estimate is replaced by that explicit remaining-allowance rule before
   acquisition authority; request count, cumulative bytes and memory limits
   remain unchanged. LDD metadata has an 8 KiB cap. No retries, full-array
   decoder copies or unsupported-format fallback. Historical editions and
   publication remain unresolved regardless of successful current-byte decoding.
7. **Native spatial scope.** Check full coordinate vectors in memory and retain
   their hashes plus exact selected/edge cuts. Normalize coordinate orientation
   before LDD tracing. Fix any 9 × 9 region from the existing basin context and
   margin before inspecting field values. A missing field, unsupported CDF
   container, cycle, reachable missing neighbor or contributor on the boundary
   produces the appropriate partial/held result, not a silent change of cell.
8. **Scheduling and reporting.** A failed joint-reservation preflight starts no
   acquisition. If the new static packet cannot fit, use a source-bound,
   single-use resource waiter polling at most once per minute until December 11
   noon Pacific. The waiter performs no HTTP until the exact packet and terminal
   reservation fit, then supervises at most one 300-second acquisition with
   15-second cleanup. It inherits costs and cannot restart or retry. Do not
   increase the shared 64 MiB ceiling or
   consume the active terminal reservation. Root reporting may use up to 320 KiB
   to retain the additional source revisions, reviews and corrective records;
   every actual byte remains subject to the shared hard caps. This increases
   the stage's documentation allowance, not a native download or fit allowance.
   Fixed local diagnostic reports of at most 16 KiB use that reporting allocation
   and actual hard-cap checks; they cannot launch acquisition. The component
   candidate can be validated in memory with a reproducible digest while full
   materialization waits for its joint capacity check.

The compact cohort table has 22 shared closing groups for the same 408
hydrological criteria. It is a work organization table, not proof that every
member of a proposed cohort has already been identified. The conservative
51-origin/nine-required-source matrix keeps every source held until its actual
criteria pass. Neither output justifies skipping the source gates before a
first-origin current-reader release or full-history preparation.

## 7. Existing evidence to reuse

- [Completed source correspondence](source_correspondence_execution_20261209.md)
  and [its refined plan](source_correspondence_plan_20261209.md).
- [NWM spatial findings](nwm_reach_correspondence_20261209.md) and
  [GloFAS fixed-cell findings](glofas_spatial_correspondence_20261209.md).
- [Edition/publication ledger](source_edition_evidence_20261209.md) and
  [historical weather decisions](weather_input_decision_handoff_20261209.md).
- [Gauge continuation](usgs_unattempted_month_20261209.md),
  [quality impact](usgs_quality_policy_impact_20261209.md) and
  [coverage investigation](usgs_utc_coverage_expansion_20261209.md).
- [Current consumer/source-lineage limits](independent_input_qualification_execution_20261209.md)
  and [all-nine bounded consumer qualification](model_consumer_qualification_execution_20261208.md).
- [Common release execution](common_input_release_execution_20261209.md) and
  [weather feature dependencies](weather_feature_dependency_envelope_20261209.md).
- NWM primary definitions: [NOAA parameter README](https://www.nohrsc.noaa.gov/pub/staff/keicher/NWM_live/NWM_parameters/README.txt)
  and [NCAR WRF-Hydro technical description](https://ral.ucar.edu/sites/default/files/docs/water/wrf-hydro-v511-technical-description.pdf#page=88).
  These define useful fields; neither alone certifies a candidate production file.
