# Current plan: from completed diagnostics to a defensible forecasting study

Updated December 17, 2026, after implementing the remaining preparation interfaces.
**Scientific settings remain proposals.** This document
supersedes earlier next-step queues. It authorizes no source adoption, parameter
selection, calibration job, full-history reference fit or manuscript change.
The detailed [calibration reference](calibration_validation_plan.md) supplies
retention and scoring definitions; its older method-status statements and larger
candidate menus do not override this plan or the subsequent covariance closeout.

## Implementation boundary

The latest instruction authorizes implementation of the preparation. The revised
packet, analytical prior implications, relative-gain comparison and cached seasonal
comparison are implemented and tested. They do not record agreement on source
assumptions or numeric calibration settings. The earlier explicit-approval
requirement for full-history fitting remains in force. No production guard has
been removed and no fitting queue is running. The background design below becomes
executable only through the agreed production handoff.

## Implemented decision packet

The [December 17 decision packet](calibration_decision_packet_20261217.md) now
provides the concrete source dispositions, parameter examples, scoring choices,
resource scenarios and first-job proposal. Its [pointer](../../config/current_calibration_decision_packet.json)
binds a validated, non-executable proposal. Four proposed GloFAS exclusions would
leave 20 assessment origins; this calendar change is unagreed. The consumed weather
histories have no concurrent overlap, so no source correction was inferred.
Antecedent features would need pre-1993 precipitation carry-in. The common-mask, relative-gain and cached seasonal
selection interfaces were implemented and fixture tested; no real selection or fit
was performed. The next step is agreement on that packet, beginning with input
scope, rather than another generic audit.

## 1. Starting point and recommendation

The useful next step is to settle the study's input assumptions and calibration
protocol, then qualify the actual production path as part of its first approved
batch. There is no outstanding numerical job to wait for. Additional arbitrary
2010-start diagnostics would largely repeat completed work.

| Item | Established state | Consequence |
|---|---|---|
| Numerical inputs | All 51 origin views prepared; 918 earlier common-model maps; selected NWM reach 17682474 | Reuse the catalogue and shared immutable history. Do not recollect everything. |
| GloFAS location | Western cell 37.05 N, 122.15 W selected on geographic evidence; paired histories and all forecasts prepared | Use the explicit overlay as a coarse basin proxy; preserve its support limitations. |
| Historical editions | Owner permits documented retrospective training archives, existing gap fills and exclusions | Original-edition recovery is no longer a blanket prerequisite. Issued forecasts retain their own evidence requirements. |
| Conditional covariance | Mathematical/native references and short synthetic checks completed | Reuse them for unchanged formulas. |
| Targeted real-data checks | AL M-T0 q0.50 passed at 74 iterations; exAL M-T1 q0.95 at 166; no warnings; zero covariance-update recomputation errors | The two-case numerical stage is closed. This establishes stability at that scope, not general posterior accuracy or predictive skill. |
| Report repair | Separate checked closeout resolves JSON rounding; fit/state/frozen code preserved | Read the bound final decision rather than interpreting the historical controller's reporting failure as a failed fit. |
| Full-history production | 1993 views are prepared; actual production fitting permission/interfaces remain separate | A 2010 diagnostic pass does not authorize or establish readiness of a 1993 production fit. |

Evidence: [input pointer](../../config/current_input_preparation.json),
[spatial closeout](glofas_spatial_decision_20261217.md),
[source dispositions](source_dispositions_20261217.md), and
[covariance execution and report closeout](covariance_real_diagnostics_20261217.md).

## 2. Stage A — finish the finite input decisions

**Purpose:** determine the precise input release and claims the study will use.
This is a source interpretation/adoption decision, not another download campaign.

