# NWM parallel recovery: implementation and running handoff

December 14, 2026, America/Los_Angeles. Implements the
[local/Hummingbird plan](nwm_parallel_recovery_plan_20261214.md), following the
selected-reach preparation in PR #92 and plan in PR #93. The separate candidate
uses **17682474**, with existing article inputs, reference fits and all protected
user files preserved. No model fitting or source-adoption operation is present.

## Review findings and justified refinements

| Finding | Implementation decision |
|---|---|
| The point-service documentation is accessible, but a bounded actual forecast query returns HTTP 401 | Retain that evidence; use the directly qualified native route without asking for more credentials or provisioning paid cloud resources |
| Public Parquet metadata includes historical medium-range products | Keep it as a potential future alternative; historical existence does not establish point-level equivalence, member coverage or cheaper extraction |
| v1.2 uses `model_version = NWM 1.2` and lacks later version/configuration attributes | Add a strict v1.2-specific interpretation, identifying configuration from the canonical object key; retain the stricter modern native attributes for later cohorts |
| The historical fills include v1.2 as well as later versions | Qualify all four cohorts, preserving recorded issues/cycles and the four approved earlier-issue exceptions |
| A 32-CPU single-node job may not fit the 24-CPU Hummingbird partition nodes | Reach 32 workers per site with two 16-worker batches; never request an impossible 32-CPU single-node job |
| The first complete cutoff is a useful end-to-end canary | Prioritize all January 23, 2021 objects before other shared and forecast-only objects |
| Original national chunks are large compared with one extracted value | Check every object's native selection and scalar while bytes are available; retain all qualification controls and a distributed production control sample, with compact point/accounting records for the remainder |
| A scheduler RPC temporarily timed out | Local work continues when remote scheduler access fails; recheck the remote route periodically without duplicating outstanding ownership |

The bounded API and Parquet metadata probes are retained under the qualification
root. No API credentials, cloud deployment or billable cloud query was used.
No provider email was sent. Direct pinned ranges are the best **qualified** route
in this implementation, not a claim that every possible subset service is slower.

## Completed qualification

| Check | Observed result |
|---|---|
| Focused tests | **36 passed** |
| Hummingbird software bootstrap | Slurm **1066861**, COMPLETED 0:0; Python 3.9, NumPy 2.0.2, h5py 3.14.0, HDF5 1.14.6 |
| Local native qualification | **62/62** new points passed, four workers, 73.59 seconds |
| Hummingbird native qualification | **64/64** new points passed, four workers, 64.59 seconds; Slurm **1066862** |
| Actual native cohorts | v1.2, v2.0, v2.1 and v2.2 |
| Independent qualification readback | **130** complete points including four reused controls; **126** newly retained native controls independently re-decoded |
| Complete daily support checked | Six forecast member-days and two historical fill days |
| Closed qualification requests | 3,231; 203,489,280 body bytes; 2,564,176 header bytes |
| Failed points / uncertain response bytes in those two closed batches | **0 / 0** |
| Full new forecast origins at qualification close | **0/51**; daily qualification is not a complete eight-day matrix |

During the subsequent benchmark run the **January 23, 2021 full origin** completed.
A separate read-only check verified all **448 native timestamps**, reconstructed
the **56 member-day means** with independent summation and checked both 8 × 7
physical-discharge and log(1+x) matrices. Its immutable receipt is
`first_origin.independent.json`. This is the intended full-origin canary; the
remaining origins continue in the background.

The extra v1.2 discovery attempts are separate and remain charged: an initial
stopped point probe, one native-header inspection and its successful successor
used 2,359,296 native-body bytes. The original missing-attribute stop was
preserved, not relabelled successful. The subsequent version-specific decoder
recovered the native index 1,809,384 and discharge 0.25999999418854713 m³/s.

Official h5py wheel metadata and the selected wheel hash were checked. The
previously qualified NumPy wheel was reused. Installation was offline on a
Slurm compute node in a fresh NWM environment. No Python application or package
installation ran on Hummingbird's login node.

