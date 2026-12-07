# Forecast-origin input preparation: execution record

Campaign date: 6 December 2026, America/Los_Angeles. This record accompanies
the [plan](origin_input_bundles_plan.md) and the
[approved configuration](../../config/origin_input_bundles_20261206_approved.json).
The initial configuration remains preserved separately.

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
`nwm_pilot/reference_replay_final/manifest.json`; the maximum absolute difference
over 280 cells is `4.12e-13` cubic metres per second. Alternative reconstructions
that do not reproduce it are retained as diagnostic evidence.
An independent reduction of 34,944 native forecast points also agrees exactly
with all 1,568 new NWM member-day means across 28 origins. It separately parses
issue keys, constructs 12 UTC valid times, checks the complete one-/three-hour
grids and uses physical-scale arithmetic sums; it does not call the extraction
routine. Its reproducible script, comparisons and receipt are retained under
`evidence/nwm_independent_forecast_daily/`.

The local native GloFAS check covers all 28 origins, 42,840 GRIB messages and
39,984 cached member-days. It verifies the 51 members, 00 UTC issue, physical
units, selected cell at 37.05 N, 122.05 W, and the native 24-hour mean intervals.
Targets T+1 through T+28 correspond to native interval ends at leads 48 through
696 hours: the documented 24-hour shift labels the interval start. Maximum
native-double versus CSV discrepancy is `6.66e-16` cubic metres per second;
the native float32 representation agrees exactly. Requests, download records,
cell metadata and generation code are pinned in
`evidence/glofas_native_provenance/`. This verifies the local values and time
mapping; the requests and process identifier do not independently certify a
numeric operational model version or historical publication vintage.

The GEFS six-hour inventory verified 166,842 required objects and indexes for
the 23 new origins. The five original native caches are reused without changing
their values; only missing accumulation-interval metadata is retrieved.
Those five daily outputs passed an independent reconstruction from saved native
records, with maximum discrepancy `1.42e-14`. Their 17,980 interval-metadata
requests completed without failures and transferred 93,779,721 payload bytes.

The integrated offline suite passed **118 tests**. The machine-readable record is
`evidence/qualified_tests.xml`; the corresponding log is
`evidence/qualified_tests.log`. The first complete-bundle smoke check qualified
four original-date bundles and correctly withheld the early v2.0 origin with
unresolved historical dates. Its partial summary is retained in
`evidence/assembly_initial_snapshot.json`.

## Additional historical input approval

All 28 NWM future forecast matrices are complete. The first synthetic historical
stage had 1,452 complete dates out of 1,455; only 2020-03-15, 2020-03-16 and
2020-03-17 were missing. All available cycles of their previous-day issues
were checked, and the missing native cells and failed requests are retained.
These gaps affected only the 2021-01-23, 2021-02-22 and 2021-03-24 origins, whose
primary histories use the v2.0 retrospective.

The user approved the additional dated exceptions. Availability checks verified a complete
seven-member forecast from 2020-03-13 at 06 UTC for each missing target. This
would give two-, three- and four-calendar-day issue differences, with native
lead ranges 42–63, 66–87 and 90–111 hours, respectively. Those earlier-issued
values are retrieved only after that approval. The request and supporting
identities remain in `plan/march2020_exception_request.json` and
`nwm_pilot/older_issue_proposal_availability.json`; the subsequent decision is
recorded in `plan/march2020_exception_user_approval.json`. The full four-date
ledger is `plan/approved_historical_issue_exceptions.json`. NWM extraction and
historical construction consume the same ledger and verify its hash. The earlier
partial stages and their configuration are retained unchanged, while final
assets use the separate approved configuration. No exception authorizes fitting.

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

**All 28 data bundles are complete and verified.** The release catalogue is
[origin_input_bundles_release.json](origin_input_bundles_release.json). Final
assets are in `bundles/`, with shared source assets in `history_final/`,
`nwm_final/`, `gefs_v03/` and `gefs_reused/`. Every bundle contains dated raw
and log1p history views, physical covariates, issued ensemble forecasts,
separate verification observations and source lineage. All 280 published files
and their bound external sources passed a fresh read-only verification.

The independent GEFS check covers 202,244 native point records and 24,304 daily
member records over all 28 origins; maximum discrepancy is `2.84e-14` in their
respective physical units. Final NWM history covers all 1,455 dates. The approved
update changes only the three previously missing historical dates; all future
NWM matrices remain byte-identical to the independently verified matrices.
All four dated exceptions have explicit issue/cycle/lead/approval lineage.

GEFS retrieval completed without failures: 83,421 required file tasks, including
6,768 retained tasks. The main resumed invocation took 1,815 seconds. Unique
retained GEFS payload ledgers total 16,575,796,103 bytes, counting the migrated
charges once; this includes retained failures, smokes, cache metadata and the
full six-hour inventory. NWM gap recovery used 457,572,352 cumulative reserved
payload bytes. The v2.0 physical-mean restoration used 2,514,388,562 bytes.
These figures describe recorded payloads, excluding HTTP protocol overhead.

Preservation checks pass for all **455 protected identities**. The main checkout
retains its pre-existing local changes; the article and qualified optimization
checkout remain clean at their original revisions. The earlier partial stages
remain retained rather than overwritten. Source code is committed and published
on `audit/origin-input-bundles-20261206`; this release does not merge or replace
the reference analysis.

Historical data qualification here means complete physical data from **2010 to
each origin**. The three early v2.0 origins still lack pre-1993 retrospective
support for a 1987-start fit. Their treatment, observation-release conventions,
the final validation/assessment protocol, covariates and transformations,
lambda, discounts and prior specifications remain separate decisions. No model
was fitted, no reference result was replaced and the article was not edited.

The final assembly can be replayed against the same immutable inputs:

```sh
python3 -B scripts/prepare_origin_input_bundles.py assemble \
  --config config/origin_input_bundles_20261206_approved.json \
  --history-manifest "$task_root/history_final/manifest.json" \
  --nwm-root "$task_root/nwm_final" \
  --gefs-new-root "$task_root/gefs_v03" \
  --gefs-reused-root "$task_root/gefs_reused" \
  --output-root "$task_root/bundles"
```

The CLI `verify` command targets one origin directory. For example:

```sh
python3 -B scripts/prepare_origin_input_bundles.py verify \
  --bundle-root "$task_root/bundles/origin=2022-12-25"
```

The whole-campaign verifier is retained at `evidence/verify_final_bundles.py`;
its receipt is `evidence/final_bundle_verification.json`. Native-data check
scripts and their receipts are retained beside their evidence. Later changes
must receive a new configuration file and stage identity; retain both published
configuration files and their source paths for strict identity verification.
