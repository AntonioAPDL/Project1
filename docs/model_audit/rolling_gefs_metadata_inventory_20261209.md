# Finite rolling GEFS metadata and cost inventory

This extends the first-origin preparation packet's fixed 960-parent dependency
set, for daily targets September 26, 2020 through January 23, 2021. It reuses the
16 retained index payloads, 32 retained native fields and eight complete retained
parent identities. The discovery gap is **952 parent HEADs and 944 index GETs**.
Neither entry point can request native GRIB bodies, adopt sources, authorize
fits, modify the existing forecast collector, or infer historical publication
from current HTTP metadata.

`capture_historical_source_metadata.py` is preserved unchanged. It is a small
GET-only document capture tool; its 16-request limit, document content types and
absence of lifetime exact-request accounting make it unsuitable for this finite
HEAD/index inventory. The extension reuses the existing frozen
`prepare_weather_mean_campaign.selected_ranges` and the qualified frozen
terminal auditor's shared resource guard. It adds an explicit bounded HTTP header
reader and method-aware ancestry accounting, rather than replacing scientific
selectors, native decoding or daily arithmetic.

## Workflow and authorization

1. `inventory_rolling_gefs_metadata.py` defaults to an offline, non-writing plan.
   `--write-plan FILE --ancestry` explicitly saves the fixed plan and prints the
   historical request references for root review. The actual packet's counts
   have been reproduced without HTTP.
2. Root freezes both new Python files, the plan and their exact source bindings;
   old selector/resource sources remain byte-identical. Root authorizes one
   deferred watcher. The watcher checks the original terminal-audit deadline,
   waits for both the existing terminal completion and the older partial-index
   controller to settle successfully, and refuses a HOLD, failed older closure or
   timeout. Neither existing controller is stopped or modified.
3. Only an actual terminal audit PASS permits metadata acquisition. A partial
   numerical PASS is allowed without claiming all 51 forecast origins complete.
   The exact settled parent ledger remains unchanged. The metadata worker owns
   the existing weather family/worker locks and the older campaign's
   `.campaign.lock` throughout each wave, preventing a
   check-to-request race; it does not rewrite claims, tips or counters. Reentrant
   probes are suppressed while those locks are held.
4. A pilot of at most two parents/four new requests exercises both actual HEAD
   and index GET interfaces. It must produce complete ranges, zero uncertain
   exposure, consistent receipts and an independently recomputed pilot PASS.
5. Only then does the preapproved remainder run, reusing completed pilot records.
   Every unsuccessful child stops the watcher. Neither failed requests nor
   failed child processes are retried, including through a new run name.

## Limits and accounting

| Quantity | Cumulative metadata allowance across pilot and remainder |
|---|---:|
| Source index response bodies | 128 MiB |
| Captured status/header bytes | 32 MiB |
| New HTTP attempts | 1,896, one pass |
| Incremental inventory retention, including watcher files | 24 MiB |
| Index body / response header maximum | 128 KiB / 16 KiB |
| Scratch reserve | 32 MiB; ancestry compared in streaming chunks |
| Worker count | 1 |
| Pilot-plus-inventory acquisition supervision | At most 7,200 seconds; separate bounded process cleanup |
| Individual request timeout | At most 30 seconds |

The metadata exposure allowance is explicitly separate from the old forecast
acquisition allowance: no remaining allowance is transferred or reset. Every
known historical ledger is bound, including legacy task-wrapped captures and
method-aware HEAD diagnostics. Exactly two current writer ledgers are initially appendable:
the mean future campaign and the older remaining-origins ledger written by the
bound partial-index controller. All other ledger identities remain whole-file.
Copied cumulative ledger prefixes count once;
independent requests count separately. A prior exhausted exact GET remains
exhausted. The 944 missing index URLs have no matching prior exact requests in
those retained ledgers. Any earlier metadata-run ledger must also be bound; a
missing receipt or unsettled prior execution refuses continuation. Conservative
uncertain body/header charges remain charged.

A non-clean index GET is charged the full 128 KiB body reservation, including
any body bytes that may have been prefetched while HTTP headers were being
parsed. This applies to redirects, service errors, malformed metadata,
pre-header transport failures and truncated bodies. Bytes already charged as
observed or uncertain are subtracted before charging the unused remainder;
they are never counted twice. When complete headers have not been established,
the remaining 16 KiB header reservation is also charged. These charges are
persisted before request settlement. A clean, completely read index retains
its observed-body count, with no automatic uncertain remainder. HEAD retains
its HTTP no-body interpretation.

