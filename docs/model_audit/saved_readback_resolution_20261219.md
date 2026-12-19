# Saved-reference readback resolution and continuation

December 19, 2026. The original 72 scientific cases completed numerical
qualification at **9:40:12 p.m. Boston on December 18**, with zero remaining fits
and zero numerical failures. Closeout failed before scoring; the overnight
coordinator correctly stopped at 9:40:17 p.m. without claiming or starting the
broader batch. The previously estimated morning completion therefore did not
occur. The failed controller/logs and original code remain preserved.

## Exact defect and evidence

`gsc_case` compared a JSON-decoded manifest reference with a freshly constructed
R reference using `identical()`. Python's integral JSON byte count decodes as an
R integer, whereas `file.info()$size` supplies a double. All 54 augmented cases
had equal path, byte value and SHA-256, but this storage-mode difference caused
the receipt-manifest test to fail. Other tested receipt/manifest identity fields
matched. There is no evidence here of a modified forecast or input file.

The fix applies the already available `gsc_canonical` JSON normalization to both
sides of that comparison. Exact file identities remain checked; a regression
test confirms that changing path, byte value or hash is still rejected. The
five regression assertions passed. The actual 72-record readback then passed
with original forecasts, reviews and source references; no fits or forecasts
were regenerated. This real saved-record readback covers the boundary missed
by the earlier constructor/manifest and synthetic-scoring checks.

## Preservation and scientific scope

The separate resolution runtime is
`project1_ucsc_phd_runtime/covariate_readback_resolution_20261219_r01/`.
It binds the original terminal fit receipt, failed log and a copy of the hold
status, plus the corrected closeout execution plan and its code. The old
`comparison/closeout.log` is retained. New successful closeout files occupy the
previously absent output directory, while the resolution attempt keeps its own
log. Original fitting checkouts, case receipts, forecasts and numerical reviews
are unchanged.

The successful scoring receipt is published only after the same registered
72-case comparison completes. The original failed attempt remains explicit;
this is a reviewed saved-output repair, not an automatic model retry. No score
objective, mask, support policy, candidate, seed, prior or numerical setting is
changed. All 42 successful recovery cases completed at 50 iterations, in about
35.3–41.9 minutes, with peak RSS about 1.32–1.72 GiB.

## Existing approval and daytime continuation

The owner's explicit approval of the conditional broader batch still covers
the fixed reference and single registered challenger on all 21 calibration
origins, at most 30 new Gaussian M-T1 cases and the unchanged score/review.
The original coordinator never created a production batch claim or started any
of those fits. Therefore the next execution is a continuation of unstarted,
already approved cases, not permission for additional candidates or a retry of
a failed fit.

Preserve the held overnight coordinator runtime and create a separate reviewed
continuation runtime. Reuse the unchanged original policy and owner approval.
Start only after the corrected comparison is complete, so the elapsed midnight
waiting deadline is not reset or extended. Bind the new execution to the
corrected reader before any case starts; this also fixes the corresponding
fresh-reference comparison in the future broader readback. The finite batch
retains four single-thread workers, 8 GiB/eight-hour per-case limits, no automatic
retries, 2 GiB retention and the 20 GiB disk reserve.

This continuation does not enable higher lambda, new features, AL/exAL,
assessment scoring, article changes or final all-family selection. The
[approved plan](overnight_calibration_completion_20261218.md) and original
nomination rule otherwise remain unchanged. The live pointer, completion
receipt and final review must distinguish the failed overnight handoff from
the later successful readback and actual broader start time.

## Completed scoring and current scientific findings

The corrected 72-case comparison completed on December 19. All 167 eligible
origin-target pairs out of 168 requested are shared by all 12 candidates. The
original December 13, 2021 quality exclusion remains unchanged. No observed
assessment outcome was read; forecasts and the scoring/nomination rules are
unchanged.

