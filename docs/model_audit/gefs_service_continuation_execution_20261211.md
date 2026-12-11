# GEFS service continuation: execution record

The [final implementation plan](gefs_service_continuation_plan_20261211.md)
governs this prospective continuation. Baseline is main `c6ea9ee` (PR #50).
The stopped preceding run and its original source/authority/clock bindings remain
unchanged. The new runtime is `gefs_service_retry_20261211_r01` under the project
runtime directory. This record is updated with actual results; plan projections
and fixture outputs are not acquisition results.

## Audited baseline

Independent ledger replay confirms 169,894 qualified indices, the same one
quarantine and 3,705 missing descriptors. The failed current URL has exactly one
lifetime attempt. There were two failed attempts in the preceding continuation:
one communication failure successfully retried and one terminal HTTP 503.
The stopped ledger is 182,462,268 bytes with SHA-256
`54bdd0f18de0cead3d436b999883c315a16cda0c1d2830bad2c89832fd99015b`.
The source inventories price successful remaining bodies at 19,349,659 bytes.

## Code review and corrections before freezing

Independent review identified and corrected an inherited origin-directory
literal in the new retry path. An actual cached-response fixture now exercises
the explicit retry into December 14 and proves subsequent reuse starts no GET.
It also identified a duplicate-controller failure-closeout race. Controller
and individual stages now reject duplicates under explicit owner locks without
publishing a new failure over a legitimate owner. Actual controller launch
independently checks the new latest-launch boundary.

The new authority requires exactly the two adjacent Retry-After parser
dependencies, verifies their loaded module identities, and binds the new
HTTP 503 adapter separately. The conservative original Storage counter now
includes both old and new recovery allocations. None of these corrections edits
the actual frozen original collector or its previous receipts.

## Resource measurement

The resource implementation's initial actual read-only preflight passed in
15.50 seconds: 77,084,537,376 bytes required and 78,886,744,064 available,
approximately 1.68 GiB headroom. The 232 MiB aggregate includes all old roots
and the distinct new 32 MiB packet. The entire 40 GiB archive reservation and
30 GiB free reserve remain. This observation is not a guarantee for a later
request: admission and live guards remeasure availability.

## Metadata diagnosis

The original one-parent path needs seven resource-guard calls. The actual next
eight registered parents include four cached controls and require 23 calls;
35 is the eight-uncached worst case. Read-only measurements put ancestry and
additional metadata allocation scans at approximately 22.7 seconds per guard,
before other checks or network activity. Its pilot projection alone exceeds
the old outer timing window. This is diagnostic timing evidence, not a claim
that a mocked request qualifies real execution.

A separate adapter is being qualified with prospective 600/1,800-second CPU
windows while retaining original socket, attempt, source and storage limits.
The index authority and helper continue to prohibit metadata HTTP. Its actual
qualification, pilot and inventory receipts must establish any later completion.

## Final index-stage verification

The six affected suites passed **203 tests in 28.79 seconds**. These cover
the new status transport, resource calculation, runner, independent observer,
deployment ordering and offline metadata diagnosis. Tests used local fault
injection and did not make scientific requests. Independent review approved
the final index runner, observer, resource helper and deployment sequence.

```sh
python3 -B -m pytest -q \
  tests/python/test_resume_gefs_service_indices.py \
  tests/python/test_monitor_gefs_service_indices.py \
  tests/python/test_supervise_gefs_service_retry.py \
  tests/python/test_gefs_index_http503.py \
  tests/python/test_gefs_service_retry_resources.py \
  tests/python/test_qualify_gefs_metadata_timing.py
```

The final offline diagnostic was refreshed at 10:31:33 Pacific. Its measured
ancestry/allocation component was approximately 22.21 seconds per guard;
the seven-call pilot projection was approximately 155.47 seconds, exceeding
the old 145-second outer window before network overhead. The retained report
still explicitly marks metadata execution unqualified. Its copy under the new
runtime's monitor allocation is diagnostic evidence, not a successful metadata
acquisition or a timing guarantee.

Deployment binds the sources and actual interpreter in
`control/deployment.intent.json`. The actual retry, qualification, launch and
collector receipts are kept under `control/`; independent inventory settlement
is under `monitor/`. Any later metadata adapter has its own plan, source-bound
authority and qualification, without changing this index helper's prohibition.
