# Quantile pilot closure and proposed continuation

**Checked 17 December 2026, 07:38 Pacific Standard Time (California).** Nothing
is running. The controller closed at **14:40:55 PST on 16 December**, holding
the larger queue after two exAL pilots reached their iteration limits. Waiting
will not advance this campaign. This supersedes yesterday's running estimates.

## Exact accounting

| Component | Returned | Numerical checks passed | Running | Still unstarted |
|---|---:|---:|---:|---:|
| Gaussian variants, verified reuse | 3 | 3 | 0 | 0 |
| AL multivariate with transfer, q.05 pilot | 1 | 1, at 222 iterations | 0 | 0 |
| exAL univariate, q.05 pilot | 1 | 0, capped at 300 | 0 | 0 |
| exAL multivariate with transfer, q.05 pilot | 1 | 0, capped at 300 | 0 | 0 |
| Other quantile constituents | 0 | 0 | 0 | 39 |
| **Registered total** | **6 / 45** | **4 / 45** | **0** | **39** |

There are **39 unstarted registered fits and two unresolved returned fits**.
The proposed next package requires two targeted diagnostic reruns before
releasing those 39. The older results remain preserved, not deleted or counted
twice. Nine small implementation fits and 92 automated checks passed earlier;
they are separate from these real-data counts. Input collection for the 51
numerical origin views is complete, with scientific acceptance still separate.

## What the completed outputs establish

All six returned outputs have finite forecasts and finite inverse transforms.
Endpoint covariances pass their symmetry/positive-semidefinite checks, all three
quantile pilots have accepted final factor integrations, and no worker crashes
or R warnings were recorded. The copied extra sweeps actually updated the state,
did not freeze scale/skewness and left the original fits unchanged. The two exAL
copied sweeps nevertheless remain above the state-mean thresholds.

At 150 iterations, **all three pilots exactly reproduce their earlier saved
256-by-28 forecast matrices**, with maximum absolute difference zero. This
strengthens the earlier small-fixture parity evidence: the new monitoring has
not altered fitting or prediction arithmetic through that real-data checkpoint.
No verification observations or forecast scores were read for this review.

The AL pilot passed in 18.7 minutes, exAL-U returned after 26.0 minutes, and
exAL-M returned after 79.2 minutes. The final multivariate health traces contain
zero nonfinite-state flags and no scale–skewness freeze. The AL reciprocal-latent
flag remains the previously documented finite-value diagnostic, not a new crash.
Disk space is healthy: roughly 267 GiB available on `/data`, with only about
0.22 GiB retained by this campaign. Resource exhaustion did not cause the hold.

## Specific numerical obstacle

The table gives the largest residual in each category, divided by its declared
tolerance. A value above one fails; five consecutive complete sweeps and the
copied extra sweep are required.

| Residual category | AL-M-T1 at 222 | exAL-U at 300 | exAL-M-T1 at 300 |
|---|---:|---:|---:|
| Standardized state-mean RMS | 0.817 | **1.289** | **13.458** |
| Maximum standardized state-mean change | 0.216 | 0.331 | **3.741** |
| State/innovation covariance change | 0.018 | 0.085 | 0.404 |
| Relative scale-mean change | 0.001 | 0.076 | 0.374 |
| Scaled skewness-mean change | 0 | 0.144 | 0.639 |
| Consumed factor-moment change | 0.001 | 0.191 | 0.912 |
| Consumed latent-moment change | 0.100 | 0.129 | 0.774 |

Thus the unresolved part is continued movement in state means, not rejected
factor integration, nonfinite forecasts or failed endpoint covariance. The
univariate case is close to the threshold; its legacy stopping rule already
passes. The multivariate case is farther away but continues to contract.

For windows of 25, 50 and 100 final iterations, least-squares fits of log residual
against iteration give almost identical projected first crossings:

* exAL-U: approximately **311.2 iterations**, before the consecutive-sweep
  requirement and extra copied sweep.
* exAL-M-T1: approximately **463.1–463.3 iterations**, before those requirements.

These are local extrapolations, not guarantees. They support a finite cap-only
diagnostic extension before changing statistical settings or assuming a faulty
model update. They do not prove that every update or approximation is correct.
The strict tolerances are the declared diagnostic profile, not a mathematically
unique optimal stopping rule or a bound on posterior approximation error.

Checkpoint empirical forecast quantiles also change between 200 and 300
iterations: the largest absolute differences on the log(1+x) scale are roughly
0.014 for exAL-U and 0.009 for exAL-M. These are descriptive comparisons of
256-draw samples, with Monte Carlo uncertainty; they do not establish forecast
equivalence, predictive coverage or forecast skill.

