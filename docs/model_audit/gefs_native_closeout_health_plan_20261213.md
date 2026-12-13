# GEFS production closeout: health, analysis and residual plan

Health check began **December 13, 2026, 14:42 PST**. The complete read-only
native replay passed at **14:48:32 PST**. Baseline main is
`0c983de201f0864a00256d33f9041e015120670f` (PR 79).
This supersedes the running-state observation and ETA in the
[adapter recovery record](gefs_adapter_recovery_execution_20261213.md).
It is a health investigation and implementation plan. **No continuation is
launched by this report.** The [machine report](gefs_native_closeout_health_20261213.json)
and [read-only reproducer](gefs_native_closeout_health_20261213_reproduce.py)
bind the observations to the actual frozen source and retained data.

## Current progress

**The campaign closed safely on HOLD at 14:30:49 PST. Waiting alone cannot
finish it. Almost all native data are retained and independently reproducible.**

| Work | Completed | Remaining / disposition |
|---|---|---|
| Expanded metadata | 11/11 recovery groups; complete accepted parent/range inventory | No metadata download is needed for this recovery |
| Performance pilots | 10/10 trials, 12/12 components | None; retain measured four-worker local production choice |
| Production groups | 75/77 accepted | P076 held; P077 never launched |
| Formally accepted new fields | 10,240/10,416 (98.31%) | 176 outside accepted groups |
| Partial P076 | 119/128 fields pass fresh independent native replay | Nine fields absent; one attempted/failed, eight never attempted |
| All retained reusable new fields | 10,359/10,416 (99.45%) | **57 exact GETs: one second attempt and 56 first attempts** |
| Daily outputs | 640 published records verified; seven more complete days reproduced from P076 | Four unfinished dates, December 21–24, 2022; whole-packet publication pending |
| Entire inherited + new native domain | 35,127/35,184 fields accounted for with the retained partial fields | 57 absent; inherited certificates and fresh replay have different scopes |
| Owned processes/jobs | Worker and watcher closed; all 130 witnessed children closed without signals; Slurm queue empty | Zero acquisition jobs running |
| Common scientific model bundles | 0/51 accepted | History, source qualification and common-release gates remain |

The 176 fields outside accepted groups include 119 already valid fields. They
are **not** 176 required redownloads. Similarly, seven complete days reproduced
in memory from P076 are not newly published daily files. Its last incomplete
day must not be aggregated using only the available endpoints.

## Failure diagnosis and spending

P076 issued 120 of its 128 planned requests. Of these, 119 succeeded and were
published, while one produced `HTTP_OR_PAYLOAD_FAILURE`. The root reported
`OWNED_CHILD_FAILED`; the independent watcher verified closure at **14:30:51
PST**, with no forced signal or remote cleanup required. P077's 48-field,
three-day batch was never created or granted.

The failed request is control **SOILW**, weather issue **2022-12-19 00 UTC**,
lead **54 hours**, contributing to target day **2022-12-21**. Its field ID is
`27ade5aea49f5a2489792606b2053b41cc3695f896f2c2f607340087b392700f`.
The exact selected range is bytes **11,185,998–11,282,129**, or **96,132 bytes**.
The journal records its intent at 22:30:46.056768 UTC and failed outcome at
22:30:47.356269 UTC. No usable response headers or body were retained for it.

The stored broad category cannot establish whether the underlying cause was a
connection, HTTP-header, transport or payload problem. **Do not describe it as
a confirmed timeout, HTTP 503, missing object or generation change.** No new
NOAA probe was made during this health check. A bounded safe error-class/stage
record should accompany the future recovery helper; retain the original
generic failure unchanged.

| Current r03 native chain and proposed continuation | Requests | Body bytes charged / bounded | Header bytes charged / bounded |
|---|---:|---:|---:|
| Actual r03, including failed request | 10,360 | 975,013,257 | 2,758,246,400 |
| Included uncertain failed exposure | 1 | 96,132 | 266,240 |
| Proposed exact residual | 57 | 5,254,194 | 15,175,680 |
| Combined after one successful continuation | **10,417** | **980,267,451** | **2,773,422,080** |

