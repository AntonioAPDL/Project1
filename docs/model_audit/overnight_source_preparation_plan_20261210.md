# Overnight source preparation and input-release plan

Planning record, December 10, 2026, Pacific. This document schedules the next
pre-calibration work; it does not launch jobs, change running controllers,
adopt sources, select statistical parameters or authorize replacement fits.

**Recommendation:** finish the two existing GEFS jobs, resolve the small
source-definition questions in parallel, and prepare finite historical
extraction packets. Acquire a full history only after its own pilot, source
and resource checks pass. A productive overnight run need not wait for every
other source, but it must have an independently defensible scope.

This continues the [reviewed source plan](source_qualification_next_plan_20261210.md)
and [completed execution record](source_qualification_execution_20261210.md).
Those completed investigations are reused, not repeated. The additional work
below is proposed. Existing jobs retain their original authority.

## 1. Verified starting point and important distinctions

The planning baseline is main
`74412a7af8a62f79b02bff8f0c809cb2065768aa`. Read-only observations at
**01:22–01:25 PST, Thursday, December 10** establish:

| Workstream | Actual progress | What the count means |
|---|---|---|
| GEFS future mean/control collection | 26/51 origins collected; 24 pending; one held, December 25, 2022 | Candidate 28-day precipitation/soil forecasts; not 26 accepted input bundles |
| Older GEFS full-member forecast index inventory | 102,656/173,600 tasks visited at 01:20; 102,784 at 01:22; 28 complete origin plans, including 16 reused | Index ranges for 50 registered forecast origins; not historical weather coverage or native field recovery |
| GEFS terminal audit | Waiting; no atomic completion or final assessment yet | A live process does not establish numerical acceptance |
| First-origin rolling-history metadata waiter | Waiting; no acquisition directory or requests observed | Its 960-parent dependency set covers 120 historical days, not all 821 historical days |
| Revised GloFAS static capture | Capacity queue waiting; no native start or new native request | The finite queued capture is implemented; scientific interpretation awaits its receipt |
| Modern gauge interface | Two days / 194 readings exactly reproduce retained legacy values | Interface and arithmetic qualification; adds zero new coverage days |
| NWM production metadata | Four requests completed; catalogue/README retained, update empty, old route 404 | Production network versions and scalar-archive reach attribution still unresolved |
| Common input release | Zero accepted origins | Source evidence and a current-reader execution remain required |

There are **three different GEFS tasks**. The current mean/control collector
prepares future forecasts. The older member-level job inventories the original
forecast objects. The deferred historical task investigates daily rolling
issues. Finishing either forecast job does not produce the 1993-onward weather
history.

The required source classes remain CFS historical precipitation/soil, GEFS
future precipitation/soil, GEFS rolling historical precipitation/soil, GloFAS,
NWM and USGS. The 51 × nine-source matrix is a conservative readiness summary,
not 459 independently audited bundles.

### Study and preservation rules

- Keep history beginning January 1, 1993, all 51 origins and their 21
  calibration / three separation / 23 assessment / four illustration roles.
- Keep the information deadline at **T 23:59 UTC**, with T+1 through T+28
  targets and the permitted shorter horizon for each product. A complete UTC
  observation for day T is not available merely because the state calendar
  includes T; preserve source-specific response masks and eligible endpoints.
- Preserve article revision `b4a0b1f073dfb8658160ca4d98b8d29644b5c701`, reference
  fits, all 50 protected original objects and the six protected user files.
  The existing `.gitignore` change and rejection-audit directory are user work.
- Keep actual weather forecasts and the qualified prior-day 00 UTC candidate.
  The mean/control representation is `(30 × provider mean30 + control) / 31`.
  It does not reconstruct member paths or prove every historical member's
  participation. Retain the false capability flags where those claims lack proof.
- Keep fixed spatial definitions and physical operators. The early soil node
  about 18.2 km from the gauge is a regional predictor; it is not a basin mean.
  Do not choose cells, transformations or source recipes by assessment outcomes.
- Retain the requirement for recovered original NLDAS editions. CFS remains a
  candidate with separate evidence requirements. Missing provider evidence
  does not silently authorize a changed study assumption or alternative source.
