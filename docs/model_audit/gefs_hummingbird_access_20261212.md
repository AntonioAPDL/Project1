# Hummingbird access and bounded GEFS qualification

Updated December 13, 2026, America/Los_Angeles. This record belongs to the
[local/Hummingbird acceleration plan](gefs_local_hummingbird_acceleration_plan_20261212.md).
The original local-only campaign and its frozen sources remain unchanged.

## Observed access and scheduler

The first strict noninteractive SSH probe returned 255 (authentication denied).
A bounded public-key diagnostic on `jerez.be.ucsc.edu` showed that the existing
Ed25519 key was offered but not accepted. The user subsequently established a
password-authenticated SSH multiplex master privately. The private socket
`/home/jaguir26/.ssh/hb-codex-20261212-r01.sock` was checked for ownership,
permissions and a live master before reuse. No password, private key or
Earthdata/GDEX credential is in a package, argument, receipt or repository.

Basic remote commands established the following facts:

| Item | Actual observation |
|---|---|
| Login/transfer endpoint | `hb.ucsc.edu`; SSH and direct SFTP work through the verified master |
| Physical home | `/mnt/beegfs/home/jaguir26` |
| Account/partition | `128x24` / `128x24`, QoS `normal`, cluster `hummingbird` |
| System interpreter | `/usr/bin/python3.9`, CPython 3.9.25 on compute node `node-06` |
| System requests | 2.25.1 |
| System ecCodes | Missing; initial software qualification returned HOLD |
| Filesystem free space | Large shared BeeGFS capacity; not evidence of an individual quota |
| Administrative quota | Not established: standard quota gives no usable value; BeeGFS CLI cannot read its protected authentication configuration |

