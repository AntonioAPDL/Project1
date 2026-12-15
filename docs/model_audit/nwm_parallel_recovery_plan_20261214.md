# Complete NWM recovery using local and Hummingbird resources

December 14, 2026, America/Los_Angeles. Planning baseline: main
`31329a6d1c2a99d472c754284d16ff449316cda0`, PR #92.

Prepare a complete, separately identifiable NWM candidate at **17682474** for
all 51 study cutoffs and the historical forecast fills they consume. Use both
servers where measured throughput supports it. Keep the current article,
17684066 archives, reference fits and earlier source records preserved.
This is a **launch plan**: this document does not start a collector or authorize
replacement fitting. The user's instruction supports local/remote data
preparation; full-data replacement fits still require the separately requested
approval. No new scientific-policy choice is needed merely to distribute an
already specified extraction across servers.

## Current evidence and resources

The [selected-reach execution](nwm_gauge_candidate_execution_20261214.md) has
18 passing tests and independent inventory/native readback. It establishes
preparation and three sampled native decodes, not complete matrices.

| Item | Verified current state |
|---|---|
| Forecast support | 51 origins, eight UTC days, seven members: 2,856 member-days |
| Forecast native objects | 63,168 |
| Historical forecast-fill support | 1,455 days; 141,976 objects |
| Forecast/history overlap | 7,728 identical native keys |
| Full unique recovery domain | **197,416 objects**, before subtracting the three retained native controls |
| Complete new forecast matrices | **0/51** |
| Local machine | jerez: 64 logical CPUs; 64 available in process affinity |
| Local load | Approximately 10 at inspection; unrelated work is active and remains untouched |
| Local memory | Approximately 374.5 GiB available at inspection |
| Local data filesystem free | Approximately **64.4 GiB** |
| Local home free | Approximately **32.5 GiB** |
| Hummingbird authentication | Fresh noninteractive public-key SSH succeeded; no password or new socket setup needed |
| Hummingbird association | `hummingbird / 128x24 / normal` |
| Hummingbird partition | UP; 18 nodes, 432 total CPUs; snapshot: 15 idle, three mixed |
| This account's remote queue | Empty at inspection; recheck before dispatch |
| Remote filesystem | Large shared BeeGFS space; **individual quota not established** |

Resource observations are snapshots, not reservations. The current partition
has preemption by cancellation. Use checkpointed jobs even when ordinary
production work is expected to run to completion. Earlier GEFS qualification
proved direct transfer and Slurm operation, but it does not certify h5py/NWM
software or establish a NWM speed benefit on Hummingbird.

