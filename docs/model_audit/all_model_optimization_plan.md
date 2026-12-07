# Optimization before parameter selection and all-model refitting

Status: planning only, requested 6 December 2026. No optimization, profiling,
benchmark, numerical test or fit is executed by this document. The inspection
baseline is `0fbab69` on `audit/quantile-model-theory-20261206`; its numerical
preparation sources are checkpointed at `8b5a4c2`. Future implementation must
freeze the actual source bytes again before comparison.

The agreed sequence is now **optimization and equivalence qualification →
user-defined selection procedure → selected input/parameter specifications →
explicit full-data approval → rerun all nine variants → verified result
integration**. The user will supply the selection procedure. Optimization does
not choose inputs, lambda, discounts, c, epsilon, covariates or a new inference
method. Every full-data fit, including a pilot or confirmation, still requires
explicit user approval.

## 1. Scope and comparison baselines

Cover N-U-T1, N-M-T0, N-M-T1, AL-U-T1, AL-M-T0, AL-M-T1, exAL-U-T1,
exAL-M-T0 and exAL-M-T1. Examine construction, fitting, draws, synthesis, scoring,
serialization and launch overhead, rather than optimizing only a convenient
isolated function. At the five current origins the later campaign comprises
15 Gaussian fits and 30 quantile model-origin cases, the latter containing 210
probability-specific constituents. Gaussian fits supply all reported quantiles
without seven separate fits.

Use the corrected Gaussian implementations and corrected quantile code as the
algorithmic references. Retained published fit files are protected artifacts,
not numerical oracles for reproducing previously corrected code. Keep separate
baseline identities for the legacy LD and opt-in `structured_ig` quantile paths.
An optimized structured factor must be compared with the same structured factor,
not judged equivalent to a different LD approximation. Method adoption remains
a later decision. Give structured preparation priority; preserve the default
legacy path and its compatibility checks, and optimize its inner calculations
only if it remains required and the measured saving justifies the work.

The active Gaussian multivariate path is `scripts/run_ndlm_main.R` →
`ndlm_main/05_fitloop.R` → `ndlm_main/08_vb_cavi_exact.R`. The univariate path is
`scripts/run_ndlm_univar.R` → `ndlm_univar/05_fitloop.R` →
`ndlm_univar/03_filter_forecast_fit.R`. The large older multivariate functions in
`03_vb_updates.R` are not the active CAVI fit. Quantile native routes are the
three monoliths and their selected C++ kernels, with the structured hooks listed
in the [preparation report](quantile_preparation_report.md). Confirm dispatch
from `R/unified/stages/stage_fit.R` for every benchmark; do not infer active code
from a filename or an old timing script.

### What existing timings establish

The [Gaussian closeout](full_history_refit_closeout/closeout.md) records
30.28–71.42 fitting minutes for the multivariate cases, versus 1.40–1.45 minutes
for the univariate closed-form cases. These are prior whole-fit measurements,
with different iteration counts and configurations. They justify examining the
multivariate sweep, but do not identify a measured kernel bottleneck or predict
performance under the future specification. The quantile preparation's capped
48-row integrations also include startup, compilation and instrumentation; they
are not production timing estimates.

**Every candidate below is a static code finding with an unmeasured performance
benefit. Profiling determines which candidates are worth implementing.**

## 2. Concrete candidates from the current source inspection

Line references are to the inspection baseline. Priorities are provisional:
P1 means first to measure, P2 requires a demonstrated contribution, P3 is deferred
unless the earlier changes leave an important cost.

