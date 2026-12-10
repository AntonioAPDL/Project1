# Offline terminal audit of the existing GEFS mean/control campaign

The new `scripts/audit_gefs_mean_terminal.py` audits the already authorized
`gefs_service_recovery_20261209_r01/future_mean` campaign. Its default command
prints a plan; `--status` only reads progress. Neither command starts a process
or accesses a remote service. Root alone freezes, authorizes and launches its
optional one-shot watcher. This does not prepare, recover, restart or extend the
collector, change its existing deadline, adopt a data source, or start a model.

## Waiting and terminal states

The watcher records a 15-second heartbeat and waits until both recorded monitor
and collector PIDs have stopped. It checks their actual program identities to
avoid mistaking a reused PID for the old process. It then probes and **releases**
the existing family and worker locks. If a lock remains owned, it continues
waiting within the original bound. It never stops or restarts acquisition.
Combined shared storage and free-space guards run before and after each waiting
heartbeat; a failure stops only the watcher with a visible HOLD.
The maximum waiting time is the existing execution clock's deadline plus five
minutes; total audit finalization must end within one hour of that same
original deadline. A replay child receives at most 1,800 seconds, within that
overall bound. A waiting timeout, fatal exit or missing terminal receipt returns
HOLD and preserves diagnostics. A known fatal state is never automatically
accepted.

Supported terminal states are `complete`, `phase_complete`, `checkpoint`,
`finished_with_holds`, `deferred_service`, and `fatal`. A collection checkpoint
may retain an open generation. Other collection states require both the closed
generation receipt and its identity sentinel, consistent with the stopped window
receipt. A complete scope means all **51 actual completed origins**; 50 completed
origins plus a held origin remain a partial scope. A partial numerical assessment
never marks the registered scope complete.

## Independent and original checks

The audit independently reconstructs the entire append-only request ledger:
observed and uncertain body charges, index bytes, every wire attempt, exact
URL/range attempt counts, active requests and reservations. It checks both
immutable ancestor ledgers as unchanged prefixes, independently reproduces their
closed counters, then compares current counters with the original frozen
`Budget(..., settle_abandoned=False)`. It never settles a request or writes to
that ledger. The lifetime limits remain 8 GiB source responses, 2 GiB index
responses, 68,634 attempts and at most two attempts per exact URL/range. Settled
request IDs can recur in the older producers; duplicate *active* IDs are rejected.
Failed attempts and conservative uncertain charges remain charged. Known metadata
events are explicitly enumerated; unknown events and unrecognized charge fields
are refused rather than silently ignored. Any nonzero
uncertain charge needs a separate root-approved review bound to the stopped
ledger before automatic numerical acceptance.

After the process and lock checks, the auditor invokes the **actual frozen**
`replay(Context(runtime))` in a network-refused child, without holding an outer
family lock. Replay itself takes the original family lock and decodes retained
complete parents and standalone partial fields. Its unique native-field count
must match the terminal receipt. This deliberately avoids a substitute decoder,
spatial selector, arithmetic implementation or copied replay routine. The ledger
must remain byte-identical before and after the complete assessment; new
acquisition or an ownership race causes HOLD.

The frozen consumer's `source_environment` and `complete_assets` functions verify
all actual conversion receipts and RDS identities using each origin's real
producer and manifest. Previously saved January and October RDS files retain
the exact identities bound in the existing consumer authorization. The audit
neither regenerates nor replaces them. A separate hash-only retained-asset
inventory is written even if the core startup/terminal receipt is missing or
fatal. Missing/malformed conversion files remain visible as diagnostic errors;
that inventory does not substitute for replay or numerical acceptance.

## Storage and acceptance artifacts

No allowance is reset. Candidate retention counts all original manifest roots
**plus the entire new release-preparation stage**, at 4 GiB globally. Ancillary
receipts, logs, source freezes and watcher outputs count towards the same shared
64 MiB; summaries retain the existing shared 16 MiB limit. All participating old/new retention, ancillary and summary roots must share
the runtime filesystem; unrelated free space cannot support a combined budget.
The free-space guard
retains 30 GiB reserve plus 40 GiB forecast obligation plus 4 GiB candidate
headroom plus 320 MiB scratch. Logical and physical file sizes are reported; the
qualified original limits apply to logical bytes. Existing worker logs are
limited to 1 MiB each; converter logs to 64 KiB; new replay stderr to 1 MiB.
The audit's own exclusive output directory is limited to 16 MiB and individual
JSON records to 256 KiB. The actual frozen replay returns a small count/origin
list, not embedded native-field records.