Tests cover actual HTTP parsing and range/generation identity, missing/invalid
packing and times, old-version metadata, absent cached bytes, disjoint grants,
unknown ownership reservations, future retries, physical aggregation before
log(1+x), tampered returns/native controls, exact cancellation ownership and
refusal to turn a candidate audit into fitting/source approval.

## Executable components

| File | Responsibility |
|---|---|
| [`nwm_recovery_engine.py`](../../scripts/nwm_recovery_engine.py) | Generation-pinned bounded native ranges, native ID/version/member/time/packing validation, cache-only second scalar interpretation, compact batch outputs and retained controls |
| [`audit_nwm_recovery.py`](../../scripts/audit_nwm_recovery.py) | Independent return identity/accounting and selected native control re-decoding; no acquisition-engine import or network access |
| [`run_nwm_parallel_recovery.py`](../../scripts/run_nwm_parallel_recovery.py) | Deduplicated SQLite checkpoint, disjoint local/Slurm assignments, benchmark selection, bounded retries, independent ingestion, resource checks and daily/matrix/history-overlay construction |
| [`verify_nwm_candidate_release.py`](../../scripts/verify_nwm_candidate_release.py) | Finite completion observer and final/partial readback, independent physical daily summation, origin matrices and historical-component verification |

All 197,416 unique native keys are registered once, with 205,144 consuming
forecast/history uses. Three previous native controls and the successful new
v1.2 probe are reused rather than downloaded again. The historical scope is
1,455 forecast-fill days; the remaining 1993-onward retrospective series are
referenced and preserved. On full completion, two reach-specific historical
component overlays replace only the forecast-fill values and retain all
retrospective values within their consuming calendars.

Point records retain actual model versions, feature index, packed value,
scale/offset, physical discharge, log(1+x), times, immutable parent identity and
request accounting. Object-start reservations are durable before execution;
interrupted ownership remains held. Closed Slurm returns are transferred using
explicit files and temporary local destinations, then hash-checked and
independently verified before credit. Already validated keys are never
reassigned. A missing source value is not replaced by zero.

The compact-retention choice has a real reproducibility limit: production
objects outside the retained control sample cannot all be re-decoded from local
native bytes after their national chunks are discarded. Their immutable
upstream generations, request/body hashes, metadata/scalar checks and original
packed values remain recorded. The independent final audit states this scope
explicitly. It does not pretend that hashes replace discarded native bytes.

## Background campaign and finite limits

