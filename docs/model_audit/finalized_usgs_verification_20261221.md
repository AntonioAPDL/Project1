# Approved revised USGS observations: finalized verification release and handoff

## Decision and purpose

On December 21 the owner explicitly authorized implementing the observation correction, rescoring and scheduled continuation. Approved USGS observations with absent qualifiers or REVISED-only qualifiers are eligible for finalized verification. Revision flags, source hashes and the documented rating revision remain recorded. Estimated, unknown, provisional and numerically incomplete data are not promoted by this change.

USGS states that approved data are published records and may subsequently be revised: <https://api.waterdata.usgs.gov/download/>. Revisions alone do not establish low physical quality. Continuous observations and daily values have different time conventions: <https://water.code-pages.usgs.gov/dataretrieval/reference/read_waterdata_continuous.html>. A local-day average cannot silently replace a UTC-day target.

## Audited findings

- The only revision-only exclusion among the calibration verification targets is December 13, 2021. All 97 used native samples (including integration boundaries) are Approved; 38 carry REVISED and 59 are unflagged. The provider attributes the July 7, 2022 revision to the stage-discharge rating. Two independent integrations agree at 53.15268259976135 cubic metres per second, log1p 3.9918075123817243.
- October 19–20, 2021 share a missing bracket across UTC midnight: October 19 at 23:30 to October 20 at 00:45, a 75-minute gap. The retained archive, freshly retrieved modern API and legacy IV endpoint agree. The permitted maximum is 60 minutes. The public daily archive does have Approved local-day means (10.3 and 14.8 cubic feet per second respectively), but those are different targets. Preserve these two UTC exclusions; no silent 75-minute interpolation, station substitution or local-day replacement is made.
- Calibration verification therefore increases from 585 to 586 usable origin/lead cases out of 588. The six-origin screen increases from 167 to 168 out of 168. No new current calibration training values change: the last calibration origin is November 19, before the revised day. Estimated historical exclusions remain outside this policy change.

## Minimal implementation

1. Keep the old gauge release, scores and figures unchanged. Publish a small verification-only CSV limited to the union of the 21 calibration target windows. Include revision metadata and the native-day audit. Do not claim approved revised samples were unflagged.
2. Rescore all 150 eligible six-origin forecasts and the earlier 63 full-calendar specification forecasts with the same corrected release. Rescore raw GloFAS, raw NWM and persistence on matching targets. Preserve predictive draws, WIS definitions, horizon/origin weights and support handling.
3. Existing calendar fits keep running under their original supervisor, manifest and scientific settings. Replace only the detached coordinator before it scores or schedules lambda stages. The new coordinator waits for completion, performs saved-output readback and scores the 63 calendar forecasts using verification v2.
4. If corrected scores change the physical-structure winner or the two profiles already being confirmed, hold future selection for a documented review. Do not silently reuse an obsolete nomination. Otherwise continue the existing finite lambda stages: at most 36 new six-origin fits and 30 new full-calendar confirmations. No retries or candidate expansion.
5. Generate updated score/forecast figures from the corrected saved outputs. Clearly identify the verification release. Do not mix denominators or compare a v2 method against v1 baselines.
6. At completion, review the full-calendar result before AL/exAL confirmation or assessment. The earlier exclusion policy remains frozen in existing fit inputs. Before later training origins that include December 13, separately version the appropriate training release; no retrospective alteration of current fits or article results.

## Limits and safeguards

The handoff adds no refits. The running calendar batch remains independent of the replaced coordinator and continues to use four single-thread workers. After its 30 planned fits, at most 66 already planned lambda fits remain: combined attempt ceiling 250. Per-fit eight-hour/8-GiB/64-MiB limits, disk reserve, fixed convergence rules and stop-on-hold behavior remain unchanged. No automatic retries, AL/exAL, protected assessment scoring or article changes.

Tests cover Approved+REVISED acceptance; rejection of mixed/estimated/provisional/unknown flags; independent numerical reconstruction; exact one-day mask change; rejection of the revised CSV without its explicit versioned release; source binding and duplicate-fit prevention. Real saved-output rescoring is the integration check; no extra fitting pilot is needed.

## Reproduction and tracking

Implementation: `scripts/usgs_verification_revision.py`; finalized baseline scorer: `scripts/compare_finalized_baselines.R`; pointer: `config/current_discount_screen.json` and `config/current_verification_release.json`.

Release and bounded archive probes: `/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/usgs_verification_revision_20261221_r01/`.

The `build`, `prepare`, `launch`, and `watch` actions require fresh immutable output paths. The launch rescoring must succeed before replacing the old coordinator. The running fits' numerical receipts and compact predictions are never rewritten. The watcher records progress, stops on a hold and advances only under the fixed corrected selection rules.
