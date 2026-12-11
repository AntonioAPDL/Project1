# Narrow GEFS index continuation

This additive runner preserves the failed collector, its receipts and every
frozen scientific and transport producer. The failure was a settled first
application GET receiving HTTP503. Its accounting was closed by `request_error`;
the index task remained unresolved because no qualified response was cached.
The fixed 178,672,028-byte ledger prefix and its SHA256 identify that history.

The [runner](../../scripts/resume_gefs_503_indices.py) exposes:

- `build_plan()`: read-only frontier, input identities and cost expectations.
- `make_authority(plan_path, resource_helper, root_plan)`: a prospective authority
  for separate root review and guarded retention.
- `prepare(plan_path, authority_path)`: bind the admitted runtime to those sources.
- `execute_stage('retry')`: one explicit second lifetime GET of the failed URL.
- `execute_stage('qualification')`: at most 63 further attempts; together the
  initial stages permit at most 64 attempts, including communication retries.
- `run_controller()`: a foreground durable continuation which the root may launch
  in the background after qualification. It acquires only missing indices.
- `terminal_handoff()`: read-only terminal verification; `None` while absent or
  while the exact recorded controller process remains alive.

No function grants permission merely by existing. Production needs a fresh
source/plan-bound authority and the separately admitted root resource helper.
The runtime is `gefs_503_index_recovery_20261210_r01`, with controls under
`control/` and the three newly completed plans under `indices/`. The original
46 completed plans and the single partial/quarantined plan are referenced,
not copied. Index response caches and lifetime ledger remain in their original
campaign. No previous failure is rewritten as success.

The original Budget replays the same lifetime ledger, including both attempts
of an exact request. The five diagnostic attempts and 10,076,160 body bytes
are added once to each restored budget, not appended to the ledger again.
A missing cache for an HTTP-successful request causes HOLD instead of another
GET. The fixed target must have exactly one prior attempt and no cached
response before its explicit retry. Another HTTP503, any other unexpected
status, source identity change or structural error stops the stage. Only the
unchanged transport's previously qualified communication retry remains active.
There is no new quarantine rule.

The remaining 7,231 descriptors have retained expected lengths totalling
37,765,207 bytes. These are expectations, not guaranteed completion bounds.
The original 1.1 GB index limit, 40 GB body limit, two attempts per exact URL,
one worker, 40 GiB campaign retention and 30 GiB reserve remain binding. The
new sibling retains at most 32 MiB under the root's fixed suballocations.
The old diagnostic and partial-runtime reservations remain charged too.

The fixed expiry remains December 11 at noon Pacific. Every new GET requires
90 seconds of remaining time for the frozen socket operations and closeout.
Original campaign guards run on every GET; the inherited global guard runs
at stage boundaries, before new output and at intervals no longer than four
minutes during acquisition. Compact writes use the shared resource lock;
the campaign lock protects the whole acquisition invocation. Pre-reserved
failure closeouts can record a HOLD after ordinary expiry or guard failure.
External process termination still requires independent accounting assessment.

Counters retain the inherited **application-read body accounting** scope.
Raw response-header bytes and unread error-body transmission are unknown;
they are not recorded as zero wire traffic. HTTP503 has no qualified data
value, even when its application-read body counter is zero.

Successful completion requires 173,600 visited tasks, 173,599 qualified tasks,
one unchanged quarantine and 49 complete origins across the 50-origin campaign.
The original first-origin pilot is separate. The terminal handoff exposes
source/authority, inventory, ancestor and ledger identities plus cumulative
`bytes`, `observed_bytes`, `uncertain_bytes`, `index_bytes`, `request_attempts`
and final-stage `new_requests`; the latter is not a lifetime count. A separate
monitor independently reconciles the actual ledger and inventory before any
already authorized metadata follow-on. No native extraction, complete release,
source adoption, model fitting or article change is authorized here.

The [29 focused offline checks](../../tests/python/test_resume_gefs_503_indices.py)
passed in 8.17 seconds before source freeze. They exercise the unchanged
collector and HTTP reader with fictional responses: a first HTTP503 followed
by a successful second attempt, recurrent errors and exhausted allowance,
cache reuse without HTTP, missing-successful-cache refusal, changed source
identity, diagnostic seeding once, strict authority scope, request expiry,
process reuse and preallocated outer-failure closeout. These fixtures do not
claim empirical acquisition success. Run with the qualified Python 3.9
environment and `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, selecting this test file
and disabling pytest's cache provider. Actual stage receipts and independent
monitoring determine the real continuation outcome.
