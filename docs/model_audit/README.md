# Model theory and implementation audit

The [GloFAS geographic decision and paired preparation](glofas_spatial_decision_20261217.md)
selects 37.05° N, 122.15° W as a coarse basin proxy for the new study. Existing
local sources supplied both historical components and all 51 forecast matrices;
old-cell parity, independent readback and 51 common origin views passed. The
[explicit spatial adapter](../../config/glofas_spatial_input_preparation.json)
changes only GloFAS over the immutable base preparation. Article results and
scientific acceptance flags remain unchanged; no fit or job is running from
this task. The older review PDF is explicitly labelled as the base release.

The [retrospective-history handoff](retrospective_history_preparation_20261217.md)
records the owner's permitted training-archive assumption without replacing
forecast gap fills or changing data. Nine read-only 1993-start views and six
representative mappings passed. The [policy](../../config/retrospective_training_history_policy.json)
disposes of historical-edition recovery as a blanket wait for training archives;
physical/source interpretation and calibration agreement remain distinct.
No model was fitted and no job remains from this preparation stage.

The [December 17 covariance implementation](covariance_resolution_execution_20261217.md)
provides an explicit conditional IW candidate for the four multivariate AL/exAL
routes. Independent native/dense references, four short synthetic model fits
and an exact legacy control passed; no real-data fit was launched. The
[derivation](conditional_forecast_covariance_20261217.md) states the scope and
preserves the default legacy calculation. The
[source review](source_dispositions_20261217.md) distinguishes documented
forecast gap filling from historical numerical-edition assumptions; neither
data nor accepted-source manifests were changed during that clarification.

The [current forward plan](current_calibration_planning.md) consolidates the
December 17 efficiency review and supersedes automatic expansion of the old
real-data diagnostic queue. Input collection is complete. The
[targeted execution](quantile_extension_execution_20261217.md) closed at
**10:18:58 PST**: both exAL q.05 cases passed numerical checks (U at 316 sweeps,
M-T1 at 469). With prior reuse, six registered cases passed, zero are running,
and 39 remain held and unstarted. The conditional covariance candidate is now
implemented at its documented scope. Next are finite physical/source decisions
and calibration agreement; completed checks are
reused. No calibration or article replacement is authorized by the plan.

Use `python3 -B scripts/check_quantile_extension.py` and
[`config/current_quantile_extension_diagnostic.json`](../../config/current_quantile_extension_diagnostic.json)
for the closed campaign. Six exact synthetic restart checks and the independent
covariance/objective review retain their limited scopes. The chronology below
preserves earlier stages; its running estimates are historical.

The [December 17 prior closure](quantile_hold_review_and_plan_20261217.md)
preserves the stopped 300-iteration campaign and motivates the finite cap-only
extension. Its [reproduction](quantile_hold_20261217_reproduce.py) launches no fits.
The older running estimates below are historical, not live status.

The [December 16 pilot health review](quantile_iteration_health_20261216.md)
records the first passing quantile pilot, two exact real-data checkpoint
comparisons, remaining numerical checks and California-time estimates. Its
[frozen replay](quantile_iteration_health_20261216_reproduce.py) uses no fitting
or verification outcomes. Live progress remains in the checker linked below.

The prior numerical stage is the
[December 16 quantile iteration qualification](quantile_iteration_qualification_20261216.md).
The [execution record](quantile_iteration_execution_20261216.md) distinguishes
the preserved 150-sweep campaign from the new diagnostic campaign. Exact small
fixture comparisons passed; three difficult 2010–2021 quantile cases are being
checked before conditional expansion. The Gaussian results are reused after
byte-identical input and numerical review. Read live progress with
`python3 -B scripts/check_quantile_iteration_diagnostic.py` and
[`config/current_quantile_iteration_diagnostic.json`](../../config/current_quantile_iteration_diagnostic.json).
Source acceptance, calibration selection and article replacement remain pending.

The [December 15 input-completion report](input_completion_execution_20261215.md)
is the current preparation status. **All 197,416 NWM objects, all 51 selected-reach
forecast matrices and all 1,455 historical fill days are complete.** Independent
readback, 918 common model-input maps, source-guard checks and the 51-page
log(1+x) input review passed. Use
[`config/current_input_preparation.json`](../../config/current_input_preparation.json)
or `python3 scripts/check_current_input_preparation.py` for the current release.
No acquisition job remains. Scientific source decisions, calibration choices
and production fitting remain separate; no model fit or article change occurred.
The [plan](input_completion_plan_20261215.md) and
[execution identities](input_completion_execution_20261215.json) preserve the
diagnosis, targeted correction, publication-test evidence and remaining work.

The [December 14 completed-collection review](gauge_collection_closeout_20261214.md)
supersedes all earlier running estimates: **331/331 NLDAS months and 335/335
gauge windows are complete**, with zero collection jobs remaining. Independent
verification finished at **17:26 PST**; fresh native replay and exact candidate
rebuild passed. The full gauge archive has **319 strict incomplete days**;
bounded midnight interpolation makes 177 additional days numerically complete,
leaving 142 absent. All 51 candidate views have complete query calendars.
The [snapshot](gauge_collection_closeout_20261214.json) and
[reproduction](gauge_collection_closeout_20261214_reproduce.py) support the
source/observation acceptance and input-release plan. No fitting or article
change occurred; scientific source acceptance remains separate.

The [December 14 paced gauge continuation](gauge_continuation_execution_20261214.md)
implements the [refined plan](gauge_continuation_plan_20261214.md). The real
January 2007 recovery pilot passed; the remaining single-window collection and
independent monitor are running at a minimum 90-second cadence. **83 Python
checks and three current R suites passed.** Old-plus-new export and independent
UTC boundary averaging probes also passed. The
[snapshot](gauge_continuation_20261214.json) and
[read-only reproduction](gauge_continuation_20261214_reproduce.py) track actual
progress. Cosgrove's operational version dates are retained as
[scoped evidence](nwm_operational_reply_20261214.json); reach questions remain
pending. No article or full-data fit changed.

