# Quantile numerical qualification before calibration — 16 December 2026

## Decision and scope

Complete the numerical investigation at the already approved diagnostic origin,
2021-01-23, using observations from 2010-01-01 (4,041 historical dates). Preserve
the earlier 150-sweep campaign and every returned fit. Use a new, independently
identified campaign for additional runs. This is an implementation qualification,
not a calibration experiment, historical-source adoption, or replacement of the
article's results. No full-history fitting or manuscript edits are included.

The owner authorized this stage on 16 December, after explicitly allowing these
archives for numerical diagnostics and the structured/exact scale–skewness
candidate. The next scientific decisions remain pending: source acceptance,
seasonal validation design, predictors, lambda, discounts, and prior settings.

## Audit findings and interpretation

The previous campaign returned 21 of 45 constituents: 3 Gaussian fits and 18
quantile fits. Twelve met its recorded stopping criteria; nine quantile fits
reached 150 sweeps. No worker crashed or remained active. Forecasts and endpoint
covariances passed the finite-value checks; all 18 final quantile factor
integrations were accepted. Twenty-four quantile constituents were unstarted.
See [the retained health review](real_data_diagnostic_health_20261216.md).

Those facts justify additional numerical investigation, not declaring the
approximation accurate. The nine capped traces have decreasing legacy objective
values. The earlier [theory audit](quantile_theory.tex) already distinguishes
discount-based state evolution and covariance shrinkage from coordinate ascent
on a single certified full-model evidence lower bound (ELBO). In particular,
the native state objective and covariance conventions require a separate
derivation before claiming an exact full-model ELBO. Relabelling the trace does
not resolve that theoretical question; it prevents using an unsupported
monotonicity claim as a stopping requirement.

Two further weaknesses occur in the existing stopping summaries:

* The difference between squared norms of consecutive state means can be small
  even when the vectors move substantially; it also depends on series length
  and measurement units.
* Mean parameter changes across products can cancel. A stable average need not
  imply stable product-specific factors.

Retain those quantities as legacy diagnostics. Add direct checks of the actual
implemented iteration. Do not change a statistical update merely to improve the
appearance of the objective trace. Numerical stability, posterior approximation
accuracy, predictive calibration, and forecast skill remain distinct questions.

## Final sequence and acceptance criteria

| Stage | Work | Required evidence and consequence |
|---|---|---|
| 1. Preserve | Freeze the old campaign, manifests, settings, input identity and source state. Work in an isolated Git worktree. | Old results, source snapshots and article remain unchanged. New failures are retained in distinct attempts. |
| 2. Observe | Record state means/covariances, forecast segments, innovation covariances, latent moments, scale–skewness moments and per-source parameter changes at each sweep. Independently expand the observed-cell objective at checkpoints. | Expansion must match existing arithmetic; label its state contribution as a legacy proxy. Do not assert a full-model ELBO or posterior accuracy. |
| 3. Qualify observer | Check equal-norm movement, measurement-scale changes, source cancellation, missing masks, unchanged random-number streams and copied-sweep isolation. Run actual fixtures with 48 historical dates for exAL-U, AL-M-T1 and exAL-M-T1 at 4 and 5 sweeps. | Four-sweep forecasts, controls and endpoints must exactly reproduce retained fixtures. A copied fifth sweep must exactly reproduce an independently fitted fifth sweep. Bind the exercised source files to receipts. |
| 4. Difficult pilots | Independently cold-start exAL-U q.05, AL-M-T1 q.05 and exAL-M-T1 q.05; maximum 300 sweeps each. Preserve forecasts at 150/200/300 or numerical termination. | Apply the prespecified rule below and one additional sweep on a deep copy. All three must pass before automatic expansion. Otherwise hold with residuals, objective terms and resource evidence. |
| 5. Consistent coverage | If all pilots pass, complete all 42 quantile constituents (6 variants × 7 quantiles) under the same numerical rule, reusing the three pilots. | Rerun the nine earlier passing quantile constituents too: their previous termination does not establish the new criterion. Reuse all 3 unchanged Gaussian results, subject to exact common-input identity and hash checks. No Gaussian refits are needed for this stopping-only change. |
| 6. Review/export | Check finite forecasts/inverse transforms, endpoint covariance, accepted quadrature, warnings, direct-regression/transfer specification and witness evidence. Assemble complete seven-quantile forecasts in compact diagnostic format. | All outcomes retain diagnostic status. No verification observations, forecast scores, parameter selection or production promotion enter the gate. |
| 7. Scientific handoff | Discuss numerical evidence, unresolved objective derivation, source readiness and approximation-validation needs. | Agree a separate calibration protocol only after review. Simulation-based recovery, suitable small exact/MCMC references and predictive-coverage assessment remain further work; fixed-point checks cannot substitute for them. |

## Explicit numerical policy