- Full-data replacement fits require separately named owner approval and must
  eventually cover all nine variants. No fitting belongs in this overnight plan.

## 2. Overnight schedule and actual dependencies

All local times below are **PST, UTC−08:00**. This plan spans the remainder of
the current night and the following night because the longer index inventory
is unlikely to finish before Thursday morning.

| Window | Work to prioritize | Required outcome or branch |
|---|---|---|
| Thu Dec 10, now–08:00 | Existing GEFS forecast collection and member-level indices; existing terminal audit, metadata waiter, local observer and GloFAS queue | Preserve progress, request histories and exact holds. Prepare source questions, cost manifests and offline fixtures without additional acquisition |
| Thu 08:00–18:46 | Continue existing jobs within their own limits; review any genuinely new source evidence; qualify the proposed next packets before unattended use | Decide which finite packets actually fit. Do not reserve new work using filesystem free space alone |
| Thu by 18:46:06 | Existing future-collection hard bound, `2026-12-11T02:46:06.410445Z` | Inspect actual monitor/worker settlement and partial scope; do not manufacture all-51 completion |
| Thu by 18:51:06 | Existing terminal waiting bound, `2026-12-11T02:51:06.410445Z` | Distinguish ending the wait from completing the subsequent numerical assessment |
| Thu by 19:46:06 | Existing terminal/metadata final bound, `2026-12-11T03:46:06.410445Z` | Read atomic terminal result. Preserve a timed-out metadata waiter; do not extend its old deadline |
| Thu 20:00–Fri Dec 11, 08:00 | Longer member-level index inventory; conditional GloFAS capture; a newly qualified finite historical-metadata continuation only after both parents settle | Likely critical overnight window. Continue independent branches; a held source blocks only its dependants |
| Fri 08:00–12:00 | Close completed ledgers, interpret captures, finish eligible finite packets and publish the readiness/cost report | Existing local observer and GloFAS queue end by Fri noon, `2026-12-11T20:00:00Z`; their expiry is not completion of all work |

Recent retained index progress over approximately one and two hours gives
0.70–0.75 tasks/second. At the 01:22 observation, that projects completion
around **Friday 03:45–05:30 PST**, if service and task costs remain similar.
This is a planning estimate, not a guaranteed finish or a hard deadline.
Reused plans must not inflate the measured throughput.

Recent future-origin completion intervals of about 15–20 minutes suggest
roughly **Thursday 08:00–10:00 PST** for its remaining eligible collection,
with substantial uncertainty. The held origin remains held. These estimates
do not alter either job's source, request or resource limits.

**Timing correction:** inspection of the imported older controller finds no
overall 48-hour wall-clock stop. Do not describe Friday 11:03 as an existing
deadline. The proposed **supervisory review time** is Friday 08:00 PST. If it
is still running, record a visible HOLD and block new dependent work. Its
parent signal handler terminates the child group and can escalate after ten
seconds; that is not a qualified request-boundary checkpoint. Before automated
stopping is allowed, independently qualify interruption, process identity,
partial receipts and ledger settlement. Do not assume signal delivery creates
a clean ledger. A terminated or unsettled parent cannot satisfy the metadata
success gate. No new supervisor or stop action is installed by this document.

The historical metadata waiter will probably expire before the older parent
finishes. This expected timing mismatch calls for a **new finite handoff after
settlement**, not duplicate workers, an automatic restart or a rewritten expiry.
If the existing waiter actually acquires first, its real outputs and expenditure
take precedence over this anticipated branch.

## 3. Resource gate before adding any overnight work

At 01:22, ancillary retained data were approximately **51,299,733 B**.
The 64 MiB cap leaves 15,809,131 B before future obligations. The still-active
16 MiB terminal reservation makes acquisition headroom **−968,085 B**. Thus
new acquisitions are currently blocked, although actual retained data remain
below the hard cap. The existing GloFAS queue correctly waits.

Both preparation roots must be counted:

```text
project1_ucsc_phd_runtime/common_input_release_20261209_r01/
project1_ucsc_phd_runtime/common_input_qualification_20261209_r01/
```

Before every new packet or wave:

