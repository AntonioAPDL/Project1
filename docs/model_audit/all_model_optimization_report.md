# Bounded all-model optimization: execution and qualification

Execution date: 6–7 December 2026. This report accompanies
[the agreed plan](all_model_optimization_plan.md). Numerical results below concern
controlled synthetic workloads. The current article, reference fits, packages,
input records and publication authority are protected throughout this campaign.

## Scope and source identities

The immutable scientific baseline is commit
`c171afe96128f8dceb0a9a5b98817308f1a66940`, checked out separately in
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/optimization_baseline_20261206`.
The implementation is isolated on `audit/quantile-model-theory-20261206` in
`/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/quantile_audit_20261206`.
The campaign evidence directory is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/all_model_optimization_20261206_r01`.
Use `RUNTIME` for that directory in the examples below.

The campaign compares the three Gaussian variants and the six AL/exAL variants.
Actual quantile-driver comparisons use the opt-in structured scale–skewness
coordinate at probabilities 0.05, 0.50 and 0.95. Components additionally cover
0.20, 0.35, 0.65 and 0.80. Adoption of the structured method for full-data work
remains a separate decision. The unchanged legacy approximation is covered by
compatibility regressions; this campaign does not optimize its inner algorithm.

No production setting is selected. No full-history fit, pilot, confirmation,
reference replacement, package installation or publication update is authorized
by the optimization interface. After the user supplies the selection procedure
and approves full-data execution, every Gaussian and quantile variant must be
rerun under the agreed inputs and specifications.

## Measured changes and decisions

Scientific edits are confined to the
[Gaussian historical recursion](../../R/unified/families/ndlm_main/08_vb_cavi_exact.R)
and [structured quantile coordinate](../../R/model_audit/quantile_structured_candidate.R).
The bounded runtime, actual-route adapters, comparison contracts and archive
utility are qualification infrastructure, separate from model selection.

| Change | Decision and evidence | Interpretation |
| --- | --- | --- |
| G1: omit unconsumed historical filtered arrays in internal Gaussian calls | Accepted in `c1d6b68`; public default retains the arrays. Exact retained quantities, seeded outputs and three actual Gaussian routes agree with the original baseline. | Returned helper objects are 50.1% smaller at 48, 128 and 512 synthetic rows. This is not a measured peak-RSS or full-fit speed reduction. |
| Q1a: construct quadrature columns directly | Accepted in `bd4cda6`; all seven probabilities preserve complete factors, serialized identifiers, objectives, commits and RNG. | Five alternating warm pairs yield median complete-coordinate speed ratios of 2.94, 2.88 and 2.82 at probabilities 0.05, 0.50 and 0.95. These are component measurements. |
| Q1b: reuse already validated canonical statistics during node evaluation | Accepted in `53025ef`; 41 infrastructure blocks, 22 full-factor checks and five timing gates pass. Public validation, geometry and noncanonical behavior remain checked. | Five alternating warm pairs yield incremental median speed ratios of 1.16, 1.12 and 1.13 at probabilities 0.05, 0.50 and 0.95, with exact factors and RNG. |
| Remaining Q1 context/prior/rule/hash caches | Deferred | Separate baseline costs were milliseconds, compared with approximately 4.6–5.4 seconds per complete structured coordinate. No general cache or callback-purity assumption is introduced. |
| G2: residual regrouping/source-factor reuse | Deferred | Residual/setup helpers were approximately milliseconds in the measured Gaussian sweep. Reordering sums or coupling reuse to updated variances adds verification risk for little demonstrated benefit. |
| G3: reduced native return copying | Deferred | The accepted R retention change needs no change to native smoothing outputs or their final-refresh contract. No material residual copying cost was established. |
| Q2: lazy covariance-anchor reuse | Deferred | Preserve existing stabilization, jitter, failure priority and final diagnostics. Its measured contribution did not justify altering those contracts. |
| Q3: decomposition reuse | Deferred | In the representative quantile profile, SVD had no sampled contribution and eigen work was about 1.1%. Preserve existing numerical regularization. |
| S1: sampler setup reuse | Deferred | Sampling was about 0.6% of the representative profile. Preserve rejection traversal and RNG consumption. |
| L1: native history/TN rewrites, generic caches, alternate error gates | Deferred | These are larger or potentially different numerical methods. The measured allocation bottleneck can be improved without them. |

