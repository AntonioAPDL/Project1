# Current plan: from completed diagnostics to a defensible forecasting study

Updated December 17, 2026. **Proposal for discussion only.** This document
supersedes earlier next-step queues. It authorizes no source adoption, parameter
selection, calibration job, full-history reference fit or manuscript change.
The detailed [calibration reference](calibration_validation_plan.md) supplies
retention and scoring definitions; its older method-status statements and larger
candidate menus do not override this plan or the subsequent covariance closeout.

## Implemented decision packet

The [December 17 decision packet](calibration_decision_packet_20261217.md) now
provides the concrete source dispositions, parameter examples, scoring choices,
resource scenarios and first-job proposal. Its [pointer](../../config/current_calibration_decision_packet.json)
binds a validated, non-executable proposal. Four proposed GloFAS exclusions would
leave 20 assessment origins; this calendar change is unagreed. The consumed weather
histories have no concurrent overlap, so no source correction was inferred.
Antecedent features would need pre-1993 precipitation carry-in. The common-mask
selection interface was implemented and fixture tested; no real selection or fit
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
| NLDAS-to-GEFS historical transition | Treat precipitation and soil as separate questions. Reuse existing overlap/physical evidence. If a remaining magnitude or discontinuity question can change adoption, perform one bounded comparison using calibration-era permitted overlap. Units alone do not establish interchangeable processes. Any mapping must be estimated without assessment outcomes and reused for future inputs. |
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

Retain the existing proposed split if Stage A leaves its dates eligible:

| Role | Origins | Dates/use |
|---|---:|---|
| Calibration | 21 | 2021-01-23 through 2021-11-19; nominate and compare specifications |
| Separation | 3 | 2021-12-04, 2021-12-19, 2022-01-03; no routine fits |
| Assessment | 23 | 2022-01-18 through 2022-12-14; evaluate the frozen selection rule |
| Illustrations | 4 | Additional original examples; outside equally weighted regular-grid scores |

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
before opening assessment scores. The 30-day fallback uses 12 assessment origins
and 540 constituents, compared with 23 and 1,035 on the 15-day grid.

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

Use proper family/route-specific priors. For the quantile M conditional IW
candidate, epsilon controls the strength of the historical innovation anchor,
with posterior mean `(epsilon*c*W_T + scatter)/(epsilon+1)`. Thus c=1 and
epsilon=365 is a proposed strong-anchoring baseline (365/366), not 365 observed
independent days. State expected precision and covariance implications explicitly.
Gaussian and univariate controls need their own interpretation; copying equal
numeric epsilon across routes does not create equivalent prior information.

Prefer two coherent joint uncertainty profiles over a Cartesian product of c,
epsilon and every discount. Settle a short menu through prior interpretation and
small prior-predictive calculations before expensive fits. If c=1, epsilon=365
and a weaker-anchor challenger are chosen, their actual numerical values and
applicability still require agreement. Shared physical inputs need not imply
identical prior numbers for every family or structure.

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

The first approved 1993-start fit should be a real calibration job, preferably
a demanding exAL M-T1 constituent. Measure time, peak memory, factor diagnostics,
forecast support and saved size. Then complete the first origin's 45 constituents
under that actual candidate, covering every Gaussian/AL/exAL structure and all
seven quantiles. Successful identical jobs are reused, not fitted again under a
separate qualification label. An unresolved failure stops expansion of the
affected comparison under the agreed rule.

Use this measurement to set safe local concurrency and finite resource limits.
Use Hummingbird only if its measured capacity/access materially improves the
independent-fit queue. A second execution route is not a prerequisite, and more
cores do not accelerate a serial variational iteration automatically.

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
| One frozen selection rule × 23 assessment origins × 45 constituents | 1,035 |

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

## 7. Immediate decision packet and stopping rule

The next practical deliverable is **one protocol packet** containing:

1. The remaining source dispositions and final eligible origin register.
2. The candidate table: features, lambda, route-specific priors/discounts, and
   pooled versus seasonal assignment/fallback.
3. The score/lead weights, comparison methods, tie/failure rules and fixed
   calibration-to-assessment boundary.
4. The first actual-size calibration job and the total compute/storage budget.

These four decisions can be prepared using existing evidence. No source download,
model rerun or further generic audit is required merely to prepare them.
Stop before calibration/full-history launch until agreement is explicit. Change
this plan only when a new finding changes an input, method, scientific claim or
permission to proceed. Routine health requests read existing status; they do not
rerun completed checks or create a new campaign.

## Statistical basis

The proposed study-specific counts, menus, weights and seasonal restrictions
are recommendations, not prescriptions from the references or assurances of
editorial acceptance. They apply these general principles:

* Chronological evaluation and dependence-aware blocking should match the
  intended prediction task: [Roberts et al. (2017)](https://www.biom.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf/at_download/file).
* A finite calibration sample can itself be overfit by an extensive selection
  search: [Cawley and Talbot (2010)](https://jmlr.org/papers/v11/cawley10a.html).
* Proper scores for reported quantiles and intervals support transparent
  probabilistic evaluation: [Bracher et al. (2021)](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008618).

Supporting project records: [calendar/season counts](seasonal_calendar_support_20261215.json),
[earlier detailed recommendation](calibration_recommendation_20261215.md),
[structured-factor references](quantile_structured_findings.md), and
[conditional IW derivation](conditional_forecast_covariance_20261217.md).