| Remaining subject | Proposed treatment and smallest necessary action |
|---|---|
| NWM reach/version scope | Retain the gauge-matched reach. Document applicability of the crosswalk to each consumed version; use existing native IDs, chronology and provider evidence. Record any assumption or restrict the affected cohort. Preserve labelled earlier-issued historical gap fills. |
| Four later GloFAS forecast generations | Record explicit evidence, permitted retrospective-archive interpretation or exclusion for each affected generation. Do not assume forecast publication merely from a later archive object date. Recalculate origin roles if an exclusion changes the calendar. |
| GEFS archive/public-stream interpretation | State the actual source inference, fixed spatial/soil operator, previous-day cycle, physical-scale aggregation and existing exception. Confirm which forecast claims the retained evidence supports. |
| NLDAS-to-GEFS historical transition | Treat precipitation and soil as separate questions. The consumed histories do not overlap concurrently, so their before/after summaries cannot identify a source correction. Recommend retaining the unadjusted heterogeneous-source predictor as a declared baseline assumption. If an adjustment is intended, first propose a bounded same-date diagnostic overlap from appropriate archives; no mapping is justified from the present seam alone. Units alone do not establish interchangeable processes. |
| USGS and NLDAS historical editions | Retain the already agreed retrospective-history assumption, quality masks and revision exclusions. Do not request that permission again or reopen impossible original-file recovery. |

For each subject record: claim, existing evidence, accepted assumption or
exclusion, affected dates, and consequence for eligible origins. Unavailable
provider replies are not automatically a reason to stop: explicitly choose a
defensible narrower claim or exclusion. Physical incompatibility cannot be
resolved by relabelling a status.

**Exit:** one versioned study-input release binding the base archive, GloFAS
overlay, masks, source assumptions and origin eligibility. A numerical preparation
manifest with `source_adopted=false` must not be silently treated as an accepted
production input. No new source is required unless a specific decision fails.

## 3. Stage B — agree the temporal design and scoring before selection

The prepared catalogue and the recommended, still-unagreed source exclusions
have distinct calendars:

| Role | Prepared catalogue | Recommended primary scope | Dates/use |
|---|---:|---:|---|
| Calibration | 21 | 21 | 2021-01-23 through 2021-11-19; nominate and compare specifications |
| Separation | 3 | 2 | December 4/19, 2021 retained; January 3, 2022 set aside |
| Assessment | 23 | 20 | 2022-01-18 through 2022-12-14; March 4/19 and April 3 set aside |
| Illustrations | 4 | 4 | Outside equally weighted regular-grid scores |

No calendar is changed by this preparation. The proposed exclusions are
based on source evidence and must be decided before scores are used. They remove
three wet-season assessment origins: wet/dry counts become **7/13**, compared
with **10/13** in the full prepared assessment calendar. Report those denominators
and the restricted source-supported scope; do not imply unaffected coverage of
all wet episodes. Existing retrospective-history permission is not being reopened.

All model histories start in **1993**. Every variant at a given origin uses the
same approved physical input bundle, information deadline, observation mask and
forecast weather representation. Preserve direct regression and transfer timing,
the M-T0/M-T1 distinction, and the recursive univariate quantile forecast rule.
Use actual issued forecasts and the agreed physical-scale weather summary.
Later origins may assimilate newly available training observations; assessment
performance must not reselect the frozen protocol.

Check the availability of the final calibration outcomes before freezing
selection: November 19's 28-day window ends December 17, 2021, before the first
assessment origin. Calendar separation alone does not establish publication.
Previously examined examples require describing this honestly as retrospective
chronological assessment, rather than newly untouched prospective testing.

The 15-day grid's 28-day windows overlap by 13 days. Retain paired comparisons,
report calendar/event dependence and a prespecified embedded 30-day sensitivity
from the same fitted predictions. Choose an affordable primary assessment density
before opening assessment scores. For the full prepared calendar, the 30-day fallback has 12 origins and 540
constituents. After the proposed exclusions, the fixed January-18-anchored
30-day grid has **11 origins and 495 constituents**, compared with 20 and 900
on the remaining 15-day grid. Do not switch grid phase to obtain better scores.

### Recommended objective

Use the final synthesized predictive quantiles at
0.05, 0.20, 0.35, 0.50, 0.65, 0.80 and 0.95 on the discharge scale. With the
standard interval weights,

\[
 S(y,Q)=\frac{2}{7}\sum_{\tau}\rho_\tau\{y-Q(\tau)\}
\]

is the weighted interval score (WIS) for the median and central 90%, 60% and
30% intervals. It scores these finite quantiles; it is not an exact continuous
CRPS integral. Save the actual final predictive quantiles and transform order.
Keep clearly labelled finite-forecast CRPS and log-scale scores as companions.
This finite-quantile target also avoids treating a finite Monte Carlo score as
proof that a full inverse-transformed distribution has a finite CRPS.

