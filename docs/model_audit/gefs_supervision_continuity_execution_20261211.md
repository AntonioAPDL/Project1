# Existing GEFS collector: independent supervision restored

December 11, 2026, Pacific. Baseline main
`e3e0b9ee259804e5b3658b73845d74d5b42d372f` (PR 66).
Branch: `audit/gefs-supervision-continuity-20261211`.
This implements the [narrow continuity plan](gefs_supervision_continuity_plan_20261211.md).

## Finding and intervention

The original outer supervisor PID 2128052/start 1937379626 is absent; its original
tool session is unavailable. No outer exit/cleanup record exists and its reserved
stderr file contains only NUL padding. The cause remains UNKNOWN. The original
overall deadline had not arrived. None of these observations supplies an exit
signal, error diagnosis or permission to restart the collector.

The unchanged parent PID 2129133/start 1937385857 continued to enforce finite
batches, cumulative request/resource limits, owned-child wall limits and source/
authority clocks. Batch 3 closed at **23:35:32 PST** with 128 accepted parents,
zero uncertainty and cumulative 1,018 metadata queries. Total acceptance became
**521/960**. Batch 4 launched at **23:36:34 PST**, PID 2299334/start 1939506313.
Thus stopping/restarting the progressing producer was unwarranted; the missing
independent parent-hang backstop was the actual remaining operational gap.

One separately budgeted, non-acquisition guardian now observes that exact
existing parent. It starts no collector, replays no query, changes no source,
allowance, accepted receipt or old authority, and does not claim to be the lost
original supervisor. The user authorized operational decisions and monitoring
in this iteration. Its shutdown policy retains the already approved original
boundary; it does not confer any statistical source or fitting permission.

## Qualification

The [guardian](../../scripts/guard_gefs_existing_parent.py) is standalone standard
library code, with no provider, credential, fitting or subprocess-start interface.
It reads bounded fixed control records, never an active request ledger or full
scientific inventory. The original intent/launch/authority and immutable source
identities establish custody; current PID/start/argument checks establish liveness.

**39 new focused tests passed in 7.13 seconds**: 18 implementation cases and
21 independent cases. They cover identity/source substitutions, deadline-only
action, UTC/monotonic disagreement, latest-child changes, failed signal delivery,
durable intent, partial control publication, guardian termination and receipt
interpretation. Real isolated synthetic processes exercise process-descriptor
signal zero, wrong-start refusal, descriptor-pinned TERM and a stale descriptor.
No actual collector was signalled by qualification. The 73 NLDAS-worker cases
and preceding 180 monthly/session cases remain separate and were not rerun here.

