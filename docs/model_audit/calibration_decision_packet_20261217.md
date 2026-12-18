# Calibration decision packet: implementation and finite next decisions

December 17, 2026. **The owner has since adopted all four input-scope
recommendations.** The [separate acceptance record](study_input_scope_adoption_20261217.md)
and [study-input pointer](../../config/current_study_input_release.json) govern
source scope. The original generated proposal is preserved unchanged. Calibration
settings below remain proposals; no fitting job is launched. The [current staged plan](current_calibration_planning.md) sets the
sequence. The [machine-readable pointer](../../config/current_calibration_decision_packet.json)
binds the generated proposal and its existing source evidence.

## What was implemented

The offline generator `scripts/prepare_calibration_decision_packet.py` reads the
existing numerical release, chronology, physical weather-transition review and
passed covariance closeout. It creates one small immutable proposal, derives
calendar/season/compute counts, records candidate definitions, distinguishes
remaining source assumptions, and refuses scientific or fitting promotion.
It reads no verification outcomes, model arrays or network resources, and has
no model launcher. The completed two-case covariance stage is reused.

One actual integration gap was found: the old candidate ranking path required
all 28 scored targets, whereas existing verification sidecars preserve missing
and quality-excluded leads. `R/calibration/selection.R` now optionally consumes
explicit sidecars through their existing integrity-checking reader. Every
candidate at one origin must have identical observations, masks and provenance.
Original lead indices determine days 1–8 versus 9–28; excluded targets are not
replaced by zero scores. Both groups must have eligible observations. Existing
fully observed callers retain their behavior. The implementation compares no
real candidates and changes no scoring estimator or model kernel.

Original validation: **21 selection assertions**, **37 verification assertions**, and
**three Python packet tests** passed. The subsequent relative/seasonal preparation
and expanded packet checks are recorded in the
[preparation closeout](calibration_preparation_closeout_20261217.md). Tests include unequal masks bound to the same
immutable forecast, zero-observation lead groups, assessment-role refusal,
substantive provenance mismatches, wrong budget arithmetic, invented source
overlap, and proposal-to-approval promotion. Existing native/solver checks were
not repeated because their dependencies are unchanged.

## Input-scope decision, using actual retained evidence

| Subject | Proposed primary treatment | Qualification and alternative |
|---|---|---|
| NWM 17682474 | Retain the selected native reach as a gauge-related predictor across the prepared versions; document association inference outside the published v2.1.6 crosswalk scope | Native ID checks and repeated retrospective coordinates are supporting consistency evidence, not proof of unchanged historical routing geometry. Alternatively obtain version-scoped geography or restrict the calendar. |
| Four GloFAS later generations | Set aside 2022-01-03, 2022-03-04, 2022-03-19 and 2022-04-03 from the initial primary comparison | Preserve their prepared arrays and original roles. Keeping them requires a reviewed archive/issued-value interpretation; later object dates do not alone establish unchanged issue-time values. |
| GEFS | Adopt the documented archive-to-public-stream reconstruction inference, physical mean/control representation, issue deadline and labelled historical exception | Do not claim exact historical first-publication timestamps or direct independent proof of every member's participation. The existing provider notices and native-generation evidence are the basis. |
| NLDAS/GEFS seam | Declare a heterogeneous-source predictor and preserve the unadjusted physical values | The consumed sources have no concurrent overlap. The September 26, 2020 soil change of about −0.011025 m3/m3 is a before/after difference, not an identified source bias. An adjustment would first require a bounded same-date diagnostic overlap and a fixed mapping rule. No automatic rescaling is supported. |

The already approved retrospective training-history assumption, historical
NWM gap fills, quality exclusions and GloFAS geographic proxy decision are not
being reopened. These four dispositions are now adopted by the owner. They specify a narrower
retrospective study, without certifying strict historical publication or
source-process equality. Acceptance is recorded in a separate release; the
frozen proposal and original numerical metadata are not rewritten.

### Calendar consequences

The original catalogue remains **51** prepared cutoffs. The adopted exclusions
remove **one separation date and three assessment dates**, changing the primary
calendar from 21/3/23/4 to **21 calibration, 2 separation, 20 assessment and 4
illustrations**. Their input files are not deleted. The 20 assessment origins
would require **900 constituents** for one all-model specification, compared
with 1,035 for all 23. This adopted exclusion is based on source evidence, not scores. Planned role
counts are not approval of numeric calibration settings or fitting.