The representative multivariate exAL profile attributed about 90.5% of samples
to the structured coordinate; repeated per-node data-frame construction accounted
for about 39.4% and row binding about 6.6% inclusive. These profile percentages
overlap and must not be summed as independent costs. Profiler-disabled paired
runs supply the reported speed ratios. Full-fit production speed remains unmeasured.

Against the original baseline, the combined Q1a/Q1b change has median paired
coordinate speed ratios of 3.01, 2.98 and 2.96 at probabilities 0.05, 0.50 and
0.95. Each uses five alternating warm pairs. Raw repetitions and ranges are in
`combined_timing/quantile_optimization_equivalence_summary.json`. Shared-machine
timing variation is visible there; separately measured incremental ratios should
not be multiplied to infer a combined gain.

One additional unprofiled warm actual-route pair uses multivariate exAL with
forecast transfer, probability 0.50, 48 synthetic historical rows, four sweeps,
64 draws and the same compact captures. Adapter driver time is 137.704 seconds
for the original baseline and 71.189 seconds for the optimized source (ratio
1.93). Both scientific outputs agree exactly with the original retained capture;
native-library hashes and modification times are unchanged before and after each
run. This is one descriptive AB pair, not a repeated production timing study.
`paired_driver_timing.json` retains the workload, actual DLL identities and
component receipt links. The five-pair component results remain the replicated
speed evidence.

The Gaussian historical R recursion remains a material potential opportunity:
approximately 1.37 seconds of a 3.77-second measured four-sweep fit was attributed
to its six inclusive calls. A native rewrite would need to preserve adaptive
discount recursions, chronological updates, stabilization and all boundary
behavior. That is a substantially larger change than allocation retention and is
deferred on verification cost and risk. The Gaussian univariate route already
uses its existing closed-form/native computation and receives no speculative
rewrite in this campaign.

G1 helper object sizes were 913,152 versus 455,752 bytes at 48 rows,
2,432,512 versus 1,213,512 at 128 rows, and 9,725,440 versus 4,850,760 at 512
rows. Paired helper timings did not establish a consistent speed gain. The
memory reduction is the reason for retaining this change.

## Numerical and lifecycle contract

The optimizations preserve the mathematical coordinate, priors and support,
quadrature orders and refinement decisions, covariance safeguards, loop counts,
64-draw diagnostic workload, draw law and random stream. Exact comparisons use
the original baseline as well as the preceding qualified version. An accumulated
sequence of approximate agreements cannot replace the original-baseline check.

Independent references cover dense Gaussian recursions, the direct original-v
joint kernel, normalized positive integrals for truncated-normal and inverse-gamma
moments, entropy, normalized priors and factor lifecycle. Aggregate conditional
checks at N=48, 1,000 and 13,000 exercise large shape/count algebra without fitting
or constructing a full observed-data history.

The synthetic native fixture has 48 historical rows, unequal 12/8-day horizons
and 3/2 members. Gaussian multivariate and quantile drivers execute four fixed
sweeps; Gaussian univariate fitting is a closed-form pass. These capped workloads
verify numerical equivalence, not convergence of a fitted model. No arithmetic
or acceptance-threshold change was retained that would require a new convergent
stopping witness. All driver comparisons include actual save/reload and RNG
checkpoints; multivariate Gaussian comparisons include sweep trajectories and
the final refresh. Quantile comparisons include initialization, loop exit,
sampling, complete factor identifiers and the required local scientific arrays.