| Candidate | Evidence | Proposed change and equivalence condition |
| --- | --- | --- |
| P1: fixed Gaussian sequence construction | `ndlm_main/08_vb_cavi_exact.R:227–332` rebuilds observations, loadings, source/member layout and lists each sweep | Separate immutable layout from changing precision/Q values; preserve ordering, ragged dimensions and every member contribution |
| P1: unused Gaussian intermediate arrays | `08_vb_cavi_exact.R:100–158` retains historical filtered arrays; `ndlm_kalman_backend.cpp:471–489` wraps predicted/filtered arrays each sweep | Optional internal reduced output: retain identical recursions, lag covariances and stabilization; preserve full default API and complete final refreshed outputs |
| P1: repeated Gaussian residual calculations | `08_vb_cavi_exact.R:382–448` computes sigma residual/count statistics and repeats observation terms for the objective | Reuse statistics only from the identical state/precision tuple; do not reuse pre-update statistics in a later phase |
| P1: unchanged quantile statistics revalidated per node | `quantile_structured_candidate.R:119` calls validation, including PSD algebra, although `qsc_update():389` validated the same tuple | Public checked wrapper plus a private evaluator for that validated immutable tuple; invalid input and mutation checks must remain effective |
| P1: fixed quantile context | Candidate `:100–104,342–349`; engine prior construction; hook support calculation | Reuse support roots, quadrature rules and normalized fixed priors with exact keys; keep original prior support distinct from integration support |
| P2: conditional integral work | Candidate `:214–244,268,322` computes centered moments for mass probes, but tilted entropy errors also feed the active error/convergence gate at `:334,491–495` | Reuse work only while preserving that conservative decision. A mass-only path that drops those error contributions is a changed numerical method, not an equivalent optimization |
| P1: quadrature allocation | Candidate `:426–447` creates a data frame at each node, then binds rows | Typed preallocated columns with identical node order, fields, classes, weights, diagnostics and reduction order; refinement rules are not assumed nested |
| P1: duplicate native decomposition | `DISC_kalman_synth.cpp:381–382,410–411`, keep analogues near `:451,480`, separately calculate inverse and inverse square root | Share the same sanitized SVD and derive both existing outputs with the same cutoffs/fallbacks; do not merge a differently regularized log-determinant calculation |
| P1: repeated terminal anchor projection | Drop monolith `:3724–3727`, keep `:5764–5767`, inside lead loops | Hoist only within the same current-state epoch and projected segment dimension; invalidate on state change, rollback or segment change |
| P1/P2: fixed sampler setup | `sampling_exal.cpp:193–228,262–264,394–395,445–446` repeats parameter functions/setup inside draw/time loops | Reuse deterministic setup at its correct source/draw/latent-coordinate scope; retain rejection decisions, traversal and random stream consumption |
| P2: repeated factor hashing | `quantile_factor_engine.R:6–18,196–227,360–361` and hook assertions traverse whole payloads | Measure first; remove only redundant checks within a trusted transition. A factor-ID-only cache would miss payload mutation and is unacceptable |
| P2: history-to-native copying and objective arrays | Monolith state/pseudodata assembly and objective sections | Reuse immutable loading matrices and response squares; preallocate buffers, then consider smaller native inputs/returned projections. Preserve actual source/member indexing and all saved shapes |
| P2: growing traces and repeated input reads | Monolith `cbind` traces; `shared_input_helpers.R:1–18`, `disc_w/02_io_loaders.R:41–78` | Preallocate/trim traces exactly; cache read-only parsing/transforms by complete origin/input/recipe identity, never by path or origin alone |
| P2: build and output overhead | Driver `sourceCpp` calls; `40_figures.R:4901–5058,5216–5222` save/read cycles; native bundle packers | Separate build time, retain a correctly keyed external build cache, and avoid redundant deserialization while still writing required artifacts and testing reload |
| P2/P3: linear algebra and language boundary | Gaussian native observation updates; R adaptive-history pass; stable TN recurrence | Reuse matrix products or port the same recurrence only after profiling. Keep operation order/regularization where required; verify against independent references |
| P3: legacy LD target/derivative work | Monolith optimizer targets and Delta summaries repeatedly scan rows/evaluate functions | Use frozen sufficient statistics/shared evaluations only if LD remains needed; compare target, gradient, curvature, optimizer/guard decisions and all returned moments |

Full paths for short names above are under `R/unified/families/ndlm_main/`,
`R/model_audit/`, or the repository root. No automatic broad rewrite or merger
of the three quantile monoliths is proposed. Small shared helpers can follow a
measured need; large structural refactoring would enlarge the verification burden.

### Operations that look redundant but may change the calculation

