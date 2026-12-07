# Quantile preparation: implementation, evidence and approval boundary

Completed 6 December 2026 on `audit/quantile-model-theory-20261206`, in
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/quantile_audit_20261206`.
The numerical implementation and preparation sources are committed at
`8b5a4c2aa986cd1d9b48d8cf5f744897686aeed4`. This completes the bounded
[preparation plan](quantile_preparation_plan.md). **No full-history fit, including
a pilot, has been started. No reference result has been replaced.**

## What was implemented

| Stage | Completed work | Scope of the result |
| --- | --- | --- |
| Mathematical components | Stable positive-truncated-normal moments and entropy; original-v AL inverse-gamma coordinate; structured exAL scale–skewness factor; normalized priors, coupled moments, entropy and conditional draws | Component correctness on independent deterministic and Monte Carlo references; not full dynamic posterior validation |
| Native integration | Explicit opt-in in U-T1, M-T0 and M-T1, for AL and exAL; complete initialization, actual coordinate commits, latent parameter retention, sampling and save/reload | All six variants exercised at probabilities 0.05, 0.50 and 0.95 on 48 historical synthetic observations |
| Published package comparison | Pinned CRAN source inspection plus separately compiled distribution routines in a private environment | Identifies useful mathematics and measured API limitations without installing or upgrading a package |
| Input and specification preparation | Current authority, origin-specific input identities, dependency/source snapshots, historical settings and 210 separately approval-pending records | Read-only preparation; production parameters remain unchosen |
| Closeout | Independent saved-output algebra, driver refusal/overwrite checks, focused regressions, process/reporting controls and reproducible bounded orchestration | All selected final gates pass; superseded attempts remain recorded |

The detailed mathematics are in the [original derivation](quantile_theory.tex),
[structured adaptation](quantile_structured_update.md),
[factor-engine contract](quantile_factor_engine.md),
[stable-moment findings](quantile_stable_moments.md), and
[parameter semantics](quantile_parameter_semantics.md). Earlier reports retain
their checkpoint-specific findings and link here for the subsequent integration.

### Statistical and computational contracts

The AL coordinate uses the original-v augmentation: its inverse-gamma shape is
`a0 + 3N/2`, with the corresponding residual/latent contribution in the scale.
It does not borrow a shape formula from a differently augmented model. Its
moments, normalized log-prior expectation, entropy and draws come from that same
factor; the AL point mass at zero skewness has no continuous skewness entropy or
unused continuous skewness-prior contribution.

For exAL, the implemented factor is `q(gamma) q(sigma | gamma)`. A common positive
quadrature representation supplies the coupled consumer moments and joint
continuous entropy. Skewness sampling uses that nodal approximation; scale
sampling conditional on a selected node targets its GIG law by rejection in log
scale, with the exact IG boundary handled separately. This is not a Gaussian or
lognormal substitute and is not a claim that the full posterior is exact.

The stable truncated-normal implementation treats extreme negative standardized
means without the cancellation of the earlier raw-second-moment approximation.
The integration tests retain asymmetric source/member blocks. Their actual
coordinate counts are 48 for U and 48, 84, 64 for the three M sources: each member
and lead enters its source exactly once, while the fixed prior is added once.

Initialization creates a complete arbitrary factor with update count zero.
“History-only” in its metadata means historical rows enter its direct sufficient
statistics, with zero directly included future-member rows. It does not assert
strict information independence: under the optional state-freezing preparation,
historical state moments may already reflect joint smoothing. Initialization is
not counted as an ordinary update; exported sampling requires an actual update.

A commit retains the full factor and all consumed moments together. Holds and
rollback preserve complete factors; summary-only blending is unsupported. Sampling
uses the recorded loop-exit factor and saved latent parameters, without an
unrecorded terminal coordinate refresh. The saved object retains factor, prior,
statistics and commit identities, original prior support, requested/integrated
support, support adjustments, numerical diagnostics and sampled-factor identity.
The old numerical path remains the default; the new path requires
`QUANTILE_SCALE_FACTOR_MODE=structured_ig` and a verified synthetic-only scope.

## Selected final evidence

The external evidence root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_preparation_20261206_r01`.
Paths below are relative to that root. Counts refer to the selected checks, not
sums over repeated attempts or independent posterior-validation experiments.

