# GEFS acceleration with local parallel downloads and Hummingbird

Date: December 12, 2026, America/Los_Angeles. Repository baseline:
`a296ee89a7bb2d4f140dc2aa75df014fcec4af6d`.

**Status: implemented; actual acquisition and acceptance are separate gates.**
The original proposal below is retained with its dated evidence. The execution
amendment at the end specifies the reviewed implementation choices; the
[execution record](gefs_dual_site_execution_20261212.md) distinguishes software
tests, actual retained-data qualification, supervised launch and final acceptance.

## Objective and current evidence

Reduce the time to acquire, return and independently verify the remaining GEFS
weather fields. Qualify both sites, give them disjoint work, and measure whether
their combined use reduces the actual completion time. Additional CPUs or an
advertised network speed alone do not establish a benefit.

The [expanded preparation](gefs_expanded_preparation_plan_20261212.md) already
qualifies reuse of **24,768 native fields**. The residual historical domain is
**5,208 parents / 10,416 fields / 651 daily source definitions**. The complete
required union is **35,184 fields / 2,199 daily source definitions**. Reuse these
identities; do not repeat successful downloads to create matching layouts.

At **22:31 PST on December 12**, a read-only observation found **2,427/4,689
recovery queries settled**, 2,262 remaining and five accepted recovery groups.
Final recovery acceptance and the complete native-byte quote did not yet exist.
This is a dated observation, not an instruction to restart or a completion
claim. The [recovery execution](gefs_expanded_recovery_execution_20261212.md)
and its runtime receipts govern the active job.

The read-only timing investigation examined 150 completed July metadata queries:

| Interval | Median, seconds | Mean, seconds |
|---|---:|---:|
| Request record to first header-charge record | 0.3952 | 0.5703 |
| First to last header-charge record | 2.7249 | 3.0559 |
| Last header-charge record to settlement | 0.2656 | 0.6792 |

These are timestamp differences in the retained ledger, not an instrumented
separation of network, filesystem and CPU costs. The implementation creates a
new HTTPS connection for each metadata query and synchronizes the ledger for
every header line. Its resource checks repeatedly inventory growing outputs.
The numerical downloader already reuses an HTTPS session, but runs serially.
These are concrete optimization targets, not measured speedup claims.

Retain the earlier [inventory benchmark](gefs_closed_inventory_benchmark_20261211.md)
decision: its 0.410-second median saving did not pass its advancement criterion.
Do not deploy that rejected candidate or repeat the unchanged experiment merely
because a new acceleration plan exists.

## Sequence and completion criteria

| Stage | Work | Required result |
|---|---|---|
| A | Preserve active work; prepare software and remote capability checks | Separate candidate sources; no competing archive requests |
| B | Close metadata and derive the exact numerical task list | Accepted metadata, exact ranges/bytes, complete prior-attempt accounting |
| C | Implement and qualify the common parallel downloader offline | Transport, accounting, failure recovery and numerical checks pass |
| D | Run bounded local and Hummingbird pilots | Both routes demonstrated; measured acquisition and return costs |
| E | Assign and execute disjoint production portions | One finite combined budget; no duplicate task ownership |
| F | Transfer, independently verify and assemble the weather union | Exact field coverage and reproducible physical/log-scale daily values |

Stages A and offline C can proceed while metadata runs. Remote account,
scheduler, software and storage discovery can also proceed without NOAA data
requests, subject to the site's execution rules. Stage D numerical requests
wait for B, source-bound finite budgets and fresh storage admission. Local
production need not wait indefinitely for remote access or a queue slot.

## A. Preserve the running collection and qualify Hummingbird access

Leave the active controller, frozen sources, request order, ledgers, locks,
budgets and watcher unchanged. Default to its existing completion and closeout.
A replacement for unfinished metadata is optional only if its measured saving
exceeds preparation/handoff time. Such a replacement requires physical closure,
independent settlement and an exact unspent complement; never attach new
workers to the current single-pending-request budget.

