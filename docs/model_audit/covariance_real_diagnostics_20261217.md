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

The final fitting attempt is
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


## Report-only closeout and final decision

Both prescribed fits returned. The controller finished the exAL worker at
**5:53:58 p.m. Boston time on December 17, 2026** and then stopped during report
construction at approximately 5:54 p.m. The fit receipts and state remain
unchanged. There are **two returned fits, zero remaining fits and zero active
workers** in this campaign.

### Final implementation plan and its outcome

1. **Identify the failure before considering any rerun.** The completed RDS
   results and JSON receipts differ only in decimal serialization of the
   conditional prior/entropy diagnostic: approximately 2.02e-16 relative for AL
   and 4.11e-15 for exAL. Fit convergence, update recomputation, identifiers,
   concentrations and policies agree. This is a reporting comparison issue.
2. **Repair only that comparison.** The entropy scalar accepts at most 64
   machine epsilons of relative discrepancy (approximately 1.42e-14), with no
   broad absolute tolerance near zero. Every other metadata field remains
   numerically exact, allowing JSON's integer/double representation. NaN,
   infinity, malformed values, changed fields or substantive entropy changes
   remain failures. An initial eight-epsilon allowance accepted AL but correctly
   held the larger exAL serialization discrepancy; the final bound and both
   observed decimal examples are regression tested.
3. **Test the relevant change, not the model again.** Twenty assertions pass,
   including decimal round trips and rejection of changed concentrations,
   recomputation errors, method, certification flags and malformed scalars.
   The Python entry point compiles. The completed native and numerical tests
   are reused; no solver is rerun.
4. **Review frozen results through a separate read-only route.** The `review`
   command requires both exact registered constituents and an idle controller;
   verifies the original source snapshot, input/fit dependencies, receipts and
   forecast hashes; and writes to a fresh report directory. The final read-only
   input checker is verified against its previously recorded strengthened check.
   Its documented postlaunch improvement does not alter fitting dependencies.
   The new report code and entry points have their own recorded hashes.
5. **Close and expose the decision.** Both cases pass the existing numerical
   gate, with no hold reasons. The original controller state, its failure log,
   frozen code, fit outputs and policies remain preserved. The current pointer
   links the report-only closeout; the status command reports its passed screen
   alongside the raw historical controller status. No automatic expansion is
   allowed. No new model fit, download, parameter search or article edit occurs.

### Results

| Case | Iterations | Fit time | Warnings | Extra sweep | Final covariance-update discrepancy |
|---|---:|---:|---:|---|---:|
| AL M-T0, 0.50 | 74 | 6 min 45 sec | 0 | Passed | 0 |
| exAL M-T1, 0.95 | 166 | 45 min 59 sec | 0 | Passed | 0 |

Both have accepted factor quadrature, finite forecasts and inverse transforms,
exactly symmetric endpoint covariance, and positive minimum eigenvalues
(3.57e-10 and 3.63e-10 respectively). The small positive eigenvalues warrant
preserving scale-aware covariance checks; their sign alone is not a posterior
accuracy assessment. The copied extra sweep leaves each accepted state unchanged
and continues updating the model. Thus the stopping result is not explained by
frozen parameters. The update recomputation confirms consistency of the
conditional covariance coordinate given its consumed state moments; it is not a
claim of exact joint posterior or global fixed-model ELBO convergence.

The early exAL state-change trend accurately anticipated its eventual stop at
166 iterations. This closes the specific concern motivating the two-case stage.
These two different cases do not isolate an improvement due to the covariance
change, because they are not a controlled before/after skill comparison.

The combined report is under `reviews/report_repair_r02/` in the runtime above:
`report.json`, `decision.json`, `review_provenance.json`, `constituents.csv` and
`diagnostic_forecasts_log1p.pdf`. Both PDF pages were inspected visually. Their
intervals describe each individual quantile-model predictive distribution;
they are not a seven-quantile synthesis or a coverage-validation result.
The raw controller's `STOPPED_FOR_DIAGNOSIS` remains historical evidence of its
report failure; the bound report-only decision is the final numerical outcome.

### Reproduction without fitting

```sh
python3 -B scripts/qualify_covariance_real.py status --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariance_real_diagnostics_20261217_r03

# Use a new output path; existing reports are never overwritten.
python3 -B scripts/qualify_covariance_real.py review --runtime /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariance_real_diagnostics_20261217_r03 --review-output /path/to/new/report_directory
```

### Efficient next decision

Do not run additional numerical pilots merely to occupy free resources.
Proceed to one calibration-design discussion using existing evidence:

* Record the finite remaining source dispositions: the NWM version scope of the
  gauge crosswalk, the four later GloFAS forecast generations, the GEFS
  archive/public-stream inference and recorded exception, and the physically
  distinct NLDAS-to-GEFS precipitation/soil transition. Decide the permitted
  claims and eligible origins rather than repeating collection. These claims
  are not settled by the diagnostic passes.
* Agree the training/calibration/testing chronology and a small candidate set.
  Season dependence should pool information across origins and be defined from
  permitted information, not receive separate unconstrained tuning at each
  cutoff. Check seasonal sample sizes and overlapping forecast windows before
  deciding the complexity that the available origins support.
* Specify primary scores, horizon comparisons, prior interpretation, candidate
  budget, compact retained outputs and a deterministic selection rule before
  reading the reserved testing performance. Keep the eventual 1993-start history
  common across Gaussian and quantile variants.
* Only after agreement, run the first bounded calibration batch using the actual
  selected protocol and intended longer history. It should verify those actual
  runs; it should not restart the generic prerequisite campaign. Reference
  replacement fits remain a subsequent explicitly approved action.

The useful next output is a concrete protocol proposal for discussion. Neither
provider waiting nor an idle solver queue justifies repeated diagnostics. This
closeout does not itself adopt a source, choose a parameter or launch calibration.
