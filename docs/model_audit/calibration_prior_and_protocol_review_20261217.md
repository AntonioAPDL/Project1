# Prior and protocol review after source adoption

December 17, 2026 (Boston date). The adopted source scope is complete: 47 accepted
origins in a preserved 51-origin catalogue. This review advances the remaining
prior/protocol work without reopening source decisions or repeating convergence
campaigns. The [current plan](current_calibration_planning.md) and
[protocol proposal](../../config/current_calibration_decision_packet.json) identify
the next decisions. No production setting or full-history fit is approved here.

## Completed work and what it establishes

| Work | Result | Interpretation |
|---|---|---|
| Read the actual routed prior constructors | Quantile transfer variance is `0.1*kk`, with `kk=0.5*sd(Y)`; Gaussian transfer coefficient variance is 1, conditionally scaled in U | These are different prior conventions. The separate `R/environmetrics` setup has other constants and must not be substituted for the active drivers. |
| Reuse the saved input | 4,041 dates, 2010-01-01 through 2021-01-23; common P0 and actual issued weather summary | No new source collection, future gauge outcomes or full-history fitting. This diagnostic subset does not determine the eventual 1993 prior values. |
| Bounded prior-response exploration | 189 scenarios; 4,096 draws each; all nine variants, .95/.97/.99 persistence, quantile .05/.50/.95 where applicable | Conditional component-prior illustrations, not 189 fits, performance rankings or a complete model prior predictive. |
| Historical direct/filtered-input design | Standardized condition numbers 6.43, 4.70, 4.18 across the lambda grid | Finite constant-coefficient design evidence; it does not prove dynamic identifiability or identify the best lambda. |
| Clean-worker environment | Fixed the single-variable restoration error in `shared_gaussian_environment()` | `Sys.getenv` dropped the single variable's name; the helper now preserves names. No filtering, VB or covariance update changed. |
| Execution | 23.29 seconds, one core, about 197.5 MiB peak RSS, about 1.08 MiB retained | Finished successfully. No reason to provision Hummingbird or leave an idle monitor for this work. |

The immutable [review pointer](../../config/current_calibration_prior_review.json)
binds the input, code, manifest, results and execution receipt. Final tests pass:
**37 R assertions** for the new response/sampling/constructor checks and clean
worker restoration, plus **four Python protocol tests**. Unchanged full solver
and native suites were reused, not repeated.

## Findings that affect the production choices

### 1. State priors have genuinely different meanings

For this subset, the native quantile transfer coefficient variances are 0.03971
in U and 0.04897 in M. Gaussian M uses variance 1, while Gaussian U uses variance
1 conditional on common observation variance. The proposed direct value 0.7 is
also conditional in Gaussian U but absolute state covariance in M and quantile
routes. Therefore copying prior digits across routes does not standardize prior
information. Quantile M's initial scale uses the pooled gauge/product history;
U uses gauge history. These are empirical initialization rules to disclose.

Large initial effects under persistent forcing do not prove that a posterior
fit is wrong: thousands of observations condition the state. This review is not
a reason to delete existing fits or silently replace their state priors.

### 2. Neither residual-scale illustration should become an automatic default

The observed gauge log1p IQR is 0.6968. The median absolute consecutive-day change
is 0.01074; it measures a different feature of the series and is **not** an
identified observation-error scale.

At lambda .97, the day-28 likelihood-component central 90% widths in log1p units
are approximately:

| Illustrative profile | Gaussian M | AL M, q.05 | AL M, q.50 | exAL M, q.50 |
|---|---:|---:|---:|---:|
| Unit-mean example | 3.24 | 65.13 | 9.48 | 24.27 |
| Daily-change-width example | 0.0258 | 0.0318 | 0.0367 | 0.0940 |

These are Monte Carlo prior illustrations, not forecast intervals or fitted
residuals. The first profile is extremely broad relative to the historical
variation; the second takes a quiet-day change proxy and can be too narrow for
hydrological forecast error. It is unjustified to choose between them merely
because one generates narrower draws. The exAL example uses a truncated t(5)
skewness prior with scale 1; calibrating its sigma against the AL gamma-zero IQR
does not make the exAL residual width equal to that AL reference.

Recommendation: agree a family-aware residual-width interpretation and a small
prior menu before constructing numerical parameters. Preserve the current
state/transfer parameterization for the first screen. If a training-summary rule
is chosen, freeze the rule and information mask, then recompute it from the
approved 1993 history at each origin. Do not copy the 2010 illustrative numbers
or use assessment scores to choose that rule. A common residual-width reference
can aid interpretation; it does not imply identical prior distributions across
likelihoods or guarantee predictive calibration.

### 3. Account for effective discounts and forecast conventions

The native discrepancy discount multiplies a base discount. Setting both controls
to .9999 gives .99980001, rather than .9999. The revised proposal holds direct
and transfer coefficients near static at `1-1e-8`, proposes .9999/.999 for the
other state profiles, and keeps the discrepancy multiplier separately near one.
This is a proposed numerical setting, not an applied model change. It avoids
quietly treating one printed value as every effective discount.