| Evidence | Selected result | Location |
| --- | --- | --- |
| Stable moments | 54 pass | `stable_moments_qualified/stable_moments_summary.json` |
| Complete factor engine | 16 pass | `factor_engine_qualified/factor_engine_summary.json` |
| Native integrations | 18 cases × 7 pass; no warnings | `integration/{U,drop,keep}_{al,exal}_p{05,50,95}_qualified/evidence.json` |
| Independent retained-output algebra | 90 pass; 72 consumed files hashed and unchanged | `independent_output_checks_qualified/evidence.json` |
| Synthetic input restrictions and complete-factor overwrite detection | 10 pass | `driver_contracts/evidence.json` |
| Focused R regressions | 78 blocks, 471 expectations; no failures, skips or warnings | `regressions_corrected/regression_summary.json` |
| Python preparation/controller contracts | 20 pass | `attempts/0041_preparation_contracts_final/command.log` |
| Process-tree supervisor controls | 12 pass | `runner_controls_qualified/runner_contracts.json` |
| Evidence/reporting controls | 10 pass | `reporting_controls_qualified/reporting_contracts.json` |
| Published distribution routines | 44 pass, 3 measured limitations | `cran_distributions/evidence.json` |
| Preparation inventory and verification | 210 unique approval-pending slots; 53 selected source files, clean source snapshot | `preparation/preparation_manifest.json`, `source_identity.json`; attempts 0042–0043 |

The synthetic integrations use 48 historical rows, at most four iterations and
64 draws. The two member blocks have horizons 12 and 8, with 3 and 2 members.
These are deliberately capped smoke tests. They establish actual factor
consumption, algebra and serialization on these fixtures, not convergence,
calibration or superior forecast scores. Frozen-component mathematical checks
span all seven article probabilities; native integrations span three
representative probabilities, not all 42 family/probability combinations.

The independent output checks reconstruct source counts, necessary coupled-moment
Gram inequalities, state-loading first/raw-second moments and historical marginal
covariance positivity from the retained outputs. They also verify loop-exit draw
identity. The numerical engine checks include original-v kernels, prior
normalization under wide supports, lifecycle/overwrite controls, the frozen-factor
objective identity, AL-IG and conditional GIG draws. These are distinct layers of
evidence and do not replace a full posterior comparison.

### Retained unsuccessful attempts and source identities

One early M smoke attempt completed its tiny calculation but its adapter missed
the native saved-object capture; its evidence was inconclusive. The adapter now
captures both native save paths, and all 18 selected integrations were repeated
successfully after that correction. Earlier U attempts precede complete
initialization and sampling-identity instrumentation and are superseded.

The first expanded regression run found three outdated mode-label expectations
in `test_univar_featurecov_design_contract.R`. Git history traced the existing
`_sd` suffix to commit `9e118563`, predating this audit. The helper's scaling
behavior was preserved. The expectations were updated and explicit checks added
that future values use the historical SD without centering. The corrected suite
passes. The earlier failure and command logs remain in the ledger.

All 18 selected native receipts match the final scientific R/C++ source bytes.
The supervisor later changed only its dependency inventory for the new checks;
its final version has separate control evidence. Its archived earlier bytes are
retained rather than presented as identical to the final controller. Each
attempt records command, environment allowlist, source/input identities, output
hash where applicable, resource samples and descendant cleanup. The independent
checker additionally records every RDS/adapter manifest it consumes.

## CRAN decision

The reviewed release is `exdqlm 1.1.2`; the official archive SHA256 is
`de2de1021b0160ff13ce8ec3aa09fec47274d95f9737da125a718ffc313a49b9`.
See the [source comparison and official links](quantile_replacement_preparation.md).
It contains an actual structured scale–skewness driver path, useful as a reference,
but its transfer wrapper does not implement this article's multisource/member
likelihood.

Independent moderate density/CDF and draw checks passed. Measured limitations
remain in valid log-probability handling, the fixed quantile inversion bracket
and ordinary-density underflow before taking a log. Its local gamma-grid and
Bessel safeguards also differ from the locally checked implementation. Therefore
this work uses the pinned package as a comparison, retains the separately
checked numerical components and existing private synthesis correction, and does
not upgrade the installed analysis environment.

## Preservation, monitoring and reproduction

All 43 top-level attempts are terminal: 42 processes completed and one regression
process failed before the documented test correction. Completed processes can
still have inconclusive scientific evidence; only the selected gates above are
reported as passing. All attempts preserved their source hashes while running
and the protected article/manifest hashes. No owned descendants remain.
Recorded charges total 25.40 minutes: 5.46 component/control minutes and 19.95
integration minutes, within the respective 45/30-minute budgets. Peak sampled
combined owned RSS was 2,380 MiB, below the 4 GiB cap. Numerical jobs ran serially
with one numerical thread. These timings are not full-data runtime estimates.

