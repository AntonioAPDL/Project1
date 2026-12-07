# Optimization before parameter selection and all-model refitting

Execution update, 7 December 2026: the selected bounded optimizations and their
numerical qualification are complete. Decisions, measurements, preservation boundaries and replay
instructions are in the [execution report](all_model_optimization_report.md).
The dated planning baseline below is retained to make departures and deferred
packages reviewable; its readiness table describes the state before execution.

Historical planning status: revision 2, reviewed 6 December 2026. No optimization,
profiling, benchmark, numerical test or fit is executed by this document or its
revision audit. Revision 1 is committed at `91009ab` on
`audit/quantile-model-theory-20261206`; the earlier source inspection was at
`0fbab69`, and numerical preparation sources are checkpointed at `8b5a4c2`.
The revision audit rechecked all 53 selected preparation source hashes: none
changed. Future implementation must freeze the actual all-model source bytes
again before comparison.

Read-only confirmation after revision 2, still based on `b2a69dc`: the inspected
Gaussian campaign remains complete (15 accepted, zero pending/running), the 43
quantile attempts remain terminal, no matching model worker was found, and all
53 frozen preparation-source hashes still match. The third review found no
additional mathematical defect requiring a new optimization work package.
The clarification below concerns final combined-release comparisons; the scope,
priorities, tolerances and approval boundary are retained.

The agreed sequence is now **optimization and equivalence qualification →
user-defined selection procedure → selected input/parameter specifications →
explicit full-data approval → rerun all nine variants → verified result
integration**. The user will supply the selection procedure. Optimization does
not choose inputs, lambda, discounts, c, epsilon, covariates or a new inference
method. Every full-data fit, including a pilot or confirmation, still requires
explicit user approval.

## 0. Current readiness and justified revisions

The inspected campaigns are closed, not jobs awaiting completion: the Gaussian
controller reports `complete`, 15 accepted, zero pending/running; the quantile
preparation has 43 terminal attempts and no owned descendants. No corresponding
active model worker was found during this read-only review. This does not imply
that unrelated research jobs are idle. The current planning branch is clean
before these document edits; no optimization has been implemented. All 14
production choices remain unselected.

| Capability | Current status | Consequence before implementation |
| --- | --- | --- |
| Corrected mathematical references and 18 structured quantile driver captures | Available, method/fixture-specific | Reuse only after exact workload/source/input matching; they establish no new speedup |
| Gaussian corrected fitters and independent dense-reference checks | Available | Add an actual 48-row Gaussian constructor/driver adapter; do not assume existing tiny unit fixtures are that same dataset |
| All-nine source/environment/refusal supervisor | Missing scope extensions | Add Gaussian dependencies and `NDLM_*` handling, common verified-input guards and native version ownership |
| General synthetic-history/layout generator | Not available | Current generator fixes 48 rows and its forecast date, and permits only `1 < shorter < longer <= 28`; qualify extensions separately |
| Timing without full forensic captures | Not qualified | Existing adapter serializes broad local scopes. Separate correctness captures from neutral lightweight timing instrumentation |
| Actual stopping equivalence for arithmetic changes | Not yet established | Existing active Gaussian one-sweep checks deliberately stop at the cap; require a tiny actual convergent/threshold witness when these calculations change |
| Structured real-data subset execution | Not available | The existing guard permits only verified synthetic histories up to 512 rows; O5 stays conditional and separately scoped |
| Full-data fitting or parameter selection | Not authorized by this stage | Await the user's selection procedure and later explicit full-data approval |

