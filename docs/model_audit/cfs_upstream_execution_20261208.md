# Upstream soil comparison: execution and eligibility

Date: 8 December 2026, America/Los_Angeles. This executes the [bounded upstream qualification plan](cfs_upstream_plan_20261208.md). The retained [probe qualification](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_probe_qualification.r01.json) identifies finite soil values at both native points selected by the prospectively specified rule. It does **not** establish a production spatial recipe, a complete basin mean, or historical source eligibility. Precipitation bytes and the GEFS sampling definition remain unchanged; no source was adopted, article result changed, calibration performed or hydrological model fitted.

## Main outcomes

| Component | Observed outcome | Practical meaning |
|---|---|---|
| Gauge-specific upstream boundary | Local catchment and local split recovered; full exact delineation not recovered | The contextual boundary supports this explicit sensitivity comparison. It is not certified as the exact gauge-specific drainage basin. |
| Early CFSR point | Node `(168,761)`, 37.311345°N, 122.187500°W; both probe states finite | A catchment-based diagnostic candidate, 31.385 km from the gauge and outside the contextual basin. Its approximate footprint overlaps 37.94% of that basin. |
| Modern CFSv2 point | Node `(258,1163)`, 37.103911°N, 122.113636°W; both probe states finite | Inside the contextual basin, 7.559 km from the gauge; approximate footprint overlap 82.16%. It agrees with the previous modern point. |
| Complete-support weighted point summary | Early blocked; modern feasible for the two sampled probe states | 46.2283% of early geometric basin support is masked. It cannot be dropped and the remaining weights renormalized into a claimed full-basin mean. |
| Boundary sensitivity | Maximum centroid shift 12.226 m; maximum overlap-weight change 0.06251 percentage points | All tested variants retain candidate domains/order. Applying the actual native bitmaps gives the same point selections in all six cohort/variant comparisons. |
| Probe replay | Completed, with network and credential access disabled before project imports | Reconstructs the actual source-bound selection and diagnostic results. This is numerical reproducibility, not production source approval. |
| Regression checks | 958 passed, 0 failed, 0 errors, 0 skipped; 48 source identities unchanged | Evidence is in the retained JUnit/log and source binding, rather than an unexecuted checklist. |

See the [spatial comparison map](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_soil_comparison.r01.png) for the candidate nodes, masks and contextual basin.

## What changed in the spatial comparison

The prior [fixed-cell investigation](cfs_fixed_soil_execution_20261208.md) retained an early point 18.239 km from the gauge whose approximate footprint overlaps 14.59% of the contextual basin. This stage compares a **separate, prospectively defined catchment-based domain**, rather than silently expanding the previous 25 km nearest-cell rule. It enumerates native midpoint footprints intersecting the contextual boundary and selects the supported node nearest its fixed area centroid. Selection uses geometry and sampled support masks; soil magnitude, gauge discharge and forecast scores do not rank the candidates.

That rule selects the early node north of the gauge. The larger 37.94% footprint overlap is a geometric comparison, not proof that a node 31 km away captures this basin's soil dynamics better. The center remains outside the basin, and an approximate midpoint footprint is neither a demonstrated land-model support polygon nor an exact cell average. The new and previous early points remain distinguishable, reproducible candidates. Neither receives production geographic approval from this stage.

The complete-support alternative uses fixed overlap weights over every positive-overlap footprint. The early masked contribution blocks that definition. The modern two-probe weighted point proxies are 0.1433361161 and 0.1433873702 m³/m³, but this limited feasibility cannot justify using a weighted modern summary and a different early point definition as an unacknowledged common history. A recipe across cohorts still needs an explicit spatial decision and sustained support evidence. Sampled SOILW bitmaps are not a separately verified native LAND mask.

## Boundary recovery and sensitivity

The [geography closeout](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/geography_qualification.r03.json) retains the failed routes, documented array-form adaptation, recovered local geometry, and the unavailable full-boundary claim. The diagnostic composition has unresolved topology/outlet limitations; it was not promoted to the exact full basin.

The [geometry sensitivity](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/boundary_sensitivity.r01.json) compares inclusion, exclusion and diagnostic replacement of the local catchment. It found identical candidate domains/order and small weight changes. Its selection conclusion was initially conditional on common bitmap evidence. The later [actual-bitmap comparison](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/boundary_bitmap_sensitivity.r01.json) applies the retained native support to all six cohort/variant cases and confirms identical selected points. These tests support stability under the stated alternatives; they do not recover missing exact geometry or bound all possible delineation errors.

## Daily extraction and replay closeout

The [day plan](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_day_plan.r01.json) preserves the verified probe geometry and selected global nodes. Early request 1024556 and modern request 1024557 both completed; their [final status](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_day_refresh.json), [native capture](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_day_capture.json) and raw-derived results remain bound to the exact accepted controls.

| UTC day | Fixed soil node | Unchanged precipitation (mm) | Soil endpoint mean (m³/m³) | Independent arithmetic |
|---|---|---:|---:|---|
| 1993-01-01 | `(168, 761)` | 17.4096 | 0.363675 | Passed |
| 2020-09-30 | `(258, 1163)` | 0.0000 | 0.142150 | Passed |

Both [day diagnostics](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_two_day_qualification.r01.json) passed. The [fresh offline day replay](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_day_offline_replay.r01.json) reconstructed the retained native results with network and credential access disabled before project imports. Ten new SOILW records were retained: eight selected endpoints and two explicitly excluded left-boundary states. The unchanged precipitation evidence supplies another eight selected intervals and two excluded preceding intervals.

