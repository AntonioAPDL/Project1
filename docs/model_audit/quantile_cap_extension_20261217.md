# Bounded exAL numerical continuation: implementation plan and evidence

This implements the [17 December hold review](quantile_hold_review_and_plan_20261217.md).
It addresses numerical iteration of the existing diagnostic specification. Source
acceptance, calibration choices, approximation accuracy and reference replacement
remain separate decisions. The manuscript is unchanged.

## Diagnosis and final decisions

The preserved 300-iteration campaign returned three Gaussian fits and three
quantile pilots. The Gaussian fits and AL-M-T1 q.05 passed their numerical checks;
exAL-U and exAL-M-T1 q.05 remained above the standardized state-mean tolerances.
Their other residual categories passed, their factor integrations were accepted,
and their observed tails continued to contract. There was no active campaign.
An extension of the iteration budget is justified before changing the statistical
specification. Local contraction projections justify finite investigation budgets,
not a convergence theorem or a claim of posterior accuracy.

The following stages are deliberately ordered so checkpoint research does not
delay the two informative reruns, and a numerical pass cannot trigger calibration.

| Stage | Work and acceptance criterion | Bound or decision |
|---|---|---|
| 1. Preserve | Verify hashes of the closed campaign, policies, fixtures, passed AL and Gaussian receipts, and the two prior traces/checkpoints. | Never edit or relabel capped results. |
| 2. Preflight | Exercise actual 48-row U and M-T1 exAL fits for four and five sweeps; require exact prior forecasts/endpoints and equality of the copied fifth sweep to an independent fifth sweep. Test scope rejection and review failures. | Fixed seeds, unchanged inference expressions. |
| 3. Targeted reruns | Cold-start exAL-U q.05 to at most 400 iterations and exAL-M-T1 q.05 to at most 600. Require the same seven residual tolerances, five consecutive complete passing sweeps, accepted factors and independent copied-sweep pass. | Two workers; 1 h U / 3 h M; 4 h package limit. |
| 4. Prefix identity | Compare every completed common trace row through iteration 300 during fitting. After fitting, compare complete predictive checkpoint objects at 150, 200 and 300. | Stop both on any prefix discrepancy; no forecast outcomes or scores. |
| 5. Independent preparation | Derive restart fields from next-sweep dependencies; save only mutable numerical state, guard/monitor counters, identity references and RNG; test atomic bounded serialization and exact split-run replay. Review the covariance/objective derivation separately. | Separate source version; never modify frozen workers. |
| 6. Returned-fit review | Review finite forecasts/inverse transforms, endpoint covariances, warning counts, factors, stopping rule and witness. Preserve capped or failed attempts. | Always stop for review; 39 other quantile fits stay held. |
| 7. Scientific handoff | Specify later numerical coverage and approximation checks; settle scientific source acceptance and a seasonal calibration protocol before a replacement study. | No main calibration or full-history fit authorized here. |

The diagnostic calendar is exactly 2010-01-01 through 2021-01-23 (4,041 dates).
PPT and SOIL enter both directly and through transfer. Lambda=.97, all discounts
.9999, c=1, epsilon=365, direct prior variance=.7, integration orders and predictive
draw count remain the existing diagnostic fixtures. These are not selected values
for the eventual scientific experiment. AL-M-T1 and the three Gaussian results
are reused by bound references, without copying/relabeling them as newly fitted.

The old compact outputs omit the full historical variational state; the new
workers therefore cold-start. Their iteration caps are the only numerical policy
changes. We keep the old controller and pointer available and introduce a distinct
typed extension controller and pointer, rather than resetting an old deadline.

## Resources, efficiency and failure behavior

Both fits run concurrently on the local server with one BLAS/OpenMP thread each,
separate native compilation keys, 8 GiB address-space limits and core dumps
disabled. A 16 GiB available-memory reserve, 30 GiB free-disk reserve and 10 GiB
retention ceiling are checked while the workers run. These conservative bounds
fit the measured ample local capacity. Remote staging would not shorten either
sequential iteration chain and would require additional environment qualification.

The durable detached controller owns the global model-worker lock, logs resources
and receipts, polls every three seconds, and terminates child process groups on
deadline, resource, prefix, worker or signal failure. An incomplete attempt cannot
silently restart, overwrite evidence or reset its deadline. Successful numerical
results also stop for review; the controller contains no expansion launch path.
Repeated cap escalation and looser convergence thresholds are outside this stage.

## Reproduction and monitoring

Implementation:
`scripts/qualify_quantile_extension.py`,
`scripts/check_quantile_extension.py`,
`scripts/check_quantile_extension_predictions.R`.
Current runtime identity will be recorded in
`config/current_quantile_extension_diagnostic.json` after qualification and launch.

```sh
python3 -B scripts/check_quantile_extension.py
python3 -B -m pytest -q tests/python/test_quantile_extension.py \
  tests/python/test_quantile_iteration_campaign.py \
  tests/python/test_real_diagnostic_controller.py \
  tests/python/test_real_diagnostic_supervisor.py
Rscript --vanilla -e 'for(p in c("test_real_diagnostic.R","test_real_diagnostic_report.R","test_quantile_iteration_monitor.R"))testthat::test_file(file.path("tests/testthat",p),stop_on_failure=TRUE)'
```

Runtime snapshots retain exact source-file identities and all reference hashes.
The health checker reads the live state, process groups, completed sweeps, current
prefix equality and Pacific safety deadlines. Safety deadlines are not completion
promises. Measured prior speeds imply roughly 35 minutes for a U cap of 400 and
2 h 39 min for an M cap of 600, including compilation overhead to first order;
earlier numerical stopping is possible. Absolute estimates belong in the launch
record with the actual California start time.
