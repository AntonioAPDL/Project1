# Quantile actual-source contracts and scoped corrections

Date: 2026-12-06. These are selected-expression source checks, executed by the
central quantile audit runner. They do not run a complete fit, compile native
code, read publication observations, or certify a complete ELBO.

The immutable baseline and corrected receipts are
`quantile_model_audit_20261206_r01/baseline_source/source_contracts.json` and
`quantile_model_audit_20261206_r01/corrected_source/source_contracts.json` under
the external runtime root. Each records exact source hashes and selected AST
specimens. The synthetic arrays are retained beside those specimens. The
central runner reported no source or protected-publication drift for either
command. Source changes described here exist only in the isolated audit worktree.

## Reproduced and corrected calculations

| Evidence | Baseline result | Corrected result | Scope |
| --- | --- | --- | --- |
| `MT0_FORECAST_GIG_INDEX` | Both call sites selected `[5,8,11]` | Both select reference `[20,23,26]` | M-T0 loop and sampling forecast GIG state-moment arguments |
| `U_OBJECTIVE_FACTOR_TUPLE` | Quadratic contribution `-35.668` | `-22.648000000000003`, reference `-22.648` | U recorded objective; the old first moment was mixed with the new second moment |
| `MT0_OBJECTIVE_COUNTS`, `MT1_OBJECTIVE_COUNTS` | Counts `[4,7,6]` | Reference `[4,10,10]` | Four historical observations per source plus 3×2 and 2×3 forecast member/lead observations |
| `MT0_OBJECTIVE_ASSEMBLY` | `-49.865583552849664` | Reference `-62.181479658601766` | Raw assembled objective terms before existing normalization |
| `MT1_OBJECTIVE_ASSEMBLY` | `-47.43706771683254` | Reference `-62.181479658601766` | Same synthetic moment arrays and distinct entropy/state sentinels |
| `MT0_OBJECTIVE_LAST_SOURCE`, `MT1_OBJECTIVE_LAST_SOURCE` | Changing only the final forecast source changed the objective by zero | Reference change `-0.259329310265926` | The final source now contributes to every applicable forecast sum |
| `U_NATIVE_SEED_SETTERS` | Neither native setter was called | Both setters receive the declared native base seed | Source call-site contract; runtime streams and distributional checks are separate |

The M-T0 slice error used `T`, which resolves to base R's `TRUE` in the clean
fixture, instead of `TT_sub`. Its four first/second-moment slices now reference
the actual forecast boundary. No convenience binding for `T` was supplied to
the checker.

The multivariate correction counts every member/lead, includes source `J+1`,
sets each source's own horizon before indexing, and uses the correct positive
linear residual contribution from expanding the augmented quadratic. M-T0 also
used latent moments from the wrong container/inverse moment and obsolete entropy
field names. These now use the factors actually returned by the latent updates.

The native M kernels return historical `elbo.part` and forecast `elbo.part_ens`
as separate quantities. Inspection of their return statements and accumulators
established that adding the forecast field does not add a term already contained
in the historical field. This source check does not independently establish that
either native state-objective expression is mathematically complete or that its
IW/plug-in interpretation is consistent.

## Asymmetric forecast-source rows and checkout wiring

A later actual-caller reproducer found a separate source-index error in both
M routes. Forecast-list element `j` belongs to factor row `j+1`, because factor
row 1 is the gauge. State-seeding/materialization and main-iteration forecast
pseudodata used row `j` for the scale/skewness coefficients. Both offset and
variance expressions now use the forecast source's row `j+1`.

The [asymmetric baseline](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/forecast_source_rows_baseline/fit_checks_summary.json)
failed all 56 rows; the
[corrected receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/forecast_source_rows_corrected/fit_checks_summary.json)
passes all 56. Coverage is two M routes × state-seeding/main scopes × AL/exAL ×
seven probabilities, with distinct gauge and forecast-source factors. Maximum
absolute error decreased from 7.95931 to 1.78e-15. The references independently
assemble member precision and information from source row `j+1`; these selected
caller expressions do not run an optimizer or native state update. The
[correction record](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/source_corrections/forecast_source_row_correction.json)
records the before/after source hashes. This error concerns inference inputs,
not only the recorded objective.