The uncertain row is a component of actual r03, not an extra charge to add
again. The unique successful native domain's quote remains **980,171,319
bytes**. The combined charged ceiling exceeds it by the retained 96,132-byte
failed exposure. There will be 10,416 unique fields but 10,417 scoped attempts
if the retry succeeds. These are **this native chain's** counts, not the whole
project's lifetime metadata/native costs. All earlier spending remains bound.

The original r03 authority is single-use and already failed, although its
clock has not expired. Neither restarting it nor treating its unused slots as
a new grant is permitted. Its original HOLD, journal and uncertainty remain.

## Output investigation

The read-only child replayed all **87 accepted component batches** and P076,
freshly decoded all **10,359 retained native messages**, checked original
response/range/generation bindings, journal order, hashes, qualified records,
disjoint actual field IDs, complete daily operators and saved daily outputs.
It took **98.26 seconds**, with zero stderr and zero HTTP. Network, child
creation, credential-file access and file writes were refused in the child.
The parent retained its bounded JSON stdout separately. The older 24,768-field
domain remains inherited from its preserved certificates; this health replay
does not claim to freshly decode that older domain.

Across the **647 reproduced complete days**:

- Precipitation is **0–60.52903 mm**; 500/647 days have zero precipitation.
- Volumetric 0–10 cm soil water is **0.09575–0.331887 m³/m³**.
- There are no nonfinite or negative values, soil water remains in [0,1], and
  every saved `log(1+x)` value agrees with its physical value within 1e-14.
- Summer soil medians are approximately 0.10; wetter-quarter medians are
  larger, for example 0.237 in 2021 Q1 and 0.230 in 2021 Q4.

These are descriptive checks of an unevenly selected historical supplement,
not estimates of the basin's rainfall frequency or evidence of forecast
calibration/skill. Preserve the exact roles, units, fixed grid point, four
disjoint precipitation intervals, four right-endpoint soil snapshots and
physical-scale mean/control arithmetic before transformation.

The residual date-to-field counts are **9 on December 21** and **16 each on
December 22, 23 and 24**. Among the 51 registered origins, only the latest
**2022-12-25** origin follows these missing historical dates; the preceding
origin is December 14. This localizes this interruption, but does not promote
any earlier common bundle through its separate source/history requirements.

## Recommended next implementation, in order

| Stage | Work | Required acceptance |
|---|---|---|
| 1. Seal the spent continuation | Verify r03's exact sources, manifest, all accepted records, P076 journal/payloads, final/watcher closure, r01/r02 chain and absence of any competing worker. Bind the read-only replay and 57-field residual in a fresh immutable handoff outside every old tree. | Exact disjoint partition: 10,240 accepted + 119 partial reusable + 57 missing = 10,416. Preserve all spent requests, including the uncertain attempt. No zero-issuance handoff may be used for r03. |
| 2. Add a small partial-recovery adapter | Reuse the unchanged per-request transport, journal/outcome primitives and numerical decoder. Bind a complete 176-field/11-day union for P076+P077, with 119 immutable cache references and **57 actual acquisitions**. | Do not weaken the standard engine's complete-UTC-day check. Its current batch runner cannot simply execute an incomplete 57-field batch. Never simulate cache reads as HTTP or fabricate a 176-request download ledger. |
| 3. Qualify the new composition offline | Exercise actual retained-data cache reads, a reference complete-day reconstruction, exact cached/new partitions, first/second attempt limits, altered payload/generation/registry refusals, strict calendars, accounting and failure/closure handling. Block network and use bounded synthetic transport for missing fields. | Cached values and merged day arithmetic agree exactly with the qualified decoder; invalid inputs produce no grant; all 57 allowed request identities and body/header caps are bound. Unchanged numerical calculations do not require another full model fit or broad numerical redesign. |
| 4. Admit a fresh finite package | Use new private control/native namespaces, existing measured local route, finite expiry and an independent watcher. Retain r03 and every ancestor. Recheck both filesystems and the full joint logical scope immediately before launch. | A small explicit allocation, provisionally 16 MiB control + 16 MiB new data, must be justified from actual serialized sizes and block padding. Preserve the 70/30 GiB filesystem floors, 320 MiB scratch and 6 GiB joint ceiling. Reuse old native files by verified reference, not duplicate copies. |
| 5. Recover the named failed field first | Grant exactly one second attempt to the 96,132-byte SOILW range, requiring exact HTTP 206, If-Match/generation, length, native identity and physical checks. Record only safe allowlisted failure class/stage information. | A repeat failure stops the package, preserving its new exposure. No implicit retry, substitute URL/generation, additional HEAD/index query or third attempt. Only success enables the other 56 first attempts. |
| 6. Complete the 57-field package | Acquire each remaining exact field once, preferably serially for this small volume. Publish owned raw/qualified files durably and keep cache reuse separate from network accounting. | 57 new successful entities and their source-bound outcomes; reused 119 fields consume no new GET. Complete all 11 days using cached + new fields, never partial-day means. |
| 7. Perform final union acceptance | Merge the 640 accepted daily records with the 11 completed days, independently replay the complete new 10,416-field packet, and join its certificate to the unchanged older 24,768-field certificate. Reconcile unique fields, calendars, duplicate-free provenance, requests, physical/log values, storage and physical process closure. | **651/651 new daily records**, **10,416/10,416 new fields**, whole domain **35,184/35,184**, with the one historical uncertain exposure still disclosed. Technical acceptance remains distinct from scientific input release. |