Revision 2 retains the original sequence and independent-equivalence requirements.
It corrects the native source pointers to the active `_W` entrypoints, separates
Gaussian residual statistics from updated variance factors, limits cache lifetime,
and makes baseline release, process isolation, fixture qualification and total
matrix cost explicit. Broad native rewrites and mass-only error-gate changes
remain deferred; no finding justifies starting with those higher-risk changes.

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
| P1: unused Gaussian intermediate arrays | R historical retention at `08_vb_cavi_exact.R:124–145`; native wrapping at `ndlm_kalman_backend.cpp:471–489` | Two separate changes: stop retaining unused R arrays; later reduce native-to-R wrapping. Keep native histories required by RTS, all smooth/lag/dimension/guard fields, full default API and full final refresh |
| P1: repeated Gaussian residual calculations | `08_vb_cavi_exact.R:382–448,740–789`: the same smoother feeds residual statistics, then updated sigma/W feed the objective | Reuse ordered residual expectations by state + y/H/layout epoch; calculate precision/Elog-sigma from the new, possibly damped shape/rate. Do not reuse the old weighted objective or old IW terms |
| P1: unchanged quantile statistics revalidated per node | `quantile_structured_candidate.R:119` calls validation, including PSD algebra, although `qsc_update():389` validated the same tuple | Public checked wrapper plus a private evaluator for that validated immutable tuple; invalid input and mutation checks must remain effective |
| P1: fixed quantile context | Candidate `:100–104,342–349`; engine prior construction; hook support calculation | Reuse support roots, quadrature rules and normalized fixed priors with exact keys; keep original prior support distinct from integration support |
| P2: conditional integral work | Candidate `:214–244,268,322` computes centered moments for mass probes, but tilted entropy errors also feed the active error/convergence gate at `:334,491–495` | Reuse work only while preserving that conservative decision. A mass-only path that drops those error contributions is a changed numerical method, not an equivalent optimization |
| P1: quadrature allocation | Candidate `:426–447` creates a data frame at each node, then binds rows | Typed preallocated columns with identical node order, fields, classes, weights, diagnostics and reduction order; refinement rules are not assumed nested |
| P1: duplicate native decomposition | Active `_W` function: drop `DISC_kalman_synth.cpp:1092–1093,1121–1122,1202–1203,1257–1258`; keep `:1162–1163,1191–1192,1276–1277,1334–1335` | Share the same sanitized SVD with unchanged formulas/fallbacks. Compare standardized forecast errors as well as states/covariances; do not merge differently regularized solves/log determinants |
| P1: repeated terminal anchor projection | Drop monolith `:3724–3727`, keep `:5764–5767`, inside lead loops | Lazy first-use reuse at the original evaluation position, within one state epoch/projection/dimension. Preserve failure ordering; cache the repaired original anchor without repairing the cached output again |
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
- Quantile `robust_linear_solve` first adds solve jitter; its SVD fallback
  sanitizes/adds jitter again, with successive `1e-12`/`1e-8` thresholds and RHS
  sanitization. Preserve this branch-specific calculation and failure order.
- Gaussian IW objective terms also have distinct operations: the raw-S log
  determinant, expected precision with hardcoded stabilization controls
  (`08_vb_cavi_exact.R:468–469`), and pseudo-covariance with caller controls.
  Do not combine these matrices/decompositions or change the hardcoded controls
  as an optimization. Exercise non-default controls if this code is touched.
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

Distinguish physical operation counts from logical scientific events. A cached
anchor may require one physical factorization rather than one per lead, while
all logical anchor uses and repair classifications remain explainable. Allowlist
such intended performance-counter differences before comparison; do not use that
allowlist to hide a changed fallback, missing input check or altered first failure.
If an independent reference exposes a correctness defect, record it separately
and requalify a corrected baseline before claiming optimization equivalence.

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

Apply a common pre-launch gate to Gaussian, legacy quantile and structured
quantile paths: verified synthetic kind/paths/content hashes and row cap,
origin/layout agreement, no warm starts, no fallback to external inputs or
network retrieval, and fresh outputs outside protected roots. The existing
structured hook alone does not guard all nine variants. Preserve the active
authority pointer/manifest, input/package/proof records and reference archives,
not only the supervisor's five article-file hashes.

Run baseline and candidate in separate fresh R processes with version-owned
compiled caches and verified loaded DLL identities. The Gaussian loaders return
early when familiar function names exist; a same-process comparison can measure
one version twice. The same ownership rule applies to R helpers whose closures
could otherwise resolve dependencies from a differently sourced environment.
Repeat a warm component inside its version-owned worker; alternate A/B workers
for paired measurements. Record actual loaded code, not just intended paths.

Qualify fixture extensions before use. Keep the current 48-row fixture unchanged.
New history lengths need consistent derived origin/forecast dates, row counts,
features and hashes; equal/reversed or single-step horizons require supported
constructor canonicalization or explicit refusal. Do not silently reorder source
identities to satisfy a direct native contract. The Gaussian fixture adapter must
use the actual constructors and declare its realized dimensions; identical input
CSVs do not prove equal model matrices.