1. Measure candidate, ancillary, summary, scratch, allocated and free space
   using the corrected two-root profile. Preserve the existing 4 GiB candidate,
   64 MiB ancillary, 16 MiB summary and 74.3125 GiB joint free-space requirements.
   Ancillary and summary caps are separate constraints within the wider profile;
   do not add their apparent headrooms as interchangeable allowances.
2. Reserve remaining output from existing producers, final receipts, logs and
   atomic temporary files before allocating a new packet. Existing snapshots
   are not promises of unchanged headroom.
3. Release the terminal's unused reservation only after atomic completion,
   the original owner has stopped, and stable measured outputs establish closure.
   Retained bytes continue to count. Closure with HOLD may release unused
   storage, but it does not grant numerical or source acceptance.
4. Charge new code freezes, fixtures and reviews as well as data. Keep the
   current stage's root-report ceiling at 320 KiB; do not append large logs.
5. Serialize additional native acquisitions, initially one worker. Do not
   increase the existing collectors' concurrency or interfere with their locks.
6. If a packet cannot fit its worst-case incremental retention plus remaining
   obligations, shrink its scientific scope into a finite independently useful
   wave, defer it, or propose a new explicit resource allocation. Do not delete
   protected evidence, move it outside counted roots, or silently raise a cap.

Even if the terminal reservation disappeared immediately, the observed maximum
headroom would be only about **15.08 MiB**, before remaining growth. The metadata
packet's nominal 24 MiB retained ceiling therefore does not fit. Derive a smaller
wave from actual pilot costs and leave closure margin; neither 24 MiB nor an
arbitrary smaller number is an automatic new allowance.

There is a further **existing-work conflict**, beyond new packet admission.
Retained future index plans are about 446,100 B each. A conservative allowance
for 24 further plans is 10.21 MiB, with summaries/proofs raising projected
remaining growth to roughly 11–12 MiB before terminal outputs. Thus even the
15.08 MiB apparent residual cannot be assigned to historical metadata.

The older future monitor's frozen ancillary profile omits later common-input
roots; the newer terminal/observer guards include them. Do not claim that the
old monitor alone guarantees the corrected combined cap. The next implementation
must reconcile worst-case remaining growth and closure, qualify a combined
admission/supervision check, and retain an explicit resource HOLD if the total
cannot fit. Do not hot-edit the active producer or describe an untested interrupt
as safe unattended recovery. Existing actual-cap checks are not a reservation
for every producer's maximum future output.

## 4. Work packages, in priority order

| Overnight work | Present readiness | Admission rule |
|---|---|---|
| Future GEFS collection and older forecast indices | Already running | Preserve their authorities; reconcile combined resources and closure |
| GloFAS static capture | Implemented and queued | Existing capacity guard; one attempt sequence, then scientific review |
| Rolling historical metadata | Implemented waiter, timing/capacity hold | Settled parents, terminal PASS, audited old outcome and smaller costed finite wave |
| UTC gauge missing-calendar collection | New pilot/extraction package needed | Interface qualified; pilot, explicit diagnostic scope and aggregate budget first |
| NWM native correspondence/recovery | Not ready | Production edition, correct reach and supported access/layout first |
| CFS prefix and native rolling history | Not ready for full extraction | Physical definition, edition/availability, pilot and measured full costs first |
| One-origin reader release and eligible expansion | Conditional | Accepted applicable source union; actual readers, no model fitting |

### A. Settle existing GEFS work without duplicating it

Keep the two collectors and their frozen configurations unchanged. Verify
process identity, heartbeat freshness, task advancement, bounded logs, free
space, request settlement and held scopes using existing status files. The
December 25, 2022 future request has exhausted its two lifetime attempts; do
not make a third GET. Keep the older job's single declared quarantine and stop
on any additional structural failure under its existing rules.

At closure, distinguish collection, native completeness, numerical replay and
source eligibility. Numerical acceptance requires the terminal auditor's atomic
completion, its bound assessment and `numerical_terminal_accepted: true` for the
actual covered scope. A process exit or a draft PASS is insufficient. Retain
partial successful origins without presenting them as all-51 acceptance.

**Overnight value:** these are already the substantial, justified long jobs.
Do not fill available hours with duplicate collection or repeated fitting tests.

### B. Use the already installed GloFAS capacity queue

