# GEFS historical-manifest reader recovery and continuation

This prospective amendment follows the
[continuation plan](gefs_bounded_continuation_plan_20261211.md) and its
[actual execution record](gefs_bounded_continuation_execution_20261211.md).
It corrects the observed input-size incompatibility before repeating the
actual qualification. It does not renew a historical authority, reset costs,
authorize model fitting or accept any scientific source.

## Evidence and scope

The previous actual child stopped before constructing the resource session:
the generic 2 MiB JSON reader rejected the immutable 3,941,765-byte resource
manifest. Its HOLD, complete stderr diagnostic, source and stopped producer
identities must remain available. Passing synthetic tests did not establish
that this actual input was readable.

Use a separate physical worktree, branch and `monitor/bounded_metadata_r02`
controls. Retain the still-unused `run=bounded_continuation_r01` output name.
Reuse the exact saved remaining manifest and its original immutable source;
do not copy another 2.36 MB into the shared 4 MiB monitor quota. The remaining
scope stays 951 parents / 1,886 exact missing queries. All ten historical
metadata requests and their 26,033 body / 3,980 header bytes remain charged
once. No new network request occurred during the failed qualification.

## Implementation and verification

1. Add a role-specific reader for the exact bound resource manifest, with a
   4 MiB upper bound, exact canonical path/length/SHA-256 checks on the actual
   bounded bytes parsed, duplicate-key and nonfinite-value rejection, and an
   unchanged-file check. Keep generic
   evidence at 2 MiB. Cover the actual 3,941,765-byte manifest, changed bindings,
   hostile JSON and files above the role-specific bound.
2. Bind the preserved failed qualification, its source and complete existing
   launch/authority/diagnostic/exit lineage; verify its parent and child
   remain stopped. Recheck the old source even when closed controls are
   cached, and refuse aliased control witnesses. Validate actual sizes at
   every direct JSON-read caller;
   distinguish the separate remaining-manifest reader. Independent review
   must inspect the new source and the original failure.
3. Repeat meaningful controller/resource tests. Reuse unchanged successful
   manifest tests; repeat only tests justified by the correction and any
   discovered issue. Commit and push sources before actual admission, then
   freeze their physical paths. Record source identities and commands.
4. Publish counted r02 plan/qualification authority under the original packet
   lock and monitor quota. Run the actual network-prohibited qualification
   with the same 512 MiB child / 2 GiB parent / 64 MiB file limits. Verify
   process/start/command/kernel limits independently. Exercise all three reuse
   modes with actual resource accounting; preserve any failure without retry.
5. If qualification passes, analyze full callback timings, setup overhead and
   total wall time. Admit an explicit finite production parent count only if
   its projected guard plus request time and closeout fit the unchanged
   review and original resource expiry. Record uncertainty in network time;
   offline timing is not a network benchmark. No automatic qualification-to-
   production transition is permitted.
6. Production retains the continuous cumulative Budget, exact one-pass query
   domain, first mixed-twelve audit, 64-parent checkpoints, single new output,
   bounded stderr/cleanup and original fresh free-space/cap calculations.
   Stop at any unknown ledger, old evidence change, unqualified range/role,
   request failure, cap refusal or deadline. Do not retry or spend a new quota.
7. Verify ledger/receipt/source identities independently, report actual
   completion counts and remaining work, update the execution document and
   merge reviewed commits. Preserve main's preexisting user changes and all
   protected fit/article objects. Further scientific acceptance and full
   input-bundle construction remain separately gated.

## Unchanged boundaries

Review remains **December 11, 2026, 5:30 p.m. Pacific**; the original resource
expiry remains **6:00 p.m. Pacific**. Original index launch/review boundaries
remain historical and are not rewritten. All original cumulative storage,
request/body/header, ancillary, summary, monitor, scratch and free-space
requirements continue to apply. The 7200-second production acquisition plus
outer closeout must fit the review. No native GRIB GET, source adoption,
fit/refit, parameter selection, manuscript change or new external message is
part of this stage.

Append measured decisions and results to the
[recovery execution record](gefs_bounded_reader_recovery_execution_20261211.md).
