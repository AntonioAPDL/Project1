# Historical weather transition investigation: execution and assessment

This record implements the [bounded transition plan](cfs_transition_stage_plan_20261208.md)
from workflow baseline `cf8692eb0297e0cf56fe8a861209f23c390de735`. It preserves
the article, reference fits, user edits and prior source decisions. Runtime
evidence is stored outside Git under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_transition_20261208_r01`.

## Source evidence

The [source review](source_evidence_next_stage_20261208.md) reverified 22 retained
source bodies and four selector groups. All six variable–period cells remain
UNKNOWN for original numerical editions and historical release bounds. The
inbox observation found the approved NCAR request and acknowledgment
DATAHELP-6314, with no technical response. No duplicate email was sent.
Native LAND/HGT and exact soil-water export ancestry remain unresolved.

The pre-transition closed source capture contains 107 attempts and 9,469,896
conservatively charged response-body bytes. Its package A already uses all
40 registered logical identities. Two new generic NCEI landing-page requests
would require an explicit policy amendment and would primarily rediscover
archive paths, rather than identify an eligible numerical release. They were
deferred because that expected gain does not justify changing the policy and
all downstream capture forks. The two exact previously registered NCEI
catalogues retain one remaining attempt each for a specific documentary or
provider-directed need. No counter was reset, allowance reassigned or closed
service reopened.

The final source review is `source_evidence/source_review.r02.json`, SHA-256
`409f7af2548e55eae9113267bc2cc8b3e7128255db41e1f0fddee91db26d3234`.
Its bound offline verifier reproduces the six UNKNOWN cells, selectors,
physical limits and NCEI capacity hold without network access.

## Actual 2011 transition observations

The limited diagnostic exception was recorded before requests and bound to
the original readiness HOLD. Fourteen Python sources and the exact campaign
manifest were frozen before submission. Six distinct provider jobs were
accepted; their first status observation was queued and their second was
completed. Job descriptions matched the declared collection, parameter,
product, date window, native grid and fixed geographic box. No POST was
retried and no extra status observation was made.

All eight requested messages passed the exact encoded initialization/valid
time, operator, units, layer, grid and fixed-point checks. The six native
files contain **2,860 bytes**. The provider file lists total 14,422 bytes
including ancillary download scripts; those scripts were neither fetched nor
executed. Total additional request-response consumption was **30 attempts and
18,923 bytes**, below the 32-attempt/16 MiB diagnostic envelope. The cumulative
capture ends at 137 attempts and 9,488,819 charged bytes, with no active request
or reservation and no new uncertain-byte charge.

| Initialization → valid endpoint (UTC) | Collection / observed process ID | Six-hour precipitation (mm) | Soil fraction at endpoint | Numerical contract |
|---|---|---:|---:|---|
| 2010-12-31 18 → 2011-01-01 00 | d093001 / 82 | 0.1728 | 0.3374 | PASS |
| 2011-01-01 00 → 06 | d094001 / 197 | 1.0152 | 0.3651 | PASS |
| 2011-03-30 06 → 12 | d094001 / 197 | 0 | 0.3759 | PASS |
| 2011-03-30 12 → 18 | d094001 / 197 | 0 | 0.3736 | PASS |

Precipitation is the decoded mean rate multiplied by its 21,600-second
interval, not a complete daily summary. Soil is the instantaneous endpoint,
not a daily mean. Positive rates in both streams support the real-data
conversion check. The early grid has Gaussian N=288 and the continuation
N=440; each output contains the declared point. An independent direct ecCodes
verification, without the project decoder or point-selection helper,
reproduced all eight encoded times, grid identifiers and selected values.

These results close the structural uncertainty for these eight samples. They
do not identify operational ancestry or release dates. Process 197 is already
present in January and before the announced March handoff; both March samples
use it. There is therefore no observed March process-code change in these
exports, and no basis for treating the announcement as a numerical-edition
boundary without additional evidence. The January differences also combine
different times, grids and selected points; they cannot estimate source bias.

The subset exports use `gdas` basenames for the modern January/March files.
Their filenames are bound export provenance, not proof of original `cdas1`
monthly-parent membership. Original parent identity and parallel/operational
stream ancestry remain explicitly UNKNOWN. No fictitious monthly parent was
supplied to the prospective time-contract helper.

Actual observations are in `transition_native_observations.r01.json` and the
independent verification in `transition_independent_redecode.r01.json`.
Their exact identities, source freeze, complete receipts and resource totals
are bound by the [machine execution assessment](cfs_transition_stage_execution_20261208.json).

## Reproduced numerical evidence and finite compatibility plan

The new [offline compatibility assessment](../../scripts/cfs_gefs_compatibility_diagnostic.py)
independently redecodes 1,240 retained GEFS fields for five complete rolling
days and 16 selected CFS fields for two complete days. It recomputes their
daily quantities with decimal arithmetic, verifies fixed spatial roles and
source hashes, and independently reproduces the historical-edition and
combined-readiness conclusions. It verifies 163 distinct identity bindings.

Only September 30, 2020 is a common retained day. Its native soil means are
0.142150 for CFS and 0.05187903035 for GEFS, with GEFS minus CFS equal to
−0.09027096965. Both precipitation summaries are zero. These describe one
native-field discrepancy at different spatial supports. They are not an
estimate of systematic bias, a demonstration of interchangeable quantities,
or a basis for an empirical correction.

The nine proposed dates are preserved, but September 25, 2020 requires a
qualification correction: its rolling d−2 issue is September 23 at 00 UTC,
before the first qualified GEFS v12 00 UTC issue in this recipe. The manifest
therefore retains September 25 as a CFS-only pre-splice diagnostic with an
unqualified GEFS version/member definition. It does not request 31 members
for that issue or silently change the date or lead. The remaining eight dates
have candidate 31-member GEFS contracts, requiring 992 objects and 1,984
selected fields before any reuse. None of these additional days was acquired.

The report `compatibility/assessment.r01.json` is SHA-256
`a9616803b8a3e48a598229ed5baa9102044ea556ba0d62777a609a745996d06c`.
The finite manifest and prospective acquisition envelope are contained in
that report. They are not a launched campaign. Historical eligibility,
multi-day compatibility, phase equivalence and seasonal/bias assessment
remain UNKNOWN. A larger eligible sample and a separate estimation design
would be needed before learning an alignment.

## Preservation and continuation

The connected legacy suites passed 354 tests. The two new suites contribute
49 distinct tests: 29 transition cases and 20 compatibility cases. All **403
distinct cases passed**, with no failures, errors or skips. The transition
suite was rerun after its last code change; that repeat is not added to the
distinct count. New cases include pre-wire GET and POST reservation refusal,
duplicate provider IDs, exact reference/endpoint mismatches, altered source
hashes and points, incomplete intervals, and refusal of asserted eligibility.
Independent reviews identified the reservation and provider-ID checks before
live execution; both were corrected and tested before the source freeze.

The original combined-readiness evaluator was replayed with sockets and DNS
disabled. Its complete result reproduced exactly, including its 148 verified
identities and overall HOLD. Its original report was preserved. Small
transition observations use a separately recorded diagnostic exception;
numerical success cannot promote an edition or a source-release gate.

The existing GEFS forecast collector continues under its separate controller
and original cumulative limits. This stage neither resets its ledger nor
duplicates its requests. Controller observations in the machine execution
record are dated snapshots; subsequent live health is
`gefs_recovery_20261208_r01/controller_status.json`. The older failed
controller's status remains a historical record.

Full CFS history, the 821-day rolling GEFS history, a common input release,
calibration and model fitting remain later stages. The 51 forecast paths do
not constitute the separate rolling history. The article and its authoritative
results are unchanged.

## Reproduction and next decision

Read-only native reanalysis uses the frozen entrypoint and a fresh output
path. It revalidates the accepted provider jobs, file lists, durable output
cache, GRIB messages, fixed points and source freeze; it does not contact a
provider:

```sh
TASK_CFS_STAGE=/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_transition_20261208_r01
TASK_CFS_PYTHON=/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python
"$TASK_CFS_PYTHON" -B "$TASK_CFS_STAGE/transition_native/sources/cfs_transition_diagnostic.py" \
  --runtime "$TASK_CFS_STAGE/transition_native" --analyze \
  --output "$TASK_CFS_STAGE/transition_native_observations.user_replay.json"
"$TASK_CFS_PYTHON" -B "$TASK_CFS_STAGE/redecode_transition_independent.r01.py" \
  --output "$TASK_CFS_STAGE/transition_independent_redecode.user_replay.json"
python3 "$TASK_CFS_STAGE/finalize_stage.r01.py" \
  --output "$TASK_CFS_STAGE/execution_assessment.user_replay.json"
```

The finalizer verifies protected files, report-bound nested identities, the
403 distinct passing test identities, native resource limits and a dated
GEFS health observation. It writes only the specified fresh assessment.
The native and compatibility scripts retain their separate numerical and
historical-eligibility conclusions; no evaluator promotes a source by
assertion.

Next, assess the NCAR technical answer against the exact cohort/variable
coverage. If it is insufficient, propose a targeted original-archive evidence
request with its prospective allocation rather than repeat generic discovery.
The seasonal pilot is prepared but not launched because its physical/source
prerequisites remain unmet. Full-history preparation requires those decisions
and a joint storage budget with the still-running forecast campaign. This
bounded investigation is complete; historical source adoption remains on HOLD.
