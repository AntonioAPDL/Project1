# Include covariate structure before completing calibration

**Current planning update, December 18:** the approved 72-case comparison is in
progress under the [reviewed recovery](covariate_reviewed_recovery_execution_20261218.md).
The preparation-only and not-yet-fitted statements below describe the earlier
planning stage. The [bounded extension plan](#bounded-extension-after-the-current-comparison)
records the owner's subsequent ideas about higher persistence and additional
covariate functions. It is a conditional proposal, not an expansion of the
running batch or approval for more fits. Live progress belongs to the
[execution pointer](../../config/current_covariate_screen_execution.json).

December 18, 2026. Preparation is now complete; see the
[implemented handoff and exact decision](covariate_screen_implementation_20261218.md)
for current status and evidence. This planning revision does not approve new fits. The completed [P0 Gaussian comparison](gaussian_screen_scoring_20261218.md)
remains valid and preserved. Defer the proposed 30 additional P0 fits while the
small covariate competition is prepared. Do not repeat the numerical audit or
reinterpret P0's preferred lambda as the preferred lambda for another structure.

## Established findings

All 18 Gaussian M-T1 fits passed their scoped numerical checks and were scored
on six calibration origins with 167 common eligible targets. P0 includes only
precipitation and soil moisture, through direct regression and transfer.

| Lambda | Mean discharge WIS | Improvement against .97 |
|---|---:|---:|
| .95 | 1.18055 | -3.92% |
| .97 | 1.13605 | Reference |
| .99 | 1.07466 | +5.40% |

January supplies about 94.6% of .99's net gain. Without January, the improvement
is 0.512%, below the declared 2% nomination threshold. Wet-period nominal 90%
interval coverage is 68.57% at .97 and 74.41% at .99, with 100% dry-period coverage
for both under the declared origin/horizon weighting. Dry-period predictive
draws also have substantial clipped zero mass. These are sparse, descriptive
calibration findings, not evidence that the broader method or its uncertainty
is fully validated. No antecedent or interaction candidate has been fitted here.

## Recommended finite structure menu

Write R_t=log(1+P_t), S_t=physical soil moisture,
A_t=log(1+(P_(t-1)+P_(t-2)+P_(t-3))/3), and I_t=R_t*S_t.

| Structure | Predictors before history-only standardization | Current preparation status |
|---|---|---|
| Base | R_t, S_t | P0; all 18 existing cases reusable at matching scope |
| Antecedent only | R_t, S_t, A_t | Carry-in and all nine mappings checked; fitting approval pending |
| Interaction only | R_t, S_t, I_t | Explicit recipe/envelope implemented; all nine mappings checked |
| Both | R_t, S_t, A_t, I_t | Carry-in and all nine mappings checked; fitting approval pending |

This refines the previous three nested recipes: an interaction-only row avoids
forcing antecedent rainfall into every candidate with an interaction. The four
rows form a small two-by-two comparison of antecedent and interaction inclusion.
Keep both main effects. Do not add separate soil/precipitation lag columns, a
window-length search, lagged interactions or a new climate PC1 competition.
The transfer already supplies memory; antecedent rainfall is an additional
hypothesis whose benefit must be measured, not assumed.

The three-day physical precipitation mean excludes today and is transformed
after averaging. Build the interaction from transformed precipitation and
physical soil before fitting each feature's centering/scaling on historical
inputs. Both direct and transfer mechanisms receive the declared feature set.
Keep the existing transfer timing and near-static coefficient policy, with
proper priors and explicit feature/state ordering. Do not infer variable inclusion
solely from Gaussian coefficient intervals.

## Sequence, checks and finite budget

1. **Prepare the missing features without fitting.** Qualify precipitation for
   December 29–31, 1992 from the adopted historical source route, preserving the
   common January 1, 1993 start. Do not initialize missing rainfall to zero or
   shorten the history for the antecedent candidates. Extend the interaction-only
   recipe explicitly. Reuse existing input and numerical qualification evidence.
2. **Check the new feature handoff only.** Check formulas, preceding-day timing,
   scaling from history, shared inputs/masks, and every model's feature/state names,
   observation loadings, evolution/discount blocks and priors. During forecasting,
   use permitted history and earlier days of the same issued weather forecast;
   do not update a forecast path with later observed weather. An interaction of
   the physical mean forecasts is not the ensemble mean of memberwise products.
   Preserve the former definition, since the adopted archive does not supply
   memberwise weather trajectories.
3. **Freeze the proposed comparison before fitting.** Screen all four structures
   with lambda {.95,.97,.99} on the same six existing calibration origins using
   Gaussian M-T1. Reconsider .95 for new structures even though it did not win
   P0. Keep the existing numerical policy, priors for corresponding blocks,
   scoring/support rule, common masks and .97 P0 reference. Compare induced
   long-run transfer gains as well as immediate-coefficient prior conventions.
4. **Approve and execute one bounded screen.** Four structures times three
   lambdas times six origins gives **72 cases: 18 reusable and 54 new fits**.
   This is a proposed ceiling, not an authorized queue. Use the existing finite
   worker system, at most four single-thread local workers, no automatic retries,
   compact outputs and a declared retention budget. Baseline per-fit cost implies
   roughly 8.2–8.6 hours for fourteen waves, but extra state dimensions may make
   this longer; this calculation is not a measured ETA. Update cost from the
   first successful actual candidate jobs, which count toward calibration.
5. **Retain at most two complete finalists.** Apply the frozen pooled rule and
   report origin/horizon/season behavior and sensitivity. Do not create a
   different covariate or lambda rule for every cutoff. Carry both finalists
   across the remaining 15 calibration origins as appropriate; do not automatically
   spend the old 30-fit P0-only proposal. A cheap Gaussian nomination still needs
   AL/exAL confirmation at all seven quantiles before its structure is adopted
   across families.
6. **Finish the broader study after the necessary decisions.** Agree residual-
   width/skewness priors and at most one restrained seasonal uncertainty challenger
   with a pooled fallback. Complete the agreed comparisons for every model
   variant, freeze selection and then assess the separate eligible assessment
   origins. Preserve the article/reference release until the resulting comparison
   is reviewed and replacement approved.

This menu is a calibration-stage refinement recorded after the P0 screen. Do
not describe it as a covariate competition registered before any calibration
results were examined. Do not change the primary scoring objective or use
assessment outcomes to choose its settings. No extra generic diagnostic campaign
or broad historical recollection is required.

The [planning pointer](../../config/current_calibration_decision_packet.json)
records this as the next proposed stage; the original completed scoring protocol
and results remain bound and unchanged. Source scope remains 47 eligible origins
from the 51-origin catalogue. No model, input value, score or article was changed
by this planning revision, and no job was launched.

## Bounded extension after the current comparison

### Purpose and limits of the evidence

The present four-structure, three-lambda comparison is a finite first screen,
not a demonstration that its menu contains the best possible specification.
The owner proposes a possible next persistence menu of **{.99, .995, .999,
.9995}**, replacing the earlier suggestion of .9999. Additional lag summaries or
interactions remain possible, but should answer a specific unresolved question.
Neither extension is mandatory. The preferred next action depends on the
completed comparison, not the appearance of one January figure.

The January plots now include observed outcomes and the exact issued NWM and
GloFAS ensembles used by the saved fits. Record this visual inspection as
exploratory calibration analysis. These origins are not a fresh independent
evaluation of ideas suggested by those plots. Final assessment remains separate;
do not use its outcomes to revise the candidate menu. Repeatedly expanding a
menu on the same small calibration sample can overfit the selection criterion
even when individual fits are sound. A finite budget and a chronological
assessment address different parts of that problem; neither guarantees a
population optimum or acceptance by a reviewer.

### Step 1: complete the existing comparison without changing it

Reuse all 18 P0 fits, all 12 preserved augmented fits and the 42 approved recovery
cases. Complete the original common-input/readback checks and the registered
72-case scoring once. Preserve the .97 P0 reference, discharge-scale seven-quantile
WIS, equal origin weights, equal weights for days 1–8 and 9–28, common observation
masks, support policy, numerical failure rule, 2% nomination criterion and
original tie order. No partial-grid winner or new favorable subset is selected.

The analysis should report:

* Paired overall gains, per-origin gains and both horizon groups, with the
  original denominators and numerical eligibility.
* Quantile reliability, interval coverage/width and clipped zero mass alongside
  WIS; a better score alone does not establish adequate calibration.
* The same leave-one-origin-out and saved-draw-partition sensitivities already
  specified. They are descriptive sensitivity checks, not confidence intervals
  or six independent replications of an annual climate cycle.
* Matched-lambda contrasts for antecedent rainfall and PPT × soil, including the
  fourth row containing both. These contrasts can reveal whether either addition
  helps consistently or only together. Do not infer a physical mechanism or
  coefficient significance from forecast ranking alone.
* Wet/dry and source-version summaries at their existing scope. Sparse and
  confounded subsets cannot justify separate seasonal lambda or feature searches.

Deliver one scored table and a short decision record. Save the full candidate
ledger, including unsuccessful alternatives. The preceding P0 result (.99 improves
WIS by 5.40%, with about 94.6% of the net gain coming from January) remains the
reason to examine origin sensitivity, not a promise about the augmented fits.

### Step 2: choose the next question before approving another batch

| Finding from the complete comparison | Recommended next action |
|---|---|
| The main ordering is January-sensitive, changes with origin omission, or leaves two credible alternatives | Prioritize those two complete specifications across the remaining 15 calibration origins. Reuse the six existing origins. Broader episode coverage is more informative than another immediate enlargement of the menu. |
| Higher persistence remains promising across origins/horizons, or an unresolved boundary optimum is scientifically worth examining | Propose the finite higher-lambda comparison below on one retained structure; a second structure requires a specific unresolved comparison and an explicit larger budget. |
| A particular antecedent or interaction addition gives a reproducible gain and suggests a specific missing response timescale | Consider at most two additional feature recipes, with exact formulas fixed before their scores are opened. |
| No consistent gain, small differences, or extra complexity does not earn a practical improvement | Keep the simpler/reference specification and move to broader calibration or family confirmation. Do not search until something wins. |
| Incomplete forecasts, numerical holds or inconsistent input masks | Resolve the concrete failure under the existing rule. Do not compensate by selecting a favorable subset or creating new candidates. |

Origin sensitivity does not automatically disqualify a method: absolute
discharge-scale loss gives large events substantial influence by design. Report
that dependence honestly and resolve it through the broader calibration calendar
when warranted. Do not replace the objective after seeing which origin dominates.

The existing reference and at most one challenger are the eventual two finalist
slots. Temporary comparison rows do not create extra full-family finalist slots.
Unresolved structure and uncertainty-profile comparisons share that limited
budget; any larger cross-product must be separately justified.

### Step 3: possible higher-persistence comparison

The implemented transfer recursion has the form
`zeta_t = lambda*zeta_(t-1) + x_t'psi_(t-1) + innovation`, with separate direct
regression. Lambda is distinct from the state-evolution discount factors.
Holding coefficients fixed and ignoring additional forcing/innovations gives:

| Lambda | Isolated-contribution half-life, days | Contribution retained after 28 days | Constant-input equilibrium multiplier 1/(1-lambda) |
|---|---:|---:|---:|
| .99 | 69.0 | 75.5% | 100 |
| .995 | 138.3 | 86.9% | 200 |
| .999 | 692.8 | 97.2% | 1,000 |
| .9995 | 1,385.9 | 98.6% | 2,000 |

These are algebraic illustrations, not posterior estimates or the model's total
memory. The half-life is `log(.5)/log(lambda)`. The finite 28-day constant-input
multiplier `(1-lambda^28)/(1-lambda)` is only about 24.53, 26.19, 27.63 and 27.81
respectively. Thus .999 and .9995 have similar short-window decay but potentially
different accumulated historical responses. Near-static coefficients do not
make the transfer state or the resulting prediction static.

Before any fit, use the existing prior review and simple response calculations to
document how the unchanged immediate-effect coefficient prior translates into
finite-horizon and long-run response. The long-run multiplier changes twentyfold
from .99 to .9995. Inspect possible competition with trend and direct effects,
the actual historical initialization, centering, and the declared coefficient
prior. Standardization does not itself remove this dependence.

The efficient default is to retain the present parameterization and coefficient
priors, stating that this compares complete specifications under those priors.
It does not isolate lambda independently of its induced prior response. If those
implications are unacceptable, propose a separate long-run-gain prior translation
before launch. Such a change would invalidate automatic reuse of .99 under the
old prior and needs a revised budget; do not make it silently inside this screen.
No new generic simulation campaign is required to repeat unchanged prior checks.

Use the same six origins, 1993 histories, physical inputs and verified features;
hold discounts, residual prior, c, epsilon, numerical eligibility, forecasts and
scoring unchanged. Existing matching .99 fits are reusable. Preserve the P0/.97
reference in every report. Register an extension-specific tie order before
launch; a reasonable proposal is .99, .995, .999, .9995 for arithmetic ties,
favoring the already examined persistence. The 2% rule remains a nomination
criterion, not a significance test or a definition of equivalence. Report both
gain against the fixed reference and incremental gain over the retained current
candidate; merely beating .97 does not establish that an extension was useful.

This is one finite extension, not an automatic sequence approaching one. If the
largest value wins, state that the optimum is unresolved within this menu; do not
add further values or lambda=1 automatically. Gaussian findings must still be
confirmed in AL/exAL rather than copied as family-independent conclusions.

### Step 4: optional, physically motivated feature refinement

Do not add a large collection of individual daily lags. The transfer already
provides geometric memory, and direct and transfer predictors can compete.
The current interaction is highly correlated with precipitation; more polynomial
terms would add confounding without necessarily adding useful information.

Possible recipes to choose from, not a commitment to fit all of them:

* Replace the three-day antecedent mean with a seven-day preceding rainfall mean:
  `A7_t = log1p(sum(P_(t-j), j=1..7)/7)`. Replacement tests a different timescale
  without automatically adding another correlated column.
* Add `A3_t*S_(t-1)` to a recipe containing A3 and lag-one soil. This asks whether
  antecedent rainfall response depends on prior soil moisture. Retain all its
  main effects; adding lag-one soil increases dimension and must be counted.
* If a delayed soil response is the actual unresolved question, use lag-one soil
  as an explicit alternative to current soil before also introducing a new
  interaction. A soil-lag and an interaction experiment are separate hypotheses.

Prefer one timescale alternative first. At most two new recipes enter the
optional feature budget; choose their exact composition and no more than two
lambda values from the earlier comparison before scoring the new recipes.
Include existing reference and parent forecasts without refitting them. A small
sequential search is economical but can miss a joint feature/lambda optimum;
describe that limitation rather than calling it exhaustive optimization.

For any newly implemented recipe, check only changed dependencies: exact formula,
units, transform order, historical centering/scaling, finite nonconstant columns,
preceding-day alignment and main-effect hierarchy. Seven-day rainfall requires
December 25–31, 1992 carry-in; the existing three-day carry-in alone is insufficient.
No zero padding or changed training start. Lagged soil needs its own corresponding
initialization. Forecast lags use permitted history and preceding values from the
same issued weather path; no future observed covariate is substituted. Apply the
same declared features to direct and transfer channels, and verify changed state
names, loadings, evolution blocks and proper priors across affected model routes.
Do not repeat unchanged numerical/theory audits or fit extra general pilots.

### Resource budget, reuse and stopping

| Optional work | New Gaussian fits | Conditions |
|---|---:|---|
| Higher lambda on one existing structure | 18 | Three new lambda values × six origins; reuse six .99 fits |
| Higher lambda on a second existing structure | 18 additional | Only if a specific structure comparison remains unresolved |
| Up to two new feature recipes at up to two fixed lambda values | Up to 24 | Six origins; exact feature and lambda table agreed first |
| Both existing finalists on the other 15 calibration origins | 30 | Two exact specifications already complete on six origins; 42 total with 12 reused |

The recommended initial extension is **18 new fits**, or zero if the evidence
instead supports proceeding directly to broader calendar coverage. The maximum
optional search scenario is 60 new fits (36 persistence plus 24 feature), not an
authorized or mandatory quota. The 30-fit broader-calendar comparison is separate;
do not add every scenario to the queue by default. Under the measured 36–40
minutes per fit and four workers, 18 new cases suggest roughly 3–4 hours and 60
cases roughly 9–11 hours including a modest allowance. These are provisional cost
scenarios, not launch-time ETAs or evidence that near-one lambda converges equally
quickly. Preserve the approved numerical limits and require a new bounded approval.

Use the existing finite controller and compact forecasts; bind every reusable
case by source/code/settings identity. Do not alter a running checkout or loosen
convergence thresholds to accelerate an extension. Use additional resources only
when access, parity, available memory and provider/controller limits justify them;
a second cluster route is not needed for an 18-case batch. Stop at the declared
menu and explicit numerical holds; no automatic retries or replacement candidates.

Preserve the complete scored comparison before any pruning. Keep full replay
outputs for the reference and selected challenger, and verified quantiles,
per-target scores, eligibility, configuration/source/code identities and decision
records for unsuccessful candidates. Loss of draws limits later Monte Carlo
analyses and must be documented before pruning. No deletions are authorized here.

### Historical mean evolution without large outputs

The current fitter computes historical smoothed states internally, but the
compact exporter retains only the terminal historical state. Current forecast
replay files cannot recover the full historical trajectory exactly. Do not rerun
completed fits merely for an exploratory figure or present reconstructed curves
as saved historical posterior summaries.

For a later approved batch, propose an opt-in daily summary export before the fit
object is released: date, observed/masked gauge value, fitted latent log1p mean,
its marginal standard deviation, and mean contributions from trend, seasonality,
transfer and direct regression. Use the actual observation loading and complete
state covariance for total uncertainty, retaining cross-covariances in the
calculation rather than summing component variances. Verify that component means
sum to the total and that the final historical state matches the endpoint.
These checks concern the exporter, not another fitting-validation campaign.

Retain a full-history and recent-period plot for a representative reference and
finalist, with approximate VB latent intervals clearly distinguished from
predictive intervals. Smoothed estimates use the available fitting sequence and
are not one-step predictive evidence; where the smoother also conditions on
issued product forecasts, state that conditioning. Exponentiating a fitted
log1p mean does not give expected raw discharge. Save daily scalar summaries
only, normally well below a few MiB per case; no historical state covariance
cube or history-by-draw array. An exporter is proposed here, not implemented or
added to any current case.

### Return to the main study and required decision record

After the bounded comparison, use the broader calibration calendar when the
ordering is unresolved or the selected extension has only six-origin support.
Do not claim that fitting only its winner on all 21 origins establishes a
21-origin comparison. Carry at most two complete finalists forward with the
fixed reference retained, and confirm serious candidates in AL/exAL at all seven
quantiles under agreed family-specific priors. Budget any seasonal uncertainty
challenger separately; do not simultaneously search seasonal features, lambda,
discounts and priors. Freeze the eventual specification/rule before assessment
and article/reference replacement.

The next approval packet must identify the scored evidence and question, exact
candidate formulas/settings and prior interpretation, origin/case table, reusable
case references, score and tie/failure rules, output/export scope, resource limits,
and a finite stopping condition. Record the adaptive chronology: these extensions
were proposed after inspecting calibration findings. This plan authorizes
documentation only. No fit, scoring run, feature implementation, historical export,
assessment inspection or manuscript change is launched by it.

### Statistical references and local implementation evidence

Chronological, multi-horizon evaluation follows the reasoning in
[Hyndman and Athanasopoulos, Forecasting: Principles and Practice, time-series
cross-validation](https://otexts.com/fpp3/toolbox.html#time-series-cross-validation).
The need to limit and disclose adaptive specification search is supported by
[Cawley and Talbot (2010), On Over-fitting in Model Selection and Subsequent
Selection Bias in Performance Evaluation](https://www.jmlr.org/papers/v11/cawley10a.html).
These sources support evaluation principles, not this particular candidate grid
or a claim of statistical optimality. The existing
[WIS protocol and completed P0 findings](gaussian_screen_scoring_20261218.md)
remain authoritative at their recorded scope.

Local code inspected for this update:
[transfer recursion](../../R/unified/families/ndlm_main/03_vb_updates.R),
[state construction](../../R/unified/families/ndlm_main/07_state_registry.R),
[historical summaries](../../R/unified/families/ndlm_main/08_vb_cavi_exact.R),
[current compact export](../../R/calibration/first_gaussian_job.R), and
[forecast-only replay contract](../../R/calibration/gaussian_forecast_replay.R).