Do not execute `repro/run_stage4_timing.sh` unchanged: it copies a February
baseline `.RData` into the repository and invokes an old fitting entrypoint.
`benchmark_test.R` allocates 10,000-square matrices and is not a representative
model benchmark. Neither is a suitable default or equivalence oracle.

**Gate:** a dry plan identifies all nine active routes, has no full-data command,
protects existing artifacts, and refuses inherited/unrecorded settings and stale
or changed evidence.

Use a closed evidence schema with declared required case IDs, allowed status
values and required metrics. `process_completed`, an empty/partial summary or an
unknown status is not a passed gate. A `measured` limitation can remain in the
report but cannot satisfy a required `pass`. Planned output files in this section
are deliverables, not evidence that the capability already exists.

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

The current quantile adapter captures and serializes broad local scopes. Keep
full captures for correctness; qualify a lightweight timing mode separately,
preserving offline/synthetic guards and all mandatory scientific operations.
Compare capture/profiling enabled versus disabled results and RNG checkpoints
on representative actual routes. Report forensic-capture, required serialization
and numerical-fit costs separately. Baseline and candidate use the same timing
mode and the same nonbinding safety deadlines; a deadline hit is inconclusive.

Before editing an algorithm, release a frozen baseline with exact workload counts
(sweeps, actual updates, member/lead rows, quadrature refinements, draws and guard
events), independent-reference checks, source/input/package/DLL identities,
instrumentation-neutrality evidence and no surviving descendants. The proposed
`baseline_release.json` must list every required case and its pass status. A
failed or incomplete baseline blocks candidate speed claims.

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

Prefer fit-local or sweep-local reuse over a generic cross-run cache. Fix a
lifetime, maximum entries/bytes and eviction rule before adding one; measure key
construction, hits/misses, eviction cost and retained RSS. Coordinate tuples
usually change each sweep, so storing every grid can consume memory without hits.
Keep mutable caches outside committed factors, rollback snapshots and saved
payloads; no environment/external-pointer alias may mutate an earlier factor.
Exercise cache churn, eviction, rollback and attempted payload mutation.
`qsc_update` accepts arbitrary prior callbacks: cache only known pure engine-built
priors by frozen specification, or immutable captured state. The function body
alone is not a valid prior identity.

For Gaussian work, use this finer dataflow instead of one whole-object cache:

| Reusable object | Changes that invalidate it | Changes that do not, by themselves |
| --- | --- | --- |
| Observation layout/y/H/source metadata | Input/member values, missingness, dates, features, registry/transfer structure | New variance factors when layout/data are identical |
| Ordered residual expectations | State means/covariances, y/H/layout, numerical clipping rule | Sigma or IW updates while that same state and layout are retained |
| Source precision and expected log sigma | New or damped sigma shape/rate | Repeated use within the unchanged factor epoch |
| IW pseudo-covariance | nu/S and its particular stabilization controls | Another request with exactly that tuple and operation definition |

Keep observation-order residual terms initially, rather than immediately
replacing their sum with differently grouped source totals. Test damping below
one, strongly changed variance, altered member values/masks and changed state
epochs. This directly checks that reusable residuals are combined with the
updated factors, not a stale weighted objective.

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
For arithmetic, objective or stopping-sensitive changes, require a separate tiny
actual-driver convergent/threshold witness with the same stop iteration/reason,
trajectory and final-refresh residuals. Current one-sweep Gaussian tests and
older convergence helpers do not exercise the active CAVI inline gate. If that
witness cannot be obtained within the budget, leave the change unqualified;
capped smoke runs are explicitly not convergence evidence. Verify
holds, rollback, initialization/update counts, sampled-factor identity and final
state refresh. Confirm compilation uses the selected current sources.

Treat the two Gaussian reduced-output changes separately. Removing R historical
array retention must leave its adaptive recursion identical. Reducing native
return wrapping must still retain the internal predicted/filtered histories
required for RTS smoothing, smooth/lag outputs, terminal empty lag block,
state dimensions and stabilization information. The existing final refresh must
request full outputs for final diagnostics. Compare full/reduced modes on
one-step, no-observation and rectangular-transition cases and an actual
multi-sweep-plus-refresh route.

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