For a shared full-horizon selection target, I propose equal weight to mean score
at days 1–8 and days 9–28. This gives each short-range day 2.5 times the weight
of an extended-range day; it is a scientific preference requiring agreement.
Report both groups separately. NWM-only and NWM-only postprocessing comparisons
stop at day eight. All methods share verification masks and denominators.

The primary comparison should assess reasonably calibrated methods under common
input and verification rules. An isolated component claim is a different
comparison: separately tuned winners do not identify an effect of transfer,
likelihood or direct regression alone. Report such matched-setting contrasts only
where existing selected candidates provide them, or budget them separately.

Before fitting, also fix numerical eligibility, finite retry limits, the
practical-gain threshold, tie preference, missing-group treatment and uncertainty
summary. A numerical failure cannot improve ranking by deleting difficult cases.
Paired temporal blocks and the 30-day sensitivity acknowledge dependence; with
few independent storms, uncertainty must remain appropriately qualified.

**Exit:** a dated protocol with origin roles, outcome-availability rule, primary
score, weights, masks, candidate eligibility and failure/tie rules. It remains
unagreed until the owner approves it.

## 4. Stage C — specify a small, interpretable candidate menu

### Physical structure and persistence

Start with two recipes: precipitation plus soil, and one physically motivated
extension with a prespecified antecedent summary and/or interaction. Fix lag
initialization, units, transforms, hierarchy of main effects and scaling. Do not
search an unrestricted set of lag/product combinations. Keep climate PC1 excluded
under the present proposed forecasting design.

A proposed persistence screen is lambda in {0.95, 0.97, 0.99}. These are transfer
persistence settings, not covariance discounts. Higher persistence also changes
the long-run effect of a coefficient; declare whether its prior describes the
immediate effect or the long-run response before comparing lambda values.
Do not select variables solely by Gaussian 95% coefficient intervals.

Use Gaussian M-T1 for inexpensive nomination at the six previously proposed
2021 origins spanning both seasons. Protect a simple physical candidate. Confirm
at most two serious nominees in actual AL and exAL M-T1 with all seven quantiles
on the same six origins. These fits count toward any identical later candidate.
Gaussian rankings cannot determine tail performance or quantile prior scales.
Six-origin nomination does not become a 21-origin structural comparison by
subsequently fitting only its winner; disclose that scope or compare both
nominees across all 21 when their difference is practically unresolved.

### Priors and discounts

Keep direct coefficients near static, but record attained rather than requested
discounts. Use one baseline state-discount profile and at most one justified
adaptive alternative. Near-one settings are hypotheses to evaluate, not a
performance guarantee; check the historical innovation anchor and regularization.
Avoid an independent grid for every coefficient/state block.

Use proper family/route-specific priors. The inverse-gamma and truncated-t
numbers in the decision packet are **examples to review, not preferred defaults
that have passed prior-predictive validation**. Do not freeze IG(3,2) for Gaussian
variance and AL/exAL scale merely because the numbers match. The direct-coefficient
variance example 0.7 also has different route conventions: Gaussian U conditions
its state prior on common observation variance, while other routes use analysis-
state covariance. Translate the physical prior implications, not just the digits.

Before expensive runs, propose one bounded prior review using permitted training
information and representative predictor paths: joint direct-plus-transfer
response; residual variability; skewness support at .05/.50/.95; active-state
covariance and expected precision; and sensitivity to near-static discounts.
Check the predictive implications over 28 days as well as the parameter priors.
Reuse existing density/factor references. These are proposed checks, not executed
by this planning review. If prior scales are constructed from training summaries,
record the fixed empirical construction rule and its information use explicitly.

Retain the current transfer parameterization unless a separate statistical change
is agreed. With immediate coefficient psi, a constant-input equilibrium has gain
psi/(1-lambda). Thus the same coefficient prior implies different long-run effects
across the lambda grid. Review that induced gain jointly with the direct effect.
An alternative prior on long-run gain would require an explicit lambda-dependent
prior transformation; it must not appear as an unnoticed numerical optimization.

For the quantile M conditional IW candidate, c=1, epsilon=365 remains a proposed
strong-anchor baseline and epsilon=30 a less strongly anchored challenger. With
kappa=epsilon+1, mean M and active dimension d, the state covariance coordinate
uses **Q=kappa*M/(d+1+kappa)**, not M. At an illustrative d=30, epsilon=365 gives
Q/M about 0.922, whereas epsilon=30 gives 0.500, although their mean-anchor weights
are both high (99.73% and 96.77%). Inspect both mean and precision implications,
including dimension changes when a product horizon ends. Epsilon does not count
observed independent days. Gaussian and univariate priors require their separate
conventions; identical numeric epsilon is not a common prior-information scale.