The existing queue may launch its one native capture when its actual resource
guard permits it, with enough time before Friday noon for 300 seconds plus
15 seconds cleanup. It inherits the first two requests and permits only three
additional GETs within five cumulative attempts, 32 MiB body, 80 KiB headers,
128 KiB new retention and a 128 MiB calculated working-buffer ceiling. The
independent global-sized fixture peaked at 104,160 KiB RSS; actual native-run
peak RSS needs separate measurement. The queue's existing buffer check is not
process-RSS supervision, and the live queue is not modified by this plan.

After capture, inspect the scientific receipt separately from child exit:

- Verify complete-response hashes, native encoding, coordinate orientation,
  units and the fixed 37.05 N, 122.05 W extraction.
- Interpret upstream area and the fixed 9 × 9 routing region with explicit
  missing cells, pits, cycles and boundary truncation. A contributor reaching
  the regional edge does not establish complete drainage closure.
- Compare drainage support with the gauge independently of forecast skill.
  Pixel area and pixel–basin intersection are not upstream drainage area.
- Keep current-byte identity separate from historical edition/publication.
  A version-pinned current response and its hash do not establish when those
  numerical values first became available.

Unsupported container, changed framing, capacity failure or incomplete routing
yields a scoped HOLD. No automatic alternative decoder, new region or repeat
download follows. This capture itself is short; its potentially long stage is
waiting for lawful capacity.

### C. Resolve NWM production version, reach and native attribution

No additional long NWM download is ready. Reuse the completed four-request
discovery and proceed through three short gates:

1. **Access/cost:** propose a new finite metadata packet for the two advertised
   NOAA parameter archives. Inspect exact object metadata and seek a documented
   standalone RouteLink file or real subset method. Ordinary compressed tar/gzip
   is not random-access NetCDF; no national-archive GET fallback is permitted.
2. **Production applicability:** bind exact v2.0/v2.1 parameter editions to
   January 23 / April 8, 2021 and April 23, 2021 / December 25, 2022 pilots.
   Unsuffixed names, development versions and operational deployment dates
   alone do not certify the numerical edition or retrospective publication.
3. **Reach/attribution:** recover only IDs 17682474 and 17684066 plus their
   finite directed connection and gauge association. Check native IDs versus
   array positions, padded gauge strings, coordinates/CRS, topology and actual
   accumulated area. RouteLink positions cannot index forecast arrays by
   assumption. Independently decode a fixed forecast object per main version.

Compare like temporal quantities. One instantaneous native value cannot identify
a saved daily aggregate; if necessary reproduce its complete original operator
with the observed version-specific cadence. Predefine precision tolerances and
retain ambiguous matches or revisions. Never relabel the original scalar archive
or choose a reach by its resulting scores. Native attribution is supporting
evidence, not historical publication evidence.

Only a qualified access/layout and production mapping can justify a costed
long extraction. Failure leaves an exact evidence request or an independently
qualified alternative-access proposal; it does not trigger a national download.

### D. Prepare and pilot UTC gauge coverage independently

The modern series and unchanged integration have passed the two-day overlap.
The next useful long gauge job is missing-calendar acquisition, but first
prepare a **new, separate coverage packet**, not another overlap campaign.

1. Freeze the union calendar January 1, 1993–January 22, 2023: 10,979 UTC days.
   Separate historical training days from the diagnostic/verification tail.
   Reuse existing observations only with their original edition identities;
   do not splice legacy and current samples invisibly.
2. Inventory missing source intervals and required midnight endpoints. Choose
   small deterministic pilot chunks spanning early and recent data, rather
   than immediately requesting thirty years. Qualify actual pagination, provider
   limits, series identity and cost before selecting month/year chunk sizes.
3. Check true UTC endpoints, ordering, duplicates, nulls, units, native gaps,
   approval and additional qualifiers. Preserve the current one-hour maximum
   integration gap and independently reproduce trapezoidal means. Do not bridge
   missing boundaries or interpolate held days.
4. Compare the proposed quality policies and their historical coverage effects.
   Modern null qualifiers do not explain legacy `[91]`; current Approved status
   is not proof of historical release or the edition available at an origin.