The calibration calendar is unchanged: nine wet and twelve dry origins. Six wet
origins use NWM v2.0, three wet and all twelve dry use v2.1. Excluding all dates
outside the literal crosswalk version would materially change this design; that
would need a new calendar rather than reusing these counts. The 21 calibration
windows contain 588 target occurrences but only 328 distinct target dates, which
are themselves not independent events.

## Concrete parameter proposals for discussion

These are a small initial menu, not settings chosen from calibration results.
All models retain direct regression and historical transfer, with their intended
forecast-transfer distinctions and common 1993 history.

| Control | Proposed menu or baseline | Interpretation/dependency |
|---|---|---|
| Features | P0: PPT+SOIL. P1: add a three-day antecedent precipitation summary | Both use log1p precipitation and historical z-score scaling. P1 requires source-bound December 29–31, 1992 precipitation carry-in; the current 1993-start prefix alone cannot supply it. Do not activate P1 or fabricate/zero-fill those days. Acquire only that small dependency after agreeing to P1, or choose P0. |
| Transfer persistence | lambda = 0.95, 0.97, 0.99 | Zero-input half-lives about 13.5, 22.8 and 69 days. Long-run coefficient gain also changes; the prior interpretation must be fixed. |
| Direct coefficients | Prior variance 0.7 for standardized features; discount 1−1e−8 | A proposed baseline. Actual requested/effective values must agree; avoid claiming 1−1e−10 is implemented when a route clamps it. |
| Other eligible dynamic blocks | One profile at 0.9999; one at 0.999 | These are joint profiles, not an independent grid per block or a performance guarantee. |
| Quantile M forecast covariance | c=1; epsilon in {365,30} | Anchor weights 99.73% and 96.77%; both are strong. Expected precision is dimension-dependent. These numeric settings are not automatically the Gaussian or univariate prior settings. |
| Quantile AL/exAL scale | Illustrative proper inverse-gamma(shape=3, scale=2), mean=1, variance=1 | Proposal in the model's scale units. Check prior-predictive implications before selecting it. |
| exAL skewness | Illustrative t prior, location 0, scale 1, df 5, restricted to each quantile's admissible support | Not active for AL's fixed skewness. Prior support and parameterization remain explicit. |
| Gaussian variance | Illustrative inverse-gamma(shape=3, scale=2); U retains its separately interpreted n0=20, S0=1 proposal | Gaussian variance units differ from quantile scale units; equal numbers do not establish equal information. |

Do not cross every listed control. Use Gaussian M-T1 for structure nomination,
protect P0, confirm at most two structural nominees in AL/exAL M-T1 using all
seven quantiles, and then allocate a maximum of two complete finalists per
variant. If structural alternatives consume that allowance, adding another pair
of uncertainty profiles changes the budget and needs a separate decision.

## Evaluation and seasonal-rule proposals

Use final synthesized predictive quantiles at .05/.20/.35/.50/.65/.80/.95 and
raw-discharge WIS. Propose half the objective weight for days 1–8 and half for
9–28; publish both separately. Use the same verification masks for all methods.
The implemented optional sidecar path supports partial eligibility within each
lead group. A wholly empty group stops that comparison; it is not silently
reweighted. Raw NWM and NWM-only EMOS use their supported eight-day horizon.

A **2% practical relative improvement** is proposed for discussion, not a
literature-mandated constant. The ranker now supports an explicit
`relative_reference`: relative gain is `(reference mean score - candidate mean
score) / reference mean score`. It is not an average of origin-wise ratios.
Numerical tolerance remains in absolute score units; an improvement must exceed
that tolerance and meet the practical relative threshold. A zero reference is
retained; an ineligible reference yields no winner. Old callers still use absolute
tolerances. These interfaces are tested on fixtures; the actual threshold and
numerical tolerance remain unagreed and no real selection is performed.