Both `common_input_release_20261209_r01` and
`common_input_qualification_20261209_r01` count in the existing shared 4 GiB
candidate and 64 MiB ancillary ceilings. Summaries retain the shared 16 MiB cap.
The qualified resource guard requires a common filesystem and preserves its
30 GiB free reserve, 40 GiB forecast obligation, 4 GiB candidate headroom and
320 MiB scratch obligation. No large scratch file is written; the 32 MiB
metadata scratch allocation is covered by that larger reserved obligation.

HEAD reads no response body. Index GET requires positive exact Content-Length,
opaque ETag, dated Last-Modified, unambiguous headers, no content encoding,
chunking or redirects, and the exact approved public URL. Header bytes are
limited before parsing. HTTP 429/503 or any Retry-After stops the entire wave
with the error body unread by the caller. The full reserved index-body
exposure remains charged on these unsuccessful GETs; unread does not mean zero
charged exposure. Other transport/identity errors also stop without retry.
Index initialization, lead, variable, level, interval, mean/control role,
ordering and parent/range bounds are checked with the established selector.
Current headers are retrieval/identity evidence, not first-publication proof.

Each complete parent records its actual HEAD/index provenance, retained index
identity and exact selected native byte cost. These are cost records, not
scientific qualification. Receipts and watcher progress preserve scope and all
false adoption/fitting flags. Pending final receipts are resource-checked before
atomic publication. An incomplete/fatal job keeps its valid earlier parent
records and request ledger; it does not become a full inventory.

## Root-only deferred authorization example

First create the plan, then freeze sources without editing them further:

```sh
python -B scripts/inventory_rolling_gefs_metadata.py --write-plan /ABS/rolling_plan.r02.json --ancestry --partial-child-pid 828890
```

The root-reviewed JSON must contain the following fields. Every `identity(...)`
means an actual existing local `{path, bytes, sha256}` reference. The watcher
binds current whole-file identities and the two original live ledgers' appendable
prefixes, then derives exact closed whole-ledger references only after the
terminal audit passes and the older controller has stopped successfully. The
older invocation and final receipts must agree with its actual source binding,
both recorded program identities must be inactive, and streaming accounting
requires zero pending requests and exact observed/uncertain/index/attempt counter
reconciliation. The three external diagnostics are added exactly once, using the
older controller's own original limits. Both settled ledgers remain unchanged
throughout all metadata waves. It never predeclares a nonexistent file identity.

```python
common = '/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01'
new = '/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_qualification_20261209_r01'
inventory = common + '/qualification_implementation_r01/rolling_gefs_metadata'
authorization = dict(
    kind='rolling_gefs_metadata_deferred_authorization', schema_version=1,
    root_review_approved=True,
    watcher=identity(FROZEN_WATCHER), controller=identity(FROZEN_CONTROLLER),
    source_binding=dict(original=identity(ORIGINAL_CONTROLLER), frozen=identity(FROZEN_CONTROLLER)),
    python_executable=QUALIFIED_PYTHON, plan=identity(FROZEN_PLAN),
    selector_source=identity(EXISTING_FROZEN_SELECTOR),
    resource_auditor=identity(common + '/terminal_audit_source_r01.py'),
    resource_manifest=identity(EXISTING_FUTURE_MANIFEST),
    consumer_authorization=identity(EXISTING_FROZEN_CONSUMER_AUTHORIZATION),
    parent_terminal_authorization=identity(common + '/terminal_audit_authorization.r01.json'),
    terminal_completion_path=common + '/terminal_audit_r01/completion.json',
    wait_until_utc=EXISTING_TERMINAL_AUDIT_FINAL_DEADLINE,
    inventory_root=inventory, watch_root=inventory + '/watch_r01',
    additional_preparation_roots=[common, new],
    historical_ledger_ancestry=REVIEWED_ANCESTRY_FROM_OFFLINE_PLAN,
    partial_index_support=REVIEWED_PARTIAL_SUPPORT_FROM_OFFLINE_PLAN,
    pilot_task_keys=[FIRST_PROVIDER_MEAN_PARENT_KEY],
    pilot_maximum_attempts=2, pilot_maximum_seconds=120,
    maximum_pipeline_seconds=7200, limits=EXACT_CONTROLLER_LIMITS,
    **EXACT_CONTROLLER_FALSE_FLAGS)
```

Root alone may launch:

```sh
QUALIFIED_PYTHON -B FROZEN_WATCHER --execute --authorization ROOT_REVIEWED_JSON
```

The new required support field is generated from existing immutable files by
`default_partial_support(828890)`; its structure is:

