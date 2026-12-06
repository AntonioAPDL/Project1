# Runtime support source snapshot

These small source files provide the forecast Monte Carlo checks, portable distribution exports, article follow-up and final report generation. The source manifest records their original paths and exact hashes. No fits, predictive draws, logs or controller state are included.

The main fit supervisor, Gaussian implementations and bounded audit are retained separately in the workflow Git history at the recorded fitting commit. The scripts here retain their original absolute campaign paths and should be treated as execution evidence. Use their explicit arguments and configurations when preparing a new isolated campaign; do not start another controller against an existing completed campaign.

The Monte Carlo supervisor was updated on 6 December to check every newly accepted case promptly while preserving the final complete fifteen-case assessment. The source manifest records its prior and replacement hashes and runtime restart evidence; the prior source remains in Git history. Fitting and score-generation sources were unchanged.

The closeout generator additionally checks all 1,625 recorded files in the fifteen previous Gaussian run directories against the pinned historical inventory. This final preservation check verifies exact membership, sizes and hashes, and separately checks retained previous article snapshots. Capturing the generator source does not perform that hash pass or generate a final report.

Article follow-up attempt 1 completed the archive but stopped before executing an article command because a logging keyword duplicated the event function argument. Its complete directory is retained as `control/article_followup_attempt1_failed`. Attempt 2 repairs the logging call, reuses and verifies the preserved archive proof, and keeps the canonical active path `control/article_followup`. The snapshot includes the repaired source/configuration, static attempt provenance and fixture receipt; their prior hashes remain in the source manifest and Git history.

Recheck this snapshot from the workflow repository with:

```bash
python3 scripts/archive_gaussian_refit_support.py --check
```
