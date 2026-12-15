# Common input preparation: completed numerical release

December 15, 2026, Pacific. This implements the
[completion plan](input_completion_plan_20261215.md). **All 51 numerical input
candidates are complete and connected to the common model-input reader.**
There are no remaining acquisition objects or preparation jobs to wait for.
Scientific source acceptance, final calibration choices and production fitting
remain separate. No model was fitted, calibrated or substituted in the article.

The current entry point is
[`config/current_input_preparation.json`](../../config/current_input_preparation.json).
Use it instead of treating the December 14 running handoff or the original
campaign's partial closeout as the latest status. Those records remain intact.
The [execution index](input_completion_execution_20261215.json) binds the
actual outputs, tests, source review and preservation checks.

| Completed work | Actual result |
|---|---:|
| NWM native objects | **197,416 / 197,416** |
| Previously unresolved objects recovered | **169 / 169** |
| Original successful objects reused without downloading again | **197,247** |
| Complete selected-reach NWM forecast matrices | **51 / 51**, each eight days × seven members |
| Forecast member-days | **2,856 / 2,856** |
| Historical NWM forecast-fill days | **1,455 / 1,455** |
| Closed batches independently replayed | **214** |
| Retained native controls independently decoded | **718**, including all 169 new controls |
| Common real-data input mappings | **918 / 918**: 51 origins × two recipes × nine variants |
| Accepted-source loader checks | **102 expected refusals**, plus three negative controls |
| Focused Python tests | **68 passed** |
| Input-review PDF | **51 pages**, all on log(1+x) axes |
| Scientifically accepted complete bundles / model fits started | **0 / 0** |

The complete NWM readback finished at **09:58:56 PST**. Subsequent common-release,
reader and figure checks also finished. Downloading and interface verification
are complete; these results do not establish forecast skill or inferential
accuracy.

## Diagnosis and corrections

### June 1 native edition

