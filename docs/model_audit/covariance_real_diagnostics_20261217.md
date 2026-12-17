# Conditional covariance: final bounded real-data stage

## Decision and purpose

The completed conditional inverse-Wishart (IW) derivation, dense Gaussian
references, native comparisons and four short synthetic fits answer the algebra
and implementation questions. The earlier real-data campaign used the previous
covariance calculation. It therefore does not answer whether the new calculation
settles numerically on the prepared real inputs. This stage answers that remaining
question with two fits, rather than reopening the earlier 39 held constituents.

This is numerical qualification of the implemented iteration. It does not assess
variational posterior accuracy, forecast skill, seasonal calibration, historical
publication availability, or readiness to replace the article results.

## Fixed experiment

| Case | Reason | Maximum sweeps | Worker time limit |
|---|---|---:|---:|
| AL M-T0, quantile 0.50 | Exact AL scale coordinate; transfer removed in forecasting | 400 | 2 hours |
| exAL M-T1, quantile 0.95 | Structured scale–skewness coordinate; upper tail and retained transfer | 600 | 4 hours |

Both cases use 2010-01-01 through 2021-01-23 (4,041 state dates), 28 future
weather days, the geographically selected western GloFAS proxy (37.05 N,
122.15 W), and the existing NWM/gauge masks. Predictor transforms, antecedents
and scaling are recomputed from the diagnostic history. They are not sliced from
features standardized over the longer 1993 history. The source archives are
permitted solely as numerical diagnostic inputs under the owner's earlier
approval. Full study history remains planned from 1993.

Constants are diagnostic fixtures: lambda 0.97, discounts 0.9999, c=1,
epsilon=365, direct-coefficient prior variance 0.7, 256 predictive draws. They
are neither selected by these runs nor a proposed calibration agreement.
Direct regression and historical transfer remain present; the two cases differ
in forecast transfer as specified above. Every fit starts afresh.

Use `iw_coordinate`, exact RTS lag moments, inverse expected precision in the
state coordinate, and the conditional IW covariance update. State and covariance
blends are one. Legacy state guards and objective-based rollback are disabled
explicitly: the old augmented scalar omits the conditional IW contribution and
cannot certify ascent of this calculation. The conditional prior/entropy term
is reported separately. No full fixed-model ELBO claim is made, because the
historical covariance anchor changes during iteration.

## Execution and checks

1. **Freeze dependencies.** Preserve the input release, spatial handoff, policies
   and exact R/C++/controller identities. Reuse completed mathematical evidence.
   A failed attempt is retained and cannot silently be resumed or overwritten.
2. **Prepare only two frames.** Bind their source and feature identities. Check
   calendars, the selected GloFAS values, unchanged gauge/NWM/weather inputs,
   the common 2010 feature construction, and embedded frame bindings.
3. **Run concurrently.** Two local workers, each with one numerical-library
   thread and an 8 GiB address-space cap. Reserve 16 GiB available memory,
   30 GiB free disk and cap retained output at 2 GiB. The campaign ends within
   six hours; each worker also has its own time and iteration cap. Additional
   cluster allocation would not shorten these two serial iterations enough to
   justify another execution route. No data downloads are required.
4. **Review once after return.** Require finite forecasts and back-transforms,
   symmetric positive semidefinite endpoint covariance, accepted factor
   quadrature, the existing scaled-map stopping screen, and one independently
   copied extra sweep with unchanged accepted state. Recompute the final
   conditional IW update from its consumed state moments and require maximum
   absolute discrepancy at most 1e-10. Record its concentration and exact-lag
   method. Keep warnings and unresolved criteria visible.
5. **Stop at the decision.** A successful screen closes these diagnostics; it
   does not start calibration or the remaining quantiles. A cap, warning,
   quadrature failure or witness discrepancy triggers inspection of the existing
   traces. Do not extend caps or change parameters automatically. The two cases
   do not establish convergence over every quantile, origin or specification.

Retain the input bindings, compact 256-by-28 forecasts, endpoint moments,
iteration traces, copied-sweep evidence and resource receipts. Historical draws
and whole fitted objects stay in memory and are not saved as restart files.
The controller reads no future verification outcomes. On completion it produces
one report and forecast-only plots on the log(1+x) scale; these are constituent
model distributions, not a completed seven-quantile synthesis.

## Execution record and reproduction

The first attempt `covariance_real_diagnostics_20261217_r01` stopped during input
preparation because the feature helper could not locate its dependency. No fit
started. The correction sources that helper with its file location available.
The stopped attempt and its failure evidence remain intact.

A second attempt (`r02`) was stopped when the read-only comparison found that
an omitted argument inherited the precipitation builder's identity-transform
default. It is not accepted diagnostic evidence. The correction explicitly uses
`precip_transform="log1p"`, and the controller now runs the input comparison as
a mandatory gate before launching workers. That gate passed for `r03`: the
calendar and all weather features match the existing 2010 diagnostic exactly;
selected-cell GloFAS history and both embedded model bindings also pass.

The active attempt is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariance_real_diagnostics_20261217_r03`.
Its immutable `campaign.json` binds the exact executed code and policies;
`state.json` records live progress. `input_check.json` is the mandatory prelaunch input comparison. A strengthened
read-only follow-up, `input_check_final.json`, additionally checks every observation
mask, exact NWM forecast preservation and all selected GloFAS forecast members.
Both passed; the pointer binds their exact identities. `decision.json` and `reviews/complete/report.json` appear only
following returned fits and numerical review. The explicit scope and activation
tests pass (42 covariance assertions plus 11 campaign restrictions).

```sh
python3 -B scripts/qualify_covariance_real.py status --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariance_real_diagnostics_20261217_r03
```

A new campaign uses `init` followed by `run`, with a fresh runtime directory.
The controller is single-use and holds the shared model-worker lock. Completion
or failure never schedules an expansion. The runtime's frozen source snapshot,
not a later working-tree revision, defines the executed code.

## What follows

After reading the numerical decision, discuss and freeze the calibration
protocol: eligible origins and withheld testing, season-dependent partial pooling,
a small prespecified candidate set, prior interpretation, common model inputs,
and compact scoring/output rules. Resolve the remaining physical/source claim
dispositions separately; retrospective training-history permission does not
prove physical equivalence or every forecast publication claim. The first
approved calibration batch must exercise its actual settings and longer intended
history. Full reference fits and article replacement still require the owner's
explicit agreement.

Related evidence: [conditional covariance](conditional_forecast_covariance_20261217.md),
[geographic decision](glofas_spatial_decision_20261217.md),
[current plan](current_calibration_planning.md), and
[source dispositions](source_dispositions_20261217.md).
