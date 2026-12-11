# Prospective GEFS metadata continuation

This is the separately source-bound metadata stage following the
[service index continuation](gefs_service_continuation_plan_20261211.md).
It implements the recommendation from the
[offline timing diagnosis](gefs_metadata_timing_20261211.md) without changing
any frozen index source, resource helper, original authority or previous receipt.
The index helper's `METADATA_EXECUTION_QUALIFIED=False` remains unchanged.

The new authority grants only a conditional, finite metadata experiment.
No native GRIB GET, full-history acquisition, source adoption, calibration,
article edit or replacement fit is included.

## Exact scope and clocks

| Phase | Parents | Maximum new attempts | Acquisition computation budget | Outer child window |
|---|---:|---:|---:|---:|
| Pilot | 1 | 2 | 600 seconds | 900 seconds |
| Next registered sample | 8 | 16 | 1,800 seconds | 2,100 seconds |

The 300-second difference allows actual setup and failure closeout. The frozen
worker's per-request timeout remains 30 seconds and its overall ceiling remains
7,200 seconds. Its cumulative body, header, retention, scratch and lifetime
exact-request limits are unchanged. The sample totals at most nine parents and
18 new attempts. Cached rows retain their exact descriptors and need no
unnecessary service request. The actual first-nine task selection contains
five uncached parents and four cached parents, so a clean sample needs ten
requests rather than automatically consuming the 18-attempt ceiling.

New work must finish before **December 11, 2026, 4 p.m. Pacific**; the new
resource expiry is **6 p.m. Pacific**. These are prospective new-stage clocks,
not edits or renewals of earlier clocks. No child starts unless its whole outer
window and cleanup margin still fit. The check is repeated after slow launch
intent admission. Before qualification, the pipeline requires 6,120 seconds
of review runway for both qualification windows, both production windows and
control closeout. If these conditions fail, retain a specific HOLD.

## Dependencies and qualification

1. Wait for the new index collector to stop successfully and for its separate
   independent monitor to publish the verified terminal receipt. Consume the
   immutable receipt, exact source/authority closure, ledger, 49 complete
   origins and one unchanged quarantine. Re-run its independent reconciliation;
   a process exit or raw index count is insufficient.
2. Revalidate the existing numerical-future acceptance bridge independently.
   Preserve old ledger prefixes before replacing appendable references with
   the new full closed ledger identities. Prefixes are checked as prefixes,
   not incorrectly hashed as the later entire file.
3. Acquire the actual original weather-family, worker and campaign owner locks,
   and the canonical metadata owner lock. Its previously absent lock file may
   be created only after guarded resource admission. HTTP remains outside the
   shared resource packet lock.
4. Check actual historical lifetime attempts and previous metadata spending for
   every selected HEAD/index request. An exhausted request cannot become
   eligible because its response is mocked during qualification.
5. Exercise actual owned setup, ancestry accounting, complete real resource
   guards and the frozen transport/accounting/selector on private local HTTP
   response fixtures. Run the pilot and next-eight patterns in separate qualification children
   under the same **512 MiB address-space cap** and 900/2,100-second outer
   windows used by production. Their acquisition budgets are 600/1,800 seconds.
   Each child writes `qualification.pilot.json` or `qualification.inventory.json`
   under the new counted control directory. Include setup in the complete duration;
   require 30 seconds of outer cleanup headroom. Qualification also uses the
   same post-guard phase-deadline check as production; its conservative
   600/1,800-second clock additionally includes initial guard admission. The parent can publish an
   aggregate PASS only after both exact child reports pass their actual memory
   cap, source/plan/authority and zero-wire checks. Retain the qualification
   report only under the new counted control allocation.
6. Require the exact source/plan/authority-bound
   `PASS_REAL_GUARDS_OFFLINE_TRANSPORT` before admitting a service child.
   Fixture timings measure actual guards with local transport; network latency
   remains unmeasured and no synthetic value is scientific evidence. Fixture
   ledgers remain private under `/tmp` and are removed; they are never mixed
   with real cumulative request ledgers.

