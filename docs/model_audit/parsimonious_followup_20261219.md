# Finite follow-up after the Gaussian covariate comparison

December 19, 2026. This document refines the existing
[covariate extension plan](covariate_calibration_plan_20261218.md#bounded-extension-after-the-current-comparison).
It replaces its broad optional feature menu as the immediate next action; it does
not cancel the already approved 30-fit calendar continuation. Current numerical
code, active checkout, input release and article results remain unchanged.

## Decision and scientific reason

Finish the current P0/.97 versus PAI/.99 comparison on the 21 accepted calibration
origins. The most informative subsequent comparison is PI/.99 over those same
origins, before adding transformations or higher persistence. PI contains current
log1p precipitation, physical soil and their interaction; PAI additionally contains
the preceding three-day rainfall mean, transformed after averaging. All predictors
enter both direct regression and the existing transfer channel, using historical
centering/scaling. This comparison isolates removal of that antecedent predictor
at fixed persistence and all other settings.

The completed six-origin screen gives WIS .971305 for PAI/.99 and .972240 for
PI/.99: antecedent rainfall improves the aggregate score by only .0962% relative
to PI. Their weighted empirical 90% coverages are 81.6% and 89.7%, respectively;
short- and long-horizon rankings differ. January accounts for roughly 92% of each
candidate's net gain against P0/.97. These findings motivate a comparison; they
neither establish PI superiority nor prove interval calibration. The six origins
were used to propose the extension. The resulting 21-origin comparison remains
adaptive calibration evidence, with overlapping forecast windows, not an
independent test or 21 independent hydrological events.

## Ordered work and stopping conditions

| Stage | Work | Completion / decision |
|---|---|---|
| A: current approved work | Finish 30 new fits, reuse 12, read back and score the resulting 42 records | Terminal scored receipt and review, or an explicit hold. No restart or extra fit on a hold. |
| B: prepared structural comparison | PI/.99 at all 21 origins: reuse six, propose 15 new fits | Exact additional approval, execution binding, successful fits/readback and common-case scoring of three candidates. |
| C: persistence decision | Review whether a higher-lambda comparison has scientific value after A/B | One retained structure, a finite exact menu, induced-prior interpretation and a separate budget/approval. Otherwise stop expansion. |
| D: family confirmation | Confirm serious structures in AL/exAL with their appropriate prior translations | Separate agreed scope; Gaussian ranking is a nomination, not a quantile-model conclusion. |
| E: final evaluation | Freeze the specification/rule, then assess against the agreed baselines | Assessment data stay outside selection; preserve previous article results until replacement is approved. |

Stage B is not an automatic consequence of finishing A: review A first. A failed
or uninformative comparison does not authorize another search. Stage B temporarily
adds a third Gaussian comparison row; it does not enlarge the existing reference
plus one challenger ceiling for subsequent all-family work. Its scientific
justification and extra 15-fit cost must be explicit.

## Exact prepared Stage B scope

The preparation artifact is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/parsimonious_followup_20261219_r01/proposal.json`.
It contains the full 21-case register, six hashed saved forecasts and reviews,
15 new case proposals, inherited source/settings references, resource limits and
unapproved execution flags. The accompanying receipt records checks and a dated
snapshot of the active queue. It is a preparation artifact, not an execution
manifest or authorization. The existing completion executor deliberately permits
only its original two nominees; do not bypass or widen that approval to run PI.
A separate execution binding and targeted scope validation are required after
approval. No second generic controller is needed; reuse the existing bounded
worker machinery with a separately validated batch definition.

Missing origins: February 7/22, March 9, April 8/23, May 8, June 7/22, July 7,
August 6/21, September 5, October 5/20 and November 4, 2021. All histories start
January 1, 1993. Inputs, masks, seeds, transforms, forecast simulation/clipping,
50–500 sweeps, numerical eligibility, priors, discounts, c=1 and epsilon=365 are
inherited from the current comparison. Reuse the six existing PI/.99 cases and
all completed comparator records; do not refit them for convenience.

Retain raw-discharge WIS from the seven final quantiles, equal weight to days
1–8 and 9–28, then equal origin weights. Report paired PI–PAI contrasts, P0-relative
gains, origin/season/horizon summaries, coverage, width, quantile reliability and
zero mass using the existing score outputs. No new primary objective, coverage
threshold, retrospective exclusion or new seasonal selection rule is introduced.
Preserve the original PAI nomination. PI is an additional adaptive comparison;
do not silently relabel it the registered winner. Any later parsimony-based
selection rule must be agreed and labelled as an amendment before applying it,
rather than manufacturing an equivalence margin after seeing the 21-origin scores.
The existing 2% nomination rule is not an equivalence test.

At most four local single-thread workers, eight hours and 8 GiB address space per
fit, 64 MiB retained per fit, 1 GiB batch retention and a 20 GiB free-space reserve.
No automatic retries. Start after the current queue to avoid competing for its
four slots. About 9–11 CPU-hours and roughly 2.5–3.5 hours elapsed are planning
estimates from observed 35–42 minute cases, not measured PI production time or
a promised completion. Keep compact forecasts, numerical receipts, settings,
source references and score tables. Do not delete losing evidence now. Do not
retain complete historical latent-state arrays for every trial.

## Persistence interpretation before any expansion

The transfer already has geometric distributed memory:
`zeta_t = lambda*zeta_(t-1) + x_t'psi_(t-1) + innovation`.
This is separate from the direct regression and the coefficient discounts.
For an isolated contribution and fixed coefficients:

| Lambda | Half-life (days) | Retention after 28 days | Constant-input gain over 28 days | Equilibrium gain |
|---|---:|---:|---:|---:|
| .99 | 68.97 | .7547 | 24.53 | 100 |
| .995 | 138.28 | .8691 | 26.19 | 200 |
| .999 | 692.80 | .9724 | 27.63 | 1,000 |
| .9995 | 1,385.95 | .9861 | 27.81 | 2,000 |

These algebraic values are not estimates of total model memory. The current .99
boundary winner does not locate an optimum. Under unchanged immediate-effect
priors, increasing lambda changes the implied accumulated response as well as
persistence. The same near-static coefficient prior does not make those long-run
responses equivalent. A higher-lambda experiment should state that it compares
complete specifications under fixed priors; a gain-normalizing reparameterization
would be a separate model/prior change and would affect reuse.

If justified after A/B, retain the previously discussed finite menu
{.99,.995,.999,.9995} on one structure and the same six exploratory origins:
18 new fits, six reusable .99 fits. This economical screen has limited seasonal
coverage and cannot establish optimality. Agree the exact baseline, arithmetic
tie order and nomination rule before launch. Any nominated challenger then needs
the remaining calibration origins before final selection. Do not simultaneously
vary priors, discounts, epsilon, features and seasons, or automatically extend the
grid if .9995 wins. No higher-lambda fit or numerical handoff is qualified by
this preparation; the current R proposal formatter assumes two-decimal lambda.
That specific representation must be corrected and checked before finer-grid
execution, without modifying the active checkout.

## Complexity, reviewer priorities and efficient verification

No additional lag/interaction is implemented now. Consider replacing the three-day
rainfall summary with a seven-day summary only if a repeatable timing deficiency
remains and the existing interaction comparison does not answer it. This requires
four additional initialization days and changed-feature checks, not a new generic
simulation campaign. Avoid overlapping daily lag collections or polynomial menus.
The current interaction is strongly correlated with precipitation, so coefficient
intervals do not identify isolated physical or causal effects.

The referee report's points 2, 5, 6, 7 and 8 prioritize comparative contributions,
ensemble dependence, predictive calibration, approximation accuracy and interpretable
effects. They do not request a more complicated transfer function. Established
individual/multimodel postprocessing and simple reference forecasts, common horizons
and source conventions, and VB approximation evidence remain necessary work.
Numerical convergence is not posterior-approximation accuracy; adding covariates
cannot by itself establish either accuracy or reliable uncertainty. Apparent
undercoverage warrants examining the uncertainty specification, not automatically
adding predictors or searching more lambda values.

Reuse the existing input/theory and feature checks. The preparation verifies
calibration roles, the six reusable numerical reviews, saved-forecast hashes and
the 15 Python/R case-proposal handoffs without fitting models. A future executor
change needs tests for exact approval, case counts, settings inheritance and
rejection of widened scope; it does not warrant rerunning unchanged numerical
audits. The active controller already performs closeout/scoring and writes its
final review in the background. A duplicate watcher, cluster deployment or new
background scheduler adds no useful scientific evidence now.

Reproduce preparation from this checkout with:

```sh
python3 -B scripts/prepare_parsimonious_followup.py --output PATH_TO_NEW_PREPARATION_DIRECTORY
```

Existing output directories are protected from overwrite. The current output
contains `handoff_validation.log`, `persistence_interpretation.csv` and
`preparation_receipt.json`. No fit, score, assessment inspection or article change
was performed by this preparation. The current queue continues under its original
approval. Additional full-history fits still require the owner's exact approval.
