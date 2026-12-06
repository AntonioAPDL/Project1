# Current authority after the Gaussian correction campaign

The historical workflow manifest builder contains fixed campaign roots and
historical requirements that fitted objects have been deleted. Those requirements
do not describe the corrected Gaussian campaign, which intentionally retains its
fits. The new current-authority accessor provides a separate, explicit path while
preserving historical records and all thirty quantile rows.

The pointer [`config/he2_current_authority.json`](../../config/he2_current_authority.json)
identifies the completed fifteen-case campaign and reviewed article. The
[integration record](full_history_refit_closeout/README.md) records its activation
and final checks. An active but invalid pointer raises an error; readers never silently
fall back to the superseded Gaussian results.

Activation requires all fifteen accepted fits, constructor equivalence, exact
predictive-cache regeneration, Monte Carlo checks, verified portable forecast
distributions, original retained fits, independent full-fit archive copies and the
article's actual offline `--check`. The article bundle inventory and its active
pointer are distinguished from the separate 45-row CSV hash. The source manifest
pins the independent article comparison to each accepted cache and score export.

Normal consumers hash small proof files, configurations, copied inputs and
predictive caches, while checking the existence and sizes of the retained full
fits. Activation and `--deep` also hash every full fit and its archive copy. This
avoids reading several GiB of fitted objects on every ordinary manifest lookup.

The prepared wiring was merged into the permanent workflow checkout. Activation
uses the reviewed permanent article checkout rather than the temporary staging
worktree. The following sequence documents activation and report regeneration:

```bash
python3 scripts/current_publication_authority.py --activate \
  --article-root /data/muscat_data/jaguir26/project1_ucsc_phd/Evironmetrics----Corrected-3 \
  --campaign-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01 \
  --archive-manifest /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gaussian_full_fit_archives/gaussian_correctness_refit_20261205_r01/archive_manifest.json
python3 scripts/build_he2_bayesian_publication_manifest.py
python3 scripts/build_he2_crps_table_readiness_audit.py
python3 scripts/build_publication_replay_matrix.py
```

Activation already performs deep verification of every original full fit and
archive copy. `python3 scripts/current_publication_authority.py --deep` repeats
that verification for a later audit; it need not immediately repeat activation.

The workflow manifest builder then copies the verified authority into its current
report location. Before replacing older report files it archives their exact
bytes and hashes under `reports/he2_publication_manifest/history/`. It generates
current input-alignment and provenance reports without the old cleanup condition.
Gaussian rows identify the corrected implementation, their preserved predecessor
and the retained-fit archive. Quantile field values remain unchanged.

The shared relaunch library, current table-readiness report and publication replay
matrix use the same accessor for their default manifest. Explicit paths to other
historical snapshots remain explicit historical reads. The dated legacy builders
are retained as historical analysis code; their fixed campaign assumptions are
not used by the active current-manifest branch.

The runtime-only support scripts can be retained after their owners confirm final
versions:

```bash
python3 scripts/archive_gaussian_refit_support.py
python3 scripts/archive_gaussian_refit_support.py --check
```

That source-only snapshot includes the Monte Carlo helper/supervisor, portable
forecast exporter/verifier/supervisor, article follow-up controller/configuration
and closeout report generator.
It excludes fits, forecast samples, logs and changing status files.

On 6 December the runtime Monte Carlo supervisor was updated to assess every
newly accepted case promptly, while retaining the final complete fifteen-case
assessment. Its prior source remains in Git history and runtime backups; the
support source manifest records both hashes and the restart evidence. Only the
archived supervisor source changed. Fitting and score-generation sources remain
unchanged. Backup filenames containing `.before_` are historical evidence rather
than active support sources and are excluded from the current source inventory.

The final closeout generator also verifies the captured inventory of 1,625 files
across the fifteen previous Gaussian runs, checking exact file membership, sizes
and SHA-256 hashes. It checks retained previous article snapshots separately from
the revised active article text. This preservation check runs at final closeout;
updating the archived generator source alone does not perform the historical hash
pass. The completed pass is recorded in the
[final report](full_history_refit_closeout/closeout.md).

The self-contained authority tests exercise complete fifteen-case evidence,
preserved quantile values, source and configuration identity, missing cases,
changed inputs, predictive caches and archive copies, package imports, report
archival and failed article verification. Run them with:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest \
  tests/python/test_current_publication_authority.py \
  tests/python/test_he2_publication_relaunch_lib.py \
  -q -p no:cacheprovider \
  -k 'not publication_manifest_rows_cover_full_matrix and not selected_window_retros_cover_all_cutoffs'
```

The two excluded historical integration tests require the ignored, generated
`reports/he2_publication_manifest/he2_bayesian_publication_manifest.csv` and its
external selected-window input paths. Those report files are not Git source and
are absent from a new isolated worktree. The historical report remains in the
permanent workflow checkout; the refit campaign also pins its predecessor at
`control/previous_publication_manifest.csv`. Do not substitute a copied old report
as the new active authority. Once activation and the three report builders above
have completed, run the full relaunch-library tests and the readiness check:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest \
  tests/python/test_he2_publication_relaunch_lib.py \
  tests/python/test_he2_crps_table_readiness_audit.py -q -p no:cacheprovider
```

The wiring was prepared separately from the frozen fitting checkout. That
checkout remains at its original commit; integration into the permanent workflow
checkout does not alter the fitting-source evidence.