The opt-in policy is `scaled_map_v1`. Existing callers retain their original
stopping condition unless they explicitly request this policy. The implemented
state, latent and factor updates and their guards remain unchanged. The adapted
loop and policy are saved with each fit; legacy flags remain independently
recorded even if they disagree with the new condition.

Declare these tolerances before inspecting the new real-data pilots:

| Consecutive-sweep residual | Threshold |
|---|---:|
| State mean RMS, divided coordinatewise by the larger marginal posterior SD | 1e-4 |
| Maximum such standardized mean change | 1e-3 |
| Maximum relative Frobenius covariance change, across dates/segments and innovation blocks | 1e-4 |
| Relative scale-mean change, separately for every source | 1e-4 |
| Skewness-mean change divided by max(1, old magnitude, new magnitude), separately for every source | 1e-4 |
| Maximum consumed scale–skewness moment/entropy change, divided by max(1, old magnitude, new magnitude) | 1e-4 |
| Maximum relative consumed latent-moment change on the unchanged finite-data mask | 1e-3 |

All conditions must hold for five consecutive complete sweeps, with at least ten
sweeps overall. Initialization is not compared with the first sweep because its
state dimensions can differ; comparison starts between completed sweeps. The
variance denominator has an explicit numerical floor. Thresholds are numerical
resolution choices, **not bounds on posterior error**. No passing threshold will
be chosen using future forecast performance.

At termination, run one additional implemented sweep on a deep copy, preserving
the original state and RNG stream. Require the same residual screen, an actual
state update and no scale–skewness freeze. Do not replace the returned fit with
the witness. A small residual with a temporarily held state cannot qualify a
fit. This extra sweep is explicitly budgeted beyond the 300 retained-fit limit.

If the pilots reach the cap or a guard invalidates the witness, the controller
holds. The next analysis identifies the dominant residual blocks and examines
the implemented update, conditioning and objective components. It does not
automatically loosen tolerances, change priors, increase statistical flexibility
or expand the campaign. Any further numerical intervention gets new evidence
and a separately identified attempt.

## Resource and storage decisions

The audit found 64 local CPUs, roughly 386 GiB available memory and about 268 GB
free on `/data`. Three independent pilots can therefore run concurrently with
one BLAS/OpenMP thread per fit and isolated native compilation caches. After a
passing pilot gate, use at most six independent workers. Each child has an
8 GiB address-space ceiling, zero core-file limit and a two-hour deadline. The
controller reserves 48 GiB available memory, at least 30 GiB free disk, a 10 GiB
retained-campaign cap and a 24-hour campaign deadline. It owns the shared model
worker lock, preventing another controlled campaign from competing silently.

Hummingbird batch SSH was verified again. Local capacity already exceeds this
campaign's needs; duplicating software, compilers and data remotely would add
qualification and transfer work without helping a three-case pilot. Local
parallelism is the preferred use of resources at this stage. A later large
campaign can qualify a remote worker against the same frozen fixtures first.

Retain forecast draws only (256 × 28 per constituent), endpoint summaries,
effective controls, input/source hashes, numerical trace rows, factor summaries,
checkpoint predictions, witness summaries and receipts. Do not save historical
posterior draw arrays or complete restart workspaces. The cold restarts are
necessary because the previous compact results did not retain sufficient
historical variational state for an exact continuation.

## Reproduction and operational checks

Implementation:

* `R/calibration/quantile_iteration_monitor.R`: residuals, observed-cell objective
  decomposition, explicit numerical policy and copied-sweep witness.
* `scripts/run_quantile_audit_integration.R`: explicit opt-in adapter, saved
  executed expression, unchanged statistical coordinates.
* `scripts/check_quantile_iteration_fixture.R`: exact old-fixture parity and
  independent fifth-sweep comparison.
* `scripts/qualify_quantile_iteration.py`: immutable source snapshot, shared
  input preparation, bounded process pool, pilot gate and conditional expansion.
* `R/calibration/real_diagnostic_report.R`: read-only review, Gaussian reuse
  checks and compact forecast exports.

Run the focused unit tests and six actual small fixture executions first. Then
initialize a new runtime using the held runtime and fixture-proof directory:

```sh
python3 -B scripts/qualify_quantile_iteration.py init \
  --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_iteration_20261216_r02 \
  --old-runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/real_data_diagnostic_20261215_r01 \
  --fixtures /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/iteration_fixture_20261216_r03
```

Launch the **frozen** controller from that runtime's `source/scripts` directory;
save its PID and durable supervisor log. Read `state.json` for live progress and
verify with its `status` command. Checkpoint decisions live in
`pilot_decision.json` and, only after expansion, `completion_decision.json`.
Receipts and source manifests use SHA-256; source mutation, missing evidence,
timeouts, warnings or numerical failures cannot silently promote an output.

Before handoff, record actual tests, runtime identity, processes, returned and
remaining counts, resource use and any departures from this plan in the
execution note. Commit reviewed code/documentation and the diagnostic pointer;
keep large local data out of Git. The article repository is outside this change.