```python
partial_index_support = dict(
    runtime='/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_partial_index_inventory_20261209_r01',
    campaign='/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_remaining_origins_20261208_r01',
    source=identity(EXISTING_FROZEN_PARTIAL_WRITER),
    source_binding=identity(EXISTING_PARTIAL_SOURCE_BINDING),
    authorization=identity(EXISTING_PARTIAL_CONTROLLER_AUTHORIZATION),
    launch=identity(EXISTING_PARTIAL_LAUNCH_RECORD),
    controller_pid=828889, child_pid=828890)
```

Its source SHA is pinned to `afcfcf63963c7a154e04f0bba239e71dcbf333ae5d0981ac93b12ab7bac96484`;
the immutable source-binding SHA is
`e6efc5ec5dc5fdf712e161868c922adceca45fd47555ba42d1ea4a81d2bc7a54`.
The future `controller_indices.receipt.json` and `controller_final_receipt.json`
are not assigned fabricated identities. The watcher binds their actual identities
only once they exist and prove successful settlement. Missing or unsuccessful
closure by the same original terminal-audit deadline gives HOLD.

The watcher writes each actual child authorization into `watch_r01`, with an
explicit `phase`, finite `task_keys`, `maximum_new_attempts`, `maximum_seconds`,
actual terminal-completion identity, exact settled ledger, all historical
ancestry and prior metadata-run receipt/ledger references. Inventory additionally
binds the passed actual pilot assessment. Pilot and inventory source, plan and
helper bindings are identical. The watcher provides a 15-second heartbeat,
bounded child logs (256 KiB each) and a hard child supervision deadline, with
no added acquisition grace period. Process termination may require a separate
15-second TERM wait plus a 10-second KILL wait; this cleanup is not an acquisition
allowance. Header and body readers also check their deadline before each read. It
terminates only its own overdue metadata child, never the existing collector.
An external interruption leaves evidence for review and never restarts a child.

## Reviewed replacement of a zero-request waiter

The accounting correction above requires a new frozen metadata controller and
watcher qualification. It does not permit restarting an acquisition. Root may
replace only its own original waiting metadata supervisor (`watch_r01`, recorded
PID 1035521) with `watch_r02` after all of the following are evidenced:

1. The exact previous launch, authorization and immutable status snapshot bind
   that PID and the phase `waiting_for_existing_downloads_and_terminal_audit`.
2. No `run=*` metadata acquisition directory or prior pilot authorization
   exists, and the reviewed replacement receipt records zero metadata HTTP
   attempts. A launched or failed acquisition disallows this route.
3. The original metadata waiter is stopped and its exact process identity is
   independently confirmed inactive before its replacement starts. The old
   launch, frozen source, authorization and snapshot remain preserved.
4. A SHA-bound `rolling_gefs_metadata_zero_request_supersession_v1` receipt
   records root approval, the stopped PID, zero HTTP attempts and
   `automatic_restart = false`. The new authorization explicitly binds it as
   `deferred_supersession`; it cannot be used implicitly under a new run name.
5. The replacement preserves the same inventory root, exact task set, source
   selector, parent manifest and authority, terminal-audit completion path,
   older partial-index support, scientific flags, pilot controls, cumulative
   limits, acquisition supervision and original waiting deadline. Every
   historical ledger remains bound. Closed references are unchanged; appendable
   writer prefixes may advance only while retaining their previously bound
   bytes.

The original future collector, older index controller and terminal auditor are
neither stopped nor modified by this replacement. The two existing downloads
must still settle and the terminal audit must still pass before a metadata
child is authorized. The replacement provides no fresh attempt, body, header,
retention or time allowance. It remains one waiting supervisor followed by one
pilot and one conditional remainder; it is not an automatic restart facility.

The [independent qualification execution record](independent_input_qualification_execution_20261209.md)
records the actual reviewed stop, source freezes, proof identities, replacement
launch and subsequent health. This procedural description alone does not
assert that replacement or acquisition has occurred.

## Checks

Targeted tests use fake sockets and temporary fixtures only. They cover body-free
HEAD, exact index bodies, bounded headers and conservative failures, redirects,
service stops, exhausted requests, run-alias refusals, copied ancestry,
streaming comparisons, stopped-parent conditions, locks held throughout HTTP,
shared old/new preparation roots, role/interval checks, full fake pilot and
cross-wave reuse without resetting counters. Failure cases also verify full
reserved charging for refused responses with possible prefetched bodies,
malformed/pre-header failures and truncation without double-counting. The
watcher checks reject replacement with earlier acquisition, a live old waiter,
changed caps/deadlines/parents or incomplete request ancestry. The connected
metadata-controller and watcher suite passed 79 tests before the revised freeze.
No test performs HTTP or model fits.
