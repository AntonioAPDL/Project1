# Pre-calibration preparation and qualification

This implements the [refined plan](precalibration_qualification_plan_20261215.md)
and stops before agreeing any calibration protocol. The existing article,
reference results, current 51-origin numerical input release and historical
source-availability policy are preserved. No real-data solver run, parameter
selection, assessment ranking or full-data replacement fit is authorized here.

## Audit and the work actually needed

The December 8 consumer execution already qualified bounded examples of all
nine models, including 42 quantile constituents and compact readback. The
preceding recommendation understated that completed work. Its retained source
snapshots and numerical evidence remain intact; they are not relabelled as new
checks. The old current-code replay refuses three subsequently changed shared
input modules. The new qualification exercises their current scalar-weather
format with actual masked fitting and forecast production.

The active model kernels and coordinate order were not rewritten. The new
synthetic worker runs their existing procedures through the fitting endpoint,
constructs predictive observations, and saves forecast-focused results. Its
in-memory quantile capture intercepts only the existing adapter's initialization
and loop-exit save/read calls. It performs no terminal parameter refresh and
does not sample historical quantile latent paths. The unchanged Gaussian fitter
still constructs its bounded historical state draws in memory; those arrays
are not persisted by the worker. This is a retained-output improvement, not a
claim that fitting has become independent of historical sample size.

All runs retain direct regression and transfer. M-T0 removes forecast transfer
while retaining direct regression. Univariate quantile forecast innovations
follow recursive historical discount evolution. NWM contributes through day
eight; its later absence never becomes a padded observation. The new forecasts
represent marginals, not joint trajectories.

The final selected checks passed **1,014 R assertions and 18 Python cases**.
The nine compact output directories total **1,004,694 bytes (0.958 MiB)**.
The whole qualification retained about **216.2 MiB**, including frozen code,
compilation products, six disk-reference captures and the failed export.
The maximum reported process resident memory was about **1.55 GiB**, including
cold native compilation. Main-worker elapsed time totaled about **20 minutes**;
reference controls and export are additional. These are fixture measurements.

## Executed qualification

The bound machine handoff and current entry point are in
[`current_precalibration_preparation.json`](../../config/current_precalibration_preparation.json).
They distinguish the new bounded evidence from the older execution and from
the still-unaccepted real-data sources.

| Component | Qualification and limits |
|---|---|
| Actual main fitting | Three Gaussian and 42 quantile constituents; 48 synthetic historical states and 28 forecast days, with source-specific gaps and an all-source missing day |
| Quantile coverage | All six AL/exAL variants at .05, .20, .35, .50, .65, .80 and .95 |
| Capture equivalence | Six separate disk-reference fits, spanning all six quantile routes and central/tail probabilities; prediction, endpoint mean/covariance and effective controls must agree exactly |
| Compact production | Nine automatic final outputs; saved predictions, final quantiles, scores, endpoint summaries, effective controls and reproducibility identities |
| Independent scores | Pairwise finite-ensemble CRPS and the weighted-interval expression independently checked against stored scores |
| Missing verification | Eighteen sidecars: nine models at eight and 28 days; deliberate exclusions give 7/8 and 26/28 cases, with identical case identities across methods |
| Focused component tests | Existing mapping, daily-calendar, Gaussian/quantile missing-observation, handoff and compact tests; new masked-verification and controller fault checks |
| Recovery | Completed jobs require content-verified receipts; explicit new attempts preserve interruptions; partial receipts and changed sources cannot be silently accepted; a live duplicate controller was refused |

Gaussian multivariate fits have three sweeps and quantile fits four. Their
iteration-cap statuses and warnings remain recorded. Passing internal numerical
quadrature is distinct from convergence of the variational iteration, posterior
accuracy or predictive calibration. The full-data structured-factor guard is
unchanged. The separately documented older unsupported diagnostics are not
certified by this execution.

The separate `precalibration_development_20261215_r00` directory preserves two
early synthetic worker attempts. Its Gaussian example completed; its quantile
example completed fitting but correctly refused forecast production because
the new wrapper had omitted the explicit direct-regression environment settings.
Those settings were supplied and actual fitted identity remained mandatory.
Neither attempt is counted among the selected 45 main and six reference jobs.
Later controller-only refinements cover partial receipt recovery, execution
from a retained source tree and compilation-cache reuse; their fault tests are
separate from the frozen numerical worker evidence.

The first export stopped because its independent raw-scale score check used an
unscaled absolute tolerance of `1e-12`. The first failing discrepancy was
`1.818989e-12`, with maximum scaled discrepancy `5.088333e-15` for that output.
The corrected check uses `abs(error)/max(1, abs(reference)) < 1e-12`; the final
all-nine maximum was `1.270763e-14`. Forecasts, fitting and score definitions
were unchanged. A separately frozen exporter wrote `compact_r02`, preserving
the failed `compact` directory and its evidence. All 45 worker result and
receipt hashes remained unchanged; no solver was rerun for this correction.