Prefer two coherent complete uncertainty profiles over a Cartesian product of
c, epsilon and every discount. Agree their numbers after the bounded prior review,
not by changing controls until a diagnostic objective or assessment score improves.
The seasonal comparison must use the same physical structure and agreed profile
interpretations. No uniform prior can guarantee good predictive calibration.

### Season dependence

The calibration calendar has **nine provisionally wet and twelve dry origins**
within an incomplete annual cycle. Six wet origins use NWM v2.0; the other three
wet and all twelve dry origins use v2.1. These are overlapping windows, not 21
independent hydrological experiments. Season and product version are partly
confounded; the data cannot cleanly identify a universal seasonal mechanism.

Recommend a pooled rule as the reference and **one restrained seasonal
uncertainty challenger**. For example, keep the chosen physical structure and
lambda common, and permit a predeclared stronger/weaker uncertainty profile by
calendar season. Define the provisional wet November–April and dry May–October
labels before scoring. Do not introduce twelve monthly settings, per-cutoff
optimization or labels derived from realized future rain.

If both profiles are fitted at the same origins, pooled and seasonal assignment
rules can be compared using the same saved forecasts without extra model fits.
Treat those assignments as a small declared rule menu; their selection still
belongs entirely to calibration. Prefer the pooled rule unless the seasonal
challenger clears the agreed practical-gain criterion and is stable under the
available temporal/block and version-conditioned summaries. Retain a declared
pooled fallback for poorly supported conditions. With this calendar, version-
conditioned summaries are descriptive; they cannot remove the confounding.
A restrained approach means allowing informative season dependence, not forcing
seasonal differences when support is weak.

**Exit:** complete candidate specifications and a finite rule register, including
season assignment, fallback, applicable priors, effective settings and selection
budget. This is the point to agree lambda, variables, discounts, c and epsilon.

## 5. Stage D — qualify actual production use, once, within the approved batch

This step is essential because current real diagnostics are restricted to a
2010-start scope and the chosen IW route has explicit diagnostic guards. Do not
remove guards simply to make a full-data command run.

After input/protocol agreement, make an explicit production handoff binding the
accepted source release, candidate, history length, model variant, quantile,
calendar, numerical policy and output policy. Adapt only the necessary fitting
entry points. Reuse existing component/native/direct-regression checks; add
focused tests for the new handoff and longer-history consumer. No new general
framework or fresh all-quantile synthetic campaign is needed.

The order should follow the unresolved decision:

* If structure nomination is still open, start with an **actual Gaussian M-T1
  screening job** on the full 1993 history. It tests the shared production path
  cheaply and counts toward the declared Gaussian screen.
* After a structure/profile is agreed for quantile evaluation, use **exAL M-T1
  q0.95 at 2021-01-23** as the first demanding quantile production job. It has
  10,250 historical state dates and counts toward that same candidate's screening
  or calibration record. This refines the earlier unconditional exAL-first plan.
* Introduce remaining families, structures and probabilities at their first
  actual candidate jobs. Complete the first-origin 45-constituent comparison
  when the relevant full-comparison stage is reached. Do not require all 45
  before a cheaper structure nomination can begin. The new order avoids fits
  under a structure that might immediately be discarded.

Every first use still needs the declared numerical, output and common-mask checks.
Successful jobs are reused under identical input/code/configuration identities.
Only a changed scientific/numerical dependency justifies repeating a fit. An
unresolved failure holds the affected comparison under its predeclared rule.

Use this measurement to set safe local concurrency and finite resource limits.
Use Hummingbird only if its measured capacity/access materially improves the
independent-fit queue. A second execution route is not a prerequisite, and more
cores do not accelerate a serial variational iteration automatically.

Freeze the predictive representation, synthesis/tail and nonnegative-support
policy, quantile convention and transformation order before scoring. Clipping and
truncation define different predictive laws and cannot be interchanged as a
numerical repair. Use quantiles of the final issued predictive distribution;
VB parameter intervals or fitted quantile-curve intervals are different objects.

