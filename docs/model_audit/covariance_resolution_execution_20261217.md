# Conditional forecast covariance: implementation closeout

December 17, 2026. The [current plan](current_calibration_planning.md) was
implemented through a bounded conditional-covariance candidate, focused
verification and the [finite source review](source_dispositions_20261217.md).
No real-data fit, source adoption, calibration or article replacement occurred.

## Implemented correction

The manuscript's forecast inverse-Wishart prior determines a coherent
conditional coordinate. Both multivariate quantile kernels now have an explicit
option to use **inverse expected precision** in filtering/smoothing and matching
factor concentration in their forecast transition terms. Both R drivers can
update that covariance factor using **exact RTS lag moments**, including the
projection when a product disappears. Concentration progresses from its initial
value to epsilon+1 after the first covariance update and is restored with its
matrices on rollback.

The [derivation](conditional_forecast_covariance_20261217.md) distinguishes
posterior covariance mean, inverse expected precision, IW entropy and adaptive
historical discounting. It does not assert a global fixed-model ELBO. The
Gaussian code already has its own exact-lag/IW-precision calculation, so no
unrelated Gaussian rewrite or rerun was made.

`legacy_plugin` remains the default. The `iw_coordinate` candidate requires a
fresh, bounded offline structured/exact synthetic fit; it cannot be activated
through an old real-data diagnostic manifest. A new real-data/full-history
scope and the calibration specification remain to be agreed. Existing reference
results remain reproducible; the new candidate does not inherit their passes.

## Completed focused checks

| Question | Result |
|---|---|
| IW mean, expected precision, concentration and entropy | 36 R assertions passed, including independent scalar inverse-gamma integration, rectangular dense covariance contrasts and refusal cases |
| Native state coordinate and exact innovation scatter | Both M-T0/M-T1 routes passed independent dense joint references through lead 12, including day 8/9 |
| Maximum native/dense discrepancy | State means 2.32e-10; state covariances 1.85e-10; innovation scatter 8.55e-12; IW moments 7.11e-15 |
| Existing native behavior | 18 legacy reference checks passed, nine per forecast structure |
| Actual AL/exAL driver wiring | Four short, 48-row fits passed, retaining two direct coefficients and 28-day forecasts; consumed covariance update error zero |
| Actual default legacy behavior | One retained-baseline control passed: all 28 compared blocks were identical, maximum scaled error zero, matching missing-value masks |
| Data and approval boundary | Zero real-data fits, zero full-history fits, no accepted-source promotion, no calibration settings selected |

The four candidate cases were AL-M-T0 q.50, exAL-M-T0 q.05, AL-M-T1 q.95 and
exAL-M-T1 q.50. Each had four sweeps and finite predictive draws, with zero
recorded R warnings. **These are short capped integration tests, not convergence
or forecast-calibration evidence.** Their fitting times after cache reuse were
10.275, 35.020, 12.761 and 67.295 seconds, respectively.

Native checks used two workers, one numerical-library thread per worker and
4 GiB per-process address-space bounds. Cold native compilation/reference checks
took about 64–67 seconds per route, with peak resident memory around 1.60 GiB.
The corrected driver groups took 47.39 and 82.11 seconds with peak resident
memory about 0.56 and 0.49 GiB. Four retained forecast files total **65,861 bytes**;
the development package, including reusable compiled code and failed attempts,
occupied about 290 MiB before final source/receipt additions. No historical
input archives were copied or downloaded.

## Development corrections and avoided repetitions

The first two driver attempts correctly refused the candidate because the
existing scripts represent inactive damping by `NA`, while the new check
initially required literal one. The implementation now recognizes that existing
undamped branch; finite damping below one remains refused. Updated unit tests
and all four actual candidate cases passed. Original attempts are preserved.

The first legacy comparison stopped on intentional missing-value placeholders.
Its corrected comparison checks matching masks and finite values separately.
The selected comparison blocks are retained for future read-only review; the
successful result is exact, not a relaxed numerical tolerance.

Compiled kernels were reused for these corrections. Native algebra checks were
not repeated after the damping representation change: the original module was
preserved and seven mathematical/guard function bodies were verified unchanged.
The changed driver-control function was checked by the new unit and integration
tests. No other 39-case diagnostic queue, production checkpoint project or
full repository test campaign was launched.

The updated theory document compiled successfully to a six-page PDF. This was
a check of the changed theory source, not a rebuild or edit of the article.

## Source discussion and stopping point

The owner allowed documented retrospective training histories, then asked how
that differs from reconstruction with earlier-issued forecasts. The source
review now distinguishes **gap filling/proxies** from **historical numerical
editions**. Existing version matching, earlier-issued fills and labelled lead
exceptions remain unchanged. No input or accepted-source manifest was modified
while clarifying the additional historical-edition assumption.

This assumption does not itself resolve physical representation, such as the
known GloFAS/gauge drainage-support difference. Remaining input dispositions
must identify their actual predictor roles and claims. Repeating numerical
mapping cannot settle those questions.

Next, clarify those finite source/claim dispositions and agree the calibration
specification. Reuse the successful mathematical/component evidence. The first
eventual approved calibration batch must check its actual method, parameters
and 1993-start dimensions before wider release. No blanket additional real-data
diagnostic campaign is required by this closeout.

## Evidence and reproduction

The runtime root is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/covariance_resolution_20261217_r01`.
Its `execution.json` binds selected reports, frozen changed/dependent sources,
the original native-test module and resource limits. The same
[small execution index](covariance_resolution_execution_20261217.json)
is tracked with this document; numerical arrays and compiled products stay
outside Git.

Selected reports are:

* `native_drop/report.json`, `native_keep/report.json`;
* `driver_drop_r02/report.json`, `driver_keep_r02/report.json`;
* `legacy_actual_driver_r02/report.json`;
* `native_dependency_reuse.json`.

The [method document](conditional_forecast_covariance_20261217.md) gives focused
reproduction commands. The legacy control is separately reproducible with
`scripts/check_quantile_covariance_legacy.R REPO NEW_OUTPUT MATCHING_NATIVE_CACHE`.
Its baseline receipt identifies the retained pre-change capture. Reproduction
needs the bound 48-row fixture release; none of these commands authorizes
real-data or replacement fitting.
