# Hummingbird access and bounded GEFS execution route

Date: December 12, 2026, America/Los_Angeles. This record belongs to the
[local/Hummingbird acceleration plan](gefs_local_hummingbird_acceleration_plan_20261212.md).

## Current observation

A single bounded, noninteractive capability probe used the existing known-host
trust configuration:

```sh
timeout 20 ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 jaguir26@hb.ucsc.edu 'hostname; command -v sbatch; command -v sinfo; command -v sacct; command -v scancel'
```

It returned exit **255**, `Permission denied
(publickey,gssapi-keyex,gssapi-with-mic,password)`. No remote command ran. This
does not establish whether the account itself is disabled, whether an allowed
key is missing, or whether an interactive authentication step is required.
No password, private key, Earthdata/GDEX token or home-directory contents were
copied. No NOAA request or Slurm job was made. SSH associated the already trusted
host with its address in the local known-hosts file; no unknown host key was
manually accepted.

The user subsequently demonstrated a successful **interactive password login**
as `jaguir26@hb.ucsc.edu`. This confirms account access, while leaving unattended
key authentication unqualified. The user was asked to authorize the existing
public key privately from `jerez`; no password is needed in the implementation.
The banner reports maintenance December 28–31, with draining beginning December
23 at 17:00 PST. Those dates do not conflict with this finite December 12–13
preparation, but later jobs must respect the announced shutdown.

Consequently the actual partition, account, queue, quota, compute-node software,
outbound network and `hbfeeder` transfer path remain **unqualified**. Local
eligible work need not wait for this route. Access must be configured through
the university's permitted method before another capability check; credentials
are entered privately, never in a repository, job argument or chat.

## Implemented route

[`gefs_hummingbird.py`](../../scripts/gefs_hummingbird.py) provides offline
helpers rather than a remote service or a login-node application executor:

- `prepare_remote_package`: copies only explicit source references, the fixed
  verification runner, an optional immutable batch and declared retained native
  fixtures. The portable manifest binds every member's length and SHA-256;
  private home files are never discovered. Admission is at most 128 members and
  64 MiB, with a 16 MiB individual-member cap.
- `render_sbatch`: requires actual account, partition, absolute interpreter and
  remote package paths. It bounds one job to 1–8 CPUs, 512–8192 MiB, 1 minute–4
  hours and 32 MiB per output file, disables requeue and mail, and sets numerical
  library threads to one. These are helper ceilings, not grants to use all of
  them. The coordinator's separate site grant controls HTTP workers.
- The packaged runner verifies the complete frozen package before application
  execution, refuses login execution without a Slurm allocation and refuses a
  requeued allocation. It uses a new output namespace, bounded child execution,
  process limits and no shell expansion of application arguments.
- Basic scheduler command vectors permit exact job queries and cancellation
  only after the recorded user, job ID, job name and working directory match a
  current observation. The helper itself sends no command.
- Transfer command generation uses the named `hbfeeder.ucsc.edu` route with
  strict noninteractive SSH, explicit package membership, checksums and safe
  paths. It has no deletion flag. This route is prepared, not access-qualified.
- Successful outputs receive an immutable **sibling** `<output>.return.json`
  inventory, leaving the core's exact output file set untouched. Incoming
  numerical files, batch identity, successful final receipt and every file hash
  must match. Fixture-only returns require `PASS_OFFLINE_FIXTURE` and exactly
  zero actual HTTP requests. Independent local native replay is still required;
  transfer acceptance does not adopt a source or authorize fitting.