5. Once pilot cost and resource checks pass, run a finite sequence of missing
   chunks. Each chunk settles its ledger and produces an immutable compact
   partition. Skip only an already-complete, identity-verified task; an output
   name alone is not evidence of successful coverage.

Acquiring a **current-edition diagnostic coverage dataset** may proceed in
parallel with weather investigation under its own explicit diagnostic scope
and resource envelope. It must not be presented as an accepted as-of historical
response series. Resolve quality and historical availability before adoption.

Store timestamps, physical discharge, quality fields and source identities once,
plus daily means, counts, maximum gaps and masks. Preserve enough source material
to replay the accepted values; do not discard provenance merely to save space.
No 51-fold replication and no uncontrolled raw-JSON accumulation.

The retained daily JSON bodies are 49,399 and 49,430 B for 97 readings each.
Lossless local gzip of those exact responses gives 3,789 and 3,580 B. A dense
15-minute full-calendar scenario has approximately 1.054 million readings:
about **537 MB wire JSON / 38 MiB compressed raw** by this two-day extrapolation.
A five-minute scenario is about **1.61 GB wire / 115 MiB compressed raw**.
Neither scenario establishes actual long-history cadence, compression or ETA;
monthly JSON may compress differently. Both require an explicit aggregate
retention allocation beyond the current ancillary residual.

Proposed first coverage pilot: January 1993, one modern observation GET with
both midnight endpoints, at most 2 MiB wire body / 16 KiB headers / 3 MiB total
retained / one worker / 180 seconds. This is a new planning envelope, not an
extension of the consumed overlap allowance, and it cannot launch under the
current headroom. Stop rather than silently paginate past its bound. After its
PASS, cost fixed contrasting January 2010 and December 2022 chunks before
expansion. Reuse January 2021 legacy observations offline.

An eventual monthly partition has 361 calendar chunks and 360 shared boundaries.
Confirm actual provider limits and pagination first; compare shared readings
for revision conflicts instead of silently deduplicating differences. Qualify
leap days, heterogeneous cadence, null/negative values, unknown quality codes,
compressed partial responses and decompression-to-original-SHA equality. Charge
uncompressed wire exposure even when retained evidence is losslessly compressed.

### E. Prepare a finite rolling-history metadata handoff

The first-origin packet is explicitly **120 historical targets / 960 mean-control
parents**, with a recorded discovery gap of 952 HEADs and 944 index GETs. These
are the frozen first-origin plan counts; recompute actual missing requests from
settled receipts before any continuation. They are not the full 821-day study.

After both forecast parents settle:

1. Inspect the old waiter's actual status, acquisition directories, ledgers,
   receipts and expenditure. A timeout with zero requests is different from a
   partially attempted packet. Bind all prior costs and exact-request histories.
2. Require the applicable atomic numerical terminal PASS, usable older closure,
   settled request reservations and all required family/campaign locks. Preserve
   the original partial inventory schema; do not rename it as a complete release.
3. Freeze a fresh finite continuation with a distinct output path and closing
   receipt. The inherited 128 MiB body / 32 MiB header / 1,896 one-pass request /
   24 MiB retention / 7,200-second ceilings are upper bounds across its ancestry,
   not a reset or proof of available space. Preserve any tighter binding limits.
4. Reuse the actual bound interface pilot: **one parent / two requests / at
   most 120 seconds**, not the guide's generic two-parent/four-request example.
   Check exact issue/lead, soil depth, precipitation intervals, provider statistic,
   content identity, selected ranges and uncertainty accounting. Advance only
   after an independently reproducible pilot PASS and revised cost fit.
5. Run only the costed wave that fits remaining shared headroom. Stop cleanly
   with usable partial inventory if the next wave cannot fit. Metadata does not
   authorize native GRIB retrieval or certify publication by the study deadline.

The complete proposed rolling sequence has **821 distinct d−2 00 UTC issues**,
not increasing leads from one issue. A mean/control route entails 6,568 parents
and 13,136 variable fields before reuse. An all-member route would require
101,804 objects / 203,608 selected fields before reuse. The earlier observed
18.90–27.53 GB remaining-body estimate concerns that all-member route; it is
not a cost for the newer mean/control candidate. Derive the latter from actual
qualified parent sizes and its own historical capability checks. Agreement of
future means does not certify historical participation or numerical equivalence.

