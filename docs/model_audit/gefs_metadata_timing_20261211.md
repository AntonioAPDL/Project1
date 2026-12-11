# GEFS metadata timing: diagnosis and next admission

This is a bounded offline follow-up to the
[flexible-storage execution](gefs_flexible_storage_execution_20261211.md).
It preserves the frozen worker, old authorities, all acquisition caps and
`METADATA_EXECUTION_QUALIFIED=False`. It does not launch metadata, a native
GRIB request, full-history preparation or fitting.

## What was measured

The new [diagnostic](../../scripts/qualify_gefs_metadata_timing.py) consumes the
actual registered 960-parent plan, its one-parent pilot and the next eight
registered parents. It imports the bound frozen worker and selector. The
worker's actual `request_once`, `Budget`, HTTP-header parser and durable charge
path run on local `HTTPResponse` byte streams; no network socket is opened.
The real parent-publication adapter and selector are exercised. Retained parent
and index descriptors are reused for cache hits. Missing responses use clearly
synthetic index values and are never scientific evidence.

The phase-level guard calls are checked against the actual adapter's abstract
syntax tree. A changed call shape refuses the timing model rather than silently
using an obsolete estimate. Temporary fixtures occupy less than 1 MiB under
`/tmp`, are removed after replay, and never enter the scientific runtime.

| Exact planned phase | Parents | Local simulated requests | Real-control guard calls |
|---|---:|---:|---:|
| Pilot | 1 uncached | 2: HEAD and index GET | 7 |
| Next inventory sample | 4 uncached and 4 cached | 8: four HEAD and four index GET | 23 |

An uncached parent needs four guards: before HEAD, before index GET, before
index publication and before parent publication. A fully cached parent needs
one publication guard. Initial admission and two closeout calls add three per
phase. HTTP ledger events themselves do not call the resource guard. Eight
uncached parents would therefore need 35 guards, but that is not this plan's
actual next-eight sample.

The optional measurement calls only `inherited_evidence()` and the exact
metadata candidate/ancillary/summary/output scan components. It acquires no
owner or packet lock, calls no admission guard and writes no runtime file.
It does not change the qualification Boolean to enter a held code path.

The actual December 11 observation ended at **10:22:55 a.m. Pacific**. One
sample of the frozen flexible-storage helper measured:

| Read-only component | Seconds |
|---|---:|
| Inherited evidence and its allocation measurements | 14.9999 |
| Metadata candidate-root scan | 7.2322 |
| Metadata ancillary-root scan | 0.4577 |
| Metadata summary-root scan | 0.0110 |
| Empty prospective pilot output scan | 0.0001 |
| Combined measured components | **22.7009** |

Multiplying these components by the observed call counts gives approximately
**158.9 seconds for the pilot** and **522.1 seconds for the next inventory
sample**. These are diagnostic projections, not guaranteed run times. Source
validation, writable recovery-allocation checks, log checks, current free-space
checks, lock waits, network latency and other child setup are not included.
Filesystem caches and concurrent workloads can change the measurements.
The pilot projection already exceeds its 145-second outer process window;
the inventory projection leaves limited room within its 625-second window.
The existing 120/600-second acquisition clocks are separate from those outer
windows and are preserved in the current source.

The diagnosis therefore returns `HOLD_METADATA_TIMING_QUALIFICATION` even when
local fixtures run quickly or a measured projection fits. Passing a mocked
resource guard cannot qualify actual production timing. The JSON observation
was written to `/tmp/gefs_metadata_timing_actual_20261211.json`; it binds source,
authority, plan and selector identities. The integration coordinator may retain
that bounded output under a new explicitly counted control allocation.

## Preferred next step

Complete and independently reconcile the index inventory first. Keep all old
failed/HOLD receipts, spent attempts, uncertainty and the quarantine unchanged.
Then use a prospective metadata adapter with fresh source/plan/authority bindings;
do not reopen or rewrite the expired/consumed controller.

Prefer a finite increase in **new metadata computation windows** over a complex
cross-transaction allocation cache. A candidate is a 600-second pilot and an
1,800-second inventory sample, remaining below the inherited worker's
7,200-second execution ceiling. This is a proposal requiring the coordinator's
fresh source-bound admission; it changes no existing authority. The exact
parent/attempt maxima remain one/two and eight/16; the sample remains at most
nine parents and 18 attempts. Keep the 30-second HTTP timeout and every body,
header, retention, scratch, lifetime-request and free-space limit. Reserve
explicit startup and cleanup time outside the acquisition budget and before the
new review/expiry boundary.

Qualification must exercise the proposed real metadata guard and full adapter
against local response fixtures, under the real locks and a fresh bounded
resource authority. Check at least one uncached parent, cache hits, a forced
service hold, incomplete reads and a cleanup failure; verify bounded receipt
publication and absence of network. Time the complete child process, not only
`inherited_evidence()`. Keep HTTP outside the shared packet lock. Retain fresh
writable-root measurements and free-space checks at every current guard call.
No timing optimization may credit an actively changing archive from a stale
snapshot. If this real-guard qualification cannot fit with safe cleanup, keep a
specific HOLD and revise the prospective window before requesting any service.

After the independently qualified pilot actually succeeds on the service,
reconcile its methods, settled ledger, selected ranges and zero uncertainty.
Only then consider the at-most-eight-parent sample, independently replay it,
and use measured selected-message sizes to price the remaining 960-parent
first-origin bridge. Nine metadata parents are not 960 completed parents,
120 days of native history, all 821 historical bridge days, or accepted inputs.

## Scientific work that should remain separate

Current basin interpretation and gauge verification quality were already
resolved within their stated scopes. Repeating those probes will not resolve
historical source editions. The current accepted basin and fixed GloFAS
geographic candidate are recorded in
[indexed basin execution](indexed_gauge_basin_execution_20261210.md) and the
[scoped geographic decisions](scoped_geography_and_soil_quantity_decisions_20261210.md).
The [verification policy](verification_mask_policy_20261210.md) independently
supports 719 of 729 outcome dates and 1,410 of 1,428 origin-target pairs; these
are verification masks, not a historical training-data release.

The [source-evidence execution](source_evidence_resolution_execution_20261210.md)
records that the two consumed NWM archive specimens uniquely match reach
17684066, whereas the published study-gauge association is 17682474. This
settles those two comparisons only. Before pricing new extraction, resolve the
intended study reach and version applicability and require complete UTC bins;
do not relabel the whole scalar archive or silently reuse partial eighth days.

Positive NLDAS science-cohort/publication evidence, applicable weather/product
editions, complete recent-history support, gauge training-history availability
and the source-qualified first common bundle remain actual release dependencies.
Use the existing source register and inquiry records rather than creating
another readiness framework. Once those dependencies pass, prepare and
independently replay January 23, 2021, qualify the nine actual model readers
without fitting, and expand across version/season boundaries to 51 origins.
Calibration and all replacement fits remain a later, separately approved stage.

## Reproduction

```sh
python3 -B scripts/qualify_gefs_metadata_timing.py
python3 -B scripts/qualify_gefs_metadata_timing.py \
  --measure-resource-source /data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/flexible_space_20261211/scripts/gefs_503_recovery_resources.py
python3 -B -m pytest -q tests/python/test_qualify_gefs_metadata_timing.py
```

The first command is a no-network control trace. The second additionally scans
actual retained allocation roots, read-only, and prints its report to standard
output. Neither command admits or starts acquisition. Executed bindings refer
to retained worktrees, which must remain available.