The 18 quantile cases are three probability levels per variant. They are not
an actual seven-constituent predictive synthesis. Seven-grid rearrangement and
scoring contracts are checked separately by existing independent helper tests.

Final required checks are all passed, with no unresolved warning, skip or missing
case in the selected release:

| Verification layer | Qualified coverage |
| --- | --- |
| Actual Gaussian drivers and original-baseline output comparisons | All three variants, including multivariate sweep trajectories and final refresh |
| Actual quantile drivers and original-baseline output comparisons | Nine AL and nine exAL cases; initialization, loop exit, sampling and save/reload |
| Combined original-baseline complete-factor comparisons | 22 required checks at all seven probabilities, including fallback and refusal cases |
| Final independent components and separate profiles | 68 checks, including large-count conditional references |
| Independent stable moments and complete-factor lifecycle | 54 and 16 checks respectively |
| Final optimization/Gaussian/postprocessing R regressions | 87 blocks, 711 passed expectations |
| Legacy quantile/downstream R compatibility regressions | 78 blocks, 471 passed expectations |
| Python supervision, closed evidence and archive refusal tests | 60 unique cases: 28 unchanged supervision/evidence cases and 32 archive cases; the initial combined 59-case run passed, then all 32 archive cases passed after the final metadata refinement |
| Reference/input/package/article preservation | All 455 protected file identities agree |

Before final metadata preparation, cumulative supervised charges are 2,163.50
seconds in tier A and 1,491.06 seconds in tier B, below the respective 2,700/1,800
second caps. Final metadata charges are included in `final_release.json`. These
are supervised-child charges; source-preservation hashing, review, documentation
and coordination add campaign wall time. The release records elapsed wall time
separately. Maximum observed combined owned RSS is 2,393.81 MiB, within the
4 GiB ceiling; it includes compilation and is not evidence of a peak-memory
reduction from G1.

The original main worktree remains at `881510de5dd2d4ec56c87555116d23fd746af494`
with its pre-existing local changes untouched. The article remains clean at
`3ca87006fd8b31b4f98fa03fbd5794e46537c99d`. Both immutable baseline checkouts
remain clean. Among the 65 original scientific sources, only the two intentional
production edits listed above differ from the original baseline.

## Infrastructure and retained unsuccessful attempts

Common guards verify synthetic fixture kind, files and hashes, dates, dimensions,
row caps, offline inputs, fresh output paths and absence of warm starts. They
cover all nine variants and refuse altered or unverified inputs. Inherited model
settings are scrubbed, and explicit overrides are recorded.
The supervisor records exact commands, source/input/environment hashes, owned
process identities, cumulative charges and peak combined owned RSS. One numerical
job runs at a time with one thread, a 4 GiB RSS ceiling, an 8 GiB address-space
ceiling and a 20 GiB free-disk reserve. Limits remain cumulative: 2,700 seconds
for components/control and 1,800 seconds for integrated drivers.

Native libraries belong to the selected source version. Cache identities include
source and header contents, compiler/configuration, flags, R and package versions,
and ABI information. Fresh workers verify the actual loaded DLL paths and hashes.
R component environments isolate complete dependency sets so they cannot resolve
functions from the other source version. Pure-R paired timings use two such
base-parent environments in one fresh R worker, with no native DLLs and explicit
RNG restoration. This is a deliberate refinement of the proposed separate-process
comparison: it avoids startup noise while retaining complete function ownership.
Actual native-driver versions always run in separate fresh workers. No shared
scientific-result cache exists.

Evidence qualification requires independently declared, nonempty case IDs and a
closed status/metric schema. Successful process exit alone is insufficient.
Missing, duplicate, unknown, skipped, warning-bearing or nonfinite required
evidence blocks qualification. Baseline-only comparison contracts are frozen
before reading candidate results.