The current Python lacks `os.pidfd_open`, and this kernel does not implement its
newer syscall. A bounded self-only capability probe established the supported
route: open `/proc/PID` as a stable directory descriptor, read bounded identity
fields relative to it, and use `signal.pidfd_send_signal`. This is expressly
documented by the Linux
[man-pages project](https://man7.org/linux/man-pages/man2/pidfd_send_signal.2.html).
There is no numeric-PID `os.kill` fallback, ctypes shim or hardcoded syscall in
the guardian. Rechecking a numeric PID alone would leave a reuse race.

Before a permitted signal, the guardian checks the descriptor-bound identity,
source/authority, current-child correspondence and deadline, durably publishes
an INTENT, then rechecks. A failed or ambiguous send retains UNKNOWN delivery;
it cannot erase the action attempt. Adopted nonchildren are never described as
reaped. Natural parent closure ends observation without claiming that all
metadata records passed independent verification. A surviving child is unresolved.

## Actual admission and launch

At launch, free space was **77,114,613,760 bytes**. The saved full-reservation
comparison remained **77,098,558,756 bytes**. Adding a separate **81,920-byte**
guardian reservation left **15,973,084 bytes** above that same saved requirement.
This is a conservative, narrow guardian-only comparison, not a fresh global
inventory or dynamic admission for additional scientific downloads. No old pool
credit or data-request allowance was borrowed.

The new runtime directory is:

`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_supervision_continuity_20261211_r01`

An exclusive owned mode-0700 directory contains exactly five named controls:
`guard.source.py`, `authority.json`, `launch.json`, `heartbeat.json`, `final.json`.
Source and authority are read-only owned inputs. Source is copied from the frozen
repository bytes, so later branch/checkouts cannot alter the executing guardian.
Source/authority/launch/heartbeat/final ceilings are **24/12/4/4/16 KiB**,
respectively, leaving 4 KiB padding inside **64 KiB**. Scratch reserves another
16 KiB. Initial actual retained content was **44,865 bytes**, including the
16 KiB preallocated final receipt. No extra launcher log or `.pyc` was created.

The coordinator validated the copied module and original source proofs before
detaching one process with a minimal nonprivate environment and DEVNULL standard
streams. The actual launch was **23:53:25 PST**, PID **2315982**, start ticks
**1939607333**. Its first heartbeat checked signal-zero capability on itself,
observed the original parent and batch 4, and contained **no collector signal**.

| Bound artifact | Bytes | SHA-256 |
|---|---:|---|
| Frozen guardian source | 19,152 | `bf1e502ea8e00b80ed896647ad3aad83f175f5c862e2ff9dcff3139f1674a780` |
| `authority.json` | 4,553 | `ac64cb206015fcf86677b74ce5cf259ffd261de764d513bfac01cacad6a3d67f` |
| `launch.json` | 1,994 | `6a6da5bba6d095b421dce8f64927e94f36c5e0976dfd47cb2e192c684e5c4b9f` |

Kernel bounds are **512 MiB address space / 120 CPU seconds / 64 KiB per file**.
Observation cadence is 60 seconds. A fixed monotonic translation prevents a
backward wall-clock change extending the original deadline. Control signals are
permitted only when the original UTC or its fixed monotonic boundary is reached:
**December 12, 12:05 PST (20:05 UTC)**. The guardian allows bounded original-parent
TERM cleanup, then only necessary verified child/parent termination. Its hard
closeout is **12:06 PST**. Original noon review and 13:00 resource expiry remain
unchanged. Catchable guardian termination before the boundary does not terminate
the collector; SIGKILL, host failure and source/identity refusal remain limits.

The heartbeat is a provisional receipt snapshot: its conservative `status=HOLD`
with null reason while observing is not a collector stop. Determine active
observation from the exact live guardian identity and increasing `observations`;
the final receipt supplies the closed disposition. The preallocated final file
contains NUL bytes until closeout and must not be parsed as a completed receipt.
No whole-metadata or scientific acceptance is inferred from these monitor files.

An independent readback at **23:54:38 PST** verified the second heartbeat,
zero collector signals, all three exact live process identities, seven bound
reference identities, matching repository/runtime source bytes, all kernel limits
and the five-file content total. The guardian remained live under PID 1 after
its launcher exited. All six pre-existing user files and the clean Corrected-3
article were rechecked. No blocking issue remained.

## Reproduction and handoff

Reproduce the isolated new tests:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest \
  tests/python/test_guard_gefs_existing_parent.py \
  tests/python/test_guard_gefs_existing_parent_independent.py -q -p no:cacheprovider
```

The actual executable command, after the single-use contract was prepared and
admitted, is recorded in `launch.json`:

```sh
/home/jaguir26/python39/bin/python3.9 -B \
  /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_supervision_continuity_20261211_r01/guard.source.py \
  --authority /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_supervision_continuity_20261211_r01/authority.json
```

This is a record of the running process, **not an instruction to start a second
guardian**. Reproduction uses fictional controls in the tests. Read the exact
authority/launch and bounded heartbeat, check `/proc/PID` start/arguments, and
inspect the final receipt only when it is a complete stable JSON file. No new
automatic restart or producer permission follows from this record.

The collector continues toward the first-origin metadata packet, then independent
closeout and residual native pricing. Four batches remain including active batch
4. The conditional packet ETA is approximately **06:30–07:00 PST December 12**,
subject to existing service/resource guards. This is not an ETA for 51 accepted
bundles. Scientific source qualifications, complete historical support, first-origin
physical replay and nine no-fit mappings remain ahead of model calibration.
The article, reference fits, original sources and user edits remain preserved.