For forecast draws, propose a fixed production count such as the existing
2,000-draw convention, rather than inheriting the 256-draw diagnostic fixture.
Agree the actual count before execution. Assess conditional Monte Carlo score
sensitivity on saved calibration forecasts without refitting or opening assessment
outcomes; this does not measure temporal uncertainty or posterior accuracy.
Unsupported exact restart or resynthesis must not be promised to avoid a rerun.

**Exit:** accepted actual-size fits, valid seven-quantile synthesis and scores,
compact replay, effective-control receipts and a measured total resource budget.
Full-history fitting requires explicit approval; this plan is not that approval.

## 6. Stage E — execute calibration, freeze, assess and replace references

Compare surviving finalists on identical calibration origins. Carry scientifically
unresolved alternatives to the same full calendar or disclose a smaller
nomination design. Select the pooled/seasonal rule using calibration only. Freeze
its settings, source release, code, synthesis, support treatment and scoring before
assessment. Fit all Gaussian, AL and exAL variants with the approved common inputs.
Update latent states using permitted new observations; retain the selection rule.

Include raw products, persistence and the applicable GloFAS-only, NWM-only and
multimodel EMOS comparisons using comparable training information and lead
windows. Register their fitting/support rules before assessment. Baselines have
their own compute costs and require the same source-version discipline.

Retain lossless forecast-focused records: final draws/quantiles needed for the
agreed estimators, per-target scores, endpoint summaries, effective configuration,
source/code/seed identities, numerical status and runtime/memory. Store shared
inputs once. Omit routine history-by-draw cubes; keep detailed traces for the
first representative cases and failures. Treat roughly 5 MiB per variant-origin
as a target to measure, not a reason to discard necessary fields.

| Computation | Upper count under the illustrated menu |
|---|---:|
| Gaussian M-T1 structure nomination: 2 recipes × 3 lambda × 6 origins | 36 |
| AL/exAL M-T1 confirmation: 2 nominees × 2 families × 7 quantiles × 6 origins | 168 |
| Two complete finalist specifications × 21 calibration origins × 45 constituents | 1,890 |
| One frozen selection rule × proposed 20 assessment origins × 45 constituents | 900 |

These are scenarios, not launch permissions or additive mandatory quotas. Reuse
identical fits across stages. Two finalists may be structural alternatives or
uncertainty profiles; using both pairs would increase the budget and needs an
explicit decision. Baselines, retries, prior-predictive work and illustrations
are additional and must be counted. There is no justified wall-clock ETA until
the intended-history fit is measured. Do not extrapolate diagnostic timing into
a confident production estimate.

Finish with paired overall and season/lead summaries, reliability, coverage and
width, numerical exclusions and source assumptions. Assess approximation accuracy
separately using retained independent references and a bounded study matched to
the eventual claims. Finite simulation does not guarantee river predictive-
interval equivalence. Scientific reference replacement and manuscript updates
follow explicit approval of the completed comparison; preserve the old release.

## 7. Exact next sequence and decisions

| Sequence | Work after agreement | Decision/exit | Extra fits required now |
|---|---|---|---:|
| 1 | Agree four GloFAS exclusions and the three remaining source assumptions | Final eligible calendar and documented input claims | 0 |
| 2 | Freeze scoring, support/quantile conventions, candidate allocation and seasonal fallback | One complete finite protocol; relative-gain and tie implementation specified | 0 |
| 3 | Review proper prior implications; prepare three carry-in days only if P1 is retained | Agreed family-specific prior profiles and evidenced feature dependencies | 0 at this planning stage |
| 4 | Implement/qualify the approved production handoff and first actual-size jobs | Measure feasibility; each successful job enters its real candidate record | After explicit scope approval |
| 5 | Finish bounded nomination and paired calibration; freeze selection | A stable, affordable selected rule per variant | According to frozen budget |
| 6 | Run chronological assessment and agreed baselines, then review reference replacement | Final comparison and approval of article/reference integration | After selection freeze and fitting approval |

The latest recommendations do not constitute agreement. In particular, the
proposed 2% relative-gain threshold and numerical tie tolerance need an explicit
reference scale, interpretation and supported implementation. The original ranker retains its absolute-tolerance default. Its new explicit
`relative_reference` mode uses improvement divided by the declared reference
mean objective; 0.02 then means 2%, not 0.02 score units. Numerical tolerance
remains absolute. A non-improvable zero reference is retained, and an ineligible
reference produces no relative winner. The cached seasonal interface first
selects the pooled fallback and requires seasonal improvement against that
fallback, using all declared origins and common masks. Only retained uncertainty
profiles may vary: physical structure, effective controls outside that profile,
input identities, code revision and forecast representation must match. It reads
no assessment records and fits no model. Numerical and temporal stability
summaries still require the eventual real calibration forecasts; fixture tests
do not demonstrate seasonal predictive benefit.

