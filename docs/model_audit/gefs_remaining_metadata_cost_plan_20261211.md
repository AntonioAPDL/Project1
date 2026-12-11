# Remaining GEFS metadata: cost and next-stage decisions

This document completes the costing stage of the
[role-compatibility recovery plan](gefs_role_compatibility_recovery_plan_20261211.md).
The [execution record](gefs_role_compatibility_recovery_execution_20261211.md)
is the authority for actual sample results. This is a prospective larger-stage
design, not a new execution grant, download controller or scientific release.
The active finite recovery must finish or close with a recorded HOLD before
another producer is considered.

**Current decision:** the nine-parent recovery sample is complete and audited.
The first packet has 951 parents / 1,886 queries remaining. Actual resource
check timing projects about 24.8 hours under unchanged accounting, so qualify
an equivalent efficiency improvement and a new bounded accounting handoff
before launching that continuation. Full-study inputs are not yet accepted.

## Exact scope and retained evidence

The immutable `rolling_gefs_metadata/plan.r03.json` contains **960 parents**.
Its identity is 602,568 bytes, SHA-256
`3c9237d60e871f696900dd4d3a1c1c607188f9490c484987bdedbe476c54bd03`.
The original pilot and selected next eight cover **nine parents**. Completion
of that sample leaves the following preparation work; these are metadata
parents, not model fits, complete input bundles or independent forecast origins.
These 960 are the current bounded first packet, not the entire study's weather
dependency inventory. The unchanged scope certificate separately enumerates
6,568 historical and 11,424 future parents (17,592 in their union). Completion
of the first packet would not establish completion of that wider inventory;
later counts must account for the overlap and actual retained evidence.
Existing 51-origin numerical candidates remain retained evidence, not an
instruction to fetch those future fields again. A later manifest must resolve
which wider dependencies still need metadata or native retrieval.

| Remaining task mode | Parents | HEADs | Index GETs | Capture guard callbacks |
|---|---:|---:|---:|---:|
| Parent and index missing | 939 | 939 | 939 | 3,756 |
| Parent missing; index retained | 8 | 8 | 0 | 16 |
| Both retained | 4 | 0 | 0 | 4 |
| Total | **951** | **947** | **939** | **3,776** |

One phase adds three initialization/receipt callbacks: **3,779 callbacks**
before separate ownership, admission and coordinator overhead. More waves add
three phase callbacks per additional wave, plus their own startup/replay costs.
This follows the unchanged capture formula
`1 + parent_missing + 2 * index_missing` per parent. A retained index is reused
by identity; its missing parent size is not guessed. Retained scientific
fields still undergo the same role, time, layer and range checks.

Exactly **1,886 further first-pass queries** are needed after a clean sample.
The original plan's 1,896 requests would then reconcile as **10 spent + 1,886
remaining**. These are required first-pass counts, not a retry allowance.
There is no spare request capacity under that 1,896-attempt total if all
remaining queries are needed. An additional failure cannot justify an
automatic retry; retain its costs, stop and review the remaining exact scope.
The larger-stage lifetime ledger must incorporate every historical attempt and
refuse any exhausted exact method/URL. It must also preserve the disjoint
individual-member failure without requesting it again.

## Runtime and storage decisions

Use the actual new qualification and completed service sample, rather than a
bandwidth estimate, to price the larger stage. The offline qualification calls
the real resource and ownership guards but uses local response fixtures. Its
fixture wall time includes guard work and small local-transport overhead; it
does not measure network latency, isolate each guard or prove linear scaling.
For an explicitly conditional engineering projection, multiply its average
fixture time per callback by 3,779. Compare this with observed real-phase wall
time, response timestamps, and saved artifact sizes. Publish the assumptions
and distinguish measured time from extrapolation.

The earlier actual r03 qualification took 536.95 fixture seconds for 23 guard
callbacks, before setup and final control publication. That historical ratio
alone projects about **24.5 hours** of callback-associated work for one
951-parent phase. It is a warning that an unchanged two-hour execution grant
cannot be reused, not a promised completion time. Replace or corroborate this
projection with the new source-bound sample below.

At the original per-index maximum of 131,072 bytes, 939 index GETs could require
**123,076,608 body bytes** (117.38 MiB), before ledger, parent, receipt and
allocation overhead. This worst-case body exposure exceeds the current **24
MiB retained-metadata cap**, although actual observed indices are much smaller.
Do not equate observed mean payload size with a safe upper bound. Model the
response, retained and scratch constraints separately, count prior occupancy,
and reserve incoming exposure before a request. At 1,886 responses and the
existing 16,384-byte header limit, the corresponding header maximum is
**30,900,224 bytes** (29.47 MiB), before inherited charges.