## Recommended next package

1. **Freeze this closure and prepare a new numerical campaign.** Preserve the
   current source snapshot, cap results, receipts and failed gate. Do not modify
   the existing campaign, reset its deadline or mark capped fits as passed.
   Keep the same diagnostic data, observation masks, source versions, predictors,
   direct-regression/transfer structure, lambda, discounts, prior settings and
   factor-integration controls. Continue using only 2010 through 2021-01-23.

2. **Implement only the declared numerical extension first.** Propose maximum
   budgets of **400 for exAL-U and 600 for exAL-M**, retaining every convergence
   tolerance, five consecutive passing sweeps and the independent copied sweep.
   Review the scope guards and per-route cap explicitly. Test on small fixtures
   that changing the cap preserves the common iteration prefix and predictive
   RNG sequence; require exact real-data 150/200/300 prefix parity during the
   reruns. No statistical or source-acceptance change belongs in this package.

3. **Run the two cases concurrently on the local server.** The current compact
   outputs omit full historical variational state, so they cannot resume these
   fits exactly; the first reruns must cold-start. Reuse the qualified AL pilot
   and all three Gaussian results. Allow one BLAS thread and at most 8 GiB
   address space per worker, with a one-hour univariate timeout and a three-hour
   multivariate timeout. Use a new four-hour package deadline, isolated caches,
   immutable sources, resource monitoring and compact outputs. The existing
   two-hour worker limit is inadequate for a possible 600-iteration cold run.
   There is ample local capacity; remote software qualification would add work
   without shortening these two sequential iteration paths.

4. **Use the fitting time for independent preparation.** Design a compact exact
   restart checkpoint containing the complete mutable variational state,
   numerical/guard counters, policy identities and RNG state, excluding sampled
   historical paths and reproducible static inputs. Derive its required fields
   from actual next-sweep dependencies, measure size, and prove saved/restored
   continuation equals an uninterrupted small fit. Retain one latest checkpoint
   with atomic writes and an explicit measured storage cap. Keep this development
   separate from the frozen workers; it need not delay the cap-only reruns.
   Independently review the state-prior/covariance objective derivation, without
   changing updates just to make the legacy objective monotone.

5. **Review the two returned fits before expanding.** Require all existing
   numerical, factor, finite-value and covariance checks. If both pass, plan the
   remaining 39 constituents with the same numerical tolerances and explicitly
   declared route-specific iteration budgets. Preserve the already qualified
   outputs. Do not count forecasts from capped constituents as qualified, and
   do not automatically loosen thresholds or increase caps indefinitely if a
   new limit is reached. A persistent plateau, cycle or inconsistent copied
   sweep requires a focused implementation/theory investigation.

6. **Only then address the scientific handoff.** Review complete seven-quantile
   syntheses, source acceptance, approximation-validation evidence and the
   seasonal calibration protocol before approving main calibration or
   full-history reference replacements. Numerical convergence and posterior
   approximation assessment remain separate. The VI evaluation literature
   discusses joint-approximation and simulation-based diagnostics; none has
   been performed by this numerical hold review. See
   [Yao et al. (2018)](https://proceedings.mlr.press/v80/yao18a.html).

## ETA and immediate recommendation

**There is no active-job completion ETA: the campaign is stopped.** After the
new package is implemented, checked and launched, measured speeds suggest:

* exAL-U at a 400-iteration cap: approximately **35 minutes**; it may stop earlier.
* exAL-M at a 600-iteration cap: approximately **2 hours 39 minutes**; a crossing
  near the projected iteration would shorten this, but is not guaranteed.
* In parallel, allow **roughly 2–3 hours after launch**, plus implementation and
  preflight checks. An absolute California finish time should be given when an
  actual launch time exists, not while the queue is held.

**Do not wait for automatic progress. Prepare the narrow continuation package;
keep the 39-fit expansion and calibration held.** The two targeted reruns and
the independent checkpoint/theory work can run in parallel after preparation.
This review itself launches no fitting, calibration or article changes.

## Reproduction

The [analysis identities](quantile_hold_analysis_20261217.json) bind the frozen
health capture, returned-fit review and residual projections. Reproduce without
fitting:

```sh
python3 -B docs/model_audit/quantile_hold_20261217_reproduce.py \
  --audit /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_iteration_health_20261217_r01
```

The standalone residual figure is retained at
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_hold_analysis_20261217_r01/state_residuals.pdf`.
Its dashed segments are heuristic extrapolations. The source campaign and
[earlier qualification plan](quantile_iteration_qualification_20261216.md)
remain unchanged; this is a proposed successor, not a silent extension.
