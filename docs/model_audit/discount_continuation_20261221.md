# Finite discount and lambda continuation — December 21, 2026

## Decision and scope

The owner explicitly requested implementation and background launch of the reviewed continuation on December 21. This authorizes the finite Gaussian schedule below, including the scientific disposition of JTS. It does not authorize AL/exAL expansion, assessment scoring, replacing reference results or changing the article.

The previous execution remains HOLD_REQUIRES_REVIEW. Two JTS cases reached 500 iterations and failed the frozen absolute partial-objective change criterion. Other numerical checks passed. Four other JTS cases qualified, but the entire six-origin JTS profile is excluded from candidate ranking; favorable-origin scoring would be inappropriate. Their files are preserved. No threshold, update equation, prior, input or numerical budget is changed. No attempted case is retried.

This is distinct from the earlier D0p995 covariance-cap disposition, which remains in force. More iterations or a revised stopping criterion could merit a separate methodological investigation; neither is necessary to complete the current screen with eligible candidates.

## Ordered execution

| Stage | Action | Maximum new fits |
|---|---|---:|
| Saved-output readback | Verify the completed 132-record single-component comparison and six JTD records. Retain all 21 baseline origins. | 0 |
| Joint comparison | Reuse complete profiles and finish the untouched JZP/JPB cases at six origins; score all 25 eligible profiles on matching origins. | 12 |
| Calendar confirmation | Compare the reference and two nominated nonbaseline profiles at all 21 calibration origins, reusing their six-origin records. | 30 |
| Lambda screen | Compare the reference and, if better on the full calendar, the nominated profile at lambda .97, .99, .995 and .999. | 36 |
| Lambda calendar confirmation | Extend at most two improving new lambda combinations to all 21 origins. Stop expansion if none improves the existing controls. | 30 |
| Completion | Save the bounded comparison and handoff for model-family confirmation and independent assessment. | 0 |

At most **108 new fits**: 12+30+36+30. The predecessor executions made 142 attempts; the combined ceiling remains 250. The catalogue contains 153 distinct reusable origin/specification records, including the baseline's additional 15 origins. The six-origin eligible comparison initially has 138 reusable records: 132 plus six JTD. Four successful JTS records are preserved but excluded. Counts include reuse and must not be added as independent new fits.

The earlier six-origin gains for seasonal .995 and direct-regression .995 are strongly January-driven. Calendar confirmation is therefore the priority after the finite joint comparison. This schedule adds no transformations, lag families, seasonal rules or further grids. It does not interpret Gaussian rankings as sufficient evidence for AL/exAL.

## Scientific and numerical invariants

- Inputs, chronology, gauge masks, transformations, seeds and near-static baseline remain fixed.
- The existing discharge-scale seven-quantile WIS objective is unchanged: equal weight to days 1–8 and 9–28, followed by equal weighting over origins.
- Keep the existing ranking/nomination rules and numerical eligibility. Do not score a candidate on a favorable subset of origins.
- Reuse verified saved forecasts without redraws. Preserve original failed receipts and source hashes.
- The numerical review does not establish posterior approximation accuracy; assessment outcomes remain protected.
- Raw-product and persistence comparisons remain relevant; compatible new-study EMOS and climatology comparisons remain later work.

## Background operation and limits

Four local single-thread workers; eight hours, 8 GiB address space and 64 MiB retained per fit. Maintain the existing 20 GiB disk reserve and 20 GiB total runtime ceiling. Current compact outputs are small; deleting losing forecasts now would damage reproducibility for little space benefit.

Use a detached coordinator and immutable, hash-bound policy/approval/manifests. Stages run in order and cases within a stage run in parallel. A numerical failure stops new dispatch; already active bounded workers may finish. Persistent covariance-cap events trigger the existing stop mechanism. No automatic retries or automatic scientific changes are permitted. No extra remote resources are required for four workers.

The processes continue after this chat ends while the server remains available. This does not guarantee survival through host reboot, scheduler intervention or filesystem failure. Status and logs are inspectable without changing the running checkout. A hold requires a reviewed continuation; do not run a second coordinator.

## Verification before launch

Run the existing native-binding and scope tests plus targeted checks for the six-case JTD saved readback, exact JTS exclusion, predecessor duplicate prevention, fixed 108-fit budget and authorization rejection. These checks start no model fits. Commit the implementation before generating the execution policy so the exported revision is valid. No new full-data pilot is needed.

## Expected duration and subsequent work

The first 12 fits would take roughly 2–3 hours if previous 40-minute runtimes persist with four workers. The entire conditional schedule may require roughly one day, but adaptive configurations can take several hours each; no fixed finish promise is defensible. Report ETAs from actual stage progress, in America/New_York. The controller may finish early when expansion is not justified, or stop on a numerical hold.

After completion, review full-calendar origin/horizon/season results, freeze serious candidates and agree the bounded AL/exAL confirmation and benchmark work. Do not launch those automatically or replace the article's reference fits.