- Gaussian covariance stabilizers add jitter and are not idempotent. Repeated
  calls or sequential member assimilation cannot simply be removed or replaced
  by one averaged observation.
- The quantile inverse/SVD and log-determinant helpers use different effective
  regularizations. Sharing their result without reconciling those definitions
  changes the algorithm.
- Adaptive historical covariance depends on current variance factors. It cannot
  be cached across changing sweeps as a fixed input.
- A held scale factor's sufficient statistics need not describe the current full
  objective, because other factors may have changed. Factor reuse and objective
  reuse have different keys.
- Sharing immutable mathematical work must still create the correct new source,
  iteration, commit and update-count provenance; equal moments do not imply the
  same lifecycle event.
- Reusing an adapted rejection envelope or regrouping random calls can change
  subsequent random-number consumption. Deterministic setup reuse is a different
  proposal from a new sampler.
- Shifted-order centered GIG calculations return log/entropy error contributions
  used by the outer acceptance gate. Their apparent extra work cannot be removed
  just because the moment ratio uses only mass. Keep the existing calculation
  unless the same conservative error/convergence decision can be preserved;
  changing that gate requires a separately versioned numerical-method proposal.

## 3. Equivalence contract, fixed before optimization

Use two implementations plus the existing independent references. Agreement
between two implementations alone does not establish correctness. The known
approximation limits in the preparation report remain unchanged.

| Layer | Required agreement |
| --- | --- |
| Input and structure | Exact dates, order, units/scales, selected columns, missing-value policy, source/member counts, dimensions, loadings and parameter applicability |
| Pure reuse/allocation/I/O | Exact logical/content agreement including names, types, attributes and NA/Inf behavior; byte identity where serialization format is unchanged, otherwise exact deserialized content |
| Deterministic numerical algebra | Preserve established test tolerances; report componentwise absolute and relative errors, normalized solve residuals and conditioning. No tolerance relaxation merely to accept an optimization |
| Quantile factors | All seven sufficient statistics, every consumed moment, entropy, normalized prior expectations, support, branch masses and integral diagnostics; retain proper AL-IG and exAL conditional-GIG contracts |
| State calculation | Means, covariances, lag covariances, member projections, expected SSE/scatter, forecast boundary maps and final returned-state refresh |
| Iteration/policy | Same update ordering, holds, rollback, guard/fallback classifications, convergence criteria and normally the same stopping decisions; a changed decision near a threshold is investigated, not silently accepted |
| Sampling | Same seeds, before/after R and native RNG states, call counters and traversal. For unchanged draw algorithms require identical random variates and numerically equivalent transformed draws |
| Prediction and outputs | Same predictive target, gauge loading, variance contribution, synthesis knots/rearrangement, quantile convention, scores, row order, save/reload schema and required artifacts |

For a newly introduced algebraic comparison without a stricter established gate,
propose `abs(error) <= 1e-10 + 1e-8 * max(abs(reference),abs(candidate))` on
well-conditioned double-precision fixtures. Set final tolerances per quantity
before looking at candidate results. Retain existing independent Gaussian and
integral-reference tolerances where applicable; assess near-zero, tail/log-scale,
large-magnitude and ill-conditioned cases separately. Small error in means alone
is not an acceptance gate. A PSD/Gram check is necessary coherence evidence, not
full posterior accuracy.

Source/file hashes, execution timings and explicitly versioned provenance can
legitimately differ between baseline and candidate. Classify these fields before
comparison, retain both records, and compare their scientific payloads and
corresponding lifecycle relationships. Require factor/commit/draw identities to
be internally consistent within each run; do not force hashes to match across
source versions or numerically equivalent floating-point payloads.

A deliberate change to random-number consumption is outside the default
optimization contract. If a worthwhile candidate requires it, present a separate
proposal with exact target-law justification, independent moment/CDF/cross-moment
checks using Monte Carlo uncertainty, stream independence/replay tests and the
resulting reproducibility implications. Distributional similarity alone cannot
silently replace the fixed-stream comparison.

