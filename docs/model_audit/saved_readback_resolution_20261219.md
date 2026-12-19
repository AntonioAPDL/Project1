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
