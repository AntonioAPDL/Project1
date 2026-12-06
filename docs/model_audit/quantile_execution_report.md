# Quantile model audit and refit decision

> Later preparation checkpoint, 6 December 2026: opt-in structured AL/exAL driver
> integration and bounded checks are now complete. See the
> [preparation report](quantile_preparation_report.md) for the current status.
> LD-only descriptions and open implementation gates below refer to the original
> audit checkpoint; the current publication fits remain unchanged.

Audit date: 2026-12-06. Scope: AL/exAL × U-T1/M-T0/M-T1.

The bounded investigation identified and corrected implementation errors in the
multivariate state calculation, forecast source assignment, objective assembly,
random sampling and predictive synthesis. It also examined approximation error
separately from coding errors. **The current quantile publication results should
be retained as the existing reference set while a replacement campaign is
prepared. They have not been replaced by this audit.** Corrected full-history
quantile refits are recommended after the remaining mathematical choices below
are resolved. Existing fits should be archived, not deleted.

The requested structured exAL extension is documented in the
[adaptation and staged integration plan](quantile_structured_update.md) and
[candidate findings](quantile_structured_findings.md). It preserves a GIG scale
conditional and computes coupled moments by skewness quadrature. Its isolated
results are distinguished from the existing native drivers, which retain their
LD updates. The original bounded audit is checkpointed at `f3cd08b`.

The work is isolated on `audit/quantile-model-theory-20261206`, based on
`881510de5dd2d4ec56c87555116d23fd746af494`. The publication checkout, its PDF,
manifests and the fifteen corrected Gaussian results are protected. The original
local planning document remains ignored. No full-history campaign, real-data
fit, publication exporter or main-branch merge is part of this investigation.

## Stages, evidence and changes to the proposed ordering

| Stage | Completed investigation | Interpretation |
| --- | --- | --- |
| 1. Authority and isolation | Thirty model-origin rows, 210 probability slots, historical manifests/commits, per-probability overrides, 400 retained objects, package/native identities and controlled execution | Current and historical implementations are distinguished; a declared dirty commit does not identify every executed file |
| 2. Mathematical specification | One shared [derivation](quantile_theory.tex) with explicit AL/exAL and U/T0/T1 specializations, transfer timing, latent factors, scale/skewness targets, covariance rules and prediction | There is now a route-complete theory document; remaining conventions are identified explicitly |
| 3. Latent and caller calculations | All seven actual probabilities; independent density, moment, entropy, transformed-target and asymmetric source/member checks | Actual caller assignments are checked in addition to isolated function formulas |
| 4. Native state calculations | Three compiled kernels against independent dense joint-precision references; changing dimensions/covariances, lag moments, scatter, members and boundary projections | Conditional fixed-covariance correctness is separated from adaptive covariance inference |
| 5. Approximation and stopping | Frozen scale/skewness targets, independent local curvature, reduced joint posterior references, actual returned-factor residuals and effective policies | Small objective changes do not establish posterior accuracy or coherent approximate moments |
| 6. Prediction and scores | Distribution sampling, stream independence/replay, exact synthesis knots, saved objects, selected actual post driver, score/date/scale/artifact checks and a 28-day witness | Native saved-fit and independent serialization-fixture evidence remain distinct |
| 7. Integrated diagnosis | Six median policy/sample/save routes, two additional U lower-tail fits for postprocessing, three additional M-T0 policy representatives and actual-source rollback/terminal fixtures | Tiny fits exercise the implementation; capped nonmedian replays do not establish stationarity |
| 8. Impact and next work | Six-route coverage and all 210 slots mapped to source-level findings and replacement decisions | No numerical improvement to historical forecasts is asserted without rerunning them |

The ordering was refined when evidence justified it: actual caller expressions
exposed a forecast source-row error missed by function-only checks; additional
policy replays prompted independent extreme-GIG checks; and process monitoring
was extended to descendants that create their own process group. Each change
has a retained reproducer or control test. Repeated attempts and reference-harness
errors remain in the ledger instead of being silently replaced.

## Corrections and their scope