Excluded speedups: lower precision/fast-math, changed priors/supports, lower
quadrature accuracy, removal of numerical crosschecks, looser tolerances, fewer
iterations/draws, different update/hold frequencies, new small-parameter
approximations, changed covariance jitter/floors, or a different statistical
model. Any such proposal needs separate scientific review.

## 4. Stages, deliverables and gates

### Stage O0 — Freeze and qualify the benchmark infrastructure

Freeze corrected sources, current method selectors, diagnostic constants,
R/package/compiler/library identities, compile flags, BLAS, hardware/thread
settings, fixture hashes, state/member layouts, R/native RNG checkpoints and
protected article/reference identities. Use separate baseline and candidate
source snapshots and fresh external output directories; no source edits while a
measured child is running. Do not alter unrelated jobs or overwrite old evidence.

Reuse the process-tree, timeout, memory and cumulative-budget controls in
`scripts/run_quantile_model_audit.py`, but extend its scope before all-model use:
its current inventory is primarily quantile-specific, and its environment scrub
and receipt allowlist omit `NDLM_*`. Explicitly inventory both Gaussian family
directories/backends and remove/record inherited Gaussian settings. Retain exact
commands and every consumed input hash, including directory-contained RDS inputs.
Add focused refusal/failure tests for these extensions before numerical work.

Do not execute `repro/run_stage4_timing.sh` unchanged: it copies a February
baseline `.RData` into the repository and invokes an old fitting entrypoint.
`benchmark_test.R` allocates 10,000-square matrices and is not a representative
model benchmark. Neither is a suitable default or equivalence oracle.

**Gate:** a dry plan identifies all nine active routes, has no full-data command,
protects existing artifacts, and refuses inherited/unrecorded settings and stale
or changed evidence.

### Stage O1 — Measure the current implementation before editing it

Instrument setup/read/transform, compilation, state filtering/smoothing,
variance/scale-skewness/latent updates, objective/diagnostics, hashing, sampling,
synthesis, scoring and writing separately. Reuse
`R/environmetrics/00_setup.R` timers/Rprof helpers where suitable; Gaussian fitting
needs explicit instrumentation because the postprocessing helpers are not
currently sourced by its fitting runners. R sampling profiles cannot attribute
all native internal work: use explicit native phase/call counters or isolated
kernel timings where necessary.

Record wall/CPU time, allocation/copy counts where observable, peak combined
owned RSS, disk bytes, quadrature evaluations/refinements, decomposition counts,
guard/fallback counts and rejection proposals per accepted draw. A separate
profiling run identifies costs; profiler-disabled runs establish speed. Avoid
summing overlapping inclusive sections as if they were disjoint.

Report fresh compilation separately from warmed native execution and from input
reading. Do not clear shared system caches. Record uncontrolled system load and
cache conditions. First verify profiling enabled/disabled yields the same
scientific result and RNG state.

**Deliverable:** a measured cost table per route/method and a ranked candidate
register with expected scope, risk, independent check, estimated effort and
prospective campaign saving. No hotspot is declared from static inspection alone.

### Stage O2 — Implement only measured deterministic reuse/allocation changes

Start with immutable layout/context, checked inner evaluators, quadrature output
preallocation, reduced intermediate Gaussian output, trace buffers and duplicated
work inside a single sweep. Implement one change per reviewable commit; benchmark
it against the preceding qualified version. Keep the old public APIs and final
saved outputs until compatibility is independently demonstrated.

Cache invalidation must be explicit. Fixed context keys include exact input
content/date window, feature/scaling recipe and transform parameters, model/route,
p0, priors, original/integration supports, controls and implementation identity.
Frozen-coordinate work additionally keys every sufficient statistic. Current
state/objective work keys its factor tuple, phase and state epoch. Native build
keys cover source/include dependencies, flags, compiler, R/Rcpp/library versions
and ABI. Never round floating-point keys or let changed c/epsilon/discounts reuse
an earlier factor. Test changed-input/parameter/support/version invalidation and
payload-mutation detection, not just cache hits.

**Gate:** each change passes affected mathematical, lifecycle and input/output
checks before any timing result is accepted. Keep neutral/failed attempts and
revert changes that add risk without useful benefit.