The old `hbfeeder.ucsc.edu` name does not resolve. The current
[UCSC guidance](https://hummingbird.ucsc.edu/getting-started/) explicitly supports
SFTP to `hb.ucsc.edu` and requires Python/application execution through Slurm.
A bounded retrieval retained the 90,865-byte page's SHA-256 and observation time
in `current.ucsc.execution.transfer.policy.json`. No application has run on the
login node. Protected site files were neither read nor bypassed.

## Qualification jobs and evidence

Public runtime receipts are retained under:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_hummingbird_qualification_20261212_r01
```

1. Job **1064221**, `gefs-software-q-r01`, used one CPU, 2 GiB and five minutes.
   The source-bound software probe closed with **HOLD** because ecCodes was
   absent. Its actual HTTP count and installations were zero. Its original
   reports and terminal failure remain preserved.
2. A separately authorized offline bootstrap uses a new private namespace,
   `/mnt/beegfs/home/jaguir26/gefs_env_20261212_r01`. Fourteen binary wheels were
   selected for CPython 3.9/Linux x86-64 and verified against official PyPI
   metadata, exact response lengths and published SHA-256 values. Their total
   compressed payload is **99,545,718 bytes**; all public metadata/wheel response
   bodies total **100,045,228 bytes**. No Hummingbird package download is needed.
   The exact prospective unpack/install peak is **691,698,824 bytes**, which
   justifies the authorized **768 MiB** environment/wheels/temporary cap.
   The local wheelhouse preserves the local free-space floor and all priced
   native-growth/return reservations.
3. Job **1064222**, `gefs-env-q-r01`, uses two CPUs, 2 GiB and 15 minutes, no
   requeue/mail, one numerical-library thread and a new private venv. Its
   staged source/wheel hashes were checked before submission. Installation uses
   offline binary wheels with `--no-index --require-hashes --no-deps`, no cache,
   no bytecode and no implicit retry. It then probes the exact venv with user
   packages and import overrides disabled, followed by a bounded **32 MiB /
   265-inode** write-capacity protocol. This job does not request GEFS data.
   Its original monitor expected the wrong job-name literal and refused the
   identity mismatch without cancelling any job. A separate source-bound
   recovery monitor tracks the script-proven actual name and the same job ID;
   no resubmission or namespace reuse occurred.

The bootstrap authority, source freeze, staged inventory and monitoring
receipts are `bootstrap.authority.json`, `bootstrap.stage.json`,
`environment.bootstrap.py`, `bootstrap.controller.py` and
`bootstrap.recovery.*.json`. Official-wheel provenance is
`wheelhouse/wheelhouse.accepted.json`; the wheel payloads/lock are outside Git
at `/home/jaguir26/project1_ucsc_phd_gefs_hb_wheels_20261212_r01`.
The bootstrap closed FAILED at 00:03:31 PST. Installation and its exact venv
software probe **passed**; the overall bootstrap **HOLD** arose only from the
capacity protocol. BeeGFS returned from `posix_fallocate`, but `st_blocks` did not
demonstrate allocation. This is not evidence of a quota denial. The immutable
HOLD and scratch remain preserved. `bootstrap.software.accepted.json` separately
binds the passed software report without relabelling the failed bootstrap.
The corrected capacity protocol requires bounded full zero writes, fsync and
complete readback if block accounting cannot demonstrate allocation; it records
the actual evidence method and keeps quota/future-capacity claims false.
No reinstall or wheel redownload was required.

4. Job **1064225**, `gefs-fixture-q-r01`, used two CPUs, 4 GiB and ten minutes
   and closed **COMPLETED, 0:0**. It first created the actual private production
   parent `/mnt/beegfs/home/jaguir26/gefs_dual_site_native_20261213_r02` and passed
   the corrected **32 MiB / 265-inode** protocol in 1.66 seconds. Exactly
   33,554,432 bytes were written, fsynced and read back; all 265 requested inodes
   were demonstrated and the exact owned scratch was removed. BeeGFS reported
   only 2,048 allocated bytes, so the receipt correctly uses
   `full_write_fsync_readback` and leaves administrative quota unverified.
   The unchanged original 32-field package then passed with workers 1 and 4.
   The returned closed inventory and every member hash were verified locally;
   both local independent decodes/replays passed all 32 fields. Both two-day
   daily outputs equal the original accepted reference exactly, with SHA-256
   `762d40acfae261b2114e645b8ed98ecbd82bcb8796b37ee71f2dc9dfbed877b2`.
   All actual weather HTTP counts remain zero.

The final accepted result is `fixture.final.json`, the real capacity receipt is
`fixture.capacity.returned.json`, and the prospective storage admission is
`qualified_storage.json`. The closed fixture return is
`/home/jaguir26/project1_ucsc_phd_gefs_hb_fixture_return_20261213_r01`, with its
sibling `.return.json` inventory. `PASS_BOUNDED_CAPACITY_PROTOCOL` means that a
32 MiB write/readback protocol passed and must be repeated for every future
batch's exact allocation; it does not imply a 4 GiB quota or reservation.
The 4 GiB and 30,000-inode values are finite campaign accounting caps.

Direct public-key authentication was subsequently repaired and independently
verified; all prior authorized keys were preserved. Its public receipt is
`public_key.authorization.json`. The original user-established multiplex master
remains untouched. A separate source-bound master was verified for the finite
successor campaign, with a 13-hour idle lifetime and private socket
`/home/jaguir26/.ssh/hb-codex-20261213-r02.sock`. Its binding is in
`remote.configuration.r02.json`, independently accepted against actual software,
fixture and storage evidence. The earlier unadopted configuration remains
preserved; its socket and the user's original master were not changed. No password or private-key bytes are copied.

## Compute and return controls

[`gefs_hummingbird.py`](../../scripts/gefs_hummingbird.py) freezes only explicit
public sources, declared native fixtures and an optional canonical batch. Every
member is length/SHA-bound; broad home copies, dependency discovery and secret
files are excluded. Slurm rendering requires actual account/partition and
literal physical paths, sets a working directory, disables requeue/mail, bounds
CPU/memory/wall/file sizes and keeps library threads at one. Execution requires
an unrequeued Slurm allocation. Scheduler operations are limited to the exact
recorded job; cancellation requires a fresh matching user/name/work-directory
observation.

The original 32 retained-field fixture package is immutable. It must run through
Slurm using the qualified interpreter, compare workers 1 and 4, return closed
outputs and a sibling inventory, and pass independent local replay and exact
daily-value comparison. This fixture performs zero weather HTTP requests.

Administrative quota is explicitly **unverified**. The prospective native route
instead performs a fresh, isolated offline allocation proof before each batch.
The proof requests the batch's exact allocated-byte cap and at least `2*n+9`
inodes, fsyncs and checks allocated blocks, and removes only its exact owned
scratch files. The parent wrapper requires the same source, batch SHA, job ID,
byte/inode scope, zero HTTP and successful scratch removal before starting the
HTTP-capable engine. Probe time debits the job's remaining wall allowance. This
shows bounded write capacity at that instant; it does not establish a quota or
reserve future campaign capacity. The whole-domain native retention and inode
reservation and the shared-filesystem floor remain separate from this batch
test; the reservation is not a measured administrative quota.

Native core outputs retain their exact `2*n+5` file inventory. The capacity
receipt is a separate sibling, `<remote_root>.storage.capacity.json`, returned
and independently checked before native bodies. A closed return is followed by
independent local decoding of every native message. It neither adopts a source
nor authorizes model fitting.

## Remaining admission gates

The offline software, write/readback protocol, direct transfer, Slurm execution
and original retained-data numerical qualification have passed. The initial
software HOLD and bootstrap HOLD remain preserved as spent observations.

1. Admit a new source-bound successor authority, preserving the local-only
   predecessor and proving its zero-issuance handoff. Bind the actual software,
   closed fixture, storage protocol and private transport identities. Retain
   finite remote/site/global worker, response, retention and filesystem floors.
2. Wait for accepted metadata closeout. Grant only provably unissued,
   metadata-qualified, disjoint fields. Each remote batch must repeat the exact
   allocation/write proof before any weather access.
3. Use the first native remote batch to establish compute-node archive access
   and measured end-to-end benefit, including queue, transfer and independent
   local decode. The offline fixture makes no outbound-archive throughput claim.
4. Continue the qualified local route if remote admission, transport or the
   measured benefit fails. Never duplicate an issued request or replace model
   fits/article results through this qualification.