The [December 14 midday health review and NWM reply](history_health_and_nwm_reply_20261214.md)
supersedes the overnight running status below. **All 331 new NLDAS months are
complete**; USGS stopped on HTTP 429 after **167/335 gauge windows**, leaving
168 windows. Both jobs are closed, and the **251-batch independent review passed**
while correctly reporting incomplete collection. The review diagnoses gauge
midnight/cadence omissions, interprets Cosgrove's operational-version evidence,
and specifies a paced successor and final input checks. No collector, fit or
article change was launched by this review. The
[read-only reproduction](history_health_and_nwm_reply_20261214_reproduce.py)
and [snapshot](history_health_and_nwm_reply_20261214.json) preserve the evidence.

The [December 14 provisional collection](provisional_history_execution_20261214.md)
implements the owner-approved [candidate plan](provisional_history_plan_20261214.md).
Both **real February 1993 pilots passed**, with 28 complete NLDAS weather days
and 28 complete UTC gauge means. **52 focused checks** passed. The finite
331-month NLDAS / 335-window gauge collection is running with independent
per-batch replay and a read-only completion monitor. The shared export passed
against retained data and both real pilots, with 51 provisional origin views.
The [receipt](provisional_history_20261214.json) and
[read-only reproduction](provisional_history_20261214_reproduce.py) distinguish
live progress from scientific acceptance. Historical edition/publication stays
unresolved; no article, fit or training permission changed. This supersedes the
earlier prohibition on candidate acquisition while preserving default source
HOLD and final model-input acceptance requirements.

The [December 13 historical-runtime execution](history_live_runtime_execution_20261213.md)
implements the [finite collection plan](history_live_runtime_plan_20261213.md).
**Seven owned children / nine actual local HTTPS operations** qualified the
unchanged NLDAS and gauge adapters, failure accounting and interruption cleanup;
**30 focused tests** and independent replay of **86 public artifacts** passed.
Both actual component source views still refuse provider collection. The
[handoff](history_live_runtime_20261213.json) binds the exact first missing
February 1993 pilots and **331 NLDAS months / 335 gauge windows**. No provider
request, real credential read, article edit or fit occurred. There is no active
package job to wait for. GEFS numerical completion and its separately held
one-day fallback are recorded in the
[exception recovery](gefs_exception_recovery_execution_20261213.md); do not
repeat those downloads. Historical evidence and real pilot qualification remain
before residual acquisition, scientific bundle acceptance and calibration.

The [December 13 post-GEFS execution](post_gefs_readiness_execution_20261213.md)
implements the [refined readiness plan](post_gefs_readiness_plan_20261213.md).
The newer diagnostic source view reflects all **821 recent GEFS dates and 51
forecast origins** while preserving unresolved scientific decisions. A priced
home-filesystem route fits the observed capacity under a **2 GiB prospective
retained envelope**, preserving the 30 GiB floor and existing data. **32 tests**,
nine synthetic-fixture mappings, **51 source-HOLD checks**, and an
[independent readback](post_gefs_readiness_20261213.json) passed. Collection and
final model-input acceptance have separate prerequisites. No scientific download,
live grant, fitting, source adoption or article edit occurred. Historical source
evidence and live configuration still precede collection and accepted bundles.

The [December 13 shared-history integration](shared_history_integration_execution_20261213.md)
implements the [post-collection plan](shared_history_integration_plan_20261213.md).
One shared GEFS catalog now covers **821 recent-history dates and 1,428 forecast
cases across 51 origins**, using 2,199 unique issue/target rows and 50 exact
overlaps. The shared CSV has physical and log(1+x) values; all model views use
row references. **45 focused tests**, **459 mixed-fixture input mappings** and
**459 pure matrix-constructor checks** passed. The prepared NLDAS connection
also passed inside the existing owned offline child; real source HOLD prevents
launch. [Independent readback](shared_history_integration_20261213.json) confirms
the exact 993/335 request schedules, artifact identities and source restrictions.
No live history acquisition, calibration, fitting or article edit occurred.
The live source-qualified configuration and complete physical bundles remain
later work; the model checks use real weather with synthetic hydrological data.

The [December 13 exact completion record](gefs_residual_and_history_execution_20261213.md)
and [refined plan](gefs_residual_and_history_preparation_20261213.md) supersede
the retrieval HOLD below. The final continuation passed at **15:33:56 PST**;
its watcher confirmed physical closure without signals. The
[independent final replay](gefs_exact_completion_20261213.json) passed at
**15:35:56 PST**, freshly decoding **all 10,416 new native fields / 651 daily
summaries**. **No GEFS requests remain** in this manifest. The 24,768 older
inherited fields retain their prior certificates.

The [remaining-history package](remaining_history_preparation_20261213.json)
binds **993 NLDAS requests / 331 months** and **335 gauge query windows /
10,188 dates**, reusing four NLDAS fields and 27 gauge objects. **59 focused
tests pass.** Scientific edition/publication, gauge training eligibility,
source matching, qualified live-history contracts and first physical-bundle
verification still precede all 51 accepted bundles, calibration and approved
replacement fits. The article and saved fits are unchanged. Earlier entries
below describe dated preparation and HOLD states, not active collectors.

The [December 13 postproduction health check and residual plan](gefs_native_closeout_health_plan_20261213.md)
records a **14:30 PST retrieval HOLD**, after 75/77 production groups passed.
Fresh offline replay verified **all 10,359 retained fields**; only **57 exact
GETs** remain, including one retry and 56 first attempts. The worker/watcher
are closed, so waiting cannot complete the packet. The prior clock ETA is
superseded. The report defines a small cache-preserving continuation and final
union verification; this health check launches no continuation or fit.