O5 is currently unavailable for `structured_ig`: its guard accepts only verified
synthetic histories of at most 512 rows. A bounded real-data scope would require
its own reviewed interface, exact dates/row cap, offline inputs, no warm starts,
refusal tests and separate cost declaration. Do not relabel real data synthetic,
weaken the existing guard, or add a general full-history bypass to enable it.
Unless a documented unresolved question warrants that extra work, omit O5.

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

These are native-driver cases at three probabilities, not a complete seven-fit
predictive synthesis. Existing independent seven-grid fixtures can qualify
downstream synthesis/scoring helpers without additional fitting. Keep that
helper evidence distinct from an actual seven-constituent end-to-end run;
duplicating, padding or aliasing three fitted levels into seven labels cannot
supply the missing evidence. Full constituent results remain part of the later
separately approved fitting and integration campaign.

Reuse `R/model_audit/gaussian_reference.R`,
`tests/testthat/test_model_audit_gaussian_core.R`,
`test_ndlm_univar_wh_recursions.R`, `test_ndlm_kalman_backend.R`,
`test_ndlm_forecast_sampling_controls.R`, the existing quantile math/native,
stable-moment and factor-engine checks, retained-output and driver-hook checks,
plus the focused feature, horizon, post-synthesis and serialization regressions.
Older helper tests alone do not qualify the active Gaussian CAVI path.

### Qualification count and baseline reuse

One complete baseline matrix plus one complete candidate matrix is **42 cases**
for a single quantile method. It is not a 21-case timing experiment. The prior
quantile campaign charged 19.95 integrated minutes including repeated attempts;
its 18 final cases do not establish that two new matrices fit a 30-minute budget.

Reuse retained baseline captures for numerical comparison only when source bytes,
fixture hashes, method, realized inputs/layout, effective settings, sweep/update
counts, draw law/count and RNG initialization match exactly. The 18 structured
captures are eligible for this assessment, not automatically reusable. Changed
fixture construction, new instrumentation or changed work requires a new witness.
Do not use retained full Gaussian publication fits as the 48-row baseline. The
three Gaussian fixture-route baselines must be constructed and qualified.

Old elapsed times do not supply fresh paired performance evidence. Time the
baseline again only for shortlisted affected paths, in the same timing mode and
environment as the candidate. Reuse qualifying numerical captures, run targeted
paired timings, then run the combined candidate correctness matrix once. If the
declared budget cannot cover the required fresh work, reduce the proposed scope
or record a revised bounded cost plan before launch; never silently omit cases
and claim full qualification.

Do not multiply all 21 native cases by every candidate and every timing repeat.
Repeat inexpensive component timings at least five paired times after warmup;
use alternating baseline/candidate order and record median, spread and per-pair
speed ratios. Increase replication only if noise prevents a conclusion. Use
unprofiled paired actual-route timings for shortlisted changes, then run the
full correctness matrix once per qualified combined revision. Compare the same
fixed sweep count and separately the same convergence rules; changing work is not
speedup. Record setup and complete-driver costs alongside kernel rates.

## 6. Ordered work packages and execution waves

This ordering refines O0–O6 without authorizing implementation. Each package is
conditional on the profiling and prior gates. Where a later comparison changes
shared code, rerun the affected combined checks, not only the last local test.

| Package | Scope and first witnesses | Dependency/decision |
| --- | --- | --- |
| I0: benchmark qualification | All-nine dispatch/dependencies, Gaussian environment/input adapter, fresh-process DLL ownership, refusal/evidence tests, capture neutrality | Required before any timing claim or algorithm edit |
| G1: Gaussian R retention and immutable layout | Drop/keep, altered member value/mask, changed precision, rectangular dimensions | First Gaussian candidates to measure; keep adaptive Q recursion unchanged |
| Q1: fixed context, checked evaluator and buffers | Seven p0 values, both gamma branches/zero, changed prior/support, callback refusal, bounded cache churn | First structured quantile candidates to measure; no accuracy/refinement change |
| G2: ordered residual/source-scalar reuse | Damped/undamped updated sigma, changed state/layout, actual CAVI threshold/stopping witness | After G1 or independently if profiling ranks it higher |
| Q2: lazy anchor reuse | Both M projections, already-SPD/jitter/eigen-repaired anchors, changed state/rollback, competing invalid inputs | Preserve original first-use and failure order; distinguish physical work from logical use |
| G3: native return-copy reduction | Full/reduced mode, one-step/no-observation/rectangular cases, final full refresh | Only if boundary copying remains material after G1/G2 |
| Q3: active native SVD reuse | Active `_W` historical/member blocks; non-diagonal/repeated-singular/near-floor inputs and standardized forecast errors | Only after measuring cost and preserving exact regularization/fallback formulas |
| S1: deterministic sampler setup | Seeded replay/advance, exact before/after RNG states, repeated sources/members and tail rejection | Only if draw time is material; no reordering or new random algorithm |
| L1: remaining large changes | Native history/TN rewrite, broad univariate changes, generic cross-run cache, mass-only gate work | Defer unless residual cost justifies effort; changed scientific/numerical gates require a separate proposal |

