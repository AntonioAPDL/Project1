# Seasonal calibration and real-data qualification: current discussion plan

> Subsequent implementation: the owner approved a bounded current-archive numerical diagnostic and the structured/exact candidate. See the [diagnostic execution and monitoring record](real_data_diagnostic_execution_20261215.md). The planning choices below remain unadopted; statements about zero real-data diagnostic fits describe the earlier preparation snapshot.

Date: December 15, 2026. **Planning only.** No statistical specification,
season boundary, regime rule, parameter grid, calibration objective or fitting
budget is adopted by this document. No model is fitted or article changed.

This updates the recommendation of one fixed configuration per variant in the
[previous discussion](calibration_recommendation_20261215.md): the object to
freeze may instead be one simple, prespecified rule mapping information at
issuance to a configuration. It retains the chronological separation, common
inputs, compact outputs and finite search in the
[detailed plan](calibration_validation_plan.md). Current evidence and holds
remain in the [preparation review](precalibration_decision_review_20261215.md).

## 1 What should depend on season or conditions?

Distinguish four questions:

1. **Seasonal behavior of the hydrological model.** Existing seasonal state
   components, changing states, direct precipitation/soil effects and transfer
   effects already allow changing forecasts under fixed hyperparameters.
2. **Conditional predictive reliability.** Check quantile exceedances,
   interval coverage, width and proper scores by season, forecast horizon and
   conditions known at issuance. This is required in the proposed study even
   if the final parameter rule remains shared.
3. **Conditional selection of hyperparameters.** Permit a small rule choosing
   a configuration according to season or forecast conditions, but establish
   that it improves on the shared-setting alternative. Learning a separate
   unrestricted optimum at each cutoff is a different, unsupported task.
4. **A new seasonal observation-error model.** Making AL/exAL scale or
   skewness a function of time, or introducing a new conditional distributional
   calibration layer, changes the model and variational updates. It is not
   accomplished by changing a scalar tuning control. Consider it only if
   diagnosed inadequacy warrants a separately specified extension.

The proposed requirement is therefore seasonal/conditional evaluation plus a
credible opportunity for limited adaptation. It does not require forcing a
seasonal parameter difference when the evidence supports a shared rule.

