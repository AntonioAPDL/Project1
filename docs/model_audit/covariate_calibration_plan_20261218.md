# Include covariate structure before completing calibration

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