The next stage should therefore first qualify a more efficient implementation
of repeated resource accounting. Preserve all budget decisions, physical file
and source identities, writer ownership, free-space reserves and charges.
Investigate immutable closed-evidence summaries and bounded owned-writer
growth accounting, with fresh physical checks at admission and documented
checkpoints. Accept an optimization only after an independent equivalence
review, adversarial growth/writer/changed-source cases and an isolated actual
512 MiB benchmark. The present successful parser correction must not be mixed
with an unqualified shortcut to the resource guards.

Choose wave size and the overall execution schedule only after that benchmark,
respecting the frozen **7,200-second per-wave ceiling**. Test a
small representative wave with missing-both, retained-index and fully-retained
modes. Estimate complete wall time including full historical replay, guard
frequency, control publication, network time, service HOLD/review and terminal cleanup;
reserve enough time to publish a bounded HOLD. If resource accounting cannot
be optimized equivalently, use a longer prospective overall schedule of
separately bounded waves, each preserving that per-wave ceiling, the unchanged
checks and a defensible measured ETA. Any later ceiling revision would require
an explicit new prospective authority. Never reset a spent allowance
or silently extend the old authority's clocks.

## Prospective namespace and authority boundary

The existing frozen retirement policy permits ledgers only in the original
pilot and next-eight inventory namespaces. After the current sample closes,
both are spent. A third ledger or restart inside that policy would be refused.
Consequently, the 951-parent continuation needs a new explicitly bounded
namespace and accounting bridge. Bind the old closed certificate, original
HOLD, cache-derived assessment, successful sample receipts, exact ledgers,
producer sources and total spending as immutable historical inputs. Do not
rewrite the old retirement document to pretend it authorized the new output.

The new manifest must enumerate the remaining exact method/URL domain,
retained payload identities, inherited lifetime counts, caps, reserve math,
source hashes, phase membership, owner/kernel limits and finite review/expiry.
Give each phase a single-use output and deterministic durable intent. Qualify
the exact composed entrypoint offline before any service request. Refuse
already completed pilot/sample requests before guard/event/network effects.
Keep the strict role adapter as the entrypoint to scientific field validation;
the frozen worker alone still contains the original incompatible role check.

The current **4 p.m. review / 6 p.m. resource expiry on December 11** do not
authorize overnight work or a bulk restart. This recovery launches only its
registered eight missing requests after its local qualification. A new larger
packet must satisfy its own prospective limits and applicable authorization.

## Scientific completion after metadata

Metadata success establishes exact current object selection and byte ranges.
It does not establish historical publication availability, a physically
representative spatial definition, numerical edition equivalence or complete
daily values. Keep those decisions independent. After all metadata is checked,
price and qualify any native range acquisition separately; do not download
whole parent objects merely because their HEAD sizes are known.

Before a common bundle can be accepted, independently verify the chosen
spatial definition across early/later grids, historical weather source/version
and publication evidence, units/depths/accumulation operators, UTC daily
aggregation, all required issue/target/member coverage, gauge alignment and
the matching NWM/GloFAS sources. Keep raw evidence and compact derived daily
tables separate, with immutable provenance and explicit unresolved statuses.
The same accepted bundle must feed all Gaussian and quantile variants. Model
calibration and any full-data replacement run remain later, separate stages;
this document authorizes neither fitting nor article-result substitution.

## Reproduce the remaining task counts without requests

Run from the project server. This only reads the bound JSON and prints counts;
it neither imports a controller nor creates runtime files.