The [December 13 adapter recovery plan](gefs_adapter_recovery_plan_20261213.md)
and [actual execution record](gefs_adapter_recovery_execution_20261213.md)
implement the accepted-metadata contract repair and a mandatory full-domain
offline preparation check. The check passed with **10,416 fields / 651 days,
1,272 batch validations and zero HTTP**. A fresh supervised r03 successor
launched at **13:26 PST**; use its receipts for live progress and completion.
Both failed predecessors and all scientific release/fitting gates are preserved.
The **13:42 PST follow-up** records all ten trials passed and 4/77 production
groups accepted. Measured throughput selected four local workers; the remote
route is qualified but slower on this workload. Its provisional
**14:30–15:00 PST** completion estimate was subsequently superseded by the
retrieval HOLD and health check above.

The [December 13 midday health review and restart plan](gefs_dual_site_health_20261213_midday.md)
records complete accepted metadata and a **01:42 PST native-adapter HOLD** before
any new native request. At that observation all collection jobs were closed;
waiting could not advance them. A read-only diagnostic resolves the exact schema
mismatch, reproduces the
full range/domain quote and defines the fresh successor and integration checks.
No production repair or restart was performed by this health review.

The [December 13 Hummingbird continuation plan](gefs_hummingbird_continuation_plan_20261213.md)
and [actual qualification/launch record](gefs_hummingbird_continuation_execution_20261213.md)
document successful remote retained-data qualification, 539 passing tests and
the supervised dual-site successor launched at **00:26 PST**. It waits for
metadata closeout in that launch record; it subsequently stopped before native
issuance, as the midday health review records. The recovery above supersedes
that run. Scientific release and model fitting remain separate.

The [local/Hummingbird acceleration plan](gefs_local_hummingbird_acceleration_plan_20261212.md)
and its [execution record](gefs_dual_site_execution_20261212.md) describe the
initial parallel numerical successor, retained-data equivalence checks,
two-filesystem admission and independent supervision. Their December 12
observations precede the qualified Hummingbird continuation above.

The [finite GEFS recovery plan](gefs_expanded_recovery_plan_20261212.md) and
[actual execution](gefs_expanded_recovery_execution_20261212.md) implement the
evening recovery: 303 tests and actual offline qualification passed; a new
supervised 4,689-query continuation launched at **19:59 PST December 12**.
The original HOLD and all spent requests remain unchanged. The finite resource
proof preserves all hard limits and the 30/40 GiB reserves. Use the dated
execution record and subsequent runtime receipts for current progress.

The [December 12 evening health check and recovery plan](gefs_expanded_health_20261212_evening.md)
records a storage-reserve HOLD at **18:37 PST**: 13/24 monthly metadata batches
passed; 5,727/10,416 requests settled with zero uncertainty; 4,689 exact queries
remain. Both processes are closed. Waiting alone cannot advance the collection.
The report distinguishes actual free disk from reserved obligations and defines
a prospective recovery without repeating spent requests or changing old evidence.

The first 120-day GEFS native packet **closed and passed independent replay at
11:18:29 PST on December 12**, with **1,920 fields / 120 daily records**. Its
worker, watcher and closeout processes have physically closed. The
[native execution record](gefs_native_execution_20261212.md) preserves the dated
launch observations and links their later closeout.

The [expanded preparation plan](gefs_expanded_preparation_plan_20261212.md) and
[execution record](gefs_expanded_preparation_execution_20261212.md) cover the
next scope: freshly verified reuse of 24,768 retained native fields and the
remaining 5,208-parent historical domain. The
[offline scope audit](gefs_expanded_scope_preparation_20261212.md) derives the
exact metadata queries and inherited spending before bounded collection. Native
extraction requires its later exact quote and authority. Scientific source
acceptance and fitting remain separate; zero of 51 complete common-input
bundles is accepted.

The [December 12 metadata closeout and next-stage plan](gefs_metadata_closeout_health_20261212.md)
records all three batches completed at 07:15 PST and fresh independent replay of
960 objects, 1,920 ranges and 1,896 settled requests. No metadata runs remain.
The native stage above follows that closeout; the
[bound health report](gefs_metadata_closeout_health_20261212.json) retains the
closure evidence and conservative native-byte quote.

The [December 12 partial-continuation plan](gefs_partial_continuation_plan_20261212.md)
and [actual execution](gefs_partial_continuation_execution_20261212.md) establish
the 582-parent technical handoff, exact 755-request remainder, full ancestry
projection, preserved failed setup and successful owned offline qualification.
The three finite metadata batches subsequently closed and passed acceptance. The
execution record explains the measured resource policy and parent CPU amendment;
scientific bundle acceptance and fitting remain later stages.

The [prospective interface repair](gefs_successor_usage_repair_plan_20261211.md)
and [actual successor execution](gefs_successor_execution_20261211.md) preserve
the r01 zero-HTTP qualification HOLD, add the exact missing packet-usage
adapter, verify the full 31-attribute assembler interface, and retain every
failed child and previous request. The separate r02 sources pass 137 focused
tests and actual bounded read-only replay; actual callback qualification and
timing admission remain distinct production gates.

The [postclosure plan](gefs_postclosure_review_plan_20261211.md) and
[actual execution](gefs_postclosure_review_execution_20261211.md) establish
accepted closure of all 128 admitted records and the exact 823-record
remainder. The original clock HOLD is preserved with its independent
acceptance; a separately counted publisher saved the unchanged compact
handoff. A [bounded actual-tree benchmark](gefs_closed_inventory_benchmark_20261211.md)
tests the accounting candidate before any full resource-callback qualification.
Its actual median paired saving was 0.410 seconds, below the fixed advancement
criterion; retain the default. The [finite successor plan](gefs_successor_execution_plan_20261211.md)
defines qualification and collection with inherited costs and new finite clocks.
The [successor contract](gefs_successor_collection_contract_20261211.md)
preserves all three ledgers, 254 charged requests, exact remaining modes and
existing resource/scientific requirements. The execution record gives actual
results, measurements and decisions.