Keep a pooled baseline and one restrained seasonal challenger. With two
uncertainty profiles on one common structure, four cached assignment rules are
possible: pooled A, pooled B, wet A/dry B, wet B/dry A. Declare the small rule
menu before reading scores. Compare these only within calibration, with a pooled
fallback when the apparent seasonal gain is weak or unstable. A seasonal choice
can reuse saved forecasts. The new wrapper selects a pooled fallback first, then
requires a seasonal challenger to improve on that selected fallback. It validates
common observations/masks, one physical structure, fixed uncertainty profiles,
and matching effective settings outside those profiles, input identities, code
revision and forecast representation. This is an implemented, fixture-tested
comparison path, not evidence of a real seasonal gain. The finite rule menu,
reference, numerical tolerance and practical threshold still need agreement. Confounding with NWM version and few independent wet events
limit interpretation. No monthly or per-cutoff tuning is proposed.

## First approved fitting batch and budget

If structure nomination remains open, the first proposed actual-size job is
**Gaussian M-T1 at 2021-01-23**, using 10,250 state dates from 1993. After a
structure/profile is agreed, **exAL M-T1 q0.95** is the first demanding quantile
job. Both count toward their real approved candidates; they are not extra pilots.
Introduce other routes at their first actual use. Complete all 45 constituents
when the full-comparison stage is reached, not before cheap structure nomination.
An explicit candidate, production handoff and full-history approval are required.
The current diagnostic guard is not widened. This revised ordering supersedes
the earlier unconditional exAL-first sequence.

Begin with at most two local workers and the existing conservative 8 GiB
per-process and 30 GiB free-disk planning limits; revise limits from intended-size
measurements before expanding. A finite pilot time allowance must be agreed
before launch. There is no production ETA yet. Use Hummingbird only if its
measured contribution offsets setup, transfer and duplicated-cache costs.

| Scenario | Constituents before reuse |
|---|---:|
| Two recipes × three lambda × six Gaussian screening origins | 36 |
| Two nominees × two quantile families × seven quantiles × six origins | 168 |
| Two complete finalists × 21 calibration origins × 45 | 1,890 |
| One frozen rule × accepted-scope 20 assessment origins × 45 | 900 |

These are upper planning counts, not a queued workload or additive obligation.
Reuse identical fits; count baseline postprocessing, retries and illustrations
separately. Preserve lossless forecast-focused outputs, score quantiles, per-case
scores, numerical/endpoint summaries and source/code/config/seed/resource
identities. The 5 MiB per variant-origin target is to be measured; it does not
permit deleting fields necessary to replay the chosen score.

## Exact readiness and the next agreement

| Item | State after this implementation |
|---|---|
| Numerical inputs and covariance diagnostics | Completed; reused |
| Reproducible proposal, evidence links and calendar/cost arithmetic | Implemented and tested |
| Common-mask, relative and seasonal comparison | Implemented and tested on fixtures; no real ranking |
| Scientific source dispositions and exclusions | Adopted by explicit owner approval; 47 accepted origins, four preserved exclusions |
| Candidate/prior/discount and seasonal rule choices | Await agreement and relevant prior-predictive checks |
| Relative practical-gain and seasonal comparison | Implemented and fixture tested; actual reference/threshold/tie settings unagreed |
| P1 antecedent carry-in | Not evidenced by the current 1993 prefix; conditional small dependency |
| Production route and full-history launch | Not authorized or enabled |
| Article/reference replacement | Not started |

The generated v2 proposal also contains a data-free analytical prior review:
constant-input gains are about 20, 33.3 and 100 per unit immediate coefficient
across the lambda grid. At illustrative dimension 30, the IW state-covariance to
mean ratio is 0.922 for epsilon 365 and 0.500 for epsilon 30. These are derived
implications, not prior-predictive validation or selected priors. Joint physical
prior review remains necessary before freezing family-specific numbers.

Input scope is now settled. Next agree the candidate table, family-specific
prior construction, scoring/rule definitions and finite first-job budget. Then
explicitly approve the first full-history job. Full reference replacement remains
separately approved. No generic qualification campaign, data redownload or idle
overnight solver queue is needed before those decisions.

## Reproduce preparation only

```sh
python3 -B scripts/prepare_calibration_decision_packet.py --output /absolute/new/path/packet.json
python3 -B -m unittest discover -s tests/python -p test_calibration_decision_packet.py -v
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_calibration_selection.R",stop_on_failure=TRUE)'
```

A new packet path is required; existing proposals are preserved. The generated
JSON is explicitly non-executable and contains no approval. Editing its flags
cannot convert it into a production manifest; the validator refuses promotion.
The source manifests, frozen fits and the article remain unchanged.