The software tests separately exercise malformed scopes, changed hashes,
expiry, retention/free-space refusal, slow guards crossing a phase deadline,
service HOLD, interrupted cleanup, late launch prevention and reused PID
refusal. A no-network integration test executes the production phase with the
actual frozen worker and local HTTP parser; it produces its isolated fixture
ledger and actual pilot assessment. Passing software tests alone does not
substitute for the real-guard runtime qualification above.

## Production execution and accounting

The new [adapter](../../scripts/continue_gefs_service_metadata.py) reuses the
frozen worker's `Budget`, `request_once`, ancestry de-duplication, prior-run
accounting, range selector and pilot assessment. It does not patch old module
roots, expiry constants, qualification flags or free-space observations.

Every resource check retains the actual service helper's fresh admission and
all metadata-specific logical/device/log checks. Candidate content remains
limited to 4 GiB, legacy ancillary content to 64 MiB, compact summaries to
16 MiB and the complete metadata inventory/output to its existing 24 MiB.
Both explicitly reserved 32 MiB recovery roots are measured under their own
original/current allocations and counted in candidate use; neither is hidden
inside the 64 MiB legacy ancillary allowance. The full 40 GiB archive
reservation and 30 GiB free-space reserve remain enforced. No logical
capacity or request allowance is renewed.

The phase clock is checked again after every potentially slow resource guard,
with at least 30 seconds remaining. This prevents the frozen worker's earlier
pre-guard deadline check from allowing a late request. Actual UTC review/expiry
is also checked after scans. Real output names are new, single-use directories:

```text
common_input_release_20261209_r01/qualification_implementation_r01/
  rolling_gefs_metadata/run=service_retry_pilot_r01/
  rolling_gefs_metadata/run=service_retry_inventory_r01/
```

The service pilot must exercise actual HEAD and index GET interfaces, settle
its ledger with zero uncertainty and produce exactly the registered parent
before the next-eight phase can start. A local fixture cannot pass this gate.
An earlier sample attempt remains spent and cannot be retried by a new alias.

Independent replay checks request timestamps against the **new** review window;
it does not mutate or reuse the old observer's noon deadline. It checks exact
source, plan, metadata authority, registered phase parent keys, actual request
URLs/methods, prior cached descriptors, raw response metadata, index identities,
selected ranges, flags, charges, settlements and uncertainty. Failed, uncertain
or incomplete samples stop the pipeline without another child.

Each child has a durable prelaunch intent, PID, Linux start ticks, full argv,
source and authority binding. A failed launch-record write or outer timeout
can terminate only that exact newly owned child, after checking its live
identity; a reused or unknown PID requires review. A TERM handler raises an
ordinary exception so the frozen request transport can finalize its conservative
charges. A separately preallocated 32 KiB output reserve permits rapid HOLD
publication without two further slow resource scans. No existing process is
signalled or automatically restarted.

## API and reproducibility

The root coordinator owns materialization and launch. The pure preparation API
is:

```python
prepare(root_plan, service_resource_source, index_monitor_source)
make_authority(plan_path)
```

It creates exact JSON descriptions without acquisition or runtime writes.
The authority must be saved as
`gefs_service_retry_20261211_r01/monitor/metadata_service_r01/authority.json`,
with its plan, qualification, start, child intents/launches and final receipt
in the same new control directory, within the service root's existing 4 MiB
monitor allocation. There is no separate metadata retention grant.

The explicitly authorized finite conditional pipeline is:

```sh
python3 -B scripts/continue_gefs_service_metadata.py --authority /absolute/new/metadata_service_r01/authority.json
```

A coordinator may instead invoke `--qualify-only` after the terminal dependency
is ready. This still launches the two local-transport qualification children
with the actual 512 MiB cap; it is not an in-process proxy for their memory use. A service phase requires the same exact authority and successful
runtime qualification; `--phase pilot` or `--phase inventory` cannot bypass it.
Execute only the frozen retained-worktree source named by the authority.

```sh
PYTHONPATH=scripts python3 -B -m pytest -q tests/python/test_continue_gefs_service_metadata.py
```

A successful final receipt means only that the bounded metadata sample and its
independent replay finished. Use its measured selected-message sizes and
remaining exact-request eligibility to price the rest of the 960-parent
first-origin bridge. Full native weather history and a source-qualified common
input bundle remain later, separately admitted stages. The existing article
and reference fits remain unchanged.
