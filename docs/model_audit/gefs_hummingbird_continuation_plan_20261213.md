# Qualified Hummingbird continuation

Prepared December 13, 2026 (Pacific time). This amends the operational path in
the [acceleration plan](gefs_local_hummingbird_acceleration_plan_20261212.md).
The [earlier execution record](gefs_dual_site_execution_20261212.md) remains a
dated observation. This plan covers GEFS acquisition infrastructure only;
scientific source acceptance, complete input release and model fitting retain
their separate requirements.

## Decisions supported by the actual checks

The account works. Its intended public key was absent from the remote
`authorized_keys`, despite the earlier copy attempt. The user's private
authenticated connection permits inspection and the already requested public
key installation. Preserve all existing keys, back up the original file, add
only the verified public key and test a fresh connection. No password or private
key belongs in source, logs or transferred packages.

Use the current documented `hb.ucsc.edu` endpoint for direct SFTP. The older
`hbfeeder` name did not resolve. Bind the actual, nonsymlink BeeGFS home path
under `/mnt/beegfs/home/jaguir26`. Execute Python, dependency checks, storage
probes and numerical work inside finite Slurm allocations. Login-node work
consists of transfer, literal checksums and scheduler commands. The current
[Hummingbird guide](https://hummingbird.ucsc.edu/getting-started/) governs this
choice; older instructions remain historical evidence.

The first Slurm software check found no ecCodes. Install pinned official binary
wheels into a new private environment, offline on Hummingbird, with hashes and
dependency closure checked before transfer. Reuse the accepted environment if
installation passes but a later independent phase fails. Preserve the failed
overall job and each successful phase separately. The measured software quote
is 99,545,718 bytes of wheels and a 691,698,824-byte unpack/install peak. A new
768 MiB software scope prices that peak; the original 512 MiB proposal does not
cover it. Retain the wheelhouse and failed attempts in resource accounting.

The administrative quota query requires unavailable administrator credentials.
Do not read those credentials or describe the filesystem's free space as the
user's quota headroom. Instead qualify a bounded, per-batch capacity protocol.
It proves the exact batch's byte and inode write capacity immediately before
that batch, then removes only its own verified scratch. It does not reserve
future capacity or establish a quota limit. A failure prevents the weather
worker from starting.

BeeGFS can return success from `posix_fallocate` while reporting zero allocated
blocks. Such a result alone fails. The compatibility path must write every
requested byte, fsync, read every byte back and verify its contents. Report the
literal block counts and explicitly distinguish complete-I/O evidence from
POSIX block-allocation evidence. Tests must cover short writes, partial reads,
unexpected contents, deadlines, capacity errors, ownership changes and cleanup.
Retain the original allocation-accounting HOLD; do not relabel it as a pass.

## Ordered work and acceptance

| Stage | Work | Required acceptance | On failure |
|---|---|---|---|
| 1. Access and site | Verify private authentication, real home, current transfer endpoint and exact Slurm association | Bound public records; no credential disclosure | Keep the existing local coordinator |
| 2. Software | Verify pinned wheel lengths/hashes, offline install and imports in Slurm | Closed software report for the exact venv invocation and native ecCodes | Preserve HOLD; repair in a new scope only |
| 3. Storage and extraction | In the intended production parent, demonstrate 32 MiB and 265 file inodes; run the original 32-field/two-day retained fixture | Closed capacity receipt and exact daily equality with accepted local output; zero archive requests | No remote numerical grant |
| 4. Review | Test transfer membership, source hashes, proof rejection, concurrency, timing, closure and predecessor accounting | All focused integration checks pass | Resolve failures before preparing a successor |
| 5. Handoff | Only while r01 remains in its reviewed waiting phase, stop its exact owned worker and let its watcher close | Physical closure, empty native store, absent post-wait checkpoints, sealed immutable inventory outside the old trees | If issuance has begun, retain r01; no forced reassignment |
| 6. New authority | Freeze all 11 sources, qualification, remote evidence and predecessor receipt in new r02 namespaces | Fresh two-volume admission, exact hashes, independent bounded preflight and 44-member portable fixture package | Preserve the new attempt without launch |
| 7. Launch | Start finite coordinator and independent watcher; wait for accepted metadata and its physical closure | Exact live identities, fresh heartbeat, empty error log and zero premature requests | Owned cleanup and truthful HOLD |
| 8. Measure and collect | Disjoint local/remote 1/2/4/8-worker pilots plus mixed 4/8-worker pilots; complete days assigned once | Independent local replay of each returned batch, exact ranges and generation, complete spending | Stop affected work; never reset or repeat uncertain requests |
| 9. Close and report | Replay the union, reconcile all requests and retained bytes, commit/push/merge the implementation and dated evidence | 10,416 new fields/651 daily definitions for numerical completion; separate scientific gates remain | Report partial progress, pending work and actual processes |

## Remote batch and transfer contract

Use one private source-bound package per batch. Direct SFTP transfers only
declared files to a new directory, without recursive copying, resume, globbing
or silent error suppression. Verify all remote hashes before `sbatch`.
Applications run with no scheduler requeue and explicit CPU, memory and wall
limits. Preserve the exact job ID, name, user, working directory and package
hash. Poll `squeue` at one-minute intervals; use `sacct` for terminal
reconciliation, following its [accounting guidance](https://slurm.schedmd.com/sacct.html).
Cancellation requires a fresh match to the owned job; never cancel by user or
an ambiguous name.

Before any native HTTP request, the packaged capacity child proves the exact
allocation budget and `2*n + 9` inodes for at most 128 fields. It has no network,
DNS or child-process capability. Run it in its own process so that its permanent
audit restriction cannot be bypassed or accidentally inherited by the later
weather worker. Bind its receipt to the source hash, batch hash and Slurm ID.
Download this small receipt and the closed return inventory first. Reject
missing/mismatched capacity or unexpected inventory before transferring the
native body. Independently decode and replay accepted returns locally.

## Prospective resources and numerical equivalence

The new remote-enabled r02 authority has a **6 GiB joint logical ceiling**.
It prices the full allowed 2 GiB native body, derived/control records, a
320 MiB incoming packet and the closed zero-issuance r01. The prior 4 GiB
closed-candidate cap, 5 GiB r01 authority and all spent allowances remain
unchanged. Add the predecessor's preserved logical bytes exactly once;
physical free space already reflects its allocated bytes.

Retain the `/data` 30 GiB floor, 40 GiB uncredited obligation, 320 MiB scratch
and up to 128 MiB new control growth. Retain the independent `/home` 30 GiB
floor, 320 MiB scratch and all remaining native/incoming growth. The incoming
320 MiB reservation exceeds the proved worst 128-field packet bound, including
the 2 MiB maximum per native message, derived records, block padding and
control files. Cap remote native retention at 4 GiB/30,000 inodes and preserve
a 10 GiB filesystem floor. Neither this cap nor the per-batch write test is an
administrative quota reservation.

The five actually qualified numerical sources remain unchanged. Freeze the
expanded 11-source infrastructure registry in the successor. Use the accepted
local qualification and run the same original fixture on Hummingbird before
admission. Do not substitute a newly generated fixture to obtain agreement.
Preserve UTC intervals, physical units and both physical and `log(1+x)` values.

Choose worker counts using fully accepted end-to-end trial time, including
queue, capacity, transfer and local replay. Exclude mixed-trial component times
from single-site baselines. Use the smallest worker count within 10% of the
best measured throughput. Select mixed production only when its predicted
saving exceeds the larger of 15 minutes and 10% of remaining single-site time.
The combined request limit is eight; no speed claim follows from offline
fixture timing.

## Reproducibility and scope

Write new receipts outside sealed predecessor namespaces. Record exact source
and evidence identities, job/process witnesses, actual limits, test results,
resource observations and all failed attempts. New documentation links the
dated earlier records rather than replacing their observations. Preserve user
changes and the nested Corrected-3 article checkout. Merge only the reviewed
implementation branch using its expected head SHA, then fast-forward main and
verify preserved file hashes. A healthy background launch is preparation in
progress, not a completed GEFS union or permission to fit models.
