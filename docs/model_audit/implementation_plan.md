# Execution plan and decisions

This implements the staged investigation authorized on 2026-12-05. The aim is
to distinguish incorrect calculations, approximation error and poor predictive
performance before undertaking expensive publication refits. The current article
and its reported results are preserved. The execution summary records completed
experiments; this document specifies their purpose and acceptance criteria.

| Stage | Work and evidence | Acceptance or decision |
|---|---|---|
| 1. Preserve and identify | Isolated Git worktree; source hashes; article hashes; nine-model register; actual driver/function map | Every calculation has a named implementation and mathematical target; existing campaigns are not reused as output directories |
| 2. Specify Gaussian models | Dedicated normal–inverse-gamma univariate and independent-factor multivariate derivations; explicit transfer, member, dimension and covariance conventions | Distinct models are compared under their own assumptions; adaptive discount updates are distinguished from fixed-model CAVI |
| 3. Verify deterministic calculations | Direct joint-precision reference; scalar conjugate reference; exact IG/IW identities; actual R/C++ smoothers; complete member loadings; lag covariances | Means, marginal and adjacent-time covariances, residual sums and innovation scatter agree at specified test tolerances |
| 4. Correct demonstrated errors | Minimal fixes accompanied by failing examples and regression tests; returned-factor refresh and diagnostics; complete predictive projections | A correction follows a mathematical counterexample; convergence labels are not improved merely by changing output diagnostics |
| 5. Assess approximation separately | Independent Gaussian posterior integration; actual non-conjugate coordinate optimization versus independent target, curvature and 2D quadrature | Numerical integration is stable; approximation differences are measured, not required to vanish |
| 6. Bounded Gaussian simulations | Five paired series, three variants, changing source availability; fixed common discounts and prior concentration | All baseline cases meet the declared numerical gate before real-data work; five repetitions remain exploratory |
| 7. Narrow sensitivity | Same first series, one common-discount change and one history-length-dependent concentration change | Retain every result and status; no selection of a winning setting |
| 8. Bounded real-data diagnosis | Cold starts using 2010 onward, one archived scored origin, three Gaussian variants; terminal historical univariate filter through 2022-12-25 | Date restrictions checked before numerical use; full diagnostics, predictions, timing and resource records retained; incomplete fits remain explicit |
| 9. AL/exAL correspondence | All six variants mapped; actual legacy augmentation, entropy, transformed targets, member kernels and synthesis tested | Component evidence is identified precisely; no claim of six complete posterior-equivalence studies |
| 10. Record and decide refits | One findings register and execution summary, with source/configuration hashes, commands and dependencies | Distinguish necessary replacement fits from further theoretical or approximation work; no automatic article replacement |

## Decisions that refine the earlier plan

- The independent Gaussian reference holds the covariance sequence fixed. It
  does not reproduce adaptive covariance updates and call that independent
  validation. Actual adaptive fits are checked separately for stability and
  returned-factor consistency.
- Verification includes the model builders' observation loadings, not only
  correct filtering conditional on supplied matrices. A final check found that
  the univariate builder omitted seasonal loadings, leaving three declared
  rotations unobservable. The preliminary real-data phase was stopped, a direct
  observability regression was added, and the staged evidence was restarted on
  the corrected specification.
- A zero transfer mean is insufficient for a T0/T1 equivalence test; transfer
  variance, cross covariance, loadings and transitions also matter.
- The conjugate common-scale univariate posterior and independent-factor
  multivariate posterior need not coincide. Comparisons first identify matching
  assumptions.
- Real-data lags are rebuilt within the allowed period. Losing three warmup days
  gives a common effective start of 2010-01-04, rather than importing earlier
  observations or fitted states.
- The scored origin is 2022-05-11, an existing archive with a complete 28-day
  verification period inside the boundary. December 25 is the terminal historical
  reference, not a scored origin requiring later observations.
- Discounts 0.9999 and 0.99999 are controlled common settings. Seven discount
  groups change together in that single sensitivity experiment; this is not a
  block-specific sensitivity decomposition or a performance guarantee.
- The baseline forecast-covariance concentration is fixed at 100. A separate
  first-series experiment restores the historical-length-dependent default,
  isolating its effect from the baseline configuration.
- Current forecasts are scored on their explicit log1p scale using the empirical
  predictive-distribution CRPS. These diagnostic scores do not replace the
  article's existing definitions or numbers.
- Gaussian and non-conjugate posterior integration is used where a small
  mathematical target permits it. No full-data MCMC study or full legacy
  quantile-grid campaign is claimed or started.

## Stop and expansion rules

An independent-reference failure stops dependent experiments. A demonstrated
formula or indexing defect receives a small reproducer, a local correction and
an affected regression rerun. A known approximation difference is quantified
before considering a redesign. A time or iteration limit is retained as an
incomplete numerical result. Poor scores after correct calculations are evidence
about that fitted model, not proof of another software error.

Commands run serially with one numerical-library thread, explicit configuration,
isolated temporary directories and a 900-second per-command limit. Process groups
are terminated together on a time limit. Each attempt retains its log, status,
elapsed time, peak memory when available and implementation hash. New numerical
sources or settings invalidate the deterministic and simulation gates.

Further large refits require the corrected sources and explicit specifications
identified in the execution summary. They are a later research stage; nothing in
this audit promotes diagnostic outputs to publication authority.
