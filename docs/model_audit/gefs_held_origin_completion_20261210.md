# GEFS December 25 origin: finite supplemental completion

Date: 2026-12-10. This implements package D of the
[physical input-readiness plan](physical_correspondence_and_input_readiness_plan_20261210.md).
It prepares a numerical candidate; source eligibility and model fitting remain
separate decisions. It does not restart or modify the closed forecast collector.

## Exact offline diagnosis

The closed campaign contains 50 complete forecast origins and a partial
2022-12-25 origin, using the previous day's 00 UTC GEFS issue. The offline check
examined every parent index, complete-parent record and exact selected field
across the retained cache roots. It verified the source-object metadata and
native range identities through the existing cache validators.

| Quantity | Verified scope |
|---|---:|
| Required mean/control parents for this origin | 224 |
| Already retained exact indexes | 224 |
| Reusable complete parent records | 188 |
| Reusable native variable fields | 376 |
| Incomplete parents | 36 |
| Missing native variable fields | 72 |
| Exact missing native response bodies | 6,867,267 bytes |
| Supplemental maximum GETs | 72, one for each exact missing field |

The missing parents are the control forecasts at f504, f510, …, f714. Both
precipitation and soil fields are missing for each. The single originally
exhausted soil request is therefore only one part of the incomplete origin.
The f720 control parent is already retained.

The original campaign's ledger remains 30,397 attempts and 2,217,773,305 charged
body bytes, with no uncertainty. Its SHA-256 remains
`7acdd60ff4c5f097517b5ad937ad9bf064d9afc49f48cef8b99717e31bede0e5`.
The supplemental report binds the closed receipt, manifest, catalogue, exact
tasks and index-selected ranges. It references the original ledger rather than
copying it or starting its counters over.

## Supplemental authority and resource allocation

The new runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/physical_input_readiness_20261210_r01/gefs`.
Its allocation is 24 MiB within the separately authorized 32 MiB preparation
package. The original four-root 64 MiB limit is preserved; combined ancillary
allocation is 96 MiB. The existing candidate and physical free-space limits
still apply. The full unspent old allocation is reserved by the shared guard.

Execution requires a separately saved, root-reviewed exact authority. It binds
the complete dependency set and inventory, allows 72 new GETs and at most one
new attempt per exact native range, and explicitly identifies the one original
two-attempt request receiving a single supplemental attempt. This makes its
possible third composite attempt explicit. The other 71 missing fields had no
recorded previous GET. No old allowance, stop, clock or ledger is reset.

The supplemental deadline is **2026-12-10 23:00 UTC / 15:00 Pacific**, earlier
than the wider preparation-package deadline. There are no automatic retries or
process restarts. The old collector stays closed. The new process uses the same
nonblocking packet lock as metadata preparation, so the two do not issue new
requests concurrently. Resource checks run before admission and throughout
retention. Shared lock contention before starting causes no network activity.

The inherited transport ledger charges **response-body bytes and durable GET
attempts**. It does not measure raw HTTP-header bytes. Neither the body cap nor
the composite body count should be described as total network traffic. Local
receipt and ledger files count toward retained storage independently.

## Exact acquisition and completion checks

The [supplemental script](../../scripts/complete_gefs_held_origin.py) reuses the
qualified exact mean/control transport without changing its numerical reader.
It permits native field ranges selected from already retained indexes, using
the inventoried ETag, original modification time, full parent size and exact
Content-Range. Index retrieval, full-parent retrieval, alternate URLs, redirected
responses and an automatic fallback are forbidden. Communication retries are
explicitly disabled.

Before every missing field, the script rechecks the authority, exact source
closure, immutable original ledger and deadline. A request is recorded durably
before opening the connection. Body failures preserve observed and uncertain
charges. Any failure stops the supplemental acquisition; it does not silently
continue to a different specification or retry through a new allowance.

Complete retained parent records remain in place. New records are written only
for the 36 formerly incomplete parents. The final candidate references all 224
parent records, decodes and verifies all 448 fields, and produces 28 daily rows
through the unchanged qualified arithmetic. A separate rational calculation
checks all 56 physical means directly from native values, using the 30:1
provider-mean/control combination and the appropriate sum or mean over the four
six-hour endpoints. Dates, native leads, duplicates and missing fields are
checked. Conditional representation bounds retain their existing interpretation.

The completed supplement has composite campaign counts of **30,469 attempts**
and **2,224,640,572 charged body bytes**. Independent replay reproduced these
values from the two durable ledgers, rather than inferring success from the
planned request count.

The new completion schema is a **composite numerical proof**. It does not claim
qualification of a current common-input reader release, reconstruct member
paths, prove actual participation of all members, establish publication timing,
adopt a source, change the article or launch a model fit. Its final eligibility
remains unresolved until the separate source/readiness criteria pass.

## Reproduction and verification

The offline inventory was executed successfully before HTTP authority was
requested. The targeted tests cover all 72 missing fields, exact allowlists,
one-attempt and total caps, expiration, changed dependency closure and the
independent daily oracle. Actual qualified transport is exercised with fake
HTTP 503 and partial-body responses: exactly one GET is opened, charges settle,
no retry occurs and the protected old ledger remains unchanged.

At implementation review, **24 supplemental tests and 24 NLDAS assessment tests
passed**, alongside **104 existing exact-transport and continuation tests**.
These tests make no real HTTP requests.

```sh
python3 -m pytest -q tests/python/test_complete_gefs_held_origin.py
python3 scripts/complete_gefs_held_origin.py inventory
python3 scripts/complete_gefs_held_origin.py prepare
python3 scripts/complete_gefs_held_origin.py propose-authority
```

`prepare` writes only the admitted offline inventory. `propose-authority` emits
the exact proposed authority for root review; it does not save or execute it.
After review, the coordinator saves the authority within the admitted GEFS
packet using the shared resource writer. Only then may it run:

```sh
python3 scripts/complete_gefs_held_origin.py run \
  --authority /absolute/path/to/gefs/execution.authorization.json
