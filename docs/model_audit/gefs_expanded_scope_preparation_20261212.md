# Expanded GEFS scope: offline preparation and exact missing requests

This implementation follows the completed first historical packet and the
[expansion scope review](gefs_expansion_scope_review_20261212.md). Its purpose is
to establish the remaining request domain before a separate bounded metadata
collection. It issues no requests and does not adopt a scientific input source.
The article, current model fits, old HOLD receipts and old allowances are
preserved.

## Calendar and reuse decision

The normalized task schema records issue date, 00 UTC cycle, mean/control role,
six-hour endpoint, exact object URL and the distinct future/history consumers.
The future manifest is checked against a freshly constructed 51-origin calendar;
its index-URL digests, the historical calendar and their union must reproduce
the immutable required-scope certificate. Source keys are deduplicated before
work is assigned. A source may serve several consumers without being downloaded
or stored again.

| Set | Parents | Fields | Daily source summaries |
|---|---:|---:|---:|
| Retained future forecasts | 11,424 | 22,848 | 1,428 |
| Full rolling history | 6,568 | 13,136 | 821 |
| Future/history overlap | 400 | 800 | 50 |
| Complete union | **17,592** | **35,184** | **2,199** |
| Completed first historical packet | 960 | 1,920 | 120 |
| Remaining historical domain | **5,208** | **10,416** | **651** |

The first historical packet is disjoint from the future parent set. The residual
historical dates span 25 January 2021 through 25 December 2022, after removing
50 later dates whose exact source definitions are already represented in the
future collection. The 651 dates fall in 24 calendar-month groups. This does
not establish that all scientific common bundles are ready: accepted common
bundles remain **0/51**, pending their independent source and reader gates.
The existing future numerical composition proof and first-packet closeout are
inherited by identity; this step does not claim to decode all retained future
GRIB messages again.

## What the actual offline audit established

The offline implementation checked the retained object catalogue, 1,008 older
index-binding receipts, three original native-point provenance tables, and
105,464 unique exact filesystem locators across eight declared cache layouts.
No residual parent generation, index payload or native candidate was found in
those declared stores. The completed current packet and future calendar were
also excluded by their exact URL sets. Unexpected cache evidence causes HOLD;
it is never ignored as permission for a repeated request.

Every proposed residual HEAD and index GET has **zero prior attempts** after
replaying the complete declared ancestry. Thus the actual proposal is:

| Proposed metadata work | Count |
|---|---:|
| Parent HEAD requests | 5,208 |
| Index GET requests | 5,208 |
| Total exact missing metadata requests | **10,416** |
| Prospective requests with a prior attempt | **0** |
| Observed residual exact native range attempts | **0** |
| Qualified residual metadata reuse | **0** |

The 10,416-request result is obtained from the qualified partition, rather than
assuming two requests per uncovered parent at the outset. Native extraction
request counts and bytes remain **unknown**, not zero, until the literal indexes
provide exact offsets and a further range/cache partition passes.

## Lifetime ancestry and schema compatibility

The qualified frozen parser replays the 15 original closed ledger identities,
deduplicating copied prefixes while retaining repeated independent attempts.
The old prefix and complete **214,217-attempt** projection must reproduce their
original counts and streamed SHA-256 digest. Ten closed scoped metadata ledgers
are then accounted for, together with the separately authorized final-origin
supplement and the two newly closed native stages. The full resulting ancestry
contains **216,932 attempts / 214,829 distinct method/URL/range keys**. Its exact
counts digest is recorded in the scope JSON.

The new native producer uses `start` and `end` fields. The older parser expects
`byte_start` and `byte_end`; applying it unchanged to the new events would erase
the exact range identity. A small explicit parser therefore checks the new
ledger's GET/HTTP 206/Content-Range/body-length/settlement chain and preserves
its true range keys. The old source parser and old ledgers are unchanged.
The separately authorized 72-request final-origin supplement is included once;
its existing retry history is retained. Global unresolved legacy requests remain
visible, even when outside the proposed domain. Any proposed residual request
with an earlier attempt would require a separate recovery/settlement review.

## Fixed pilot and continuation

The four pilot dates were chosen from the calendar without examining new values:
25–26 January 2021, 1 July 2021 and 25 December 2022. They cover the beginning,
a summer date and the terminal boundary. They require 32 parent tasks and at
most 64 HEAD/index requests, followed by independent literal-index and generation
checks. They are a technical scope and compatibility pilot, not a demonstration
of heavy-precipitation forecast skill.

After actual pilot closure and fresh resource admission, the exact complement
is **5,176 parents / 10,352 metadata requests** in calendar-month groups. A
separate controller may consume the proposal, but must freeze its own source,
exact authorized queries, storage/body/header bounds, process limits, wall/CPU
budget, live reserve admission and closeout requirements. The current native
namespace and its old 320 MiB allowance are not extended by this proposal.
No retries, unlimited continuation, native downloads or model fitting are
implicitly authorized by successful metadata collection.

## Reproduction and artifacts

Run the offline producer once against a new empty output directory:

```sh
python3 -B scripts/prepare_gefs_expanded_scope.py --output /absolute/new/empty/scope
python3 -m unittest discover -s tests/python -p test_prepare_gefs_expanded_scope.py -v
```

The actual immutable runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_expanded_preparation_20261212_r01/scope/`.
It contains compact `scope.json`, `metadata_plan.json` and `summary.json`. The
first two total 8,493,925 logical bytes. The scope binds 52 consumed references,
the original ledgers, source identities, reproduction digests and retained-cache
checks. The plan contains exact normalized task rows, nullable qualified
parent/index evidence, first-attempt counts and states, fixed pilot indices and
monthly continuation indices. Its metadata-plan SHA-256 is
`3bf467ef3688cb54e43b4b188d48fbde61b75eba9f739755bbf05e3b421ce829`.

**26 focused tests passed**. They cover independent calendar/day counts,
normalization and missing-task failures, exact monthly/pilot complements,
new and old ledger schemas, failed/uncertain/pending requests, range/body/status
mismatches, prior-attempt recovery flags, generation requirements for index reuse,
cache-candidate preservation, duplicate JSON keys, changed evidence and immutable
output. The actual source-bound full offline execution separately passed. The
producer has no transport, scientific adoption or fitting interface.
