# Quantile sampling, synthesis and selected postprocessing

Date: 2026-12-06. These checks use deterministic synthetic inputs and fresh
external output directories. They preserve publication results.

## Interior quantile knots

The installed `exdqlm` 0.4.0 export is `quantileSynthesis`. Its interior-interval
predicate excludes exact lower knots, leaving zero values at those grid points.
An identical positive point-mass fixture fails on grids 199 and 1001 in the
[baseline receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/baseline_prediction_r02/evidence.json).
This is a construction error, independent of model fitting.

The repository resolver selects the available export and repairs the uniquely
identified predicate in a private closure. The installed namespace is preserved.
Corrected method/cache tags have a `v2` suffix. The
[corrected suite](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/quantile_model_audit_20261206_r01/corrected_prediction/evidence.json)
passes all eleven rows: constant distributions on three grids, seed replay,
nondecreasing adjusted anchors, orientation, saved-object replay, three score
normalization identities, and the actual repository sample-cube wrapper.
Namespace preservation and exact knots also have selected regression coverage.

For sorted draws `x[1],...,x[m]`, the quantile-grid score using levels
`i/(m+1)` and coefficient `2/m` exceeds exact empirical-distribution CRPS by
`P/[m^2(m+1)]`, where `P=sum(i<j)(x[j]-x[i])`. The deterministic checks verify
this identity for `m=3,11,127`. They preserve the article's score normalization;
they do not silently equate distinct finite-sample scores.

## Actual selected post driver

Every selected post receipt has thirteen passing rows, including the required
model-specific synthesis and independently recomputed scores/dates. Driver
process completion alone is not the acceptance criterion.

| Witness | Saved objects | What was checked |
| --- | --- | --- |
| AL-U and exAL-U, final attempts | Actual native-fit/sample/save objects at probabilities .05 and .50 | Byte-identical copies passed through the selected repository driver, synthesis, verification, figure/score outputs and required gate |
| AL/exAL M-T0 and M-T1 | Seven independently constructed serialization fixtures per route | Actual driver handling of all seven probabilities and output contracts; these are not seven native fits |
| exAL M-T1, 28-day case | Independent seven-object fixture with forecast horizons 28 and 12 | Longer supported horizon, date identity, synthesis, score and artifact handling |

Exact receipt paths and scopes appear in
[route coverage](quantile_execution/route_coverage.csv) and
[current evidence](quantile_execution/current_evidence.csv). The actual fits use
48 synthetic historical days and horizons 12/8. The U lower-tail fits are
four-iteration sampling witnesses; they do not establish convergence. Additional
nonmedian M-T0 policy replays are fit-only evidence, separate from this table.

The [native sampling findings](quantile_sampling_findings.md) establish why
independent advancing streams and explicit checkpoint state were necessary.
All six median routes now capture R and native RNG state at initialization,
iteration exit and after sampling, together with effective configuration.

Every publication root contains candidate seven-constituent predictive cubes.
Their source/probability/date identities must be verified before a separate
resynthesis comparison. This audit neither overwrote those caches nor inferred
that fitted factors survive from the presence of predictive draws. A synthesis
correction cannot repair the identified inference errors. Full posterior
accuracy, historical numerical impact and full seven-native-fit postprocessing
remain outside these specific witnesses.
