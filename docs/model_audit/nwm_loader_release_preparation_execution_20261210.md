# NWM loader enforcement and first-bundle preparation: execution

December 10, 2026, Pacific. Baseline main:
`bbaaac49865191f787fec45dded9391aeddc9db2` (PR #46).
This implements the [final staged plan](nwm_loader_release_preparation_plan_20261210.md)
and retains the [previous version audit](nwm_version_bundle_preparation_execution_20261210.md).

## Software and source decisions

The new [v2 loader](qualified_origin_inputs_v2_20261210.md) adds version-specific
geographic, native-source and retrospective/forecast correspondence checks to
the current eleven-profile NLDAS/GEFS input route. It preserves loader v1 and
the shared preparation/model algorithms. It does not re-label a v2 manifest
as v1 or globally replace a loader function. Real v2 mapping revalidates through
v2 before calling the nine unchanged model adapters.

The checks bind accepted decisions to actual history/forecast asset identities,
component definitions, native version/field/dataset, study gauge, information
deadline, target dates and issue/valid/lead support. They compare the selected
physical NWM arrays with independently recorded hashes and verify embedded
selector metadata. All accepted source decisions and their evidence are
rechecked after loading. A source HOLD occurs before NWM metadata or physical
asset access.

A shared historical file can serve multiple cutoffs: component identities and
definitions remain exact, while a cutoff selects a permitted temporal subset.
Only that consumed historical prefix enters its independent physical-array
hash. The small fictional two-origin check exercises this reuse without copying
the historical file or accepting a real source. Other future source recipes
need their own explicit profile contract rather than silently omitting sources.

The [targeted evidence package](nwm_targeted_evidence_packet_20261210.md)
distinguishes direct native observations, documentary continuity and unresolved
v2.0 gauge association. A provider-supported cohort record can cover multiple
cutoffs; 49 additional parent headers are not an arbitrary release condition.
The separately reviewed June 2, 2022 boundary pilot has exactly one HEAD and
one generation/ETag-bound 64 KiB GET, without a retry or full-file fallback.
It reads root attributes, not feature arrays. Its scope is one native parent,
not the complete network, historical publication or an accepted source.

## Acquisition and storage assessment

The [incremental price model](first_qualified_bundle_pricing_20261210.md)
keeps four quantities distinct: spent ledger charges, prospective response
limits, empirical planning scenarios and unknown costs. The earlier 31-member
GEFS quote does not price the present mean/control route. No speculative cache
credit or unknown-as-zero estimate is used.

The first origin retains 10,250 state dates. The gauge training calendar has
10,249 complete days through January 22, 2021; full day T is unavailable at
the agreed 23:59 UTC deadline. The older weather prefix still has 333 scheduled
NLDAS month units and 10,130 targets. The recent GEFS segment has 120 targets,
960 mean/control parents and 1,920 selected fields before qualified reuse.

The inherited NLDAS proposal remains 999 attempts with 49,102,848 body bytes
and 16,367,616 header bytes. Gauge scenarios based on observed formats range
substantially with measurement cadence and pagination; they are estimates,
not limits. Complete shared-history acquisition and peak storage remain
unpriced where evidence is absent. The old 40 GiB storage obligation is
preserved, and this stage acquires no full history.

## Reproducibility, limits and review

The offline execution and the scientific boundary probe have separate
source-bound authorities. The offline runner permits zero scientific requests;
the boundary authority alone permits its two requests. Both retain the frozen
resource guard, existing storage/free-space obligations and December 11 noon
Pacific expiry. The new evidence/control subdirectories each have a 512 KiB
cap, without increasing the inherited allocation. The boundary retains at
most 256 KiB beneath the existing NWM packet.

The offline R child is limited to 180 seconds, 2 GiB address space and 128 KiB
per file. Its two files plus separate success/failure closeouts are admitted
before launch, and a complete child/closeout time window must remain. A failed
stage records HOLD and partial evidence; single-use markers prevent automatic
repetition. An external kill still needs a separate assessment. The scientific
pilot uses its own 120-second request window and 20-second cleanup allowance.

The existing collector, waiter and finite observer continue unchanged. Their
durable status records supersede dated progress here. No new watcher, provider
message, model refit or article modification is included in this stage.

## Actual execution and independent verification

The offline execution completed successfully at **21:38 Pacific on December 10**.
The R child exited normally in **4.686 seconds**, with peak child RSS
**79,171,584 bytes**. It mapped all nine models using the nonconstant 48-state
fixture, preserved the RNG and refused all 51 real-source canaries before
native-selector metadata or physical access. Accepted real origins, real
mappings and fits remain zero. A separate readback verified the authority's
18 source and 14 input identities and the actual fixture result.

The final affected checks passed **92 Python tests** and **165 R expectations
across 21 blocks** (120 new v2 expectations and 45 compatibility expectations).
There were no failures, errors or skips; the R checks also had no warnings.
Superseded intermediate test counts are not added. The R summary honestly
leaves elapsed time uncollected; the independently measured actual child time
above is a different quantity. The Python suite completed in 6.95 seconds.

The separately admitted boundary pilot completed at **21:40 Pacific** using
exactly **two attempts, 65,536 response-body bytes and 1,564 header bytes**, with
zero uncertain bytes. It captured **NWM v2.1**, code `v5.2.0-beta2`, member 1,
initialization June 2, 2022 at 12 UTC and validity June 3 at 00 UTC. Peak RSS
was 167,366,656 bytes. The native parent generation was
`1654195177685389`, with a 14,212,876-byte full object; only the first 64 KiB
was requested. The ledger settled and independently replayed.

The independent reader used the frozen cached-block implementation, parsed the
retained HEAD/206 headers and decoded root attributes from the retained prefix.
It did not import the capture producer, repeat a request or read feature arrays.
This confirms a third directly inspected origin. The previous proposal and
contract remain unchanged at their earlier two-observation snapshot; a new
supplement holds three observations and 48 origins without direct native-version
observations. Cohort evidence may cover those origins without inspecting each
one separately.

The new v2.1 parent and earlier v2.2 parent both report `v5.2.0-beta2`. Their
compiled-code string cannot substitute for the native NWM-version declaration.
This boundary observation is consistent with the announced reversion, but it
does not certify every production cycle, static-network patch or publication
history. Scientific input acceptance remains held.

The pricing readback independently verified calendar and cost arithmetic,
19 bound small references, the selected seven expense groups, zero reuse credit
and null whole-bundle totals. Neither the price model nor its actual readback
rescanned large ledgers or read numerical source arrays.

Runtime paths below are relative to
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/source_evidence_resolution_20261210_r01/`.

| Output | Bytes | SHA-256 |
|---|---:|---|
| `control/nwm_loader_release_r01/execution.r01.json` | 2,829 | `fdcd5fd91c4c42c9710c68511f9997b47b1fb8ab113e0ff05a67aefa83ea8c4a` |
| `control/nwm_loader_release_r01/loader_fixture.r01.json` | 24,307 | `c44a6d5aa84314a3e111d4870341b946964c6c0233f7e394f4aaee076a589bf6` |
| `evidence/nwm_loader_r01/targeted_evidence_packet.r01.json` | 21,950 | `d92a2d31e5066a1f06d506982ae226e7f0eb62b8b6cca68bbf875f4e2896ee11` |
| `evidence/nwm_loader_r01/first_bundle_pricing.r01.json` | 33,302 | `02980ca71faefa3fc72dbe9e708e7b96cf296caf61814f61a8d0b908cc94be4a` |
| `nwm/boundary_r01/receipt.json` | 7,527 | `70f533dc5172e78cdc6fd8636678d4146fd24cbae527bb8820898f29b73d7ab5` |

Independent reports are `control/nwm_loader_release_r01/loader_fixture.independent_readback.r01.json`
(SHA-256 `d1f8da2db468c2cd6fa030defee205c46d6c0fbe2acabaaaa742b5c7f4ddcffd`),
`control/nwm_loader_release_r01/boundary_header.independent_readback.r01.json`
(`3d68d2472fc1fa01e2eb538e4c281953b52199186a5195acf27fcef00694c743`)
and `evidence/nwm_loader_r01/first_bundle_pricing.independent_readback.r01.json`
(`25ad8c1ff00d9773a1ad8354e16159027d8a04c6a8537171a41ec1003c1f12e6`).

`scripts/execute_nwm_loader_preparation.py plan` produces a read-only authority
proposal. Its `execute` mode and `capture_nwm_boundary_header.py` require their
separate frozen authorities and fresh outputs; completed authorities are not
reproduction commands to repeat. The verification receipt records the exact
test commands and source identities so temporary unit checks can be rerun
without repeating acquisition. Retain this execution worktree because the
authorities bind its exact source paths.

## Remaining work

The implemented software and scoped boundary evidence are ready for the next
preparation stage. Target-specific v2.0 gauge correspondence and the complete
source union's historical edition/publication evidence still need resolution.
Full-history response, retry, retention and scratch limits need component-wise
pricing and resource admission; the current empirical scenarios are not those
limits. No accepted real manifest is emitted here.

After these requirements pass, materialize and independently verify one real
origin, use the v2 entry point for its nine no-fit mappings, and expand through
version/boundary and seasonal cases to all 51 origins. Later calibration and
named full-data fitting approval remain separate. The older GEFS member-index
inventory continues under its existing controller; its terminal reconciliation
and already authorized small metadata follow-on depend on actual settlement.

## Preservation and integration

Pre-merge verification checked all **50 protected objects** (394,047,041 bytes),
including the six user-owned files. The article remains clean at
`b4a0b1f073dfb8658160ca4d98b8d29644b5c701`. No earlier source, authority, fit or
result was overwritten. Frozen executed code and inputs still match their
admitted identities.

The retained `control/nwm_loader_release_r01/verification.premerge.r01.json`
is 30,278 bytes, SHA-256
`4b3a5587738bc5857be0ebd59303f933d9e23f7132afe6e90c8b56f1a10c6b61`.
It binds the Python test sources, literal retained R test summary, independent
readbacks, source/input identities and preservation checks. The native-version
supplement is `evidence/nwm_loader_r01/native_version_observations.r01.json`,
1,458 bytes, SHA-256
`a0cb38df80eb4bd6ea9be0acc7090cdea1ac9618da59995efa799a2cb16cbe25`.

Integration uses the isolated branch, expected-head pull-request merge and
safe fast-forward of the main checkout. A separate runtime integration receipt
records the actual merge commit, main/remote agreement, source bindings,
post-merge preservation and live-job snapshot. No frozen authority is renewed
by merging its source files.