### F. Historical precipitation and soil: definition before mass extraction

Use the existing six CFS accounting cells and 22 hydrological closing groups.
The latter organize 408 repeated criteria; they are not 408 independent provider
questions. Close source identity, numerical edition, physical meaning and
publication coverage separately.

- For CFS soil, resolve early total-versus-liquid water and actual `gdas` export
  versus `cdas1` parent membership. Check the initialization-specific 2011
  transition and spatial/vertical definitions before any learned adjustment.
- For precipitation, verify rates/accumulations, interval endpoints, units,
  daily sums and nonoverlap. Preserve raw physical totals before transformations.
- For the candidate CFS prefix, prove the common 1993–September 25, 2020 support.
  A documented release upper bound before the first applicable study origin
  can cover older values; they need not have been published on their valid day.
- Preserve known later monthly-feed latency conflicts. They cannot be repaired
  by an edition certificate alone. Qualify an actually available rolling feed
  where the chosen recipe needs it; do not download two full competing recipes
  before deciding which is scientifically permissible.
- If selected features require it, retain December 4–31, 1992 precipitation
  carry-in. Do not infer extra pre-1993 soil requirements. Compute the exact
  dependencies for each supported feature specification before export.

Once the applicable source gates pass, freeze unique parents, required fields,
spatial selectors, daily operators, maximum response/retained/scratch costs and
a small independent native pilot. Only after its PASS should a finite historical
extraction run overnight. Store shared daily physical series and provenance
partitions once; origin manifests select slices.

Review existing NASA/UCAR requests for substantive answers, without duplicate
messages or saving tokenized mail links. Provider acknowledgments are not
technical evidence. At Friday's decision review, list exact remaining cohorts
and choose among continued hold, a specified independently qualified source,
or an explicit revised study assumption/scope. Do not wait indefinitely without
that concrete decision. A change to standing scientific requirements needs an
explicit owner decision; it is not a download-worker fallback.

### G. Build one accepted origin, then expand common views

Target January 23, 2021 first. If it remains held, preserve it and report later
readiness separately; do not quietly change origin roles or substitute an easier
case. Assemble the applicable source union only when coverage, physical support,
edition and availability gates pass.

Execute the **actual current readers** against closed assets without fitting.
Keep `actual_consumer_differs_from_bound_current_code` intact: the older frozen
producer remains its true lineage, and a fresh current-reader receipt must bind
the code actually run. Check physical values/calendars/masks across all nine
views, then transformations, feature ordering, direct and transfer regressors,
state/design dimensions and history-only centering/scaling. Preserve unsupported
missing-covariate and wholly absent quantile-source-history refusals.

Qualify one origin before expanding by unique source cohort/day to all eligible
origins. Share immutable histories and forecasts; save compact manifests and
essential summaries, not duplicated histories or latent/posterior arrays. No
model execution is needed to validate full-1993 calendars and input identities.
Keep native precision and explicit units in the physical tables, UTC timestamps,
source/member or provider-statistic identity, quality flags and missingness.
Bind each compact origin view to shared asset hashes, eligibility evidence,
daily operators and feature dependencies; large immutable assets stay outside
Git, with reproducibility material retained under the declared resource profile.
Any later numerical real-data fitting diagnostic retains the agreed 2010-to-cutoff
subset and its separately specified scope.

Existing `join_source_qualification_evidence.py` is a one-shot producer with a
fixed validation filename already present. Do not rerun it, or invoke its
materialization switch, as a generic refresh. First qualify fresh versioned
outputs or use its deterministic candidate-building function read-only; preserve
the earlier in-memory candidate digest and HOLD.

## 5. Overnight job specification, checks and recovery

Each newly implemented packet needs a compact machine-readable specification:
job ID; parent/source/code/environment identities; exact task selectors; scientific
scope; cumulative prior costs; body/header/request/retained/scratch/RAM limits;
worker count; request and overall time bounds; locks; allowed reuse; single-use
markers; output paths; checks; success and HOLD criteria; cleanup and closing
receipt. Freeze it before egress. Never rely on a chat session remaining open.