```

The persistent `run.started.json` makes this a single execution. After a stop or
failure, preserve all evidence and assess its receipt; do not relaunch the same
supplement. Successful output consists of `completion.json`, `daily_means.csv`,
`run.receipt.json`, the additional request ledger, 36 new parent records and
native-response caches. The completion references the unchanged original
records rather than duplicating them. The coordinator records actual launch,
costs, outcome and remaining source holds in its combined execution report.

## Actual completion and independent verification

The single supplemental execution completed at **2026-12-10 21:38:11 UTC /
13:38:11 Pacific**. All 36 formerly incomplete parents and all 72 missing fields
were recovered with exactly 72 GETs, 6,867,267 observed response-body bytes, no
index GETs and zero uncertain body bytes. The worker exited normally, and the
old ledger identity remained unchanged. Its successful `completion.json` is
76,338 bytes with SHA-256
`e27f44b6e05e39e500c7cff53a1c280b8472b2796fb10832e645857b6de2199a`.
The additional ledger is 91,656 bytes with SHA-256
`c96bc62d3c6f308da86810c466c304d20fa1e00f98c21a2a54fd89c5dbaf412f`.

The separate [read-only composition verifier](../../scripts/verify_gefs_forecast_composition.py)
subsequently passed. It replays both durable ledgers, checks all additional exact
request identities, verifies the immutable parent-record field fingerprints and
compares the last origin against the inherited terminal proof:

| Independent scientific scope | Fields |
|---|---:|
| Previously replayed native fields, including the partial final origin | 22,776 |
| Complete final-origin fields | 448 |
| Final-origin fields already included in the earlier replay | 376 |
| Additional final-origin fields | 72 |
| Unique fields over the complete registered 51-origin calendar | **22,848** |

Adding 448 to the earlier 22,776 would count the 376 inherited fields twice. The
verifier instead checks exact field-set union and overlapping fingerprints. The
field-set SHA-256 is
`db6835e8a301cff653c928f622b6660c4e53a036500c278f2c82f9521cfcd784`;
the complete scientific-fingerprint SHA-256 is
`8563c17d2892e080ccedceb2d9fccb33613ca8a804a8907e3b6972ff106c5e2a`.

The supplemental worker used the default Python environment, with ecCodes Python
distribution 2.45.0. The earlier qualified interpreter uses distribution 2.46.0.
Both report Python 3.9.9, NumPy 2.0.2 and native ecCodes API 2.43.0. Therefore,
the complete environments are not identical. The independent verification ran
under the **exact interpreter bound by the earlier terminal-r02 authorization**,
whose environment matches the original manifest. It redecoded all 448 final-origin
native fields and reproduced every retained typed result. This provides actual
cross-environment numerical agreement for that scope. A separate literal
rational calculation also reproduced all 56 daily precipitation and soil means.
The earlier 22,776-field replay is inherited; all older native bodies were not
decoded again in this supplemental verification.

The independent verifier's 16 targeted tests passed. To reproduce the full
actual verification without HTTP or model fitting:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python \
  -B scripts/verify_gefs_forecast_composition.py
```

The coordinator retains its compact output as
`physical_input_readiness_20261210_r01/control/gefs_forecast51.verification.json`.
The retained report is 3,329 bytes with SHA-256
`96635ad570a5a1bd8f6ed4a67f417a6fd7758df7c65ca339022fae57f1274a77`.
The complete 51-origin **numerical** scope does not close historical publication,
source-edition, physical-correspondence or common-input-release requirements.