**Budget allocation:** the 36 Gaussian and 168 quantile nomination counts are
upper envelopes, not targets to exhaust. At most two complete finalists per
variant gives 1,890 calibration constituents; the proposed 20-origin assessment
gives 900. Reuse all identical earlier jobs, and budget baseline fits, permitted
retries, conditional prior checks and illustrations separately. If both structural
and uncertainty alternatives need confirmation, agree their total allocation
before enlarging the menu. Prefer reducing an unnecessary candidate to dropping
an essential baseline or evaluating models on different dates.

## 8. Background execution — prepared policy, no fitting launch

After the approved handoff exists, use one finite supervised queue and the
existing worker infrastructure. Avoid another parallel controller architecture.

* Freeze source/input/configuration identities, candidate and origin register,
  seeds, quantile/support policy and numerical eligibility before dispatch.
* Start with one or at most two intended-size jobs. Increase independent-fit
  concurrency from measured peak RAM, allocated CPU, disk and I/O headroom,
  allowing a safety margin. Keep numerical-library threads controlled. The old
  8 GiB worker limit is a planning starting point, not demonstrated sufficiency
  for every longer-history candidate.
* Set finite per-job/campaign time limits and a storage budget before launch;
  retain a free-space reserve and prevent duplicate jobs. No automatic wider
  grid, prior change, tolerance relaxation or silent cold retry is allowed.
* Record completed/failed/active jobs, a lightweight heartbeat, last iteration
  where available, resource use and conditional completion estimates. Use Boston
  time for user-facing status. Lack of a new completed job is not proof of a stall.
* On a numerical failure, preserve evidence and hold dependent comparisons;
  independent approved work may continue only where it cannot invalidate paired
  selection. On a disk/resource limit, stop dispatch before existing data are at
  risk. Atomic receipts distinguish a returned fit from an interrupted attempt.
* Store shared inputs once and compact forecast-focused outputs. Full historical
  draw cubes are excluded by default. Reuse matching native build caches and
  qualified forecasts; never claim exact restart unless demonstrated.
* Use Hummingbird only after access, scheduled resources and data-transfer costs
  are checked for that campaign. Its availability is not assumed by this plan.
* Finish with a bound numerical/scoring review and stop at the next approval
  boundary. Background execution does not itself authorize reference replacement.

The preparation changes have been executed and checked; there is **no outstanding
river-analysis numerical campaign**. Existing unrelated server jobs are outside
this study. Waiting will not resolve the remaining protocol choices. The next
useful action is agreement on input scope and the bounded prior/protocol review,
followed by explicit approval of the first actual-size fitting job. A new idle
monitor, duplicate diagnostic queue or download would not advance that decision.
No completed diagnostic or source collection is reopened by this document.

Implementation details, test evidence and exact reproduction commands are in
[pre-calibration preparation closeout](calibration_preparation_closeout_20261217.md).

## Statistical basis

The proposed study-specific counts, menus, weights and seasonal restrictions
are recommendations, not prescriptions from the references or assurances of
editorial acceptance. They apply these general principles:

* Chronological evaluation and dependence-aware blocking should match the
  intended prediction task: [Roberts et al. (2017)](https://www.biom.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf/at_download/file).
* Prior predictive implications, model checking and computational validation
  are distinct parts of statistical workflow: [Gelman et al., Bayesian Workflow](https://arxiv.org/abs/2011.01808).
* A finite calibration sample can itself be overfit by an extensive selection
  search: [Cawley and Talbot (2010)](https://jmlr.org/papers/v11/cawley10a.html).
* Proper scores for reported quantiles and intervals support transparent
  probabilistic evaluation: [Bracher et al. (2021)](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008618).

Supporting project records: [calendar/season counts](seasonal_calendar_support_20261215.json),
[earlier detailed recommendation](calibration_recommendation_20261215.md),
[structured-factor references](quantile_structured_findings.md), and
[conditional IW derivation](conditional_forecast_covariance_20261217.md).
