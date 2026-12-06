# Full-history Gaussian refit integration

The [final report](closeout.md) and its [machine-readable evidence](closeout.json)
cover all fifteen replacement fits. The [eight-stage plan](../full_history_refit_plan.md)
was implemented using full histories from 1987-05-29 through each of five origins.
All actual Gaussian response and covariate constructions match the corresponding
quantile-model inputs. The thirty quantile results remain unchanged.

## Completed stages

| Stage | Completion evidence |
| --- | --- |
| 1. Preserve historical evidence | All fifteen previous run directories and their 1,625 recorded files retain identical paths, sizes and SHA-256 hashes. Previous workflow reports and the local article PDF are separately preserved. |
| 2. Pin corrected execution | Fitting commit `0c3f883e9e7955610ef871202832005aa40242c7`, 444 frozen source files, generated configurations, input hashes and cold starts. The fitting checkout remains unchanged. |
| 3. Verify full-history inputs | All five origins and three Gaussian variants pass actual-constructor comparisons; complete verification observations are separately frozen. |
| 4. Correct prediction and retain fits | Integrated Student-t prediction for U; full Gaussian gauge projections and variational variance factors for M. All fifteen 4,096-draw caches and portable distributions replay exactly. |
| 5. Longest-history pilots | All three December 2022 pilots accepted before launching the remaining cases. |
| 6. Remaining twelve fits | All accepted; zero failed fits; at most three concurrent jobs. All fifteen original full fits remain retained. |
| 7. Independent comparisons | Both 8/28-day windows and both scales checked. Complete-set Monte Carlo checks pass, maximum primary score difference 0.876%. All six dependent tables independently checked; all seven submitted figures preserved. |
| 8. Archive and article integration | Fifteen archive copies, 3,938,365,329 bytes, independently hash-verified. Reviewed article merged into permanent Corrected-3 main; active workflow authority contains fifteen replacements and thirty preserved rows. Final remote verification is recorded by the delivery receipt below. |

## Article and workflow validation

The article main commit is `3ca87006fd8b31b4f98fa03fbd5794e46537c99d` in
`AntonioAPDL/Evironmetrics----Corrected-3`. Its final sequential build has 31 pages,
no unresolved references or citations, and PDF SHA-256
`a6cbae25e70e33c381c79d3ab9f16689000670135afab645b1faa31a89b81b04`.
The [article review](article_review.json) records 180 passing final-suite tests;
the [independent table audit](table_audit.json) checks numerical rounding,
full-precision extrema and bolding, and coverage counts. The Wiley frontmatter
retains its pre-existing box warnings; visual review found no new layout issue.
The PDF is a local review artifact; Overleaf compiles the versioned article source.

The [workflow integration receipt](integration_checks.json) records successful
activation with deep hashes of original fits and archive copies, current manifest,
replay and table-readiness report generation, all 25 authority/integration tests,
and verification of ten retained support sources and receipts. Activation uses
the permanent article checkout, not its staging worktree. An invalid authority
raises an error instead of silently restoring superseded results.

## Scientific interpretation

Fourteen of fifteen Gaussian 28-day transformed-scale scores improve relative
to their predecessors. N-M-T0 at December 2022 worsens; repairs do not guarantee
better scores. N-U-T1 now has the lowest pooled eight-day transformed-scale score,
0.25613, compared with 0.29926 for exAL-M-T1. The latter retains the lowest pooled
28-day score and the minimum among Bayesian variants at all five origins.
Gaussian forecast-transfer retention improves scores at three origins over
28 days and four over eight days. The article now reports these distinctions.

Numerical consistency and predictive-sampling stability do not establish
accuracy against a full-model posterior. The earlier 659-assertion bounded study,
215 targeted preparation assertions, 180 article tests and 25 workflow tests
are separate evidence categories and are not combined into a validation total.
Full-data fit times sum to 7.83 hours across jobs; this is not campaign wall time.

## Execution refinements and retained evidence

The statistical settings remained attached to their original rows. No new
statistical tuning was performed. Per-case Monte Carlo checks were added during
monitoring to expose a problem sooner, while retaining the complete-set check.
One runtime article-controller logging collision occurred before any article
command ran. Its entire failed attempt remains preserved. The repaired controller
passed command-start/completion and archive-preservation fixtures, reused and
reverified the completed archive without rewriting its index, and completed the
article checks. Fitting code, fitted objects and score values were unaffected.
The [support snapshot](../full_refit_support/README.md) retains the final helper
sources, restart provenance and fixture receipt.

Campaign control root:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01/control`.
Full-fit archive:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gaussian_full_fit_archives/gaussian_correctness_refit_20261205_r01`.

`final_integration/before_promotion_inventory.json` under the control root records
25 preserved workflow-report/PDF files. `final_integration/delivery_receipt.json`
records the final source/article main commits, normal pushes and remote-head
verification after delivery. `workflow_status.json` records all eight completed
stages. Earlier dated bounded-study reports remain historical evidence.
