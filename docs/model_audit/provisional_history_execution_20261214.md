# Provisional historical collection: actual pilots, launch and remaining work

December 14, 2026, Pacific. Baseline main
`07283fbf3e2b214a4dd718bfa3f3ac099ff3f423`. Implements the owner-approved
[candidate collection plan](provisional_history_plan_20261214.md). The
[execution receipt](provisional_history_20261214.json) binds the actual permission,
pilots, immutable schedule, running-source snapshot, launch and progress review.

**Both real pilots passed, and the finite remaining collection is running.**
Provider replies are no longer a prerequisite to collecting and checking these
candidate editions. Their historical publication/edition statuses remain
unresolved. No scientific source was adopted, model fitted, article changed or
reference result replaced.

## The policy change

The owner approved provisional acquisition after reviewing the distinction
between collecting a candidate edition and accepting it for historical training.
The new permission is bound to the unchanged source view and residual request
preparation, fixed candidate root, two source components, finite request/retention
caps and a **36-hour lifetime**. It permits only candidate collection. Edition,
publication, training, fitting and article restrictions are not made positive.

The existing runtime retains its default source-HOLD behavior. A new explicit
`collection_policy` reference supplies the separate collection permission; it
cannot authorize a fixture, another source/root, extra requests, retries,
pagination, historical-availability certification, training or fitting.
**49 focused checks passed in 10.58 seconds**, including the inherited runtime
checks, policy mismatch/expiry, wrong scope, metadata mutation, exact residual
schedule and independent numerical/missingness checks.

## Actual real-data pilots

| February 1993 pilot | Requests | Time | Independent result |
|---|---:|---:|---|
| NLDAS index 1: precipitation and soil | 3 | 13.8231 s | Two native CSVs; 28 complete days for both variables; physical and log1p values replayed |
| USGS gauge index 0 | 1 | 3.1567 s | 2,689 native points at 900-second spacing; 28 complete UTC daily means; analytic Decimal/float agreement |

All four requests returned successful, clean settlements. Accounted NLDAS HTTP
body/header bytes were **30,853 / 2,620**; gauge bytes were **1,330,475 / 1,085**.
Both uncertain-body and uncertain-header charges were zero. These are accounted
HTTP bytes, not TCP/TLS traffic totals. The private Earthdata snapshot was loaded
only inside the admitted NLDAS child; private responses and credentials were not
printed or retained.

The gauge's February 1 midnight value, approval and qualifier state match the
retained January archive exactly: native discharge **187 ft³/s**, Approved,
without an additional flag. A separate post-pilot invocation independently
replayed both saved results and confirmed every emitted daily value/reference,
not merely a successful process exit. Retained boundary objects were reused by
reference rather than downloaded again.

The shared export was also exercised immediately against the two verified real
pilots and retained inputs, without waiting for overnight completion. It passed
in **3.2673 seconds**, producing **905 weather days, 819 gauge query days and
51 provisional origin views**, in 108,844 bytes of temporary shared tables.
The temporary copies of small closeout records and output tables were removed;
no native object was copied and no provider request was made by this probe.
This verifies the export connection, not complete model-input acceptance.

The gauge probe reproduces **eight previously known incomplete days** among
the retained observations: June 4–5 and October 19–20, 2021; July 23–24 and
August 3–4, 2022. It finds 783 complete retained days out of 791 queried days,
matching the earlier retained summaries. The new February pilot contributes
28 complete days, giving 811/819 in this probe. No missing day was filled,
relabelled complete or silently removed. Current native flags and the older
unflagged-approved candidate summaries remain available; a final historical
training-quality policy is still a separate decision.

## Finite expansion and monitoring

The background controller launched at **00:37:43 PST**. Its exact schedule has
**166 NLDAS batches and 168 gauge batches**, including the two single-unit
pilots; subsequent batches contain at most two units. The complete domain is
**331 NLDAS months / 993 request slots** and **335 gauge windows / 10,188 dates**.
There is one active owned batch at a time, no provider retry or pagination,
fresh source/space/time admission and a shared lifetime and storage allowance.
Each successful batch undergoes independent replay before being counted.