The forecast multipliers `lam1`/`lam2` are distinct from transfer persistence
`lambda`. Native U and M defaults differ; their requested and effective values
must be recorded explicitly in the actual handoff. Keep those route conventions
until a separate change is agreed. The quantile conditional IW and Gaussian IW
also have different degrees-of-freedom conventions. Use their actual active
state dimensions: M-T1 is 26 through day eight and 19 afterward in the inspected
Gaussian registry. Epsilon remains a concentration parameter, not a year of
independent observed daily innovations. The learned W_T and covariance floors
can only be assessed in the actual fitting job; this component review invents
neither an anchor nor process innovations.

### 4. An existing baseline archive is not the new-study baseline

The current `prepare_emos_nwm_features.py` declares reach 17684066 and the article
configuration deliberately reproduces its earlier daily conventions. The adopted
study uses reach 17682474 and UTC daily arithmetic physical aggregation.
The existing five-origin EMOS comparison is preserved. It must not be relabelled
as a new-study result. Prepare version-compatible daily issued training forecasts
for the adopted reach, apply the common gauge masks and time conventions, and
retain the 365-day/lead-specific/minimum-case fitting policy where support permits.
Both the selected reach and training support need explicit receipts. The older
EMOS descriptive seasons also use verification dates and October–April; new-study
seasonal summaries must follow the registered issue-month definition consistently.

This baseline-specific preparation is needed before the new comparative
assessment; it does not require delaying the first approved Bayesian structure
screen. No archive recollection or changed baseline fit is launched in this turn.

## Finite way forward

1. **Finish one prior/protocol decision.** Choose the residual-scale construction,
   explicit family/route priors, support treatment, numerical tie tolerance,
   lead weights and finite first-job budget. Use the existing relative and cached
   seasonal comparison interfaces. The machine proposal records unresolved fields
   as null rather than pretending that example settings were accepted.
2. **Start with P0 and three lambda values.** Six registered screening origins
   require at most 18 Gaussian M-T1 fits. P1 is optional and adds 18 only after
   its three pre-1993 precipitation days are evidenced. Do not delay P0 merely
   to obtain an optional feature.
3. **Confirm serious nominees in actual AL/exAL.** At most two nominees, both
   families and all seven probabilities on the six origins give 168 constituents.
   Gaussian M-T1 rankings do not establish optimal settings in other variants.
4. **Allocate the two finalist slots honestly.** If structural alternatives remain
   unresolved, use those slots for the structures and retain pooled rules. If
   structure is resolved, use two uncertainty profiles on that one structure and
   compare pooled/seasonal cached assignments without extra fits. Do not promise
   both two structures and two profiles within a two-finalist budget.
5. **Qualify actual production inside the first approved job.** Bind the adopted
   source release, complete effective settings, numerical policy and compact
   output policy. An accepted-source metadata manifest alone is not a production
   input consumer. Measure the first 1993-history Gaussian job, then the first
   demanding exAL q.95 job at its actual candidate use; reuse successful results.
   Do not remove quantile diagnostic guards just to run a full-history command.
6. **Calibrate, freeze and assess.** Compare eligible finalists on all 21 common
   calibration origins, freeze the rule, then use the accepted 20 assessment
   origins and properly prepared baselines. Upper all-model counts remain 1,890
   for two calibration finalists and 900 for one assessment rule, before reuse.
   They are scenarios, not a queued workload or additive mandatory quotas.

No further generic convergence or source campaign is needed before that decision.
The completed component review cannot determine residual noise, choose the best
prior, establish full-model approximation accuracy or supply a production ETA.
All full-history/reference replacement fits remain subject to explicit approval.

## Reproduce the bounded work

The script reads a new immutable runtime manifest and refuses an existing results
directory. The accepted run uses one numerical-library thread, a 600-second time
limit and 3 GiB virtual-address-space limit. The manifest, per-lead CSV, summaries,
resource measurement and execution receipt are under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/calibration_prior_review_20261217_r03/`.
Earlier development attempts remain preserved; the first worker attempt stopped
at the environment wrapper, with zero model fits. The final script/code identities
are checked against the frozen manifest before accepting results.

```sh
Rscript --vanilla -e 'testthat::test_file("tests/testthat/test_calibration_prior_review.R",stop_on_failure=TRUE)'
python3 -B -m unittest discover -s tests/python -p test_calibration_protocol_proposal.py -v
python3 -B scripts/prepare_calibration_protocol_proposal.py --output /absolute/new/path/protocol.json
```

For a fresh prior review, copy the scoped manifest to a new runtime directory and
verify every code/input identity, then execute `scripts/review_calibration_priors.R`
with explicit repository and runtime paths under the same finite limits. Reusing
this result is preferable unless a scientific or numerical dependency changes.
No posterior draws, historical draw cubes, scoring results or article files were
created or modified by this review.

The separation of prior implications, computational checking and predictive
assessment follows [Bayesian Workflow](https://arxiv.org/abs/2011.01808).
Finite-quantile WIS follows [Bracher et al.](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008618).
These sources support the workflow and scoring principles, not the study-specific
prior numbers, season boundaries or a guarantee of editorial acceptance.
