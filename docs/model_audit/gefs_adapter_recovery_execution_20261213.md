# GEFS adapter recovery: actual execution

Observation: **December 13, 2026, 13:27 PST**. Baseline main:
`4fefc2f61dda4f10e83933363c3fdaee35a934e3`. The
[machine record](gefs_adapter_recovery_execution_20261213.json) binds the actual
receipts, tested/frozen sources and preserved user-file hashes. This implements
the [revised recovery plan](gefs_adapter_recovery_plan_20261213.md).

**The adapter is repaired, the complete offline preparation passed, and a fresh
supervised successor launched at 13:26 PST. Native collection is running;
completion and scientific input acceptance are still pending.**

| Component | Verified outcome | Remaining |
|---|---|---|
| Metadata | All 11 recovery groups retained; no repeat downloads | None for this domain |
| Failure preservation | r02's exact pre-dispatch failure sealed; r01 receipt independently reverified; both stores preserved | No old allowance or authority reused |
| Code checks | 578 full-suite checks passed in 77.94 s; 93 focused checks passed in 11.02 s after the final launch-proof check | Live transport/production acceptance |
| Actual composed preparation | Passed in 126.99 s; 10,416 fields, 651 daily definitions, 5,208 parents; zero HTTP | Worker repeats and matches the canonical digest before dispatch |
| Alternative execution routes | 1,272 actual batch validations; local/remote workers 1/2/4/8, mixed totals 4/8, remote-unavailable fallback | Production allocation follows measured pilots |
| Fresh resources | Both measured filesystems pass unchanged reserves; 6 GiB joint logical ceiling retained | Admission repeated before each trial/group; remote capacity checked per batch |
| Numerical extraction | All five previously qualified numerical sources byte-identical; Hummingbird software, fixture and parent reused | New remote batch directories, native HTTP pilots and final replay |
| Model and article state | Zero fits; no scientific adoption or release promotion; Corrected-3 and user files preserved | Common-bundle scientific gates and later approved calibration/refits |

The 93 focused tests overlap the full suite and include one additional worker
gate regression; they are not 93 extra independent full-suite tests. The final
worker addition binds its preflight to the launch receipt. Its directly affected
controller/preparation/handoff tests were rerun on the final code.

## Exact preparation and resource findings

The accepted quote is **980,171,319 native body bytes**. The independent field
domain SHA-256 is
`131544db8f184e8a5daebb86fdcdf1f6f86ad588a276f93eba9586cddc6a1b73`.
The real new manifest serializes to **19,368,023 bytes**, with SHA-256
`903af91179df2cc4c1f58a3bdac458e698a4c7787244037df4c7b852e46de077`.
The largest proposed serialized batch is 203,063 bytes. Only the preparation
digest/report is retained before launch; the worker publishes the single full
manifest after independently rebuilding it.

The local-only fallback validates 336 batches across its four worker choices;
the remote-enabled alternatives validate 936 batches. Every route preserves
complete UTC days, has an exact disjoint union and obeys the eight-worker cap.
The 77 production groups become 154 component batches under a fully mixed
allocation; they remain 77 groups. An unavailable-remote fallback instead has
83 production groups, including six explicitly unissued pilot packets.

Fresh preparation admission measured:

| Filesystem | Observed free bytes | Required free bytes | Headroom |
|---|---:|---:|---:|
| `/data` | 76,265,177,088 | 75,627,704,320 | 637,472,768 bytes |
| `/home` | 36,472,381,440 | 34,666,854,967 | 1,805,526,473 bytes |

These are dated measurements, not a guarantee of future free space. The closed
metadata candidate contributes 3,171,108,294 logical bytes. Preserved r01+r02
contribute **7,630,962 logical / 7,979,008 allocated bytes** once. Their old
allocations are already in observed free space; they are not charged again as
future growth. The complete future native/control/incoming reservation is
2,119,055,927 allocated / 1,985,231,415 logical bytes, including safety margins.

The r02 handoff is a distinct verifier for its pinned controller/adapter and
failure stage. The legacy waiting-stage verifier is unchanged. Unknown
post-preparation artifacts, nonempty stores, live/forced children, changed
sources and changed ancestor evidence refuse the handoff.

## Runtime and supervision