The first Q1a proposal produced numerically identical grids but different factor
identifiers because R serialization retains vector growth flags. It was rejected.
The corrected allocation allows the final indexed extension through ordinary R
allocation and preserves the original derived-column assignments. All seven
serialized grids and complete factors then agree exactly. Named, attributed and
classed accepted inputs retain the original construction path. Representation
tests pin this behavior for the recorded R environment; they do not assert that
future R versions serialize every object identically.

An initial component profiling attempt exceeded its declared deadline and is
retained as incomplete. A later completed 47-case component run was marked
`source_changed_incomplete` by the supervisor because an unused helper file was
briefly added under an overly broad dependency pattern. The original receipt was
not changed. `baseline_profile_components_r02/source_reconciliation.json` limits
reuse to the 47 checks whose actual consumed sources were unchanged; it does not
convert the supervisor receipt into a normal passed run. Dependency tracking was
then narrowed to the actual consumed modules. All failed diagnostic attempts and
their charges remain in the cumulative ledger.

`attempt_dispositions.json` records every unsuccessful setup, schema,
representation or deadline attempt and its superseding evidence. The final
selected-source profile and regressions are qualified independently. The optional
real-data subset stage is omitted: no unresolved optimization question warrants
adding a new data scope, and the structured guard remains synthetic-only.

## Replay and source preparation

The source inventory excludes historical `reports/**/links/**` navigation links,
while active-source symlinks are refused. The runtime evidence inventory excludes
ephemeral `attempts/*/tmp/**` compiler/test scratch; it retains receipts, command
logs, released scientific artifacts and explicitly bound evidence. A final
fixture check proves that scratch mutation or cleanup does not invalidate the
archive, while retained-evidence changes still do. This prevents temporary test
fixtures from becoming accidental long-term evidence dependencies.

The final external source bundle records the exact qualified revision, selected
source bytes, deterministic source archive, evidence hashes, preservation checks
and pending specifications for all nine variants. The historical quantile-only
bundle remains unchanged and must not be mistaken for all-model preparation.
Its original source-byte assertions intentionally do not describe the optimized
working source; its bytes remain a historical checkpoint, and the refreshed
bundle records the new source identities.
The new pending handoff distinguishes 15 Gaussian fits from 210 probability-specific
quantile constituents at the five origins. It contains no executable production
commands or approval bypass.

The all-model archive is prepared at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/all_model_optimization_sources_20261206_r01`.
Its `manifest.json` and `manifest.sha256` identify the qualified commit, archive
checksum and every retained evidence dependency. Source and evidence verification
is read-only:

```bash
python3 scripts/freeze_all_model_optimization.py verify --bundle \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/all_model_optimization_sources_20261206_r01
```

A separately refreshed quantile-only metadata preparation belongs at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_replacement_optimized_20261206_r01`.
It inventories existing inputs and leaves all scientific choices pending. Neither
bundle installs packages, copies full datasets into the source archive, executes
fits, deletes existing fits or changes an authority pointer.

The quantile-only snapshot records its 53 selected source files at `9c3341f`.
Subsequent changes concern the archive utility, its tests and this report; the
final qualification rechecks that all 53 recorded source byte identities still
match. The all-model archive binds the final complete harness revision.

For a same-machine replay, use the qualified checkout and retain the immutable
baseline, original captures and contract file. The following initialization
verifies protected bytes, creates a new ledger and generates the fixture. It
refuses an existing output directory; use another new sibling for a later replay.
The supervisor creates the control and attempt directories.

