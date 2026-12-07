# Forecast-origin input preparation: execution record

Campaign date: 6 December 2026, America/Los_Angeles. This record accompanies
the [plan](origin_input_bundles_plan.md) and the
[configuration](../../config/origin_input_bundles_20261206.json).

## Scope and locations

Source branch: `audit/origin-input-bundles-20261206`, based on `886cb12`.
External runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/origin_input_bundles_20261206_r01`.
The runtime contains source receipts and point data, not new fitted models.
All model parameters and the final validation/assessment protocol remain pending.

The study contains 28 origins: 24 dates on a 30-day grid and four additional
original case dates. The five original input bundles remain separate from the
newly constructed study inputs. Historical model-input views start on
2010-01-01 and end at their respective origins; verification observations are
stored separately. Shared source histories retain their available longer spans.

## Decisions resolved during qualification

* The user selected origin-specific NWM retrospective versions, followed by
  actually issued previous-day forecasts after retrospective coverage ends.
  Operational and retrospective reach identifiers are recorded separately.
* The user approved the missing 2019-03-10 issue exception: the historical target
  2019-03-11 uses the 2019-03-09 issue and is labelled as a two-day lead.
  The approval is recorded under `plan/historical_exception_user_approval.json`.
* New NWM daily values use arithmetic means in physical discharge units. Exact
  replay of the five old forecast matrices instead retains their original
  date-only timing and inner-log temporal averaging. These are distinct outputs.
* GEFS daily precipitation is the sum of four disjoint six-hour accumulations.
  Daily top-layer soil moisture is the mean of four six-hour right-endpoint
  values. This common sampling rule applies to all 28 origins. A few genuinely
  absent three-hour files prevented a uniform three-hour rule; no interpolation
  was introduced. All required six-hour object/index pairs were inventoried.
* A forecast target date labels the start of its UTC calendar day. Consequently
  the last complete GEFS calendar day requires lead 696 hours. Historical daily
  observations retain their own published date conventions.
* GEFS soil water at 0–0.1 m and ERA5-Land layer 1 have different native depth
  definitions. Their common volumetric units do not establish identical products.

## Evidence already completed

The initial preservation receipt checked all 455 protected identities. The
historical restoration recovered 227,904 native hourly NWM v2.0 point values,
forming 9,496 complete arithmetic daily means for 1993–2018. It consumed
2,514,388,562 bytes, within the documented revised 3 GB cap. The initial 2 GB
metadata gate refused the larger request before payload retrieval. Old daily
values and their transformations were not overwritten.

The restored v2.0 series differs from the old transformed daily summary on
5,783 days; its 67 zero-flow days remain zero. Local hourly comparisons confirm
the v2.1/v3.0 daily base sources use arithmetic physical means. GloFAS historical
2.1 was extended from local monthly archives, with overlap agreement checked.
The canonical historical soil series agrees with its external ERA5-Land daily
source over all 12,995 dates from 1987-05-29 through 2022-12-25.

All five old NWM forecast matrices reproduce numerically at absolute tolerance
`1e-10` under their historical convention. The evidence is retained in
`nwm_pilot/reference_double_log_replay/manifest.json`; alternative reconstructions
that do not reproduce it are retained as diagnostic evidence.

The GEFS six-hour inventory verified 166,842 required objects and indexes for
the 23 new origins. The five original native caches are reused without changing
their values; only missing accumulation-interval metadata is retrieved.

## Retained unsuccessful and superseded work

The first GEFS smoke attempt failed on an unavailable Python ecCodes API name;
it accepted no point data. The reader was corrected and subsequent network
smokes passed. The earlier mixed three/six-hour campaign encountered genuine
missing three-hour files. It was stopped before adopting the common six-hour
rule. A checked migration retained 6,768 successful six-hour tasks and 13,478
native point records unchanged, carried 1,526,802,843 charged transfer bytes
forward exactly once, and retained the original errors and unused three-hour
records in the old directory. No transfer budget was reset by starting a new
attempt. See `gefs_v03/migration_receipt.json` and `control/gefs_v02_stop.json`.

The ecCodes data reader uses user-local Python packages; exact versions and
locations are recorded in `plan/python_data_reader_environment.json`. No R model
package or qualified model source was modified.

## Reproduction and later use

The scripts deliberately separate the stages:

| Operation | Source |
| --- | --- |
| Restricted NWM archive extraction and reference replay | `scripts/origin_bundle_nwm.py` |
| Missing NWM native point recovery | `scripts/origin_bundle_nwm_remote.py` |
| Raw v2.0 daily restoration from original point source | `scripts/origin_bundle_nwm_v20_raw.py` |
| Shared history, version rules and bounded slices | `scripts/origin_bundle_history.py` |
| GEFS object inventory | `scripts/origin_bundle_gefs_availability.py` |
| GEFS point retrieval and daily construction | `scripts/origin_bundle_gefs.py` |
| Original GEFS point-cache reuse | `scripts/origin_bundle_gefs_cache.py` |
| Checked migration of retained six-hour points | `scripts/origin_bundle_gefs_migrate.py` |
| Bundle assembly and independent saved-file verification | `scripts/prepare_origin_input_bundles.py` |

Run the focused offline suite with one numerical-library thread:

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q \
  tests/python/test_origin_bundle*.py \
  tests/python/test_prepare_origin_input_bundles.py
```

Every stage records source hashes and extraction settings. A fresh extraction
requires a fresh output directory. Resuming GEFS requires the same source and
configuration identities and retains cumulative transfer charges. The final
assembler refuses foreign stage directories, verifies temporary bundles before
publishing them, and can recheck qualified saved bundles without any network
request or model execution. A data-qualified bundle does not authorize a fit.

The live new-origin retrieval uses the following command from the source
worktree. Its output directory already contains the checked migration and
cumulative transfer ledger; do not delete that ledger to restart it.

```sh
task_root=/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/origin_input_bundles_20261206_r01
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python3 -B scripts/origin_bundle_gefs.py retrieve \
  --origins-file "$task_root/plan/initial_inventory/report/gefs_dates_to_extract.txt" \
  --output-root "$task_root/gefs_v03" --workers 28 \
  --max-transfer-gb 39.4 --minimum-free-gb 20
```

The raw retrospective restoration reuses its retained source plans; use a fresh
output path when replaying it:

```sh
python3 -B scripts/origin_bundle_nwm_v20_raw.py \
  --metadata "$task_root/nwm_v20_raw_restore/source_zmetadata.json" \
  --head-plan "$task_root/nwm_v20_raw_restore/source_head_plan.json" \
  --output "$task_root/nwm_v20_raw_restore_replay" \
  --byte-cap 3000000000 --workers 2
```

Source readers are snapshotted by content hash under `worker_sources/`, including
versions used before later qualification guards were added. Failed and
superseded stage receipts remain in their original runtime directories.

## Final release status

Retrieval and final assembly are in progress. This paragraph will be replaced
with the measured completion, independent verification, preservation and source
revision results before release. No incomplete stage is counted as a completed
origin.