New control root:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_dual_site_native_20261213_r03
```

New local native store:

```text
/home/jaguir26/project1_ucsc_phd_gefs_native_20261213_r03
```

Repair/test/handoff evidence:

```text
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_adapter_repair_20261213_r01
```

The worker is PID **3038352**, start ticks **1953127480**; the independent
watcher is PID **3038362**, start ticks **1953127496**. Their actual commands
are bound in the launch receipts. The new authority SHA-256 is
`b020bb0f2bc950a604ed69c8985c32f5e482d9407677dc4f3eaac046b1d8ebae`.
It expires **December 14, 01:24 PST**; work stops earlier for orderly closure.
The qualified remote parent is reused only because r02 created no native batch
directory or job. New per-batch directories refuse overwrite, and per-batch
capacity proof still precedes HTTP. The actual Slurm queue was empty before
launch; private SSH access was rechecked.

Inspect `campaign.heartbeat.json`, `*.trial.json`, `*.accepted.json`,
`pilot.selection.json`, `campaign.final.json` and `campaign.watch.final.json`
for later state. No final receipt means collection is not yet complete. The
worker and independent watcher can continue after the interactive session;
that does not imply continuous assistant observation between turns.

## ETA and next decision

At this launch observation, a measured parallel ETA is unavailable. Previously
observed serial rates scale to approximately **4.49–5.58 hours** for this
domain, before setup/final replay; that is a reference, not a parallel promise.
Use the accepted pilot trial timings, including remote queue/staging/return,
to update the California-time ETA. Retain single-site production unless mixed
execution demonstrates the required benefit.

After technical collection and independent closeout, continue with conditional
NLDAS history and full UTC gauge-history completion/qualification, source
correspondence/publication evidence, then the first common no-fit bundle and
all-origin schema checks. **Zero of 51 common scientific input bundles is
accepted at this observation.** This change launches no calibration or refit.

## Follow-up: 13:42:32 PST

The repair was pushed and merged into main through
[PR 78](https://github.com/AntonioAPDL/Project1/pull/78), merge
`47cd91cd6772ba8840f3468f6b7a0dc4dcd0d692`. All 13 running frozen source files
match main. Corrected-3 and the six named user files retain their original
identities. The machine record's `latest_observation` binds the immutable trial,
batch, capacity and admission receipts; its earlier launch observation remains.

**All ten pilots passed and four of 77 production groups passed.** The worker
and independent watcher were both physically alive with their original start
ticks. The user's Slurm queue was empty after the six remote component jobs;
production uses the local route.

| Accepted pilot route | 1 worker | 2 workers | 4 workers | 8 workers |
|---|---:|---:|---:|---:|
| Local | 27.49 s | 25.99 s | 18.11 s | 17.96 s |
| Hummingbird | 104.68 s | 105.22 s | 105.20 s | 104.87 s |
| Mixed, combined worker count | — | — | 88.91 s (2+2) | 88.48 s (4+4) |

Each trial comprises 64 fields on four preassigned complete days. Times include
independent acceptance; remote/mixed times include staging, Slurm, capacity
proof, transfer and local replay. These are actual end-to-end measurements on
different preassigned date strata, not controlled estimates of an intrinsic
machine speed ratio. The policy selected **four local workers**, whose rate is
within 1% of eight workers. The proposed mixed route was slower, so it received
no production allocation. Hummingbird remains technically qualified; no speedup
is inferred from its greater available resources.

| Progress at this observation | Accepted | Remaining |
|---|---:|---:|
| Pilot trials / component batches | 10/10; 12/12 | 0 |
| Production groups | 4/77 | 73, including the next in-flight group |
| New native packet fields | 1,152/10,416 | 9,264 unaccepted, including in-flight requests |
| New daily records | 72/651 | 579 |
| Entire inherited + new native domain | 25,920/35,184 | 9,264 |
| Scientific common bundles | 0/51 | 51; separate history/source/release gates |

All accepted spending has **zero uncertain body and header bytes**, and the
accepted actual field identifiers form a disjoint subset. All six remote
capacity proofs passed using complete bounded writes/fsync/readback and removed
only their owned scratch. They made zero HTTP requests. Their receipts retain
the explicit absence of administrative quota/future-capacity claims.

The first four 128-field production groups took 43.25, 40.73, 48.33 and 36.88
seconds, an aggregate **3.03 accepted fields/s**. Continuing at that measured
rate implies collection around **14:33 PST**, followed by the complete final
replay. The provisional completion range is **14:30–15:00 PST December 13**;
it is based on a small production sample and may change with archive latency.
This supersedes the older serial reference as the current ETA.

The accepted 72-day subset has precipitation between 0 and 46.25484 mm and
volumetric soil water between 0.097 and 0.325129. The physical values and their
finite `log(1+x)` transforms are retained together. These are technical range
summaries, not forecast-skill or calibration results. The entire packet still
requires final union verification and physical closure; a running worker does
not mean the common model-input bundles are ready for fitting.

The finite worker and independent watcher continue in the background. No new
fitting, article replacement, source adoption or input-release permission is
created by this observation. Follow the runtime receipts before proceeding to
the separately documented NLDAS/gauge and common-bundle stages.
