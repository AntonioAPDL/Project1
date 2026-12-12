# Restore the existing collector's independent deadline monitor

December 11, 2026, Pacific. Baseline main
`e3e0b9ee259804e5b3658b73845d74d5b42d372f` (PR 66).
This is a justified narrow addition to the completed offline NLDAS-worker task.

## Actual finding and decision

The GEFS metadata collector's original outer supervisor, PID 2128052 / start
1937379626, disappeared between the last positive check and the December 11
23:35 check. No outer exit/cleanup record exists; its 32 KiB stderr file remains
entirely unused NUL padding. The old tool session is unavailable. The cause is
UNKNOWN. The original overall wall deadline had not arrived, so ordinary planned
expiry does not explain the observation.

The exact original parent, PID 2129133 / start 1937385857, continues under PID 1.
Batch 3 independently closed at 23:35:32 PST with 128 accepted parents and no
uncertainty, bringing acceptance to **521/960**. Batch 4 launched at 23:36:34 PST.
The parent still checks finite batches, cumulative query/body/header/storage
caps, source identities, authority, review/expiry and its owned child's wall
deadline. Its own CPU use is far below its kernel limit. These facts support
leaving the progressing job intact. They do not restore the lost independent
overall deadline if the parent itself blocks in validation or I/O.

Implement and qualify one separate **non-acquisition guardian**, attached to
the existing exact parent. It starts no collector, retries no query, changes no
executed source, authority, allowance, deadline or accepted receipt. The user's
current instruction authorizes important operational decisions and monitoring;
the original approved shutdown boundary remains the action limit.

## Contract, resource bound and action policy

1. Bind the original outer intent, parent launch, authority and source identities;
   verify the old outer is absent and the exact original parent is present.
   Use a new single-use directory and explicit narrow contract. Never overwrite
   old controls or pretend the guardian was the original supervisor.
2. Give the guardian a separate maximum **64 KiB retained control content** and
   **16 KiB scratch**, with a fresh free-space check. Preserve the complete old
   reservation and all spent costs. A saved reservation comparison is not a fresh
   global inventory. Do not invoke a competing active-inventory scan.
3. Use 512 MiB address-space, 120 CPU-second and 64 KiB per-file kernel bounds.
   Bound heartbeat/final publication and reserve closeout in advance. Discard
   arbitrary stdout/stderr. Use fixed categories and public process facts only.
   No credential, network, scientific archive, request ledger or fitting access.
   Execute an immutable standalone source copy in the new runtime directory,
   not the reusable worktree. Within 64 KiB, bound source/authority/launch/
   heartbeat/final content at 24/12/4/4/16 KiB respectively, leaving 4 KiB padding.
4. Inspect exact process identities, bounded fixed launch/closure records and
   source identities at a 60-second cadence. Bind a real monotonic bound as well
   as UTC so a clock adjustment cannot extend the approved lifetime.
5. Before the original overall boundary, observe and record only. Natural parent
   completion ends the guardian without signalling. Guardian closure does not
   prove successful metadata completion; an unexpected surviving child stays
   unresolved. A PID/start/argv/source
   mismatch never permits signalling a replacement process.
6. The original outer boundary is **December 12, 20:05 UTC (12:05 PST)**,
   review plus its already declared 300-second cleanup allowance. Only if that
   boundary arrives with the exact parent still present may the guardian send
   TERM and allow its existing child cleanup. If necessary, bound additional
   child/parent termination by exact independently checked identities. Do not
   use broad process-group signals or claim to reap a process that is not its
   child. End guardian closeout within a separately finite short allowance.
   Production signals use a stable open process-directory descriptor and
   `pidfd_send_signal`, with identity checked through that descriptor after
   opening. This avoids the PID reuse race of a numeric-PID signal. The current
   server supports that documented interface even though `pidfd_open` is absent;
   a self-only signal-zero probe confirmed compatibility. See the Linux
   [man-pages process-descriptor documentation](https://man7.org/linux/man-pages/man2/pidfd_send_signal.2.html).
7. Catchable termination of the guardian itself records an interrupted hold;
   it must not terminate the collector early. SIGKILL/host failure remain outside
   the guardian's cleanup guarantee. No automatic guardian/collector restart.

## Qualification, actual launch and integration

Test PID reuse, argument/source changes, current-child changes, parent completion,
boundary-only action, fixed cleanup budgets, failed publication, expiry and
catchable guardian termination. Independently test the action policy using small
owned synthetic processes; do not signal the actual collector during qualification.

After final source freeze and independent review, prepare the separately budgeted
contract, launch exactly one detached guardian with private-free environment and
DEVNULL output, and verify its PID/start identity and initial heartbeat. Keep the
live contract and its bound source immutable through execution. Record the actual
adoption as a new fact rather than rewriting the missing original outer outcome.

Commit the reusable guardian, focused checks and execution record through a
separate expected-head pull request. Preserve all user edits and the article.
This restores the independent overall backstop only; it does not certify input
sources, complete the 51 bundles, or authorize fitting. The completed NLDAS
qualification remains unchanged in PR 66.