Local runtime:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_recovery_20261214_r01
```

Remote runtime:

```text
/mnt/beegfs/home/jaguir26/nwm_recovery_20261214_r01
```

The active background sessions are:

```text
nwm-recovery-20261214-r02
nwm-recovery-observer-20261214-r02
```

They execute the explicitly frozen `sources_r03` revision. The original
qualification sources, first admitted revision and launch logs remain intact.
The worker decoder and batch auditor are **byte-identical** to those used in
the successful live qualification. The controller continuation improves
scheduler failure handling, validated-throughput accounting, owned cleanup and
the first-origin priority. Its unit checks passed before the continuation.

One initial background launch preceded completion of source staging and exited
at interpreter startup; **no application request was started**. Its logs and
failure record are retained. The corrected launch verifies all source files and
identities before starting both sessions. The original 72-hour deadline and
spent counters were not extended or reset.

| Resource/control | Active policy |
|---|---|
| Calibration or model fits | **None authorized or started** |
| Concurrency | Four workers per site initially; measured levels 4, 8, 16 and 32 total per site; maximum 64 active native requests |
| Benchmark choice | Three closed batches per level/site; retain a higher level only when validated throughput improves by about 15% |
| Batch size | 256 objects for benchmarks; up to 1,024 for production, with no more than 16 workers per batch |
| Slurm resources | One node, explicit CPU/memory/time, no requeue or mail; account/partition 128x24; all user running CPUs checked against published 72-core guidance |
| Parent request bounds | Up to 128 requests, 8 MiB native-body exposure and a 120-second parent clock |
| Campaign ceilings | 512 GiB body exposure, 16 GiB headers, eight million HTTP attempts; outstanding reservations checked before new grants |
| Retained campaign data | 12 GiB locally and 16 GiB remote; preserve 20 GiB local free space |
| Write capability | Each batch performs a bounded 64 MiB full write/fsync/readback test; this is not a quota certificate |
| Retries | Up to two retries for identified transient errors, bounded backoff and numeric Retry-After; no automatic whole-file or different-generation fallback |
| Interrupted submissions | Hold ownership and exposure; do not assume a missing reply means no job started |
| Controller lifetime | Original finite 72-hour campaign plus bounded cleanup; exact epoch in campaign/admission records |
| Completion observer | Same deadline plus five minutes, with independent final or partial report |

The first production benchmark jobs were local batch `b00003` and Hummingbird
batch `b00004`, Slurm **1066864**. Both were observed active with clean
controller logs. An early Slurm metadata timeout was transient; the later
submission succeeded. Native throughput must be assessed from closed batches,
including return/verification costs. Initial qualification rates were about
0.84 points/s locally and 0.99 points/s remotely at four workers; they are not
proof of scaling or a complete-campaign ETA.

The controller writes `health.json`, partial daily products, closed-batch
independent receipts and progress counters. During worker-level ramp-up, any
rate/ETA is provisional; the manual qualification-to-production review pause
must not be interpreted as steady-state acquisition time. A meaningful delivery
estimate needs closed benchmark/production windows at the chosen allocation.
Use America/Los_Angeles for user-facing times.

## Automatic outputs and remaining decisions

As complete support becomes available, `products/` receives:

- `forecast_daily.csv`: physical and log(1+x) member-day values;
- `origin=YYYY-MM-DD/nwm_members_cms.csv` and `nwm_members_log1p.csv`:
  complete eight-day, seven-member matrices only;
- `history_fill_daily.csv`: physical arithmetic means over complete expected
  native hours/members, followed by log(1+x);
- two candidate historical-component CSVs and `history_candidate_overlay.json`
  after all historical fill days are complete;
- `status.json`, explicitly separating complete support from partial progress.

At campaign close the finite observer verifies the full key/point domain,
all closed batch returns, retained native controls, independently summed daily
values, complete matrices and the historical overlay. It writes
`independent.final.json` for a successful full or partial readback. A failed
readback appears in the observer's output as HOLD and is not promoted.

Collection is allowed to continue while provider correspondence remains pending.
Scientific acceptance still requires the version-specific gauge correspondence,
numerical editions and historical publication conclusions already identified.
Neither a successful download nor a model's ability to read a matrix clears
those criteria. The resulting candidate remains separately labelled until
accepted. Calibration choices, inference and article-result replacement remain
subsequent work under the existing separate fit-approval requirement.

## Check or reproduce

Current checkpoint summary, using the frozen controller:

```sh
env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
  /home/jaguir26/python39/bin/python3 -B \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_recovery_20261214_r01/sources_r03/run_nwm_parallel_recovery.py \
  health --root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_recovery_20261214_r01
```

Read-only independent verification, without repeating requests, after the
campaign closeout (or a deliberately quiescent qualification checkpoint):

```sh
env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
  /home/jaguir26/python39/bin/python3 -B scripts/verify_nwm_candidate_release.py \
  verify --root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/nwm_recovery_20261214_r01
```

The [machine-readable execution record](nwm_parallel_recovery_execution_20261214.json)
and [running handoff](../../config/nwm_parallel_recovery_20261214.json) bind the
qualification, admission and launch records. Runtime checkpoints are mutable
progress artifacts; the execution snapshot is immutable and is not a claim of
final completion. Do not restart an already active controller or recreate the
inventory to inspect progress.
During active collection, the checkpoint can advance before the next five-minute
daily-product refresh. Use the health summary for live progress; an audit that
requires a consistent final checkpoint/product pair is not a live health probe.
