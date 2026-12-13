# GEFS health review and restart plan

Observation: **December 13, 2026, midday PST**; baseline main
`364b1614c3d515aac40e538907d3739dab27be18`.
The [machine observation](gefs_dual_site_health_20261213_midday.json) binds exact
receipts and diagnostic sources. This review supersedes the earlier live
expectation of automatic continuation. It changes no production implementation,
frozen authority, scientific data, model fit or article file, and launches no
collection job.

**Metadata collection completed and passed independent closeout. Native
extraction stopped before any new HTTP request because its adapter expected an
incorrect record schema. There are no active collection jobs; waiting alone
cannot advance the work.**

| Component | Completed | Remaining / current condition |
|---|---|---|
| Expanded metadata | All 11 recovery groups accepted; all 10,416 lifetime metadata queries settled, zero uncertainty; 5,208 parents / 10,416 ranges | None; worker finished 01:41:22 PST, independent watcher passed 01:41:51 |
| Hummingbird setup and retained-data qualification | Software, original two-day/32-field fixture, returned inventory and capacity proof remain valid; SSH works | Fresh finite launch admission and first live native HTTP pilots |
| Previously verified native union | 24,768 / 35,184 fields (**70.40%**) | 10,416 fields (**29.60%**) |
| New 651-day native packet | **0 / 10,416 fields**; zero new native requests | Entire packet; r02 HOLD at 01:42:07 PST |
| Planned performance pilots | 0 / 10 trials | 10 trials, comprising 12 local/remote component batches |
| Planned production | 0 / 77 complete-day groups | All 77 groups; eventual job count depends on measured allocation |
| Running collection jobs | **0**; local workers and watchers physically closed, no owned Slurm jobs | A new successor is required; r02 expired 12:25:42 PST |
| Accepted common model-input bundles | 0 / 51 | Scientific/history and common-release checks remain separate |

The 10,416 metadata queries and 10,416 missing native fields are different
operations. Successful metadata retrieval does not mean the native values were
downloaded. Trial/group counts above are the diagnosed proposed partition;
none is currently submitted or running. No new daily numerical output exists
from r02 to assess for weather behaviour or model performance.

## Cause and diagnostic findings