```python
from pathlib import Path
import datetime, hashlib, json, shutil, sys
sys.path.insert(0, str(Path.cwd() / "scripts"))
import all_model_optimization_runtime as runtime

previous = Path("/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/"
                "all_model_optimization_20261206_r01")
new = previous.with_name("all_model_optimization_replay_r01")
protected = json.loads((previous / "protected_files.json").read_text())
for path, expected in protected.items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
baseline = json.loads((previous / "baseline_sources.json").read_text())
for path, expected in baseline["files"].items():
    assert hashlib.sha256((Path(baseline["root"]) / path).read_bytes()).hexdigest() == expected
new.mkdir(exist_ok=False)
for name in ("protected_files.json", "baseline_sources.json"):
    shutil.copyfile(previous / name, new / name)
(new / "source_manifest.initial.json").write_text(json.dumps({
    "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "worktree": str(Path.cwd()), "protected": protected, "baseline": baseline,
    "full_data_execution_permitted": False,
    "publication_changes_permitted": False}, indent=2) + "\n")

runtime.run_case(new, "fixture48", [sys.executable,
    "scripts/prepare_quantile_audit_fixtures.py", str(new / "fixture48")],
    seconds=30, tier="A")

case_id = "U_al_p05"
contracts = previous / "comparison_contracts_r02/contracts.json"
contract = json.loads(contracts.read_text())["contracts"][case_id]
candidate = new / case_id
runtime.run_case(new, case_id, ["Rscript", "--vanilla",
    "scripts/run_all_model_quantile_benchmark.R", str(Path.cwd()),
    str(candidate), str(new / "fixture48"), "U", "al", "timing", ".05"],
    seconds=360, tier="B", evidence=candidate / "evidence.json")
comparison = new / (case_id + "_comparison")
runtime.run_case(new, case_id + "_comparison", ["Rscript", "--vanilla",
    "scripts/check_all_model_optimization_outputs.R", "--kind", "quantile",
    "--baseline", contract["baselineOUT"], "--candidate", str(candidate),
    "--output", str(comparison), "--baseline-root", contract["baseline_root"],
    "--candidate-root", str(Path.cwd()), "--contract", str(contracts),
    "--case-id", case_id], seconds=90, tier="A",
    evidence=comparison / "evidence.json",
    required_ids=contract["required_case_ids"])
```

All R launches use `Rscript --vanilla`; launch them through `runtime.run_case`
to scrub model environment variables, set numerical threads to one, apply
resource limits and validate complete evidence. Commands below illustrate child
arguments, not an alternative unsupervised launch:

```text
scripts/run_quantile_optimization_equivalence.R
  --baseline-root BASELINE --candidate-root QUALIFIED_WORKTREE
  --output-dir NEW_COMPONENT_OUTPUT --phase correctness

scripts/run_all_model_gaussian_benchmark.R
  QUALIFIED_WORKTREE NEW_GAUSSIAN_OUTPUT FIXTURE U|drop|keep capture cpp 4

scripts/run_all_model_quantile_benchmark.R
  QUALIFIED_WORKTREE NEW_QUANTILE_OUTPUT FIXTURE U|drop|keep al|exal timing P0

scripts/check_all_model_optimization_outputs.R
  --kind gaussian|quantile --baseline ORIGINAL_CAPTURE --candidate NEW_CAPTURE
  --output NEW_COMPARISON --baseline-root BASELINE
  --candidate-root QUALIFIED_WORKTREE --contract FROZEN_CONTRACTS --case-id CASE_ID
```

Required case IDs for each comparison come from the original
`comparison_contracts_r02/contracts.json`; component correctness has 22 fixed
required IDs and timing has five. Every actual child command, source/hash map,
environment and evidence hash is retained in `attempts/*/receipt.json` and its
separate qualification record. Use the final source archive for harness replay:
the immutable scientific baseline predates these new benchmark tools.

## Final release

`final_qualification.json` binds the final numerical checks before the source
archive is created. After archive verification, `final_release.json` records
final counts, resource charges, preservation identities and the qualified source
revision in the campaign directory. This
release concerns selected numerical optimizations. Deferred candidates remain
deferred; full-data performance and final model adequacy remain separate work.

The next step is the user's specification of input and parameter selection.
Selection design must keep lambda, covariance discounts, prior c/epsilon,
covariates, initial values and approximation choices distinct. Approving this
bounded optimization does not approve any full-data fit. Existing reference fits
should be retained until a later approved all-model campaign has been verified
and its replacement results accepted.