Predictive state sampling, scale/skewness sampling and observation noise retain
their declared RNG sequence. The compact records retain final predictive draws;
they do not substitute location draws for observations. Endpoint summaries are
native parameter/state summaries, not predictive intervals. Parameter plotting,
exact restart and unrestricted resynthesis remain unqualified.

## Verification exclusions and retention

The original compact scorer requires finite verification at every target. The
new [verification module](../../R/calibration/verification_scores.R) writes
separate immutable score records instead of changing the old forecast schema.
It requires the full forecast calendar, explicit eligibility and an exclusion
reason for every absent target. Only eligible targets contribute scores; their
original leads and dates remain attached. No eligible cases produces an
explicit empty result, not a zero score. The case identity uses the requested
horizon, observations, masks and provenance, allowing an eight-day method and
a 28-day method to share the same eight-day verification set.

This is scoring infrastructure. It selects no primary score, horizon weights,
candidate grid or winner. Connecting these records to a final calibration
ranking remains conditional on the owner's protocol decision.

The qualification uses one solver worker and one BLAS/OpenMP thread. It keeps
a 30 GiB disk reserve, a 2 GiB retained qualification ceiling, a 2 GiB
per-process address-space limit and finite timeouts. Hash-pinned compilation
caches are shared between main and reference jobs. Routine worker results have
no historical draw cubes; complete small disk captures are retained only for
the six equivalence controls. No existing scientific output was deleted.

Installed numerical package versions and file hashes are recorded separately.
No package installation or update occurred. Fixture timings and memory
measurements describe these bounded examples; they are not full-history fitting
estimates. The run's actual resource summary accompanies the machine handoff.

## Source review and stopping point

The scoped provider-mail search found the already interpreted December 14
Cosgrove response and no additional substantive reply. No external message was
sent. The current source view, source-specific remaining claims and unchanged
calibration decision register are bound in the handoff.

| Input | Remaining scientific decision/evidence |
|---|---|
| USGS | Earlier numerical discharge editions and publication bounds beyond the recovered revision evidence |
| NLDAS precipitation | Pre-2021 FORA numerical cohort and release bound under the approved provider-supported equivalence criterion |
| NLDAS soil | Corresponding Noah soil cohort and correction/publication evidence, separately from precipitation |
| Recent/forecast GEFS weather | Scoped public-stream/edition conclusion; preserve prior-day forecast timing, fixed physical definitions and mean/control representation |
| NWM | Version-specific gauge association and retrospective/publication interpretation; selected-reach native recovery itself is complete |
| GloFAS | Fixed-cell representation, numerical cohorts and scoped release/dissemination conclusions |

All 51 numerical candidates are prepared. Scientific acceptance and the
real-data production method remain held. A CFS answer is not required by the
primary NLDAS recipe. Repeating collection does not resolve these documentary
questions. Exact original files are not a universal requirement: a sufficiently
scoped provider-supported cohort/release bound can qualify a claim, while format
conversion alone cannot establish it.

If historical reconstruction cannot be supported, a clearly stated finalized-
history research assumption is an alternative for owner review; it has not
been adopted. Reducing origin counts does not remove a shared historical
prefix. No automatic source-acceptance override was added.

The next decisions are source acceptance/assumptions and qualification of named
2010-onward real-data diagnostic cases under the permitted input policy. After
that, the owner can agree the calibration protocol. Lambda, discounts, feature
sets, priors, c/epsilon, numerical supports, selection rules and full-data fit
approval remain unresolved; fixture constants are not selections for the study.

## Reproduction

From the repository root, the read-only status command checks the current
handoff, saved evidence, protected files and unchanged article:

```sh
python3 -B scripts/check_precalibration_preparation.py
python3 -B scripts/check_current_input_preparation.py
```

For an explicitly new bounded synthetic execution, use a fresh external
directory. The initializer freezes the source tree; the runner never accepts
an arbitrary real-data input or a production configuration:

```sh
python3 -B scripts/qualify_precalibration.py init --runtime /PATH/TO/NEW_DIRECTORY
python3 -B scripts/qualify_precalibration.py run --runtime /PATH/TO/NEW_DIRECTORY
python3 -B scripts/qualify_precalibration.py status --runtime /PATH/TO/NEW_DIRECTORY
```

Resume the same runner to verify and reuse completed jobs. An interrupted
uncompleted worker needs explicit `--retry-failed`; its earlier directory is
preserved. Corrupted completed evidence, a changed source or a partially
created immutable final export requires diagnosis, not an automatic refit.
After diagnosis, `--retry-finalization` freezes the corrected exporter and
writes a new export directory while verifying and reusing every completed fit.
Scoring or figure changes can consume retained forecasts without refitting.