UCSC requires applications and installations to run on compute nodes through
[Slurm](https://hummingbird.ucsc.edu/getting-started/draft-ucsc-shared-hpc-policies-and-guidelines/).
The cluster's [published guidance](https://hummingbird.ucsc.edu/) describes an
open-access limit of 72 cores per user. Recheck current account/QoS limits and
all user jobs before launch; idle nodes alone do not grant ownership of them.
Use the lower of measured useful concurrency, account limits and resource caps.

## 1. Freeze one recovery domain and source contract

Reuse the hash-bound compressed task inventories and owner decision from
[`config/nwm_gauge_candidate_handoff_20261214.json`](../../config/nwm_gauge_candidate_handoff_20261214.json).
Do not regenerate the 1.83-million-pair scalar archive selection: the six
mixed-cycle days are already resolved and the four approved earlier-issue
exceptions remain fixed. Record actual model versions separately from older
registration labels. In particular, v2.2 begins June 28, 2022 in the provider's
public chronology, even where a historical recipe label still says v2.1.

Create one deduplicated task table keyed by canonical object key and selected
reach. Preserve all consuming forecast/history roles and the earliest consuming
information cutoff. Attach generation/ETag and length when established. Count
only three native controls as already recoverable point records after validating
their retained identities; a referenced key or inventory entry is not completion.
Do not assume two objects with different native keys are interchangeable.

The common operators remain: actual 12 UTC study forecasts; eight complete UTC
sample days; three-hourly v2.0 forecast support and hourly later support; historical
fills use their recorded issue/cycle/member/hour selections. First calculate
physical discharge means and then apply log(1+x). No transformed daily averaging,
new interpolation, positivity repair, cycle substitution or reach relabelling.

**Exit:** one source-bound domain, exact required support, preserved lineage and
no duplicated grants. The all-origin inventory is input to recovery, not a new
accepted source view.

## 2. Qualify the fastest extraction route before bulk transfer

Investigate two routes in parallel at small scale:

| Route | Qualification and decision |
|---|---|
| Reach/time subset from public Parquet or an existing service | Establish actual 2019–2022 coverage, schema, all study members, issue/valid times, units, native version attribution and packing. Reproduce the three retained native controls and one complete member-day before use. |
| Direct generation-pinned native ranges | Reuse the tested transport and actual ID-at-index check. Qualify v1.2 historical files as well as v2.0/v2.1/v2.2; v1.2 layouts must not be assumed to match the later HDF5 files. Test missing/invalid/changed objects and per-object read limits. |

[Markert et al. (2024)](https://doi.org/10.1016/j.envsoft.2024.106123) documents
reach/issue/member access, public Parquet and BigQuery representations. Its
[software repository](https://github.com/BYU-Hydroinformatics/api-nwm-gcp)
documents API-key access. These are candidates: our required historical coverage
and exact equivalence have not been established. Do not create cloud
infrastructure or launch billable BigQuery jobs as an assumed free shortcut.
Anonymous metadata/public access is preferred; credentials, if needed, remain
outside Git and are never transmitted in a job package or command line.

Initially allow at most 256 metadata attempts, 16 MiB metadata-body exposure,
128 native parent objects, 512 MiB native-body exposure and a 90-minute
qualification window. Bind separate per-request/header/storage limits and
durable attempts before execution. These are proposed finite limits, not spent
allowances or permission to repeat the same failed request indefinitely.
One actual complete member-day and representative early/late lead, member,
version and compression cases are required. Choose controls without forecast
scores or observed river performance.

Use the subset route only in its verified cohort. A hybrid is acceptable:
qualified subset access where supported, direct native ranges for the remaining
years. Exact point-data equivalence and native attribution are required; an
unexplained tolerance increase cannot manufacture a pass.

**Exit:** a route decision and measured transfer, decode and retention costs for
each cohort, including v1.2. If a subset service is unavailable, continue the
qualified native route; provider replies need not delay numerical collection.

## 3. Prepare workers, checkpointing and compact storage

Implement one extraction worker with the same numerical interpretation at both
sites, plus an independent readback. Freeze source, interpreter and dependency
identities. Hummingbird first runs a small Slurm software/retained-fixture job:
Python, NumPy, h5py/HDF5, transport, TLS and UTC behavior must match the qualified
contract. Reuse compatible installed dependencies; if missing, stage exact
official hash-verified wheels and install only within the new environment on a
compute node. No automatic package upgrades during the campaign.

Store compact, compressed point shards rather than one directory or national
array per timestamp. Each record retains native key/generation/ETag, actual
version, issue/valid time, member, feature ID/index, packed scalar, scale/offset,
physical value, validity outcome and linked request/decoder evidence. Keep
native coordinates/metadata witnesses and a representative full retained-block
control set for every version, layout and all study origins. Every newly read
parent is checked while its original bytes are available; independently validate
the selected scalar and identity before temporary bytes become eligible for
cleanup. Document which checks can later replay entirely offline and which need
the immutable upstream generation. Hashes alone do not reproduce discarded data.

Prefer retaining an exact compressed source chunk once if affordable on
Hummingbird. If transient national chunks must be discarded, retain the validated
point products and sufficient decoding evidence first, and state that reduced
retention honestly. Do not claim universal native offline re-decoding after
discarding the required compressed bytes. Preserve all old evidence and fits;
cleanup is restricted to newly generated, campaign-owned temporary files.

Initial storage targets, repriced after qualification:

| Location | Proposed campaign cap | Required reserve/control |
|---|---:|---|
| Local home | 2 GiB | Preserve at least 20 GiB free; code, small controls and journals |
| Local data volume | 12 GiB retained plus 8 GiB temporary/return overlap | Preserve at least 20 GiB free, accounting for other work's growth |
| Hummingbird | 16 GiB initial campaign allocation; raise only after measured capacity and retention review | Demonstrate each batch's bounded write/fsync/readback capacity; shared `df` is not a user quota |
| Point products/receipts | Planning target below 2 GiB | Measure actual bytes per record/shard and projected total; this is not yet a guarantee |

Transfer counters and retained disk use are separate: the earlier one-parent
extrapolation of roughly 181 GiB is **network/native-block exposure**, not a
requirement to retain 181 GiB locally. Debit failed and uncertain responses.
Freeze a full-campaign transfer ceiling from observed cohort costs plus explicit
retry allowance before issuing production grants. If that ceiling proves
insufficient, close a partial report and reprice the remainder; do not silently
reset spent usage or increase storage because the user asked for speed.

**Exit:** deterministic fixtures, actual retained-control equivalence, bounded
memory/storage tests and a verified compact roundtrip on both sites.

## 4. Benchmark and allocate useful concurrency

Begin with **four local and four Hummingbird workers**. Compare effective
parents/second, bytes/parent, CPU/RSS, errors and complete validated records,
including remote queue time and return/readback. Use representative disjoint
batches at each site; a few explicit shared controls may compare environments,
but do not duplicate the full campaign to benchmark it.

Increase active workers through **8, 16 and 32 per site** where useful. An initial
global ceiling is **64 simultaneous HTTP requests**, including metadata and
retries; a worker may have only one active request. Higher core allocations
without measured throughput improvement do not accelerate recovery. Keep BLAS
and OpenMP at one thread per process. A 32-worker Hummingbird allocation can use
two 16-CPU Slurm jobs or one 32-CPU job, selected by actual queue wait and node
limits; multiple nodes are unnecessary if one allocation is faster to obtain.

Use at least three closed, comparable batches at a level before increasing.
Retain a higher level only when validated aggregate throughput improves by
roughly 15% or more without increased failure pressure or resource contention.
Back off immediately on 429/503, provider `Retry-After`, rising timeout rate,
storage pressure or interference with other user work. All user jobs count
toward the account limit. GPUs are not useful for these HTTP/HDF5 point reads.

The local controller assigns **disjoint leased shards** to each site, weighted
by measured completion rates. Do not assume a 50/50 division. Slower or unavailable
remote service shifts only provably unstarted work locally. A lost lease does
not establish that requests stopped: reconcile the exact Slurm job/process,
durable journal and returned completions before reassignment. Keep at most two
closed-return packages in transit to avoid local storage pileup.

**Exit:** a measured local/remote worker allocation, per-site batch sizes and
full-campaign request/transfer/storage admission. The plan's maxima are ceilings,
not a requirement to fill every CPU or request slot.

## 5. Launch a finite background campaign

Start one source-bound controller in a named persistent local session or user
service, with an exclusive lock, PID/start identity, durable task table and
bounded lifetime. The implementation must supply the exact command and source
hashes; this plan intentionally does not offer a command for a worker that has
not yet been implemented. Successful stage completion can advance automatically
through the preauthorized data-preparation stages without repeated confirmation.

Dispatch priority:

1. Recover forecast objects shared with historical fills first, crediting both
   roles once. Complete the first full origin as a canary, then the version
   boundary/remaining origins. Collect all 51 rather than cherry-picking results.
2. Process remaining forecast objects and historical fills concurrently, so
   historical preparation is not postponed until every forecast finishes.
3. Run daily reducers and independent verification as shards close. Preserve
   calendar masks, all seven forecast members and complete UTC support.

Suggested production batches contain 128–512 unique parents with at most
two-hour worker clocks, adjusted from actual speed and return cost. Slurm jobs
receive explicit CPU, memory, wall time and owned output directories. Applications
never run on the login node. Requeue/restart behavior must resume from confirmed
completion, not reissue successful requests; SIGTERM closes the current request
and journal within a reserved cleanup interval.

Retry only identified transient failures, at most twice per logical request
after the initial attempt, using exponential backoff/jitter and `Retry-After`.
No unbounded loops, automatic whole-file fallback, silent generation changes or
substitution of later-issued forecasts. A permanent 404, missing native ID,
version conflict, invalid time/packing or absent source vintage is explicit
unresolved work, never a zero discharge. A request interrupted without settlement
keeps its reserved exposure until reconciliation.

The first campaign runs for **at most 72 hours**, closing with completed and
unresolved totals if necessary. Its health observer has the same lifetime and
does not wait indefinitely for provider email. A later continuation binds the
closed predecessor and only the remaining domain.

The owner's login banner reported queue draining from **December 23, 2026,
5 p.m. PST** and shutdown from **December 28–31**, with jobs finished by
**December 28, 8 a.m. PST**. Reconfirm before any run approaching those dates.
Plan to stop new remote work by December 27, 8 p.m., and return/verify all remote
artifacts by December 28, 6 a.m. These conservative campaign deadlines do not
alter the provider's shutdown schedule.

## 6. Monitor, reconcile and report real completion

The controller checks liveness and accounting about every minute. Write a
compact status every five minutes and a closed-batch progress/ETA report every
15 minutes. Monitor exact owned Slurm jobs with `squeue` and `sacct`; a queue
entry's disappearance is not proof of successful completion. Verify script,
owner, work directory, job ID, exit status and returned artifact hashes.
Continue local work if SSH is temporarily unavailable; do not cancel unrelated
jobs or allocate the same outstanding remote work again.

The status table must separate:

| Counter | Meaning |
|---|---|
| 197,416 unique objects | Fixed total recovery domain; three retained controls can be credited after replay |
| Attempted / validated / retryable / permanently unresolved | Distinct source-level states, not interchangeable completion counts |
| Running / unstarted / uncertain ownership | Actual work left and whether reassignment is safe |
| 2,856 forecast member-days | Daily support passed only after every required timestamp is present |
| 51 forecast origins | Complete only after all eight days and seven members pass |
| 1,455 historical fill days | Complete only after their exact native support and member arithmetic pass |
| Source qualification | Geography, numerical edition and publication status remain separate from collection |
| Model fits | Zero throughout this campaign |

Estimate remaining duration from the measured aggregate **validated objects per
second**, after queue, retries, returns and verification. Report a range using
recent slower/faster closed batches, and express finish times in
America/Los_Angeles. Illustrative rates for the full 197,416-object domain:

| Sustained validated rate | Collection time, excluding startup/final closeout |
|---:|---:|
| 1 object/second | 54.8 hours |
| 2 objects/second | 27.4 hours |
| 5 objects/second | 11.0 hours |
| 10 objects/second | 5.5 hours |

These are arithmetic scenarios, **not current ETAs or evidence of an overnight
finish**. Publish the first defensible ETA after qualification and two or three
closed production batches. More workers are useful only when they improve the
measured rate.

## 7. Finish the input candidate, then resolve scientific acceptance

Independent checks must establish the exact required key union, all native
selectors and version/time metadata, nonnegative finite physical flows, packing
and missingness handling, deduplication, arithmetic daily means, lineage and
common masks. Reconstruct member/day and origin matrices from compact points
without invoking model inference. The original invariants and negative controls
remain enforced. Perform targeted native re-decodes by version/layout and at all
51 origins; clearly distinguish all-record checks performed at acquisition
from retained representative offline replay. A numerical matrix is not a
historical publication certificate.

Once complete, create a new candidate input overlay referencing shared histories
and the recovered reach-specific forecast fills. Verify all nine model input
interfaces with no inference, focusing on the changed NWM assets; do not repeat
unaffected expensive experiments merely to inflate test counts.

Resolve outstanding version-specific gauge correspondence, retrospective/forecast
editions and historical publication claims with the existing source-acceptance
machinery. Provider replies can improve those evidence records as they arrive;
they are not required to keep an independent download running. v1.2 historical
fills need their own scope. Collection success alone cannot clear these criteria.

Completion means: 51 complete candidate forecast matrices, 1,455 recovered
historical fill days, independently verified common input construction, clear
source dispositions, frozen reproducible artifacts and code/documentation merged
to main. Calibration selection and full-data refits begin only in their later
authorized stage. Keep the currently authoritative article and results intact.

## Implementation order and handoff

1. Implement the unified inventory/checkpoint contract and route qualification.
2. Qualify local and Slurm workers on retained fixtures, then bounded real data.
3. Measure concurrency, admit the complete finite recovery budget and launch the
   background controller with both sites where qualified.
4. Let collection, reduction and independent checks proceed together; return
   compact progress tables and a measured Pacific-time ETA.
5. Close the full candidate or exact unresolved remainder, update source evidence
   and merge the reviewed implementation with protected-file checks.

Planning evidence is recorded in
[`nwm_parallel_recovery_readiness_20261214.json`](nwm_parallel_recovery_readiness_20261214.json).
No worker/controller/Slurm job was launched by this planning review. The next
implementation should follow these stages and adapt costs or allocations using
measured evidence, documenting any material change.