The article checkout stays at `3ca87006fd8b31b4f98fa03fbd5794e46537c99d`; the main
workflow checkout and its pre-existing local changes are preserved. Current
manifests retain 15 corrected Gaussian and 30 quantile model-origin rows. No fit,
cache, installed package, article text, table or figure was deleted or replaced.
The preparation tool rehashes selected sources, inputs, small authority proofs,
score/configuration summaries and package files; it reuses the existing
Gaussian full-fit archive proof instead of rereading all heavy fits.

For a fresh bounded reproduction, inspect the default dry plan first:

```bash
python3 scripts/execute_quantile_preparation_checks.py \
  --output /absolute/new/external/quantile_preparation \
  --cran-tarball /absolute/path/exdqlm_1.1.2.tar.gz
```

Adding `--execute` runs only the declared bounded synthetic/checking sequence,
including fresh preparation/verification. It refuses existing/protected outputs
and has no full-data, approval or promotion option. A failed child, changed
controller or failed preservation check stops dependent work and leaves a durable
failure record. Mocked refusal/failure tests start no R/model process. The current
campaign's dry plan is retained as `reproduction_plan.json`; it was inspected
without launching a second campaign. Individual commands are retained in attempt
receipts and the campaign's execution scripts. The final machine-readable
summary is `closeout.json`.

## Decisions before any full-data execution

The [pending specification](../../config/quantile_replacement_preparation.json)
records 14 unresolved choices: method adoption, AL factor, transfer persistence,
state discounts, forecast discount multipliers, prior `c`, statistical `epsilon`,
features, scaling, climate component, scale/skewness priors, initialization,
transfer timing and forecast covariance convention. No production values were
selected from these synthetic checks. High discounts can limit evolution; they
cannot guarantee good forecasts.

The preparation inventory rechecks 315 existing input files and scans 45 daily
historical CSVs against the retained constructor-equivalence proof. Histories
start 29 May 1987 and stop at the respective five origins; later fits must match
these origin-specific input and scale contracts. This is a metadata scan, not a
fit or a newly estimated preprocessing procedure.

The pending validation protocol leaves development origins, grouped candidate
profiles, primary score/response scale and selection rule undecided. Optional
real-data diagnostic fits would use 2010-to-origin subsets, ending no later than
25 December 2022. Separate final comparison periods, both 8/28-day summaries and
all seven quantiles for finalists are specified. The study itself has not run;
full-history confirmation, including a pilot, requires explicit approval.

Before execution: discuss and freeze these choices, cost the proposed study,
review its exact commands/inputs, and obtain approval for the full-data runs
covered by that plan. New run directories must preserve the current references.
Subsequent verified fits would then feed draws, synthesis, scores and article
updates as a separate step. The subsequent user instruction below expands the
eventual campaign to every model, including all Gaussian variants.

The main retained scientific limits are the overall mean-field approximation,
nodal gamma quadrature, guarded plug-in covariance map, lagged transfer convention
and lack of full dynamic posterior calibration evidence. Native historical state
draws are time marginals rather than coherent joint paths. U's fitted-latent-s
replicated responses differ from postprocessing's fresh-auxiliary exAL draws;
those targets must remain distinguished. None of these limitations is removed
by the successful implementation checks.

## Subsequent user instruction: rerun every model after selection

After the final inputs, lambda, discounts, c, epsilon and other applicable
settings are agreed, the future approved campaign must rerun **all nine model
variants**, including the three Gaussian variants. At the present five origins,
this means 15 Gaussian fits plus 30 quantile model-origin cases (210 quantile
constituents). The existing corrected Gaussian fits remain current references
until the replacement campaign is verified; they are not exempt from that rerun.

The user will first specify how the inputs and parameters are to be selected.
No selection method, candidate values or study is chosen or executed by this
amendment. Parameter applicability and any common versus model-specific values
will be explicit in the eventual protocol. The [updated plan](quantile_preparation_plan.md)
sets the order: user selection instructions, protocol, frozen inputs/settings,
complete all-model inventory, explicit full-data approval, reruns and verified
result integration.

The completed preparation bundle remains an unchanged historical quantile-only
inventory. It does not yet list future Gaussian jobs and does not grant approval
for any new fit. This report amendment changes the future scope, not the completed
checks or current reference results.

## Subsequent user instruction: optimization before selection

The [all-model optimization plan](all_model_optimization_plan.md) adds a pre-stage
before the selection procedure and eventual approved reruns. It requires measured
costs, unchanged statistical/numerical contracts, independent equivalence checks
and preservation of the current artifacts. Its static investigation identifies
candidates; it does not establish measured speedups or implement changes. No new
model fit, benchmark or parameter-selection study was run for this amendment.