| Finding | Correction | Affected layer |
| --- | --- | --- |
| M forecast smoother used an inappropriate next-segment covariance/transition slice and incomplete residual moments | Use the first transition/covariance of the next segment; use committed smoothed means and both innovation cross terms | Both M state kernels and their forecast objective terms |
| Forecast list `j` used source-factor row `j` although the gauge occupies row 1 | Use row `j+1` in both initial state seeding and the main pseudo-data calculation | Both M structures, AL and exAL |
| M-T0 forecast GIG calls used `T` rather than the historical boundary | Index from `TT_sub` in the iteration and sampling call sites | M-T0 latent/member calculations |
| Recorded objective mixed factor tuples, omitted/undercounted forecast members/sources and used incorrect terms | Correct counts, source bounds, cross terms, entropy fields and separate native forecast contribution | U objective tuple; both M objective assemblies and potentially stopping |
| GIG log moments and entropy underflowed in U/T0; T1 used a first-order large-argument approximation | Use the supported scaled exponential integral, a direct derivative ratio and cancellation-free half-order entropy | Latent log moments, entropy and recorded objectives in all six variants; first/inverse moments are unchanged |
| Native RNG engines restarted the same sequence on every call | Advance independent function streams; reset through seed setters; expose exact checkpoint/restore; seed U native modules explicitly | Required joint draw law and reproducibility |
| Exact interior synthesis knots could remain zero | Correct the knot predicate in a private package closure; preserve installed namespace; version corrected caches as v2 | Postprocessing; candidate constituent cubes may support resynthesis |
| Legacy native compilation named another checkout absolutely | Resolve the C++ sources in the executing repository under the existing working-directory contract | Ensures later corrected runs compile the reviewed files |

Detailed paired evidence is in the [source findings](quantile_source_findings.md),
[native findings](quantile_native_findings.md), [sampling findings](quantile_sampling_findings.md),
[prediction findings](quantile_prediction_findings.md),
[mathematical findings](quantile_mathematical_findings.md),
[integrated findings](quantile_integrated_findings.md) and
[policy coverage](quantile_policy_coverage.md). The execution register also
retains the extreme-GIG baseline and corrected calculations.

## What remains unresolved

1. **AL scale factor and exported uncertainty.** The actual call reads
   `V.sigma`, whereas initialization uses `V.sig`. A rename would substitute
   variance 1 for fallback log-scale variances `1e-4` or `1e-3`. The current point
   update, a Gaussian/lognormal seed draw and the conjugate inverse-gamma factor
   are different statistical objects. Specify one consistent AL procedure before
   changing the field or launching its replacement fits. The exact augmented IG
   coordinate is derived in the theory document and is a natural candidate;
   matching its scale draws, log moments and entropy requires a deliberate change.
2. **exAL moment coherence.** The attained median fixtures have small negative
   coefficient Gram eigenvalues, approximately `-1.8e-7` to `-1.3e-7`, despite
   small latent/state/covariance-map residuals and positive local raw precision.
   This is an observed Delta-moment limitation. Investigate moments evaluated
   coherently under the chosen joint factor before describing the approximation
   as fully verified; do not compensate by tuning forecast scores.
   A separate extreme truncated-normal stress point at standardized mean `-40`
   also exposes error in M-T1's existing tail approximation: its second moment
   is `0.000625` versus `0.00124611` from normalized integration. Revisit this
   approximation with the moment calculation; its frequency and effect in
   attained or historical fits have not been established.
   The structured candidate now supplies an independently checked alternative
   for the joint scale/skewness coordinate: all seven frozen native source
   blocks have positive coefficient Gram eigenvalues under that candidate.
   This does not change the moment law consumed by the current native drivers.
3. **Transfer timing and covariance interpretation.** The implemented stacked
   transition uses previous-time covariate coefficients. Some canonical notes
   use current-time coefficients with a diagonal innovation covariance, which
   requires reconciliation. The forecast covariance iteration is a guarded
   plug-in map; its agreement at a local fixed point does not make it an exact
   inverse-Wishart variational coordinate.
4. **Full posterior accuracy.** The reduced joint references quantify a limited
   part of the approximation. In the AL examples, location variance ratios are
   about 0.38–0.42 while predictive CDF discrepancies are about 0.011–0.015.
   These do not validate the full dynamic posterior, general interval coverage
   or every historical guard/fallback configuration. No full dynamic MCMC
   comparison was performed.

The AL local consistency gates pass under the declared point-update map. The
exAL gates remain inconclusive because of the coefficient-coherence condition.
Neither result resolves the AL factor-definition question or supplies a general
predictive calibration guarantee.

## Refit decision and next sequence

1. Settle the AL factor definition and transfer convention. For exAL, use the
   structured coordinate as the leading candidate and complete its stated
   factor-lifecycle, objective, save/reload and conditional-draw gates before
   any production replacement. Then run isolated dynamic integration checks;
   update their mathematical-to-code correspondence and rerun affected small
   references. Keep these decisions separate from forecast-based tuning.
2. Freeze corrected sources, compiler/package identities, effective per-probability
   configurations and origin-specific prepared input manifests. For a subsequent
   production campaign, use the full historical period already specified for
   those inputs and verify matching rows, covariates, scales and cutoff dates.
   The 2010-to-cutoff restriction applies to optional diagnostic real-data fits;
   none was needed or run here.
3. Run a controlled production-size pilot before estimating campaign time and
   concurrency. Require valid factors, recorded guard outcomes, appropriate
   stopping evidence and reproducible draws. A timeout or iteration cap is not
   convergence. Resolve unexplained warnings before expanding.