Hydrological postprocessing literature supports seasonal training and
forecast-analog approaches. Hemri and Klein (2017) compare both and show that
calendar seasons need not identify similar hydrological conditions. Their
seasonally varying Box–Cox parameter is not our transfer-persistence λ.
([Original study](https://doi.org/10.1002/2017WR020684).)
Wang et al. (2019) motivate seasonal coherence while reducing parameter count
for short forecast records; their model is relevant methodological evidence,
not a validated replacement for our formulation.
([Original study](https://doi.org/10.1175/MWR-D-19-0108.1).)

## 2 What the existing calendar can support

The numerical input release contains 51 origins: 21 calibration, three
separation, 23 assessment and four illustrations. The calibration origins span
January 23–November 19, 2021, not multiple complete annual cycles. The model
history beginning in 1993 is much longer, but it does not create additional
historically issued forecast episodes for hyperparameter validation.

As a **provisional descriptive definition**, November–April is wet season and
May–October is dry season. USGS describes rainfall in this basin as occurring
mostly November–April ([basin report](https://pubs.usgs.gov/wri/1978/0019/report.pdf)).
The source search exposed that statement; a fresh full-PDF open was unavailable.
Confirm boundaries from accepted pre-study climatology before adoption, without
optimizing them against 2022 outcomes. Calendar season is not a label for whether
a particular forecast actually contains rain.

| Calibration origins | Calendar NWM v2.0 | Calendar NWM v2.1 | Total |
|---|---:|---:|---:|
| Provisional wet season | 6 | 3 | 9 |
| Provisional dry season | 0 | 12 | 12 |
| Total | 6 | 15 | 21 |

These are documented operational calendar regimes, not a new certification of
every native edition. The companion
[calendar support record](seasonal_calendar_support_20261215.json) binds the
current origin register and lists the calculation. GloFAS also changes version
within the calibration year. Consequently, seasonal and product-version
effects cannot be cleanly separated from these 21 cases. Even the three wet
v2.1 origins cover only April and November, rather than replicated winters. Balancing season
weights or adding a version indicator cannot recover the missing dry-v2.0
comparison cell.

The six previously proposed screening origins have three wet and three dry
dates under this definition. Adjacent 28-day forecasts overlap by 13 target
days; neither 21×28 scores nor several origins in one storm are independent
seasonal replications. Count origins, distinct target dates and identifiable
events separately. Wet/dry classification should also be shown by target date
for forecasts crossing season boundaries; those calendar dates are known at
issuance.

At one fixed lead, nine wet-season origins give empirical coverage steps of
1/9, about 11.1 percentage points, before exclusions; twelve dry origins give
8.3-point steps. Pool a few predeclared lead groups for diagnosis and retain
their dependence, rather than claiming precise calibration in dozens of cells.

One calibration year can support a restrained two-regime candidate and honest
conditional diagnostics. It does not support twelve monthly optima, a large
season × soil × rainfall × spread × version grid, or reliable inference about
rare extremes. Additional matched forecast years would strengthen inference;
they require qualified issued-input bundles and model-version handling, not
simply longer retrospective discharge histories. Do not expand collection
automatically to obtain apparent replication.

## 3 Proposed rule classes and their implementation implications

Let z_T contain only information permitted at the issue-time deadline. Freeze
a complete rule η_T = g(z_T; α), including its fallback and selected α, before
assessment. This allows different settings at different origins while keeping
the selection procedure fixed.

| Candidate rule | Role and current recommendation |
|---|---|
| Shared hyperparameters | Required reference; forecasts still vary through states, predictors and forecast ensembles |
| Wet/dry calendar rule | First adaptive candidate; two bounded profiles, with most controls shared and unsupported differences reverting to the pooled profile |
| Forecast-condition rule | One optional challenger using a predeclared storm/antecedent-state indicator; avoid adding several predictors or optimizing many thresholds |
| Smooth annual parameter functions | A possible later alternative with shrinkage toward no seasonal effect; more annual forecast records are desirable |
| Monthly fits, unrestricted analog search or many interactions | Not recommended with the present calibration calendar |

Calendar, permitted antecedent soil/precipitation summaries, available recent
gauge levels and issued rainfall forecasts can enter z_T. Forecast river
ensemble spread or product disagreement may be considered if their exact
definition handles NWM availability through day eight. The current retained
GEFS weather composite does not supply weather-member spread. Predicted rain
and actual subsequent rain must not be interchanged. Later observed high-flow
events can support descriptive verification, not define a rule deployed at T.

A practical first extension would vary only **one multivariate uncertainty
control**, plausibly c, between two profiles while sharing λ, feature recipe,
discounts and ε initially. This concentrates the question on uncertainty while
avoiding independent seasonal optimization of everything. c is an innovation
covariance multiplier, not a direct predictive-interval inflation factor; its
effect can propagate through smoothing and other fitted quantities. Gaussian
and quantile prior implications differ. U variants require their own applicable
controls; they have no interchangeable M c/ε parameter. Permit a bounded
family-specific comparison rather than inventing an inactive U control.

A prespecified precipitation × soil interaction or antecedent-soil effect
may express wetness-dependent runoff through the existing feature menu before
introducing a new seasonal hyperparameter function. Its state dimensions and
prior scales still need the relevant checks; a better conditional mean does
not establish predictive coverage.

Near-static direct coefficients may stay shared. Seasonal changes to λ or the
feature recipe need a specific diagnosed deficiency and their own cost. None
of these choices is selected here. A regularized seasonal model could instead
shrink effects toward zero, but it requires a specified estimation procedure
and numerical qualification, not just the words “partial pooling.”

Origin-specific scalar controls are potentially expressible through existing
interfaces once the real-data route is qualified. A c(T,h) or λ(T,h) that changes
within a forecast requires further model/algorithm work. An origin-selected
profile applies to that whole fit under the current conventions; do not switch
historical λ in mid-forecast by editing saved predictions.

If two fixed configurations have already been fitted at each calibration
origin, their seasonal selection rules can be compared by replaying cached
scores. That needs no additional fits of those exact configurations. Evaluating
new continuous parameter values or new priors does require fits. Historical
factors cannot generally be reused for c/ε changes because multivariate
smoothing couples historical and forecast observations. Interpolating outputs
is a new forecast-combination method, not the result of an intermediate fit.

## 4 A finite calibration planning sequence

1. **Close the scientific and computational prerequisites.** Resolve source
   evidence under its current policy, select the numerical approximation for
   qualification, and complete the minimum production qualification below.
   Continue writing the protocol in parallel; do not rank unqualified fits.
2. **Freeze the information and conditioning definitions.** Define season,
   antecedent windows, rainfall-outlook horizon, source availability, version
   indicators and fallback. Define thresholds from accepted pre-study history,
   an appropriate prior-issued forecast archive or a stated physical criterion.
   A threshold derived from a different source/lead distribution is not
   automatically comparable. Do not infer unavailable gauge or soil inputs.
3. **Write the candidate register.** Retain the small feature/λ structural
   screen and a protected simple physical candidate. Add one two-regime
   uncertainty rule and, only if justified, one forecast-condition challenger.
   State exactly which controls vary for each family/variant. Bound the total
   configurations, attempts, numerical diagnostics and storage before launch.
4. **Screen and compare complete policies.** Gaussian M-T1 nominates plausible
   structures; actual AL/exAL median/tails then full seven-quantile synthesis
   confirm them. Compare the pooled and adaptive rules on the same complete
   calibration origin set wherever feasible. Use temporal subdivisions for
   any inner tuning, with verification available before the later subdivision.
   With only one seasonal cycle, these subdivisions cannot independently
   validate every season. State that limitation; a fitted rule's 2021 score
   is selection evidence, not independent proof of transfer.
5. **Specify one primary objective and safeguards.** Retain proposed
   seven-level discharge WIS and common verification masks. Decide equal-origin
   versus explicitly balanced wet/dry weights before scores are examined.
   Balancing season weights changes the objective; it does not itself create
   a seasonal model. Preserve the prespecified 1–8/9–28 lead treatment. Report
   WIS, check loss, coverage and width by season and lead; do not use a
   high-dimensional collection of subgroup “wins” as the selection rule.
6. **Require stability before promoting adaptation.** Define a practical gain,
   numerical uncertainty and complexity preference. Examine sensitivity to
   deleting a temporal/event block, the embedded 30-day origins and product
   regimes. Small-group resampling uncertainty will itself be imprecise. A
   regime with insufficient independent evidence uses the pooled fallback.
   Large benefits from one storm or one model version do not establish a
   persistent seasonal effect. Any trigger for more data is a finite decision,
   not an automatic new search.
7. **Freeze and assess.** Freeze the complete rule, priors, thresholds,
   numerical method and baselines before 2022 assessment. At T apply the rule
   using z_T, without examining that origin's outcome. Monitor applicability
   to unrepresented predictor ranges or new product versions and use a stated
   fallback. Report paired overall and conditional results, including failures.
   Do not revise the rule from assessment scores and retain the same test claim.

Apply comparable seasonal/conditional opportunities to the established
postprocessing baselines when their archives support them. A seasonal EMOS
restriction within a rolling window can reduce the eligible sample below its
minimum; retain its declared minimum and a pooled fallback rather than silently
weakening that requirement. Prespecify training and tuning for each comparator.

High-flow results defined by future observations are useful secondary summaries
but should not silently replace a proper primary objective with an
outcome-selected score. If extreme-event utility is a scientific priority,
specify a suitable proper event/threshold scoring objective in advance.

The adaptive rule's cost depends on how many distinct configurations are
actually fitted. Two profiles at one origin across all nine variants need up
to 90 constituent fits; a frozen rule selecting one profile before fitting
needs 45. On 21 calibration origins those exhaustive two-profile forecasts
would be up to 1,890 constituents, plus screening alternatives and retries;
assessment with the frozen rule remains 1,035 constituents over 23 origins.
These are scenarios, not approved launch counts. If only c changes in the
six M variants and all three U variants remain identical, reuse the U fits:
45 + (2 Gaussian M + 4×7 quantile M) = **75**, rather than 90 constituents
per calibration origin. Across 21 origins this is **1,575** constituents,
before other candidates/retries. The frozen assessment rule still fits one
profile per variant. Do not add nested screening totals twice.

## 5 What real-data production qualification actually requires

It asks whether the intended inference-to-forecast procedure runs correctly on
the new common inputs at realistic dimensions, with meaningful numerical
status and bounded output. It does not mean refitting the whole study first,
or proving good forecast skill before calibration.

Existing evidence is substantial: input-only mappings use real candidate
histories, and synthetic fitting checks cover all nine variants, observation
masks, direct-plus-transfer structure, forecast transition and compact replay.
Older real-data Gaussian fits concern their own inputs and specification;
they do not qualify the new common-input execution by themselves.

The actual current entry points are restricted:

- [Gaussian qualification](../../R/calibration/shared_gaussian_consumer.R),
  `shared_gaussian_fit()`, accepts synthetic histories of at most 64 states and
  fixture controls with at most four sweeps and 64 draws.
- [Quantile factor hook](../../R/model_audit/quantile_driver_hooks.R),
  `qph_guard()`, restricts the structured route to identity-checked synthetic
  inputs of at most 512 rows and the offline audit adapter.
- [Compact producer](../../R/calibration/precalibration_producer.R) uses a
  declared 48-row synthetic fixture; quantile fits have four sweeps and current
  outputs explicitly mark production qualification false.
- [Input mapper](../../R/calibration/shared_model_inputs.R) supplies common
  named arrays; [forecast handoff](../../R/calibration/producer_handoff.R)
  consumes already projected forecasts and does not run a fitter. Neither is
  an unrestricted real-data fitting entry point.

The limits are deliberate preparation restrictions, not mathematical limits
of the Gaussian or quantile models. Qualification should reuse existing
corrected solvers and create an explicit bounded diagnostic/production input
route. It should not relabel real observations as synthetic, remove a guard
and infer success, or rewrite all model mathematics unnecessarily.

| Required qualification | Evidence needed before a large campaign |
|---|---|
| Actual common-input execution | Named accepted input bundle or explicitly approved diagnostic assumption; dates, ordered features, states and source masks agree across models |
| Effective statistical specification | Record actual λ, every discount block, priors, dimensions, c/ε where active, approximation/support and initialization; reject silent clipping/default substitution |
| Realistic numerical behavior | Actual fit diagnostics, valid covariances/factor moments, observed-only counts, finite predictions and consistent returned factors; iteration caps remain incomplete, not “converged” |
| Structured factor scaling | Check normalization/moments and support at concentrated and tail fits; adaptive quadrature success is distinct from convergence of the full variational iteration |
| Predictive calculation | Actual state, scale/skewness and observation uncertainty; correct direct/transfer and day-8/day-9 behavior; all seven constituents and final nondecreasing synthesis |
| Compact export/replay | Lossless forecasts, final quantiles, masked scores and diagnostics read back correctly; no routine historical draw cubes; required inference arrays are still retained in memory |
| Resources and recovery | Measured wall time, peak RAM, scratch/retained bytes, bounded retries and no corruption reuse; exact dynamic-fit restart stays unsupported until demonstrated |
| Scoped closeout | State which families, routes, feature dimensions and data lengths passed, remaining limits, frozen sources and permission boundary |

Near-one discounts can create very small historical innovation anchors. Check
positive definiteness, regularization activity and implied precision on real
inputs; do not quietly increase jitter or change priors to make a run pass.
Convergence criteria should assess appropriate objective/parameter changes and
returned quantities; do not call a partial objective a complete ELBO or demand
monotonicity of an objective the algorithm is not guaranteed to optimize.

Approximation accuracy remains a distinct scientific question. A tractable
simulated-data posterior reference, sensitivity to integration order and
predictive coverage experiments can strengthen it. Full-data MCMC is not a
prerequisite for every software diagnostic. Conversely, a converged VB fit or
agreement between two implementations does not establish posterior accuracy.
The manuscript's eventual validation claims must match the evidence obtained.

## 6 Minimum safe execution sequence, after discussion

1. **Prepare the diagnostic interface and numerical criteria.** Reuse the
   qualified source readers and solvers, isolate requested/effective settings,
   retain synthetic guards, and add small parity/refusal checks around the new
   entry point. Freeze the approximation being evaluated first.
2. **Run a first bounded real-data diagnostic.** Use 2010-01-01 through one
   calibration cutoff, with no assessment outcomes used for tuning. Start
   Gaussian M-T1 and exAL M-T1 median, then one tail. Set finite time/RAM/disk
   limits and preserve failures. These runs evaluate numerical viability and
   cost; do not optimize forecast scores by adjusting their settings.
3. **Cover the intended variants and probability grid.** Before promoting all
   nine variants, exercise their full fitting-to-synthesis paths. An all-nine
   origin requires 45 constituents, not nine solver runs. Reuse identical
   earlier diagnostics. Add a contrasting wet/dry or numerical stress case
   where it contributes a missing check, rather than repeating the entire
   campaign automatically. Feature-dimension changes need relevant checks.
4. **Check intended-size feasibility separately.** A 2010-start diagnostic
   does not qualify 1993-start runtime or choose its discounts/priors. A large
   synthetic dimension check can investigate allocation costs; an actual
   1993-start cost pilot needs its separate explicit authorization. Neither
   permits replacing reference fits. Use the measured costs to choose a finite
   calibration budget and concurrency.
5. **Issue a scoped qualification record.** Numerical failures must be fixed
   or delimit the supported method before expensive calibration. Successful
   diagnostics do not automatically authorize a calibration queue or reference
   replacement. Exact limits and result identities accompany the release.

The earlier phrase “qualification before any real-data fitting” was too broad:
bounded real-data diagnostic fits are part of obtaining qualification. They
require a controlled entry point and explicit diagnostic scope, not a completed
qualification certificate in advance. The large calibration campaign requires
the completed relevant qualification.

If historical publication evidence is still pending, a separate explicitly
approved current-archive diagnostic assumption could permit numerical checks.
Such a result is software evidence, not evidence of historical forecast
availability. Scientific source acceptance remains necessary for the intended
authoritative historical forecasting study. No diagnostic assumption or source
policy change is adopted by this planning document.

We can continue protocol design, software preparation and simulated checks
before this qualification is complete. We should not launch the costly real-data
calibration campaign through the existing synthetic entry points. Qualification
and conditional-calibration planning should proceed in parallel; completed
numerical qualification is needed before the search, while the selection and
assessment rules must also be frozen before their corresponding results.

## 7 Decisions for the next discussion

Agree, sequentially: (1) the minimum diagnostic source assumption and numerical
method; (2) the named 2010-start diagnostic cases and resource limits;
(3) a provisional calendar and one optional forecast-condition definition;
(4) the small shared/adaptive configuration menu and applicable controls;
(5) primary score, season/lead weights, practical ties, numerical eligibility,
stability checks and pooled fallback; and (6) the finite full-history campaign
budget, freeze date and assessment density. The owner retains the decision on
λ, discounts, features and priors, and explicit approval of full-data
replacement runs. This plan closes none of those choices by implication.

## 8 Reproduce the calendar support check

This is a documentation-only change. Relative file links and the support
calculation were checked; no new solver, model test, source download or
calibration study was run. Existing numerical evidence is reused.

```sh
python3 - <<'PYCODE'
from collections import Counter
import hashlib, json
from pathlib import Path
r = json.loads(Path('docs/model_audit/seasonal_calendar_support_20261215.json').read_text())
for key in ('origin_register', 'preparation_pointer', 'operational_calendar'):
    ref = r[key]
    body = Path(ref['path']).read_bytes()
    assert len(body) == ref['bytes']
    assert hashlib.sha256(body).hexdigest() == ref['sha256']
v = json.loads(Path(r['origin_register']['path']).read_text())
n = json.loads(Path(r['operational_calendar']['path']).read_text())
got = Counter()
for d, role in v['origin_roles'].items():
    if role == 'calibration':
        season = 'wet_Nov_Apr' if int(d[5:7]) in (11,12,1,2,3,4) else 'dry_May_Oct'
        got[(season, n['expected_calendar_version_by_origin'][d])] += 1
expected = {(x['season'], x['documentary_calendar_NWM_version']): x['origins']
            for x in r['cross_counts']}
assert dict(got) == expected and sum(got.values()) == 21
assert r['season_definition']['adopted'] is False and r['calibration_agreed'] is False
print(dict(got))
PYCODE
```
