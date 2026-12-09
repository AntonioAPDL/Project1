# Completing the common inputs before statistical calibration

Planning revision, 9 December 2026. Execution is recorded separately in the
[completion record](weather_input_completion_execution_20261209.md), including
the complete January results, bounded future-only representation decision and
remaining source holds. The original planning baseline is retained in runtime.
Baseline main:
`62a3548dbb0268543a6a3b93dfcf913772970181` (PR #28).
This document proposes the next work; it launches no acquisition, adopts no
source or representation, and authorizes no model fit. Existing source
decisions, article/results and protected evidence remain in force.

## Recommendation and current evidence

Finish the predictor-level assessment of GEFS mean plus control, including a
complete contiguous pilot if the initial offline assessment supports proceeding.
Pursue historical-source evidence and exact storage/coverage preparation in
parallel. Then make an explicit representation decision, qualify the complete
accepted physical collection and assemble small shared origin views. Statistical
selection and replacement fits follow this input work.

The [completed experiment](gefs_mean_control_execution_20261209.md) supplies
119 passing focused tests, 48 passing conditional endpoint comparisons, 12
complete-day comparisons and independent offline replays. Its six-day native
body reduction is 93.284%. This is measured sample evidence, not an all-origin
cost estimate or proof of predictive equivalence. The largest daily precipitation
change is 0.116129 mm, approximately 6.46% on a low-precipitation day.

At the **1:16:29 p.m. Pacific** planning observation, the existing index-only
controller was running with a fresh heartbeat: 66,047 qualified tasks, 66,048
visited, one quarantine, out of 173,600. Available disk space was approximately
81.747 GiB. These are dated observations; refresh them before execution.
No numerical forecast path is qualified merely by completing its index.

Three boundaries matter:

- A provider mean plus control is a candidate scalar predictor. It does not
  recover the 31 individual paths, their spread or arbitrary member summaries.
- Six nonconsecutive days do not supply a complete forecast sequence for lagged
  or antecedent predictors.
- The current weather reader in
  [`shared_inputs_v2.R`](../../R/calibration/shared_inputs_v2.R) requires **868
  actual member-days**, with member IDs 0–30. It cannot consume mean/control
  by repeating a mean 31 times or by weakening that check.

## Invariants throughout the work

Keep the registered 51 origins and their 21 calibration, three separation,
23 assessment and four illustration roles. Keep the 1993-01-01 common state
calendar, information deadline T 23:59 UTC and targets T+1 through T+28.
Future GEFS uses the T−1 00 UTC issue; rolling weather history uses a separate
d−2 issue for each historical target day. Target date alone never identifies
a forecast asset.

Preserve the recovered-original-NLDAS requirement. CFS remains a candidate
alternative until its explicit source decision and qualification. Preserve the
fixed regional soil-selection rule; do not select another cell using discharge,
forecast scores or convenient soil values. Preserve the labelled earlier-issued
NWM gap-fill exceptions and each product's operational-version correspondence.

All nine Gaussian/AL/exAL U-T1/M-T0/M-T1 variants must resolve the same accepted
physical inputs and ordered features. Direct regression remains additional to
transfer. M-T0 retains direct regression when forecast transfer is removed.
Lambda, discounts, c, epsilon, priors and feature selection remain later
statistical decisions. No forecast outcome or score selects this input
representation or the next pilot dates.

The [actual nine-model synthetic qualification](model_consumer_qualification_execution_20261208.md)
is already complete at its stated scope. Reuse it. Do not repeat its full fit
campaign simply to record another unresolved source requirement.

## Stages, evidence and progression

| Stage | Work | Required result |
|---|---|---|
| 0. Freeze the starting point | Bind current sources, PR #28 evidence, contracts, roles, ledgers and capacities. | An immutable execution specification and unchanged protected identities. |
| 1. Offline predictor assessment | Audit actual feature operations; test algebra and assess the six retained days. | Correct feature semantics, independent arithmetic and explicit unassessed cases. |
| 2. Complete one contiguous pilot | If warranted, acquire only the missing mean fields for the original 28-day pilot. | Complete native/reference/feature comparison with finite accounting. |
| 3. Decide the representation | Compare precision, feature effects, retained capabilities and actual costs. | A documented scientific decision; no implied lossless substitution. |
| 4. Close source and timing questions | Review historical editions, soil meaning, UTC gauge and hydrological products. Run alongside stages 1–3 and preflight work. | Source-specific evidence or an explicit unresolved decision, rather than an indefinite wait. |
| 5. Qualify complete coverage | Inventory exact missing requests and qualify accepted future/history assets in finite waves. | Every consumed asset has the required physical, numerical, timing and availability evidence. |
| 6. Assemble and verify shared views | Extend the existing interfaces only where required; store physical assets once. | Reproducible, complete eligible origin views with common model inputs. |
| 7. Deliver the calibration handoff | Produce the final readiness matrix, replay and storage report. | A clearly accepted input release or a precise origin/component HOLD list. |

### Stage 0: immutable specification and resource preflight

Record source commit and file hashes, Python/R/ecCodes versions, native data
identities, the closed mean/control experiment and the current controller
checkpoint. Bind the actual role map and all existing exceptions. Keep an
append-only decision history explaining any departure from the prior plan.

The completed mean/control experiment spent **90 attempts and 5,978,908 body
bytes**, with zero uncertainty. Its exclusive phase markers remain closed.
A continuation needs its own versioned specification and ancestry; it cannot
restart those phases or obtain a fresh lifetime allowance by changing folders.

Calculate incremental requests, response reservations, retained bytes, peak
scratch and shared-table growth separately. Keep the 30 GiB free reserve and
the original controller's conservative 40 GiB reservation until explicitly
replaced by a measured, released obligation. Existing retained files do not
disappear when a new representation is proposed. Include all old and new
retention caps in the joint calculation.

The original controller's totals already include the five exact-parent/mirror
diagnostic attempts and 10,076,160 diagnostic bytes. Do not add them twice.
Add the separately closed mean/control ledger once. Do not edit the running
collector's accounting to insert another experiment's charges.

### Stage 1: feature semantics and offline sensitivity

Use [`calibration_build_features`](../../R/calibration/input_contract.R), not
an independent substitute builder. The current supported operations are:

1. Physical daily weather means, followed by identity or `log1p` precipitation;
   soil remains on its physical proportion scale.
2. For antecedent recipes, the physical mean of the preceding k precipitation
   days, excluding today, followed by the selected precipitation transformation.
3. The product of transformed current precipitation and physical soil, formed
   before column scaling.
4. Historical-prefix centers/scales, with the explicitly recorded
   constant-feature convention. Future rows do not estimate these quantities.

The builder requires a complete 28-day forecast calendar. Validate it first
on synthetic complete calendars and the complete original reference path;
do not force the six candidate days through it by filling other days. The
six-day candidate calculations below are explicitly partial pointwise
diagnostics. A real complete candidate design matrix belongs to stage 2.

Check zero/tiny precipitation, zero/nonzero changes, physical soil bounds,
unequal packing resolutions, opposite-signed endpoint errors, duplicate or
missing dates, history/forecast boundaries and near-constant columns. Compare
the actual builder with an independent calculation. Synthetic fixtures test
semantics; they do not qualify a historical source.

For the six real days, report physical and transformed differences, interactions,
strict numerical envelopes and worst cases. Report percentages only for positive
reference values; give absolute differences near zero. Mark antecedent results
**NOT ASSESSED** wherever a preceding candidate day is missing. Never fill
those days with the reference branch merely to complete the comparison.

Propagate the prespecified strict endpoint bounds, rather than fitting a
tolerance to the observed differences. For a nonnegative reference p and
bound B, use the monotone `log1p` image of `[max(0,p−B), p+B]`. Antecedent bounds
pass through the physical average first. For a product, propagate
`|s| Bp + |p| Bs + Bp Bs`, using transformed precipitation bounds when applicable.
Daily qualification still requires every constituent endpoint to pass; opposite
signs cannot conceal a failure.

Distinguish two scaling questions. For a forecast-only comparison, use one
unchanged historical prefix and apply identical centers/scales to both forecast
representations. If the eventual representation also changes rolling history,
its historical centers/scales can change; assess that separately using each
branch's permitted history. An unqualified old prefix can support explicitly
labelled numerical diagnostics, not authoritative normalization. Final scaled
acceptance waits for the eligible history.

Optional deterministic direct/transfer perturbation calculations may use the
actual declared state recursion and fixed or symbolic coefficient bounds.
They must not estimate or select lambda or coefficients. Without defensible
coefficient bounds, report predictor differences and potential amplification;
do not claim a bound on predictive distributions.

### Stage 2: complete the existing 28-day comparison

Prefer completing the same January 2021 pilot over choosing additional dates
because their observed discrepancies are convenient. This supplies all future
horizons and contiguous lag support while reusing the complete original
31-member reference.

There are 112 six-hour endpoints and 224 mean fields. Forty-eight mean fields
are already qualified: the extension requires **88 mean indexes and 176 native
fields**, or **264 one-pass requests**, before deduplication/retries. All controls
and individual-member reference values already exist. Do not download them again.

The retained inventory lists 466,235 bytes for those 88 missing indexes, conditional
on unchanged object identity. Native bytes remain unknown until their exact
ranges are qualified. Qualify all index/range plans and the complete native cost
before starting native retrieval. Do not extrapolate the six-day byte saving.

Budget failures correctly: the existing reader reserves 128 KiB for an index,
so an interrupted read can charge that full reservation, not merely its listed
approximately 5 KiB length. Native failures charge the exact selected-field
reservation. Declare a finite total attempt/body limit, at most two attempts
per exact request and one new worker, after checking joint concurrency. A cap
may cause a clean stop; it is not a guarantee of completion. The old 180-attempt
experiment limit cannot cover this new 264-request task list unchanged.

Freeze the extended sample and acceptance method before retrieving values.
Re-decode reference fields, reproduce all 28 daily means and evaluate complete
recipes only with explicit common historical boundary inputs. Replay acquisition
from cache and arithmetic with network refused. Retain failed attempts and
unassessed cases.

### Stage 3: numerical acceptance and representation decision

Separate four conclusions:

| Conclusion | Acceptance rule |
|---|---|
| Valid physical representation | Correct role, count, source, issue, point/grid, depth, units, intervals, complete endpoints and finite support. |
| Conditional numerical compatibility | All assessed discrepancies lie within the frozen propagated strict bounds; independent replay agrees. Broader bounds do not rescue a strict failure. |
| Practical/model equivalence | Requires an independently justified effect budget; it is not established by packing compatibility or a convenient percentage/standard-deviation threshold. |
| Source eligibility | Requires actual historical edition/publication evidence for the consumed source and period. Numerical agreement does not establish it. |

Do not invent a universal 1% or 0.01-standard-deviation threshold. Report the
measured perturbations and any independently justified effect envelope before
extending the sample. If no defensible practical-equivalence criterion exists,
leave that conclusion undecided.

The useful decision need not assert equivalence. One option is explicitly
adopting `(30 × provider mean + control)/31` as a newly defined deterministic
weather predictor, followed later by common calibration of all nine models.
This changes the representation/retention contract and must be recorded as
such. Retain native mean/control evidence, count and precision information;
mark individual paths/spread unavailable. Keep existing member evidence.
Encoded count 30 is necessary for this candidate but does not alone establish
actual historical participation by every member. Bind the applicable provider
definition and retain that distinction in the decision and resulting claims.

If exact decoded 31-member means remain required, retain the original target.
Review durable capacity or an explicitly revised retention arrangement; do not
silently replace that target with the provider mean. A failed feature assessment
requires diagnosis or a recorded method decision, not dropped dates, relaxed
bounds, fabricated members or selective per-origin substitutions.

### Stage 4: historical-source and physical compatibility work in parallel

Use the existing [source decision handoff](weather_input_decision_handoff_20261209.md)
and [pilot eligibility matrix](weather_pilot_eligibility_20261208.md). Update
requirements rather than creating another competing source registry.

| Component | Required closure |
|---|---|
| CFS older prefix | Six precipitation/soil cohort cells: 1993–2010, early-2011 continuation and later continuation through September 25, 2020. Bind decoded values/processing cohorts, corrections and release bounds. Resolve early soil total-versus-liquid meaning. |
| Fixed soil support | Preserve early node (169,762), modern node (258,1163) and the regional interpretation. The early point is about 18.239 km from the gauge and outside the contextual basin. Do not call it a basin average. Native LAND/HGT strengthen evidence but are not mandatory unless existing support is contradicted. |
| UTC gauge | Resolve quality flag `[91]`, boundary/gap policy, full coverage/masks, and historical availability. Existing 12/15 passing sample days qualify sampled quadrature, not the entire 1993 history. |
| NWM | Reach, operational version matching, original history/gap fills, exact issue/publication times, complete UTC intervals and seven-member horizon support. Preserve labelled two-/three-/four-day exceptions. A partial last day cannot be relabelled a complete day. |
| GloFAS | Correct river/grid, version and historical consolidation edition, release timing, native daily intervals and all required members/leads. |
| GEFS future/history | Actual native messages, mean/control or member definition, availability, physical/time support and complete accepted calendars. |

An authoritative cohort statement can close the applicable edition/release
question. Historical binaries or a separate 1993-era checksum for every daily
value are not mandatory. For a common older prefix, a justified release bound
before the earliest 2021 origin can suffice; values need not have been published
on their observation dates.

Assess new substantive replies or genuinely new archive pointers once against
the named cells. Do not resend acknowledged requests, repeat exhausted generic
searches or reset acquisition histories. At the end of the bounded predictor
study, deliver the source disposition even if no reply has arrived: what is
closed, what evidence remains missing, and the concrete alternatives.

If originals remain unavailable, present explicit alternatives: recover original
NLDAS, qualify CFS, qualify another compatible archived source, or revise the
study's historical-data assumption/scope. State consequences and decide openly.
The current original-edition policy cannot be bypassed by a current download.

Revise any finite CFS–GEFS compatibility sample before launch. The selected
March 1, July 15 and January 1 monthly CFS files fail documented cadence at
their first relevant origins; do not launch that old sample unchanged. Keep
ineligible diagnostic dates separate from eligible analysis and separation
dates out of alignment training. A small physical comparison cannot identify
a reliable seasonal source correction. Any statistical source alignment needs
its own later, permitted training design.

### Stage 5: exact coverage, finite collection and monitoring

First inventory missing mean/control indexes, reusing qualified caches and raw
listings. Only then calculate selected native costs and the resource-limited
waves. Every native field needs its own typed validation. Full numerical parity
with individual members remains assessed only where such a reference exists;
do not label all-origin metadata checks as all-origin parity.

| Coverage family | Parent/index tasks | Native fields | One-pass GETs before reuse |
|---|---:|---:|---:|
| 51 future origins, 112 endpoints, mean + control | 11,424 | 22,848 | 34,272 |
| 821 rolling historical days, four endpoints, mean + control | 6,568 | 13,136 | 19,704 |

These are distinct task families under a proposed representation, not current
authorizations or byte estimates. Fifty future issues overlap rolling-history
issues at their first target day; this does not supply all 821 history days.
Deduplicate by exact issue/product/lead/variable/native identity, not target
date or file name alone. Reuse cached controls and indexes wherever their full
identities qualify. Track downloaded fields, eligible days and complete origins
separately.

After the contiguous January pilot and representation decision, a useful
finite ordering is: complete the October 5 and December 25 future paths,
then the remaining 48 origins in fixed chronological groups of up to eight.
These dates already anchor the cross-period structural probes. They add
coverage checks, not full individual-member parity where no such reference
exists. Qualify the short-lead rolling recipe first against its retained
complete member-day references, then collect its distinct daily issues in
calendar-month waves. Check shared retention and remaining budgets before
each wave; a wave boundary grants no new uncounted storage or spending.

Do not reuse the old 18.90–27.53 GB all-31-member bridge estimate as a CFS or
mean/control cost, and do not simply divide it by the member-count ratio.
The 10,130-day CFS prefix has its own unresolved source and cost obligations.
History, future paths, retained native evidence, scratch and shared tables each
need explicit aggregate limits. Serial processing reduces peak scratch, not
the permanent sum of retained data.

Use exclusive launch ownership, frozen sources, durable pre-request reservation,
bounded retries, exact ranges and resumable verified checkpoints. Never use a
full-parent fallback. Preserve the proven truncated p15 object as quarantined;
valid mean/control fields do not repair it.

Monitor heartbeat, completed tasks, rate, attempts, observed/uncertain bytes,
native failures, disk reserve and durable checkpoint age. Publish compact
progress by source/origin, with remaining requests and an ETA based on measured
throughput in Pacific time. Source-document uncertainty gets a separate status,
not an invented completion time. Stop cleanly on changed archive identity,
wrong field/count/support, malformed data, accounting inconsistency or exhausted
caps. A restart preserves all prior spending and failed evidence.

Leave the existing index controller unchanged during planning and initial
diagnostics. If an accepted new representation makes continued all-member index
work unnecessary, use a separately documented stop at a durable settled
checkpoint. Do not kill an active response, discard its ledger or enable its
native phase automatically.

### Stage 6: one physical collection and explicit model views

Reuse [`weather_input_release_handoff.py`](../../scripts/weather_input_release_handoff.py),
the existing readiness evaluator and the shared R interfaces. Introduce a typed,
opt-in scalar-weather route only after the representation decision. Preserve
the original 31-member route and its refusals. Propagate the new representation
identity through features/products/model mapping; never fabricate 31 repeated
rows to satisfy an older schema.

Store each accepted source/version segment once in losslessly compressed
chunks, retaining float64 values, units, UTC support, edition/release evidence,
masks and native lineage. Keep source-defined native mean/control evidence
durably under the accepted retention policy. Do not silently downcast physical
data or delete original evidence. Origin manifests reference these common
assets instead of copying history 51 times. Feature caches are keyed by physical
view, recipe, lag/carry-in, transformation and historical scaling specification.

Keep NWM and GloFAS hydrological ensembles distinct from scalar weather:
their declared future arrays are respectively 8×7 and 28×51. The existing
model-scale discharge mean averages transformed members; weather averages on
the physical scale before transformation. Do not interchange these operations.
Validate actual native full-day support before accepting either product array.

Keep all daily states through T and explicit source-specific response masks.
A completed UTC observation labelled T ends at T+1 00 UTC, after the information
deadline, and cannot be consumed merely because its label is T. Covariate paths
must be complete and eligible; response masking cannot repair a missing
regressor. Preserve the qualified quantile restrictions, including at least
one eligible historical observation per consumed source.

Verify all nine input mappings share identical physical/feature identities,
dates, column order and direct/transfer conventions. Target new tests at the
changed reader, representation, refusals and mappings; reuse established
inference evidence. Only a change to inference requires its relevant numerical
regression checks. No real-data fit is required for this input assembly stage.

### Stage 7: reproducible handoff and definition of done

Retain the execution specification, source/environment identities, native and
index receipts, inherited request ledgers, numerical reports, failure history,
scientific decisions, role map, exact coverage matrix and capacity assessment.
Include commands that replay from cache with network refused. Independently
check accepted source arithmetic, calendars, masks and model-view identities.
Verify that altered hashes, missing days, wrong member/count, unsupported
representation and ineligible releases are refused.

The final release must resolve every accepted origin atomically and expose
its accepted source editions and data endpoints. Missing components receive
specific origin/component reasons; a successful script exit is not scientific
approval. Preserve verification separately from fitting resolution. Record
conditional numerical assumptions and the deterministic weather-mean treatment
as part of the collection definition.

The handoff is complete when every intended accepted view has qualified
physical sources, historical availability, complete covariates, correct product
support/masks, reproducible features, common nine-model mapping and documented
storage. If a source cannot be qualified, the stage ends with a concrete
scientific decision proposal rather than a false all-ready claim.

Afterward, settle the calibration protocol and numerical settings with the
owner. A named real-data diagnostic uses the agreed **2010-to-cutoff subset**;
full-data replacement fits use the common 1993 history and retain their
separate explicit approval. Eventual replacement work includes all nine variants,
including the corrected Gaussian models. None is launched by this plan.

## Immediate next package

Prepare stages 0–1 and the parallel stage-4 evidence matrix first. Deliver the
offline feature report, exact contiguous-pilot request/budget specification,
source disposition and proposed representation decision. Then execute only
the agreed finite extension before considering an all-origin/native-history
campaign. This advances the independent work without waiting idly for a provider
or committing prematurely to a new common collection.
