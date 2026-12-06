# Full-history Gaussian refit execution

All fifteen full-history Gaussian fits have completed. The
[final report](full_history_refit_closeout/closeout.md) records each fit's
acceptance, cost, predictive checks and comparison with its predecessor.
The [integration record](full_history_refit_closeout/README.md) identifies the
reviewed article, active authority and completed stages. The instructions below
document execution of the preserved campaign; its existing outputs must not be
overwritten for a new experiment.

The campaign replaces the fifteen Gaussian fits only after their corrected
implementations and exports pass the stated checks. Existing fits, quantile
results and the article authority remain preserved. The campaign's candidate
manifest is separate from the article's publication manifest.

The implementation plan is [full_history_refit_plan.md](full_history_refit_plan.md).
The executable settings are
[`gaussian_correctness_refit_20261205.json`](../../config/gaussian_correctness_refit_20261205.json).

## Prepared inputs and numerical controls

Each of the fifteen configurations starts from its article-authoritative run's
resolved configuration. Statistical specifications, including effective prior
concentrations, remain attached to their source row. Multivariate fits have an
iteration budget of 500 rather than 100, retaining the source minimum of 20 and
its numerical tolerances. Fits start from their initial priors; no fitted state
is imported from another run.

The original `inputs/shared` tree is copied exactly into each new run. This
preserves the historical observations, source forecasts, engineered covariates
and numerical design verified independently against the quantile implementation.
The common historical start is May 29, 1987; the endpoint is the case's cutoff.
Historical row counts are 12,294; 12,587; 12,626; 12,767; and 12,995 in cutoff order.

Verification observations come from a separate frozen native discharge file,
`control/inputs/usgs_daily_full.csv`. It covers each complete 28-day verification
window. Both raw discharge and its log1p transformation match the article's saved
verification observations within `1e-12`. The historical shared USGS file remains
unchanged. The prelaunch check also exercises the actual postprocessing truth
resolver and actual shared USGS reader for every configuration.

Historical samples remain limited to 48 for multivariate and 64 for univariate
fits. Postprocessing generates 4,096 forecast samples from saved fitted factors
or the integrated Student-t predictive distribution. This avoids allocating
thousands of state samples across the entire historical record.

## Commands

Run from the corrected source worktree. Preparation is reversible and executes
no fit. An unfrozen preparation can be revised with `--refresh-prepared`; its
previous configuration and status records are archived first.

```bash
python3 scripts/gaussian_refit_campaign.py prepare
Rscript --vanilla scripts/check_gaussian_refit_configs.R /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01/control/campaign.json
```

After the independent constructor-equivalence evidence is present and all
corrected code is committed, freeze and supervise the campaign:

```bash
python3 scripts/gaussian_refit_campaign.py freeze
python3 scripts/gaussian_refit_campaign.py run-all
python3 scripts/gaussian_refit_campaign.py status
```

`run-all` first executes the December 25, 2022 univariate, multivariate T0 and
multivariate T1 cases serially. All three must pass before the other twelve are
launched. Subsequent concurrency is at most three fits, one mathematical-library
thread per fit, subject to 32 GiB available-memory reserve, 24 GiB planned memory
per new fit and 20 GiB free disk. Each pipeline has a six-hour wall-time limit.
Both fit-cleanup switches are explicitly disabled. Only processes launched by
this supervisor are stopped on its interruption or timeout.

The source commit, relevant source files, plotting configuration, generated
configurations, source inputs, truth and prerequisite evidence are pinned.
Changes prevent further launches. The final fitting source is commit
`0c3f883e9e7955610ef871202832005aa40242c7`; its isolated checkout remains
unchanged. An exclusive lock prevents two supervisors
from controlling this campaign simultaneously. Accepted runs can be skipped
only while their retained fit, predictive cache and acceptance hashes agree.
An existing incomplete run is retained and requires diagnosis before another
attempt is prepared.

## Acceptance and retained artifacts

Passing a process exit code is insufficient. The checker requires all enabled
stages to pass, the exact historical dates and row count, the correct transfer
mode and 28-day horizon, explicit log1p units, finite fitted moments, valid
covariance matrices and complete gauge loadings. Multivariate fits must report
convergence, refresh the final state and have variance-factor update residuals
at most `0.001`. Their saved inverse-gamma factors must agree with the predictive
object. The univariate predictive distribution must retain its integrated
Student-t form.

The actual predictive cache must contain 4,096 finite samples at all 28 dates.
Score exports must use those samples, contain every verification day and retain
the expected scale. Every copied shared-input file must match its frozen source
hash. Monte Carlo adequacy can be assessed separately from retained fitted
distributions without another model fit.

The runtime campaign retains:

- `control/campaign.json`: fifteen specifications, source configurations and input hashes.
- `control/input_equivalence.json`, `verification_truth.json`, `config_preflight.json`: prerequisite evidence.
- `control/source_freeze.json`: exact executable source and dependency fingerprints.
- `control/status.json`, `events.jsonl`, `logs/`: persistent progress, commands, failures and resource use.
- `control/acceptance/<run_id>.json`: numerical and export checks.
- `control/predictions/<run_id>.json`: predictive method, scale, seed, sample count, dates and hashes.
- `runs/<run_id>/`: retained fits, run manifests, resolved configurations and postprocessing.
- `publication_manifest.csv`: accepted Gaussian candidates, reaching fifteen rows only when all pass.

Failures and timeouts remain explicit. No acceptance record promotes a result
into the article automatically. The separate article import verifies the complete
set and preserves all thirty quantile rows before replacing Gaussian results.