| Specification | Raw-discharge WIS | Gain against P0/.97 | Weighted 90% coverage |
|---|---:|---:|---:|
| P0/.97 reference | 1.136049 | Reference | 84.3% |
| P0/.99 | 1.074660 | 5.40% | 87.2% |
| PI/.99: add PPT × soil | 0.972240 | 14.42% | 89.7% |
| PAI/.99: add antecedent and PPT × soil | 0.971305 | 14.50% | 81.6% |

The registered winner is PAI/.99. Both fixed draw partitions nominate it, but
leaving out January nominates PI/.95 and leaving out September nominates PI/.99.
These are sensitivity findings, not independently validated alternative winners.
January supplies 92.5% of PAI/.99's net gain against P0/.97; omitting it reduces
the gain to 1.92%, below the original 2% nomination threshold. PI/.99 retains a
2.13% gain against the reference when January is omitted. Large events can
dominate absolute discharge-scale loss by design; do not remove January or
change the primary objective to obtain a different ranking.

Interaction is the stronger feature signal: at lambda .99, adding it to P0 lowers
WIS by about 9.53%. Antecedent rainfall alone slightly worsens P0/.99 (1.076307
versus 1.074660). Adding antecedent rainfall to PI/.99 lowers WIS by only 0.096%,
although it changes the horizon tradeoff: PAI/.99 short/long WIS is .573405/1.369206
versus PI/.99 .623609/1.320871. Its narrower intervals also have materially lower
descriptive coverage. This does not establish that the antecedent term is useful
generally, that the small ordering is practically meaningful, or that either
Gaussian forecast is adequately calibrated in other episodes. Coverage values
use equal origin/horizon-group weighting; they are not 167 independent trials.
Predictive zero mass is about 14.66% for PAI/.99 and 15.30% for PI/.99, versus
17.78% for P0/.97, under the unchanged clipping policy.

The readable full comparison is in the resolution runtime's
`score_review/review.md`; its companion JSON and linked tables include paired
origin/horizon gains, seasons, widths, reliability, zero mass and fixed-setting
structural contrasts. The current selection is a six-origin calibration
nomination, not final model selection or assessment evidence.

## Actual broader launch and next decisions

The reviewed continuation launched **December 19 at 11:25 a.m. Boston** under
the original explicit approval, using the corrected reader in its frozen
checkout. The new runtime is
`project1_ucsc_phd_runtime/overnight_calibration_execution_20261219_r02/`.
It contains 30 previously unstarted cases, reuses the 12 completed reference and
winner cases, and therefore will compare 42 records across 21 origins. The
original held overnight runtime is retained. No failed model fit was retried.

At measured 35–42 minute costs, four workers suggest completion roughly
**4:30–6 p.m. Boston on December 19**, conditional on similar convergence and no
holds. The previous morning ETA was invalidated by the reporting failure, not
by slow model fitting. The current pointer records the actual continuation and
links the successful score receipt and preserved resolution evidence.

Next review the full-calendar paired WIS, event/season/horizon sensitivity,
coverage and width for the two approved complete configurations. This answers
the current question without enlarging the search. Do not infer the separate
benefit of lambda or antecedent rainfall from that two-configuration comparison.

PI/.99 remains an important potential later challenger because it is simpler,
nearly tied in WIS and has stronger descriptive coverage in the six-origin
screen. A fully matched 21-origin PI/.99 comparison would require **15 additional
fits**, reusing its six saved cases; these are not authorized or scheduled here.
Before claiming the antecedent feature improves forecasting, either agree that
comparison or explicitly limit the claim to the tested combined specification.
Do not replace the registered winner after seeing ancillary diagnostics.

Higher-lambda grids, new feature windows, seasonal uncertainty profiles and
AL/exAL confirmation remain subsequent finite decisions. If the broader gain
remains episode-sensitive or coverage remains poor, address that evidence before
adding more candidate functions. The approved continuation stops after its
scoring/review, preserving the assessment calendar and article/reference release.