`assessment_candidate.json` is explicitly DRAFT and cannot authorize anything.
`assessment.json` contains the numerical findings. Consumers must bind the final
`completion.json` identity, require its PASS status and
`numerical_terminal_accepted=true`, verify the bound assessment identity, and
refuse a missing/HOLD sentinel or a `resource_failure.json` sidecar. Shared
resource guards run again after the assessment and after all pending completion
bytes are written, reserving 4 KiB for directory metadata and the final bounded
return. Only then does an atomic rename publish the immutable completion sentinel;
the rename adds no logical file bytes. A failing final guard commits HOLD instead.
No PASS sentinel is published and subsequently invalidated. Numerical
PASS still has `source_adopted=false`, `fitting_authorized=false`, zero model fits
and can have `registered_scope_complete=false`.

## Root-only freeze and authorization recipe

The following local recipe is for root after targeted tests have passed. It
copies only the new auditor into the new preparation stage; it does not touch
existing sources or invoke any collector phase. The interpreter path must be the
same qualified interpreter used by the existing campaign. A fresh output suffix
is required for each separately reviewed one-shot assessment.

```python
# Run locally with the qualified Python, then inspect the authorization.
from datetime import datetime, timedelta
from pathlib import Path
import hashlib, json, shutil

def identity(path):
    path=Path(path).resolve(); raw=path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def save(path, value):
    with Path(path).open('x') as out:
        json.dump(value, out, indent=2, sort_keys=True); out.write('\n')

repo=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/common_input_release_20261209')
stage=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01')
service=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01')
runtime=service/'future_mean'
python='/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python'
source=repo/'scripts/audit_gefs_mean_terminal.py'
frozen=stage/'terminal_audit_source_r01.py'
assert not frozen.exists()
shutil.copyfile(source, frozen)
clock=json.loads((runtime/'execution_clock.json').read_bytes())
deadline=datetime.fromisoformat(clock['deadline_utc'])
auth=dict(
    kind='gefs_mean_terminal_audit_authorization', schema_version=1,
    root_review_approved=True, auditor=identity(frozen), python_executable=python,
    runtime=str(runtime), manifest=identity(runtime/'manifest.json'),
    collector=identity(runtime/'sources/continue_gefs_mean_future.py'),
    frozen_monitor=identity(service/'consumer_r01/monitor_gefs_service_recovery.py'),
    consumer_authorization=identity(service/'consumer_r01/authorization.json'),
    producer_qualification=identity(service/'producer_qualification.r01.json'),
    active_window_id='collect_r01',
    active_window_authorization=identity(runtime/'windows/collect_r01/authorization.json'),
    execution_clock=identity(runtime/'execution_clock.json'),
    ledger_prefix_before_watch=identity(runtime/'requests.jsonl'),
    source_bindings=[dict(original=identity(source), frozen=identity(frozen))],
    output_root=str(stage/'terminal_audit_r01'),
    additional_retention_roots=[str(stage)],
    additional_ancillary_roots=[str(stage)], additional_summary_roots=[],
    wait_until_utc=(deadline+timedelta(minutes=5)).isoformat(),
    audit_until_utc=(deadline+timedelta(hours=1)).isoformat(),
    replay_timeout_seconds=1800, maximum_output_bytes=16*1024**2,
    source_adopted=False, fitting_authorized=False, model_fits_started=0)
save(stage/'terminal_audit_authorization.r01.json', auth)
```

After inspecting source/test identities, frozen source parity, free space and
shared remaining ancillary allowance, root may launch exactly once:

```sh
/data/muscat_data/jaguir26/antonio-aguirre.github.io/_sandbox/gefs_point_pipeline/.venv/bin/python -B /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/terminal_audit_source_r01.py --execute --watch --authorization /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/common_input_release_20261209_r01/terminal_audit_authorization.r01.json
```

The watch-start reference is a **prefix**, allowing the existing authorized
collector to append. Closed ancestors, source identities, consumer/q bindings and
clock are **whole-file** identities. After acquisition stops, the final ledger
is checked as a whole-file identity throughout the audit. No reauthorization
changes the original service execution deadline.

## Verification

Run `python -B -m pytest -q tests/python/test_audit_gefs_mean_terminal.py`.
The targeted fixtures cover actual settled-ID semantics, duplicate active IDs,
exact attempt caps, observed/uncertain charges, immutable-prefix preservation,
lock release, PID reuse, typed checkpoint/closed-generation states, missing
startup receipts, mismatched monitor exit codes, real frozen replay API dispatch,
50-plus-held scope handling, diagnostic preservation, final resource refusal and
no default launch. Fixtures make no HTTP requests or model fits.