### Stage O3 — Consider larger algebra/native/sampling changes only if needed

After O2, measure the remaining costs again. Consider shared exact SVDs, reused
rank-one products, the same adaptive-history/TN recursion in C++, reduced
R/native transfer or deterministic sampler setup. Preserve covariance
regularization, chronological/member order and fallback behavior. A compiled
rewrite is not presumed faster and requires both local and route-level checks.

Do not parallelize time recursions or coordinate updates. Potential independent
fit concurrency comes later, after measured per-process memory and deterministic
stream allocation are known; it is separate from numerical kernel speed. Keep
single-thread execution as the equivalence reference.

**Gate:** accepted changes improve a measured cost and pass independent
well-conditioned, non-diagonal, ragged and boundary/near-floor cases. Changed
RNG consumption or altered numerical methods go to a separate proposal.

### Stage O4 — Actual-route verification and downstream compatibility

Run the bounded matrix below through actual drivers, rather than only extracted
functions. Compare fixed-sweep state/factor trajectories and full saved results.
Use a separate small convergence-enabled case to check stopping behavior where
feasible; capped smoke runs are explicitly not convergence evidence. Verify
holds, rollback, initialization/update counts, sampled-factor identity and final
state refresh. Confirm compilation uses the selected current sources.

Apply independent saved-output algebra, forecast/scale/gauge-projection tests,
synthesis and score contracts, RNG replay/advance checks and reload tests. Reuse
current tests; add new tests only for new contracts or previously uncovered risks.
Plots may help diagnose differences but are not numerical acceptance criteria.

**Gate:** no unexplained failure, warning, skipped required case or preservation
change. Missing evidence remains inconclusive and prevents promotion.

### Stage O5 — Optional real-data subset confirmation

Only if synthetic/component evidence leaves a relevant question, prepare one
matched diagnostic window from **1 January 2010 through 25 December 2022**, or a
specified earlier origin. Rebuild the same origin-specific inputs, feature
boundaries and initialization for baseline and candidate; do not import fitted
states from outside the subset. Use an explicitly capped diagnostic workload
and cost it first. Do not turn this into parameter selection or claim a capped
fit establishes convergence or forecast quality.

This optional subset check is not required by default. No full 1987-to-origin
fit, production pilot or reference replacement is included in optimization-stage
authorization. Any such full-data work requires explicit approval.

### Stage O6 — Freeze qualified optimizations and hand off to selection

Run final affected regressions once after the accepted changes, verify reference
preservation and archive source/configuration identities and exact reproduction
commands. Prepare a new version of the metadata bundle against the optimized
sources; preserve the old bundle as a historical checkpoint. Source changes
intentionally invalidate its old source-byte assertions and must not be hidden
by rewriting that evidence.

Document accepted/rejected/deferred changes with measured runtime/memory effects,
maximum numerical discrepancies, unsupported cases and residual uncertainty.
Then return to the user's selection instructions. Optimization readiness does
not pick settings, adopt a different approximation or authorize production.
After specifications and explicit full-data approval, rerun **all nine models**,
including every Gaussian variant, in new roots before result integration.

## 5. Economical benchmark and test matrix

Use deterministic synthetic inputs first. Freeze benchmark constants as diagnostic
fixtures, explicitly unrelated to eventual production selection.

| Layer | Initial cases | Expansion only when justified |
| --- | --- | --- |
| Pure mathematics | Existing Gaussian dense precision reference; AL/exAL moments/kernel/integrals at all seven probabilities | Extreme TN tails, broad priors, both gamma branches/zero, near-support concentration, large-order coherent synthetic sufficient statistics |
| Native kernels | Tiny dense-reference and actual-dimension fixtures, non-diagonal covariances, ragged overlap/extension and correct lag moments | Histories around 128/256/512 for scaling; synthetic long-size component arrays/statistics within budget, without full-history driver fits |
| Actual routes | Three Gaussian variants once; six quantile variants at .05/.50/.95: **21 cases** on the 48-row fixture | Longer bounded fixtures only for affected routes; all seven quantiles integrated if a p0-dependent change exposes a gap |
| Members/boundaries | Existing unequal 12/8-day, 3/2-member layout | 28-day horizon, equal/reversed horizons, single-member and supported empty/one-step segments, dimension transitions |
| Lifecycle | Initialization, actual commit, holds, rollback, overwrite refusal and save/reload | Cache invalidation, changed support/prior/control and final state refresh after factor changes |
| Draws/post | Same seeded streams, covariance and scale-mixture targets, sampling-factor identity, gauge projection, synthesis knots, scores and scales | Larger draws only to resolve a statistical-law question; never silently reduce production draw requirements |