The minimal adapter is preferable to rerunning P076, restarting the whole
campaign, expanding Hummingbird work or changing any statistical model. It
addresses the actual partial-cache boundary; the existing extraction and daily
calculation are already verified. One local worker is sufficient for about
5 MiB and removes unnecessary parallel-stop complexity. Reuse the prior
performance/remote qualification; no new ten-trial benchmark is needed.

The resource screen observed approximately **70.49 GiB free on `/data`** and
**32.84 GiB on `/home`**. For the provisional small package, the unchanged
floors plus scratch and 16 MiB future growth leave **172,679,168 bytes** on
`/data` and **2,696,077,312 bytes** on `/home` above requirements. This is a
dated planning screen, **not a launch admission**. Price the full chain once;
old allocations already appear in measured free space. The recorded failure
was not a storage-admission refusal.

## ETA and subsequent work

**No automatic completion ETA is active: zero acquisition workers are running.**
The previous 14:30–15:00 PST estimate is superseded by the HOLD. After a new
adapter is implemented, qualified and launched, allow provisionally **10–20
minutes** for the small acquisition, verification and orderly closure, assuming
no further retrieval failure. Implementation/qualification time comes before
that interval; do not present a fixed California clock time until launch.

After technical GEFS closeout, follow the existing
[NLDAS retained-reuse plan](nldas_retained_reuse_plan_20261212.md),
[physical-input requirements](physical_input_readiness_execution_20261210.md)
and [gauge verification plan](verification_gauge_preparation_plan_20261210.md):

1. Complete/qualify the conditional NLDAS prefix (331 residual months, 10,074
   dates, 993 scoped requests) and full UTC gauge training history. Keep
   verification outcomes separate from training inputs and carry old spending.
2. Resolve historical edition/publication and river-product correspondence
   requirements before scientific promotion. A targeted provider-email search
   in this health check found no newer matching response beyond the already
   assessed NASA reply; it closes no new scientific gate.
3. Verify the first real common bundle against all nine no-fit model mappings,
   then boundary/seasonal/all-origin checks for the 51-origin release. Freeze
   compact outputs and the calibration protocol before separately approved
   model fits. This health check changes no article or fit.

Reproduce the offline health check from the repository root, redirecting stdout
to a **new** report path and preserving older reports:

```sh
timeout --kill-after=5s 420s env PYTHONDONTWRITEBYTECODE=1 \
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /home/jaguir26/python39/bin/python3 -B \
  docs/model_audit/gefs_native_closeout_health_20261213_reproduce.py
```

The script limits address space to 2 GiB, CPU to 300/330 seconds, file output
to 1 MiB and descriptors to 128. Reproduction capture time and source path may
differ; compare bound input identities, numerical results and exact request
partition rather than requiring a new timestamped report to have the old hash.