The [closed-batch GEFS handoff plan](gefs_metadata_handoff_plan_20261211.md)
and [execution record](gefs_metadata_handoff_execution_20261211.md) add a
read-only progress observer and compact, certificate-aware successor evidence.
They preserve the current collector and acceptance verifier, distinguish
captured records from final acceptance, reconcile all three closed ledgers
and derive the remaining scope without resetting costs. The separate
[accounting prototype](gefs_inventory_mask_prototype_20261211.md) passes isolated
equivalence checks but is not deployed. A subsequent acquisition requires
complete closeout, a finite prospective authority and actual qualification;
scientific input eligibility and model fitting retain their separate gates.

The [loader and acquisition-preparation execution record](nwm_loader_release_preparation_execution_20261210.md)
and [final staged plan](nwm_loader_release_preparation_plan_20261210.md) add a
separate [v2 source-aware loader](qualified_origin_inputs_v2_20261210.md),
an [incremental first-bundle price model](first_qualified_bundle_pricing_20261210.md)
and a [targeted NWM evidence package](nwm_targeted_evidence_packet_20261210.md).
Geographic/version checks bind actual assets and independently observed arrays;
shared historical files support cutoff-specific temporal selections. The
offline fixture execution and separately authorized boundary-header probe have
distinct permissions. Scientific source acceptance, complete-history acquisition,
real-origin mappings and replacement fits retain their separate requirements.

The [NWM version and dependency execution record](nwm_version_bundle_preparation_execution_20261210.md)
and [bounded plan](nwm_version_bundle_preparation_plan_20261210.md) distinguish
the two observed native versions from older registry labels, review the
v2.1/v2.2 correspondence evidence and prepare the first-origin dependency
contract across all 51 cutoffs. The [cached audit](nwm_cached_version_correspondence_20261210.md),
[primary review](nwm_version_primary_review_20261210.md) and
[dependency guide](first_origin_dependency_contract_20261210.md) preserve exact
evidence scopes. Source acceptance, shared-history acquisition and real no-fit
mappings remain conditional; the existing collector and finite observer continue.

The [source-evidence execution record](source_evidence_resolution_execution_20261210.md)
and [reviewed plan](source_evidence_resolution_plan_20261210.md) reconcile new
boundary evidence, narrow CFS/GloFAS interpretations, investigate consumed NWM
records and independently observe the existing jobs. The older member-index
inventory has 50 origins; the numerical weather study retains 51. Source
acceptance and complete-history preparation remain conditional. The article
and reference fits are preserved; no calibration or replacement fit is included.