The 21-case count is for one explicitly labeled quantile method. If both LD and
structured paths are optimized and need full native qualification, cost the
additional method separately: three shared Gaussian cases plus 18 cases per
quantile method. An unchanged comparison branch may use affected compatibility
checks rather than repeat its entire numerical matrix without a reason.

Reuse `R/model_audit/gaussian_reference.R`,
`tests/testthat/test_model_audit_gaussian_core.R`,
`test_ndlm_univar_wh_recursions.R`, `test_ndlm_kalman_backend.R`,
`test_ndlm_forecast_sampling_controls.R`, the existing quantile math/native,
stable-moment and factor-engine checks, retained-output and driver-hook checks,
plus the focused feature, horizon, post-synthesis and serialization regressions.
Older helper tests alone do not qualify the active Gaussian CAVI path.

Do not multiply all 21 native cases by every candidate and every timing repeat.
Repeat inexpensive component timings at least five paired times after warmup;
use alternating baseline/candidate order and record median, spread and per-pair
speed ratios. Increase replication only if noise prevents a conclusion. Use
unprofiled paired actual-route timings for shortlisted changes, then run the
full correctness matrix once per qualified combined revision. Compare the same
fixed sweep count and separately the same convergence rules; changing work is not
speedup. Record setup and complete-driver costs alongside kernel rates.

## 6. Benefit, budgets and stopping rules

Proposed screening criteria are a reproducible roughly 10% improvement in a
material measured stage, a roughly 5% model-wall saving, or a meaningful memory
reduction (for example 20%) without unacceptable time cost. These are triage
criteria, not mandatory scientific tolerances. A small safe saving repeated
thousands of times can qualify; a large speed ratio in negligible setup may not.
Estimate campaign-weighted benefit and break-even repetitions against added
implementation, verification and maintenance effort. Do not promise a fixed
speedup or call a design optimal without measurements.

Use serial jobs, one numerical thread, the existing default 4 GiB combined owned
RSS/8 GiB address-space limits and 20 GiB disk reserve for initial bounded work.
Cost the first profiling wave before execution. A proposed starting envelope is
45 component/control minutes and 30 integrated-driver minutes per explicitly
specified wave; choose case sizes/repeats from a short pilot so the matrix fits.
Do not silently restart budgets or multiply waves to bypass the cap. Use fresh
external caches/receipts and monitor the owned process tree and descendants;
leave unrelated jobs untouched. Any cap, timeout or missing case is reported,
not interpreted as successful qualification.

Stop optimization when remaining work is negligible, gains are within timing
noise, verification risk outweighs expected saving, or the agreed bounded budget
is reached. Report what remains and proceed to selection only with a clearly
qualified source version. Production-size speed and memory claims remain pending
an explicitly approved production-size confirmation.

## 7. Planned deliverables

The implementation stage should produce these artifacts; none is implied to
exist or have been executed by this plan:

- all-nine route/dependency inventory and immutable baseline/candidate manifests;
- a dry, guarded bounded-benchmark plan and tested Gaussian environment handling;
- raw component/driver timing, allocation, memory and call-count records;
- a numerical/RNG/lifecycle equivalence register with independent references;
- isolated commits for measured accepted changes and retained failed attempts;
- an optimization report with paired gains, limitations and exact replay commands;
- a refreshed source preparation bundle and explicit handoff to user-defined
  selection, followed only later by approved all-model full-data refitting.

The completed quantile preparation, current Gaussian results, current article and
frozen reference artifacts remain untouched by this planning stage.