Current local evidence shows a previous `hb.ucsc.edu` host-key entry, but no
verified current login, allocation, queue availability or outbound NOAA access.
These remain implementation prerequisites, not assumed capabilities. Check:

1. Current account access and permitted authentication, without copying secrets
   into Git, job arguments or logs. No new host key is accepted blindly.
2. Permitted account/partition/QoS, job and array limits, queue wait and current
   service status. Select actual available settings rather than copying an old
   partition name from a tutorial.
3. The approved location for internet acquisition, compute-node DNS/TLS and
   NOAA HTTPS range access. An active data request belongs to the later pilot;
   any earlier connectivity probe needs an explicitly counted finite request.
4. Real scratch, durable storage, byte/inode quotas, free space and retention
   rules. Do not assume `$TMPDIR` is node-local or survives a job ending.
5. Python, HTTPS libraries, ecCodes bindings/API and the existing decoder's
   dependencies. Pin and record versions; use existing retained fixtures to
   establish compatible results before retrieving new fields.
6. The supported return route, including `hbfeeder.ucsc.edu`, SSH/rsync or
   Globus as available. Measure the actual route; local `rsync` availability
   does not establish remote access or installed support.

UCSC requires application scripts, including Python, to execute through
[Slurm jobs](https://hummingbird.ucsc.edu/getting-started/). Its
[transfer guidance](https://bpb-us-e1.wpmucdn.com/sites.ucsc.edu/dist/2/1143/files/2021/10/HB-Data-Transfer-with-Globus.pdf)
identifies `hbfeeder` for data movement. Do not execute the collector on a login
node. Confirm current site instructions before submission. GEFS is public;
Earthdata/GDEX credentials and unrelated home-directory files have no role in
the staged package. Do not enable job email notifications.

## B. Derive one exact manifest and joint resource allowance

Consume the recovery's accepted metadata and `native.quote.json` after its
worker and watcher physically close. Independently reconstruct all 5,208 parent
generations and 10,416 selected ranges. Partition exact reuse, unspent missing
requests, changed generations and unresolved prior attempts. An unresolved
record cannot become a new first-attempt request by changing machine or folder.

Each field retains its stable request ID, literal URL, method, inclusive byte
range, parent size/ETag/Last-Modified, issue/cycle, ensemble role, variable,
layer, grid and consumers. Changing a generation does not reset request
ancestry. Derive exact selected-byte totals from the indexes; this document
does not substitute an estimated GB figure for the pending quote.

Prepare a new runtime sibling, outside the existing metadata/native namespaces,
with a launch-date/run identifier. Retain source/configuration/interpreter
identities and an explicit manifest schema. The finite launch package must
state exact attempts, body/header exposure, in-flight requests, payload and
derived retention, control/ledger limits, scratch, allocated-block padding,
memory, file/descriptors, worker counts, wall time and reserved closeout.
Unknown values remain unknown until priced and checked, never zero.

Preserve all still-binding old caps and the **30 GiB free floor, uncredited
40 GiB campaign obligation and 320 MiB scratch reservation**. Admit additional
parallel scratch and growth explicitly. Retain the aggregate 4 GiB candidate
logical ceiling unless a prospective documented policy change establishes a
different scope; do not silently increase it or write new data into an expired
192 MiB metadata allowance. Existing physical bytes remain counted.

Price both sites independently and the local return peak jointly: Hummingbird
native files, packaged transfer files if any, local incoming files and accepted
local copies may coexist. A transfer does not consume another NOAA acquisition
allowance, but its attempts/bytes and storage have their own finite accounting.
No local file deletion, old-fit removal or assumed compression credit is used
to make the package fit.

## C. One implementation, two sites, bounded parallelism

Implement a narrow successor to the existing numerical downloader, rather than
two different scientific extraction programs or a general distributed system.
Reuse the strict native HTTP checks, decoder, daily arithmetic and independent
replay. Supply an explicit expanded-domain adapter: the first-packet manifest
and monitor contain fixed 120-day/1,920-field assumptions and must not be
relabelled as accepting the expanded domain.

One local coordinator owns task allocation, combined limits and final
publication. Give each site immutable, disjoint complete-day batches; each
parent and its two fields belong to one site. Static batch allowances make
global bounds enforceable without a shared SQLite file over SSH/NFS. Each site
can consume only its assigned requests, bytes, workers and expiry. Pilot work
is part of the same remaining domain and receives reuse credit after acceptance.

Start with a **combined ceiling of eight simultaneous NOAA requests**, including
both hosts and all their processes. Individual trials may use one site at eight
or both at four each. CPU allocations, download threads and decoder processes
are separate controls. Use one persistent HTTPS session per download worker;
do not share the old mutable request ID or pending state across threads.
Disable implicit retries, redirects, scheduler requeue and application restarts.
Begin with one decoder process per site and one numerical-library thread per
process; add decoding concurrency only if measurement identifies that bottleneck.

A provisional Hummingbird pilot request is one modest Slurm allocation,
approximately two CPUs, 4 GiB memory and one hour. Confirm actual software
memory, scheduler options and queue cost before selecting it. This is a planning
target, not an allocation or permission to bypass existing process limits.
Workers, outstanding payloads and storage are bounded even when the network is
fast. Requests beyond eight require a separate, measured finite amendment;
there is no unbounded use of every visible core.

### Durable accounting with less repeated I/O

Persist an assigned request and its complete body/header reservation before
network access. Parse headers and bodies under the same strict bounds in memory;
write a compact per-request outcome instead of synchronizing once per header
line. Keep a durable record of unfinished exposure until completion is durable.
An interrupted or missing outcome retains the full unconfirmed reservation;
observed partial charges must not be added to that reservation a second time.

Use exclusive ownership and coordinator-controlled incremental storage counters
within a batch, with freshly observed free space and bounded incoming writes.
Verify immutable sources at admission, keep their owned copy protected during
execution, and rehash them at closure. Reconcile all files, hashes and resource
totals at batch boundaries and independent final acceptance. Any gap between
checks remains covered by finite reservations. Do not remove checks without an
equivalent invariant, or re-inventory every closed batch for each header.

Persist intent/accounting on storage that satisfies the site's durability
contract. Node-local scratch is useful for temporary payload/decoding work but
does not by itself preserve a completed batch after node loss. Mark a task
accepted only when native bytes, hash, response evidence and receipt are all
durable. Distinguish response received, field decoded, remote batch closed,
transferred and locally accepted.

Use the existing single-range request convention for the first release. Range
coalescing, multi-range MIME responses or whole global-file downloads add
different parsers, bytes and failure behavior; they are not required for this
acceleration.

### Offline checks before either pilot

| Area | Required cases |
|---|---|
| Assignment and limits | No cross-site overlap; duplicate task refusal; exact combined worker cap; all in-flight byte/storage reservations counted |
| Transport | HTTP 206; exact range, length and generation; bounded/duplicate headers; redirects, 200/412/416/429/503, timeout, truncation and oversized responses |
| Crash accounting | Failure before intent, after intent/before HTTP, during headers/body, after payload write/before receipt, torn completion, coordinator loss and lost remote scratch |
| Concurrency | Out-of-order completion, simultaneous errors, slow/hung worker, worker/thread shutdown and bounded completion queue |
| Custody and transfer | Missing/changed file, partial archive, path traversal or unsafe links, duplicate import, destination-full failure and interrupted return transfer |
| Numerical equivalence | Same retained fixture bytes through both environments; native selectors and daily results agree with existing independent references |

These tests should target the changed transport/accounting/dispatch code. Reuse
existing unchanged decoder and theory evidence; do not repeat broad model suites.
The already qualified decoder remains the reference. Native SHA-256 must match
exactly across copies; any cross-environment numerical tolerance is declared
before trials using existing precision/encoding rules, not loosened afterward.

## D. Finite pilots on both sites

Predeclare ten value-independent task packets, each containing **four complete
daily definitions / 32 parents / 64 fields**. The maximum is **640 fields / 40
days**, all selected from previously unspent required work. Balance packets by
season/date, mean/control role, the four endpoints and metadata-quoted field
sizes. Assign their order and field IDs before inspecting the resulting weather
values or throughput. No new NOAA request repeats an identical field solely
for benchmarking; exact same-input correctness comparisons use retained fixtures.

| Trial | Local HTTP workers | Hummingbird HTTP workers |
|---|---:|---:|
| L1 / H1 | 1 / 0 | 0 / 1 |
| L2 / H2 | 2 / 0 | 0 / 2 |
| L4 / H4 | 4 / 0 | 0 / 4 |
| L8 / H8 | 8 / 0 | 0 / 8 |
| Mixed 4 | 2 | 2 |
| Mixed 8 | 4 | 4 |

Each slash-labelled row denotes two separate trials. The mixed packets split
whole days between sites. Sequential one-site trials do not accidentally sum
their worker counts. Higher levels run only after the lower-level technical
checks pass; unused pilot tasks return to the unspent production pool only with
proof they were never issued.

Qualify the scheduler/environment using retained fixtures before reserving pilot
tasks. The Hummingbird trials may share one finite allocation if permitted;
report the actual queue/setup cost once and do not pretend each trial paid or
avoided another queue. Run the frozen order, record environmental changes and
avoid selecting a winner from unmatched size/time windows alone. Short packets
provide operational guidance, not a precise general throughput estimate.

Measure accepted fields and complete days per second, selected bytes per second,
request/header/body timing, durable-write/checking time, CPU, peak memory,
allocated bytes/inodes, queue/setup, packaging, return transfer and independent
local verification. Report both steady-state acquisition and end-to-end time.
Early serial timings are context, not an identical-workload benchmark denominator.

Every pilot requires exact task/generation coverage, zero integrity failures,
complete accounting and independent local numerical acceptance. A 429/503 or
Retry-After stops new admissions; settle bounded in-flight work and review the
cause. Do not automatically retry failed tasks or escalate through throttling.

Prefer the smallest concurrency within **10% of the best clean measured useful
throughput**. Treat that as a prospective operating rule, not statistical
significance. Use both sites for production when the combined predicted finish,
including return and verification, improves on the faster one-site option by
at least **15 minutes or 10%, whichever is larger**. If uncertainty spans that
margin, use the simpler currently available path and document the remote pilot;
do not spend the remaining campaign merely searching for a larger speed claim.

Both routes must be attempted for qualification. If Hummingbird access is
unavailable, its queue is excessive or its route fails, record that result and
continue eligible local work. The user's request to investigate both does not
require wasting time or repeating requests to force a simultaneous launch.

## E. Disjoint production, monitoring and failure recovery

Allocate complete-day batches in proportion to measured useful throughput,
initially about equal predicted finishing times rather than equal field counts.
Use queued, unissued batches for later load balancing. Never move a live batch
because the other site becomes idle. The coordinator holds the existing local
weather ownership locks after the current owners close; remote workers receive
only their own source-bound batches and cannot publish the local release.
Before reclaiming any site's assigned worker, request, byte or storage allowance,
close or revoke its old grant, prevent further issuance under it, and reconcile
its actual workers, requests and retained outputs. An unissued task cannot be
reassigned while the old site still has permission and capacity to issue it.

Each job records exact host/job ID, attempt, source/environment identity,
manifest hash, worker bounds, start/deadline and allowed output root. The local
supervisor and finite remote scheduler/job limits provide independent closure.
Cancellation addresses only the owned job/process identity. Queue wait and
transfer time count in the overall clock; they cannot renew an expired grant.

Monitor at bounded intervals, such as 60 seconds, with compact summaries:
assigned/unstarted, in-flight, response complete, decoded, remote closed,
returned, locally accepted, failed/uncertain; observed HTTP body bytes, charged
header bytes, uncertain reservations and retained bytes; CPU/RAM; free-space/
quota headroom; throughput and Pacific-time ETA by site and combined. Do not
label HTTP accounting as a measurement of TLS/TCP network traffic.
Update progress on each durable batch, not by copying live remote ledgers.

On service errors, lost supervision, quota pressure, generation mismatch or
deadline, stop assigning new work and close the owned in-flight operations.
Retain all charges and partial evidence. A lease expiring or a missing heartbeat
does not prove the old worker stopped. Reassignment requires verified process/
scheduler closure, ledger reconciliation and proof the specific request was not
issued. An ambiguous issued request remains held for explicit recovery review.
An already obtained payload is verified locally rather than fetched again.

## F. Return and independent acceptance

Close immutable batches on Hummingbird and return only their new native
messages, compact decoded records, public HTTP evidence, source/environment
identities and hash inventory. A bounded archive may reduce small-file transfer
overhead, but count its coexistence with individual files; alternatively use
verified rsync if packaging loses time. Do not copy whole home directories or
global GRIB parents. Preserve raw messages losslessly.

Receive into a new local incoming directory. Verify manifest membership, safe
paths, exact bytes/hashes, generation/range evidence and budget reconciliation
before importing. Transfer resumptions act on the same immutable batch and do
not issue another NOAA request. Retain the remote batch until local acceptance;
retire only explicitly listed new scratch/transfer copies after acceptance and
within their declared retention policy. Never use broad deletion flags.

Independently decode every new native message here. Require the same fixed
37 N, 122 W cell, soil layer, units, issue/cycle, ensemble roles, endpoints and
native missing-value behavior. Reproduce complete daily values using the
existing independent arithmetic:

- precipitation: sum four disjoint six-hour accumulations;
- soil: mean the four declared instantaneous right endpoints;
- physical mean path: `(30 * perturbed_mean + control) / 31`;
- aggregate in physical units, then compute `log(1+x)`.

Reject incomplete days and duplicate fields; never fill an absent endpoint or
change the spatial rule to achieve completeness. Reconcile the new **10,416**
field domain with the **24,768** retained fields, proving the exact **35,184**
field union and its **2,199** daily source definitions, with shared consumers
referencing the same native objects. Data movement changes locations, not
scientific identities or historical availability claims.

## Deliverables, decision and subsequent scope

Keep new raw data and runtime logs outside Git. Add a concise implementation/
execution report, configuration and source identities, pilot timings, exact
budgets, local/remote task partition, all attempted outcomes and final independent
acceptance references to the existing audit documentation. Update the README
with the current record. Commit only reviewed code, meaningful focused tests,
small configuration and sanitized documentation when implementation is complete.

The first implementation decision should be whether the faster numerical route
is ready before metadata closes. If yes, proceed after accepted metadata and
fresh admission; if not, keep the existing collection safe while finishing
qualification. Do not delay eligible local downloads solely to wait for remote
queueing. Report an ETA only after actual pilot and return-throughput measurements;
the metadata ETA is not a whole-GEFS completion prediction.

Completion of this plan means both execution routes are qualified or their
specific obstruction is documented, the measured allocation decision is recorded,
and the GEFS numerical union passes independent acceptance. It does not complete
NLDAS/gauge histories, hydrological correspondence, scientific source adoption,
common-bundle release, model calibration or replacement fitting. Those retain
the [common-input sequence](qualified_input_release_forward_plan_20261210.md)
and [calibration protocol](calibration_validation_plan.md).

## Reviewed execution amendment

The user subsequently authorized implementation. The following choices supersede
the corresponding prospective alternatives above; they do not alter an old
authority, an old HOLD or any spent allowance.

1. **Common numerical engine.** `gefs_parallel_native.py` uses one persistent,
   retry-free HTTPS session per fetch thread and serial coordinator decoding.
   A request's exact body and full 266,240-byte header allowance are durably
   charged before issuance. Parsed header size is a diagnostic, not a smaller
   accounting charge. Batches retain the original range and generation checks,
   native bytes, independently replayable scalar records and daily arithmetic.
2. **Exact expanded adapter.** `prepare_gefs_dual_site.py` requires accepted
   recovery, independent watcher acceptance and physical closure of both
   metadata processes. It replays lifetime ancestry and reconstructs all 10,416
   fields. The coordinator rejects an oversized byte quote before any native
   request. Existing 120-day acceptance is never relabelled as expanded acceptance.
3. **Measured worker choice.** Disjoint four-day trials use local workers
   1, 2, 4 and 8. If remote qualification succeeds, four corresponding remote
   trials and actual simultaneous 2+2 and 4+4 trials use different four-day
   portions of the same residual domain. All ten trials together consume at
   most 640 fields, each requested once. The smallest worker count within 10%
   of the best clean throughput is preferred. Production uses eight-day batches.
   Mixed production uses alternating complete days, matching the measured
   symmetric mixed trials; unequal throughput-based splits would introduce an
   allocation that these trials did not test. Mixed use must still save at least
   15 minutes or 10% over the best single-site estimate, whichever is larger.
4. **Access-dependent remote route.** The one noninteractive Hummingbird probe
   failed authentication. No remote NOAA request or scheduler submission occurred.
   Local-only preparation therefore has no remote grant. All 384 fields belonging
   to disabled remote/mixed trials receive an explicit zero-issuance receipt
   before becoming local work. Enabling a later remote campaign requires actual
   access, scheduler/software/quota checks and a source-bound, returned Slurm
   fixture qualification. A caller-supplied PASS label alone is insufficient.
5. **Two persistent filesystems.** Fresh measurements identified `/home` as a
   separate ext4 filesystem with sufficient room for the new numerical packet.
   Store new native data there and frozen sources/control records under the
   `/data` runtime. Bind both device identities. Preserve the full 30 GiB floor,
   uncredited 40 GiB campaign obligation and 320 MiB scratch reserve on `/data`;
   `/home` independently preserves a 30 GiB floor plus 320 MiB scratch and all
   remaining new physical growth. No fit, old evidence or user file is deleted.
6. **Explicit prospective cap.** A new **5 GiB joint logical ceiling** applies
   to the closed candidate plus this finite numerical continuation. The prior
   4 GiB closed-candidate check is still required and every old cap remains
   unchanged. This amendment prices the added native/derived records, rather
   than assuming that an unpriced numerical packet fits the old metadata
   allowance. New control allocation is capped at 128 MiB; remaining growth
   includes a separate 128 MiB conservative control/miscellaneous reservation,
   plus 512 MiB incoming reserve only when remote execution is enabled. Fresh
   measured free space and the final exact quote must pass admission.
7. **Finite supervision.** The authority expires 12 hours after preparation,
   reserving five minutes before expiry for worker closeout. Local children
   have Linux parent-death protection and exact PID/start-time/argument witnesses.
   An independent monitor closes only owned processes and reconciles outputs.
   Command receipts use owner-PID namespaces with a finite 4,096-record bound.
   Remote jobs disable requeue and email; queue checks use `squeue` at most once
   per minute, with terminal `sacct` reconciliation and ownership checks before
   cancellation. An uncertain issued request stops the campaign for explicit
   recovery; it never becomes an automatic retry on another machine.
8. **Completion evidence.** Accept a batch only after closure and independent
   native replay. Accept the residual union only after exact field/request/body/
   header reconciliation and replay of all 651 daily records. Preserve physical
   values and compute `log1p` only after physical aggregation. This technical
   packet does not promote the 51 common-input bundles, adopt a scientific
   source, change the article or authorize any model fit.

Do not infer live download acceleration from the retained-data fixture timing.
Only the new disjoint live pilots can establish acquisition throughput and ETA.
The official [Slurm accounting guidance](https://slurm.schedmd.com/sacct.html)
also supports avoiding repeated high-frequency accounting queries.