All three drivers now pass checkout-relative basenames to active
`Rcpp::sourceCpp` calls, replacing absolute references to the main checkout.
The existing unified fit stage sets its working directory to `repo_root`; its
legacy launchers therefore compile the native files from that checkout. This
closes the specific path mismatch that could bypass worktree corrections.
External compiler/library paths and installed package origins remain separately
recorded dependencies. Sampler compilation, source hashes and RNG behavior are
documented in [the sampling findings](quantile_sampling_findings.md).

## What the objective reference establishes

`R/model_audit/quantile_source_contracts.R` independently expands each
observation's expected augmented residual polynomial, source counts, and actual
entropy fields. It preserves the existing additive-constant convention and
checks raw assembly before the source's scaling denominator. It does not derive
or certify all distributional normalizers, an absolute lower bound, adaptive
covariance inference, or monotone CAVI. Those remain separate mathematical and
native-kernel questions. The correction can change stopping decisions even
when individual coordinate updates are unchanged.

The residual moments satisfy the algebraic expansion being checked. Entropy,
prior, and native state contributions are distinct finite sentinels used to
detect omitted or wrong fields; this fixture is not asserted to be an exact
joint distribution-generated variational factorization.

The initial corrected-source receipt has twelve passing rows and three deliberately
unresolved failing variance-argument rows, plus one `not_applicable` vector
example and one `unsupported_controls` register. These are evidence rows with
different scopes, not seventeen interchangeable statistical tests. The later
56-row forecast-source receipt is a separate check with its own source hashes.

The [final current-source receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/corrected_source_final/source_contracts.json)
repeats the same twelve passes and three unresolved variance-argument failures
after the source-row, checkout and scaled-E1 corrections. The initial receipt
above remains paired historical evidence rather than the final source identity.

## Unresolved conventions retained explicitly

All three scripts initialize `V.sig` but pass `V.sigma` to their active
scale/skewness updates. The selected call arguments return an empty value when
only the initialized field is present. The AL return builders substitute seed
covariance defaults. Renaming the argument would change the log-scale sampling
variance from the fallback `1e-4` in U or `1e-3` in M to the initialized value 1,
without establishing the intended coordinate units. That scientific change was
not made. The exact IG coordinate target, point update and later seed-based
lognormal sampling law remain different objects requiring an explicit decision.

Nineteen exported `UNIV_GAMSIG_*` controls have no direct current legacy U string
consumer. The five observed consumers are `MAX_ITER`, `MIN_TOTAL_ITERS`,
`ELBO_TOL`, `CONVERGENCE_TOL`, and `ELBO_REL_TOL`. No freeze, guard or new
convergence policy was silently added to make those exports effective.

The accepted U path fits gauge-only history, hence `J=0`; its scale and skewness
changes are scalar. Its existing convergence expression gives the correct
scalar squared-change value 0.13 on the fixture. An opposing two-source example
gives zero instead of 10, but that is a hypothetical extension, not an active
U cancellation defect. The expression was left unchanged.

## Historical impact and refit interpretation

A current-source reproducer is insufficient to assign every historical fit an
error. A slot-specific claim requires the historical R source/body identity,
effective branch and policy, per-probability replacement provenance, and the
native/package origin where relevant. A clean declared Git commit is useful
evidence; dirty manifests or absolute C++ paths limit what it proves. The new
lineage inventory keeps those distinctions explicit.

`scripts/trace_quantile_audit_lineage.py RUNTIME_ROOT` reads the existing model
register, small authority manifests/configurations/logs, and committed Git blobs.
Its `inventory/historical_lineage.json` records 30 model-origin rows and 210
probability slots, ten declared commits and eleven commit/script snapshots.
Fourteen rows declare historical dirty changes. Fifty-two slots have a matched
per-probability policy patch; 158 use the declared base policy. These patches
describe requested configuration, not proof of a legacy consumer. Every slot
retains an unresolved constituent-origin status rather than inferring mixed
probability provenance from a campaign name.

Confirmed exposure to the M-T0 GIG slice error concerns inference as well as
sampling preparation. Confirmed exposure to forecast source-row mixing in either
M route also concerns inference. Exposure to corrected objective assembly or U tuple
bookkeeping requires a controlled stopping-path assessment; it cannot be cleared
by saying the correction is only displayed. Native seed propagation concerns
reproducibility and generated samples. None of these component results by itself
replaces an article score or determines universal posterior calibration.

The original result rows and current article authority remain unchanged. A later
replacement decision must specify affected slots, surviving artifact capability,
and whether inference must be rerun or a valid retained distribution can be
regenerated. Ordinary prediction caches do not demonstrate that all fitted
quantile factors survive.