The [post-PR #43 forward plan](qualified_input_release_forward_plan_20261210.md)
and [preparation execution record](qualified_input_preparation_execution_20261210.md)
cover new historical-boundary diagnostics, the final GEFS typed adapter,
complete source-union bookkeeping, shared-history costing and the guarded
nine-model input driver. The bounded diagnostics and synthetic matrix checks
passed. Real-origin release/mapping remains conditional on source-cohort,
publication and complete-support evidence; no calibration or fit was launched.

The [source-qualification and shared-release plan](source_qualification_to_shared_release_plan_20261210.md)
and [execution record](shared_source_release_execution_20261210.md) advance
the current basin, fixed geographic candidates, observation-quality masks,
scoped source policy and efficient weather retrieval. The execution distinguishes
accepted physical/technical evidence from unresolved historical source editions
and publication. Complete history and real-origin mappings remain conditional
on those source requirements; calibration and replacement fitting are separate.

The [physical-input preparation specification](physical_correspondence_and_input_readiness_plan_20261210.md)
and [execution record](physical_input_readiness_execution_20261210.md) integrate
the NASA response, retained river correspondence, contrasting UTC gauge months
and a bounded final-origin GEFS supplement.
GEFS numerical coverage now includes all 51 origins; the verification-only
gauge tables cover 729 dates, with 721 numerically usable days and explicit
missing/quality masks. The owner's explicit
[NLDAS policy amendment](nldas_provider_response_assessment_20261210.md#policy-update-following-the-explicit-owner-answer)
permits assessing provider-supported conversion equivalence for the fixed older
prefix; physical definitions, historical editions and publication remain
separate requirements. Old authorities, evidence and source holds are preserved.
No article change, calibration or replacement fit is included. The execution
record and bound runtime receipts distinguish completed work from live jobs.

The [terminal reconciliation plan](terminal_reconciliation_plan_20261210.md) and
[execution record](terminal_reconciliation_execution_20261210.md) resolve an
order-sensitive closure defect with a new offline audit and a narrowly scoped
[acceptance bridge](terminal_acceptance_bridge_20261210.md). The native replay
passed for 50 origins; the 51st remained held at that reconciliation snapshot.
Bounded follow-ons cover the
[GloFAS LDD evidence](glofas_ldd_completion_20261210.md),
[current weather-reader diagnostic](current_weather_reader_20261210.md) and
[post-settlement metadata continuation](qualified_metadata_continuation_20261210.md).
Original authorities and request histories remain intact. Scientific input
acceptance, calibration and replacement fitting remain separate gates.

The [overnight preparation plan](overnight_source_preparation_plan_20261210.md)
and [implementation record](overnight_source_preparation_execution_20261210.md)
add finite, source-bound follow-ons while preserving the active collectors:
combined [resource supervision](overnight_source_resource_supervision_20261210.md),
two [NWM archive HEADs](nwm_parameter_archive_headers_20261210.md), a bounded
[UTC gauge month and full-calendar proposal](usgs_utc_history_pilot_20261210.md),
and a small post-settlement historical metadata cost sample. Their admission
requires actual dependency closure and storage fit; source acceptance and all
replacement fits remain separate. Runtime status supersedes dated progress.

The [December 10 source-qualification plan](source_qualification_next_plan_20261210.md)
and [execution record](source_qualification_execution_20261210.md) document the
qualified [modern gauge overlap](usgs_modern_overlap_20261210.md),
[NWM production-metadata discovery](nwm_versioned_reach_metadata_20261210.md),
[initial GloFAS identity hold](glofas_native_routing_20261210.md) and explicitly
revised [coherent native capture](glofas_coherent_response_20261210.md).
The source-bound capacity queue and read-only observer are finite. The 22-group
cohort table preserves all 408 criteria and 51 origin roles. Source acceptance,
full-history readiness, calibration and replacement fitting remain separate;
the article and reference fits are unchanged.

The [source-correspondence plan](source_correspondence_plan_20261209.md) and
[execution record](source_correspondence_execution_20261209.md) extend independent
preparation with version-scoped [NWM reach checks](nwm_reach_correspondence_20261209.md),
[GloFAS geographic support](glofas_spatial_correspondence_20261209.md), an
[edition/publication ledger](source_edition_evidence_20261209.md), and the
[original-budget gauge continuation](usgs_unattempted_month_20261209.md).
The new evidence includes a retained-v3 NWM spatial discrepancy and 28 additional
gauge days. Numerical support, spatial correspondence and historical availability
remain separate; no input source or replacement fit is accepted here.

The [independent input qualification plan](independent_input_qualification_plan_20261209.md)
and [execution record](independent_input_qualification_execution_20261209.md)
cover the work that can proceed alongside existing downloads: UTC gauge
coverage, hydrological source support across all 51 cutoffs, and the explicit
[feature preparation checks](feature_preflight_guide_20261209.md). The
[rolling metadata guide](rolling_gefs_metadata_inventory_20261209.md) documents
conservative failure accounting and the reviewed zero-request waiter
replacement. Source acceptance and calibration remain conditional on their
separate evidence; this stage launches no model fits.

The next [one-origin qualification plan](common_input_qualification_next_plan_20261209.md)
uses the implemented preparation tools without restarting collection. It
prioritizes formal preservation, retained first-origin source support, and
historical evidence/cost requirements before conditional native preparation
and nine-model release checks. Its
[implementation record](common_input_qualification_execution_20261209.md)
documents the streamed-preservation profile, retained native-support findings,
feature carry-in and bounded deferred metadata inventory. Scientific source
acceptance and named full-data fitting approval remain separate requirements.

The [common-input release plan](common_input_release_next_plan_20261209.md) and
[preparation execution record](common_input_release_execution_20261209.md)
cover terminal acceptance of the running collection and parallel work toward
one source-qualified calibration-origin bundle. The explicit mean/control
assessor and first-origin evidence packet preserve the source, resource and
all-nine mapping requirements. The terminal auditor waits for the existing
collector to stop; it cannot restart collection or launch fitting. Source
acceptance remains conditional on the recorded evidence.

The [service-recovery implementation and execution record](gefs_service_recovery_execution_20261209.md)
implements the [staged plan](gefs_service_recovery_plan_20261209.md), cumulative
accounting, deferred service recovery and per-origin compact export. The
[collector protocol](gefs_service_recovery_protocol_20261209.md) and
[versioned consumer guide](gefs_versioned_consumer_monitor_20261209.md) describe
the qualified interfaces. Historical/source acceptance and replacement fitting
remain separate requirements; see the [current source handoff](gefs_service_source_handoff_20261209.md).

The preceding [recovery plan](weather_input_recovery_and_release_plan_20261209.md)
and [implementation record](weather_input_recovery_execution_20261209.md)
cover the failed future campaign's explicit continuation, inherited accounting,
offline January/October recovery and bounded live qualification. The later
continuation stopped at **16:09 Pacific** after another range exhausted both
HTTP-503 attempts, leaving 635 parents / 1,270 fields at that dated boundary.
Current recovery coverage is in the new execution record above. The
[mean/control policy](mean_weather_policy_decision_20261209.json) is optional:
the original member contract remains intact. Source acceptance and fitting
remain separate requirements. The [gauge quality assessment](usgs_quality_policy_impact_20261209.md)
records additional masks under an approved-only candidate policy; it adopts
neither that policy nor a historical source. The
[source qualification matrix](weather_source_qualification_status_20261209.md)
assigns each unresolved component a specific evidence requirement and next action.

The [input-completion plan](weather_input_completion_plan_20261209.md) and
[execution record](weather_input_completion_execution_20261209.md) document
the complete 28-day GEFS assessment, 18 feature specifications and an explicit
mean-plus-control definition for bounded future-candidate preparation. Native
bodies for the January issue fall by 93.41248%; this is not a predictive
equivalence claim. The [typed shared reader](shared_mean_weather_20261209.md)
preserves the member route and supports all nine model mappings. The
[source disposition](weather_input_source_disposition_20261209.md) and
[finite campaign controls](weather_mean_campaign_preflight_20261209.md) retain
historical/source and fitting holds; see runtime health for collection progress.

The [bounded GEFS mean/control plan](gefs_mean_control_plan_20261209.md)
and [observed results](gefs_mean_control_execution_20261209.md) qualify a
candidate ensemble-mean representation using retained individual forecasts.
All 48 endpoint and 12 daily comparisons pass the declared conditional bounds;
the same six-day native-body cost falls by 93.284%. The values are not exactly
equal. The [source interpretation](gefs_mean_control_source_review_20261209.md)
and [reference/storage audit](gefs_mean_control_storage_20261209.md) retain the
separate historical, coverage and representation decisions. The existing
31-member contract, source-adoption gates, article and fits remain unchanged.

The [9 December GEFS parent/index recovery plan](gefs_parent_recovery_plan_20261209.md)
and [execution record](gefs_parent_recovery_execution_20261209.md)
continue preparation after the prior controller's structural stop. The
[exact-parent diagnostic](gefs_exact_parent_diagnostic_20261209.md) preserves
the inconsistent public index and distinguishes metadata from native-content
evidence. The [dated storage preflight](weather_storage_preflight_20261209.md)
and [historical-input decision handoff](weather_input_decision_handoff_20261209.md)
retain the source and joint-capacity gates. Earlier descriptions below of a
continuing GEFS controller describe their dated snapshots. This new stage
does not adopt historical inputs, launch calibration or replace article results.
The [partial index inventory guide](gefs_partial_index_inventory_20261209.md)
documents the separate continuation with one proven truncated object and
hard exclusion of native extraction and complete-release promotion.

The [actual model-consumer plan](model_consumer_qualification_plan_20261208.md)
and [execution record](model_consumer_qualification_execution_20261208.md)
continue preparation through the actual Gaussian and AL/exAL algorithms,
explicit missing-response handling, predictive synthesis and compact exports.
The [GIG numerical correction](quantile_gig_crosscheck_budget_20261208.md)
records the targeted strict-budget fix. The [storage assessment](model_consumer_storage_20261208.md)
and [finite original-parent investigation](source_parent_recovery_20261208.md)
retain independent full-history and source-eligibility gates. Synthetic
implementation evidence does not promote an authoritative input collection or
replace the article's forecasts. The existing readiness contract remains
unchanged until its scientific source and numerical decisions are settled.

The [weather-source evidence and shared-input plan](weather_source_handoff_plan_20261208.md)
and [execution record](weather_source_handoff_execution_20261208.md) record the preceding
bounded preparation stage. Two targeted NOAA records were recovered, with the
complete prior download history preserved; neither closes the original-edition
gate. The [comparison eligibility matrix](weather_pilot_eligibility_20261208.md)
separates older-prefix evidence from later dates and identifies three
collection-specific monthly-release conflicts. The [input/storage handoff](weather_input_release_handoff_20261208.md)
distinguishes existing design readbacks from actual nine-model qualification
and specifies the next bounded checks. Historical source eligibility and an
authoritative common input release remain HOLD. The article and reference fits
are unchanged; the independent GEFS forecast controller continues.

The [historical transition stage plan](cfs_transition_stage_plan_20261208.md)
records the preceding bounded investigation: actual 2011 native observations,
separate numerical-edition/publication review, and a reproducible finite
CFS–GEFS diagnostic. Its [execution record](cfs_transition_stage_execution_20261208.md)
reports observed outcomes and remaining source gates. The earlier readiness
HOLD is preserved; a recorded diagnostic exception permits small structural
observations without adopting historical inputs or authorizing full-history
acquisition. GEFS forecast preparation continues under its existing controller.

The [source-evidence and GEFS recovery plan](gefs_recovery_source_plan_20261208.md)
and [execution record](gefs_recovery_source_execution_20261208.md) continue the
bounded qualification work. They preserve the original scientific producers
and download ledger while qualifying explicit transient-GET recovery. The
[cohort evidence matrix and time contract](cfs_cohort_evidence_plan_20261208.md)
record the authorized NCAR request, retained-source replays and the distinction
between initialization, valid endpoint and parent provenance. Historical source
eligibility remains separate from transport and numerical completion.

The [historical source decision plan](cfs_source_decision_plan_20261208.md) and
[combined execution assessment](cfs_source_decision_execution_20261208.md) are
the latest bounded source review. They combine the [regional soil assessment](cfs_regional_soil_assessment_20261208.md),
[historical edition/publication assessment](cfs_historical_edition_assessment_20261208.md)
and [rolling historical GEFS inventory](weather_history_bridge_qualification_20261208.md).
The fixed regional candidate and finite daily arithmetic are supported;
historical numerical-edition/publication evidence and transition compatibility
remain unresolved. These reports preserve the earlier snapshots below and do
not authorize calibration, full-history acquisition or article-result replacement.

The [upstream soil qualification plan](cfs_upstream_plan_20261208.md) and
[execution assessment](cfs_upstream_execution_20261208.md) continue the spatial
investigation using a complete catchment-based candidate domain, fixed bitmap
selection, boundary sensitivity and retained native-data replay. The
[soil export and edition review](cfs_soil_export_eligibility_20261208.md)
separates the strengthened physical interpretation from unresolved historical
source eligibility. Earlier reports below remain preserved snapshots.

The [fixed soil support and two-day plan](cfs_fixed_soil_plan_20261208.md)
continues the spatial investigation after the nearest-cell failure. It preserves
the original failed result and distinguishes regional-proxy diagnostics from
production source adoption. Its [execution report](cfs_fixed_soil_execution_20261208.md)
records four passing probes, two independently reproduced complete UTC days,
708 passing tests and the early candidate's unresolved geographic adequacy.

The [point 1 execution plan](cfs_point1_execution_plan_20261208.md) continues the
historical-weather investigation through the authenticated GDEX subset service.
Its [execution report](cfs_point1_execution_20261208.md) records that stage's source
qualification. The earlier CFS access-stop report below is a preserved
snapshot; it does not describe the later successful metadata and native probes.

The [CFS qualification execution and assessment](cfs_native_qualification_execution_20261208.md)
records the implemented [plan](cfs_native_edition_qualification_plan_20261208.md),
644 passing offline tests across the connected and final targeted suites, complete early/modern catalogues and four
advertised variable/subset routes. Numerical access returned HTTP429 before
any native field or daily value was qualified. Historical editions remain
unresolved; no source was adopted and no hydrological fit was launched.

The [Stage 1 historical weather source qualification plan](stage1_weather_source_qualification_plan_20261207.md)
defines the bounded ERA5 and CFS investigation and source-decision criteria.
Its [execution and assessment](stage1_weather_source_qualification_execution_20261207.md)
records completed GEFS qualification and replay, CFS metadata findings, tests
and real-data ERA5 checks blocked by archive HTTP429 responses. No historical
source was adopted and no model-fitting campaign was launched.

The [historical weather recovery and forecast preparation plan](weather_archive_recovery_plan_20261207.md)
organizes the current parallel NLDAS recovery, archived ERA5 investigation and
revised GEFS preparation. Its [execution report](weather_archive_recovery_execution_20261207.md)
separates archived-file inventories, complete numerical paths and pending source
decisions. NASA's outstanding request does not prevent these preparation tasks.

The [weather comparison through refitting plan](weather_comparison_to_refit_plan_20261207.md)
gives the broader sequence. The [daily execution record](daily_weather_execution_20261207.md)
reports the completed bounded source checks, compact interface preparation and
remaining decisions. The user requires recovered original NLDAS editions;
the [recovery review](original_nldas_recovery_20261207.md) records that constraint
and the approved provider request. No new fitting campaign has started.

The [direct regression and transfer extension plan](direct_regression_transfer_extension_plan.md)
is the current requested structural work: direct coefficient states in all nine
variants, time-varying observation loadings, explicit state/projection maps and
bounded qualification before calibration. The opt-in capability is now implemented;
the [execution report](direct_regression_transfer_execution.md) records qualification,
explicit limitations and the remaining real-data decisions. Existing reference
fits remain authoritative.

The [current health check and next stages](calibration_health_and_next_steps.md)
confirm completed preparation, distinguish future model fits from input tasks,
and give the remaining decisions, run-count scenarios and California timing.

The [historical publication recovery audit](historical_publication_recovery.md)
records the agreed issue-day information rule, public metadata evidence,
unrecoverable routine PRISM vintages and the next source-availability choice.
It does not qualify reconstructed inputs or authorize model fitting.

The [historical/forecast source recommendation](historical_forecast_source_recommendation.md)
distinguishes discharge version matching from weather-predictor compatibility,
examines GEFS and long-history alternatives, and proposes a bounded comparison
before selecting sources or model parameters.

The [calibration preparation execution report](calibration_preparation_execution.md)
is the current implementation status. It documents the 51-origin input
registration, strict issued-input branches, prior interfaces, compact forecast
consumers and bounded qualification. Production producer qualification and
scientific decision closure precede any new calibration campaign. Existing
reference fits and the article are preserved.

The proposed [calibration and validation plan](calibration_validation_plan.md)
sets out the 1993 history rule, chronological origin split, issued-forecast
inputs, staged parameter selection and compact output retention for the next
study. It does not authorize fits or replacement of current article results.
The accompanying [readiness audit](calibration_validation_readiness_audit.md)
records the source evidence, remaining decisions and reasons for refining it.

The subsequent AL/exAL investigation is documented in the
[quantile audit and refit decision](quantile_execution_report.md), with a
[shared six-route derivation](quantile_theory.tex),
[integrated factor checks](quantile_integrated_findings.md) and
[policy coverage](quantile_policy_coverage.md). It preserves the article and
Gaussian replacement results. The dated study below describes the earlier
Gaussian investigation; its limited quantile coverage is superseded by that
separate quantile report.

The proposed structured exAL scale/skewness update has its own
[derivation and integration plan](quantile_structured_update.md) and
[component findings](quantile_structured_findings.md). It is evaluated as an
isolated candidate; the current native drivers retain their LD factor.

The subsequent full-history Gaussian campaign is documented in the
[final refit report](full_history_refit_closeout/closeout.md) and
[integration record](full_history_refit_closeout/README.md). It replaces all
fifteen Gaussian publication fits, retaining all thirty quantile results.
The dated bounded-study reports below preserve their original scope and
decisions; statements there about pending Gaussian refits describe that earlier
stage. The [current-authority guide](current_authority_wiring.md) explains how
workflow reports use the verified replacement set.

This audit implements the staged investigation agreed on 2026-12-05. It concerns
the nine N/AL/exAL × U-T1/M-T0/M-T1 variants, with Gaussian implementations first.
The article, its tables, figures and reported numerical results are preserved.
Diagnostic results are not publication replacements.

The completed study passed **659 assertions across 12 test files** and all
**35 recorded commands**. It includes five paired Gaussian simulations
(15 baseline fits), two sensitivity fits, three real-data subset fits and the
terminal historical filter. Both multivariate subset fits converged, with
returned-factor residuals below 9e-8. The univariate model uses conjugate
normal–inverse-gamma filtering; the multivariate models use variational inference.
The six AL/exAL variants have theory/source mappings and targeted component
checks, rather than complete new fits.

The [execution report](execution_summary.md) gives the findings, results and
required next fits. All three Gaussian variants need replacement fits before
their corrected results can replace publication results. AL/exAL replacement
decisions depend on the affected route. Full dynamic posterior accuracy remains
a further validation question. The article's source, PDF and result manifest
retain their original hashes.

## Evidence and specifications

- [Gaussian derivations](gaussian_theory.tex): common-scale conjugate univariate
  inference, Student-t prediction, fixed-sequence multivariate CAVI and its
  relationship to adaptive discount covariances.
  The [compiled PDF](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r03/theory/compile/gaussian_theory.pdf)
  has a clean two-pass build; its source/PDF hashes and final logs are recorded in
  [the typesetting manifest](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r03/theory/compile/typesetting_manifest.json).
- [All-nine model and equation map](theory_and_code_map.md).
- [Gaussian core findings](core_findings.md): mathematical reference calculations,
  active likelihood and covariance updates, and source-level corrections.
- [Prediction findings](prediction_findings.md): direct versus reconstructed
  predictions, units, random innovations, full loadings and covariance sampling.
- [Quantile findings](quantile_audit.md): actual legacy functions, latent moments,
  transformed targets, entropy and a bounded non-conjugate approximation benchmark.
- [Execution plan and decisions](implementation_plan.md): dependencies, acceptance
  criteria and reasons for narrowing the experiments.
- `execution_summary.md` and `execution_summary.json`: consolidated execution
  evidence generated after the study. Incomplete experiments remain explicit.

The February equation-to-code audit predates the current Gaussian fitting path.
It remains historical context, not validation of `08_vb_cavi_exact.R`.

## Reproduce the bounded study

Run from the audit checkout using Python3 and R with the recorded dependencies:

```sh
audit_output=/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r04
python3 scripts/run_model_audit.py --phase all --output "$audit_output"
pdflatex -interaction=nonstopmode -halt-on-error -output-directory="$audit_output/theory/compile" docs/model_audit/gaussian_theory.tex
python3 scripts/record_model_audit_environment.py --output "$audit_output/installed_environment.json"
python3 scripts/summarize_model_audit.py --input "$audit_output" --output "$audit_output/report"
```

The configuration is `config/model_audit/gaussian_20261205.json`. A new output
directory avoids overwriting an earlier study. The stages can also be run as
`--phase tests`, `--phase synthetic`, and `--phase real` against one output
directory. Tests must pass before simulations, and simulations precede real data.
Implementation and configuration hashes prevent resuming against untested code.
Each command records its starting source fingerprint; source changes during a
command invalidate its completion. Test warnings or skipped checks stop the gate.

The initial `model_audit_20261205_r01` output is preserved as a preliminary audit.
Its real-data phase was deliberately stopped after the univariate seasonal-loading
omission was confirmed. `interruption_decision.json` records that decision.
An early deterministic run in `model_audit_20261205_r02` was also stopped to
include the analogous optional covariate-padding correction before the final
freeze. Its interruption record identifies the affected source.
The final study uses a new `model_audit_20261205_r03` directory and repeats the
deterministic and synthetic stages against the corrected specification.

The runner uses one process and one numerical-library thread, clears inherited
research overrides, records command/log/source hashes, and retains time-limit
status. It never invokes the production multi-origin campaign or article exporter.
Standalone Gaussian theory is compiled as part of the test stage. Large binary
results remain in the separate audit output tree; source, tests and compact audit
documentation are versioned.

## Exact scope of the experiments

1. Independent deterministic tests compare active Gaussian calculations with a
   joint-precision posterior, including rectangular transitions and lag covariance.
   Analytic distributions and numerical quadrature test predictive and latent
   calculations separately from backend agreement.
2. A scalar independent-normal/inverse-gamma model is integrated over log variance
   to measure fixed-model Gaussian VB approximation error. An actual legacy
   scale/skewness coordinate update is compared with independent 2D quadrature.
   Neither benchmark certifies a full dynamic posterior.
3. Five paired synthetic series are used for the three Gaussian variants. They
   establish behavior and cost, not precise repeated-sampling coverage. One
   predeclared common-discount alternative and one history-dependent prior experiment
   use the same first generated series; no winner is selected.
4. Real observations are restricted to 2010-01-01 through 2022-12-25. Covariate
   lags are rebuilt within the subset, losing the first three days: effective
   fitting starts on 2010-01-04. Fits are cold-started.
5. The scored origin is the archived 2022-05-11 issuance, with verification through
   2022-06-08. N-U-T1, N-M-T0 and N-M-T1 share identical dates and declared inputs.
6. A historical univariate filter through 2022-12-25 provides the terminal
   reference. It uses no post-endpoint outcomes or issued-forecast inputs.

Scores in this audit are exact scores of the empirical predictive distribution
on the log1p scale, explicitly labelled as such. They are not substituted for the
article's existing score definitions or reported values. Forecast diagnostic PDFs,
quantiles and compact posterior factors are retained per case.

## Acceptance and interpretation

- Independent calculation failures stop dependent stages.
- Before real-data fitting, all 15 baseline Gaussian simulations must converge
  under the declared rule and have returned-factor relative residuals at most
  0.001. Passing this numerical gate is not a calibration claim. Sensitivity cases
  retain their own convergence status rather than being used to choose settings.
- A covariance safeguard is not evidence that an unrepaired update is valid;
  record its intervention and preserve raw/export distinctions.
- A time-limited or iteration-limited fit is not labelled converged.
- The Gaussian recorded objective is explicitly a partial proxy, not a proven
  complete ELBO. Adaptive historical covariances are distinguished from fixed-model
  CAVI; returned-factor residuals are retained for investigation.
- High discounts are controlled settings, not guarantees of forecast superiority.
- Marginal predictive draws do not establish valid joint trajectories.
- Parameter uncertainty and predictive uncertainty are distinct quantities.
- Historical source reconstruction can be incomplete even when compact outputs
  survive. Installed versions alone do not identify the functions used in old runs.
- Complete legacy fit equivalence and full-model posterior accuracy remain separate
  questions. The local tests report exactly which components they establish.

Confirmed corrections have small regression examples and are described in the
findings documents. Their effect on the historical article results requires later
replacement fits. The present work does not silently regenerate those results.

## Installed-package provenance

After the tests, record the R installation used to resolve the quantile synthesis
API and its dependencies without rerunning a test or fit:

```sh
python3 scripts/record_model_audit_environment.py --output /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/model_audit_20261205_r03/installed_environment.json
```

The recorder queries versions and resolved package paths under `Rscript --vanilla`
and fingerprints DESCRIPTION and available R lazy-load databases, with UTC file
modification and capture times. Missing packages remain explicit. This is labelled
as an installation snapshot captured after tests; Gaussian study cases retain
separate loaded-namespace records. Neither record reconstructs historical function
origins from earlier article runs. The execution summarizer includes the snapshot
and its SHA256 alongside the study evidence.

Current finite stage: [two real-data conditional covariance diagnostics](covariance_real_diagnostics_20261217.md); [runtime pointer](../../config/current_covariance_real_diagnostic.json).
