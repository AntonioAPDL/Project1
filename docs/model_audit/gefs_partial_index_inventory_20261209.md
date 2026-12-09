# Index inventory with one archived-object quarantine

The native diagnostic in [the exact-parent investigation](gefs_exact_parent_diagnostic_20261209.md)
established that one archived GEFS parent ends inside a GRIB2 message and does
not contain the required complete SOILW and APCP fields. This continuation
can inventory other indices while retaining that unresolved object explicitly.
It does not recover its missing values or release numerical forecast inputs.

## Scope and expected result

`scripts/gefs_quarantined_index_inventory.py` uses the original frozen source
configuration, inventories, source checks and qualified GET transport. The
single allowed quarantine is issue 2021-10-04 00 UTC, member 15, lead 588 hours,
associated with study origin 2021-10-05. It must still have the same retained
index identity and original parent-bound failure. Its cached payload is checked
before the normal payload helper is called; a missing cache cannot trigger a
new request for this object.

Every other structural failure is terminal and records the task, parent size,
field ranges and whether the parent or unchanged 2 MiB field limit failed.
There is no general suppression of malformed or incompatible indices.

The 50 remaining origins contain 173,600 object tasks. Successful finite
inventory would mean:

| Quantity | Expected |
|---|---:|
| Visited tasks | 173,600 |
| Tasks with valid selected-field index ranges | 173,599 |
| Explicitly quarantined tasks | 1 |
| Complete origin index plans | 49 |
| Partial origin index plans | 1 |
| Qualified tasks in the partial origin | 3,471 |

These counts concern index preparation. They do not establish native field
availability or complete numerical forecast paths. The original preserved
pilot and registered 51-origin study calendar remain unchanged.

Sixteen already completed origin plans are reused only after their immutable
identity, exact 3,472-task ordering and source-inventory identity are checked.
The original qualified producer and frozen source establish their provenance;
future native extraction must independently revalidate actual index bytes.
New unaffected complete origins retain the original origin-plan schema. The
blocked origin uses `gefs_origin_partial_index_plan` under the new runtime;
the final collection uses `gefs_index_inventory_with_quarantine`. This runner
never writes the original complete `index_release.json`.

## Accounting and execution boundaries

The original collector ledger may be appended, preserving its bound first
61,546,454 bytes and SHA-256
`a1d1a4613a15bbe66c2ddfaa73541c642e817e42fcfa38b2b8744a666c4f4e56`.
All original frozen source/configuration files, 16 bound complete plans and old
failed-controller receipts remain immutable.

Exactly three closed diagnostic receipts must be included once each: the
original two HEADs, the one parent GET and the two official-mirror HEADs.
Their settled ledgers contribute five attempted requests and 10,076,160
observed/charged body bytes, with zero uncertainty. After the original Budget
restores and settles its own ledger, these offsets are added once in memory.
No synthetic diagnostic request is appended to the original ledger.

The authoritative combined accounting is the sum of original ledger charges
and bound external diagnostic counters. An individual legacy
`cumulative_bytes` annotation written while settling an interrupted request
can omit the external offset; it is not treated as the combined total.
Recreating a Budget cannot reset or double-add diagnostic charges.

The original limits remain: 40,000,000,000 cumulative source-body bytes,
1,100,000,000 index-body bytes, 1,041,600 total attempts, two lifetime attempts
per exact original request, one worker, 40 GiB retained and 30 GiB free reserve.
Inside the original retained limit, this continuation reserves 32 MiB for the
separate diagnostic tree and 64 MiB for its new sibling runtime. Progress,
partial-plan files, logs and receipts are checked against that new 64 MiB cap.

The already qualified fresh-session transport and its single permitted typed
transient retry are reused. The first live window is limited to **64 new HTTP
attempts**, including any retry. Root review and a frozen source-bound
`qualification_authorization.json` are required. A successful bounded window
does not itself start the controller.

A separately authorized durable controller can subsequently run **indices
only**, with a 30-second heartbeat and no automatic restart. Its child-command
function refuses native and replay phases. The reused controller is scoped to
one index phase, reads new-runtime progress and writes explicit partial status
and `native_authorized=false`, even when index inventory completes. Existing
controller and campaign locks remain compatible. The unchanged original native
preflight rejects the partial schema.

## Verification and reproduction

The portable test module uses repository sources and synthetic inputs. It
includes an actual Budget restore/abandoned-request settlement exercise and a
full synthetic 50-by-3,472 task orchestration, without native decoding, HTTP or
large output files. The final pre-freeze result is **18 passing cases** in
`partial_runner_tests.r02.xml`.

Production preparation and execution require the retained original runtime
artifacts because their exact identities define this particular recovery.
Importing the script and printing its default offline plan do not require
those artifacts. The repository-only test loader cannot satisfy production
source verification.

The separately frozen runtime is
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_partial_index_inventory_20261209_r01`.
Its `source_binding.json` binds diagnostic receipts, original ledger prefix,
sources, immutable plans and native replay proof. Offline preparation and
verification produced zero network requests; `partial_preflight.r01.json` is
retained in the diagnostic runtime. Execution uses the original GEFS virtual
environment and the frozen script under the new runtime's `sources/`.

No native retrieval, model fitting, calibration, source adoption, reference
replacement or article change is authorized by this index-only continuation.