```sh
python3 - <<'PY'
from pathlib import Path
from collections import Counter
import hashlib, json
base = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
control = base / 'gefs_service_retry_20261211_r01/monitor/required_metadata_role_r01'
packet = json.loads((control / 'plan.json').read_text())
ref = packet['metadata_plan']
raw = Path(ref['path']).read_bytes()
assert len(raw) == ref['bytes']
assert hashlib.sha256(raw).hexdigest() == ref['sha256']
tasks = json.loads(raw)['tasks']
pilot = json.loads((control / 'cached_pilot.parent.json').read_text())
done = {pilot['source_key']}
receipt = json.loads((Path(packet['output_roots']['inventory']) / 'receipt.json').read_text())
assert receipt['status'] == 'phase_complete' and receipt['error'] is None
done.update(receipt['parent_results'])
assert len(tasks) == 960 and len(done) == 9
assert len({x['task']['source_key'] for x in tasks}) == len(tasks)
assert done == {x['task']['source_key'] for x in tasks[:9]}
modes = Counter((x['parent'] is None, x['index_payload'] is None)
                for x in tasks if x['task']['source_key'] not in done)
heads = sum(n * p for (p, i), n in modes.items())
gets = sum(n * i for (p, i), n in modes.items())
guards = 3 + sum(n * (1 + p + 2 * i) for (p, i), n in modes.items())
print(json.dumps(dict(remaining_parents=sum(modes.values()), heads=heads,
                     index_GETs=gets, first_pass_queries=heads+gets,
                     modeled_single_phase_guard_callbacks=guards), indent=2))
PY
```

## Actual sample basis and final decision

The new source-bound actual 512 MiB qualification passed. Its 20,009-byte
`qualification.inventory.json` has SHA-256
`d53003bdc2a94cf8a5136b941c34018bae3688cc97d8c4eb80b6afff0df2e0fe`.
It measured **544.01 fixture seconds / 23 actual guard callbacks**, with
**592.57 seconds** for setup plus fixture, zero real HTTP, and the complete
original ancestry/prior accounting. The conditional one-phase extrapolation
is **24.83 hours** (`544.0056957006454 / 23 * 3779 / 3600`), before separate
startup, admission, control-publication and real-service time. This corroborates
the earlier timing warning. It remains an extrapolation, not a measured bulk
run or a defensible linear upper bound.

The actual next-eight inventory completed successfully. Its 8,812-byte
receipt has SHA-256
`6f0777503199b8432d4c79484ec968c888813cc6c558e8c9ec2938a840542e3d`.
The final coordinator receipt is 5,405 bytes, SHA-256
`a1fe4890ea43e2e0cec0da192bff639de643e2d4d809ec9bd7249fd82ae330e9`,
with status `CACHED_PILOT_AND_REMAINING_SAMPLE_FINISHED` at **1:20:43 p.m.
Pacific**. Its independent observer recorded exit 0 at **1:20:59 p.m.**.

| Measured sample component | Actual result |
|---|---:|
| Requalified pilot / remaining sample | 1 / 8 parents |
| New / cumulative actual requests | 8 / 10 |
| New body / headers | 20,824 / 3,184 bytes |
| Cumulative body / headers | 26,033 / 3,980 bytes |
| All new responses / unsettled / uncertain charges | HTTP 200 / 0 / 0 |
| Actual inventory launch to pre-publication receipt timestamp | 607.02 seconds |
| Sum of eight request-to-settlement intervals | 21.89 seconds |
| New index payloads | 4 files; 5,205–5,207 bytes each |
| New inventory logical / allocated storage | 107,888 / 143,360 bytes |
| Native selected / already cached, over nine parents | 1,720,915 / 752,759 bytes |
| Native downloaded by this packet | 0 bytes |

The request intervals include parser, charging and durability overhead;
publication follows the receipt's timestamp. The inventory's storage includes
its retained 32,768-byte cleanup reserve, 23,860 bytes in eight parent records,
20,824 index bytes, a 21,064-byte ledger, an 8,812-byte receipt and progress.
Observed index sizes do not bound unqueried parents or other source editions.

For scale only, extending the observed **5,206-byte** new-index mean to 939
missing indices gives **4,888,434 further body bytes**. Extending the observed
398 header bytes and 2,633 ledger bytes per request to 1,886 queries gives
**750,628 header bytes / 4,965,838 ledger bytes**. These are empirical component
projections, not total-storage admission proofs or hard upper bounds. Parent
records, phase receipts/reserves, plans, allocation rounding, inherited
occupancy and the unrepresented HEAD-only mode must be priced separately.
Every future request still needs bounded incoming exposure and a fresh
free-space/resource check. The actual sample demonstrates that transport
volume is small relative to the repeated full-check runtime.

**Decision:** this finite correction and sample are complete; no process from
this packet remains running and no model or manuscript result changed. Proceed
next with a pure remaining-task/cost manifest and qualified efficient accounting
plus the prospective namespace handoff described above. Preserve all current
caps and spent counters; then choose bounded waves from measured end-to-end
timings. Do not immediately launch 951 parents under the spent sample authority
or the expiring December 11 window. Continue scientific source qualification
independently; metadata completion alone cannot promote the common bundle.