Completed pilots are skipped without a new request. A failed/uncertain or
interrupted claimed batch is preserved; that component holds rather than
repeating it. The other component can continue. Prior 7 NLDAS and 27 gauge
requests and their costs remain separately recorded; new counters do not erase
those earlier expenditures. Configurations, request intents, native responses,
closeouts and process witnesses remain outside Git.

At the **00:41:36 PST integration snapshot**, 23 NLDAS months and 21 gauge windows
were independently complete; 308 months and 314 windows remained. There were
no held components or uncertain charges. The measured production rates were
approximately **7.58 s/NLDAS month** and **2.24 s/gauge window**, plus controller
overhead. The early conditional completion range was **01:31–02:09 PST**, with
a central estimate near 01:36. This estimate is a dated observation; use the
current health record for progress and do not treat service continuity as assured.

The initial read-only monitor was replaced by a separately recorded successor
to tolerate a brief partial read while an exclusive-created public closeout is
being written. It retries only those local reads, at most six times over
0.1 seconds; it never repeats a provider request. Three additional tests passed
in 0.21 seconds. The original monitor source/launch is preserved, and the
collector, permission, source snapshot and deadlines were not restarted.
The successor retains the original campaign expiry.

The monitor checks the actual wrapper PID/start/group witness every 30 seconds.
When collection exits, it independently replays every closed batch, checks the
shared-table identities and records both technical verification and whether
collection completed. A partial collection can have sound accounting without
being a complete input release. No monitor starts a model or adopts a source.

## Storage, artifacts and reproduction

Candidate data root:

```text
/home/jaguir26/project1_ucsc_phd_provisional_history_20261214_r01/
```

Current monitor root:

```text
/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/provisional_history_20261214_r02/
```

Important records are `permission.json`, `schedule.json`, `source.freeze.json`,
`background.launch.json`, `pilots.independent.review.json`, per-batch
`*.closeout.json`, and the monitor's `health.latest.json` and eventual
`independent.final.json`. The final controller export writes a candidate catalog
with compact shared CSVs and 51 date-range-based views, referencing the existing
GEFS catalog and held one-day overlay without copying native weather objects.
Forecast paths are unchanged. Hydrological-source matching remains explicitly
pending; these are provisional weather/gauge views, not accepted full bundles.

The candidate root is capped at **2 GiB minus 32 MiB**, leaving the existing
control allowance within the total 2 GiB prospective retained envelope.
Fresh checks preserve the 30 GiB home floor plus existing scratch and checkout
obligations. The new sparse checkout initially used about 1 MiB, within the
shared 128 MiB checkout allowance. No data-filesystem collection expansion,
original-result deletion or previous reserve change was needed. Raw responses
are retained once as bounded gzip; shared compact physical/log1p tables serve
all origins and model families. Six protected user files, old pinned producers
and the clean article at `b4a0b1f073dfb8658160ca4d98b8d29644b5c701` are preserved.

Read-only current health and pilot reproduction:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 -B docs/model_audit/provisional_history_20261214_reproduce.py
```

This command does not launch/retry collection or read credentials. It verifies
the bound public records, independently replays the two real pilots and prints
current progress. To inspect detailed raw request/response provenance, use the
candidate batch directories, not an acquisition rerun. Runtime schemas and
scientific flags distinguish provisional collection from source acceptance.

## Remaining scientific decisions

After collection, inspect the final independent report, complete calendar and
missingness, UTC boundaries, source transitions, quality flags and all remaining
hydrological-product matching. Confirm a common observation mask and model
input interpretation before calibration. Review later provider evidence, or
explicitly decide the retrospective-data assumption if historical editions
cannot be established. Preserve changes and invalidate affected downstream
analyses rather than promising that later corrections will be immaterial.

The current manuscript/reference fits remain unchanged. Calibration settings
and full-data replacement fitting are not authorized by this candidate
collection permission; replacement fits retain the owner's separate approval
requirement. Complete scientific model-bundle acceptance remains **0/51**.