The application source set is explicit: `gefs_parallel_native.py`,
`qualify_gefs_native_daily.py`, `gefs_mean_control_math.py` and
`run_gefs_native_packet.py`; fixture qualification additionally includes the
dedicated offline qualifier. No automatic dependency discovery or package
installation is performed on login. Application scripts execute through Slurm,
as required by the [UCSC execution guidance](https://hummingbird.ucsc.edu/getting-started/).

## Remaining qualification sequence

1. Establish permitted access. Discover bounded scheduler/account/storage
   capabilities using basic commands; verify the transfer endpoint separately.
2. Freeze and stage the explicit offline fixture package. Submit one finite
   Slurm qualification job only after the coordinator's package admission.
3. Return the closed fixture outputs and sidecar inventory. Verify SHA-256,
   software environment and independent numerical equivalence locally.
4. Admit disjoint, metadata-qualified NOAA pilot fields and a finite outbound
   allowance. Only that pilot establishes compute-node NOAA access and useful
   throughput, including queue, transfer and verification time.
5. Use remote production only if its measured completion benefit passes the
   common plan's criterion. Failure of this route must not duplicate issued
   NOAA tasks or stop an otherwise qualified local route.

## Supplementary post-login qualification

The user subsequently reported a successful interactive password login. This
does not establish unattended access from the project server. Authorization of
the existing public SSH key is pending; no further SSH probe has been made in
this supplementary preparation. Never put an account password into a command,
script, job log, package or chat. The following sequence waits for confirmation
that the private terminal setup completed.

1. Repeat the existing bounded capability command, then the same basic probe to
   `hbfeeder.ucsc.edu`. A `255` exit is an authentication/transport obstruction;
   a missing utility after successful hostname output is a different result.
   Do not install software or run Python on either login endpoint.
2. Run bounded basic discovery on `hb.ucsc.edu`: `hostname`, `id -un`, `pwd -P`,
   and `command -v` for `sbatch`, `sinfo`, `squeue`, `sacct`, `sacctmgr`, `quota`,
   `python3` and `module`. Read actual associations and visible partitions using
   `timeout 10 sinfo -h -o '%P|%a|%l|%D'` and `timeout 10 sacctmgr -nP show assoc
   where user=jaguir26 format=Cluster,Account,Partition,QOS,DefaultQOS`. Use an
   outer 45-second SSH timeout and retain bounded public output. Query only the
   user's existing jobs. Read `quota -s`, `df -Pk .` and `df -Pi .` at the actual
   home/storage location. Missing quota evidence stays missing; global free
   filesystem space is not a substitute for user quota. Inspect module names
   with site-provided discovery if no suitable interpreter path is apparent.
3. Create a new private remote qualification directory under a verified storage
   path. Stage only the supplementary
   [`probe_gefs_hummingbird_environment.py`](../../scripts/probe_gefs_hummingbird_environment.py)
   and one fixed, source-hashed Slurm script. This probe is separate from the
   existing campaign's frozen eight-source package and changes no authority.
   Use the discovered account/partition, one CPU, 2 GiB, five minutes, no requeue,
   no mail, an explicit working directory and one numerical-library thread.
   Verify the uploaded script/source with basic `sha256sum` before submission.
4. Execute the software probe **through Slurm** using an explicit interpreter
   path and a new report filename. It checks Python 3.9 or newer, `requests`,
   ecCodes Python/native API and SSL, binds interpreter/source identities, and
   reports filesystem bytes/inodes while explicitly leaving quota unqualified.
   It forbids network, DNS and subprocess use, installs nothing, and reports
   dependency failures by exception category without copying configuration
   text. The frozen fixture by itself does not exercise `requests`, because
   its transport uses retained bytes. This supplementary check closes that gap.
5. If software and storage pass, stage the already prepared immutable fixture
   package: five numerical sources, the controller support sources, the fixed
   runner, 32 retained native messages and `fixture.json`. The fixed invocation
   is `--fixture {PACKAGE_ROOT}/fixtures/fixture.json --output {OUTPUT_ROOT}`.
   Use the same interpreter/environment intended for acquisition, at least
   2 GiB and a wall allowance above the qualifier's 330-second CPU hard limit;
   a 4 GiB, ten-minute job provides bounded headroom. No weather request occurs.
6. Record the exact job ID/user/name/working directory and source hashes, use
   `squeue` no more than once per minute, and use `sacct` for terminal closure.
   Return only closed outputs and their sibling inventory. Verify the inventory,
   all native hashes, both local independent replays, original daily values and
   installed software evidence before constructing a source-bound remote
   qualification record. A manually supplied PASS label is insufficient.
7. Before granting actual GEFS pilot work, admit remote byte/inode quota and
   local return peaks, then identify a **provably unissued** disjoint task set.
   A local-only authority is immutable. Do not enable remote workers by editing
   its configuration while it is running. A later handoff must close/reconcile
   the old grant and prove the exact unspent complement, or leave the current
   campaign local and retain the qualified Hummingbird route for later work.

Unresolved until these observations are obtained: unattended login/transfer,
actual Slurm account and partition, usable Python/ecCodes/requests environment,
user storage quota, return route, compute-node NOAA access and end-to-end
benefit. No new external-data request is part of the software or native-fixture
qualification jobs.

## Actual post-authorization observations, 23:27–23:29 PST

After the user confirmed the public-key setup, two new bounded capability
probes still failed. Their causes differ:

- `hb.ucsc.edu`: authentication denied. A single explicit Ed25519 diagnostic
  confirmed the client is `jerez.be.ucsc.edu` and offered public fingerprint
  `SHA256:XwHW2ZVtrNFT8SMC/meNHun8Y6DG4vjwt5ij4xbo3Ho`. The server advertises
  Ed25519 but did not accept this key. Signing was never reached. Thus default
  identity ordering and a private-key passphrase prompt do not explain this
  particular refusal. Server-side authorization or permission/policy remains
  unresolved; no remote account files were inspected.
- `hbfeeder.ucsc.edu`: DNS resolution failed. This is not an authentication
  result and does not establish a problem with the user's account.

Public sanitized receipts are retained under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_hummingbird_qualification_20261212_r01`.
The newly generated verbose diagnostic was reduced to public authentication
decisions/fingerprint and its byte count/hash, then that temporary raw file was
removed. No Slurm job, weather-archive request, installation or model fitting
occurred.

A fresh bounded retrieval of the current
[UCSC getting-started guidance](https://hummingbird.ucsc.edu/getting-started/)
supports SFTP directly to `hb.ucsc.edu` and confirms that Python/application
execution belongs in Slurm. Its 90,865-byte HTML identity and retrieval time are
in `current.ucsc.execution.transfer.policy.json`. The 2021 transfer-host guidance
used by the initial plan is therefore superseded for this preparation. A future
remote adapter should use the currently supported, verified transfer endpoint;
the existing frozen local-only campaign is unchanged. Actual storage paths and
scheduler/software availability still require successful access and observation.