The 168 metadata mismatches all concern the June 1, 2022, 12 UTC issue used for
the June 2 historical fill. Actual native files declare **v2.2**, medium-range,
channel routing, while the ordinary public calendar expects v2.1. The
[NWS May 9, 2022 notice](https://www.weather.gov/media/notification/pdf2/scn22-40_operational_supercomputer_go_live_aaa.pdf)
documents June 1 and June 14 test periods during which the new WCOSS system
would run as production, before the June 28 permanent transition. The native
observation is consistent with that notice. It is not evidence that the entire
earlier calendar should be relabelled v2.2.

The correction preserves both facts: calendar v2.1 and actual native v2.2.
Each exception is restricted to its exact key, June 1 issue, June 2 validity,
original parent generation/ETag/length/last-modified identity and retained
diagnostic evidence. Member, feature ID, configuration, valid time, packing and
units retain their ordinary checks. Unrecorded mismatches still fail. The
exception explicitly confers no scientific acceptance or fitting permission.

The other missing object was a TLS handshake timeout in member 7, lead 103 of
the May 11, 2022 forecast. Its targeted retry passed. All 169 recovery objects
passed in the first new batch; no further provider retries were needed.

### Independent replay and bounded control retention

All new native controls were retained. Their aggregate exceeded the old
256 MiB decompressed limit intended for sampled controls. The original failed
replay, worker output and frozen sources are preserved. A separately frozen
auditor continuation uses a manifest-derived envelope of 12 MiB per requested
control, capped at 2 GiB, with the existing 20 MiB individual-line limit and
8 MiB native-block check retained. It streams controls and does not load the
whole decompressed return into memory.

Before using the closed output, the continuation checked that its original
process had ended, all 169 journal entries had settled, every point had passed,
and all 169 controls independently decoded. It then completed reduction and
full readback **without another provider request**. No worker source or closed
batch file was rewritten to make the result pass.

### Shared checkpoint and model-reader interface

A 4.65 MiB correction checkpoint references the approximately 2.84 GiB original
checkpoint. It can replace only the exact original HOLD set. It cannot replace
an original success or introduce a new source key. Both databases open read-only
for consumers. Original batch manifests and returns remain at their own paths.

The first common-release build exposed an inefficient SQLite query plan. That
owned, read-only build was stopped before it wrote any release output. The
successor projection preserves the original primary key and uses indexed left
joins, avoiding a materialized multi-GiB union and repeated parent scans. An
actual query-plan check verified both primary-key lookups, all 197,416 complete
rows and all 169 exact replacement records. Tests cover the query-plan property
as well as content and mutation refusal. This is a preparation efficiency fix;
it changes no statistical computation.

The native collector names columns `date`, `member_1`, ..., `member_7`; the common
reader requires `target_date`, `member_01`, ..., `member_07`. New compact views
rename only those columns, preserving every physical numeric string. The
release verifies every projected date/value against its bound native product.
The original products remain unchanged.

## Exact input state

| Input | Numerical preparation completed | Remaining scientific conclusion |
|---|---|---|
| USGS discharge | Full native collection; UTC integration; 10,833 eligible days out of 10,979; masks preserved | Historical numerical editions and publication bounds beyond the recovered revision evidence |
| NLDAS precipitation | 333 prefix months; fixed FORA field/point and daily physical totals | Older numerical cohort/publication evidence under the approved provider-supported equivalence criterion |
| NLDAS soil | Same prefix; Noah 0–10 cm layer-water conversion and daily sampling | Soil-specific cohort/correction/publication evidence, distinct from precipitation |
| Recent GEFS rain/soil | 821 history dates; previously selected February exception preserved | Scoped public-stream and historical-edition reconstruction conclusion |
| Forecast GEFS rain/soil | 51 prior-day, 00 UTC issued 28-day covariate views | Same source qualification; no invented individual-member paths or weather uncertainty |
| NWM | All 51 eight-day forecasts and all 1,455 historical fills at selected reach 17682474; retrospective rows preserved | Version-scoped gauge association, retrospective cohorts and historical publication interpretation |
| GloFAS | Existing histories and all 51 issued 28-day × 51-member matrices preserved | Fixed-cell physical representation, numerical cohorts and documented release-cycle/publication questions |

The 10,951-date weather table spans January 1, 1993–December 25, 2022: 10,130
NLDAS prefix dates and 821 recent GEFS dates. Histories, observations and weather
forecasts are stored once and referenced by origin. New NWM fills replace only
the corresponding issued-fill rows; the retained retrospective values are not
reconstructed or retuned here.

The prior gauge policy remains unchanged: bounded midnight interpolation,
Approved-and-unflagged consumed samples, absent long gaps, and every state date
retained. The common masks remain **406/408 eight-day** and **1,420/1,428 28-day**
verification cases. These are origin/lead cases, including repeated dates.
The gauge likelihood ends at T−1; state T is represented without its gauge
observation. Numerical hydrological values at T remain subject to source
publication qualification before production use.

All changed real-data model-input checks start at **2010-01-01**. They retain
the direct-regression and transfer paths, consistent feature identities,
observation masks and product arrays across all nine variants, recursive
univariate quantile forecast evolution, and structural NWM absence after day
eight. Direct prior/discount settings in these checks are layout fixtures,
not calibrated parameters. No solver or full-history model diagnostic was run.

## Source review and the acceptance boundary

A fresh provider-mail search found only the already interpreted Cosgrove
response, with no new substantive reply in the searched period. No new external
message was sent. The relevant new public evidence is the WCOSS production-test
notice; it resolves the numerical version explanation without certifying other
sources or gauge associations.

The generation review records four forecast origins with archive generations
later than their study deadline: January 3, March 4, March 19 and April 3, 2022.
A later archive generation can represent copying or replacement. It does not
establish when those numerical forecasts first became public. Conversely, an
early object date does not certify every historical publication claim. These
facts remain separate from native issue/valid times and model-version checks.

The current source view carries a specific remaining requirement for each of
the 11 profiles consumed by the primary recipe. The owner's historical
availability reconstruction requirement remains in force. Provider-supported
NLDAS format equivalence is not silently expanded into a blanket assertion of
unchanged science. The four CFS alternatives are not required by the primary
NLDAS recipe; an NCAR CFS answer is not a prerequisite to that route.

The actual accepted-source loaders were exercised against this successor:
both versions refused all 51 origins **before opening physical assets**.
Operational dates, object dates and manually flipped flags cannot bypass the
source-decision checks. The fast preparation command exits successfully for a
valid numerical candidate; `--require-accepted` deliberately exits **2** while
acceptance remains held. There is no accepted-source override.

## Calibration handoff

The bound [decision register](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_candidate_20261215_r01/calibration.decisions.json)
preserves 21 calibration, three separation, 23 assessment and four illustrative
origins. It records the selected history, deadline, direct/transfer structure,
horizons and probability grid, while keeping the owner's unresolved choices
explicit:

1. Source acceptance and any necessary historical-data assumption.
2. Covariate transformations, antecedents/interactions and lag initialization.
3. Lambda and state-block discount selection strategy, including effective values.
4. Family-specific priors and c/epsilon specification.
5. Quantile inference method/support and production qualification.
6. Selection score, lead weights, baselines, ties and numerical eligibility.
7. Forecast-focused output producers, rescoring and retention qualification.
8. Explicit bounded pilot cases and measured resource limits.
9. Separate owner approval for full-data replacement fits of **all** Gaussian,
   AL and exAL variants using the eventual common accepted specification.

No candidates were selected, assessment outcomes inspected for tuning, fitting
queue created or production guard weakened. One all-variant origin entails
45 solver constituents; one specification at the 23 assessment origins entails
1,035. These are planning counts, not launched runs. The 5 MiB routine output
target remains subject to measured producer qualification; it is not claimed
as an already implemented production saving mode.

The immediate next decision concerns source assumptions and the calibration
specification, not another overnight collection. If a historical cohort cannot
be established, using finalized historical archives would require an explicit
change to the study assumption; it has not been adopted here. Production
method/output qualification and bounded pilots can then precede the approved
heavy campaign.

## Reproduction and preservation

Fast current status, no requests or fits:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/check_current_input_preparation.py
```

Verify the numerical release or replay the full retained NWM evidence offline:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/prepare_common_input_successor.py verify
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/verify_nwm_candidate_release.py verify \
  --root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_completion_20261215_r01
```

The second command is intentionally more expensive. It replays all batch
returns and retained controls; it makes no provider request. Native retention
is bounded: all objects have point/metadata/accounting checks and immutable
upstream identities, but native blocks outside retained controls were transient
in the original campaign. Re-decoding every original object would require those
upstream generations; hashes alone do not replace missing bytes.

Run the focused tests:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B -m pytest -q \
  tests/python/test_nwm_recovery_engine.py tests/python/test_nwm_parallel_recovery.py \
  tests/python/test_nwm_candidate_completion.py tests/python/test_common_input_successor.py
```

The existing `check_completed_input_diagnostic.R` and
`check_completed_source_gates.R` accept the new release/handoff and a **fresh**
receipt path. Retain one numerical-library thread and the common worker lock
for model-input mapping. Figure reproduction uses
`plot_common_input_candidate.py --output-directory NEW_DIRECTORY`; the final
51-page review is linked by the current preparation pointer. Sample pages were
visually inspected, and `pdfinfo` independently confirmed 51 pages.

All source/data paths are hash-bound local references. Reproduction on another
machine requires restoring those referenced objects and the pinned source
revision. The original article checkout remains clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`; all six protected user files retain
their hashes. Existing fits, independent fit backups, original input releases,
the original NWM checkpoint and the earlier cleanup records were preserved.
New native response accounting is 453,115,904 body bytes and 5,637,485 header
bytes across 7,084 NWM requests, including diagnosis. Older campaign costs
remain in their original record. No full checkpoint or history was copied per
cutoff, and no scientific result was deleted.