Execute these packages through five bounded waves:

1. **W0, infrastructure:** qualify I0 and fixture capabilities with no fitting
   before its refusal/scope checks pass. Preserve original source/fixture bundles.
2. **W1, baseline release:** independent references, missing matched Gaussian
   baselines, instrumentation-neutrality witnesses and exact workload accounting.
   Produce the proposed `baseline_release.json`; no candidate edits before it passes.
3. **W2, profiling:** sample representative routes and repeat inexpensive warm
   components in isolated version-owned workers. Rank packages by measured
   campaign-weighted saving, risk and cost. Reject negligible candidates here.
4. **W3, optimization:** one selected change per commit, local independent
   checks, targeted same-work timing, then combined candidate qualification.
   This wave is future implementation, not work performed during plan revision.
5. **W4, closeout:** final affected regressions, independent saved-output algebra,
   preservation/completeness checks and a new source preparation bundle. Record
   numerical/method scopes that remain unqualified; hand off to user-defined selection.

Use one cumulative optimization ledger across all waves. A candidate register
records ID, active callers/method, baseline/candidate source identities, exact
fixture/workload, cache dependencies, reference tests/tolerances, allowed metadata
differences, timing scope/repeats, peak memory, numerical discrepancies and final
accepted/rejected/deferred/inconclusive decision. Receipts and manifests identify
the actual loaded code and outputs. These are proposed artifacts, not existing
executed evidence.

## 7. Benefit, budgets and stopping rules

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
45 component/control minutes and 30 integrated-driver minutes for the initial
optimization campaign, charged cumulatively across W0–W4, not renewed per wave.
Choose fresh work/repeats from a short bounded pilot and explicit cost table.
The earlier 43-attempt campaign is closed historical evidence, not an active
budget to restart or a job to monitor. Do not silently restart budgets or multiply
waves to bypass the cap. Use fresh
external caches/receipts and monitor the owned process tree and descendants;
leave unrelated jobs untouched. Any cap, timeout or missing case is reported,
not interpreted as successful qualification.

Stop optimization when remaining work is negligible, gains are within timing
noise, verification risk outweighs expected saving, or the agreed bounded budget
is reached. Report what remains and proceed to selection only with a clearly
qualified source version. Production-size speed and memory claims remain pending
an explicitly approved production-size confirmation.

### Combined release and decision checklist

Keep two comparison identities: the immediately preceding qualified version for
attributing an individual change, and the original frozen baseline for the
combined release. Final numerical discrepancies must satisfy the original
per-quantity tolerances against that baseline and the independent references;
passing a sequence of local comparisons does not grant an accumulating error
budget. Report cumulative time/memory effects against the original baseline
alongside each change's incremental effect. Evaluate representative affected
routes so an average gain does not conceal an unexplained large regression.

Proceed to selection only when all of the following are recorded:

- the declared all-nine/method case set and required equivalence evidence are
  complete, with actual loaded-code/input identities and no unresolved failures;
- every enabled optimization has a documented measured benefit or justified
  trade-off, with final combined behavior checked against the original baseline;
- unqualified or unsuccessful candidates are reverted or disabled outside
  benchmarks, and deferred packages are identified rather than marked complete;
- protected references remain intact, a new source bundle matches the qualified
  code, and exact replay commands and resource limits are recorded;
- the user's parameter-selection procedure remains pending, and no full-data
  execution or replacement is inferred from optimization readiness.

If a budget or qualification gate prevents completion, stop at the last qualified
version and report the outstanding evidence. Do not carry an active unqualified
candidate into parameter selection or a later approved fitting campaign.

## 8. Planned deliverables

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
