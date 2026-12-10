# Qualified historical-metadata continuation

This continuation waits locally for the older GEFS index inventory to settle,
then permits one bounded sample of the existing historical metadata plan. It
does not restart the old waiter, revise its deadline, recover exhausted requests,
download native GRIB fields, fit a model or adopt a source.

There are two distinct denominators: the older index controller has 173,600
registered tasks, while the January 23 historical weather preparation plan
requires 960 parent objects. Index-controller progress is not progress through
those 960 historical parents. This continuation samples at most nine of those
parents, using at most 18 new HTTP attempts in total. Existing request ancestry
and the original metadata worker's cumulative limits remain in force.

## Preconditions and authority

[`continue_qualified_metadata.py`](../../scripts/continue_qualified_metadata.py)
provides `make_authority(bridge_path, certificate_ref,
old_supervisor_handoff_ref)` and `execute(authority_path)`. The root creates and
freezes the authority after reviewing its source references. No job is launched
by preparing the authority.

The authority fixes the runtime to
`terminal_reconciliation_20261210_r01`, expiry to December 11 at 20:00 UTC
(noon Pacific), supervisory review to 16:00 UTC (08:00 Pacific), and polling to
300 seconds. No new metadata child starts at or after the review instant. The
overall expiry remains an additional bound, including time for child cleanup.

Before waiting or executing, the continuation requires:

1. The independently checked bridge certificate from the preserved original
   order-sensitive HOLD to an actual new numerical terminal PASS, including its
   native replay. A hash-only inventory or false PASS cannot substitute.
2. A root-reviewed, stopped, zero-acquisition old-supervisor handoff. Its launch,
   authorization and final status must still match the recorded references.
   This preserves the initial zero-acquisition proof while allowing the newly
   authorized NWM and gauge packets to have subsequently created their own
   outputs. It does not rerun the initial empty-output gate after those packets.
3. The original metadata waiter must be stopped with its specific closed,
   zero-acquisition HOLD. Its old deadline is preserved. No `run=*`, request
   ledger, prior pilot authority or inventory authority may already exist.
4. The exact original metadata worker, old supervisor and resource auditor
   remain byte-identical to their qualified versions. Their source hashes are
   fixed in the implementation and bound again in the new authority.

The local waiter uses an exclusive owner lock and a persistent single-use
marker. It cannot be automatically restarted. While waiting, it only reads
local evidence, maintains a compact atomic status and reports the older index
controller's own progress. It never signals that controller or any existing
process. Malformed or failed settlement closes HOLD; ordinary unfinished
settlement remains WAITING until the review bound.

## Settlement and acquisition

The actual original worker's `partial_settlement` must pass. This checks both
original controller/child ownership, final receipts, the closed ledger,
cumulative accounting, source identity and original bounds. A progress count or
an absent process alone is insufficient.

Only after settlement, the continuation takes the same
`NEW/.packet.owner.lock` used by the immediate NWM, gauge, GloFAS and current
reader packets. The lock is released while waiting. Settlement and the
zero-acquisition handoffs are rechecked under the lock before any metadata
sample starts.

The exact original supervisor's `metadata_authority`, `run_metadata` and
bounded `invoke` functions are reused in a private module. Its runtime and
resource/report adapters are explicit:

| Adapter | Constraint |
|---|---|
| Runtime | The new preparation root; old authorities remain unchanged |
| Resource guard | Bridge adapter counting all four preparation roots and original obligations |
| Local reports | At most 128 KiB across continuation and handoff controls, including pending replacements and the single-use marker |
| Child output | Original 4 KiB bounded-pipe log |
| Child start | Recheck review and expiry after potentially slow local guards and reports |

The report adapter is necessary because the old supervisor's generic 512 KiB
root-report counter would otherwise count the separately allocated new terminal
audit as a metadata report. This does not exclude those audit bytes from the
shared ancillary or candidate budgets: the bridge resource guard still counts
them. The new report cap applies only to metadata control documents; actual
metadata inventory outputs remain under the original worker's own and shared
resource guards. Each new worker authority also includes all four preparation
roots; its root list is derived in memory without editing the old authority.

The original one-parent/two-attempt pilot must close and pass its independent
interface assessment before a further wave is considered. The next wave has
at most eight previously unseen parents and 16 attempts. It may be smaller or
absent when actual headroom is insufficient. The original output names
`run=overnight_pilot_r01` and `run=overnight_inventory_r01` must be unused;
neither is resumed after failure. Historical costs, partial results and failed
receipts are preserved.

## Outputs and interpretation

The new local status and receipt identify the bridge, authority, exact scope and
separate progress denominator. Successful acquisition is a feasibility sample,
not completion of the 960-parent inventory, qualification of historical source
editions/publication, or permission for native acquisition or fitting. The
next decision is to cost the actual remaining metadata against measured
retention, wire use, source evidence and existing obligations.

[`test_continue_qualified_metadata.py`](../../tests/python/test_continue_qualified_metadata.py)
uses local fixtures and fake workers, with no HTTP or real metadata subprocess.
It checks unsettled waiting, review closure, shared packet locking, single-use
execution, prior-acquisition refusal, false terminal/settlement evidence,
changed handoffs, resource admission, bounded atomic reports and a slow
pre-child path crossing the review instant. These tests establish software
boundaries; they do not claim that the actual older index inventory has settled.