4. Prefer a consistent replacement set for all six quantile variants at five
   origins and seven probabilities: **30 model-origin rows / 210 constituents**.
   The proven M inference errors affect four variants; objective/stopping and
   sampling corrections also affect U. Exact historical numerical impact remains
   uncertain where runtime source identity is incomplete.
5. Write new run roots and manifests. Preserve the current quantile reference and
   corrected Gaussian set. Regenerate quantile draws, synthesis, scores, figures
   and tables from the verified replacement set, then compare paired results and
   update the manuscript in a separate integration step.

All thirty retained roots contain candidate seven-constituent predictive cubes.
That is useful for a synthesis-only comparison after verifying source order,
probabilities and dates. It does not supply missing fitted factors, repair an
inference error, or establish that fresh independent factor draws can be generated
from those cubes. No current fit or cache has been deleted.

## Reproduction and records

The external evidence root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01`.
Its immutable initial manifest, source archives, command logs, source/input
fingerprints, attempts and protected-file checks identify exactly what ran.
The [consolidated registers](quantile_execution/) include experiment, test,
equation/code, findings, model, slot and six-route coverage tables. Counts across all
attempts include baseline failures and retries and must not be described as
unique current-code certification counts.

From this checkout, inspect or execute the corrected bounded study in a fresh
external directory:

```sh
python3 scripts/execute_quantile_model_audit.py --output /absolute/new/quantile_audit
python3 scripts/execute_quantile_model_audit.py --output /absolute/new/quantile_audit --execute
```

The first command displays the plan without creating that output. The second
runs corrected checks through the serial supervisor; it does not regenerate
historical baseline attempts. Defaults enforce 45 minutes for components,
30 minutes for integration, 4 GiB combined process-tree RSS, 8 GiB address space
per process, one numerical thread, fresh output paths and 20 GiB free disk.
The supervisor identifies descendants by PID and process start time, including
new sessions and adopted orphans; unrelated jobs are excluded from termination.
Known unresolved AL variance arguments remain explicit. Unexpected failures,
missing outputs or unclassified incomplete prerequisite checks stop dependent work.

The single-command orchestrator's dry plan is checked against the individually
executed harnesses; the entire study was not repeated merely to test its wrapper.
Standalone theory typesetting and selected regression tests are also recorded.

## Final recorded evidence

The original audit closeout contains 97 attempts, including intentional before-correction failures
and retained incomplete attempts. Its charged execution is 37.11 minutes: 15.44 for
components and 21.67 for integration, within the respective 45/30-minute limits.
All attempts preserve the protected publication hashes. Final stage evidence is
selected by latest receipt and verified against its recorded artifact hash;
missing or altered newer evidence cannot fall back to an older passing attempt.

| Selected evidence | Outcome |
| --- | --- |
| Supervisor and reporting controls | 12 and 10 passes |
| Source contracts | 12 passes; three unresolved variance-argument failures, retained explicitly |
| Policy/source attribution contracts | 217 passes |
| Corrected native state kernels | U 8, M-T0 23, M-T1 23 passes against independent fixed-W references |
| Asymmetric forecast source callers | 56 passes after 56 baseline failures |
| Native sampling | 49 passes |
| Extreme GIG reference | 100 passes after 24 baseline failures |
| Basic / frozen-coordinate / reduced-joint mathematics | 106 / 64 / 1 passes, with 3 / 5 / 5 separate approximation measurements |
| Actual median fit/sample/save | All six routes pass; returned-factor gates pass for AL and remain inconclusive for exAL coherence |
| Selected post driver | Six route witnesses and a 28-day witness pass with their distinct native/serialization scopes |
| Selected regressions | 67 test blocks, 402 expectations pass |
| Standalone theory PDF | Two-pass build succeeds; no undefined references or overfull boxes |

The [current-evidence table](quantile_execution/current_evidence.csv) gives the
individual receipts. It is separate from the all-attempt test matrix. Incomplete
early extraction, fixture, CLI and source-drift attempts remain visible and are
superseded by identified successful replays; intentional failing baseline
reproducers are not reclassified as successful runs. No production-size fits
or article changes were made to reach this closeout.

The subsequent structured-candidate attempts continue the same cumulative
resource ledger without resetting its budget. Their current receipts and
measured comparisons appear in the consolidated registers and companion
findings. They add no native fits or publication replacement results.

The combined closeout has **104 terminal attempts and 40.16 charged minutes**
(18.49 component minutes; 21.67 integration minutes). The final preservation,
source, evidence, budget, reproduction-plan and process checks record 27 passes
in the external `structured_closeout_validation.json`. Both mathematical
documents compile without undefined references or overfull boxes. The structured
candidate's 53/17/7 passing suite rows and seven frozen-block measurements are
reported separately from the legacy-driver checks and historical baseline
failures. The main checkout and article remain at their original commits.