The frozen adapter fails at
[`prepare_gefs_dual_site.py:396`](../../scripts/prepare_gefs_dual_site.py#L396):
it reads `value['source_key']`, but actual producer records hold that identifier
at `value['task']['source_key']`. The same assumption occurs at lines 398 and
264. Its synthetic unit fixture supplies the nonexistent top-level alias at
[`test_prepare_gefs_dual_site.py:77`](../../tests/python/test_prepare_gefs_dual_site.py#L77).
Consequently the earlier 539 passing checks did not cover this real
producer–consumer boundary. The generic `CAMPAIGN_EXECUTION_FAILURE` receipt
also omitted the missing key, requiring a separate reproduction.

The exact original error was reproduced in a bounded child with network,
subprocess and source/evidence writes prohibited. A separate **memory-only
diagnostic** changed just those three dictionary accesses. It successfully
reconstructed:

- **5,208 parents, 10,416 fields and 651 daily definitions**;
- **980,171,319 bytes (0.913 GiB)** of exact native ranges; maximum individual
  selected message 172,499 bytes;
- the accepted field-domain SHA-256
  `131544db8f184e8a5daebb86fdcdf1f6f86ad588a276f93eba9586cddc6a1b73`;
- all **227,348 lifetime attempts / 225,245 distinct request identities**;
- an exact disjoint partition, with all 12 pilot components and 77 full
  production packets passing the existing native batch validator.

The downstream diagnostic took 66.35 seconds. Its resource arithmetic fit the
current reservations, with approximately **612 MiB `/data` headroom** and
**1.68 GiB `/home` headroom** above the measured requirements. Those figures are
dated observations, not successor admission: the successor must also preserve
r02 and price its own controls, then measure again. Current free space is
approximately **71.03 GiB on `/data` and 33.98 GiB on `/home`**. No deletion,
extra storage or relaxation of the existing floors is indicated by this check.

These results are **diagnostic only**. The transformed module retains the
original `__file__` for imports; its generated `manifest.source` would therefore
identify the original file, not the in-memory correction. That manifest was
not saved, adopted or granted. A real repair must generate a fresh manifest
from the correctly frozen source. The diagnostic does not replace regression
tests or actual source-bound successor qualification.

## What remains reusable

The complete accepted metadata, exact raw-byte quote, prior native data and
their spending history remain intact. The error occurred before any native
manifest, partition, batch, submission intent or new native output was written.
r02's final and watcher records show zero acceptance, no children, no remote
cleanup and physical closure. Its expired authority must remain unchanged.

Hummingbird's software report, storage protocol, original fixture/package and
returned inventory retain their hashes. All 139 returned files and all five
numerical-source hashes were independently rechecked. Both the private master
and fresh direct public-key authentication worked; the user's Slurm queue was
empty. An adapter-only repair does not justify another wheel download,
installation, complete metadata download or repetition of unchanged numerical
qualification. Fresh transport/storage checks and the first actual native HTTP
pilots remain necessary. Administrative quota remains unestablished; per-batch
capacity proofs retain their distinct meaning.

## Ordered recovery plan

| Stage | Work | Acceptance before advancing |
|---|---|---|
| 1. Preserve the failure | Keep r02's source, authority, empty store and HOLD/closure records; verify every ancestor | New immutable zero-issuance receipt for the **reviewed r02 failure stage**, outside old trees; preserve the existing r01 receipt and count each ancestor once |
| 2. Repair only the adapter contract | Read the authoritative nested task identifier with explicit schema/type checks; do not edit producer evidence or add aliases to it | Inherited and recovered actual record formats supported; source/task/URL disagreement, missing task/key and duplicate parents refused |
| 3. Correct the coverage gap | Replace the invented fixture shape with actual producer-shaped records and representative generation/range/index records | Focused positive/negative regressions; an intentionally missing top-level alias succeeds; inconsistent keys fail clearly |
| 4. Qualify the actual composed path offline | From real accepted recovery, build and serialize a manifest; derive partitions; validate all local, remote, mixed and remote-disabled branches; calculate reserves | Exact 10,416-field domain, 651 days, byte/domain hashes and request ancestry; complete disjointness; valid file-size/cap bounds; source identity is the **new implementation** |
| 5. Check supervision and failure reporting | Exercise the controller's preparation-to-pilot transition with transport mocked; identify schema failures without exposing arbitrary data | No HTTP before full admission; clear stage/key category; deterministic closure and no lost ownership; existing focused integration checks pass |
| 6. Admit one fresh successor | Freeze changed sources and all reused evidence in new local/remote namespaces; bind the closed-r02 receipt and full predecessor chain | New finite authority/expiry, actual quote, fresh two-volume and remote capacity admission; old caps/spending unchanged; zero competing grant |
| 7. Run measured pilots, then production | Use the already planned disjoint trials, at most eight combined requests; include queue, capacity, transfer and local replay in timing | Each batch independently accepted; choose near-best workers and mixed allocation only from measured completion benefit; publish an updated ETA |
| 8. Accept the full numerical union | Replay all downloaded native messages and reconcile requests, storage, source/domain hashes and daily construction | All 35,184 required fields / 2,199 source-day definitions accounted for exactly once; all producers closed; physical and `log(1+x)` values retained |

The existing handoff helper deliberately accepts only a pinned r01 source and
its `WAITING_METADATA` exit. Do not weaken that condition, relabel r02 or feed
r02 through it. The r02 receipt requires its own reviewed frozen control-flow
identity and proof that the failure preceded every request-bearing checkpoint.
Likewise, do not restart an expired authority, clear the HOLD, reset spending or
repeat completed metadata to conceal the failure.

The repair does not change extraction mathematics, statistical models,
covariates, calibration settings or reported article results. Expand testing at
the failed integration boundary rather than repeating unrelated model audits.

## ETA in California time

There is **no active completion ETA while the collector is stopped**. Earlier
native acquisition provides a transparent serial baseline:

| Observed packet | Actual new GETs | Elapsed time | Scaled to 10,416 new GETs |
|---|---:|---:|---:|
| Earlier four-day pilot | 40 | 77.079 s | 5.58 h |
| Earlier 116-day remainder | 1,848 | 2,868.649 s | 4.49 h |

Thus allow roughly **4.5–5.6 hours for acquisition at previous serial rates**,
excluding repair/admission, extra scheduler/return overhead and final independent
verification. This is an extrapolation, not a measured parallel forecast.
For illustration, **if actual acquisition starts at 14:00 PST on December 13**,
the scaled acquisition portion ends about **18:29–19:34 PST**; final acceptance
comes later. That start is not scheduled or promised. Use the first accepted
local/Hummingbird pilots for the operational estimate. Offline fixture speed
and maximum permitted worker count cannot establish a download speedup.

The entire common-input program has no defensible completion date yet, because
other history and scientific evidence requirements remain.

## Work after and alongside GEFS

Prepare the finite older NLDAS package already identified as **331 months /
10,074 dates / 993 requests**, preserving its four old responses and seven
spent attempts. Source-edition/publication requirements and fresh acquisition
admission still apply. Review any new relevant NASA/NOAA evidence before
source adoption; NCAR CFS remains an alternative, not an extra mandatory route
if NLDAS qualifies. This health check did not inspect new correspondence.

Prepare the full 1993-start UTC gauge-history missing/reuse inventory and exact
source/quality/availability endpoints. Existing verification masks need not be
repeated. Finish source/version correspondence and historical/future seam
checks, then assemble **January 23, 2021 first**, exercise all nine real no-fit
mappings, test seasonal/version boundaries and expand to all 51 origins.
Calibration and full replacement fitting follow accepted common inputs and
their separate protocol/approval. See the
[broader input sequence](input_preparation_continuation_plan_20261212.md),
[NLDAS residual](nldas_retained_reuse_execution_20261212.md) and
[common-release checks](qualified_input_release_forward_plan_20261210.md).

## Reproduction

The [read-only reproducer](gefs_dual_site_health_20261213_reproduce.py) pins the
original source and optional in-memory diagnostic SHA, allows no source or
evidence writes, and saves no manifest. Run from the repository root:

```sh
/home/jaguir26/python39/bin/python3 -B docs/model_audit/gefs_dual_site_health_20261213_reproduce.py
/home/jaguir26/python39/bin/python3 -B docs/model_audit/gefs_dual_site_health_20261213_reproduce.py --diagnostic-schema-map
```

The first command intentionally exits 1 with the original `KeyError`. The
second prints only diagnostic summary and partition counts. Neither command
authorizes a corrected production run. Captured original/diagnostic logs and
this review's exact references are retained under
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_dual_site_health_20261213_r01`.