Use the existing observers for unchanged jobs. A new finite handoff observer
may be implemented where needed, but it must not turn into an unrestricted
launcher. Record worker identity and exit separately from scientific result.
Keep current heartbeats and bounded status replacement; avoid full archive
hashing, directory rescans or integrity replay at every heartbeat. Perform
expensive closure checks once on stable assets, reusing unchanged proofs.

| Risk | Required focused check before unattended execution |
|---|---|
| Duplicate work or exhausted attempts | Existing-output identity, lifetime exact-request ancestry, single-use marker and lock-contention refusal |
| Resource race | Both roots, remaining producer obligations, atomic-output allowance and just-before-request capacity check |
| Network interruption | Actual body/header charges, conservative uncertain remainder, persistent settlement and no silent automatic restart |
| Incomplete source | Missing member/interval/day remains explicit; no cross-issue fill or success from index presence alone |
| Wrong quantity or location | Native IDs, coordinates/CRS, depth, units, accumulation versus instantaneous support, independent decode |
| Historical eligibility | Candidate-bound edition and release coverage per origin; current timestamps/approvals never substitute for these |
| Daily arithmetic | UTC boundaries, physical-scale aggregation before nonlinear transformation, fixed tolerances and independent arithmetic |
| Reader drift | Actual reader hashes, stale-receipt refusal, all-nine physical input parity and exact feature dependencies |
| Process timeout | Bound process identity, supported shutdown, held partial state and preserved pending/uncertain charges |
| False completion | Separate attempted / captured / checked / eligible / reader-ready counts and final atomic receipt |

Reuse the already passing 232 affected software cases and earlier model fixtures.
Add targeted tests only for new acquisition, scheduling or reader behavior;
do not repeat inference or expand benchmarks merely to occupy overnight hours.

On a scientific HOLD, stop only dependent work. On a shared resource failure,
admit no new acquisition. On a worker crash, retain outputs and ledger; review
and settle before any newly authorized continuation. Reusing completed tasks
is permitted only where qualified; restarting a used invocation is not.

## 6. Deliverables and criteria for moving to calibration planning

At each morning review publish one small dated table with:

- Per source: captured versus numerically checked versus eligible coverage;
  missing/held dates, fields and exact reason; required next evidence.
- Per job: status, last heartbeat, progress denominator, actual lifetime
  attempts/bytes, uncertainty, retained/scratch use and next hard boundary.
- Timing: Pacific and UTC observations; empirical finish range separately from
  the imposed stop time; no fabricated ETA for an unpiloted full history.
- Preservation: changed-file list, reference identities and any material
  difference; no repeated full rehash of unchanged protected objects by default.
- Readiness: the same 51-origin/nine-source table, accepted current-reader
  scopes, outstanding source decisions and zero fitting/adoption claims unless
  their separate requirements were actually satisfied.

Expected first overnight deliverables are settled or explicitly partial GEFS
receipts, an honest older-index progress/finish estimate, the actual GloFAS
capture or capacity hold, a finite historical-metadata continuation proposal,
costed gauge/NWM/history packets, and a precise evidence decision list. A complete
source-qualified 1993-onward release is **conditional**, not promised overnight.

The pre-calibration stage is complete only when the accepted source recipe,
coverage, per-origin availability, reproducible operators, compact shared
storage and current-reader no-fit receipts are established for its declared
scope. Then finalize the statistical calibration protocol, selection budgets
and compact model outputs; request named full-data replacement fitting for all
nine variants afterward. Keep current article/results authoritative until that
separately approved stage.

## Evidence and reproduction references

The observations above were read from existing runtime JSON and bound source,
without network requests, inference or controller changes. Paths are relative
to `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/`:

| Artifact | Planning use |
|---|---|
| `gefs_service_recovery_20261209_r01/future_mean/progress.json` | Future collection counts and held request |
| `gefs_partial_index_inventory_20261209_r01/progress.json` and `controller_status.json` | Member-level index counts and parent identity |
| `gefs_partial_index_inventory_20261209_r01/sources/gefs_quarantined_index_inventory.py` | Forecast-only phase restriction, reused-plan counting and imported controller |
| `gefs_recovery_20261208_r01/sources/qualify_gefs_transport_recovery.py` | Actual controller supervision and signal/final-receipt behavior; no overall 48-hour stop |
| `common_input_release_20261209_r01/terminal_audit_r01/` | Actual terminal closure; completion absent at the planning observation |
| `common_input_release_20261209_r01/qualification_implementation_r01/rolling_gefs_metadata/watch_r02/status.json` | Deferred metadata state; no acquisition observed |
| `common_input_release_20261209_r01/source_qualification_20261210_r01/local_handoff_observer_r01/status.json` | Freshness, two-root resource count and acquisition headroom |
| `common_input_release_20261209_r01/source_qualification_20261210_r01/glofas_coherent_r01/queue.status.json` | Capacity gate and finite queue deadline |
| `common_input_release_20261209_r01/source_qualification_20261210_r01/offline_handoff_r01/` | Existing cohort/readiness matrices |

Detailed source methods remain in the [modern gauge guide](usgs_modern_overlap_20261210.md),
[NWM metadata guide](nwm_versioned_reach_metadata_20261210.md),
[GloFAS coherent-capture guide](glofas_coherent_response_20261210.md),
[historical metadata guide](rolling_gefs_metadata_inventory_20261209.md),
[rolling-history qualification](weather_history_bridge_qualification_20261208.md),
[weather decision handoff](weather_input_decision_handoff_20261209.md) and
[feature dependency envelope](weather_feature_dependency_envelope_20261209.md).

## Implementation refinements after authorization

The subsequent instruction authorizes this preparation stage and its finite
launches. It does not waive the standing scientific-source or replacement-fit
gates. The [execution record](overnight_source_preparation_execution_20261210.md)
distinguishes implemented software, admitted HTTP and deferred work.

The following refinements are justified by the audit and independent review:

1. The new supervisor uses a **five-minute** observation interval. Existing
   observers retain their own cadence. This avoids repeated expensive combined
   resource scans while preserving a bounded response to settled dependencies.
2. New HTTP requires verified stopped/settled future owners, actual terminal
   reservation closure, and closure of the existing GloFAS queue/native worker.
   Give that already-queued packet priority instead of causing its single-use
   worker to fail on a competing lock. Reserve its remaining 128 KiB envelope.
3. Until verified future closure, reserve **1 MiB per remaining registered
   origin, including held origins**, plus separate summary obligations. This
   conservative admission policy is distinct from the observed roughly 446 KiB
   per-origin plan size. Unknown active native-data growth independently holds
   new HTTP. The policy cannot retroactively enforce old controllers' profiles.
4. The new runtime has a **512 KiB local source/report ceiling**. The 128 KiB
   NWM and narrowed 512 KiB gauge child ceilings are separately enforced, with
   all their bytes included in the unchanged shared candidate/ancillary caps.
   An already counted 16 KiB emergency output reserve permits a small failure
   report without deleting scientific evidence. Frozen code excludes caches.
5. The gauge pilot narrows its retained maximum from the 3 MiB planning ceiling
   to **512 KiB**, retaining the 2 MiB wire-body limit. The measured compression
   supports trying the smaller packet, not assuming it must succeed. Oversize,
   incomplete paging or quality problems yield explicit diagnostic holds.
6. Historical metadata begins with the **one-parent/two-request/120-second
   pilot**, followed only if feasible by at most eight more parents in calendar
   order. The new sample has at most **18 additional HTTP attempts**. Its
   original 960-parent plan, 1,896-attempt ancestry and older receipts remain
   unchanged. It produces a costed partial handoff, not an unsupported promise
   to complete the 960-parent inventory under insufficient retention.
7. New children have source-bound timeouts, genuinely bounded pipe-to-log
   output and post-capture replay. Socket/ledger fault checks require conservative
   exposure even if a final settlement cannot be written. Neither the earlier
   collectors nor their request histories are reset, signalled or restarted.
8. Friday 08:00 remains a **review/HOLD boundary** for an unready metadata
   handoff, not an automatic interruption of the older controller. The new
   supervisor closes by Friday noon and reports all remaining dependencies.

Only separately costed, source-qualified full-history work may follow these
packets. No automatic full gauge/CFS/rolling-native campaign, source adoption,
model selection or model fitting is present in the new supervisor.