The numerical day contract retains soil states at 06, 12, 18 and next-day 00 UTC, explicitly excludes the left-boundary state, and reuses previously qualified precipitation bytes. Missing or invalid data at the fixed node cause a stop; they do not select a substitute point. These successful checks remain two-day diagnostics, separate from full-history support and historical edition/publication eligibility.

## Physical interpretation and historical eligibility

The separate [soil export review](cfs_soil_export_eligibility_20261208.md) retains pinned NOAA code that distinguishes total SMC from liquid SLC. Its export and conversion mappings support total-water SOILW `(discipline 2, category 0, parameter 192)` at 0–0.1 m; SLC is exported separately as SOILL. Modern process 197 and selected-series naming corroborate the inspected field mapping. They do not bind the exact deployed export/conversion lineage of both historical parent files.

| Production eligibility gate | Outcome after this stage |
|---|---|
| Finite values at the fixed nodes | Demonstrated in both probes and both complete UTC days |
| Exact full gauge-specific boundary | UNKNOWN |
| Geographic adequacy and common early/modern recipe | Unapproved |
| Complete 1993-onward support at frozen nodes | Unqualified |
| Total-versus-liquid distinction in reviewed NOAA source | Verified in pinned source code |
| Exact archive-parent physical/export lineage | UNKNOWN |
| Immutable numerical edition available at each issue date | UNKNOWN |
| Exact historical publication availability | UNKNOWN; monthly archive delay documented |

Current parent-catalogue modification dates precede the earliest study cutoff, but they are not immutable as-of checksums. The2010 precipitation time-metadata correction concerns particular downloaded editions, not every value dated 2010. The selected-hourly modern monthly archive appears only after the month ends, so recent history needs a separately qualified availability bridge. These distinctions remain explicit even when point values and UTC arithmetic pass.

## Operational adaptations, resources and preservation

The first new probe POST failed before any HTTP response, safe body or job identifier was received. Its delivery was uncertain and its complete reservation remained charged. Two bounded read-only account observations showed exactly the eight known prior jobs; the later observation followed at least 600 seconds of quiet. A separately frozen, identity-bound manual decision permitted **one** additional POST with the same control hash and stable transport key. The ledger retained attempt 1 and appended attempt 2. This exception accepts residual duplicate-job risk: absence from account status cannot prove non-delivery. It was not an automatic retry, and the failed original campaign was not rewritten as successful.

USGS geography used 8 new requests and 65,148 observed bytes; cumulative retained history is 13 requests and 109,717 bytes. Public documentation/source capture used 11 direct calls, 443,894 observed bytes and 506,860 conservatively charged bytes. Its explicitly recorded initial concurrency/reconciliation deviation remains in the [soil export evidence](cfs_soil_export_eligibility_20261208.md). Primary-source browsing/discovery is distinguished from that direct-body ledger.

The preserved GDEX A/B/C capture advanced from 80 to 105 attempts: **25 new requests**, 31,083 observed bytes and 293,227 charged bytes. The failed POST contributes its complete 262,144-byte reserve. Final cumulative charges are 5,275,592 bytes, with 4,751,304 observed bytes, no active requests and no outstanding reservations. The previous THREDDS closure and consumed recovery remain intact.

The six new native files total **5,085 bytes** and contain 14 messages across probe and day stages. Existing precipitation was reused. Across GDEX, geography and public-document capture, this stage made 44 direct requests, observed 540,125 body bytes and conservatively charged 865,235 bytes; primary-source browsing is accounted separately. The 20 GiB reserve passed. The [machine-readable assessment](cfs_upstream_execution_20261208.json) binds results, resources, preservation and evidence.

The separate existing GEFS preparation was explicitly resumed after a diagnosed transient connection failure. Its configuration, frozen sources and lifetime ledger were preserved. It is progressing independently; the [resume decision](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/gefs_manual_resume_decision.json) records the one manual intervention. This is data preparation, with no fitting or result replacement.

The [958-test JUnit](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/qualification_checks.r01.xml), [test log](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/qualification_checks.r01.log), [48-source binding](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/qualification_source_binding.r01.json), frozen campaign/analysis sources, raw outputs and previous failed evidence remain outside Git. The compact plans, implementation, tests and reports are reviewable in Git. Previous inputs, fitted results and article files remain unchanged.

## Offline reproduction and finite next steps

The actual [probe replay receipt](/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01/upstream_probe_offline_replay.r01.json) binds the frozen sources and evidence. A fresh offline check writes a distinct output without altering the retained receipt:

```sh
TASK_CFS_ROOT=/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/cfs_upstream_20261208_r01
/home/jaguir26/python39/bin/python3 -B \
  "$TASK_CFS_ROOT/upstream_analysis_sources.r01/replay_cfs_upstream_evidence.py" \
  --request "$TASK_CFS_ROOT/upstream_probe_replay_request.r01.json" \
  --output "$TASK_CFS_ROOT/upstream_probe_offline_replay.user_check.json"
```

Next, close or explicitly resolve the remaining historical source gates with a finite evidence decision: bind the early/modern parent cohorts and export lineage, document conservative publication bounds including the 2011 transition, and qualify the recent-history bridge. If original-edition proof cannot be recovered, present that specific unresolved requirement and the bounded alternatives for a decision before acquiring full history. Do not silently substitute a stability assumption for the earlier original-edition requirement.

Only after those source/availability decisions should one complete, source-bound pilot input bundle be prepared and checked for all calendar/mask/unit conventions. Extend an accepted recipe across the planned cutoffs after that pilot passes. Full-history acquisition, calibration and replacement model fitting remain separate stages; full replacement fits still require the owner's explicit approval.
