# Owned historical-download worker: audited implementation plan

December 11, 2026, Pacific. Baseline main:
`119a6c148ab1e9cce346bebdd5b7bdf66adbf71b` (PR 65).
Branch: `audit/nldas-owned-worker-20261211`.

This implements the narrow remaining task identified in the
[session execution](nldas_session_execution_20261211.md), while the existing
GEFS controller continues. The authorized result is an actually exercised,
bounded **offline** owned-worker and private-credential interface around the
unchanged Session. It is not a grant for real acquisition, source acceptance,
calibration, replacement fits or article revision.

## Audit and scope decision

The existing monthly campaign, native capture, independent replay and Session
already cover calendars, no-retry accounting, strict daily operators and the
Basic/token/Bearer lifecycle. Their 136 monthly and 44 session tests previously
passed. They do not enforce termination of a blocked Session callback from an
external owning process, nor supply a qualified real-file credential interface.
Those are the two missing seams. Rebuilding the campaign, repeating its parser
tests or creating another source register would not address them.

Reuse the existing `Session`, its fictional three-month HTTP fixture, independent
monthly auditor, fixed Earthdata host and public credential encoding rules.
Preserve all executed source bytes. Use the established owned-process patterns
only as references; do not invoke their obsolete grants or borrow GEFS capacity.

The older pilot's credential helper checks a path before parsing it by name.
The new loader instead binds validation and parsing to one bounded descriptor
snapshot, so ownership/mode/link and replacement checks refer to the bytes read.
This is a justified tightening of custody for the new seam, without rewriting
the previous pilot's actual execution record.

## 1. Freeze the owned-worker contract

Require exact typed public scope: interpreter, entry/dependency identities,
ordered unique selected month indices, one temporary output root, a nonprivate
child payload, finite review/closeout deadlines and explicit OS/wall limits.
Permit only the declared fictional qualification mode in this release. No
default connection factory, live credential path, retry, resume or real-data CLI
is added.

Source and resource preflight must pass before a child is spawned or a worker
artifact root is created. Recheck time and admission at publication/spawn seams.
A real held-source canary uses only the existing two NLDAS prefix profiles;
it must not require all eleven final-bundle profiles or already complete history.
Positive fictional callbacks establish control flow, not scientific authority.

Bind interpreter/entry/dependencies and pass only public request-file paths on
the command line. Child scope and dependency identities are checked before entry.
Do not claim isolation from a hostile same-user process or a full OS sandbox.

## 2. Implement custody, termination and bounded closeout

- Start one new POSIX session/process group. Record PID, Linux start ticks and
  group ownership; keep the leader unreaped until any required group cleanup,
  avoiding accidental signals to a reused PID. Never signal an existing job.
- Set child address-space, CPU and per-file limits before the bound entry runs.
  Enforce a separate parent monotonic wall clock. TERM and KILL have finite
  cleanup budgets. Test a child that ignores TERM and a leader that exits while
  a group member remains. An unproved cleanup stays held.
- Handle catchable parent termination with a scoped main-thread SIGTERM handler:
  allow owned-child cleanup and fixed closeout, suppress repeated termination
  during cleanup, then restore the caller's handler. Defer interruption across
  child-handle construction until ownership is available. Test an externally
  terminated parent with a blocked child. SIGKILL, host failure and escape from
  the owned process group are outside this guarantee.
- Discard stdout/stderr rather than persisting arbitrary exception text that
  could contain private values. Publish only fixed categories and explicit
  exit/termination facts in a reserved, exclusive, fsynced supervisor receipt.
  Do not report missing child costs or unmeasured residuals as zero.
- Keep the supervisor receipt's stored prepublication self-identity distinct
  from the returned actual identity. A failed durable publication is a hold,
  with its reserved exposure retained. No automatic retry follows failure.
  Reserve request-publication exposure before writing as well; a partly failed
  publication cannot be represented as zero retained bytes.
- Parent admission callbacks are trusted, bounded local functions. An in-process
  callback in the parent cannot itself be preempted by the child's wall limit;
  document this limit instead of claiming arbitrary callback confinement.

The private loader accepts an explicit canonical temporary file only: owned
regular file, exact mode 0600, one link, no symlink, bounded complete read,
unchanged descriptor/path identity, and no conflicting authentication environment
override. Parse the snapshot in memory for `urs.earthdata.nasa.gov`. Refuse
malformed, missing, duplicate/ambiguous or unsuitable credentials with a fixed
nonprivate category. The Session invokes it only after eligibility/resource/time
checks; this phase never reads the user's real credential file.

## 3. Focused verification and actual offline execution

Add tests only for the new seams: contract type/scope/identity failures, held or
expired admission, credential file custody and encoding, OS limits, TERM/KILL,
leader/descendant cleanup, source changes, failed publication and safe reports.
An independent reviewer supplies distinct adversarial cases and examines final
source and output identities. Avoid doubling old counts into new test totals.

Launch a real owned child around the actual unchanged Session for fictional
January 1993, leap February 1996 and final-partial September 2020. Reuse the
existing nine in-memory HTTP operations and independent physical replay. Load
only a deliberately created owned 0600 fake credential file, checking the actual
Basic/token/Bearer handoff. Compare observed child OS limits to the contract.

Exercise selected real blocked-callback/failure children as well as the positive
case. Check bounded termination and absence of private canaries from every
retained noncredential artifact. The fake credential fixture is private test
input, not a publishable artifact. Preserve exact observed fixture costs, file
counts and identities; separate successful evidence from killed-child unknowns.
Run the actual held-source canary before any spawn/credential/artifact side effect.

Confine the driver to temporary local files and at most 512 MiB address space
per child, 120 CPU seconds, 256 KiB per file and 180 seconds per worker, with
shorter actual fixture timeouts. Reserve a small total fixture directory budget.
Deny real network access; allow only the single fixed small source-view input
under project runtime. No real credential, native archive or fitting code is read.
Remove temporary children and fixture files after reporting. Save a compact
reproducible qualification report in the established model-audit documentation.

## 4. Reconcile, integrate and hand off

Verify source/artifact identities and independent replay after final source
freeze. Recheck the thirteen preserved sources, six pre-existing user files,
clean Corrected-3 article and exact active GEFS process identities. The active
collector must not be edited, restarted, rescanned or given expanded limits.
Refresh health only from its fixed launch/progress/closure records.

Record findings, changes from this plan, actual test/fixture counts, reproduction
commands and limitations. Commit only the new worker/qualification/test/docs
files, push the branch, review its exact diff and merge through a pull request
with an expected-head check. Fast-forward the main checkout while preserving
its existing user edits. No broad staging or force push is needed.

Exit criterion: independently checked offline owned-worker qualification is
complete, with durable evidence and no surviving fixture process. Production
readiness remains false. Real historical acquisition still requires positive
scoped source evidence, independently verified reuse and exact missing requests,
fresh joint storage admission, a source-bound finite live grant and qualified
real transport wiring. The next scientific milestone remains one complete
January 23, 2021 bundle through nine no-fit readers before wider expansion.
